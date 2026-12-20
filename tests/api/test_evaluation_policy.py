import asyncio
import json
import sqlite3
from copy import deepcopy
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from common.models.evaluation import EvaluationContext, evaluation_policy
from common.models.async_models import LightValidationResponse, PublishRequest
from common.utils.evaluation_context import authorize_evaluation, request_evaluation_policy
from common.utils.evaluation_projection import project_evaluation, project_message, hydrate_evaluation, public_evaluation
from common.utils.evaluation_artifacts import load_artifact
from common.utils import kafka_delivery
from common.utils.kafka_delivery import APPLICATION_BYTES, DeliveryJournal, consume_durable, prepare_message, runtime_journal


def result():
    return {"verdict": 1, "execution_status": "COMPLETED", "response_time_seconds": 1.125,
            "sources": [], "sources_declared": [], "evidence_used": [{"source_id": "s", "context_id": "c", "evidence_text": "citable"}],
            "evidence_validation": {"effective_verdict": "TRUE", "provided_evidence_text": "must survive"},
            "search_policy": {"strategy": "LOCAL", "preferred_sources": [{"domain": "source.test"}]},
            "evidence_search_response": {"domain_resolution": {"selected_domains": ["source.test"]},
                "evidences": [{"source_id": "s", "contexts": [{"context_id": "c", "text": "citable"}],
                    "evaluation_chunks": [{"chunk_id": "chunk-1", "text": "private detail"}],
                    "chunks_metadata": [{"chunk_id": "chunk-1", "score": 2.0}]}],
                "provider_trace": {"summary": {"calls_attempted": 1}, "requests": [{"query": "query"}]},
                "evaluation_trace": {"chunk_detail": "CAPTURED"}},
            "evaluation_citation_trace": {"claims": [{"source_id": "s", "context_id": "c"}]}}


@pytest.mark.parametrize("mode", ["LIGHT", "BLOCKCHAIN"])
@pytest.mark.parametrize("level", ["OFF", "SUMMARY", "FULL"])
def test_projection_preserves_functional_contract_and_is_idempotent(mode, level):
    original = result()
    original["validation_mode"] = mode
    before = deepcopy(original)
    policy = EvaluationContext(level=level)
    projected = project_evaluation(original, policy, order_id="order", validation_id="validator")
    assert original == before
    for key in ("verdict", "evidence_used", "evidence_validation", "sources", "sources_declared",
                "search_policy", "response_time_seconds", "execution_status", "validation_mode"):
        assert projected[key] == before[key]
    source = projected["evidence_search_response"]["evidences"][0]
    assert source["contexts"] == before["evidence_search_response"]["evidences"][0]["contexts"]
    assert "evaluation_chunks" not in source and "chunks_metadata" not in source
    assert project_evaluation(projected, policy, order_id="order", validation_id="validator") == projected
    assert "private detail" not in json.dumps(projected)
    if level == "FULL":
        hydrated = hydrate_evaluation(projected, order_id="order")
        assert hydrated["evaluation_citation_trace"] == before["evaluation_citation_trace"]
        assert hydrated["evidence_search_response"]["evidences"][0]["evaluation_chunks"] == before["evidence_search_response"]["evidences"][0]["evaluation_chunks"]


def test_legacy_defaults_off_and_global_boolean_cannot_enable_it(monkeypatch):
    monkeypatch.setenv("EVALUATION_CAPTURE_PIPELINE", "true")
    assert PublishRequest(text="x").evaluation.level == "OFF"
    assert evaluation_policy().level == "OFF"
    legacy = SimpleNamespace(headers={"X-Evaluation-Run-ID": str(uuid4())})
    assert request_evaluation_policy(legacy).level == "OFF"
    legacy.headers["X-Evaluation-Level"] = "OFF"
    assert request_evaluation_policy(legacy).level == "OFF"


def test_policy_is_frozen_and_rejects_unknown_versions():
    policy = EvaluationContext()
    with pytest.raises(ValidationError):
        policy.level = "FULL"
    with pytest.raises(ValidationError):
        EvaluationContext(schema_version="future")


def test_capture_permissions_and_storage_gate(monkeypatch):
    request = SimpleNamespace(state=SimpleNamespace(s03_call=SimpleNamespace(actor_type="integration", integration_id="a")))
    assert authorize_evaluation({}, request).level == "OFF"
    with pytest.raises(HTTPException) as error:
        authorize_evaluation({"level": "FULL"}, request)
    assert error.value.status_code == 403
    monkeypatch.setenv("EVALUATION_ALLOWED_INTEGRATIONS", "a")
    assert authorize_evaluation({"level": "SUMMARY"}, request).level == "SUMMARY"
    monkeypatch.delenv("EVALUATION_ARTIFACT_ROOT")
    with pytest.raises(HTTPException) as error:
        authorize_evaluation({"level": "FULL"}, request)
    assert error.value.status_code == 503


def test_missing_artifact_never_changes_verdict(monkeypatch):
    monkeypatch.delenv("EVALUATION_ARTIFACT_ROOT")
    projected = project_evaluation(result(), {"level": "FULL"}, order_id="order")
    assert projected["verdict"] == 1
    assert projected["evaluation_capture"]["capture_status"] == "TRUNCATED"


def test_artifact_integrity_and_scope():
    projected = project_evaluation(result(), {"level": "FULL"}, order_id="order")
    reference = projected["evaluation_capture"]["artifact_refs"][0]
    with pytest.raises((OSError, ValueError)):
        load_artifact(reference, order_id="other-order")
    with pytest.raises(ValueError):
        load_artifact({**reference, "sha256": "0" * 64}, order_id="order")
    public = public_evaluation(projected)
    assert "artifact_refs" not in json.dumps(public)
    assert public["evidence_validation"] == projected["evidence_validation"]


@pytest.mark.parametrize("level", ["OFF", "SUMMARY", "FULL"])
def test_huge_trace_does_not_create_error(level):
    message = {"action": "light_validation_completed", "order_id": "order", "evaluation": {"level": level},
               "payload": {**result(), "evaluation_citation_trace": {"claims": ["x" * (APPLICATION_BYTES + 1)]}}}
    data, terminal, _ = prepare_message(message)
    assert not terminal and len(data) < APPLICATION_BYTES
    assert json.loads(data)["payload"]["verdict"] == 1


@pytest.mark.parametrize("delta,terminal", [(-1, False), (0, False), (1, True)])
def test_exact_utf8_application_boundary(delta, terminal):
    payload = {"order_id": "order", "assertion_index": 0, "idAssertion": "1", "validator_id": "v",
               "categoryId": 1, "timestamp": "now", "correlation_id": "order:1:v", "description": "",
               "execution_status": "COMPLETED", "verdict": 1}
    message = {"action": "light_validation_completed", "order_id": "order", "payload": payload}
    base = len(prepare_message(message)[0])
    payload["description"] = "x" * (APPLICATION_BYTES - base + delta)
    data, actual, _ = prepare_message(message)
    assert actual is terminal
    parsed = LightValidationResponse.model_validate_json(data)
    assert parsed.payload.execution_status == ("ERROR" if terminal else "COMPLETED")
    if terminal:
        assert parsed.payload.verdict is None
        assert parsed.payload.error_details.code == "KAFKA_MESSAGE_TOO_LARGE"


def test_durable_journal_reopens_and_deduplicates(tmp_path):
    path = tmp_path / "journal.sqlite3"
    journal = DeliveryJournal(path)
    identity = journal.put("responses", b"message")
    assert journal.put("responses", b"message") == identity
    journal.save_result("order:assertion:validator", {"verdict": 1})
    journal.db.close()
    journal = DeliveryJournal(path)
    assert len(journal.pending()) == 1
    assert journal.result("order:assertion:validator") == {"verdict": 1}
    journal.acknowledge(identity)
    assert not journal.pending()
    journal.db.close()


class InboxConsumer:
    def __init__(self, *values):
        self.records = iter(SimpleNamespace(topic="requests", partition=0, offset=offset, value=value)
                            for offset, value in enumerate(values))
        self.committed = []

    def __aiter__(self):
        return self

    async def __anext__(self):
        record = next(self.records, None)
        if record is None:
            raise StopAsyncIteration
        return record

    async def commit(self, offsets):
        self.committed.extend(offsets.values())


def inbox_state():
    journal = runtime_journal("requests")
    try:
        return journal.db.execute("SELECT id,done,failures,terminal_error,last_error_type FROM inbox ORDER BY id").fetchall()
    finally:
        journal.db.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("configured_retries,delays", [(0, []), (None, [2, 4, 8]), (6, [2, 4, 8, 16, 30, 30])])
async def test_consumer_exhausts_retries_and_processes_next_message(monkeypatch, configured_retries, delays):
    if configured_retries is None:
        monkeypatch.delenv("KAFKA_MAX_RETRIES", raising=False)
    else:
        monkeypatch.setenv("KAFKA_MAX_RETRIES", str(configured_retries))
    max_retries = len(delays)
    calls = []
    actual_delays = []

    async def sleep(delay):
        actual_delays.append(delay)

    monkeypatch.setattr(kafka_delivery.asyncio, "sleep", sleep)

    async def handler(value):
        calls.append(value)
        if value == b"poison":
            raise RuntimeError("repeated failure")

    consumer = InboxConsumer(b"poison", b"healthy")
    await asyncio.wait_for(consume_durable(consumer, handler), timeout=15)
    assert calls == [b"poison"] * (max_retries + 1) + [b"healthy"]
    assert actual_delays == delays
    assert consumer.committed == [1, 2]
    assert inbox_state() == [
        ("requests:0:0", 1, max_retries + 1, "KAFKA_RETRIES_EXHAUSTED", "RuntimeError"),
        ("requests:0:1", 1, 0, None, None),
    ]
    # A committed terminal failure is retained, and never automatically run again.
    await consume_durable(InboxConsumer(b"poison", b"healthy"), handler)
    assert len(calls) == max_retries + 2


@pytest.mark.asyncio
async def test_permanent_error_and_successful_retry(monkeypatch):
    monkeypatch.setenv("KAFKA_MAX_RETRIES", "3")
    monkeypatch.setattr(kafka_delivery, "RETRY_BASE_SECONDS", 0)
    calls = []

    async def handler(value):
        calls.append(value)
        if value == b"invalid":
            raise ValueError("bad message")
        if calls.count(value) == 1:
            raise ConnectionError("temporarily unavailable")

    await consume_durable(InboxConsumer(b"invalid", b"transient"), handler)
    assert calls == [b"invalid", b"transient", b"transient"]
    assert inbox_state() == [
        ("requests:0:0", 1, 1, "KAFKA_PERMANENT_HANDLER_ERROR", "ValueError"),
        ("requests:0:1", 1, 1, None, "ConnectionError"),
    ]


@pytest.mark.asyncio
async def test_retry_budget_survives_restart(monkeypatch):
    monkeypatch.setenv("KAFKA_MAX_RETRIES", "1")
    monkeypatch.setattr(kafka_delivery, "RETRY_BASE_SECONDS", 60)
    calls = []
    failed = asyncio.Event()

    async def handler(value):
        calls.append(value)
        failed.set()
        raise RuntimeError("temporary error")

    task = asyncio.create_task(consume_durable(InboxConsumer(b"pending"), handler))
    await asyncio.wait_for(failed.wait(), timeout=2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert inbox_state() == [("requests:0:0", 0, 1, None, "RuntimeError")]
    await asyncio.wait_for(consume_durable(InboxConsumer(), handler), timeout=2)
    assert calls == [b"pending", b"pending"]
    assert inbox_state() == [("requests:0:0", 1, 2, "KAFKA_RETRIES_EXHAUSTED", "RuntimeError")]


def test_retry_schema_migrates_existing_inbox(tmp_path):
    path = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE inbox (id TEXT PRIMARY KEY, value BLOB, done INTEGER DEFAULT 0)")
        db.executemany("INSERT INTO inbox VALUES (?,?,?)", [("old", b"done", 1), ("new", b"pending", 0)])
    journal = DeliveryJournal(path)
    try:
        assert journal.db.execute("SELECT id,value,done,failures,terminal_error FROM inbox ORDER BY id").fetchall() == [
            ("new", b"pending", 0, 0, None), ("old", b"done", 1, 0, None),
        ]
    finally:
        journal.db.close()
