from common.utils.retrieval_context import retrieval_terms
from common.jurisdiction import resolve_context_jurisdiction
from common.models.evaluation import EvaluationLevel, evaluation_policy
from common.utils.evaluation_context import evaluation_headers
from common.utils.evaluation_projection import project_evaluation, project_message
from common.utils.evaluation_artifacts import canonical_bytes
from common.utils.order_lifecycle import order_execution_allowed
from common.utils.kafka_delivery import BoundedKafkaProducer, consumer_size_kwargs, prepare_message, consume_at_least_once
import os
import json
import uuid
import logging
import asyncio
from weakref import WeakValueDictionary
import time
import math
import hashlib
import threading

from typing import List, Tuple, Optional, Dict, Any
from datetime import datetime, timezone
from hexbytes import HexBytes


import httpx
from fastapi import FastAPI, HTTPException, Depends
from common.security.engine import configure_route_guard, require_internal_route, sync_internal_headers
from dotenv import load_dotenv
from web3 import Web3
from abc import ABC, abstractmethod

from common.utils.blockchain import send_signed_tx, wait_for_receipt_blocking, send_and_wait, receipt_succeeded, require_successful_receipt, require_no_pending_transaction, validation_response_from_document, find_contract_event
from common.utils.hash_utils import hash_text_to_multihash, multihash_to_base58,multihash_to_base58_dict, uuid_to_uint256,safe_multihash_to_tuple,cid_to_multihash_tuple
from common.models.veredicto import Veredicto, Validacion
from common.models.async_models import VerifyInputModel, ValidatorAPIResponse, RAGValidatorAPIResponse,ValidatorRegistrationInput,Multihash, ValidatorConfig, ValidatorType, ValidatorStatus, LightValidationRequest, LightValidationResponse, RequestValidationRequest, ValidationCompletedResponse, ValidationMode, ValidationErrorDetails, ValidationExecutionStatus, ValidatorConfigEvent, ValidatorConfigEventPayload, EvidenceSearchStrategy, evidence_search_strategy_supported
from common.models.protocol_models import (
    AssertionsDocumentV2,
    AssertionValidationPayloadV2,
    CategoryId,
    SourceDocumentStorage,
    build_assertion_validation_payload_v2,
    build_assertions_document_v2,
)
from common.utils.kafka_contracts import DEFAULT_KAFKA_BOOTSTRAP, DEFAULT_TOPIC_LIGHT_VALIDATION_REQUESTS, DEFAULT_TOPIC_RESPONSES, kafka_security_kwargs as build_kafka_security_kwargs
from common.utils.ipfs_client import (
    upload_bytes_to_ipfs,
    upload_json_to_ipfs as upload_json_payload_to_ipfs,
    unwrap_ipfs_content,
    get_ipfs_json,
)
from common.utils.llm_json import strip_json_markdown
from common.utils.llm_runtime import fetch_llm_runtime_override
from common.llm import LLMRequest, complete, complete_structured, parse_response
from common.utils.logging_utils import configure_single_line_json_logging
from common.utils.evidence import evaluate_evidence_grounding
from common.utils.evidence_bundle import evidence_bundle_hash, evidence_bundle_hash_v2
from common.utils.validation_prompt import DEFAULT_RAG_PROMPT, format_evidences_for_prompt, local_validation_template
from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError
from common.utils.kafka_delivery import supervise_consumer, ProcessingKafkaConsumer as AIOKafkaConsumer, publish_terminal_error
AIOKafkaProducer = BoundedKafkaProducer


# =========================================================
# Cargar .env y configurar logger
# =========================================================
load_dotenv()

class ProviderModelFilter(logging.Filter):
    """
    Filtro dinámico para inyectar AI_PROVIDER y MODEL en cada log.
    """
    def filter(self, record):
        provider = globals().get("AI_PROVIDER", os.getenv("AI_PROVIDER", "mistral")).upper()
        
        validator = globals().get("ai_validator")
        if validator and hasattr(validator, "model"):
            model = validator.model
        else:
            model = os.getenv("MODEL", "unknown_model")
            
        record.provider_model = f"{provider}_{model}"
        return True

# 1. Configuramos el formato global
log_level = getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO)
configure_single_line_json_logging(log_level)

# 2. LA MAGIA AQUÍ: Inyectamos el filtro en todos los handlers raíz
for handler in logging.root.handlers:
    handler.addFilter(ProviderModelFilter())

# 3. Inicializamos nuestro logger (ya no hace falta ponerle el filtro a mano)
logger = logging.getLogger("validate-asertions")

# =========================================================
# Config blockchain y AI
# =========================================================
RPC_URL = os.getenv("RPC_URL")
BLOCKCHAIN_ENABLED = os.getenv("BLOCKCHAIN_ENABLED", "false").strip().lower() in {"1", "true", "on", "yes"}
PRIVATE_KEY = os.getenv("PRIVATE_KEY")
ACCOUNT_ADDRESS = Web3.to_checksum_address(os.getenv("ACCOUNT_ADDRESS"))
CONTRACT_ADDRESS = os.getenv("CONTRACT_ADDRESS")
CONTRACT_ABI_PATH = os.getenv("CONTRACT_ABI_PATH", "TrustNews.json")

API_URL = os.getenv("API_URL")
API_KEY = os.getenv("API_KEY")
AI_PROVIDER = os.getenv("AI_PROVIDER", "mistral").lower()
VALIDATOR_SERVICE_URL = os.getenv("VALIDATOR_SERVICE_URL", "")
DEFAULT_MEMORY_PROMPT = """Actúa como validador factual prudente.
Valida la aserción usando tu conocimiento general, el contexto de la aserción y razonamiento lógico.
El contexto con origin=explicit prima sobre el contexto con origin=inferred.
El contexto con origin=inferred ayuda a interpretar la aserción, pero no convierte una afirmación no verificable en verdadera.
No inventes información.
Si necesitas enlaces o evidencias externas para decidir y no los tienes, devuelve UNKNOWN.
Devuelve exclusivamente JSON válido:
{
  "resultado": "TRUE | FALSE | UNKNOWN",
  "descripcion": "Justificación breve y objetiva"
}"""

DEFAULT_SEARCH_PROMPT = """Actúa como validador factual con búsqueda online.
Busca evidencias actuales en Internet cuando sea necesario.
Usa el contexto de la aserción para formular la búsqueda: origin=explicit prima sobre origin=inferred, y origin=inferred se usa cuando falta contexto explícito.
Prioriza fuentes oficiales, agencias de noticias y fuentes reputadas.
Explica por qué has tomado la decisión de forma breve y objetiva.
La búsqueda se realiza dentro del proveedor y Assermetry no puede comprobar el corpus consultado.
No es obligatorio devolver fuentes. Si el proveedor expone enlaces concretos puedes incluirlos en sources, pero se tratarán como fuentes declaradas no comprobadas, nunca como evidencia documental verificada.
No inventes enlaces, citas ni atribuciones. Si no tienes información suficiente, devuelve UNKNOWN.
Devuelve exclusivamente JSON válido:
{
  "resultado": "TRUE | FALSE | UNKNOWN",
  "descripcion": "Justificación breve y objetiva"
}"""



LLM_MEMORY_VALIDATION_PROMPT = os.getenv("LLM_MEMORY_VALIDATION_PROMPT", "")
LLM_SEARCH_VALIDATION_PROMPT = os.getenv("LLM_SEARCH_VALIDATION_PROMPT", "")
RAG_EVIDENCE_VALIDATION_PROMPT = os.getenv("RAG_EVIDENCE_VALIDATION_PROMPT", "")
VALIDATOR_NAME = os.getenv("VALIDATOR_NAME", f"default-{ACCOUNT_ADDRESS}")
VALIDATOR_TYPE = ValidatorType(int(os.getenv("VALIDATOR_TYPE", str(int(ValidatorType.LLM_MEMORY_VALIDATION)))))
EVIDENCE_SEARCH_URL = os.getenv("EVIDENCE_SEARCH_URL", "http://evidence-search.apis.svc.cluster.local:8074")
EVIDENCE_SEARCH_TIMEOUT_SECONDS = float(os.getenv("EVIDENCE_SEARCH_TIMEOUT_SECONDS", "90"))
EVIDENCE_SEARCH_REQUEST_MAX_ATTEMPTS = max(1, int(os.getenv("EVIDENCE_SEARCH_REQUEST_MAX_ATTEMPTS", "2")))
EVIDENCE_SEARCH_REQUEST_BUDGET_SECONDS = max(
    EVIDENCE_SEARCH_TIMEOUT_SECONDS,
    float(os.getenv("EVIDENCE_SEARCH_REQUEST_BUDGET_SECONDS", "120")),
)
EVIDENCE_SEARCH_REQUEST_RETRY_BASE_SECONDS = max(
    0.0, float(os.getenv("EVIDENCE_SEARCH_REQUEST_RETRY_BASE_SECONDS", "0.25")),
)
EVIDENCE_SEARCH_CIRCUIT_FAILURE_THRESHOLD = max(
    1, int(os.getenv("EVIDENCE_SEARCH_CIRCUIT_FAILURE_THRESHOLD", "3")),
)
EVIDENCE_SEARCH_CIRCUIT_COOLDOWN_SECONDS = max(
    0.0, float(os.getenv("EVIDENCE_SEARCH_CIRCUIT_COOLDOWN_SECONDS", "30")),
)
SOURCE_ROUTER_URL = os.getenv("SOURCE_ROUTER_URL", "http://source-router.apis.svc.cluster.local:8075")
SOURCE_ROUTER_TIMEOUT_SECONDS = max(1.0, float(os.getenv("SOURCE_ROUTER_TIMEOUT_SECONDS", "135")))
AUTOMATIC_VALIDATOR_TYPES = {
    ValidatorType.LLM_MEMORY_VALIDATION,
    ValidatorType.LLM_SEARCH_VALIDATION,
    ValidatorType.RAG_EVIDENCE_VALIDATION,
}
VALIDATOR_ACTIVE_DATE = os.getenv("VALIDATOR_ACTIVE_DATE", datetime.now(timezone.utc).isoformat())
VALIDATOR_UPDATED_DATE = os.getenv("VALIDATOR_UPDATED_DATE", VALIDATOR_ACTIVE_DATE)
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.3"))
LLM_CONFIG_VERSION = int(os.getenv("LLM_CONFIG_VERSION", "0"))

KAFKA_BROKER = os.getenv("KAFKA_BROKER", os.getenv("KAFKA_BOOTSTRAP", DEFAULT_KAFKA_BOOTSTRAP))
KAFKA_MAX_MESSAGE_BYTES = int(os.getenv("KAFKA_MAX_MESSAGE_BYTES", str(4 * 1024 * 1024)))
KAFKA_USERNAME = os.getenv("KAFKA_USERNAME", "app")
KAFKA_PASSWORD = os.getenv("KAFKA_PASSWORD", "")
KAFKA_SECURITY_PROTOCOL = os.getenv("KAFKA_SECURITY_PROTOCOL", "SSL")
KAFKA_MECHANISM = os.getenv("KAFKA_MECHANISM", "PLAIN")
TOPIC_LIGHT_VALIDATION_REQUESTS = os.getenv("TOPIC_LIGHT_VALIDATION_REQUESTS", DEFAULT_TOPIC_LIGHT_VALIDATION_REQUESTS)
TOPIC_RESPONSES = os.getenv("TOPIC_RESPONSES", os.getenv("KAFKA_RESPONSE_TOPIC", DEFAULT_TOPIC_RESPONSES))
light_consumer: Optional[AIOKafkaConsumer] = None
light_producer: Optional[AIOKafkaProducer] = None
_evidence_search_circuit_lock = threading.Lock()
_evidence_search_circuit = {"failures": 0, "open_until": 0.0}

# =========================================================
# Parsear categorías
# =========================================================
try:
    VALIDATOR_CATEGORIES = json.loads(os.getenv("VALIDATOR_CATEGORIES", "[]"))
    VALIDATOR_CATEGORIES = TypeAdapter(List[CategoryId]).validate_python(VALIDATOR_CATEGORIES)
except Exception:
    VALIDATOR_CATEGORIES = []

# =========================================================
# Pydantic models
# =========================================================


class AdminConfigResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    model: str
    temperature: float
    config_version: int
    categories: List[CategoryId]
    validator_type: int
    validator_type_name: str
    evidence_search_strategy: Optional[EvidenceSearchStrategy]
    account_address: str
    credentials_configured: dict[str, bool]

class AdminConfigUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Optional[str] = None
    model: Optional[str] = None
    temperature: Optional[float] = None
    config_version: Optional[int] = None

# =========================================================
# AI Validators
# =========================================================
class AIValidator(ABC):
    @abstractmethod
    def verificar_asercion(self, texto: str, contexto: Optional[str] = None, evidences: Optional[List[Dict[str, Any]]] = None) -> BaseModel:
        pass


class SourceRouterRequestError(RuntimeError):
    def __init__(self, cause: Exception, *, code: str | None = None, retryable: bool | None = None):
        self.response = getattr(cause, "response", None)
        self.status_code = getattr(cause, "status_code", None) or getattr(self.response, "status_code", None)
        self.detail = getattr(cause, "detail", None)
        self.code = code
        self.retryable = retryable
        super().__init__(str(cause) or cause.__class__.__name__)


class EvidenceSearchRequestError(RuntimeError):
    def __init__(self, cause: Exception, evidence_response: Optional[Dict[str, Any]] = None):
        self.response = getattr(cause, "response", None)
        self.status_code = getattr(cause, "status_code", None) or getattr(self.response, "status_code", None)
        self.detail = getattr(cause, "detail", None)
        self.evidence_response = evidence_response
        super().__init__(str(cause) or cause.__class__.__name__)


def is_automatic_validator() -> bool:
    return VALIDATOR_TYPE in AUTOMATIC_VALIDATOR_TYPES


def uses_evidence_search() -> bool:
    return VALIDATOR_TYPE == ValidatorType.RAG_EVIDENCE_VALIDATION


def uses_online_search() -> bool:
    return VALIDATOR_TYPE == ValidatorType.LLM_SEARCH_VALIDATION


def selected_validation_prompt() -> str:
    if VALIDATOR_TYPE == ValidatorType.LLM_SEARCH_VALIDATION:
        return LLM_SEARCH_VALIDATION_PROMPT
    if VALIDATOR_TYPE == ValidatorType.RAG_EVIDENCE_VALIDATION:
        if os.getenv("EVIDENCE_SEARCH_STRATEGY", "").strip().upper() == EvidenceSearchStrategy.LOCAL.value:
            return local_validation_template(RAG_EVIDENCE_VALIDATION_PROMPT)
        return RAG_EVIDENCE_VALIDATION_PROMPT
    return LLM_MEMORY_VALIDATION_PROMPT


def current_evidence_search_strategy() -> Optional[EvidenceSearchStrategy]:
    if not uses_evidence_search():
        return None
    raw = str(os.getenv("EVIDENCE_SEARCH_STRATEGY", "") or "").strip().upper()
    if not raw:
        raise RuntimeError("EVIDENCE_SEARCH_STRATEGY is required for RAG_EVIDENCE_VALIDATION")
    try:
        return EvidenceSearchStrategy(raw)
    except ValueError as exc:
        allowed = ", ".join(strategy.value for strategy in EvidenceSearchStrategy)
        raise RuntimeError(f"EVIDENCE_SEARCH_STRATEGY invalido: {raw}. Valores permitidos: {allowed}") from exc


def ensure_evidence_strategy_supported(validator_type: ValidatorType, strategy: Optional[EvidenceSearchStrategy]) -> None:
    if validator_type == ValidatorType.RAG_EVIDENCE_VALIDATION and not evidence_search_strategy_supported(validator_type, strategy):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "RAG_EVIDENCE_STRATEGY_REQUIRED",
                "message": "RAG_EVIDENCE_VALIDATION requires an evidence search strategy.",
            },
        )
    if validator_type != ValidatorType.RAG_EVIDENCE_VALIDATION and strategy is not None:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "EVIDENCE_STRATEGY_UNSUPPORTED_VALIDATOR_TYPE",
                "message": "Evidence search strategies are only valid for RAG_EVIDENCE_VALIDATION validators.",
            },
        )


def set_runtime_env(name: str, value: Any) -> None:
    if value is None:
        return
    os.environ[name] = str(value)


def normalize_validator_type(value: int) -> ValidatorType:
    try:
        return ValidatorType(int(value))
    except Exception:
        allowed = ", ".join(f"{int(v)}={v.name}" for v in ValidatorType)
        raise HTTPException(status_code=400, detail=f"VALIDATOR_TYPE inválido: {value}. Valores permitidos: {allowed}")


def reload_blockchain_client() -> None:
    global w3, contract
    w3 = Web3(Web3.HTTPProvider(RPC_URL))
    with open(CONTRACT_ABI_PATH, "r", encoding="utf-8") as fh:
        artifact = json.load(fh)
    abi = artifact.get("abi", artifact)
    contract = w3.eth.contract(address=Web3.to_checksum_address(CONTRACT_ADDRESS), abi=abi)
    logger.info(f"Conectado a blockchain: {w3.is_connected()} - Account: {ACCOUNT_ADDRESS} - Contract: {CONTRACT_ADDRESS}")


def normalize_account_address(value: str) -> str:
    try:
        return Web3.to_checksum_address(value)
    except Exception:
        raise HTTPException(status_code=400, detail="ACCOUNT_ADDRESS inválido.")


def normalize_admin_config_response() -> AdminConfigResponse:
    return AdminConfigResponse(
        provider=AI_PROVIDER,
        model=ai_validator.model if ai_validator else os.getenv("MODEL", "none"),
        temperature=TEMPERATURE,
        config_version=LLM_CONFIG_VERSION,
        categories=VALIDATOR_CATEGORIES,
        validator_type=int(VALIDATOR_TYPE),
        validator_type_name=VALIDATOR_TYPE.name,
        evidence_search_strategy=current_evidence_search_strategy(),
        account_address=ACCOUNT_ADDRESS,
        credentials_configured={
            AI_PROVIDER: bool(os.getenv(f"{AI_PROVIDER.upper()}_API_KEY") or API_KEY),
        },
    )


def normalize_assertion_input(texto: Any, contexto: Optional[str] = None) -> Tuple[str, Optional[str]]:
    if isinstance(texto, dict):
        metadata = texto.get("metadata") or {}
        text_value = texto.get("text") or texto.get("assertion_text") or ""
        return str(text_value), contexto or json.dumps(metadata, ensure_ascii=False)
    return str(texto or ""), contexto



def build_prompt_content(texto: Any, contexto: Optional[str] = None, evidences: Optional[List[Dict[str, Any]]] = None) -> str:
    assertion_text, context_text = normalize_assertion_input(texto, contexto)
    parts = [selected_validation_prompt()]
    if context_text:
        parts.append(f"Contexto de la noticia:\n{context_text}")
    if VALIDATOR_TYPE == ValidatorType.RAG_EVIDENCE_VALIDATION:
        parts.append(f"Evidencias proporcionadas:\n{format_evidences_for_prompt(evidences)}")
    parts.append(f"Aserción a validar:\n{assertion_text}")
    return "\n\n".join(parts)



def payload_context_for_prompt(payload_v2: AssertionValidationPayloadV2) -> str:
    return json.dumps({
        "mode": payload_v2.mode,
        "post_id": payload_v2.post_id,
        "assertion": payload_v2.assertion.model_dump(mode="json"),
        "source_document": payload_v2.source_document.model_dump(mode="json"),
    }, ensure_ascii=False)


class ValidationExecutionFailure(Exception):
    def __init__(self, stage: str, cause: Exception, evidences: List[Dict[str, Any]], evidence_response: Optional[Dict[str, Any]]):
        super().__init__(str(cause))
        self.stage = stage
        self.cause = cause
        self.evidences = evidences
        self.evidence_response = evidence_response


def has_citable_evidence(evidences: List[Dict[str, Any]]) -> bool:
    """A RAG verdict can only be requested when a citable context was delivered."""
    return any(
        context.get("citation_eligible") is True
        for evidence in evidences if isinstance(evidence, dict)
        for context in evidence.get("contexts") or [] if isinstance(context, dict)
    )


def no_citable_evidence_result(payload_v2: AssertionValidationPayloadV2) -> tuple[Validacion, str, Dict[str, Any]]:
    """Create the deterministic abstention used when retrieval produced no citable context."""
    issue = {
        "code": "NO_CITABLE_EVIDENCE",
        "message": "Evidence Search no entregó contextos citables al validador RAG.",
    }
    extras: Dict[str, Any] = {
        "confidence": "LOW",
        "sources": [],
        "sources_declared": [],
        "evidence_used": [],
        "evidence_validation": {
            "status": "NOT_REQUIRED",
            "basis": "NO_CITABLE_EVIDENCE",
            "original_verdict": "UNKNOWN",
            "effective_verdict": "UNKNOWN",
            "claimed_count": 0,
            "verified_count": 0,
            "rejected_count": 0,
            "issues": [issue],
        },
    }
    if capture_evaluation_for_payload(payload_v2):
        extras["evaluation_citation_trace"] = {"claims": [], "issues": [issue]}
    return (
        Validacion.UNKNOWN,
        "No se llamó al LLM: Evidence Search no entregó contextos citables para validar la afirmación.",
        extras,
    )


def router_no_source_result(payload_v2: AssertionValidationPayloadV2) -> tuple[Validacion, str, Dict[str, Any]]:
    """Create the deterministic abstention used when required local routing has no result."""
    issue = {
        "code": "ROUTER_NO_SOURCE",
        "message": "Source Router no entregó dominios elegibles para la búsqueda local.",
    }
    extras: Dict[str, Any] = {
        "confidence": "LOW",
        "sources": [],
        "sources_declared": [],
        "evidence_used": [],
        "evidence_validation": {
            "status": "NOT_REQUIRED",
            "basis": "ROUTER_NO_SOURCE",
            "original_verdict": "UNKNOWN",
            "effective_verdict": "UNKNOWN",
            "claimed_count": 0,
            "verified_count": 0,
            "rejected_count": 0,
            "issues": [issue],
        },
    }
    if capture_evaluation_for_payload(payload_v2):
        extras["evaluation_citation_trace"] = {"claims": [], "issues": [issue]}
    return (
        Validacion.UNKNOWN,
        "No se llamó a Evidence Search ni al LLM: Source Router no entregó dominios elegibles.",
        extras,
    )


def evaluation_citation_claims(claimed_evidence: Any, canonical_evidence: Any) -> list[Dict[str, Any]]:
    """Build evaluation citations with server-resolved IDs without masking claims."""
    canonical_by_context = {
        str(item.get("context_id")): item
        for item in canonical_evidence if isinstance(item, dict) and item.get("context_id")
    } if isinstance(canonical_evidence, list) else {}
    claims: list[Dict[str, Any]] = []
    for item in claimed_evidence if isinstance(claimed_evidence, list) else []:
        if not isinstance(item, dict):
            claims.append({"invalid_item_type": type(item).__name__})
            continue
        context_id = item.get("context_id")
        canonical = canonical_by_context.get(str(context_id)) if context_id else None
        source_id = item.get("source_id")
        # The RAG contract asks the model for context_id only. Fill the missing
        # source_id from the server-owned canonical evidence, but retain any
        # non-empty model-provided ID so invented IDs remain diagnosable.
        if not source_id and canonical:
            source_id = canonical.get("source_id")
        claims.append({
            "source_id": source_id,
            "context_id": context_id,
            "supports": item.get("supports"),
        })
    return claims


def validation_error_details(failure: ValidationExecutionFailure) -> ValidationErrorDetails:
    cause = failure.cause
    original_cause = cause
    while isinstance(getattr(original_cause, "__cause__", None), Exception):
        original_cause = original_cause.__cause__
    response = getattr(cause, "response", None)
    status_code = getattr(cause, "status_code", None) or getattr(response, "status_code", None)
    detail = getattr(cause, "detail", None)
    if detail is None and response is not None:
        try:
            detail = response.json().get("detail")
        except Exception:
            detail = getattr(response, "text", None)
    if detail is not None:
        message = json.dumps(detail, ensure_ascii=False) if isinstance(detail, (dict, list)) else str(detail)
    else:
        message = str(cause) or cause.__class__.__name__

    if failure.stage == "SOURCE_ROUTER" and getattr(cause, "code", None):
        code = cause.code
    elif failure.stage == "SOURCE_ROUTER" and isinstance(detail, dict) and detail.get("code") == "SOURCE_ROUTER_TIMEOUT":
        code = "SOURCE_ROUTER_TIMEOUT"
    elif failure.stage == "SOURCE_ROUTER" and isinstance(original_cause, httpx.TimeoutException):
        code = "SOURCE_ROUTER_TIMEOUT"
    elif failure.stage == "SOURCE_ROUTER" and status_code:
        code = f"SOURCE_ROUTER_HTTP_{status_code}"
    elif failure.stage == "SOURCE_ROUTER":
        code = "SOURCE_ROUTER_FAILED"
    elif failure.stage == "EVIDENCE_SEARCH" and status_code:
        code = f"EVIDENCE_SEARCH_HTTP_{status_code}"
    elif failure.stage == "EVIDENCE_SEARCH" and isinstance(cause, httpx.TimeoutException):
        code = "EVIDENCE_SEARCH_TIMEOUT"
    elif failure.stage == "EVIDENCE_SEARCH":
        code = "EVIDENCE_SEARCH_FAILED"
    elif failure.stage == "LLM_REQUEST" and status_code:
        code = f"LLM_HTTP_{status_code}"
    elif failure.stage == "LLM_RESPONSE_PARSE":
        code = "LLM_INVALID_RESPONSE"
    else:
        code = "VALIDATION_EXECUTION_ERROR"
    retryable = (
        isinstance(original_cause, (httpx.TimeoutException, httpx.NetworkError))
        or status_code in {408, 429}
        or bool(status_code and status_code >= 500)
        or getattr(cause, "retryable", False) is True
    )
    return ValidationErrorDetails(
        stage=failure.stage,
        code=code,
        message=message,
        retryable=retryable,
        status_code=status_code,
    )


def validate_payload_v2(payload_v2: AssertionValidationPayloadV2, original_text: str = "") -> tuple[Validacion, str, Dict[str, Any], Optional[Dict[str, Any]]]:
    if not is_automatic_validator() or ai_validator is None:
        raise RuntimeError(f"Validator type {VALIDATOR_TYPE.name} does not execute automatic LLM validation")
    logger.info(f"[validate-asertions] received assertion-validation-payload-v2 mode={payload_v2.mode} assertion_id={payload_v2.assertion.assertion_id}")
    try:
        retrieval_payload = payload_v2
        if original_text and current_evidence_search_strategy() == EvidenceSearchStrategy.LOCAL:
            retrieval_payload = payload_v2.model_copy(deep=True)
            assertion = retrieval_payload.assertion
            terms = retrieval_terms(assertion.model_dump(mode="json"), original_text)
            assertion.search_hints.search_keywords = terms
        evidences, evidence_response = fetch_evidences_for_payload(retrieval_payload)
    except SourceRouterRequestError as exc:
        raise ValidationExecutionFailure("SOURCE_ROUTER", exc, [], None) from exc
    except EvidenceSearchRequestError as exc:
        raise ValidationExecutionFailure("EVIDENCE_SEARCH", exc, [], exc.evidence_response) from exc
    except Exception as exc:
        raise ValidationExecutionFailure("EVIDENCE_SEARCH", exc, [], None) from exc
    if evidence_response is not None:
        evidence_response["validator_input_evidence_bundle_hash"] = evidence_bundle_hash(evidences)
        evidence_response["validator_input_evidence_bundle_hash_v2"] = evidence_bundle_hash_v2(evidences)
        prompt_context = payload_context_for_prompt(payload_v2)
        evidence_response["validator_input"] = {
            "context": prompt_context,
            "response_schema_hash": hashlib.sha256(json.dumps(RAGValidatorAPIResponse.model_json_schema(), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest(),
            "prompt_hash": hashlib.sha256(build_prompt_content(payload_v2.assertion.text, prompt_context, evidences).encode("utf-8")).hexdigest(),
            "prompt_template_hash": hashlib.sha256(selected_validation_prompt().encode("utf-8")).hexdigest(),
        }
        logger.info("evidence_handoff assertion_id=%s retrieval_hash=%s validator_input_hash=%s",
                    payload_v2.assertion.assertion_id, evidence_response.get("evidence_bundle_hash"),
                    evidence_response["validator_input_evidence_bundle_hash"])
    if (uses_evidence_search()
            and evidence_response is not None
            and evidence_response.get("search_skipped") == "no_eligible_local_sources"):
        logger.info(
            "[validate-asertions] downstream_skipped=true reason=ROUTER_NO_SOURCE assertion_id=%s",
            payload_v2.assertion.assertion_id,
        )
        verdict, description, extras = router_no_source_result(payload_v2)
        return verdict, description, extras, evidence_response
    if uses_evidence_search() and not has_citable_evidence(evidences):
        logger.info(
            "[validate-asertions] llm_skipped=true reason=NO_CITABLE_EVIDENCE assertion_id=%s",
            payload_v2.assertion.assertion_id,
        )
        verdict, description, extras = no_citable_evidence_result(payload_v2)
        return verdict, description, extras, evidence_response
    try:
        if isinstance(ai_validator, ConfiguredAIValidator):
            result_text, llm_usage, resolved_model = ai_validator.verificar_asercion_con_uso(
                payload_v2.assertion.text, payload_context_for_prompt(payload_v2), evidences)
        else:
            result_text = ai_validator.verificar_asercion(
                payload_v2.assertion.text, payload_context_for_prompt(payload_v2), evidences)
            llm_usage, resolved_model = None, None
    except Exception as exc:
        raise ValidationExecutionFailure("LLM_REQUEST", exc, evidences, evidence_response) from exc
    try:
        verdict, description, extras = parse_validator_api_response(result_text)
    except Exception as exc:
        raise ValidationExecutionFailure("LLM_RESPONSE_PARSE", exc, evidences, evidence_response) from exc
    if llm_usage is not None:
        extras["llm_usage"] = llm_usage
    if resolved_model:
        extras["resolved_model"] = resolved_model

    # A prompt is not a security boundary: verify documentary citations on the
    # server and never infer that every retrieved source was used by the model.
    # Only RAG has a server-retrieved corpus. Online-search validators are a
    # useful provider signal, but their private search trace is not documentary
    # evidence that this service can verify.
    documentary_validator = uses_evidence_search()
    declared_sources = extras.get("sources") or []
    claimed_evidence = extras.get("evidence_used") or []
    if uses_online_search():
        claimed_evidence = declared_sources
    elif not documentary_validator:
        claimed_evidence = claimed_evidence or declared_sources
    grounding = evaluate_evidence_grounding(
        verdict,
        claimed_evidence,
        evidences,
        require_grounding=documentary_validator,
        non_documentary_basis=(
            "PROVIDER_SEARCH_UNVERIFIED" if uses_online_search() else "MODEL_KNOWLEDGE"
        ),
    )
    extras["sources"] = []
    extras["sources_declared"] = declared_sources if uses_online_search() else []
    extras["evidence_used"] = grounding["evidence_used"]
    extras["evidence_validation"] = grounding["validation"]
    if capture_evaluation_for_payload(payload_v2):
        extras["evaluation_citation_trace"] = {
            "claims": evaluation_citation_claims(claimed_evidence, grounding["evidence_used"]),
            "issues": grounding["validation"].get("issues", []),
        }
    effective_verdict = Validacion[grounding["effective_verdict"]]
    if effective_verdict == Validacion.UNKNOWN and verdict in {Validacion.TRUE, Validacion.FALSE}:
        extras["evidence_validation"].update({
            "original_description": description,
            "claimed_evidence": claimed_evidence,
            "provided_evidence_text": format_evidences_for_prompt(evidences),
        })
        description = (
            f"La IA respondió {verdict.name}, pero su cita no ha podido verificarse "
            "como soporte de la decisión. Este resultado no cuenta como voto "
            "decisivo en el consenso documental. "
            f"Se proporcionaron {len(evidences)} fuentes al modelo. "
            f"Justificación original de la IA: {description}"
        )
        logger.warning(
            "[validate-asertions] unsupported_documentary_verdict=true "
            f"assertion_id={payload_v2.assertion.assertion_id} "
            f"original_verdict={verdict.name} "
            f"issues={grounding['validation'].get('issues', [])}"
        )
    verdict = effective_verdict
    return verdict, description, extras, evidence_response

def openrouter_model_for_current_type(model: str) -> str:
    if uses_online_search() and not model.endswith(":online"):
        return f"{model}:online"
    return model


def current_fallback_behaviour() -> str:
    value = os.getenv("FALLBACK_BEHAVIOUR", "EXT_ONLY_OFFICIAL").strip().upper()
    if value not in {"EXT_ONLY_OFFICIAL", "EXT_OFFICIAL_FIRST", "DISABLED"}:
        raise ValueError(f"Invalid FALLBACK_BEHAVIOUR: {value}")
    return value


def current_evidence_search_policy() -> Dict[str, Any]:
    strategy = current_evidence_search_strategy()
    ensure_evidence_strategy_supported(VALIDATOR_TYPE, strategy)
    policy = {
        "strategy": strategy.value,
        "max_domains": int(os.getenv("EVIDENCE_SEARCH_MAX_DOMAINS", "8")),
        "max_results": int(os.getenv("EVIDENCE_SEARCH_MAX_SOURCES", "5")),
        "max_queries": int(os.getenv("EVIDENCE_SEARCH_MAX_QUERIES", "2")),
        "preferred_sources": [],
    }
    return policy




def source_route_payload(payload_v2: AssertionValidationPayloadV2) -> Dict[str, Any]:
    assertion = payload_v2.assertion
    entities = getattr(assertion.context, "entities", []) or []
    hints = getattr(assertion, "search_hints", None)
    search_terms = []
    if hints is not None:
        search_terms.extend(getattr(hints, "search_keywords", []) or [])
        search_terms.extend(getattr(hints, "suggested_queries", []) or [])
    if getattr(assertion, "text", ""):
        search_terms = retrieval_terms(assertion.model_dump(mode="json"))
        entities = sorted(entities, key=lambda e: (-e.confidence, e.name.casefold()))
    effective_jurisdiction = resolve_context_jurisdiction(
        assertion.context.jurisdiction, getattr(assertion.context, "locations", []))
    if effective_jurisdiction is not assertion.context.jurisdiction:
        logger.info("Routing jurisdiction resolved original=%s effective=%s method=EXPLICIT_LOCATION",
                    assertion.context.jurisdiction.routing_key(), effective_jurisdiction.routing_key())
    return {
        "topic_code": assertion.topic_code.value,
        "evidence_kind": assertion.evidence_kind.value,
        "jurisdiction": effective_jurisdiction.model_dump(mode="json"),
        "language": assertion.context.language,
        "discovery_context": {
            "claim_text": str(getattr(assertion, "text", "") or "")[:6000],
            "source_entity_terms": [str(e.name) for e in entities
                if getattr(getattr(e, "role", None), "value", getattr(e, "role", None)) == "SOURCE"][:5],
            "entity_terms": [str(entity.name) for entity in entities if str(getattr(entity, "name", "")).strip()][:5],
            "search_terms": [str(value) for value in search_terms if str(value).strip()][:6],
        },
    }


def evaluation_headers_for_payload(payload_v2: AssertionValidationPayloadV2) -> Dict[str, str]:
    policy = evaluation_policy(getattr(getattr(payload_v2, "correlation", None), "evaluation", None))
    if policy.level == EvaluationLevel.OFF and policy.cache_mode == "WARM" and policy.run_id is None:
        return {}
    headers = evaluation_headers(policy)
    order_id = getattr(getattr(payload_v2, "correlation", None), "order_id", None)
    if order_id:
        headers["X-Evaluation-Order-ID"] = str(order_id)
    return headers


def capture_evaluation_for_payload(payload_v2):
    return evaluation_policy(getattr(getattr(payload_v2, "correlation", None), "evaluation", None)).level != EvaluationLevel.OFF


def resolve_local_sources(payload_v2: AssertionValidationPayloadV2) -> tuple[List[Dict[str, Any]], Dict[str, Any]]:
    logger.info("[validate-asertions] validator_type=RAG_EVIDENCE_VALIDATION calling source-router before evidence-search")
    try:
        request_options = {"timeout": SOURCE_ROUTER_TIMEOUT_SECONDS}
        headers = evaluation_headers_for_payload(payload_v2)
        headers.update(sync_internal_headers("assermetry-source-router"))
        if os.getenv("S03_ENABLED", "false").lower() == "true":
            request_options["verify"] = os.getenv("S03_CA_FILE") or True
        if headers:
            request_options["headers"] = headers
        response = httpx.post(
            f"{SOURCE_ROUTER_URL.rstrip('/')}/routes/resolve",
            json=source_route_payload(payload_v2),
            **request_options,
        )
        response.raise_for_status()
        route = response.json()
    except Exception as exc:
        raise SourceRouterRequestError(exc) from exc
    if not isinstance(route, dict) or not isinstance(route.get("sources"), list):
        raise SourceRouterRequestError(ValueError("Source Router returned an invalid response"), code="SOURCE_ROUTER_INVALID_RESPONSE")
    if not route.get("sources") and route.get("diagnostic_code") in {
        "CLASSIFICATION_FAILED", "CLASSIFICATION_PARTIAL", "CLASSIFICATION_TIMEOUT",
    }:
        diagnostic = route["diagnostic_code"]
        raise SourceRouterRequestError(
            RuntimeError(f"Source Router returned {diagnostic} without eligible sources"),
            code=f"SOURCE_ROUTER_{diagnostic}",
            retryable=diagnostic == "CLASSIFICATION_TIMEOUT",
        )
    return route.get("sources") or [], route


class EvidenceSearchCircuitOpenError(RuntimeError):
    """The local process is temporarily shedding a repeatedly failing dependency."""


def _is_retryable_evidence_search_error(exc: Exception) -> bool:
    response = getattr(exc, "response", None)
    status_code = getattr(response, "status_code", None)
    return isinstance(exc, (httpx.TimeoutException, httpx.NetworkError)) or (
        isinstance(status_code, int) and (status_code in {408, 429} or status_code >= 500)
    )


def _evidence_search_circuit_is_open(now: float) -> bool:
    with _evidence_search_circuit_lock:
        return _evidence_search_circuit["open_until"] > now


def _record_evidence_search_success() -> None:
    with _evidence_search_circuit_lock:
        _evidence_search_circuit.update(failures=0, open_until=0.0)


def _record_evidence_search_failure(now: float) -> None:
    with _evidence_search_circuit_lock:
        failures = _evidence_search_circuit["failures"] + 1
        _evidence_search_circuit["failures"] = failures
        if failures >= EVIDENCE_SEARCH_CIRCUIT_FAILURE_THRESHOLD:
            _evidence_search_circuit["open_until"] = now + EVIDENCE_SEARCH_CIRCUIT_COOLDOWN_SECONDS


def request_evidence_search(request_payload: Dict[str, Any], headers: Dict[str, str], deadline: Optional[float] = None) -> Dict[str, Any]:
    """Call Evidence Search with a bounded retry budget and local circuit breaker.

    The budget covers all HTTP attempts and backoff.  This prevents a transient
    upstream outage from making every queued validation wait for a full timeout.
    """
    started_at = time.monotonic()
    deadline = min(deadline, started_at + EVIDENCE_SEARCH_REQUEST_BUDGET_SECONDS) if deadline is not None else started_at + EVIDENCE_SEARCH_REQUEST_BUDGET_SECONDS
    attempts = 0
    last_error = None
    while attempts < EVIDENCE_SEARCH_REQUEST_MAX_ATTEMPTS:
        now = time.monotonic()
        if _evidence_search_circuit_is_open(now):
            raise EvidenceSearchCircuitOpenError("Evidence Search circuit is open after repeated retryable failures")
        remaining = deadline - now
        if remaining <= 0:
            break
        attempts += 1
        request_options: Dict[str, Any] = {"timeout": min(EVIDENCE_SEARCH_TIMEOUT_SECONDS, remaining)}
        if headers:
            request_options["headers"] = headers
        try:
            if os.getenv("S03_ENABLED", "false").lower() == "true":
                request_options["headers"] = {**(request_options.get("headers") or {}),
                                              **sync_internal_headers("assermetry-evidence-search")}
                request_options["verify"] = os.getenv("S03_CA_FILE") or True
            response = httpx.post(
                f"{EVIDENCE_SEARCH_URL.rstrip('/')}/search/evidence", json=request_payload, **request_options,
            )
            response.raise_for_status()
            body = response.json()
            if not isinstance(body, dict):
                raise ValueError("Evidence Search returned a non-object response")
            if attempts > 1:
                body["request_recovery"] = {"attempts": attempts, "recovered": True}
            _record_evidence_search_success()
            return body
        except Exception as exc:
            last_error = exc
            if not _is_retryable_evidence_search_error(exc):
                raise
            now = time.monotonic()
            if attempts >= EVIDENCE_SEARCH_REQUEST_MAX_ATTEMPTS:
                break
            delay = min(
                EVIDENCE_SEARCH_REQUEST_RETRY_BASE_SECONDS * (2 ** (attempts - 1)),
                max(0.0, deadline - now),
            )
            if delay:
                time.sleep(delay)
    _record_evidence_search_failure(time.monotonic())
    if last_error is not None:
        raise last_error
    raise httpx.TimeoutException("Evidence Search request budget exhausted")


def fetch_evidences_for_payload(payload_v2: AssertionValidationPayloadV2) -> tuple[List[Dict[str, Any]], Optional[Dict[str, Any]]]:
    if not uses_evidence_search():
        return [], None
    search_policy = current_evidence_search_policy()
    route_response = None
    fallback = current_fallback_behaviour()
    attempts = []
    reason = None
    if current_evidence_search_strategy() == EvidenceSearchStrategy.LOCAL:
        sources, route_response = resolve_local_sources(payload_v2)
        if not sources:
            if fallback == "DISABLED":
                return [], {"route": route_response, "evidences": [], "search_skipped": "no_eligible_local_sources"}
            reason = "NO_ELIGIBLE_LOCAL_SOURCES"
            search_policy["strategy"] = fallback
        else:
            search_policy["preferred_sources"] = sources
    request_payload = {
        "schema_version": "evidence-search-request-v2",
        "assertion": payload_v2.assertion.model_dump(mode="json"),
        "origin_document": payload_v2.origin_document.model_dump(mode="json"),
        "search_policy": search_policy,
    }
    try:
        logger.info(f"[validate-asertions] validator_type=RAG_EVIDENCE_VALIDATION calling evidence-search")
        headers = evaluation_headers_for_payload(payload_v2)
        retrieval_deadline = time.monotonic() + EVIDENCE_SEARCH_REQUEST_BUDGET_SECONDS
        response = request_evidence_search(request_payload, headers)
        attempts.append({"strategy": search_policy["strategy"],
                         "evidence_count": len(response.get("evidences") or []),
                         "citable": has_citable_evidence(response.get("evidences") or [])})
        if (search_policy["strategy"] == "LOCAL" and fallback != "DISABLED"
                and not has_citable_evidence(response.get("evidences") or [])):
            reason = "NO_CITABLE_EVIDENCE"
            search_policy = {**search_policy, "strategy": fallback, "preferred_sources": []}
            request_payload["search_policy"] = search_policy
            response = request_evidence_search(request_payload, headers, deadline=retrieval_deadline)
            attempts.append({"strategy": fallback,
                             "evidence_count": len(response.get("evidences") or []),
                             "citable": has_citable_evidence(response.get("evidences") or [])})
        response["search_policy"] = search_policy
        response["effective_evidence_search_strategy"] = search_policy["strategy"]
        response["fallback"] = {"configured_behaviour": fallback, "applied": reason is not None,
                                "reason": reason, "attempts": attempts}
        if route_response is not None:
            response["route"] = route_response
        return response.get("evidences", []) or [], response
    except httpx.HTTPStatusError as exc:
        detail = None
        try:
            detail = exc.response.json().get("detail")
        except Exception:
            pass
        evidence_response = None
        if isinstance(detail, dict) and (isinstance(detail.get("provider_trace"), dict) or detail.get("evaluation_capture")):
            evidence_response = {
                "schema_version": "evidence-search-response-v2",
                "assertion_id": str(getattr(payload_v2.assertion, "assertion_id", "")),
                "search_policy": search_policy,
                "evidences": [],
                "cached": False,
                "provider_trace": detail.get("provider_trace"),
                "evaluation_capture": detail.get("evaluation_capture"),
            }
            if route_response is not None:
                evidence_response["route"] = route_response
        logger.exception("Evidence search failed")
        raise EvidenceSearchRequestError(exc, evidence_response) from exc
    except Exception:
        logger.exception("Evidence search failed")
        raise

def validation_response_model() -> type[BaseModel]:
    if uses_evidence_search():
        return RAGValidatorAPIResponse
    return ValidatorAPIResponse


class ConfiguredAIValidator(AIValidator):
    """Provider-neutral validator backed by the shared structured LLM layer."""

    def __init__(self, provider: str, model: str, temperature: float = 0.3):
        self.provider = provider
        self.model = model
        self.temperature = temperature

    def verificar_asercion(self, texto: str, contexto: Optional[str] = None, evidences: Optional[List[Dict[str, Any]]] = None) -> BaseModel:
        model = openrouter_model_for_current_type(self.model) if self.provider == "openrouter" else self.model
        request = LLMRequest(
            prompt=build_prompt_content(texto, contexto, evidences),
            model=model,
            temperature=self.temperature,
            response_model=validation_response_model(),
        )
        return complete_structured(self.provider, request)

    def verificar_asercion_con_uso(self, texto: str, contexto: Optional[str] = None,
                                  evidences: Optional[List[Dict[str, Any]]] = None):
        model = openrouter_model_for_current_type(self.model) if self.provider == "openrouter" else self.model
        request = LLMRequest(prompt=build_prompt_content(texto, contexto, evidences), model=model,
                             temperature=self.temperature, response_model=validation_response_model())
        response = complete(self.provider, request)
        usage = response.usage.model_dump(mode="json") if response.usage else None
        return parse_response(request, response), usage, response.model
    
def build_ai_validator() -> Optional[AIValidator]:
    if not is_automatic_validator():
        logger.info(f"Validator type {VALIDATOR_TYPE.name} only registers on-chain; AI client disabled")
        return None
    if AI_PROVIDER == "none":
        raise RuntimeError("AI_PROVIDER must be different from 'none' for LLM validator types")
    if uses_online_search() and AI_PROVIDER != "openrouter":
        raise RuntimeError("LLM_SEARCH_VALIDATION currently requires AI_PROVIDER=openrouter")
    defaults = {
        "mistral": "mistral-tiny",
        "gemini": "gemini-1.5-flash",
        "openrouter": "gpt-4o-mini",
        "grok": "grok-beta",
    }
    if AI_PROVIDER not in defaults:
        raise RuntimeError(f"AI_PROVIDER desconocido: {AI_PROVIDER}")
    return ConfiguredAIValidator(AI_PROVIDER, os.getenv("MODEL", defaults[AI_PROVIDER]), TEMPERATURE)

def clean_ai_response_text(text: str) -> str:
    return strip_json_markdown(text)

ai_validator = build_ai_validator()
if ai_validator:
    logger.info(f"AI Validator inicializado: {AI_PROVIDER.upper()}")


def kafka_security_kwargs():
    return build_kafka_security_kwargs(
        KAFKA_SECURITY_PROTOCOL,
        KAFKA_MECHANISM,
        KAFKA_USERNAME,
        KAFKA_PASSWORD,
        logger,
    )


def parse_validator_api_response(result: str | BaseModel) -> Tuple[Validacion, str, Dict[str, Any]]:
    response_model = validation_response_model()
    parsed_result = result if isinstance(result, response_model) else response_model.model_validate_json(clean_ai_response_text(result))
    normalized = parsed_result.resultado
    dumped = parsed_result.model_dump(mode="json")
    extras = {
        "resultado_raw": parsed_result.resultado,
        "confidence": parsed_result.confidence,
        "sources": dumped.get("sources") or [],
        "evidence_used": dumped.get("evidence_used") or [],
    }
    if normalized == "TRUE":
        return Validacion.TRUE, parsed_result.descripcion, extras
    if normalized == "FALSE":
        return Validacion.FALSE, parsed_result.descripcion, extras
    return Validacion.UNKNOWN, parsed_result.descripcion, extras


def validator_config_event_payload(
    ipfs_config_hash: Optional[str],
    source: str = "validate-asertions",
    status: ValidatorStatus = ValidatorStatus.Registered,
    categories: Optional[List[CategoryId]] = None,
    metrics_reset_at: Optional[str] = None,
) -> ValidatorConfigEvent:
    return ValidatorConfigEvent(
        payload=ValidatorConfigEventPayload(
            validator=ACCOUNT_ADDRESS,
            ipfs_hash=ipfs_config_hash,
            config=build_validator_config(status=status),
            categories=categories if categories is not None else (VALIDATOR_CATEGORIES or []),
            source=source,
            timestamp=datetime.now(timezone.utc).isoformat(),
            metrics_reset_at=metrics_reset_at
        )
    )


async def publish_validator_config_event(
    ipfs_config_hash: Optional[str],
    source: str = "validate-asertions",
    status: ValidatorStatus = ValidatorStatus.Registered,
    categories: Optional[List[CategoryId]] = None,
    metrics_reset_at: Optional[str] = None,
):
    msg = validator_config_event_payload(ipfs_config_hash, source=source, status=status, categories=categories, metrics_reset_at=metrics_reset_at)
    producer = None
    try:
        producer = AIOKafkaProducer(
            bootstrap_servers=KAFKA_BROKER,
            max_request_size=KAFKA_MAX_MESSAGE_BYTES,
            **kafka_security_kwargs()
        )
        await producer.start()
        await producer.send_and_wait(TOPIC_RESPONSES, msg.model_dump_json(exclude_none=True).encode("utf-8"))
        logger.info(
            f"📣 Validator config event sent | topic={TOPIC_RESPONSES} "
            f"validator={ACCOUNT_ADDRESS} categories={msg.payload.categories or []} source={source}"
        )
    except Exception as e:
        logger.warning(f"⚠️ Could not publish validator config event to news-handler: {e}")
        if not source.startswith("startup"):
            raise
    finally:
        if producer:
            try:
                await producer.stop()
            except Exception:
                pass


async def handle_light_validation_request(req: LightValidationRequest):
    payload = req.payload
    validator_id = str(payload.validator_id or "")
    if validator_id.lower() != ACCOUNT_ADDRESS.lower():
        return

    logger.info(
        f"[LIGHT] Request received | order_id={payload.order_id} "
        f"assertion={payload.assertion_index} validator={ACCOUNT_ADDRESS} category={payload.categoryId}"
    )

    verdict = None
    description = ""
    execution_status = ValidationExecutionStatus.COMPLETED
    error = None
    error_details = None
    extras = {}
    evidence_response = None
    try:
        if payload.assertion_validation_payload is not None and payload.assertion_validation_payload.correlation.evaluation != req.evaluation:
            raise ValueError("EVALUATION_POLICY_MISMATCH")
        if payload.assertion_validation_payload is None:
            raise ValueError("Missing assertion-validation-payload-v2 in LIGHT request")
        verdict, description, extras, evidence_response = await asyncio.to_thread(
            validate_payload_v2, payload.assertion_validation_payload, payload.original_text or "")
    except ValidationExecutionFailure as failure:
        execution_status = ValidationExecutionStatus.ERROR
        evidence_response = failure.evidence_response
        error_details = validation_error_details(failure)
        error = error_details.message
        description = error
        logger.exception(
            f"[LIGHT] Error validating assertion | order_id={payload.order_id} "
            f"assertion={payload.assertion_index} validator={ACCOUNT_ADDRESS}"
        )
    except Exception as exc:
        execution_status = ValidationExecutionStatus.ERROR
        error = str(exc) or exc.__class__.__name__
        description = error
        error_details = ValidationErrorDetails(
            stage="VALIDATION_SETUP",
            code="VALIDATION_EXECUTION_ERROR",
            message=error,
            retryable=False,
        )
        logger.exception(
            f"[LIGHT] Error validating assertion | order_id={payload.order_id} "
            f"assertion={payload.assertion_index} validator={ACCOUNT_ADDRESS}"
        )

    response = LightValidationResponse(
        evaluation=req.evaluation,
        order_id=payload.order_id,
        payload={
            "order_id": payload.order_id,
            "validation_mode": ValidationMode.LIGHT,
            "assertion_index": payload.assertion_index,
            "idAssertion": payload.idAssertion,
            "validator_id": ACCOUNT_ADDRESS,
            "llm_provider": AI_PROVIDER,
            "llm_model": ai_validator.model if ai_validator else os.getenv("MODEL", "none"),
            "llm_config_version": LLM_CONFIG_VERSION,
            "categoryId": payload.categoryId,
            "verdict": verdict,
            "description": description,
            "confidence": extras.get("confidence"),
            "sources": extras.get("sources", []),
            "sources_declared": extras.get("sources_declared", []),
            "evidence_used": extras.get("evidence_used", []),
            "evidence_validation": extras.get("evidence_validation"),
            "evaluation_citation_trace": extras.get("evaluation_citation_trace"),
            "llm_usage": extras.get("llm_usage"),
            "resolved_model": extras.get("resolved_model"),
            "assertion_validation_payload": payload.assertion_validation_payload.model_dump(mode="json") if payload.assertion_validation_payload else None,
            "evidence_search_response": evidence_response,
            "search_policy": (evidence_response or {}).get("search_policy") or (current_evidence_search_policy() if uses_evidence_search() else None),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "correlation_id": payload.correlation_id,
            "execution_status": execution_status,
            "error": error,
            "error_details": error_details
        }
    )
    response_data = project_message(response.model_dump(mode="json"))
    await light_producer.send_and_wait(TOPIC_RESPONSES, canonical_bytes(response_data))
    logger.info(
        f"[LIGHT] Response sent | order_id={payload.order_id} assertion={payload.assertion_index} "
        f"validator={ACCOUNT_ADDRESS} category={payload.categoryId} status={execution_status.value} "
        f"verdict={verdict.name if verdict is not None else None}"
    )


async def handle_blockchain_validation_request(req):
    payload = req.payload
    if str(payload.idValidator).lower() != ACCOUNT_ADDRESS.lower() or not BLOCKCHAIN_ENABLED:
        return
    policy = req.evaluation
    payload_v2 = payload.assertion_validation_payload
    if payload_v2 is None or payload_v2.correlation.evaluation != policy:
        await publish_blockchain_validation_error(payload.postId, payload.idAssertion,
            ValueError("EVALUATION_POLICY_MISMATCH"), req=req)
        return
    index = payload_v2.assertion.assertion_index
    post_id = int(payload.postId)
    await asyncio.to_thread(require_no_pending_transaction, w3, ACCOUNT_ADDRESS)
    existing = await asyncio.to_thread(contract.functions.getAsertionsWithValidations(post_id).call)
    vote = next((vote for vote in existing[index][1] if str(vote[0]).lower() == ACCOUNT_ADDRESS.lower()), None)
    tx_hash = None
    if vote is None:
        try:
            verdict, description, extras, evidence_response = await asyncio.to_thread(validate_payload_v2, payload_v2)
        except ValidationExecutionFailure as failure:
            await publish_blockchain_validation_error(payload.postId, payload.idAssertion, failure, req=req)
            return
        tx_hash, receipt = await registrar_validacion_internal(
            post_id, index, Veredicto(description, verdict), extras, evidence_response,
            evaluation=policy, order_id=req.order_id)
        if not receipt:
            raise RuntimeError("BLOCKCHAIN_CONFIRMATION_PENDING")
        if receipt.get("status") != 1:
            await publish_blockchain_validation_error(payload.postId, payload.idAssertion,
                ValueError("BLOCKCHAIN_TRANSACTION_REVERTED"), req=req)
            return
        existing = await asyncio.to_thread(contract.functions.getAsertionsWithValidations(post_id).call)
        vote = next(vote for vote in existing[index][1] if str(vote[0]).lower() == ACCOUNT_ADDRESS.lower())
    if not tx_hash:
        event = await asyncio.to_thread(find_contract_event, contract.events.ValidationSubmitted(),
                                        postId=post_id, asertionIndex=index, validator=ACCOUNT_ADDRESS)
        tx_hash = event["transactionHash"].hex()
    cid = multihash_to_base58(vote[4])
    document = await asyncio.to_thread(get_ipfs_json, os.getenv("IPFS_API_URL", "http://127.0.0.1:8000"), cid)
    if not document:
        raise RuntimeError("BLOCKCHAIN_VALIDATION_DOCUMENT_UNAVAILABLE")
    if document.get("order_id") and document["order_id"] != req.order_id:
        await publish_blockchain_validation_error(
            payload.postId, payload.idAssertion, ValueError("BLOCKCHAIN_ORDER_CORRELATION_MISMATCH"), req=req)
        return
    response = validation_response_from_document(document, post_id, payload.idAssertion, ACCOUNT_ADDRESS, tx_hash)
    await light_producer.send_and_wait(TOPIC_RESPONSES, response.model_dump_json(exclude_none=True).encode())


async def consume_light_validation_requests():
    global light_consumer, light_producer
    topics = [TOPIC_LIGHT_VALIDATION_REQUESTS]
    if BLOCKCHAIN_ENABLED:
        topics.append(os.getenv("TOPIC_REQUESTS_VALIDATE", "fake_news_requests_validate"))
    light_consumer = AIOKafkaConsumer(*topics, bootstrap_servers=KAFKA_BROKER,
        group_id=f"validate-asertions-light-{ACCOUNT_ADDRESS.lower()}", auto_offset_reset="earliest",
        enable_auto_commit=False, **consumer_size_kwargs(), **kafka_security_kwargs())
    light_producer = AIOKafkaProducer(bootstrap_servers=KAFKA_BROKER, **kafka_security_kwargs())
    locks = WeakValueDictionary()
    blockchain_lock = asyncio.Lock()

    async def process_message(value):
        try:
            data = json.loads(value)
            blockchain = data.get("action") == "request_validation"
            req = RequestValidationRequest(**data) if blockchain else LightValidationRequest(**data)
        except (ValueError, ValidationError):
            logger.warning("validation_request invalid=true")
            raise
        validator_id = req.payload.idValidator if blockchain else req.payload.validator_id
        if str(validator_id).lower() != ACCOUNT_ADDRESS.lower():
            return
        identity = (req.order_id, req.payload.idAssertion)
        lock = blockchain_lock if blockchain else locks.setdefault(identity, asyncio.Lock())
        async with lock:
            if req.order_id and not await order_execution_allowed(
                    req.order_id, assertion_id=str(req.payload.idAssertion), validator_id=str(validator_id)):
                return
            if blockchain:
                await handle_blockchain_validation_request(req)
            else:
                await handle_light_validation_request(req)

    async def terminal(value, error):
        data = json.loads(value)
        if data.get("action") == "request_validation":
            req = RequestValidationRequest(**data)
            async with blockchain_lock:
                await asyncio.to_thread(require_no_pending_transaction, w3, ACCOUNT_ADDRESS)
                post_id = int(req.payload.postId)
                index = req.payload.assertion_validation_payload.assertion.assertion_index
                existing = await asyncio.to_thread(contract.functions.getAsertionsWithValidations(post_id).call)
                if any(str(vote[0]).lower() == ACCOUNT_ADDRESS.lower() for vote in existing[index][1]):
                    raise RuntimeError("BLOCKCHAIN_RESULT_PUBLICATION_PENDING")
        await publish_terminal_error(light_producer, value, error)

    try:
        await light_consumer.start()
        await light_producer.start()
        await consume_at_least_once(light_consumer, process_message,
            concurrency=max(1, int(os.getenv("LIGHT_VALIDATION_MAX_IN_FLIGHT", "1"))),
            on_terminal=terminal)

    finally:
        await light_consumer.stop()
        await light_producer.stop()

# =========================================================
# Web3 + contrato
# =========================================================
if BLOCKCHAIN_ENABLED:
    reload_blockchain_client()
else:
    w3 = None
    contract = None

# =========================================================
# FastAPI app
# =========================================================
app = FastAPI(title="Validate Asertions API",
              docs_url=None if os.getenv("S03_ENABLED", "false").lower() == "true" else "/docs",
              redoc_url=None if os.getenv("S03_ENABLED", "false").lower() == "true" else "/redoc",
              openapi_url=None if os.getenv("S03_ENABLED", "false").lower() == "true" else "/openapi.json")

# =========================================================
# Funciones internas
# =========================================================
def verificar_asercion_con_evidencias(texto: Any, contexto: Optional[str] = None) -> tuple[str, List[Dict[str, Any]]]:
    if isinstance(texto, dict) and texto.get("schema_version") == "assertion-validation-payload-v2":
        payload_v2 = AssertionValidationPayloadV2(**texto)
        verdict, description, extras, _evidence_response = validate_payload_v2(payload_v2)
        return json.dumps({"resultado": verdict.name, "descripcion": description, **extras}, ensure_ascii=False), extras.get("evidence_used", []) or extras.get("sources_declared", []) or extras.get("sources", []) or []
    raise ValueError("validate-asertions accepts assertion-validation-payload-v2 for automatic validation flows")


def verificar_asercion(texto: Any, contexto: Optional[str] = None) -> str:
    result_text, _ = verificar_asercion_con_evidencias(texto, contexto)
    return result_text

async def upload_validation_to_ipfs(validation_doc_bytes: bytes) -> str:
    ipfs_api_url = os.getenv("IPFS_API_URL", "http://127.0.0.1:8000")
    return await upload_bytes_to_ipfs(ipfs_api_url, f"validation-{uuid.uuid4()}.json", validation_doc_bytes)


async def upload_json_to_ipfs(filename: str, payload: dict) -> str:
    ipfs_api_url = os.getenv("IPFS_API_URL", "http://127.0.0.1:8000")
    return await upload_json_payload_to_ipfs(ipfs_api_url, filename, payload)


def build_validator_config(status: ValidatorStatus = ValidatorStatus.Registered, end_date: Optional[str] = None, updated_date: Optional[str] = None) -> ValidatorConfig:
    return ValidatorConfig(
        name=VALIDATOR_NAME,
        type=VALIDATOR_TYPE,
        provider=AI_PROVIDER,
        model=ai_validator.model if ai_validator else os.getenv("MODEL", "none"),
        config_version=LLM_CONFIG_VERSION,
        service_url=VALIDATOR_SERVICE_URL or None,
        active_date=VALIDATOR_ACTIVE_DATE,
        updated_date=updated_date or VALIDATOR_UPDATED_DATE,
        end_date=end_date,
        status=status,
        evidence_search_strategy=current_evidence_search_strategy(),
        evidence_search_url=EVIDENCE_SEARCH_URL,
        fallback_behaviour=current_fallback_behaviour(),
    )


async def upload_validator_config(status: ValidatorStatus = ValidatorStatus.Registered, end_date: Optional[str] = None, updated_date: Optional[str] = None) -> str:
    config = build_validator_config(status=status, end_date=end_date, updated_date=updated_date)
    return await upload_json_to_ipfs(f"validator-config-{ACCOUNT_ADDRESS}.json", config.model_dump(mode="json"))


def validator_config_ipfs_hash_from_chain() -> Optional[str]:
    try:
        val_info = contract.functions.validators(ACCOUNT_ADDRESS).call()
        if not val_info:
            return None
        ipfs_config = val_info[3] if len(val_info) > 3 else None
        if not ipfs_config:
            return None
        return multihash_to_base58_dict(ipfs_config)
    except Exception as e:
        logger.warning(f"No se pudo leer ipfsConfig del validador en blockchain: {e}")
        return None

async def registrar_validacion_internal(
    postId: Any,
    assertion_id: Any,
    veredicto: Veredicto,
    extras: Optional[Dict[str, Any]] = None,
    evidence_response: Optional[Dict[str, Any]] = None,
    evaluation=None,
    order_id=None,
) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
    """
    Sube primero el documento de validación a IPFS
    y registra en blockchain el CID (multihash base58).
    """
    try:
        logger.info(f"Inicio registrar_validacion_internal -> postId: {postId}, assertion_id: {assertion_id}, veredicto: {veredicto}")  
        # -----------------------------------------
        # 1. Documento de validación
        # -----------------------------------------
        extras = extras or {}
        validation_doc = {
            "postId": str(postId),
            "assertionIndex": assertion_id+1,
            "validator": ACCOUNT_ADDRESS,
            "estado": int(veredicto.estado),
            "descripcion": veredicto.texto,
            "sources": extras.get("sources", []),
            "sources_declared": extras.get("sources_declared", []),
            "evidence_used": extras.get("evidence_used", []),
            "evidence_validation": extras.get("evidence_validation"),
            "llm_usage": extras.get("llm_usage"),
            "resolved_model": extras.get("resolved_model"),
            "evidence_search_response": evidence_response,
            "search_policy": (evidence_response or {}).get("search_policy") or (current_evidence_search_policy() if uses_evidence_search() else None),
        }

        validation_doc = project_evaluation(validation_doc, evaluation, order_id=order_id,
            validation_id=f"{postId}:{assertion_id}:{ACCOUNT_ADDRESS}")
        validation_doc["evaluation"] = evaluation_policy(evaluation).model_dump(mode="json")
        validation_doc["order_id"] = order_id
        _, terminal, _ = prepare_message({"action": "validation_completed", "order_id": order_id,
            "evaluation": validation_doc["evaluation"], "payload": validation_doc})
        if terminal:
            raise ValueError("KAFKA_MESSAGE_TOO_LARGE")
        validation_doc_bytes = canonical_bytes(validation_doc)

        # -----------------------------------------
        # 2. Subir a IPFS → CID (base58)
        # -----------------------------------------
        validation_cid = await upload_validation_to_ipfs(
            validation_doc_bytes
        )

        logger.info(f"📦 Validación subida a IPFS: {validation_cid}")

        hash_function, hash_size, digest = cid_to_multihash_tuple(validation_cid)
        logger.info(f"hash_function: {hash_function.hex()}")
        logger.info(f"hash_size: {hash_size.hex()}")
        logger.info(f"digest length: {len(digest)}")

        # ------------------------------------------------
        # Construir llamada al contrato
        # ------------------------------------------------


        func_call = contract.functions.addValidation(
            postId,
            assertion_id ,
            int(veredicto.estado),
            (hash_function, hash_size, digest)   
        )

        tx_hash = await asyncio.to_thread(send_signed_tx, w3, func_call, ACCOUNT_ADDRESS, PRIVATE_KEY)
        receipt = await asyncio.to_thread(wait_for_receipt_blocking, w3, tx_hash, 60)

        logger.info(f"⛓️ Validación registrada en blockchain: {tx_hash}")

        return tx_hash, receipt

    except Exception as e:
        logger.exception(f"❌ Error en registrar_validacion_internal: {e}")
        raise


def consultar_tx_status_internal(tx_hash: str) -> Dict[str, Any]:
    """Consulta receipt y devuelve un dict con status y detalles (no bloqueante)."""


    try:
        receipt = w3.eth.get_transaction_receipt(tx_hash)
        if receipt is None:
            return {"status": "pending", "result": False, "tx_hash": tx_hash}

        # receipt exists
        status_val = getattr(receipt, "status", None)
        if status_val == 1:
            return {"status": "mined", "result": True, "tx_hash": tx_hash, "blockNumber": receipt.blockNumber}
        else:
            return {"status": "failed", "result": False, "tx_hash": tx_hash, "blockNumber": receipt.blockNumber}
    except Exception as e:
        logger.debug(f"consultar_tx_status_internal: receipt aún no disponible o error: {e}")
        return {"status": "pending", "result": False, "tx_hash": tx_hash}

# =========================================================
# Registrar validador (espera confirmación)
# =========================================================
def registrar_validador_blockchain(name: str, categories: List[CategoryId], ipfs_config_hash: str) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
    """
    Registra validador y espera minado.
    Devuelve (tx_hash, receipt_dict) o (None, None) en error.
    Bloqueante: usar asyncio.to_thread en el event loop.
    """
    try:
        logger.info(f"Inicio registrar_validador_blockchain -> name: {name}, categories: {categories}, ipfs_config_hash: {ipfs_config_hash}")



        # Preparar llamada al contrato
        fn = contract.functions.registerValidator(name, categories, cid_to_multihash_tuple(ipfs_config_hash))

        # Enviar transacción
        tx_hash, receipt = send_and_wait(w3, fn, ACCOUNT_ADDRESS, PRIVATE_KEY)
        logger.info(f"Transacción enviada: {tx_hash}")
        logger.info(f"Receipt recibido: {receipt}")

        return tx_hash, receipt

    except Exception as e:
        logger.exception(f"Error al registrar validador en blockchain: {e}")
        return None, None



# =========================================================
# Actualizar configuración validador (espera confirmación)
# =========================================================
def update_validator_config_blockchain(ipfs_config_hash: str) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
    """
    Actualiza el ipfs-config-hash del validador y espera minado.
    Devuelve (tx_hash, receipt_dict) o (None, None) en error.
    Bloqueante: usar asyncio.to_thread en el event loop.
    """
    try:
        logger.info(f"Inicio update_validator_config_blockchain -> ipfs_config_hash: {ipfs_config_hash}")
        fn = contract.functions.updateValidatorConfig(cid_to_multihash_tuple(ipfs_config_hash))
        tx_hash, receipt = send_and_wait(w3, fn, ACCOUNT_ADDRESS, PRIVATE_KEY)
        logger.info(f"Transacción enviada: {tx_hash}")
        logger.info(f"Receipt recibido: {receipt}")
        return tx_hash, receipt
    except Exception as e:
        logger.exception(f"Error al actualizar configuración del validador en blockchain: {e}")
        return None, None


# =========================================================
# Registrar validador (espera confirmación)
# =========================================================
def desregistrar_validador_blockchain() -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
    """
    Registra validador y espera minado.
    Devuelve (tx_hash, receipt_dict) o (None, None) en error.
    Bloqueante: usar asyncio.to_thread en el event loop.
    """
    try:
        logger.info(f"Inicio desregistrar_validador_blockchain ")

        # Preparar llamada al contrato
        fn = contract.functions.unregisterValidator()

        # Enviar transacción
        tx_hash, receipt = send_and_wait(w3, fn, ACCOUNT_ADDRESS, PRIVATE_KEY)
        logger.info(f"Transacción enviada: {tx_hash}")
        logger.info(f"Receipt recibido: {receipt}")

        return tx_hash, receipt

    except Exception as e:
        logger.exception(f"Error al registrar validador en blockchain: {e}")
        return None, None


# =========================================================
# Endpoints HTTP
# =========================================================
@app.post("/verificar", dependencies=[Depends(require_internal_route)])
def endpoint_verificar(body: VerifyInputModel):
    resultado = verificar_asercion(body.text, body.context)
    return {"verificación": resultado}

@app.get("/tx/status/{tx_hash}", dependencies=[Depends(require_internal_route)])
async def endpoint_tx_status(tx_hash: str):
    if not BLOCKCHAIN_ENABLED:
        raise HTTPException(status_code=503, detail="BLOCKCHAIN_UNAVAILABLE")
    receipt = w3.eth.get_transaction_receipt(tx_hash)
    if receipt is None:
        return {"status": "pending", "result": False, "tx_hash": tx_hash}
    return {"status": "mined" if receipt.status == 1 else "failed", "tx_hash": tx_hash, "blockNumber": receipt.blockNumber}

@app.post("/registrar_validador", dependencies=[Depends(require_internal_route)])
# ✅ Usando ValidatorRegistrationInput
async def endpoint_registrar_validador(input: ValidatorRegistrationInput):
    """Registra validador (usa VALIDATOR_CATEGORIES si no se pasan). Espera minado."""
    if not BLOCKCHAIN_ENABLED:
        raise HTTPException(status_code=503, detail="BLOCKCHAIN_UNAVAILABLE")
    categorias = input.categories if input.categories is not None else VALIDATOR_CATEGORIES
    try:
        ipfs_config_hash = await upload_validator_config(status=ValidatorStatus.Registered)
        tx_hash, receipt = await asyncio.to_thread(registrar_validador_blockchain, input.name, categorias or [], ipfs_config_hash)
        if tx_hash is None:
            raise HTTPException(status_code=500, detail="Error registrando validador.")
        require_successful_receipt(receipt, "La transacción de registro del validador falló.")
        await publish_validator_config_event(ipfs_config_hash, source="registrar_validador", categories=categorias or [])
        return {"status": "ok", "tx_hash": tx_hash, "ipfs_config_hash": ipfs_config_hash, "receipt": receipt}
    except Exception as e:
        logger.exception(f"endpoint_registrar_validador error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/desregistrar_validador", dependencies=[Depends(require_internal_route)])
# ✅ Usando ValidatorRegistrationInput
async def endpoint_desregistrar_validador():
    """Desregistra validador. Espera minado."""
    if not BLOCKCHAIN_ENABLED:
        raise HTTPException(status_code=503, detail="BLOCKCHAIN_UNAVAILABLE")
    try:
        end_date = datetime.now(timezone.utc).isoformat()
        ipfs_config_hash = await upload_validator_config(status=ValidatorStatus.Unregistered, end_date=end_date, updated_date=end_date)
        tx_update, receipt_update = await asyncio.to_thread(update_validator_config_blockchain, ipfs_config_hash)
        if tx_update is None:
            raise HTTPException(status_code=500, detail="Error actualizando configuración de baja del validador.")
        require_successful_receipt(receipt_update, "La transacción de actualización de baja del validador falló.")
        tx_hash, receipt = await asyncio.to_thread(desregistrar_validador_blockchain)
        if tx_hash is None:
            raise HTTPException(status_code=500, detail="Error desregistrando validador.")
        require_successful_receipt(receipt, "La transacción de desregistro del validador falló.")
        await publish_validator_config_event(ipfs_config_hash, source="desregistrar_validador", status=ValidatorStatus.Unregistered)
        return {"status": "ok", "update_tx_hash": tx_update, "unregister_tx_hash": tx_hash, "ipfs_config_hash": ipfs_config_hash, "receipt": receipt}
    except Exception as e:
        logger.exception(f"endpoint_desregistrar_validador error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/admin/config", response_model=AdminConfigResponse, tags=["Admin"], dependencies=[Depends(require_internal_route)])
def get_admin_config():
    """Consulta la configuración actual del validador AI y sus categorías."""
    return normalize_admin_config_response()

@app.get("/health", tags=["Health"])
async def health():
    automatic = is_automatic_validator()
    ai_ready = ai_validator is not None
    if automatic and not ai_ready:
        raise HTTPException(status_code=503, detail="Automatic validator is not ready")
    return {
        "status": "ok",
        "validator": ACCOUNT_ADDRESS,
        "validator_type": int(VALIDATOR_TYPE),
        "automatic": automatic,
        "ai_ready": ai_ready,
        "categories": VALIDATOR_CATEGORIES,
    }

@app.put("/admin/config", tags=["Admin"], dependencies=[Depends(require_internal_route)])
async def update_admin_config(config: AdminConfigUpdate):
    """
    Modifica la configuración runtime del validador.
    Refresca la configuración IPFS/blockchain cuando cambian los campos públicos del validador.
    """
    global AI_PROVIDER, TEMPERATURE, LLM_CONFIG_VERSION, ai_validator

    old_provider = AI_PROVIDER
    old_model = ai_validator.model if ai_validator else os.getenv("MODEL", "none")
    new_provider = config.provider.lower().strip() if config.provider else AI_PROVIDER
    new_model = config.model.strip() if config.model else old_model
    allowed_providers = {"mistral", "gemini", "openrouter", "grok"}
    if new_provider not in allowed_providers:
        raise HTTPException(status_code=400, detail=f"Provider desconocido: {new_provider}")
    if not new_model:
        raise HTTPException(status_code=400, detail="MODEL no puede estar vacío")
    if VALIDATOR_TYPE == ValidatorType.LLM_SEARCH_VALIDATION and new_provider != "openrouter":
        raise HTTPException(status_code=400, detail="LLM_SEARCH_VALIDATION currently requires provider=openrouter")

    ai_client_changed = new_provider != old_provider or new_model != old_model
    if config.provider is not None:
        AI_PROVIDER = new_provider
        set_runtime_env("AI_PROVIDER", AI_PROVIDER)
    if config.model is not None:
        set_runtime_env("MODEL", new_model)
    if config.temperature is not None:
        if not math.isfinite(config.temperature) or config.temperature < 0:
            raise HTTPException(status_code=400, detail="TEMPERATURE debe ser finita y no negativa")
        TEMPERATURE = float(config.temperature)
        set_runtime_env("TEMPERATURE", TEMPERATURE)
    if config.config_version is not None:
        if int(config.config_version) <= 0:
            raise HTTPException(status_code=400, detail="LLM_CONFIG_VERSION debe ser positivo")
        LLM_CONFIG_VERSION = int(config.config_version)
        set_runtime_env("LLM_CONFIG_VERSION", LLM_CONFIG_VERSION)

    try:
        if ai_client_changed:
            ai_validator = build_ai_validator()
            logger.info("AI validator hot-updated type=%s provider=%s model=%s version=%s",
                        VALIDATOR_TYPE.name, AI_PROVIDER, new_model, LLM_CONFIG_VERSION)
    except Exception as exc:
        logger.exception("Error al instanciar el nuevo AI Validator")
        raise HTTPException(status_code=500, detail="Error al cambiar la configuración de IA") from exc

    public_config_changed = new_provider != old_provider or new_model != old_model
    metrics_reset_at = datetime.now(timezone.utc).isoformat() if public_config_changed else None
    blockchain_receipts = {}

    if public_config_changed and BLOCKCHAIN_ENABLED:
        updated_date = datetime.now(timezone.utc).isoformat()
        ipfs_config_hash = await upload_validator_config(status=ValidatorStatus.Registered, updated_date=updated_date)
        current_ipfs_hash = validator_config_ipfs_hash_from_chain()

        if current_ipfs_hash != ipfs_config_hash:
            tx_update, receipt_update = await asyncio.to_thread(update_validator_config_blockchain, ipfs_config_hash)
            if not tx_update:
                raise HTTPException(status_code=500, detail="Error actualizando ipfs-config-hash del validador en blockchain.")
            require_successful_receipt(receipt_update, "La transacción de actualización de configuración del validador falló.")
            blockchain_receipts["update_config_tx"] = tx_update
            blockchain_receipts["ipfs_config_hash"] = ipfs_config_hash
        else:
            blockchain_receipts["ipfs_config_hash"] = ipfs_config_hash
            logger.info("✅ Configuración IPFS ya registrada en blockchain; no se actualiza.")

    event_ipfs_hash = (
        blockchain_receipts.get("ipfs_config_hash") if blockchain_receipts
        else validator_config_ipfs_hash_from_chain() if BLOCKCHAIN_ENABLED else None
    )
    await publish_validator_config_event(event_ipfs_hash, source="admin_config", metrics_reset_at=metrics_reset_at)

    return {
        "status": "ok",
        "message": "Configuración actualizada correctamente.",
        "config": normalize_admin_config_response().model_dump(mode="json"),
        "blockchain_updates": blockchain_receipts if blockchain_receipts else "Sin cambios en blockchain"
    }
    
# =========================================================
# Blockchain Event Agent
# =========================================================
async def publish_blockchain_validation_error(
    post_id: Any,
    assertion_id: str,
    failure: Exception,
    req=None,
) -> None:
    if isinstance(failure, ValidationExecutionFailure):
        error_details = validation_error_details(failure)
        evidence_response = failure.evidence_response
    else:
        message = str(failure) or failure.__class__.__name__
        error_details = ValidationErrorDetails(
            stage="VALIDATION_SETUP",
            code="VALIDATION_EXECUTION_ERROR",
            message=message,
            retryable=False,
        )
        evidence_response = None

    response = ValidationCompletedResponse(
        order_id=req.order_id if req else "",
        evaluation=req.evaluation if req else evaluation_policy(),
        payload={
            "postId": str(post_id),
            "idValidator": ACCOUNT_ADDRESS,
            "llm_provider": AI_PROVIDER,
            "llm_model": ai_validator.model if ai_validator else os.getenv("MODEL", "none"),
            "llm_config_version": LLM_CONFIG_VERSION,
            "idAssertion": str(assertion_id),
            "approval": None,
            "text": error_details.message,
            "tx_hash": None,
            "validation_mode": ValidationMode.BLOCKCHAIN,
            "sources": [],
            "evidence_used": [],
            "evidence_search_response": evidence_response,
            "search_policy": (evidence_response or {}).get("search_policy") or (current_evidence_search_policy() if uses_evidence_search() else None),
            "execution_status": ValidationExecutionStatus.ERROR,
            "error": error_details.message,
            "error_details": error_details,
        }
    )
    producer = AIOKafkaProducer(
        bootstrap_servers=KAFKA_BROKER,
        max_request_size=KAFKA_MAX_MESSAGE_BYTES,
        **kafka_security_kwargs(),
    )
    await producer.start()
    try:
        await producer.send_and_wait(TOPIC_RESPONSES, response.model_dump_json(exclude_none=True).encode("utf-8"))
    finally:
        await producer.stop()


class BlockchainEventAgent:
    def __init__(self, w3: Web3, contract, validator_address: str, ipfs_api: str):
        self.w3 = w3
        self.contract = contract
        self.validator = Web3.to_checksum_address(validator_address)
        self.ipfs_api = ipfs_api

    async def start(self):
        event_filter = self.contract.events.ValidationRequested.create_filter(
            fromBlock="latest",
            argument_filters={
                "validator": self.validator
            }
        )
        logger.info(f"🔔 Escuchando ValidationRequested solo para {self.validator}")

        while True:
            for event in event_filter.get_new_entries():
                try:
                    await self.process_event(event)
                except Exception:
                    logger.exception("Error no recuperable procesando evento blockchain; se continúa con el siguiente")
            await asyncio.sleep(2)

    async def process_event(self, event):
        args = event["args"]
        if args["validator"] != self.validator:
            return
        post_id = args["postId"]
        assertion_index = args["asertionIndex"]
        multihash = args["postDocument"]
        cid = multihash_to_base58_dict(multihash)

        logger.info(f"📥 Validación solicitada post={post_id}, aserción={assertion_index}, cid={cid}")

        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{self.ipfs_api}/ipfs/{cid}")
            resp.raise_for_status()
            post_json = unwrap_ipfs_content(resp.text)
            logger.info("🧩 Documento JSON desempaquetado correctamente desde IPFS")
            
            assertions_document = AssertionsDocumentV2(**post_json)
            logger.info(f"[validate-asertions] loaded assertions-document-v2 from IPFS cid={cid}")

            assertion = next((item for item in assertions_document.assertions if int(item.assertion_index) == int(assertion_index)), None)
            if assertion is None:
                logger.warning(f"⚠️ Assertion index fuera de rango | post={post_id} assertion={assertion_index}")
                return

            payload_v2 = build_assertion_validation_payload_v2(
                mode=ValidationMode.BLOCKCHAIN,
                assertion=assertion,
                storage=SourceDocumentStorage.IPFS,
                post_id=post_id,
                cid=cid,
                order_id=None,
                origin_url=assertions_document.post.source_url,
                origin_domain=assertions_document.post.source_domain,
            )

        try:
            estado_enum, descripcion, extras, evidence_response = await asyncio.to_thread(validate_payload_v2, payload_v2)

            veredicto = Veredicto(descripcion, estado_enum)
            tx_hash, receipt = await registrar_validacion_internal(post_id, assertion_index, veredicto, extras, evidence_response)
            if receipt and receipt.get("status") == 1:
                logger.info(f"✅ Validación registrada en blockchain: {tx_hash}")
            else:
                logger.error(f"❌ Falló la transacción de validación para post {post_id}")
        except Exception as e:
            logger.exception(f"Error procesando validación: {e}")
            try:
                await publish_blockchain_validation_error(post_id, assertion.assertion_id, e)
            except Exception:
                logger.exception("No se pudo publicar el estado ERROR de la validación blockchain")

# =========================================================
# Startup FastAPI
# =========================================================
@app.on_event("startup")
async def startup_event():
    current_fallback_behaviour()
    override = await fetch_llm_runtime_override(
        os.getenv("ADMIN_URL", "http://admin-service.apis.svc.cluster.local:8400"),
        f"llm:validator:{ACCOUNT_ADDRESS.lower()}",
        logger,
    )
    if override:
        try:
            await update_admin_config(AdminConfigUpdate(**override))
            logger.info("Applied persisted LLM runtime override validator=%s", ACCOUNT_ADDRESS)
        except Exception as exc:
            logger.warning("Invalid persisted LLM override; using deployment defaults: %s", exc.__class__.__name__)
    ipfs_api_url = os.getenv("IPFS_API_URL", "http://127.0.0.1:8000")
    if is_automatic_validator():
        app.state.kafka_consumer_task = asyncio.create_task(supervise_consumer(consume_light_validation_requests))
        logger.info("[LIGHT] Kafka validation request listener started")
    else:
        logger.info(f"Validator type {VALIDATOR_TYPE.name}; automatic blockchain/Kafka validation listeners disabled")
    
        # registrar validador en startup (si no está registrado)

    if not BLOCKCHAIN_ENABLED:
        await publish_validator_config_event(None, source="startup_light")
        return

    try:
        # Comprobar registro existente (si la llamada falla, procedemos a registrar)
        try:
            val_info = contract.functions.validators(ACCOUNT_ADDRESS).call()
            already = val_info[2] if isinstance(val_info, (list, tuple)) and len(val_info) > 2 else False
            if already:
                logger.info("Validador ya registrado en blockchain.")
                ipfs_config_hash = await upload_validator_config(status=ValidatorStatus.Registered)
                current_ipfs_hash = validator_config_ipfs_hash_from_chain()
                if current_ipfs_hash != ipfs_config_hash:
                    logger.info(f"ipfs-config-hash distinto en blockchain: {current_ipfs_hash} -> {ipfs_config_hash}. Actualizando...")
                    tx_update, receipt_update = await asyncio.to_thread(update_validator_config_blockchain, ipfs_config_hash)
                    if not tx_update or not receipt_succeeded(receipt_update):
                        logger.error("Actualización de configuración del validador en startup falló; no se publica evento de caché.")
                        return
                await publish_validator_config_event(ipfs_config_hash, source="startup_existing")
                return
        except Exception as e:
            logger.warning(f"No se pudo comprobar validador (se intentará registrar): {e}")

        # Registrar usando VALIDATOR_CATEGORIES
        logger.info(
            f"Validador no encontrado -> registrando en startup. "
            f"Cuenta: {ACCOUNT_ADDRESS}, Categorías: {VALIDATOR_CATEGORIES or []} (esperando minado)..."
        )
        # Usar 'default-' como nombre si es el registro automático
        ipfs_config_hash = await upload_validator_config(status=ValidatorStatus.Registered)
        tx_hash, receipt = await asyncio.to_thread(registrar_validador_blockchain, VALIDATOR_NAME, VALIDATOR_CATEGORIES or [], ipfs_config_hash)
        if tx_hash and receipt_succeeded(receipt):
            logger.info(f"Validador registrado en startup: {tx_hash}")
            await publish_validator_config_event(ipfs_config_hash, source="startup_registered")
        elif tx_hash:
            logger.error(f"Registro de validador en startup falló en blockchain: tx={tx_hash}, receipt={receipt}")
        else:
            logger.error("Registro de validador en startup falló.")
    except Exception as e:
        logger.exception(f"Error en startup registrar validador: {e}")



@app.on_event("shutdown")
async def shutdown_event():
    task = getattr(app.state, "kafka_consumer_task", None)
    if task:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

if os.getenv("S03_ENABLED", "false").lower() == "true":
    configure_route_guard(app, os.getenv("S03_POLICY_FILE", "/app/common/security/runtime-policy.json"))
