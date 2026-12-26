import asyncio
from datetime import datetime, timezone
import importlib.util
import os
import sys
import types
from types import SimpleNamespace

import pytest


def load_news_handler_module():
    api_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "api"))
    if api_root not in sys.path:
        sys.path.insert(0, api_root)
    path = os.path.join(api_root, "news-handler", "main.py")
    spec = importlib.util.spec_from_file_location("news_handler_main", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_public_article_import_uses_shared_fetch_policy(monkeypatch):
    module = load_news_handler_module()
    captured = {}

    def fake_fetch(url, policy, headers):
        captured.update(url=url, policy=policy, headers=headers)
        return SimpleNamespace(
            url="https://public.example/article", status=200,
            headers={"Content-Type": "text/html; charset=utf-8"},
            body="<p>Información pública</p>".encode(),
        )

    monkeypatch.setattr(module, "public_fetch_sync", fake_fetch)
    fetched_url, html = module.fetch_public_url_text("https://public.example/article")
    assert fetched_url == "https://public.example/article"
    assert "Información pública" in html
    assert captured["policy"].max_bytes == module.IMPORT_URL_MAX_BYTES
    assert captured["policy"].max_redirects == module.IMPORT_URL_MAX_REDIRECTS


def assertion_payload():
    return {
        "idAssertion": "1",
        "text": "El paro descendio en Espana.",
        "categoryId": 1,
        "topic_code": "EMPLOYMENT",
        "evidence_kind": "STATISTICAL_DATA",
        "context": {
            "locations": [], "entities": [], "temporal_context": [], "language": "es",
            "jurisdiction": {"scope": "COUNTRY", "country_code": "ES"},
        },
    }


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2026-10-06T16:32:18+02:00", "2026-10-06T14:32:18+00:00"),
        ("2026-10-06T14:32:18Z", "2026-10-06T14:32:18+00:00"),
        (1791297138000, "2026-10-06T14:32:18+00:00"),
        (datetime(2026, 10, 6, 14, 32, 18, tzinfo=timezone.utc), "2026-10-06T14:32:18+00:00"),
    ],
)
def test_api_timestamp_contract_normalizes_to_utc(value, expected):
    module = load_news_handler_module()
    assert module.normalize_api_timestamp(value) == expected


def test_news_list_returns_bounded_preview_without_full_text(monkeypatch):
    module = load_news_handler_module()
    captured = {}
    oid = module.ObjectId()

    class Cursor:
        async def to_list(self, length):
            assert length == 1000
            return [{"_id": oid, "order_id": "order-1", "text": "A" * 101,
                     "hash_text": "digest", "client_id": "client-1"}]

    class Orders:
        def find(self, query, projection):
            captured.update(query=query, projection=projection)
            return Cursor()

    monkeypatch.setattr(module, "orders_collection", Orders())
    result = asyncio.run(module.list_news(client_id="client-1", admin=False))
    assert captured["query"] == {"client_id": "client-1"}
    assert captured["projection"]["text"] == 1
    assert result[0]["text_preview"] == "A" * 100
    assert "text" not in result[0]
    assert result[0]["hash_text"] == "digest"


def test_integrity_check_rejects_light_order_before_external_checks(monkeypatch):
    module = load_news_handler_module()

    class Orders:
        async def find_one(self, query):
            assert query == {"order_id": "light-order"}
            return {"client_id": "client-1", "validation_mode": "LIGHT"}

    monkeypatch.setattr(module, "orders_collection", Orders())
    with pytest.raises(module.HTTPException) as exc:
        asyncio.run(module.check_order_consistency("light-order", client_id="client-1", admin=False))
    assert exc.value.status_code == 409


@pytest.mark.parametrize("value", ["04/09/2026 19:16:00", "2026-10-06T14:32:18", "", None, True])
def test_api_timestamp_contract_rejects_ambiguous_or_unzoned_values(value):
    module = load_news_handler_module()
    with pytest.raises(ValueError):
        module.normalize_api_timestamp(value)


def test_generated_payload_requires_the_canonical_document():
    module = load_news_handler_module()
    document = module.build_assertions_document_v2(
        text="Este es un texto de prueba", assertions=[assertion_payload()],
        mode=module.ValidationMode.LIGHT, provider="test",
    )
    response = module.AssertionsGeneratedResponse(
        action="assertions_generated", order_id="order-1",
        payload={"assertions_document": document},
    )
    assert response.payload.assertions_document.schema_version == "assertions-document-v2"

    with pytest.raises(Exception):
        module.AssertionsGeneratedResponse(
            action="assertions_generated", order_id="order-1",
            payload={"text": "legacy", "assertions": []},
        )


def test_duplicate_blockchain_assertions_do_not_reset_active_validations(monkeypatch):
    module = load_news_handler_module()
    document = module.build_assertions_document_v2(
        text="Texto de prueba", assertions=[assertion_payload()],
        mode=module.ValidationMode.BLOCKCHAIN, provider="test",
    )
    order = {"order_id": "order-1", "status": module.PENDING_STATUS, "validation_mode": "BLOCKCHAIN",
             "validations": {"1": {"validator-1": {"approval": 1}}}}
    updates = []

    async def get_order(_):
        return order

    async def update_order(_, change):
        updates.append(change)

    async def log_event(*_):
        return None

    monkeypatch.setattr(module, "get_order_doc", get_order)
    monkeypatch.setattr(module, "update_order", update_order)
    monkeypatch.setattr(module, "log_event", log_event)
    asyncio.run(module.process_kafka_message({
        "action": "assertions_generated", "order_id": "order-1",
        "payload": {"assertions_document": document.model_dump(mode="json")},
    }))

    assert order["validations"]["1"]["validator-1"]["approval"] == 1
    assert all("validations" not in change.get("$set", change) for change in updates)


def test_generation_failure_closes_order_and_preserves_structured_error(monkeypatch):
    module = load_news_handler_module()
    order = {"order_id": "order-1", "status": "ASSERTIONS_REQUESTED", "validation_mode": "LIGHT"}

    async def get_order(_):
        return order

    async def log_event(*_):
        return None

    class Orders:
        async def update_one(self, query, update):
            if order["status"] not in query["status"]["$in"]:
                return types.SimpleNamespace(modified_count=0)
            order.update(update["$set"])
            return types.SimpleNamespace(modified_count=1)

    monkeypatch.setattr(module, "get_order_doc", get_order)
    monkeypatch.setattr(module, "log_event", log_event)
    monkeypatch.setattr(module, "orders_collection", Orders())
    message = {"action": "assertions_not_generated", "order_id": "order-1",
               "payload": {"text": "Noticia", "publisher": "test", "error": "No valid assertions", "attempts": 2,
                           "execution_metrics": {"generation_outcome": "FAILED", "discarded_assertion_count": 1},
                           "error_details": {"stage": "GENERATION", "code": "NO_VALID_ASSERTIONS",
                                             "message": "No valid assertions", "retryable": False}}}
    asyncio.run(module.process_kafka_message(message))
    assert order["status"] == "ASSERTIONS_NOT_AVAILABLE"
    assert order["closed_at"]
    assert order["assertions_error"]["error_details"]["code"] == "NO_VALID_ASSERTIONS"
    closed_at = order["closed_at"]
    asyncio.run(module.process_kafka_message(message))
    assert order["closed_at"] == closed_at


def test_start_light_flow_stores_the_full_protocol_document(monkeypatch):
    module = load_news_handler_module()
    calls = {}
    state = {"status": "ASSERTIONS_REQUESTED"}

    class Orders:
        async def update_one(self, query, update):
            if state["status"] not in query["status"]["$in"]:
                return types.SimpleNamespace(modified_count=0)
            calls["order_id"] = query["order_id"]
            calls["update"] = update
            state.update(update["$set"])
            return types.SimpleNamespace(modified_count=1)

        async def find_one(self, query):
            return dict(state)

    async def fake_dispatch(order_id, text, assertions_document, client_id=None):
        calls["dispatch_count"] = calls.get("dispatch_count", 0) + 1
        calls["dispatch_args"] = {
            "order_id": order_id,
            "text": text,
            "client_id": client_id,
        }

    def fake_hash_text_to_multihash(text):
        return types.SimpleNamespace(digest="fake-digest")

    monkeypatch.setattr(module, "orders_collection", Orders())
    monkeypatch.setattr(module, "dispatch_light_validation_requests", fake_dispatch)
    monkeypatch.setattr(module, "hash_text_to_multihash", fake_hash_text_to_multihash)

    assertions_document = module.build_assertions_document_v2(
        text="Texto de prueba",
        assertions=[assertion_payload()],
        mode=module.ValidationMode.LIGHT,
        provider="test",
    )

    asyncio.run(module.start_light_flow("order-123", "Texto de prueba", assertions_document, client_id="client-1"))
    asyncio.run(module.start_light_flow("order-123", "Texto de prueba", assertions_document, client_id="client-1"))

    assert calls["order_id"] == "order-123"
    assert calls["dispatch_count"] == 2
    assert state["status"] == "DOCUMENT_CREATED"

    assert "$set" in calls["update"]
    order_update = calls["update"]["$set"]

    assert order_update["validation_mode"] == module.ValidationMode.LIGHT.value
    assert order_update["status"] == "DOCUMENT_CREATED"
    assert order_update["cid"] is None
    assert order_update["tx_hash"] is None

    assert order_update["document"]["schema_version"] == "assertions-document-v2"
    assert order_update["document"]["post"]["original_text"] == "Texto de prueba"
    assert len(order_update["document"]["assertions"]) == 1
    assertion_item = order_update["document"]["assertions"][0]
    assert assertion_item["assertion_id"] == 1
    assert assertion_item["text"] == "El paro descendio en Espana."
    assert assertion_item["categoryId"] == 1
    assert assertion_item["topic_code"] == "EMPLOYMENT"


def test_blockchain_request_publishes_only_the_canonical_cid(monkeypatch):
    module = load_news_handler_module()
    async def get_order(_):
        return {"evaluation": {"level": "OFF"}}
    monkeypatch.setattr(module, "get_order_doc", get_order)

    calls = {}

    class Producer:
        async def send_and_wait(self, topic, payload):
            calls["topic"] = topic
            calls["payload"] = payload

    async def fake_log_event(order_id, action, topic, payload):
        calls["event"] = {
            "order_id": order_id,
            "action": action,
            "topic": topic,
            "payload": payload,
        }

    monkeypatch.setattr(module, "producer", Producer())
    monkeypatch.setattr(module, "log_event", fake_log_event)

    request = asyncio.run(module.handle_blockchain_request("order-123", "QmCID"))

    assert request.payload.cid == "QmCID"
    assert request.payload.schema_version == "register-blockchain-v2"
    assert "text" not in request.payload.model_dump()
    assert "assertions" not in request.payload.model_dump()
    assert calls["event"]["payload"]["cid"] == "QmCID"


@pytest.mark.parametrize("phase1", [False, True])
def test_blockchain_registered_merges_assignments_with_canonical_document(monkeypatch, phase1):
    module = load_news_handler_module()
    updates = []
    document = module.build_assertions_document_v2(
        text="Texto de prueba",
        assertions=[assertion_payload()],
        mode=module.ValidationMode.BLOCKCHAIN,
        provider="test",
    ).model_dump(mode="json")

    state = {"status": "BLOCKCHAIN_REQUESTED"}
    if phase1:
        state["consensus_snapshot"] = {"version": module.PHASE1_POLICY["version"], "weights": module.phase1_weights()}

    async def fake_get_order_doc(order_id):
        return {"order_id": order_id, "document": document, "assertions": [], "status": state["status"],
                **({"consensus_snapshot": state["consensus_snapshot"]} if phase1 else {})}

    class Orders:
        async def update_one(self, query, update):
            if query["status"] != state["status"]:
                return types.SimpleNamespace(modified_count=0)
            updates.append(update)
            state.update(update["$set"])
            return types.SimpleNamespace(modified_count=1)

    async def fake_log_event(*args, **kwargs):
        return None

    monkeypatch.setattr(module, "get_order_doc", fake_get_order_doc)
    monkeypatch.setattr(module, "orders_collection", Orders())
    monkeypatch.setattr(module, "log_event", fake_log_event)
    monkeypatch.setattr(module, "get_cached_validator_config", lambda _: {"config": {"type": 3, "evidence_search_strategy": "LOCAL"}})

    asyncio.run(module.process_kafka_message({
        "action": "blockchain_registered",
        "order_id": "order-123",
        "payload": {
            "postId": "7",
            "cid": "QmCID",
            "hash_text": "0xabc",
            "tx_hash": "0xdef",
            "assertions": [{
                "idAssertion": "1",
                "assertion_index": 0,
                "categoryId": 1,
                "validatorAddresses": [{"address": "0x123"}],
            }],
        },
    }))

    persisted = updates[0]["$set"]
    assert persisted["post_id"] == 7
    assert persisted["status"] == "VALIDATION_PENDING"
    assert persisted["validators_pending"] == 1
    assert persisted["validators"][0]["text"] == "El paro descendio en Espana."
    assert persisted["validators"][0]["topic_code"] == "EMPLOYMENT"

    if phase1:
        snapshot = persisted["consensus_validator_weights"]["0x123"]
        assert snapshot["effective_weight"] == 2
        assert persisted["assertion_results"]["1"]["indicators"]["pending_count"] == 1

def test_blockchain_registration_failure_is_terminal_and_auditable(monkeypatch):
    module = load_news_handler_module()
    async def get_order(_):
        return {"evaluation": {"level": "OFF"}, "status": "BLOCKCHAIN_REQUESTED"}
    monkeypatch.setattr(module, "get_order_doc", get_order)

    updates = []

    async def fake_update_order(order_id, update):
        updates.append(update)

    async def fake_log_event(*args, **kwargs):
        return None

    monkeypatch.setattr(module, "update_order", fake_update_order)
    monkeypatch.setattr(module, "log_event", fake_log_event)

    asyncio.run(module.process_kafka_message({
        "action": "blockchain_registration_failed",
        "order_id": "order-123",
        "payload": {
            "stage": "IPFS_READ",
            "code": "BLOCKCHAIN_REGISTRATION_FAILED",
            "message": "missing document",
            "retryable": True,
        },
    }))

    persisted = updates[-1]["$set"]
    assert persisted["status"] == "BLOCKCHAIN_ERROR"
    assert persisted["blockchain_error"]["stage"] == "IPFS_READ"
    assert persisted["blockchain_error"]["retryable"] is True


def test_legacy_validation_weight_fallback_is_marked(monkeypatch):
    module = load_news_handler_module()
    order = {
        "validations": {
            "1": {
                "legacy-validator": {
                    "approval": "TRUE",
                    "execution_status": "COMPLETED",
                }
            }
        }
    }
    monkeypatch.setattr(
        module,
        "get_cached_validator_config",
        lambda _: {"validator_type": 3, "reputation": 0.8, "config": {"name": "Legacy"}},
    )

    module.attach_validator_config_snapshots(order)

    validation = order["validations"]["1"]["legacy-validator"]
    assert validation["legacy_dynamic_weight"] is True
    assert validation["validator_config"]["validator_type"] == 3


def test_validation_log_persists_frozen_weight_fields(monkeypatch):
    module = load_news_handler_module()
    async def get_order(_):
        return {"evaluation": {"level": "OFF"}}
    monkeypatch.setattr(module, "get_order_doc", get_order)

    inserted = {}

    class FakeCollection:
        async def update_one(self, query, update, upsert=False):
            assert upsert
            inserted.update(update["$setOnInsert"])

    monkeypatch.setattr(module, "validations_collection", FakeCollection())
    snapshot = module.validation_weight_snapshot(
        {"validator_type": 3, "reputation": 0.8},
        {"RAG_EVIDENCE_VALIDATION": 0.75},
    )
    asyncio.run(
        module.log_validation(
            "order-1",
            "post-1",
            "assertion-1",
            "validator-1",
            module.Validacion.TRUE,
            "0x123",
            snapshot,
            module.ValidationExecutionStatus.COMPLETED,
        )
    )

    assert inserted["validator_type"] == "RAG_EVIDENCE_VALIDATION"
    assert inserted["validator_type_weight"] == 0.75
    assert inserted["reputation_at_validation"] == 0.8
    assert inserted["effective_weight"] == pytest.approx(0.6)
    assert inserted["weights_policy_version"] == "validator-weights-v1"
    assert inserted["legacy_dynamic_weight"] is False


@pytest.mark.parametrize("with_assertions", [False, True])
def test_http_publication_failure_closes_order_and_releases_quota(monkeypatch, with_assertions):
    module = load_news_handler_module()
    monkeypatch.setattr(module, "S03_ENABLED", False)
    order = {}
    quota_steps = []

    async def reserve(request, client_id, body):
        return {"operation_id": "test-operation"}, None

    async def finish(request, client_id, payload, step):
        quota_steps.append(step)

    async def save(document):
        order.update(document)

    class Orders:
        async def update_one(self, query, update):
            assert query["order_id"] == order["order_id"]
            assert query["status"] == order["status"]
            order.update(update["$set"])
            return SimpleNamespace(modified_count=1)

    class Producer:
        async def send_and_wait(self, topic, value):
            raise ConnectionError("broker unavailable")

    monkeypatch.setattr(module, "reserve_order_integration_quota", reserve)
    monkeypatch.setattr(module, "finish_order_quota", finish)
    monkeypatch.setattr(module, "save_order_doc", save)
    monkeypatch.setattr(module, "orders_collection", Orders())
    monkeypatch.setattr(module, "producer", Producer())
    request = SimpleNamespace(headers={}, state=SimpleNamespace())
    if with_assertions:
        req = module.PublishWithAssertionsRequest(text="Texto", assertions=[assertion_payload()])
        operation = module.publish_with_assertions
    else:
        req = module.PublishRequest(text="Texto")
        operation = module.publish_new
    with pytest.raises(module.HTTPException) as error:
        asyncio.run(operation(req, "client", request))
    assert error.value.status_code == 500
    assert order["status"] == "ASSERTIONS_NOT_AVAILABLE"
    assert order["closure_reason"] == "KAFKA_PUBLICATION_FAILED"
    assert quota_steps == ["release"]


def test_full_cold_publication_persists_bson_safe_event(monkeypatch, tmp_path):
    from bson import BSON
    from unittest.mock import AsyncMock

    module = load_news_handler_module()
    monkeypatch.setattr(module, "S03_ENABLED", False)
    monkeypatch.setenv("EVALUATION_ALLOW_COLD", "true")
    monkeypatch.setenv("EVALUATION_ARTIFACT_ROOT", str(tmp_path))
    order = {}
    events = []

    async def save(document):
        order.update(document)

    async def insert_event(event):
        BSON.encode(event)
        events.append(event)

    finish = AsyncMock()
    monkeypatch.setattr(module, "reserve_order_integration_quota", AsyncMock(return_value=({"operation_id": "test-operation"}, None)))
    monkeypatch.setattr(module, "finish_order_quota", finish)
    monkeypatch.setattr(module, "save_order_doc", save)
    monkeypatch.setattr(module, "get_order_doc", AsyncMock(return_value=order))
    monkeypatch.setattr(module, "orders_collection", SimpleNamespace(update_one=AsyncMock()))
    monkeypatch.setattr(module, "events_collection", SimpleNamespace(insert_one=insert_event))
    monkeypatch.setattr(module, "producer", SimpleNamespace(send_and_wait=AsyncMock()))
    request = SimpleNamespace(headers={}, state=SimpleNamespace(s03_call=SimpleNamespace(
        actor_type="human", user_roles=("trust-admin",), user_username="evaluation-test")))
    req = module.PublishRequest(text="Texto", evaluation={"level": "FULL", "cache_mode": "COLD"})
    result = asyncio.run(module.publish_new(req, "client", request))

    assert result["evaluation"]["run_id"] == result["order_id"]
    assert events[0]["payload"]["evaluation"]["run_id"] == result["order_id"]
    assert finish.await_args.args[-1] == "consume"


def test_authorized_order_export_hydrates_generation_trace(monkeypatch, tmp_path):
    from copy import deepcopy
    from unittest.mock import AsyncMock

    module = load_news_handler_module()
    monkeypatch.setenv("EVALUATION_ARTIFACT_ROOT", str(tmp_path))
    trace = {"model": "model", "structured_attempts": 1}
    capture = module.project_evaluation({"evaluation_trace": trace}, {"level": "FULL"},
        order_id="order", stage="assertions_generated")["evaluation_capture"]
    document = {"order_id": "order", "client_id": "client", "status": "VALIDATED",
                "created_at": "2026-01-01T00:00:00+00:00", "generation_evaluation_capture": capture}
    monkeypatch.setattr(module, "orders_collection", SimpleNamespace(find_one=AsyncMock(side_effect=lambda *_: deepcopy(document))))
    monkeypatch.setattr(module, "attach_validator_config_snapshots", lambda *_: None)
    monkeypatch.setattr(module, "load_validator_type_weights", AsyncMock())
    monkeypatch.setattr(module, "calculate_order_assertion_results", lambda *_: {})
    request = SimpleNamespace(state=SimpleNamespace(s03_call=SimpleNamespace(actor_type="human", user_roles=("trust-admin",))))
    authorized = asyncio.run(module.get_order("order", request, True, "client", False))
    assert authorized["generation_evaluation_trace"] == trace
    assert authorized["generation_evaluation_capture"]["artifact_availability"] == "AVAILABLE"
    ordinary = asyncio.run(module.get_order("order", request, False, "client", False))
    assert "generation_evaluation_trace" not in ordinary
    assert "artifact_refs" not in ordinary["generation_evaluation_capture"]


@pytest.mark.parametrize("status,operation,expected", [
    ("ASSERTIONS_REQUESTED", "generation", True),
    ("VALIDATED", "generation", False),
    ("VALIDATION_PENDING", "validation", True),
    ("VALIDATED", "validation", False),
    ("VALIDATION_PENDING", "already_completed", False),
])
def test_internal_execution_eligibility_is_authoritative(monkeypatch, status, operation, expected):
    module = load_news_handler_module()
    monkeypatch.setattr(module, "S03_ENABLED", True)
    validation = operation != "generation"
    caller = "assermetry-validator" if validation else "assermetry-generate"
    request = SimpleNamespace(state=SimpleNamespace(s03_call=SimpleNamespace(service=caller)))

    class Orders:
        async def find_one(self, query, projection):
            assert query == {"order_id": "order"}
            return {"status": status, "validators": [{"idAssertion": "1", "validatorAddresses": ["worker"]}],
                    "validations": {"1": {"worker": {}}} if operation == "already_completed" else {}}

    monkeypatch.setattr(module, "orders_collection", Orders())
    params = {"assertion_id": "1", "validator_id": "worker"} if validation else {}
    assert asyncio.run(module.order_execution("order", request, **params)) == {"allowed": expected}
    request.state.s03_call.service = "assermetry-gateway"
    with pytest.raises(module.HTTPException) as error:
        asyncio.run(module.order_execution("order", request, **params))
    assert error.value.status_code == 403


def test_light_assignment_freezes_strategy_and_excludes_unavailable_validator(monkeypatch):
    module = load_news_handler_module()
    document = module.build_assertions_document_v2(
        text="Texto de prueba", assertions=[assertion_payload()],
        mode=module.ValidationMode.LIGHT, provider="test",
    )
    state = {"order_id": "order-123", "status": "DOCUMENT_CREATED",
             "validation_mode": "LIGHT", "document": document.model_dump(mode="json"),
             "assertions": [{"idAssertion": "1"}],
             "consensus_snapshot": {"version": module.PHASE1_POLICY["version"], "weights": module.phase1_weights()}}
    configs = {identifier: {"validator": identifier, "config": {"type": 3, "evidence_search_strategy": strategy}}
               for identifier, strategy in (("local", "LOCAL"), ("external", "EXT_ONLY_OFFICIAL"), ("disabled", "LOCAL"))}
    sent = []

    async def get_order(_):
        return dict(state)

    async def healthy(validator, cache):
        return validator["validator"] != "disabled"

    async def update_order(_, update):
        state.update(update["$set"])

    async def log_event(*args):
        return None

    class Producer:
        async def send_and_wait(self, topic, value):
            sent.append(value)

    class Orders:
        async def update_one(self, query, update):
            state.update(update["$set"])

    monkeypatch.setattr(module, "get_order_doc", get_order)
    monkeypatch.setattr(module, "get_light_validators_for_category", lambda _: list(configs.values()))
    monkeypatch.setattr(module, "light_validator_is_healthy", healthy)
    monkeypatch.setattr(module, "get_cached_validator_config", configs.get)
    monkeypatch.setattr(module, "update_order", update_order)
    monkeypatch.setattr(module, "log_event", log_event)
    monkeypatch.setattr(module, "orders_collection", Orders())
    monkeypatch.setattr(module, "producer", Producer())
    assert asyncio.run(module.dispatch_light_validation_requests("order-123", "Texto", document)) == 2
    assert len(sent) == 2
    assert set(state["consensus_validator_weights"]) == {"local", "external"}
    assert state["consensus_validator_weights"]["local"]["effective_weight"] == 2
    assert state["consensus_validator_weights"]["external"]["effective_weight"] == 1
    assert state["assertion_results"]["1"]["counts"]["pending"] == 2
    assert state["assertion_results"]["1"]["indicators"]["provisional"] is True


@pytest.mark.parametrize("mode", ["LIGHT", "BLOCKCHAIN"])
def test_get_order_projects_stored_result_with_frozen_assignment(monkeypatch, mode):
    from copy import deepcopy
    from unittest.mock import AsyncMock

    module = load_news_handler_module()
    document = {"order_id": "sample", "client_id": "client", "status": "VALIDATION_PENDING",
                "created_at": "2026-12-26T00:00:00Z",
                "validation_mode": mode, "consensus_snapshot": {"version": "consensus-v3"},
                "validators": [{"idAssertion": "1", "validatorAddresses": ["a", "b"]}],
                "consensus_validator_weights": {"a": {"effective_weight": 2}, "b": {"effective_weight": 3}},
                "validations": {"1": {"a": {"execution_status": "COMPLETED", "approval": "TRUE"}}},
                "assertion_results": {"1": {"verdict": "TRUE", "decision_status": "WEIGHTED_MAJORITY"}}}
    monkeypatch.setattr(module, "orders_collection", SimpleNamespace(find_one=AsyncMock(return_value=deepcopy(document))))
    monkeypatch.setattr(module, "load_validator_type_weights", AsyncMock())
    returned = asyncio.run(module.get_order("sample", client_id="client", admin=False))
    result = returned["assertion_results"]["1"]
    assert result["verdict"] == "TRUE" and result["decision_status"] == "WEIGHTED_MAJORITY"
    assert result["assessment"]["category"] == "favourable"
    assert result["assessment"]["percentages"] == {"TRUE": 40, "FALSE": 0, "UNKNOWN": 0, "PENDING": 60, "FAILED": 0}
