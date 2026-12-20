from common.models.evaluation import evaluation_policy
import os
import json
import asyncio
import logging
import math
import re
import time
import uuid
from contextlib import closing
from typing import Any, List, Optional

from aiokafka import AIOKafkaConsumer
from common.utils.kafka_delivery import BoundedKafkaProducer as AIOKafkaProducer, consumer_size_kwargs, consume_durable, runtime_journal
from fastapi import FastAPI, HTTPException, Query, Depends, Request
from common.security.engine import USER_TOKEN_HEADER, configure_route_guard, require_internal_route
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from dotenv import load_dotenv
from common.utils.logging_utils import (
    configure_single_line_json_logging,
    exception_message,
    log_event,
)

# Cargar env
load_dotenv()
os.environ.setdefault("HTTP_TIMEOUT", "120")

# Logging dinámico
log_level_str = os.getenv("LOG_LEVEL", "INFO").upper()
log_level = getattr(logging, log_level_str, logging.INFO)
configure_single_line_json_logging(log_level)
logger = logging.getLogger("generate-assertions-worker")

# Importa modelos pydantic
from common.models.async_models import (
    GenerateAssertionsRequest,
    AssertionsGeneratedResponse,
    AssertionsNotGeneratedPayload,
    AssertionsNotGeneratedResponse,
    GenerationEvaluationTrace,
    ValidationErrorDetails,
    Assertion,
    AssertionGeneratedPayload,
    TextoEntrada,
    build_assertions_document_v2,
)
from common.models.protocol_models import CATEGORY_CATALOG_PROMPT
from common.routing_taxonomy import (
    EVIDENCE_KIND_PROMPT,
    TAXONOMY_VERSION,
    TOPIC_CATEGORY_PROMPT,
    TOPIC_PROMPT,
    EntityRole,
    EntityType,
    JurisdictionScope,
    TemporalType,
)
from common.utils.quotas_client import integration_quota_operation, integration_quota_payload
from common.utils.kafka_contracts import DEFAULT_KAFKA_BOOTSTRAP, DEFAULT_TOPIC_REQUESTS_GENERATE, DEFAULT_TOPIC_RESPONSES, kafka_security_kwargs
from common.utils.llm_json import parse_model_list
from common.llm import LLMConfigurationError, LLMRequest, LLMResponseError, acomplete_structured_with_repair, parse_structured_json
from common.utils.llm_runtime import fetch_llm_runtime_override

# ============================================================
# Config / constantes (desde env)
# ============================================================
AI_PROVIDER = os.getenv("AI_PROVIDER", "mistral").lower()
log_event(
    logger,
    logging.INFO,
    "llm_provider_selected",
    provider=AI_PROVIDER,
)

# Kafka
BROKER_URL = os.getenv("KAFKA_BROKER", os.getenv("KAFKA_BOOTSTRAP", DEFAULT_KAFKA_BOOTSTRAP))
INPUT_TOPIC = os.getenv("KAFKA_INPUT_TOPIC", os.getenv("ASSERTIONS_REQUEST_TOPIC", DEFAULT_TOPIC_REQUESTS_GENERATE))
OUTPUT_TOPIC = os.getenv("KAFKA_OUTPUT_TOPIC", os.getenv("ASSERTIONS_RESPONSE_TOPIC", DEFAULT_TOPIC_RESPONSES))

# Mistral config
MISTRAL_API_URL = os.getenv("MISTRAL_API_URL", "")
MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY", "")
MISTRAL_MODEL = os.getenv("MISTRAL_MODEL", "")

# Gemini config
GEMINI_API_URL = os.getenv("GEMINI_API_URL", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "")

# OpenRouter config
OPENROUTER_API_URL = os.getenv("OPENROUTER_API_URL", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "")

ADMIN_URL = os.getenv("ADMIN_URL", "http://admin:8000")

PROMPT = os.getenv(
    "PROMPT",
    "Pendiente de Configurar "
)
PROMPT_EXTENSION = os.getenv("PROMPT_EXTENSION", "").strip()
if PROMPT_EXTENSION:
    PROMPT = PROMPT.rstrip() + "\n\n" + PROMPT_EXTENSION

TEMPERATURE = float(os.getenv("TEMPERATURE", "0.1"))
MAX_ASSERTIONS = int(os.getenv("MAX_ASSERTIONS", "20"))
LLM_CONFIG_VERSION = int(os.getenv("LLM_CONFIG_VERSION", "0"))
MAX_REPAIR_RESPONSE_CHARS = 12_000
MAX_REPAIR_ERROR_CHARS = 4_000
JURISDICTION_CONTRACT_PROMPT = (
    "CONTRATO OBLIGATORIO DE JURISDICCIÓN (usa null para códigos que no correspondan):\n"
    '- GLOBAL: {"scope":"GLOBAL","country_code":null,"region_code":null,"jurisdiction_code":null,"applicable_country_codes":[]}\n'
    '- SUPRANATIONAL (UE): {"scope":"SUPRANATIONAL","country_code":null,"region_code":null,"jurisdiction_code":"EU","applicable_country_codes":[]}\n'
    '- COUNTRY (España): {"scope":"COUNTRY","country_code":"ES","region_code":null,"jurisdiction_code":null,"applicable_country_codes":[]}\n'
    '- REGION (Catalunya): {"scope":"REGION","country_code":"ES","region_code":"ES-CT","jurisdiction_code":null,"applicable_country_codes":[]}\n'
    '- LOCAL: requiere country_code, region_code y jurisdiction_code; applicable_country_codes debe ser [].\n'
    '- UNKNOWN: usa todos los códigos en null y applicable_country_codes vacío.\n'
    "Para SUPRANATIONAL, jurisdiction_code es obligatorio y country_code/region_code deben ser null. "
    "No uses country_code=\"EU\": EU no es un país ISO 3166-1.\n"
)

def build_assertions_prompt(text: str) -> str:
    return (
        f"{PROMPT}\n\n"
        "CATEGORÍAS CANÓNICAS OBLIGATORIAS ALINEADAS CON BLOCKCHAIN:\n"
        f"{CATEGORY_CATALOG_PROMPT}\n\n"
        "El campo categoryId DEBE ser uno de esos enteros. "
        "No devuelvas un campo category, no traduzcas ni inventes categorías.\n\n"
        f"TOPIC_CODE CANÓNICO ({TAXONOMY_VERSION}):\n{TOPIC_PROMPT}\n\n"
        f"CATEGORYID PERMITIDOS PARA CADA TOPIC_CODE:\n{TOPIC_CATEGORY_PROMPT}\n\n"
        f"EVIDENCE_KIND CANÓNICO:\n{EVIDENCE_KIND_PROMPT}\n\n"
        "topic_code y evidence_kind DEBEN ser valores exactos de estas listas. "
        "Usa UNKNOWN si el texto no permite decidir y OTHER solo para un tema identificable fuera del catálogo.\n\n"
        "CONTEXTO DE VALIDACIÓN OBLIGATORIO:\n"
        "- Para cada aserción, rellena context.locations, context.entities y context.temporal_context con el contexto necesario para verificarla.\n"
        "- Marca origin=\"explicit\" cuando el dato aparece en el texto literal de la aserción.\n"
        "- Marca origin=\"inferred\" cuando el dato no aparece en la aserción pero se deduce del texto completo de la noticia.\n"
        "- Si una aserción tiene contexto explícito propio, ese contexto prima sobre cualquier contexto inferido de la noticia.\n"
        "- No inventes contexto externo al texto proporcionado; usa unknown/listas vacías si no hay base textual suficiente.\n"
        "- search_hints.search_keywords y search_hints.suggested_queries deben incorporar el contexto temporal, entidades y lugares relevantes para que un buscador externo pueda encontrar evidencias precisas.\n"
        "- Las queries sugeridas deben ser autónomas: deben poder buscarse sin leer el resto de la noticia.\n\n"
        "VALORES CANÓNICOS DEL CONTEXTO:\n"
        f"- EntityType: {', '.join(item.value for item in EntityType)}\n"
        f"- EntityRole: {', '.join(item.value for item in EntityRole)}\n"
        f"- JurisdictionScope: {', '.join(item.value for item in JurisdictionScope)}\n"
        f"- TemporalType: {', '.join(item.value for item in TemporalType)}\n"
        f"{JURISDICTION_CONTRACT_PROMPT}"
        "- region_code debe usar el código ISO 3166-2 completo (por ejemplo, ES-CT para Catalunya).\n"
        "- Si jurisdiction contiene region_code, su scope debe ser REGION; COUNTRY no puede contener region_code.\n"
        "- No uses valores fuera de estas listas ni códigos territoriales abreviados no canónicos.\n\n"
        f"Texto a analizar:\n{text}\n\n"
        f"IMPRESCINDIBLE: Devuelve como máximo {MAX_ASSERTIONS} aserciones.\n"
    )

# Timeouts / retries
HTTP_TIMEOUT = int(os.getenv("HTTP_TIMEOUT", "120"))
NUM_REINTENTOS = int(os.getenv("NUM_REINTENTOS", os.getenv("MAX_RETRIES", "3")))
MAX_RETRIES = NUM_REINTENTOS
RETRY_DELAY = float(os.getenv("RETRY_DELAY", "1.0"))

# ============================================================
# FastAPI
# ============================================================
app = FastAPI(title="Generate Assertions Worker (Typed)",
              docs_url=None if os.getenv("S03_ENABLED", "false").lower() == "true" else "/docs",
              redoc_url=None if os.getenv("S03_ENABLED", "false").lower() == "true" else "/redoc",
              openapi_url=None if os.getenv("S03_ENABLED", "false").lower() == "true" else "/openapi.json")

# ============================================================
# Admin config
# ============================================================
class AdminConfigResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    model: str
    temperature: float
    config_version: int = 0
    credentials_configured: dict[str, bool]


class AdminConfigUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Optional[str] = None
    model: Optional[str] = None
    temperature: Optional[float] = None
    config_version: Optional[int] = None


def set_runtime_env(name: str, value: Any) -> None:
    if value is None:
        return
    os.environ[name] = str(value)


def normalize_provider(value: str) -> str:
    provider = str(value or "").strip().lower()
    allowed = {"mistral", "gemini", "openrouter"}
    if provider not in allowed:
        raise HTTPException(status_code=400, detail=f"Provider desconocido: {provider}. Valores permitidos: {', '.join(sorted(allowed))}")
    return provider


def normalize_positive_int(name: str, value: int) -> int:
    try:
        parsed = int(value)
    except Exception:
        raise HTTPException(status_code=400, detail=f"{name} debe ser un entero.")
    if parsed <= 0:
        raise HTTPException(status_code=400, detail=f"{name} debe ser mayor que 0.")
    return parsed


def normalize_non_negative_float(name: str, value: float) -> float:
    try:
        parsed = float(value)
    except Exception:
        raise HTTPException(status_code=400, detail=f"{name} debe ser numerico.")
    if not math.isfinite(parsed) or parsed < 0:
        raise HTTPException(status_code=400, detail=f"{name} no puede ser negativo.")
    return parsed


def normalize_admin_config_response() -> AdminConfigResponse:
    return AdminConfigResponse(
        provider=AI_PROVIDER,
        model=current_model(),
        temperature=TEMPERATURE,
        config_version=LLM_CONFIG_VERSION,
        credentials_configured={
            "mistral": bool(MISTRAL_API_KEY),
            "gemini": bool(GEMINI_API_KEY),
            "openrouter": bool(OPENROUTER_API_KEY),
        },
    )


def current_model() -> str:
    return {
        "mistral": MISTRAL_MODEL,
        "gemini": GEMINI_MODEL,
        "openrouter": OPENROUTER_MODEL,
    }.get(AI_PROVIDER, "")


# ============================================================
# Helpers Pydantic JSON Schema
# ============================================================


class AssertionBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assertions: List[Assertion] = Field(max_length=MAX_ASSERTIONS)


def get_assertions_schema() -> dict:
    """Genera el JSON Schema cerrado que los LLM deben seguir."""
    return AssertionBatch.model_json_schema(by_alias=True)


def parse_assertions_content(content, trace: Optional[dict] = None) -> List[Assertion]:
    """Accept valid candidates independently while keeping the provider schema strict."""
    if trace is not None:
        trace.update(candidate_count=None, assertion_count=0, discarded_assertion_count=0,
                     discarded_assertions=[], discarded_diagnostics_truncated=False, generation_outcome="FAILED")
    payload = parse_structured_json(content) if isinstance(content, str) else content
    if not isinstance(payload, dict) or set(payload) != {"assertions"} or not isinstance(payload["assertions"], list):
        raise LLMResponseError("Expected an object containing an assertions array")
    candidates = payload["assertions"]
    discarded_count = 0
    issues = []

    def reject(index, item, error):
        nonlocal discarded_count
        discarded_count += 1
        if len(issues) < 32:
            if error is None:
                issues.append({"code": "ASSERTION_LIMIT_EXCEEDED", "assertion_index": index,
                               "location": f"assertions.{index}", "message": "Assertion limit reached"})
            else:
                first = error.errors(include_url=False, include_context=False, include_input=False)[0]
                first["loc"] = ("assertions", index, *first.get("loc", ()))
                issues.append(generation_validation_issue(first, candidates))

    assertions = parse_model_list(candidates, Assertion, id_field="idAssertion",
                                  on_rejected=reject, max_items=MAX_ASSERTIONS, validate_item=Assertion.to_enriched)
    assertions = [item.model_copy(update={"idAssertion": str(index + 1), "assertion_id": index + 1,
                                          "assertion_index": index}) for index, item in enumerate(assertions)]
    if trace is not None:
        trace.update(candidate_count=len(candidates), assertion_count=len(assertions),
                     discarded_assertion_count=discarded_count, discarded_assertions=issues,
                     discarded_diagnostics_truncated=discarded_count > len(issues),
                     generation_outcome=("PARTIAL" if discarded_count else "COMPLETE") if assertions else "FAILED")
    if not assertions:
        raise LLMResponseError("No valid assertions in the response: " + "; ".join(
            f"{issue['location']}: {issue['message']}" for issue in issues))
    return assertions


def build_assertions_llm_request(text: str, model: str) -> LLMRequest:
    """Build one structured request; common.llm handles provider differences."""
    return LLMRequest(
        prompt=build_assertions_prompt(text),
        model=model,
        temperature=TEMPERATURE,
        response_model=AssertionBatch,
    )


def build_assertions_repair_prompt(invalid_response: str, validation_error: str) -> str:
    """Ask the same model to repair one schema-invalid assertions response."""
    return (
        "La respuesta JSON anterior incumple el contrato Pydantic. Corrígela.\n"
        "Devuelve SOLAMENTE el JSON completo corregido, sin Markdown ni explicación. "
        "No cambies el contenido de las aserciones salvo lo necesario para cumplir el esquema.\n\n"
        f"{JURISDICTION_CONTRACT_PROMPT}\n"
        "Si el error afecta a jurisdiction, corrige cada objeto según su scope: elimina los códigos "
        "incompatibles y completa los obligatorios. Revisa todas las aserciones, no sólo la primera.\n\n"
        f"Error de validación:\n{validation_error[:MAX_REPAIR_ERROR_CHARS]}\n\n"
        "Respuesta JSON inválida a corregir:\n"
        f"{invalid_response[:MAX_REPAIR_RESPONSE_CHARS]}"
    )


def generation_validation_issue(error, assertions):
    location_parts = list(error.get("loc") or ())
    assertion_index = (location_parts[1] if len(location_parts) > 1 and location_parts[0] == "assertions"
                       and isinstance(location_parts[1], int) else None)
    assertion = assertions[assertion_index] if assertion_index is not None and 0 <= assertion_index < len(assertions) else {}
    assertion = assertion if isinstance(assertion, dict) else {}
    context = assertion.get("context")
    jurisdiction = context.get("jurisdiction") if isinstance(context, dict) else None
    jurisdiction = jurisdiction if isinstance(jurisdiction, dict) else {}
    message = str(error.get("msg") or "Schema validation failed")[:250]
    code = "SCHEMA_VALIDATION_ERROR"
    if "jurisdiction" in location_parts:
        code = "JURISDICTION_CONTRACT_MISMATCH"
    elif "is not compatible with categoryId" in message:
        code = "TOPIC_CATEGORY_MISMATCH"
        location_parts.append("categoryId")
    identifier = assertion.get("idAssertion")
    identifier = str(identifier) if isinstance(identifier, (str, int)) else ""
    scope = jurisdiction.get("scope")
    return {"code": code, "assertion_index": assertion_index,
            "assertion_id": identifier if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", identifier) else None,
            "location": (".".join(str(part) for part in location_parts) or "response")[:200], "message": message,
            "jurisdiction_scope": scope if isinstance(scope, str) and scope in {item.value for item in JurisdictionScope} else None,
            "present_jurisdiction_fields": [field for field in ("country_code", "region_code", "jurisdiction_code", "applicable_country_codes")
                                             if jurisdiction.get(field) not in (None, [], "")]}


def summarize_assertion_validation(invalid_response: str) -> list[dict[str, Any]]:
    """Return actionable schema diagnostics without retaining generated content."""
    try:
        payload = json.loads(invalid_response)
        AssertionBatch.model_validate(payload)
        return []
    except json.JSONDecodeError as exc:
        return [{
            "code": "INVALID_JSON",
            "location": f"line {exc.lineno}, column {exc.colno}",
            "message": exc.msg,
        }]
    except ValidationError as exc:
        payload = payload if isinstance(payload, dict) else {}
        assertions = payload.get("assertions") if isinstance(payload.get("assertions"), list) else []
        return [generation_validation_issue(error, assertions)
                for error in exc.errors(include_url=False, include_context=False, include_input=False)[:32]]


async def _call_configured_llm(text: str, trace: Optional[dict] = None) -> List[Assertion]:
    model = {
        "mistral": MISTRAL_MODEL,
        "gemini": GEMINI_MODEL,
        "openrouter": OPENROUTER_MODEL,
    }.get(AI_PROVIDER)
    started = time.monotonic()
    if trace is not None:
        trace.update(provider=AI_PROVIDER, model=model, temperature=TEMPERATURE,
                     config_version=LLM_CONFIG_VERSION, structured_attempts=0,
                     repair_used=False, duration_seconds=0.0, assertion_count=0)
    if not model:
        if trace is not None:
            trace.update(status="FAILED", error_type="LLMConfigurationError", generation_outcome="FAILED")
        return []
    def repair_prompt(invalid_response, validation_error):
        if trace is not None:
            trace.update(
                structured_attempts=2,
                repair_used=True,
                validation_issues=summarize_assertion_validation(invalid_response),
            )
        return build_assertions_repair_prompt(invalid_response, validation_error)
    def record_usage(response):
        if trace is not None:
            trace.setdefault("usage", []).append(
                response.usage.model_dump(mode="json") if response.usage else {}
            )
    def parse_candidates(content):
        parse_started = time.monotonic()
        try:
            return parse_assertions_content(content, trace)
        finally:
            if trace is not None:
                trace["parse_seconds"] = round((trace.get("parse_seconds") or 0) + time.monotonic() - parse_started, 6)
    try:
        phase_started = time.monotonic()
        request = build_assertions_llm_request(text, model)
        if trace is not None:
            trace["structured_attempts"] = 1
            trace["request_build_seconds"] = round(time.monotonic() - phase_started, 6)
        phase_started = time.monotonic()
        try:
            assertions = await acomplete_structured_with_repair(
                AI_PROVIDER, request, repair_prompt, usage_observer=record_usage if trace is not None else None,
                response_parser=parse_candidates,
            )
        finally:
            if trace is not None:
                trace["structured_completion_seconds"] = round(time.monotonic() - phase_started, 6)
        if trace is not None:
            trace.update(status="COMPLETED", assertion_count=len(assertions))
        return assertions
    except LLMConfigurationError as exc:
        if trace is not None:
            trace.update(status="FAILED", error_type=type(exc).__name__, generation_outcome="FAILED")
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:
        if trace is not None:
            final_response = getattr(exc, "response_content", None)
            trace.update(status="FAILED", error_type=type(exc).__name__, generation_outcome="FAILED")
            if isinstance(final_response, str):
                trace["validation_issues"] = summarize_assertion_validation(final_response)
        raise HTTPException(status_code=503, detail=exception_message(exc)) from exc
    finally:
        if trace is not None:
            trace["duration_seconds"] = round(time.monotonic() - started, 6)


# ============================================================
# Dispatch a proveedor elegido
# ============================================================
# El tipo de retorno ahora es List[Assertion]
async def extract_assertions_from_text(text: str, trace: Optional[dict] = None) -> List[Assertion]:
    return await _call_configured_llm(text, trace)


def generation_metrics(trace):
    return {key: value for key, value in (trace or {}).items() if key in {
        "provider", "model", "config_version", "duration_seconds", "request_build_seconds",
        "structured_completion_seconds", "parse_seconds", "usage", "status", "structured_attempts", "repair_used",
        "generation_outcome", "candidate_count", "assertion_count", "discarded_assertion_count",
        "discarded_assertions", "discarded_diagnostics_truncated"}}


def generation_error_details(trace, *, code=None, status_code=None):
    if code is None:
        code = ("NO_VALID_ASSERTIONS" if (trace or {}).get("candidate_count") is not None
                and (trace or {}).get("error_type") == "LLMResponseError" else "GENERATION_FAILED")
    messages = {"NO_VALID_ASSERTIONS": "No valid assertions were generated",
                "GENERATION_DOCUMENT_INVALID": "Could not build the assertions document",
                "GENERATION_FAILED": "Assertion generation failed"}
    return ValidationErrorDetails(stage="GENERATION", code=code, message=messages[code],
                                  retryable=False, status_code=status_code)


async def publish_assertions_not_generated(
    producer: AIOKafkaProducer,
    order_id: str,
    text: str,
    error: str,
    trace: Optional[dict] = None,
    evaluation=None,
    error_details: Optional[ValidationErrorDetails] = None,
):
    if trace is not None:
        trace.setdefault("provider", AI_PROVIDER)
        trace.setdefault("temperature", TEMPERATURE)
        trace.update(status="FAILED", generation_outcome="FAILED")
    evaluation_trace = None
    if trace and trace.get("status"):
        try:
            evaluation_trace = GenerationEvaluationTrace.model_validate(trace)
        except ValidationError:
            logger.warning("[%s] Generation error trace does not satisfy its contract", order_id)
    payload = AssertionsNotGeneratedPayload(
        execution_metrics=generation_metrics(trace),
        text=text,
        publisher=AI_PROVIDER,
        error=error,
        attempts=(trace or {}).get("structured_attempts", NUM_REINTENTOS),
        error_details=error_details or generation_error_details(trace),
        evaluation_trace=evaluation_trace,
    )
    response = AssertionsNotGeneratedResponse(
        action="assertions_not_generated",
        evaluation=evaluation_policy(evaluation),
        order_id=order_id,
        payload=payload,
    )
    await publish_generation_result(producer, response)
    logger.info(f"[{order_id}] Publicado assertions_not_generated en topic {OUTPUT_TOPIC}")


async def publish_generation_result(producer, response):
    msg_bytes = response.model_dump_json(exclude_none=True).encode("utf-8")
    journal = runtime_journal("generation")
    with closing(journal.db):
        # Use the same result journal for both successful and failed generation.
        # A delivery retry must reuse the response without repeating inference.
        journal.save_result(response.order_id, json.loads(msg_bytes))
    await producer.send_and_wait(OUTPUT_TOPIC, msg_bytes)



def build_generated_document(
    text: str,
    assertions: List[Assertion],
    validation_mode,
    source_url: Optional[str] = None,
    source_domain: Optional[str] = None,
):
    return build_assertions_document_v2(
        text=text,
        assertions=[a.to_enriched() if hasattr(a, "to_enriched") else a for a in assertions],
        mode=validation_mode,
        provider=AI_PROVIDER,
        model={
            "mistral": MISTRAL_MODEL,
            "gemini": GEMINI_MODEL,
            "openrouter": OPENROUTER_MODEL,
        }.get(AI_PROVIDER),
        config_version=LLM_CONFIG_VERSION,
        source_url=source_url,
        source_domain=source_domain,
    )

# ============================================================
# Procesar mensaje Kafka entrante
# ============================================================
async def process_message_bytes(message: bytes, producer: AIOKafkaProducer):
    try:
        payload_msg = json.loads(message.decode("utf-8"))
    except Exception as e:
        logger.error(f"Mensaje Kafka no JSON: {e}")
        raise

    # Validar request mínimo con Pydantic (GenerateAssertionsRequest)
    try:
        req = GenerateAssertionsRequest(**payload_msg)
    except ValidationError as e:
        logger.error(f"Request inválido (no cumple GenerateAssertionsRequest): {e}")
        raise

    journal = runtime_journal("generation")
    with closing(journal.db):
        previous = journal.result(req.order_id)
    if previous:
        await producer.send_and_wait(OUTPUT_TOPIC, json.dumps(previous).encode())
        return
    logger.info(f"[{req.order_id}] Generando aserciones (provider={AI_PROVIDER})")
    trace = {}
    
    # Llamada al LLM: ahora devuelve directamente objetos Assertion
    try:
        assertion_objs = await extract_assertions_from_text(req.payload.text, trace=trace) if trace is not None else await extract_assertions_from_text(req.payload.text)
    except HTTPException as he:
        logger.error(f"[{req.order_id}] Error LLM: {he.detail}")
        await publish_assertions_not_generated(producer, req.order_id, req.payload.text, str(he.detail), trace, req.evaluation,
                                               generation_error_details(trace, status_code=he.status_code))
        return
    except Exception as e:
        logger.exception(f"[{req.order_id}] Error inesperado extrayendo aserciones: {e}")
        await publish_assertions_not_generated(producer, req.order_id, req.payload.text, str(e), trace, req.evaluation)
        return

    # Si la lista está vacía, no hacemos nada más
    if not assertion_objs:
        logger.info(f"[{req.order_id}] No se extrajeron aserciones.")
        await publish_assertions_not_generated(
            producer,
            req.order_id,
            req.payload.text,
            "No se extrajeron aserciones.",
            trace,
            req.evaluation,
        )
        return

    # Construir respuesta tipada (AssertionsGeneratedResponse)
    try:
        assertions_document = build_generated_document(
            req.payload.text,
            assertion_objs,
            req.payload.validation_mode,
            req.payload.source_url,
            req.payload.source_domain,
        )
        log_event(
            logger,
            logging.INFO,
            "assertions_document_generated",
            provider=AI_PROVIDER,
            model={
                "mistral": MISTRAL_MODEL,
                "gemini": GEMINI_MODEL,
                "openrouter": OPENROUTER_MODEL,
            }.get(AI_PROVIDER),
            assertions=len(assertions_document.assertions),
        )
        for assertion in assertions_document.assertions:
            logger.debug(
                "[generate-asertions] assertion_id=%s categoryId=%s "
                "topic_code=%s evidence_kind=%s jurisdiction=%s entities=%s temporal=%s",
                assertion.assertion_id,
                assertion.categoryId,
                assertion.topic_code.value,
                assertion.evidence_kind.value,
                assertion.context.jurisdiction.routing_key(),
                [ent.name for ent in assertion.context.entities],
                [item.value for item in assertion.context.temporal_context],
            )
        payload = AssertionGeneratedPayload(
            execution_metrics=generation_metrics(trace),
            assertions_document=assertions_document,
            evaluation_trace=trace if trace and trace.get("status") else None,
        )
        response = AssertionsGeneratedResponse(action="assertions_generated", evaluation=req.evaluation, order_id=req.order_id, payload=payload)
    except Exception:
        logger.exception("[%s] Error constructing AssertionsGeneratedResponse", req.order_id)
        details = generation_error_details(trace, code="GENERATION_DOCUMENT_INVALID")
        await publish_assertions_not_generated(producer, req.order_id, req.payload.text, details.message,
                                               trace, req.evaluation, details)
        return

    # Enviar al topic de respuestas
    await publish_generation_result(producer, response)
    logger.info(f"[{req.order_id}] Publicado assertions_generated en topic {OUTPUT_TOPIC}")

# ============================================================
# Consumer loop Kafka
# ============================================================
async def consume_and_process():
    consumer = AIOKafkaConsumer(
        INPUT_TOPIC,
        bootstrap_servers=BROKER_URL,
        group_id="generate-assertions-group",
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        **consumer_size_kwargs(),
        **kafka_security_kwargs(),
    )
    producer = AIOKafkaProducer(bootstrap_servers=BROKER_URL, **kafka_security_kwargs())

    # Intentos de arranque (retries)
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            await consumer.start()
            await producer.start()
            logger.info("✅ Conectado a Kafka correctamente")
            break
        except Exception as e:
            logger.warning(f"⚠️ Kafka no disponible (intento {attempt}/{MAX_RETRIES}): {e}")
            if attempt == MAX_RETRIES:
                logger.exception("No se pudo conectar a Kafka después de múltiples intentos")
                raise
            await asyncio.sleep(RETRY_DELAY)

    try:
        await consume_durable(consumer, lambda value: process_message_bytes(value, producer), name="generation-inbox")
    finally:
        await consumer.stop()
        await producer.stop()
        logger.info("Kafka consumer y producer detenidos")

# ============================================================
# Quotas cons 
# ============================================================


# ============================================================
# Endpoint HTTP 
# ============================================================
@app.get("/admin/config", response_model=AdminConfigResponse, tags=["Admin"], dependencies=[Depends(require_internal_route)])
def get_admin_config():
    """Consulta la configuracion runtime del generador de aserciones."""
    return normalize_admin_config_response()


@app.put("/admin/config", tags=["Admin"], dependencies=[Depends(require_internal_route)])
async def update_admin_config(config: AdminConfigUpdate):
    """Hot-update non-secret LLM selection; credentials remain deployment-only."""
    global AI_PROVIDER, TEMPERATURE, LLM_CONFIG_VERSION
    global MISTRAL_MODEL, GEMINI_MODEL, OPENROUTER_MODEL

    new_provider = normalize_provider(config.provider) if config.provider is not None else AI_PROVIDER
    if config.model is not None and not config.model.strip():
        raise HTTPException(status_code=400, detail="MODEL no puede estar vacío")
    if config.provider is not None:
        AI_PROVIDER = new_provider
        set_runtime_env("AI_PROVIDER", AI_PROVIDER)
    if config.model is not None:
        model = config.model.strip()
        if new_provider == "mistral":
            MISTRAL_MODEL = model
            set_runtime_env("MISTRAL_MODEL", model)
        elif new_provider == "gemini":
            GEMINI_MODEL = model
            set_runtime_env("GEMINI_MODEL", model)
        else:
            OPENROUTER_MODEL = model
            set_runtime_env("OPENROUTER_MODEL", model)
    if config.temperature is not None:
        TEMPERATURE = normalize_non_negative_float("TEMPERATURE", config.temperature)
        set_runtime_env("TEMPERATURE", TEMPERATURE)
    if config.config_version is not None:
        LLM_CONFIG_VERSION = normalize_positive_int("LLM_CONFIG_VERSION", config.config_version)
        set_runtime_env("LLM_CONFIG_VERSION", LLM_CONFIG_VERSION)

    log_event(
        logger,
        logging.INFO,
        "runtime_config_updated",
        provider=AI_PROVIDER,
        model=current_model(),
        config_version=LLM_CONFIG_VERSION,
        temperature=TEMPERATURE,
    )
    return {
        "status": "ok",
        "message": "Configuracion actualizada correctamente.",
        "config": normalize_admin_config_response().model_dump(mode="json"),
    }


@app.post("/extraer", dependencies=[Depends(require_internal_route)])
async def extraer_texto(
    body: TextoEntrada,
    request: Request,
    client_id: str = Query(..., description="ID del cliente para cuotas") 
):
    endpoint_started = time.monotonic()
    integration = (os.getenv("S03_ENABLED", "false").lower() == "true"
                   and request.state.s03_call.actor_type == "integration")
    # ================================================================
    # 1️⃣ Control de Cuotas PRE-Extracción
    # ================================================================
    if integration and client_id != request.state.s03_call.quota_id:
        raise HTTPException(status_code=403, detail="Integration quota denied")
    key = request.headers.get("idempotency-key") or (None if integration else uuid.uuid4().hex)
    quota_payload = integration_quota_payload(key, "news_generation", body.model_dump(mode="json"),
                                               client_id, request.url.path)
    token = request.headers.get(USER_TOKEN_HEADER, "")
    reservation = await integration_quota_operation(
        ADMIN_URL, client_id, "reserve", quota_payload, token, integration=integration)
    if not reservation.get("created"):
        raise HTTPException(status_code=409, detail="Quota operation already submitted")
    
    quota_read_seconds = round(time.monotonic() - endpoint_started, 6)
    text = body.text
    order_id = str(uuid.uuid4())
    logger.info(f"[{order_id}] Endpoint /extraer (provider={AI_PROVIDER})")
    trace: dict[str, Any] = {}
    
    try:
        assertion_objs = await extract_assertions_from_text(text, trace=trace)
        if not assertion_objs:
            details = generation_error_details(trace, code="NO_VALID_ASSERTIONS")
            raise HTTPException(status_code=422, detail={**details.model_dump(exclude_none=True),
                                                        "execution_metrics": generation_metrics(trace)})
        assertions_document = build_generated_document(text, assertion_objs, "BLOCKCHAIN")
        payload = AssertionGeneratedPayload(assertions_document=assertions_document, execution_metrics=generation_metrics(trace))
        response = AssertionsGeneratedResponse(action="assertions_generated", order_id=order_id, payload=payload)
    except HTTPException as he:
        await integration_quota_operation(ADMIN_URL, client_id, "release", quota_payload,
                                          token, integration=integration)
        if trace.get("error_type") == "LLMResponseError" and trace.get("candidate_count") is not None:
            details = generation_error_details(trace, code="NO_VALID_ASSERTIONS", status_code=he.status_code)
            raise HTTPException(status_code=422, detail={**details.model_dump(exclude_none=True),
                                                        "execution_metrics": generation_metrics(trace)}) from he
        raise
    except Exception as e:
        await integration_quota_operation(ADMIN_URL, client_id, "release", quota_payload,
                                          token, integration=integration)
        logger.exception("Error generando aserciones")
        details = generation_error_details(trace, code="GENERATION_DOCUMENT_INVALID")
        raise HTTPException(status_code=500, detail=details.model_dump(exclude_none=True)) from e

    quota_update_started = time.monotonic()
    try:
        await integration_quota_operation(ADMIN_URL, client_id, "consume", quota_payload,
                                          token, integration=integration)
    except Exception as e:
        logger.error(f"❌ Error incrementando cuota en /extraer para {client_id}: {e}")
        raise HTTPException(status_code=503, detail="Quota unavailable") from e
    finally:
        log_event(
            logger, logging.INFO, "assertion_generation_timing",
            request_id=order_id, provider=AI_PROVIDER, model=trace.get("model"),
            assertion_count=len(assertion_objs), repair_used=trace.get("repair_used"),
            usage=trace.get("usage", []),
            quota_read_seconds=quota_read_seconds,
            request_build_seconds=trace.get("request_build_seconds"),
            structured_completion_seconds=trace.get("structured_completion_seconds"),
            parse_seconds=trace.get("parse_seconds"),
            quota_update_seconds=round(time.monotonic() - quota_update_started, 6),
            total_seconds=round(time.monotonic() - endpoint_started, 6),
        )

    return response

# ============================================================
# Startup / shutdown
# ============================================================
@app.on_event("startup")
async def startup_event():
    override = await fetch_llm_runtime_override(ADMIN_URL, "llm:generate-asertions", logger)
    if override:
        try:
            await update_admin_config(AdminConfigUpdate(**override))
            logger.info("Applied persisted LLM runtime override for generate-asertions")
        except Exception as exc:
            logger.warning("Invalid persisted LLM runtime override; using deployment defaults: %s", exc.__class__.__name__)
    # lanzar consumer en background
    asyncio.create_task(consume_and_process())
    logger.info("Background consume_and_process task started")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutdown requested")

# ============================================================
# Entrypoint (útil si arrancas este worker directamente)
# ============================================================
if os.getenv("S03_ENABLED", "false").lower() == "true":
    configure_route_guard(app, os.getenv("S03_POLICY_FILE", "/app/generate-asertions/s03-policy.json"))


if __name__ == "__main__":
    import uvicorn
    logger.info("Iniciando worker (uvicorn) - FastAPI + Kafka consumer")
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8001")),
        log_config=None,
    )
