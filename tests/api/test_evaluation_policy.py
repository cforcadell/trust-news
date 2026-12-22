import asyncio
import json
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
from common.utils.kafka_delivery import APPLICATION_BYTES, consume_at_least_once, prepare_message, ProcessingRebalanceListener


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


def test_full_projection_preserves_prior_artifacts_when_adding_observations():
    policy = EvaluationContext(level="FULL")
    original = result()["evidence_search_response"]
    projected = project_evaluation(original, policy, order_id="order", validation_id="validator")
    projected["validator_input"] = {"context": "handoff"}
    combined = project_evaluation(projected, policy, order_id="order", validation_id="validator")
    assert len(combined["evaluation_capture"]["artifact_refs"]) == 2
    hydrated = hydrate_evaluation(combined, order_id="order")
    assert hydrated["provider_trace"] == original["provider_trace"]
    assert hydrated["evidences"][0]["evaluation_chunks"] == original["evidences"][0]["evaluation_chunks"]
    assert hydrated["validator_input"] == {"context": "handoff"}
    assert hydrated["evaluation_capture"]["artifact_availability"] == "AVAILABLE"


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


class BatchConsumer:
    def __init__(self, *values):
        from aiokafka.structs import TopicPartition
        self.partition = TopicPartition("requests", 0)
        self.records = [SimpleNamespace(offset=offset, value=value) for offset, value in enumerate(values)]
        self.processing_listener = ProcessingRebalanceListener()
        self.committed = []
        self.seeks = []
        self.position = 0

    async def getmany(self, *, timeout_ms, max_records):
        if self.position >= len(self.records) or self.seeks:
            raise StopAsyncIteration
        records = self.records[self.position:self.position + max_records]
        self.position += len(records)
        return {self.partition: records}

    async def commit(self, offsets):
        self.committed.extend(offsets.values())

    def assignment(self):
        return {self.partition}

    def seek(self, partition, offset):
        self.seeks.append(offset)


@pytest.mark.asyncio
async def test_concurrent_commit_never_skips_failed_prefix(monkeypatch):
    monkeypatch.setenv("KAFKA_MAX_RETRIES", "0")
    monkeypatch.setattr(kafka_delivery, "RETRY_MAX_SECONDS", 0)
    consumer = BatchConsumer(b"first", b"second", b"third")
    completed = asyncio.Event()

    async def handler(value):
        if value == b"second":
            await completed.wait()
            raise ConnectionError("publication failed")
        if value == b"third":
            completed.set()

    with pytest.raises(StopAsyncIteration):
        await consume_at_least_once(consumer, handler, concurrency=3)
    assert consumer.committed == [1]
    assert consumer.seeks == [1]


@pytest.mark.asyncio
@pytest.mark.parametrize("terminal_succeeds", [True, False])
async def test_consumer_terminal_requires_ack(monkeypatch, terminal_succeeds):
    monkeypatch.setenv("KAFKA_MAX_RETRIES", "2")
    monkeypatch.setattr(kafka_delivery, "RETRY_BASE_SECONDS", 0)
    monkeypatch.setattr(kafka_delivery, "RETRY_MAX_SECONDS", 0)
    consumer = BatchConsumer(b"poison")
    calls = []

    async def handler(value):
        calls.append(value)
        raise ConnectionError()

    async def terminal(value, error):
        if not terminal_succeeds:
            raise ConnectionError()

    with pytest.raises(StopAsyncIteration):
        await consume_at_least_once(consumer, handler, on_terminal=terminal)
    assert calls == [b"poison"] * 3
    assert consumer.committed == ([1] if terminal_succeeds else [])
    assert consumer.seeks == ([] if terminal_succeeds else [0])


@pytest.mark.asyncio
@pytest.mark.parametrize("rebalance", [False, True])
async def test_interrupted_processing_does_not_commit(rebalance):
    consumer = BatchConsumer(b"pending")
    started = asyncio.Event()

    async def handler(value):
        started.set()
        await asyncio.Event().wait()

    task = asyncio.create_task(consume_at_least_once(consumer, handler))
    await started.wait()
    if rebalance:
        await consumer.processing_listener.on_partitions_revoked({consumer.partition})
        with pytest.raises(StopAsyncIteration):
            await task
    else:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert consumer.committed == []

    # Replay the Kafka record from the unchanged committed position.
    consumer = BatchConsumer(b"pending")

    async def success(value):
        assert value == b"pending"

    with pytest.raises(StopAsyncIteration):
        await consume_at_least_once(consumer, success)
    assert consumer.committed == [1]


@pytest.mark.asyncio
async def test_producer_does_not_report_success_without_broker_ack(monkeypatch):
    async def no_ack(self, topic, value, **kwargs):
        raise ConnectionError("broker unavailable")

    monkeypatch.setattr(kafka_delivery.KafkaProducer, "send_and_wait", no_ack)
    producer = kafka_delivery.BoundedKafkaProducer(bootstrap_servers="localhost:9092")
    try:
        assert producer._sender._acks == -1
        with pytest.raises(ConnectionError):
            await producer.send_and_wait("responses", json.dumps({
                "action": "assertions_not_generated", "order_id": "order",
                "payload": {"text": "", "publisher": "test", "error": "failed", "attempts": 1},
            }).encode())
    finally:
        await producer.stop()


@pytest.mark.asyncio
async def test_acknowledged_response_replays_when_offset_commit_fails(monkeypatch):
    from aiokafka.errors import CommitFailedError

    monkeypatch.setattr(kafka_delivery, "RETRY_MAX_SECONDS", 0)
    consumer = BatchConsumer(b"one")
    published = []

    async def publish(value):
        published.append(value)

    async def failed_commit(offsets):
        raise CommitFailedError()

    consumer.commit = failed_commit
    with pytest.raises(StopAsyncIteration):
        await consume_at_least_once(consumer, publish)
    assert published == [b"one"]
    assert consumer.seeks == [0]
    assert consumer.committed == []

    restarted = BatchConsumer(b"one")
    with pytest.raises(StopAsyncIteration):
        await consume_at_least_once(restarted, publish)
    assert published == [b"one", b"one"]
    assert restarted.committed == [1]


@pytest.mark.asyncio
async def test_five_light_tasks_are_processed_concurrently():
    consumer = BatchConsumer(*[str(i).encode() for i in range(5)])
    started = set()
    ready = asyncio.Event()

    async def handler(value):
        started.add(value)
        if len(started) == 5:
            ready.set()
        await ready.wait()

    with pytest.raises(StopAsyncIteration):
        await asyncio.wait_for(consume_at_least_once(consumer, handler, concurrency=5), timeout=1)
    assert len(started) == 5
    assert consumer.committed == [5]


@pytest.mark.asyncio
async def test_terminal_http_authentication_error_keeps_status_and_correlation():
    import httpx

    published = []

    class Producer:
        async def send_and_wait(self, topic, value):
            published.append(json.loads(value))

    request = httpx.Request("GET", "https://service.example/execution")
    response = httpx.Response(401, request=request)
    error = httpx.HTTPStatusError("Unauthorized", request=request, response=response)
    value = json.dumps({
        "action": "light_validation_request", "order_id": "order",
        "payload": {"order_id": "order", "validation_mode": "LIGHT", "assertion_index": 0,
                    "idAssertion": "1", "validator_id": "worker", "categoryId": 1,
                    "correlation_id": "order:1:worker", "timestamp": "2026-12-21T18:00:00Z"},
    }).encode()
    await kafka_delivery.publish_terminal_error(Producer(), value, error)
    parsed = LightValidationResponse.model_validate(published[0])
    assert parsed.order_id == "order"
    assert parsed.payload.verdict is None
    assert parsed.payload.error_details.code == "KAFKA_HANDLER_AUTHORIZATION_FAILED"
    assert parsed.payload.error_details.status_code == 401


@pytest.mark.asyncio
async def test_consumer_refills_window_before_first_record_finishes():
    consumer = BatchConsumer(b"first", b"second", b"third")
    original_getmany = consumer.getmany
    first_started = asyncio.Event()
    release_first = asyncio.Event()
    later_completed = set()

    async def staggered_fetch(*, timeout_ms, max_records):
        if consumer.position == 0:
            return await original_getmany(timeout_ms=timeout_ms, max_records=1)
        await first_started.wait()
        return await original_getmany(timeout_ms=timeout_ms, max_records=max_records)

    async def handler(value):
        if value == b"first":
            first_started.set()
            await release_first.wait()
        else:
            later_completed.add(value)
            if len(later_completed) == 2:
                assert consumer.committed == []
                release_first.set()

    consumer.getmany = staggered_fetch
    with pytest.raises(StopAsyncIteration):
        await asyncio.wait_for(consume_at_least_once(consumer, handler, concurrency=5), timeout=2)
    assert later_completed == {b"second", b"third"}
    assert consumer.committed[-1] == 3


@pytest.mark.asyncio
async def test_rebalance_does_not_commit_completed_record_behind_pending_offset():
    consumer = BatchConsumer(b"first", b"second", b"third")
    second_started = asyncio.Event()
    third_finished = asyncio.Event()

    async def handler(value):
        if value == b"second":
            second_started.set()
            await asyncio.Event().wait()
        elif value == b"third":
            await second_started.wait()
            third_finished.set()

    task = asyncio.create_task(consume_at_least_once(consumer, handler, concurrency=3))
    await asyncio.wait_for(third_finished.wait(), timeout=2)
    await consumer.processing_listener.on_partitions_revoked({consumer.partition})
    with pytest.raises(StopAsyncIteration):
        await asyncio.wait_for(task, timeout=2)
    assert all(offset <= 1 for offset in consumer.committed)


@pytest.mark.asyncio
async def test_completed_records_behind_gap_release_execution_slots():
    consumer = BatchConsumer(b"first", b"second", b"third", b"fourth")
    release = asyncio.Event()
    started = set()

    async def handler(value):
        started.add(value)
        if value == b"first":
            await release.wait()
        elif value == b"fourth":
            assert consumer.committed == []
            release.set()

    with pytest.raises(StopAsyncIteration):
        await asyncio.wait_for(consume_at_least_once(consumer, handler, concurrency=2), timeout=2)
    assert started == {b"first", b"second", b"third", b"fourth"}
    assert consumer.committed[-1] == 4


@pytest.mark.asyncio
async def test_light_window_accepts_thirty_uncommitted_records():
    consumer = BatchConsumer(*(str(index).encode() for index in range(31)))
    release_first = asyncio.Event()
    window_full = asyncio.Event()
    completed = set()
    active = 0
    peak_active = 0

    async def handler(value):
        nonlocal active, peak_active
        active += 1
        peak_active = max(peak_active, active)
        try:
            if value == b"0":
                await release_first.wait()
            else:
                await asyncio.sleep(0)
            completed.add(value)
            if len(completed) == 29 and not release_first.is_set():
                window_full.set()
        finally:
            active -= 1

    task = asyncio.create_task(consume_at_least_once(consumer, handler, concurrency=5))
    try:
        await asyncio.wait_for(window_full.wait(), timeout=2)
        assert consumer.position == 30
        assert consumer.committed == []
        assert peak_active <= 5
        release_first.set()
        with pytest.raises(StopAsyncIteration):
            await asyncio.wait_for(task, timeout=2)
        assert consumer.committed[-1] == 31
        assert len(completed) == 31
    finally:
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
