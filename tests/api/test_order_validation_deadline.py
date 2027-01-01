import asyncio
import copy
import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace


def load_handler():
    import sys

    api_root = Path(__file__).resolve().parents[2] / "api"
    if str(api_root) not in sys.path:
        sys.path.insert(0, str(api_root))
    spec = importlib.util.spec_from_file_location("news_handler_deadline_test", api_root / "news-handler" / "main.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_news_listing_uses_configured_order_collection():
    module = load_handler()
    observed = []

    class Cursor:
        async def to_list(self, *, length):
            assert length == 1000
            return []

    class Collection:
        def find(self, query, projection):
            observed.append((query, projection))
            return Cursor()

    module.orders_collection = Collection()
    module.db = SimpleNamespace(news=object())
    assert asyncio.run(module.list_news(client_id="owner", admin=False)) == []
    assert observed[0][0] == {"client_id": "owner"}


class Orders:
    def __init__(self, order):
        self.order = copy.deepcopy(order)

    async def find_one(self, query):
        return copy.deepcopy(self.order) if query.get("order_id") == self.order["order_id"] else None

    async def update_one(self, query, update):
        order = self.order
        if any(
            order.get(key) != value
            for key, value in query.items()
            if key != "validation_deadline_at"
        ):
            return SimpleNamespace(modified_count=0)
        deadline_filter = query.get("validation_deadline_at")
        if deadline_filter:
            deadline = order.get("validation_deadline_at")
            if deadline.tzinfo is None:
                deadline = deadline.replace(tzinfo=timezone.utc)
            if "$lte" in deadline_filter and deadline > deadline_filter["$lte"]:
                return SimpleNamespace(modified_count=0)
            if "$gt" in deadline_filter and deadline <= deadline_filter["$gt"]:
                return SimpleNamespace(modified_count=0)
        order.update(copy.deepcopy(update["$set"]))
        return SimpleNamespace(modified_count=1)


def pending_order(minutes_ago=31):
    now = datetime.now(timezone.utc)
    return {
        "order_id": "order-1",
        "status": "VALIDATION_PENDING",
        "validation_revision": 0,
        "validation_deadline_at": now - timedelta(minutes=minutes_ago),
        "validators": [{"idAssertion": "1", "validatorAddresses": ["a", "b"]}],
        "validations": {"1": {"a": {"execution_status": "COMPLETED", "approval": "TRUE"}}},
        "validators_pending": 1,
    }


def test_expired_order_keeps_real_votes_and_rejects_late_response():
    module = load_handler()
    orders = Orders(pending_order())
    module.orders_collection = orders

    assert asyncio.run(module.expire_validation_order("order-1")) is True
    assert orders.order["status"] == "VALIDATED_AUTOMATICALLY"
    assert orders.order["validations"]["1"].keys() == {"a"}
    assert orders.order["unanswered_validations"] == [{"idAssertion": "1", "validator_id": "b"}]
    assert orders.order["validators_pending"] == 0
    assert asyncio.run(module.persist_validation_result("order-1", "1", "b", {"execution_status": "COMPLETED"})) is None
    assert asyncio.run(module.expire_validation_order("order-1")) is False


def test_last_response_closes_normally_and_cannot_be_expired():
    module = load_handler()
    orders = Orders(pending_order(minutes_ago=-1))
    module.orders_collection = orders

    status = asyncio.run(module.persist_validation_result("order-1", "1", "b", {"execution_status": "ERROR"}))
    assert status == "VALIDATED_WITH_ERRORS"
    assert orders.order["validators_pending"] == 0
    assert asyncio.run(module.expire_validation_order("order-1")) is False


def test_partial_generation_closes_with_errors_even_when_validations_succeed():
    module = load_handler()
    order = pending_order(minutes_ago=-1)
    order["generation_execution_metrics"] = {"generation_outcome": "PARTIAL", "discarded_assertion_count": 1}
    orders = Orders(order)
    module.orders_collection = orders
    status = asyncio.run(module.persist_validation_result("order-1", "1", "b", {"execution_status": "COMPLETED", "approval": "TRUE"}))
    assert status == "VALIDATED_WITH_ERRORS"
    assert orders.order["validators_pending"] == 0
    assert len(orders.order["validations"]["1"]) == 2


def test_response_after_deadline_is_not_accepted_before_the_sweep():
    module = load_handler()
    orders = Orders(pending_order())
    module.orders_collection = orders

    assert asyncio.run(module.persist_validation_result("order-1", "1", "b", {"execution_status": "COMPLETED"})) is None
    assert orders.order["validations"]["1"].keys() == {"a"}


def test_automatic_closure_audit_event_is_idempotent():
    module = load_handler()
    orders = Orders(pending_order())
    module.orders_collection = orders

    class Events:
        def __init__(self):
            self.rows = {}

        async def update_one(self, query, update, upsert=False):
            self.rows.setdefault(query["event_key"], update["$setOnInsert"])

    events = Events()
    module.events_collection = events
    assert asyncio.run(module.expire_validation_order("order-1"))
    asyncio.run(module.record_automatic_closure_event(orders.order))
    asyncio.run(module.record_automatic_closure_event(orders.order))

    assert len(events.rows) == 1
    assert orders.order["closure_event_recorded"] is True


def test_last_response_and_deadline_cannot_overwrite_each_other():
    module = load_handler()
    order = pending_order(minutes_ago=-1)

    class RacingOrders(Orders):
        async def update_one(self, query, update):
            await asyncio.sleep(0)
            return await super().update_one(query, update)

    orders = RacingOrders(order)
    module.orders_collection = orders

    async def race():
        await asyncio.gather(
            module.expire_validation_order("order-1", order["validation_deadline_at"] + timedelta(seconds=1)),
            module.persist_validation_result("order-1", "1", "b", {"execution_status": "COMPLETED"}),
        )

    asyncio.run(race())
    assert orders.order["status"] in {"VALIDATED", "VALIDATED_AUTOMATICALLY"}
    assert ("b" in orders.order["validations"]["1"]) == (orders.order["status"] == "VALIDATED")


def test_deadline_does_not_close_an_order_early():
    module = load_handler()
    orders = Orders(pending_order(minutes_ago=-1))
    module.orders_collection = orders

    assert asyncio.run(module.expire_validation_order("order-1")) is False
    assert orders.order["status"] == "VALIDATION_PENDING"


def test_legacy_order_without_deadline_is_not_expired_and_can_finish_normally():
    module = load_handler()
    order = pending_order()
    order.pop("validation_deadline_at")
    order.pop("validation_revision")
    orders = Orders(order)
    module.orders_collection = orders

    assert asyncio.run(module.expire_validation_order("order-1")) is False
    assert asyncio.run(module.persist_validation_result("order-1", "1", "b", {"execution_status": "COMPLETED"})) == "VALIDATED"
    assert orders.order["validation_revision"] == 1
    assert orders.order["validators_pending"] == 0


def test_naive_utc_date_from_mongo_can_be_expired_and_audited():
    module = load_handler()
    order = pending_order()
    order["validation_deadline_at"] = order["validation_deadline_at"].replace(tzinfo=None)
    orders = Orders(order)
    module.orders_collection = orders

    class Events:
        def __init__(self):
            self.rows = {}

        async def update_one(self, query, update, upsert=False):
            self.rows.setdefault(query["event_key"], update["$setOnInsert"])

    events = Events()
    module.events_collection = events
    assert asyncio.run(module.expire_validation_order("order-1"))
    asyncio.run(module.record_automatic_closure_event(orders.order))
    asyncio.run(module.record_late_validation("order-1", "1", "b"))
    asyncio.run(module.record_late_validation("order-1", "1", "b"))
    assert len(events.rows) == 2
    assert events.rows["order-1:validation_deadline_exceeded"]["payload"]["received_validations_count"] == 1
    assert events.rows["order-1:late_validation:1:b"]["action"] == "validation_response_late"


def test_gateway_adds_one_policy_header_to_both_publish_routes(monkeypatch):
    import gateway.main as gateway

    calls = []

    async def proxy(request, target_url, extra_headers=None):
        calls.append((target_url, extra_headers))
        return None

    monkeypatch.setattr(gateway, "proxy_request", proxy)
    identity = {"sub": "subject", "client_id": "client"}
    asyncio.run(gateway.proxy_publish_new(SimpleNamespace(), auth_payload=identity))
    asyncio.run(gateway.proxy_publish_with_assertions(SimpleNamespace(), auth_payload=identity))

    assert len(calls) == 2
    assert calls[0][1] == calls[1][1] == {
        "X-Order-Validation-Deadline-Minutes": str(gateway.ORDER_VALIDATION_DEADLINE_MINUTES)
    }


def test_phase1_order_snapshot_survives_changes_and_duplicate_out_of_order_responses():
    from common.utils.scoring import phase1_weights, phase1_weight_snapshot

    module = load_handler()

    class Config:
        weights = {"RAG_EVIDENCE_VALIDATION_LOCAL": 2}

        async def find_one(self, query):
            return {"weights": dict(self.weights)}

    class Collection(Orders):
        async def insert_one(self, doc):
            self.order = copy.deepcopy(doc)

    module.config_collection = Config()
    module.orders_collection = Collection({})
    initial = pending_order(minutes_ago=-1)
    initial.update(validations={}, validators_pending=3, validators=[{
        "idAssertion": "1", "validatorAddresses": ["a", "b", "local"]
    }])
    asyncio.run(module.save_order_doc(initial))
    module.config_collection.weights["RAG_EVIDENCE_VALIDATION_LOCAL"] = 10
    stored = module.orders_collection.order["consensus_snapshot"]["weights"]
    assert stored["RAG_EVIDENCE_VALIDATION_LOCAL"] == 2

    def entry(vote, kind, strategy=None):
        return {"execution_status": "COMPLETED", "approval": vote, **phase1_weight_snapshot(
            {"config": {"type": kind, "evidence_search_strategy": strategy}}, stored)}

    async def accept():
        assert await module.persist_validation_result("order-1", "1", "local", entry("TRUE", 3, "LOCAL")) == "VALIDATION_PENDING"
        result = module.orders_collection.order["assertion_results"]["1"]
        assert result["verdict"] == "TRUE" and result["indicators"]["provisional"]
        assert await module.persist_validation_result("order-1", "1", "local", entry("FALSE", 3, "LOCAL")) is None
        assert await module.persist_validation_result("order-1", "1", "disabled", entry("FALSE", 1)) is None
        assert await module.persist_validation_result("order-1", "1", "b", entry("FALSE", 2)) == "VALIDATION_PENDING"
        assert await module.persist_validation_result("order-1", "1", "a", entry("FALSE", 1)) == "VALIDATED"
        result = module.orders_collection.order["assertion_results"]["1"]
        assert result["reason_code"] == "TRUE_FALSE_WEIGHT_TIE"
        assert result["scores"] == {"TRUE": 2, "FALSE": 2, "UNKNOWN": 0}
        assert not result["indicators"]["provisional"]

    asyncio.run(accept())
    asyncio.run(module.save_order_doc({"order_id": "new"}))
    assert module.orders_collection.order["consensus_snapshot"]["weights"]["RAG_EVIDENCE_VALIDATION_LOCAL"] == 10


def test_phase1_automatic_closure_marks_unanswered_without_changing_votes():
    from common.utils.scoring import phase1_weights, phase1_weight_snapshot

    module = load_handler()
    order = pending_order()
    weights = phase1_weights()
    order["consensus_snapshot"] = {"version": "consensus-v3", "weights": weights}
    order["validations"]["1"]["a"].update(phase1_weight_snapshot(
        {"config": {"type": 3, "evidence_search_strategy": "LOCAL"}}, weights))
    module.orders_collection = Orders(order)
    assert asyncio.run(module.expire_validation_order("order-1"))
    result = module.orders_collection.order["assertion_results"]["1"]
    assert result["verdict"] == "TRUE"
    assert result["scores"] == {"TRUE": 2, "FALSE": 0, "UNKNOWN": 0}
    assert result["indicators"]["unanswered_count"] == 1
    assert result["indicators"]["pending_count"] == 0
    assert not result["indicators"]["provisional"]
    assert not result["indicators"]["unanimous"]


def test_fallback_weight_uses_frozen_configuration_and_order_weights():
    from common.utils.scoring import phase1_weight_snapshot, phase1_weights, frozen_effective_weight
    module = load_handler()
    weights = phase1_weights({"RAG_EVIDENCE_VALIDATION_LOCAL": 4, "RAG_EVIDENCE_VALIDATION": 1.5})
    config = {"validator_type": 3, "evidence_search_strategy": "LOCAL",
              "config": {"fallback_behaviour": "EXT_OFFICIAL_FIRST"}}
    frozen = phase1_weight_snapshot(config, weights)
    order = {"consensus_snapshot": {"weights": weights}, "consensus_validator_weights": {"v": frozen}}
    payload = {"evidence_search_response": {"effective_evidence_search_strategy": "EXT_OFFICIAL_FIRST",
               "fallback": {"applied": True, "reason": "NO_CITABLE_EVIDENCE"}}}
    resolved = module.order_validation_weight(order, "v", {}, payload)
    assert resolved["effective_weight"] == 1.5
    assert resolved["fallback_weight_applied"] is True
    assert resolved["fallback_behaviour"] == "EXT_OFFICIAL_FIRST"
    assert frozen["effective_weight"] == 4
    assert frozen_effective_weight(frozen, resolved, {}) == 1.5
    payload["evidence_search_response"]["effective_evidence_search_strategy"] = "EXT_ONLY_OFFICIAL"
    assert module.order_validation_weight(order, "v", {}, payload)["effective_weight"] == 4
    assert module.order_validation_weight(order, "v", {}, {})["effective_weight"] == 4
