import json

import pytest
from pydantic import BaseModel, model_validator

from common.llm import LLMRequest, LLMResponse, acomplete, acomplete_structured_with_repair, parse_structured_json
from common.llm.errors import LLMConfigurationError, LLMProviderError
from common.llm.factory import get_llm_provider
from common.llm.openrouter import OpenAICompatibleProvider, _strict_openrouter_schema
from common.llm.provider import LLMProvider


class Payload(BaseModel):
    value: int


class CountryPayload(BaseModel):
    scope: str
    country_code: str | None = None

    @model_validator(mode="after")
    def country_scope_requires_code(self):
        if self.scope == "COUNTRY" and not self.country_code:
            raise ValueError("COUNTRY jurisdiction requires country_code")
        return self


class FlakyProvider(LLMProvider):
    name = "flaky"

    def __init__(self):
        self.calls = 0

    def complete(self, request):
        raise NotImplementedError

    async def acomplete(self, request):
        self.calls += 1
        if self.calls == 1:
            raise LLMProviderError(self.name, "timeout", status_code=503)
        return LLMResponse(content='{"value": 7}', provider=self.name, model=request.model)


class InvalidThenValidProvider(FlakyProvider):
    name = "invalid-then-valid"

    async def acomplete(self, request):
        self.calls += 1
        content = "not-json" if self.calls == 1 else '{"value": 8}'
        return LLMResponse(content=content, provider=self.name, model=request.model)


class WrongShapeThenValidProvider(FlakyProvider):
    name = "wrong-shape-then-valid"

    async def acomplete(self, request):
        self.calls += 1
        content = '[]' if self.calls == 1 else '{"value": 8}'
        return LLMResponse(content=content, provider=self.name, model=request.model)


class RepairingProvider(FlakyProvider):
    name = "repairing"

    async def acomplete(self, request):
        self.calls += 1
        content = (
            '{"scope":"COUNTRY","country_code":null}'
            if self.calls == 1
            else '{"scope":"COUNTRY","country_code":"ES"}'
        )
        return LLMResponse(content=content, provider=self.name, model=request.model)


def test_provider_selection_rejects_unknown_provider():
    with pytest.raises(LLMConfigurationError):
        get_llm_provider("invented")


def test_structured_output_validates_schema():
    assert parse_structured_json("```json\n{\"value\": 4}\n```", Payload) == Payload(value=4)


@pytest.mark.asyncio
async def test_async_retry_policy(monkeypatch):
    import common.llm.factory as factory

    provider = FlakyProvider()
    monkeypatch.setitem(factory._providers, "flaky", provider)
    monkeypatch.setenv("LLM_MAX_RETRIES", "2")
    monkeypatch.setenv("LLM_RETRY_DELAY", "0")
    response = await acomplete("flaky", LLMRequest(prompt="x", model="test"))
    assert json.loads(response.content) == {"value": 7}
    assert provider.calls == 2


@pytest.mark.asyncio
async def test_json_mode_retries_invalid_structured_response(monkeypatch):
    import common.llm.factory as factory

    provider = InvalidThenValidProvider()
    monkeypatch.setitem(factory._providers, provider.name, provider)
    monkeypatch.setenv("LLM_MAX_RETRIES", "2")
    monkeypatch.setenv("LLM_RETRY_DELAY", "0")
    response = await acomplete(provider.name, LLMRequest(prompt="x", model="test", json_mode=True))
    assert parse_structured_json(response.content, Payload) == Payload(value=8)
    assert provider.calls == 2


@pytest.mark.asyncio
async def test_response_model_retries_valid_json_with_wrong_shape(monkeypatch):
    import common.llm.factory as factory

    provider = WrongShapeThenValidProvider()
    monkeypatch.setitem(factory._providers, provider.name, provider)
    monkeypatch.setenv("LLM_MAX_RETRIES", "2")
    monkeypatch.setenv("LLM_RETRY_DELAY", "0")
    response = await acomplete(
        provider.name,
        LLMRequest(
            prompt="x",
            model="test",
            response_schema=Payload.model_json_schema(),
            response_model=Payload,
        ),
    )
    assert parse_structured_json(response.content, Payload) == Payload(value=8)
    assert provider.calls == 2


@pytest.mark.asyncio
async def test_structured_repair_receives_invalid_response_and_validation_error(monkeypatch):
    import common.llm.factory as factory

    provider = RepairingProvider()
    monkeypatch.setitem(factory._providers, provider.name, provider)
    monkeypatch.setenv("LLM_MAX_RETRIES", "1")
    repair_inputs = []

    def build_repair_prompt(invalid_response, validation_error):
        repair_inputs.append((invalid_response, validation_error))
        return "repair the JSON"

    result = await acomplete_structured_with_repair(
        provider.name,
        LLMRequest(prompt="original", model="test", response_model=CountryPayload),
        build_repair_prompt,
    )

    assert result == CountryPayload(scope="COUNTRY", country_code="ES")
    assert provider.calls == 2
    assert repair_inputs[0][0] == '{"scope":"COUNTRY","country_code":null}'
    assert "COUNTRY jurisdiction requires country_code" in repair_inputs[0][1]


@pytest.mark.asyncio
async def test_failed_structured_repair_exposes_response_only_as_non_message_diagnostic(monkeypatch):
    import common.llm.factory as factory

    class InvalidRepairProvider(RepairingProvider):
        name = "invalid-repair"

        async def acomplete(self, request):
            self.calls += 1
            return LLMResponse(
                content='{"scope":"COUNTRY","country_code":null}',
                provider=self.name,
                model=request.model,
            )

    provider = InvalidRepairProvider()
    monkeypatch.setitem(factory._providers, provider.name, provider)
    monkeypatch.setenv("LLM_MAX_RETRIES", "1")

    with pytest.raises(Exception) as caught:
        await acomplete_structured_with_repair(
            provider.name,
            LLMRequest(prompt="original", model="test", response_model=CountryPayload),
            lambda invalid, error: "repair the JSON",
        )

    assert caught.value.response_content == '{"scope":"COUNTRY","country_code":null}'
    assert caught.value.response_content not in str(caught.value)


def test_openrouter_payload_requires_strict_json_schema_support():
    schema = Payload.model_json_schema()
    payload = OpenAICompatibleProvider("openrouter")._payload(
        LLMRequest(prompt="x", model="test", response_schema=schema, response_model=Payload)
    )

    assert payload["response_format"] == {
        "type": "json_schema",
        "json_schema": {"name": "Payload", "strict": True, "schema": _strict_openrouter_schema(schema)},
    }
    assert payload["provider"] == {"require_parameters": True}
    assert "temperature" not in payload


def test_openrouter_model_options_pin_route_and_reasoning_without_changing_other_models(monkeypatch):
    monkeypatch.setenv("OPENROUTER_MODEL_OPTIONS", json.dumps({"configured/model": {"provider": "provider/fp16", "reasoning_effort": "low"}}))
    provider = OpenAICompatibleProvider("openrouter")
    request = LLMRequest(prompt="x", model="configured/model", response_model=Payload)
    payload = provider._payload(request)
    assert payload["provider"] == {"require_parameters": True, "only": ["provider/fp16"], "allow_fallbacks": False}
    assert payload["reasoning"] == {"effort": "low"}
    assert payload["response_format"]["json_schema"]["strict"] is True
    fallback = provider._payload(request.model_copy(update={"model": "other/model"}))
    assert fallback["provider"] == {"require_parameters": True}
    assert "reasoning" not in fallback
    assert "provider" not in OpenAICompatibleProvider("mistral")._payload(request)


def test_openrouter_model_options_reject_invalid_configuration(monkeypatch):
    monkeypatch.setenv("OPENROUTER_MODEL_OPTIONS", '{"configured/model":{"provider":42}}')
    with pytest.raises(LLMConfigurationError, match="Invalid OPENROUTER_MODEL_OPTIONS"):
        OpenAICompatibleProvider("openrouter")._payload(LLMRequest(prompt="x", model="configured/model"))


def test_response_model_derives_the_provider_schema():
    request = LLMRequest(prompt="x", model="test", response_model=Payload)

    assert request.json_mode is True
    assert request.response_schema == Payload.model_json_schema()


def test_all_llm_consumers_import_common_layer():
    from pathlib import Path

    api = Path(__file__).resolve().parents[2] / "api"
    assert "from common.llm import" in (api / "generate-asertions" / "main.py").read_text()
    assert "from common.llm import" in (api / "validate-asertions" / "main.py").read_text()
    assert "from common.llm import" in (api / "source-router" / "app" / "classifier.py").read_text()
