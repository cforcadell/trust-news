import asyncio
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from common.llm import factory
from common.utils.kafka_delivery import project_message


MODULE_PATH = Path(__file__).resolve().parents[2] / "api" / "generate-asertions" / "main.py"
SPEC = importlib.util.spec_from_file_location("generate_assertions_main", MODULE_PATH)
generate = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(generate)


def test_openrouter_uses_the_same_strict_schema_as_other_providers(monkeypatch):
    monkeypatch.setattr(generate, "AI_PROVIDER", "openrouter")

    request = generate.build_assertions_llm_request("noticia", "model")

    assert request.json_mode is True
    assert request.response_schema == generate.get_assertions_schema()
    assert request.response_model is generate.AssertionBatch


def test_native_provider_keeps_json_schema(monkeypatch):
    monkeypatch.setattr(generate, "AI_PROVIDER", "gemini")

    request = generate.build_assertions_llm_request("noticia", "model")

    assert request.json_mode is True
    assert request.response_schema == generate.get_assertions_schema()
    assert request.response_model is generate.AssertionBatch


def test_assertion_schema_enforces_the_configured_maximum():
    assert generate.get_assertions_schema()["properties"]["assertions"]["maxItems"] == generate.MAX_ASSERTIONS


def test_prompt_lists_context_contract_and_iso_region_example():
    prompt = generate.build_assertions_prompt("noticia")

    assert "EntityRole: SUBJECT, OBJECT, SOURCE, AUTHORITY, OTHER, UNKNOWN" in prompt
    assert "TemporalType: DATE, DATE_RANGE, YEAR, PERIOD, OTHER, UNKNOWN" in prompt
    assert "CONTRATO OBLIGATORIO DE JURISDICCIÓN" in prompt
    assert '"country_code":"ES"' in prompt
    assert '"scope":"SUPRANATIONAL"' in prompt
    assert '"jurisdiction_code":"EU"' in prompt
    assert '"scope":"REGION"' in prompt
    assert "ES-CT para Catalunya" in prompt
    assert "COUNTRY no puede contener region_code" in prompt


def test_repair_prompt_contains_validation_error_and_invalid_json():
    repair_prompt = generate.build_assertions_repair_prompt(
        '{"scope":"COUNTRY","country_code":null}',
        "COUNTRY jurisdiction requires country_code",
    )

    assert "COUNTRY jurisdiction requires country_code" in repair_prompt
    assert '{"scope":"COUNTRY","country_code":null}' in repair_prompt
    assert "SOLAMENTE el JSON completo corregido" in repair_prompt
    assert "SUPRANATIONAL" in repair_prompt
    assert "Revisa todas las aserciones" in repair_prompt


def test_validation_summary_identifies_malformed_supranational_assertions_without_content():
    invalid = """{
      "assertions": [{
        "idAssertion": "assertion-1",
        "text": "Sensitive generated assertion",
        "categoryId": 10,
        "topic_code": "POLITICS_GOVERNMENT",
        "evidence_kind": "PUBLIC_STATEMENT",
        "context": {"jurisdiction": {
          "scope": "SUPRANATIONAL",
          "country_code": "ES",
          "region_code": null,
          "jurisdiction_code": "EU",
          "applicable_country_codes": []
        }}
      }]
    }"""

    issues = generate.summarize_assertion_validation(invalid)

    assert issues == [{
        "code": "JURISDICTION_CONTRACT_MISMATCH",
        "assertion_index": 0,
        "assertion_id": "assertion-1",
        "location": "assertions.0.context.jurisdiction",
        "message": "Value error, SUPRANATIONAL jurisdiction requires only jurisdiction_code",
        "jurisdiction_scope": "SUPRANATIONAL",
        "present_jurisdiction_fields": ["country_code", "jurisdiction_code"],
    }]
    assert "Sensitive generated assertion" not in str(issues)


@pytest.mark.asyncio
async def test_evaluation_trace_records_structured_repair_without_response_body(monkeypatch):
    monkeypatch.setattr(generate, "AI_PROVIDER", "gemini")
    monkeypatch.setattr(generate, "GEMINI_MODEL", "example-model")
    monkeypatch.setattr(generate, "build_assertions_llm_request", lambda text, model: object())
    monkeypatch.setattr(generate, "parse_assertions_content", lambda content, trace=None: ["assertion"])

    async def fake_completion(provider, request, repair_builder, usage_observer=None, response_parser=None):
        repair_builder('{"assertions":[]}', "invalid schema")
        if usage_observer:
            usage_observer(SimpleNamespace(usage=SimpleNamespace(model_dump=lambda **kwargs: {
                "prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120})))
        return response_parser('{"assertions": []}')

    monkeypatch.setattr(generate, "acomplete_structured_with_repair", fake_completion)
    trace = {}
    result = await generate.extract_assertions_from_text("Texto", trace=trace)
    assert result == ["assertion"]
    assert trace["status"] == "COMPLETED"
    assert trace["structured_attempts"] == 2
    assert trace["repair_used"] is True
    assert trace["assertion_count"] == 1
    assert trace["validation_issues"] == []
    assert trace["usage"] == [{"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}]
    assert trace["request_build_seconds"] >= 0
    assert trace["structured_completion_seconds"] >= 0
    assert trace["parse_seconds"] >= 0
    assert "response" not in str(trace)


def test_kafka_generation_publishes_trace_with_timing_fields(monkeypatch):
    assertion = generate.Assertion.model_validate({
        "idAssertion": "1",
        "text": "España superó los 49 millones de habitantes en 2025.",
        "categoryId": 10,
        "topic_code": "DEMOGRAPHY",
        "evidence_kind": "STATISTICAL_DATA",
        "context": {
            "locations": [], "entities": [], "temporal_context": [], "language": "es",
            "jurisdiction": {"scope": "COUNTRY", "country_code": "ES"},
        },
    })

    async def fake_extract(_text, trace=None):
        assert trace is not None
        trace.update({
            "provider": "openrouter", "model": "test-model", "temperature": 0.0,
            "config_version": 1, "structured_attempts": 1, "repair_used": False,
            "duration_seconds": 1.5, "request_build_seconds": 0.1,
            "structured_completion_seconds": 1.3, "parse_seconds": 0.01,
            "status": "COMPLETED", "assertion_count": 1, "usage": [],
        })
        return [assertion]

    class Producer:
        def __init__(self):
            self.sent = []

        async def send_and_wait(self, topic, value):
            self.sent.append((topic, value))

    monkeypatch.setenv("EVALUATION_CAPTURE_GENERATION", "true")
    monkeypatch.setattr(generate, "extract_assertions_from_text", fake_extract)
    producer = Producer()
    request = generate.GenerateAssertionsRequest(
        action="generate_assertions", order_id="order-trace",
        payload={"text": "Noticia", "validation_mode": "LIGHT"},
    )

    asyncio.run(generate.process_message_bytes(request.model_dump_json().encode(), producer))

    assert len(producer.sent) == 1
    assert producer.sent[0][0] == generate.OUTPUT_TOPIC
    response = generate.AssertionsGeneratedResponse.model_validate_json(producer.sent[0][1])
    trace = response.payload.evaluation_trace
    assert trace is not None
    assert trace.request_build_seconds == 0.1
    assert trace.structured_completion_seconds == 1.3
    assert trace.parse_seconds == 0.01


@pytest.mark.asyncio
@pytest.mark.parametrize("generation_failed", [False, True])
async def test_kafka_generation_delivery_retry_recomputes_result(monkeypatch, generation_failed):
    calls = []
    assertion = generate.Assertion.model_validate({
        "idAssertion": "1", "text": "España superó los 49 millones de habitantes en 2025.",
        "categoryId": 10, "topic_code": "DEMOGRAPHY", "evidence_kind": "STATISTICAL_DATA",
        "context": {"locations": [], "entities": [], "temporal_context": [], "language": "es",
                    "jurisdiction": {"scope": "COUNTRY", "country_code": "ES"}},
    })

    async def extract(text, trace=None):
        calls.append(text)
        if generation_failed:
            raise RuntimeError("generation error")
        return [assertion]

    class Producer:
        def __init__(self):
            self.messages = []

        async def send_and_wait(self, topic, value):
            self.messages.append(json.loads(value))
            if len(self.messages) == 1:
                raise ConnectionError("temporary publication error")

    monkeypatch.setattr(generate, "extract_assertions_from_text", extract)
    producer = Producer()
    request = generate.GenerateAssertionsRequest(
        action="generate_assertions", order_id="order-retry",
        payload={"text": "Noticia", "validation_mode": "LIGHT"},
    ).model_dump_json().encode()
    with pytest.raises(ConnectionError):
        await generate.process_message_bytes(request, producer)
    await generate.process_message_bytes(request, producer)
    assert calls == ["Noticia", "Noticia"]
    assert producer.messages[0]["order_id"] == producer.messages[1]["order_id"]
    assert producer.messages[1]["action"] == ("assertions_not_generated" if generation_failed else "assertions_generated")


def generation_candidate(identifier, category=1):
    return {"idAssertion": str(identifier), "text": f"Aserción {identifier}", "categoryId": category,
            "topic_code": "TAXATION_PUBLIC_FINANCE", "evidence_kind": "STATISTICAL_DATA",
            "context": {"locations": [], "entities": [], "temporal_context": [], "language": "es",
                        "jurisdiction": {"scope": "COUNTRY", "country_code": "ES"}}}


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["LIGHT", "BLOCKCHAIN"])
async def test_generation_discards_invalid_candidates_and_publishes_remaining(monkeypatch, mode):
    calls = []
    candidates = [generation_candidate(1), generation_candidate(2, 10),
                  generation_candidate(3), "malformed candidate"]

    async def complete(provider, request):
        calls.append(request)
        return SimpleNamespace(content=json.dumps({"assertions": candidates}), usage=None)

    monkeypatch.setattr(factory, "acomplete", complete)
    monkeypatch.setattr(generate, "AI_PROVIDER", "openrouter")
    monkeypatch.setattr(generate, "OPENROUTER_MODEL", "test-model")
    sent = []

    async def send(topic, value):
        sent.append(project_message(json.loads(value)))

    req = generate.GenerateAssertionsRequest(order_id="partial", payload={"text": "Noticia", "validation_mode": mode})
    await generate.process_message_bytes(req.model_dump_json().encode(), SimpleNamespace(send_and_wait=send))
    assert len(calls) == 1
    assert len(sent) == 1 and sent[0]["action"] == "assertions_generated"
    payload = sent[0]["payload"]
    assert [(a["assertion_id"], a["assertion_index"], a["text"]) for a in payload["assertions_document"]["assertions"]] == [
        (1, 0, "Aserción 1"), (2, 1, "Aserción 3"),
    ]
    metrics = payload["execution_metrics"]
    assert metrics["generation_outcome"] == "PARTIAL"
    assert (metrics["candidate_count"], metrics["assertion_count"], metrics["discarded_assertion_count"]) == (4, 2, 2)
    assert [(issue["assertion_index"], issue["code"]) for issue in metrics["discarded_assertions"]] == [
        (1, "TOPIC_CATEGORY_MISMATCH"), (3, "SCHEMA_VALIDATION_ERROR"),
    ]


@pytest.mark.asyncio
async def test_all_invalid_generation_repairs_once_then_reports_terminal_failure(monkeypatch):
    calls = []

    async def complete(provider, request):
        calls.append(request)
        return SimpleNamespace(content=json.dumps({"assertions": [generation_candidate(1, 10)]}), usage=None)

    monkeypatch.setattr(factory, "acomplete", complete)
    monkeypatch.setattr(generate, "AI_PROVIDER", "openrouter")
    monkeypatch.setattr(generate, "OPENROUTER_MODEL", "test-model")
    sent = []

    async def send(topic, value):
        sent.append(project_message(json.loads(value)))

    req = generate.GenerateAssertionsRequest(order_id="all-invalid", payload={"text": "Noticia", "validation_mode": "LIGHT"})
    await generate.process_message_bytes(req.model_dump_json().encode(), SimpleNamespace(send_and_wait=send))
    assert len(calls) == 2
    assert len(sent) == 1 and sent[0]["action"] == "assertions_not_generated"
    payload = sent[0]["payload"]
    assert payload["error_details"]["code"] == "NO_VALID_ASSERTIONS"
    assert payload["execution_metrics"]["discarded_assertion_count"] == 1
    assert payload["attempts"] == 2


def test_generation_limit_counts_valid_candidates_not_invalid_rows(monkeypatch):
    monkeypatch.setattr(generate, "MAX_ASSERTIONS", 2)
    trace = {}
    assertions = generate.parse_assertions_content({"assertions": [generation_candidate(1, 10),
                                                                   generation_candidate(2), generation_candidate(3), generation_candidate(4)]}, trace)
    assert [a.text for a in assertions] == ["Aserción 2", "Aserción 3"]
    assert trace["discarded_assertion_count"] == 2
    assert trace["discarded_assertions"][-1]["code"] == "ASSERTION_LIMIT_EXCEEDED"


def test_invalid_context_type_is_discarded_without_aborting_valid_rows():
    invalid = generation_candidate(2)
    invalid["context"]["jurisdiction"]["applicable_country_codes"] = 42
    trace = {}
    assertions = generate.parse_assertions_content({"assertions": [generation_candidate(1), invalid,
                                                                   generation_candidate(3)]}, trace)
    assert [a.text for a in assertions] == ["Aserción 1", "Aserción 3"]
    assert trace["discarded_assertions"][0]["code"] == "JURISDICTION_CONTRACT_MISMATCH"


@pytest.mark.asyncio
@pytest.mark.parametrize("all_invalid", [False, True])
async def test_direct_generation_preserves_partial_result_and_finalizes_quota(monkeypatch, all_invalid):
    calls = []
    candidates = [generation_candidate(1, 10)]
    if not all_invalid:
        candidates.append(generation_candidate(2))

    async def complete(provider, request):
        return SimpleNamespace(content=json.dumps({"assertions": candidates}), usage=None)

    async def quota(admin_url, client_id, step, payload, token, *, integration):
        calls.append(step)
        return {"created": True}

    monkeypatch.setattr(factory, "acomplete", complete)
    monkeypatch.setattr(generate, "AI_PROVIDER", "openrouter")
    monkeypatch.setattr(generate, "OPENROUTER_MODEL", "test-model")
    monkeypatch.setattr(generate, "integration_quota_operation", quota)
    monkeypatch.setenv("S03_ENABLED", "false")
    request = SimpleNamespace(headers={}, url=SimpleNamespace(path="/extraer"))
    if all_invalid:
        with pytest.raises(generate.HTTPException) as exc:
            await generate.extraer_texto(generate.TextoEntrada(text="Noticia"), request, "client")
        assert exc.value.status_code == 422
        assert exc.value.detail["code"] == "NO_VALID_ASSERTIONS"
        assert calls == ["reserve", "release"]
    else:
        response = await generate.extraer_texto(generate.TextoEntrada(text="Noticia"), request, "client")
        assert response.payload.execution_metrics["generation_outcome"] == "PARTIAL"
        assert len(response.payload.assertions_document.assertions) == 1
        assert calls == ["reserve", "consume"]


@pytest.mark.asyncio
async def test_generation_kafka_eligibility_skips_closed_order(monkeypatch):
    async def denied(order_id):
        assert order_id == "closed"
        return False

    async def unexpected(*args, **kwargs):
        pytest.fail("A closed order must not start another inference")

    monkeypatch.setattr(generate, "order_execution_allowed", denied)
    monkeypatch.setattr(generate, "extract_assertions_from_text", unexpected)
    request = generate.GenerateAssertionsRequest(
        order_id="closed", payload={"text": "Noticia", "validation_mode": "LIGHT"},
    ).model_dump_json().encode()
    await generate.process_message_bytes(request, None, check_execution=True)
