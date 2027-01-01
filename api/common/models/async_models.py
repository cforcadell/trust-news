from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator
from typing import Any, Dict, List, Literal, Optional
from enum import Enum, IntEnum
from common.models.veredicto import Validacion
from common.models.protocol_models import (
    AssertionContext,
    AssertionsDocumentV2,
    AssertionValidationPayloadV2,
    CategoryId,
    ContextConfidence,
    EnrichedAssertion,
    SearchHints,
    SourceDocumentStorage,
    build_assertions_document_v2,
    build_assertion_validation_payload_v2,
)
from common.routing_taxonomy import TAXONOMY_VERSION, EvidenceKind, TopicCode, validate_topic_category
from common.utils.evidence import EvidenceItem
from common.models.evaluation import EvaluationContext


class OperationalMessage(BaseModel):
    evaluation: EvaluationContext = Field(default_factory=EvaluationContext)



# ============================================================
# 🔹 COMMON MODELS
# ============================================================



class Multihash(BaseModel):
    """Represents a hash with its function and size (e.g., utilized for IPFS or SHA256 h./ashes)."""
    hash_function: str
    hash_size: str
    digest: str


class ValidatorAddress(BaseModel):
    address: str 


class Assertion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    """Represents one assertion with the on-chain category id as its identity."""
    idAssertion: Optional[str] = None
    text: str
    categoryId: CategoryId
    assertion_id: Optional[int | str] = None
    assertion_index: Optional[int] = None
    topic_code: TopicCode
    evidence_kind: EvidenceKind
    taxonomy_version: Literal["routing-taxonomy-v2"] = TAXONOMY_VERSION
    context: AssertionContext
    search_hints: SearchHints = Field(default_factory=SearchHints)
    context_confidence: ContextConfidence = Field(default_factory=ContextConfidence)

    @model_validator(mode="after")
    def validate_topic_for_category(self):
        validate_topic_category(self.topic_code, self.categoryId)
        return self

    def model_post_init(self, __context):
        if self.assertion_id is None and self.idAssertion is not None:
            self.assertion_id = self.idAssertion
        if self.idAssertion is None and self.assertion_id is not None:
            self.idAssertion = str(self.assertion_id)
        if self.assertion_index is None:
            try:
                self.assertion_index = max(0, int(self.assertion_id or self.idAssertion or 1) - 1)
            except Exception:
                self.assertion_index = 0

    def to_enriched(self) -> EnrichedAssertion:
        return EnrichedAssertion(
            assertion_id=self.assertion_id or self.idAssertion or 1,
            assertion_index=self.assertion_index or 0,
            text=self.text,
            categoryId=self.categoryId,
            topic_code=self.topic_code,
            evidence_kind=self.evidence_kind,
            taxonomy_version=self.taxonomy_version,
            context=self.context,
            search_hints=self.search_hints,
            context_confidence=self.context_confidence,
        )


class AssertionExtended(Assertion):
    """Extends Assertion with blockchain/validation details."""
    hash_asertion: Optional[str] = None
    validatorAddresses: Optional[List[ValidatorAddress]] = None


class Metadata(BaseModel):
    """Metadata about the document generation."""
    generated_by: str
    timestamp: float


class Document(BaseModel):
    """Document structure used before blockchain registration."""
    order_id: Optional[str] = None
    text: str
    assertions: List[Assertion]
    metadata: Optional[Metadata]


class VerifyInputModel(BaseModel):
    """Internal model to verify text and context."""
    text: str
    context: Optional[str] = None


class ValidationRegistrationModel(BaseModel):
    """Internal model for registering validation request details."""
    postId: str  # Kept as str for consistency
    assertion_id: str # Kept as str for consistency
    text: str
    context: Optional[str] = None


class ValidatorRegistrationInput(BaseModel):
    """Input model for registering a new validator."""
    name: str
    categories: Optional[List[CategoryId]] = None
    

    
class AsyncMessage(BaseModel):
    action: str
    order_id: str


class ValidationMode(str, Enum):
    BLOCKCHAIN = "BLOCKCHAIN"
    LIGHT = "LIGHT"


class ValidationExecutionStatus(str, Enum):
    COMPLETED = "COMPLETED"
    ERROR = "ERROR"


class ValidationErrorDetails(BaseModel):
    stage: str
    code: str
    message: str
    retryable: bool
    status_code: Optional[int] = None



# ============================================================
# 🔹 VALIDATOR CONFIG MODELS
# ============================================================
class ValidatorType(IntEnum):
    LLM_MEMORY_VALIDATION = 1
    LLM_SEARCH_VALIDATION = 2
    RAG_EVIDENCE_VALIDATION = 3
    DETERMINISTIC_VALIDATION = 4
    HUMAN = 5


class EvidenceSearchStrategy(str, Enum):
    LOCAL = "LOCAL"
    EXT_OFFICIAL_FIRST = "EXT_OFFICIAL_FIRST"
    EXT_ONLY_OFFICIAL = "EXT_ONLY_OFFICIAL"


def evidence_search_strategy_supported(validator_type: ValidatorType | int, strategy: EvidenceSearchStrategy | str | None) -> bool:
    try:
        parsed_type = validator_type if isinstance(validator_type, ValidatorType) else ValidatorType(int(validator_type))
        parsed_strategy = strategy if isinstance(strategy, EvidenceSearchStrategy) else EvidenceSearchStrategy(str(strategy).upper())
    except (TypeError, ValueError):
        return False
    return parsed_type == ValidatorType.RAG_EVIDENCE_VALIDATION and parsed_strategy is not None



VALIDATOR_TYPE_WEIGHTS = {
    ValidatorType.LLM_MEMORY_VALIDATION: 0.25,
    ValidatorType.LLM_SEARCH_VALIDATION: 0.5,
    ValidatorType.RAG_EVIDENCE_VALIDATION: 1.0,
    ValidatorType.DETERMINISTIC_VALIDATION: 1.0,
    ValidatorType.HUMAN: 0.1,
}


def get_validator_type_weight(
    validator_type: ValidatorType | int | str | None,
    weights: dict | None = None,
) -> float:
    try:
        parsed = ValidatorType(int(validator_type))
    except Exception:
        try:
            parsed = ValidatorType[str(validator_type)]
        except Exception:
            parsed = ValidatorType.LLM_MEMORY_VALIDATION
    if weights:
        configured_weight = weights.get(parsed.name, weights.get(str(int(parsed))))
        if configured_weight is not None:
            try:
                return float(configured_weight)
            except (TypeError, ValueError):
                pass
    return VALIDATOR_TYPE_WEIGHTS.get(parsed, 0.25)


def default_validator_type_weights() -> dict[str, float]:
    return {validator_type.name: weight for validator_type, weight in VALIDATOR_TYPE_WEIGHTS.items()}


def normalize_validation_result(result: Any) -> str:
    raw = getattr(result, "name", result)
    if isinstance(raw, int):
        if raw == 1:
            return "TRUE"
        if raw == 2:
            return "FALSE"
        return "UNKNOWN"
    value = str(raw or "").upper()
    if value in {"TRUE"}:
        return "TRUE"
    if value in {"FALSE"}:
        return "FALSE"
    return "UNKNOWN"


class ValidatorStatus(IntEnum):
    Registered = 1
    Unregistered = 2
    Banned = 3


class ValidatorConfig(BaseModel):
    name: str
    type: ValidatorType = ValidatorType.LLM_MEMORY_VALIDATION
    provider: str
    model: str
    config_version: int = 0
    service_url: Optional[str] = None
    active_date: str
    updated_date: str
    end_date: Optional[str] = None
    status: ValidatorStatus = ValidatorStatus.Registered
    evidence_search_url: Optional[str] = None
    evidence_search_strategy: Optional[EvidenceSearchStrategy] = None
    fallback_behaviour: Optional[str] = None


class ValidatorConfigOnChain(BaseModel):
    validator: str
    ipfs_hash: str
    config: Optional[ValidatorConfig] = None


class ValidatorConfigEventPayload(BaseModel):
    validator: str
    ipfs_hash: Optional[str] = None
    config: Optional[ValidatorConfig] = None
    categories: Optional[List[CategoryId]] = None
    source: Optional[str] = None
    timestamp: Optional[str] = None
    metrics_reset_at: Optional[str] = None


class ValidatorConfigEvent(BaseModel):
    action: str = "new_validator_config"
    order_id: str = ""
    payload: ValidatorConfigEventPayload


class ValidatorWithValidationsResponse(BaseModel):
    validator: str
    ipfs_hash: Optional[str] = None
    config: Optional[ValidatorConfig] = None
    validations: List[Dict[str, Any]] = Field(default_factory=list)

# ============================================================
# 🔹 GENERATE ASSERTIONS
# ============================================================

class TextoEntrada(BaseModel):
    text: str



class PublishRequest(BaseModel):
    evaluation: EvaluationContext = Field(default_factory=EvaluationContext)
    text: str
    validation_mode: ValidationMode = ValidationMode.LIGHT
    source_url: Optional[str] = None
    source_domain: Optional[str] = None


class GenerateAssertionsPayload(BaseModel):
    evaluation: EvaluationContext = Field(default_factory=EvaluationContext)
    text: str
    validation_mode: ValidationMode = ValidationMode.LIGHT
    source_url: Optional[str] = None
    source_domain: Optional[str] = None


class GenerateAssertionsRequest(OperationalMessage):
    action: str = "generate_assertions"
    order_id: str
    payload: GenerateAssertionsPayload


class GenerationValidationIssue(BaseModel):
    """Sanitized schema failure for one generated assertion."""

    model_config = ConfigDict(extra="forbid")
    code: str
    assertion_index: Optional[int] = None
    assertion_id: Optional[str] = None
    location: str
    message: str
    jurisdiction_scope: Optional[str] = None
    present_jurisdiction_fields: List[str] = Field(default_factory=list)


class GenerationEvaluationTrace(BaseModel):
    """Operational diagnostics; never embedded in the published assertions document."""

    model_config = ConfigDict(extra="forbid")
    provider: str
    model: Optional[str] = None
    temperature: float
    config_version: int = 0
    structured_attempts: int = 0
    repair_used: bool = False
    duration_seconds: float = 0.0
    request_build_seconds: Optional[float] = None
    structured_completion_seconds: Optional[float] = None
    parse_seconds: Optional[float] = None
    status: Literal["COMPLETED", "FAILED"]
    error_type: Optional[str] = None
    assertion_count: int = 0
    generation_outcome: Optional[Literal["COMPLETE", "PARTIAL", "FAILED"]] = None
    candidate_count: Optional[int] = None
    discarded_assertion_count: int = 0
    discarded_assertions: List[GenerationValidationIssue] = Field(default_factory=list)
    discarded_diagnostics_truncated: bool = False
    validation_issues: List[GenerationValidationIssue] = Field(default_factory=list)
    usage: List[Dict[str, Optional[int]]] = Field(default_factory=list)


class AssertionGeneratedPayload(BaseModel):
    evaluation_capture: Optional[Dict[str, Any]] = None
    execution_metrics: Optional[Dict[str, Any]] = None
    model_config = ConfigDict(extra="forbid")

    assertions_document: AssertionsDocumentV2
    evaluation_trace: Optional[GenerationEvaluationTrace] = None


class AssertionsGeneratedResponse(OperationalMessage):
    action: str = "assertions_generated"
    order_id: str
    payload: AssertionGeneratedPayload


class AssertionsNotGeneratedPayload(BaseModel):
    evaluation_capture: Optional[Dict[str, Any]] = None
    execution_metrics: Optional[Dict[str, Any]] = None
    text: str
    publisher: str
    error: str
    attempts: int
    error_details: Optional[ValidationErrorDetails] = None
    evaluation_trace: Optional[GenerationEvaluationTrace] = None


class AssertionsNotGeneratedResponse(OperationalMessage):
    action: str = "assertions_not_generated"
    order_id: str
    payload: AssertionsNotGeneratedPayload


# ============================================================
# 🔹 ASERCIONES YA GENERADAS
# ============================================================   
    
class PreGeneratedAssertion(Assertion):
    pass

class PublishWithAssertionsRequest(BaseModel):
    evaluation: EvaluationContext = Field(default_factory=EvaluationContext)
    text: str
    assertions: List[PreGeneratedAssertion]
    validation_mode: ValidationMode = ValidationMode.LIGHT
    source_url: Optional[str] = None
    source_domain: Optional[str] = None

# ============================================================
# 🔹 UPLOAD IPFS
# ============================================================

class UploadIpfsPayload(BaseModel):
    document: Dict[str, Any] | Document | AssertionsDocumentV2


class UploadIpfsRequest(OperationalMessage):
    action: str = "upload_ipfs"
    order_id: str
    payload: UploadIpfsPayload


class IpfsUploadedPayload(BaseModel):
    cid: str


class IpfsUploadedResponse(OperationalMessage):
    action: str = "ipfs_uploaded"
    order_id: str
    payload: IpfsUploadedPayload


# ============================================================
# 🔹 REGISTER BLOCKCHAIN
# ============================================================

class RegisterBlockchainPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["register-blockchain-v2"] = "register-blockchain-v2"
    cid: str
    publisher: str


class RegisterBlockchainRequest(OperationalMessage):
    action: str = "register_blockchain"
    order_id: str
    payload: RegisterBlockchainPayload



class BlockchainAssertionRegistration(BaseModel):
    """Compact on-chain assignment; enriched assertion data remains in IPFS/MongoDB."""

    model_config = ConfigDict(extra="forbid")

    idAssertion: str
    assertion_index: int = Field(ge=0)
    categoryId: CategoryId
    hash_asertion: Optional[str] = None
    validatorAddresses: List[ValidatorAddress] = Field(default_factory=list)


class BlockchainRegisteredPayload(BaseModel):
    postId: str
    cid: str
    hash_text: str
    assertions: List[BlockchainAssertionRegistration]
    tx_hash: str


class BlockchainRegistrationFailedPayload(BaseModel):
    stage: str
    code: str
    message: str
    retryable: bool = False
    tx_hash: Optional[str] = None


class BlockchainRegisteredResponse(OperationalMessage):
    action: str = "blockchain_registered"
    order_id: str
    payload: BlockchainRegisteredPayload


class BlockchainRegistrationFailedResponse(OperationalMessage):
    action: str = "blockchain_registration_failed"
    order_id: str
    payload: BlockchainRegistrationFailedPayload




# ============================================================
# 🔹 REQUEST VALIDATION
# ============================================================

class RequestValidationPayload(BaseModel):
    """Payload to request a specific assertion validation (External Request)."""
    postId: str
    idValidator: str
    idAssertion: str
    text: str
    context: Optional[str] = None
    validation_mode: ValidationMode = ValidationMode.BLOCKCHAIN
    assertion_validation_payload: Optional[AssertionValidationPayloadV2] = None
    source_document_cid: Optional[str] = None


class RequestValidationRequest(OperationalMessage):
    action: str = "request_validation"
    order_id: str
    payload: RequestValidationPayload




# ============================================================
# 🔹 VALIDATION COMPLETED/FAILED
# ============================================================

class ValidationCompletedPayload(BaseModel):
    evaluation_citation_trace: Optional[Dict[str, Any]] = None
    evaluation_capture: Optional[Dict[str, Any]] = None
    execution_metrics: Optional[Dict[str, Any]] = None
    """Model for a completed or failed blockchain validation execution."""
    postId: str
    idValidator: str
    idAssertion: str
    approval: Optional[Validacion] = None
    text: str
    tx_hash: Optional[str] = None
    validator_alias: str = ""
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    llm_usage: Optional[Dict[str, Optional[int]]] = None
    resolved_model: Optional[str] = None
    llm_config_version: Optional[int] = None
    validation_mode: ValidationMode = ValidationMode.BLOCKCHAIN
    sources: Optional[List[EvidenceItem]] = None
    sources_declared: Optional[List[EvidenceItem]] = None
    evidence_used: Optional[List[EvidenceItem]] = None
    evidence_validation: Optional[Dict[str, Any]] = None
    evidence_search_response: Optional[Dict[str, Any]] = None
    search_policy: Optional[Dict[str, Any]] = None
    execution_status: ValidationExecutionStatus
    error: Optional[str] = None
    error_details: Optional[ValidationErrorDetails] = None

    @model_validator(mode="after")
    def require_execution_result(self):
        if self.execution_status == ValidationExecutionStatus.COMPLETED and self.approval is None:
            raise ValueError("Completed blockchain validation requires approval")
        if self.execution_status == ValidationExecutionStatus.ERROR and not self.error:
            raise ValueError("Failed blockchain validation requires error")
        return self


class ValidationCompletedResponse(OperationalMessage):
    action: str = "validation_completed"
    order_id: str = ""  # Optional - news-chain may not have order_id, only postId
    payload: ValidationCompletedPayload


    

# ============================================================
# 🔹 LIGHT VALIDATION KAFKA FLOW
# ============================================================

class LightValidationRequestPayload(BaseModel):
    order_id: str
    postId: Optional[str] = None
    validation_mode: ValidationMode = ValidationMode.LIGHT
    assertion_index: int
    idAssertion: str
    assertion_text: str
    categoryId: CategoryId
    validator_id: str
    original_text: Optional[str] = None
    client_id: Optional[str] = None
    correlation_id: str
    timestamp: str
    assertion_validation_payload: Optional[AssertionValidationPayloadV2] = None


class LightValidationRequest(OperationalMessage):
    action: str = "light_validation_request"
    order_id: str
    payload: LightValidationRequestPayload


class LightValidationResponsePayload(BaseModel):
    evaluation_capture: Optional[Dict[str, Any]] = None
    execution_metrics: Optional[Dict[str, Any]] = None
    order_id: str
    validation_mode: ValidationMode = ValidationMode.LIGHT
    assertion_index: int
    idAssertion: str
    validator_id: str
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    llm_usage: Optional[Dict[str, Optional[int]]] = None
    resolved_model: Optional[str] = None
    llm_config_version: Optional[int] = None
    categoryId: CategoryId
    verdict: Optional[Validacion] = None
    description: str
    confidence: Optional[float | str] = None
    sources: Optional[List[EvidenceItem]] = None
    sources_declared: Optional[List[EvidenceItem]] = None
    evidence_used: Optional[List[EvidenceItem]] = None
    evidence_validation: Optional[Dict[str, Any]] = None
    evaluation_citation_trace: Optional[Dict[str, Any]] = None
    assertion_validation_payload: Optional[Dict[str, Any]] = None
    evidence_search_response: Optional[Dict[str, Any]] = None
    search_policy: Optional[Dict[str, Any]] = None
    timestamp: str
    correlation_id: str
    execution_status: ValidationExecutionStatus
    error: Optional[str] = None
    error_details: Optional[ValidationErrorDetails] = None

    @model_validator(mode="after")
    def validate_execution_result(self):
        if self.execution_status == ValidationExecutionStatus.COMPLETED:
            if self.verdict is None:
                raise ValueError("COMPLETED validation requires verdict")
            if self.error is not None or self.error_details is not None:
                raise ValueError("COMPLETED validation cannot contain error data")
        else:
            if self.verdict is not None:
                raise ValueError("ERROR validation cannot contain verdict")
            if self.error_details is None:
                raise ValueError("ERROR validation requires error_details")
        return self


class LightValidationResponse(OperationalMessage):
    action: str = "light_validation_completed"
    order_id: str
    payload: LightValidationResponsePayload

class ValidatorAPIResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resultado: Literal["TRUE", "FALSE", "UNKNOWN"]
    descripcion: str
    confidence: Optional[Literal["HIGH", "MEDIUM", "LOW"]] = None
    sources: Optional[List[EvidenceItem]] = None
    evidence_used: Optional[List[EvidenceItem]] = None


class RAGValidationEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    context_id: str = Field(min_length=1)
    supports: bool
    reason: str = Field(min_length=1)


class RAGValidatorAPIResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resultado: Literal["TRUE", "FALSE", "UNKNOWN"]
    descripcion: str = Field(min_length=1)
    confidence: Literal["HIGH", "MEDIUM", "LOW"]
    evidence_used: List[RAGValidationEvidence]

    @model_validator(mode="after")
    def require_evidence_for_decisive_verdict(self):
        if self.resultado in {"TRUE", "FALSE"} and not self.evidence_used:
            raise ValueError("TRUE/FALSE require at least one evidence_used entry")
        return self

# ============================================================
# 🔹 CONSISTENCY MODELS
# ============================================================
class ConsistencyCheckResult(BaseModel):
    """Modelo para un resultado de prueba de consistencia."""
    test: str
    toCompare: Optional[str | int | float] = None
    compared: Optional[str | int | float] = None
    result: str # "OK", "KO", o "SKIP"
    details: Optional[str] = None # Para añadir información de error si es KO
    
    
# ============================================================
# 🔹 EXTRACT FROM URL
# ============================================================    
    
# Modelo Pydantic para la request
class ExtractTextRequest(BaseModel):
    url: HttpUrl  # Valida que sea una URL válida

# Modelo Pydantic para la response
class ExtractedTextResponse(BaseModel):
    url: str
    title: str
    text: str
