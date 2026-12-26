from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, model_validator

from common.models.async_models import Assertion, ValidationErrorDetails, ValidationExecutionStatus, ValidationMode, ValidatorConfig
from common.models.evaluation import EvaluationContext
from common.models.veredicto import Validacion
from common.models.protocol_models import CategoryId
from common.utils.evidence import EvidenceItem


class EventRecord(BaseModel):
    order_id: str
    action: str
    topic: str
    timestamp: int | str | float
    payload: Dict[str, Any] = Field(default_factory=dict)


class ValidationRecord(BaseModel):
    approval: Optional[Validacion] = None
    text: str = ""
    tx_hash: Optional[str] = None
    validator_alias: str = ""
    validator_config: Optional[Dict[str, Any]] = None
    validation_mode: Optional[ValidationMode] = None
    categoryId: Optional[CategoryId] = None
    assertion_index: Optional[int] = None
    correlation_id: Optional[str] = None
    sources: List[EvidenceItem] = Field(default_factory=list)
    sources_declared: List[EvidenceItem] = Field(default_factory=list)
    evidence_used: List[EvidenceItem] = Field(default_factory=list)
    evidence_validation: Optional[Dict[str, Any]] = None
    llm_usage: Optional[Dict[str, Optional[int]]] = None
    resolved_model: Optional[str] = None
    confidence: Optional[float | str] = None
    execution_status: ValidationExecutionStatus
    error: Optional[str] = None
    error_details: Optional[ValidationErrorDetails] = None
    response_time_seconds: Optional[float] = None
    validator_type: Optional[str] = None
    validator_type_weight: Optional[float] = None
    reputation_at_validation: Optional[float] = None
    effective_weight: Optional[float] = None
    weights_policy_version: Optional[str] = None
    legacy_dynamic_weight: bool = False

    @model_validator(mode="after")
    def validate_execution_result(self):
        if self.execution_status == ValidationExecutionStatus.COMPLETED and self.approval is None:
            raise ValueError("COMPLETED validation requires approval")
        if self.execution_status == ValidationExecutionStatus.ERROR:
            if self.approval is not None:
                raise ValueError("ERROR validation cannot contain approval")
            if self.error_details is None:
                raise ValueError("ERROR validation requires error_details")
        return self


OrderValidationMap = Dict[str, Dict[str, ValidationRecord]]


class ValidatorAssignment(BaseModel):
    idAssertion: str
    validatorAddresses: List[str] = Field(default_factory=list)
    text: Optional[str] = None
    categoryId: Optional[CategoryId] = None


class AssertionResultDetail(BaseModel):
    validator: str
    validator_type: str
    validator_type_weight: float
    evidence_search_strategy: Optional[str] = None
    preselected_domains: bool = False
    reputation: float
    reputation_at_validation: Optional[float] = None
    effective_weight: float
    weights_policy_version: Optional[str] = None
    legacy_dynamic_weight: bool = False
    result: str
    description: str = ""
    sources: List[EvidenceItem] = Field(default_factory=list)
    sources_declared: List[EvidenceItem] = Field(default_factory=list)
    evidence_used: List[EvidenceItem] = Field(default_factory=list)
    evidence_validation: Optional[Dict[str, Any]] = None


class AssertionResult(BaseModel):
    assertion_id: str
    assessment: Optional[Dict[str, Any]] = None
    verdict: str = "UNKNOWN"
    decision_status: str = "NO_VALID_RESPONSES"
    reason_code: str = "ALL_VALIDATIONS_FAILED"
    distribution: Dict[str, Any] = Field(default_factory=dict)
    counts: Dict[str, int] = Field(default_factory=dict)
    consensus_policy: Dict[str, Any] = Field(default_factory=dict)
    consensus_policy_version: str = "consensus-v2"
    indicators: Optional[Dict[str, Any]] = None
    scores: Dict[str, float] = Field(default_factory=lambda: {"TRUE": 0.0, "FALSE": 0.0, "UNKNOWN": 0.0})
    winner: Optional[str] = None
    validations_count: int = 0
    responses_count: int = 0
    errors_count: int = 0
    excluded_validators: List[str] = Field(default_factory=list)
    legacy_dynamic_weight: bool = False
    details: List[AssertionResultDetail] = Field(default_factory=list)


class OrderDocument(BaseModel):
    evaluation: EvaluationContext = Field(default_factory=EvaluationContext)
    order_id: str
    text: str = ""
    assertions: List[Assertion] = Field(default_factory=list)
    validation_mode: ValidationMode = ValidationMode.BLOCKCHAIN
    status: Optional[str] = None
    validators: List[ValidatorAssignment] = Field(default_factory=list)
    validation_requests: Dict[str, List[str]] = Field(default_factory=dict)
    validators_pending: int = 0
    validations: Dict[str, Dict[str, Dict[str, Any]]] = Field(default_factory=dict)
    assertion_results: Dict[str, AssertionResult] = Field(default_factory=dict)
    consensus_snapshot: Optional[Dict[str, Any]] = None
    consensus_validator_weights: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    created_at: Optional[datetime | str] = None
    updated_at: Optional[datetime | str] = None


class ValidatorCacheEntry(BaseModel):
    validator: str
    ipfs_hash: Optional[str] = None
    config: Optional[ValidatorConfig | Dict[str, Any]] = None
    categories: List[Any] = Field(default_factory=list)
    validator_type: Optional[int | str] = None
    reputation: float = 1.0
    updated_at: Optional[str] = None
    metrics_reset_at: Optional[str] = None
    source: Optional[str] = None
