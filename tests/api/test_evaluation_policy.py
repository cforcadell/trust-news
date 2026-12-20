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
from common.utils.kafka_delivery import APPLICATION_BYTES, DeliveryJournal, prepare_message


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
