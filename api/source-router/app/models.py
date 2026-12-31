from datetime import datetime
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from common.utils.retrieval_context import words
from common.models.evidence_models import PreferredSource, RoutingEvidenceMetadata, SourceDocument, SourceRelationshipMetadata
from common.models.protocol_models import JurisdictionContext
from common.search.normalization import normalize_domain
from common.routing_taxonomy import (
    TAXONOMY_VERSION,
    AuthorityLevel,
    EvidenceKind,
    MatchLevel,
    SourceType,
    TopicCode,
)


def _normalized_discovery_terms(values: Any) -> list[str]:
    if values is None:
        return []
    if not isinstance(values, list):
        raise ValueError("discovery terms must be a list")
    normalized = []
    seen = set()
    for value in values:
        text = re.sub(r"[\x00-\x1f\x7f]+", " ", str(value or ""))
        text = " ".join(text.split())[:300].strip()
        key = text.casefold()
        if text and key not in seen:
            seen.add(key)
            normalized.append(text)
    return normalized


class DiscoveryContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_text: str = Field(default="", max_length=6000)
    source_entity_terms: list[str] = Field(default_factory=list, max_length=5)
    entity_terms: list[str] = Field(default_factory=list, max_length=5)
    search_terms: list[str] = Field(default_factory=list, max_length=6)

    @field_validator("entity_terms", "search_terms", "source_entity_terms", mode="before")
    @classmethod
    def normalize_terms(cls, values: Any) -> list[str]:
        return _normalized_discovery_terms(values)

    def target_words(self):
        return words(" ".join(self.search_terms)) if self.claim_text else set()

    def has_terms(self) -> bool:
        return bool(self.entity_terms or self.search_terms or self.source_entity_terms or self.claim_text)


class ResolveRouteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    topic_code: TopicCode
    evidence_kind: EvidenceKind
    jurisdiction: JurisdictionContext
    language: str = "unknown"
    discovery_context: DiscoveryContext = Field(default_factory=DiscoveryContext)

    @field_validator("language")
    @classmethod
    def normalize_language(cls, value: str) -> str:
        normalized = str(value or "unknown").strip().lower()
        return normalized[:8] or "unknown"


class RouteSignature(BaseModel):
    model_config = ConfigDict(extra="forbid")
    taxonomy_version: Literal["routing-taxonomy-v2"] = TAXONOMY_VERSION
    topic_code: TopicCode
    evidence_kind: EvidenceKind
    jurisdiction: JurisdictionContext
    jurisdiction_key: str
    discovery_context_key: str | None = None


class CandidateSource(BaseModel):
    domain: str
    url: str
    title: str = ""
    snippet: str = ""
    provider_score: float | None = None
    provider_metadata: dict[str, Any] = Field(default_factory=dict)
    documents: list[SourceDocument] = Field(default_factory=list, max_length=5)

    @field_validator("domain", mode="before")
    @classmethod
    def normalize_candidate_domain(cls, value: str) -> str:
        domain = normalize_domain(value)
        if not domain:
            raise ValueError("candidate domain is required")
        return domain

    def retained_documents(self) -> list[SourceDocument]:
        """Use server-owned discovery hints, including the legacy primary URL."""
        return self.documents or [SourceDocument(url=self.url, title=self.title[:1000], snippet=self.snippet[:2000])]


class SourceClassificationFields(BaseModel):
    model_config = ConfigDict(extra="forbid")
    domain: str
    source_type: SourceType = SourceType.UNKNOWN
    authority_level: AuthorityLevel = AuthorityLevel.UNKNOWN
    jurisdictions: list[JurisdictionContext] = Field(default_factory=list)
    topic_codes: list[TopicCode] = Field(default_factory=list)
    evidence_kinds: list[EvidenceKind] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    topic_match: MatchLevel = MatchLevel.UNKNOWN
    evidence_kind_match: MatchLevel = MatchLevel.UNKNOWN
    semantic_relevance: float = Field(default=0, ge=0, le=1)
    classification_confidence: float = Field(default=0, ge=0, le=1)
    reason: str = ""

    @field_validator("domain", mode="before")
    @classmethod
    def normalize_classified_domain(cls, value: str) -> str:
        domain = normalize_domain(value)
        if not domain:
            raise ValueError("classified domain is required")
        return domain

    @field_validator("authority_level", mode="before")
    @classmethod
    def normalize_authority_level(cls, value: Any) -> Any:
        if isinstance(value, AuthorityLevel):
            return value
        normalized = str(value or "").strip().upper()
        aliases = {
            "LOCAL": AuthorityLevel.LOCAL_PRIMARY,
            "REGIONAL": AuthorityLevel.REGIONAL_PRIMARY,
            "NATIONAL": AuthorityLevel.NATIONAL_PRIMARY,
            "SUPRANATIONAL": AuthorityLevel.SUPRANATIONAL_PRIMARY,
            "INTERNATIONAL": AuthorityLevel.INTERNATIONAL_PRIMARY,
            "GLOBAL": AuthorityLevel.GLOBAL_PRIMARY,
            "SECONDARY": AuthorityLevel.SECONDARY_AUTHORITATIVE,
        }
        return aliases.get(normalized, normalized)

    @field_validator("languages")
    @classmethod
    def normalize_languages(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(str(value).strip().lower()[:8] for value in values if str(value).strip()))


class ClassificationDecision(SourceClassificationFields, SourceRelationshipMetadata):
    """Model-owned decisions, excluding discovery documents and server scores."""


class SourceClassification(SourceClassificationFields, RoutingEvidenceMetadata):
    provider_score: float | None = None


class ClassificationBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    classifications: list[ClassificationDecision]


class DomainProfile(BaseModel):
    eligibility_policy_version: int = 0
    model_config = ConfigDict(extra="forbid")
    domain: str
    source_type: SourceType
    authority_level: AuthorityLevel
    jurisdictions: list[JurisdictionContext]
    topic_codes: list[TopicCode]
    evidence_kinds: list[EvidenceKind]
    languages: list[str]
    classification_confidence: float = Field(ge=0, le=1)
    reason: str
    taxonomy_version: Literal["routing-taxonomy-v2"] = TAXONOMY_VERSION
    profile_version: str
    classification_model: str
    classification_config_version: int = 0
    created_at: datetime
    updated_at: datetime
    last_verified_at: datetime

    @field_validator("domain", mode="before")
    @classmethod
    def normalize_profile_domain(cls, value: str) -> str:
        domain = normalize_domain(value)
        if not domain:
            raise ValueError("profile domain is required")
        return domain


class RouteCandidate(RoutingEvidenceMetadata):
    model_config = ConfigDict(extra="forbid")
    domain: str
    topic_match: MatchLevel
    evidence_kind_match: MatchLevel
    semantic_relevance: float = Field(ge=0, le=1)
    provider_score: float | None = None
    reason: str
    base_score: float = Field(ge=0, le=1)


class RoutedSource(PreferredSource):
    pass


RouteDiagnosticCode = Literal[
    "CLASSIFICATION_FAILED", "CLASSIFICATION_PARTIAL", "PROFILE_FALLBACK",
    "CLASSIFICATION_TIMEOUT", "NO_DISCOVERY_CANDIDATES", "NO_ELIGIBLE_SOURCES",
]


class RejectedDomainDetail(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: str
    reasons: list[str] = Field(default_factory=list)


class RouteDiagnostics(BaseModel):
    relationship_warnings: list[RejectedDomainDetail] = Field(default_factory=list)
    unresolved_jurisdiction: bool = False
    rejection_counts: dict[str, int] = Field(default_factory=dict)
    recovery_attempted: bool = False
    recovery_reasons: list[str] = Field(default_factory=list)
    discovered_domains: list[str] = Field(default_factory=list)
    classified_domains: list[str] = Field(default_factory=list)
    rejected_domains: list[str] = Field(default_factory=list)
    rejected_domain_details: list[RejectedDomainDetail] = Field(default_factory=list)
    failed_domains: list[str] = Field(default_factory=list)
    fallback_domains: list[str] = Field(default_factory=list)
    classification_error_code: Literal["CLASSIFICATION_TIMEOUT", "CLASSIFICATION_FAILED"] | None = None


class RouteDocument(BaseModel):
    eligibility_policy_version: int = 0
    model_config = ConfigDict(extra="forbid")
    route_key: str
    route_signature: RouteSignature
    candidates: list[RouteCandidate] = Field(default_factory=list)
    router_version: str
    discovery_provider: str
    discovery_config: dict[str, Any] | None = None
    classification_model: str
    classification_config_version: int = 0
    created_at: datetime
    updated_at: datetime
    last_refreshed_at: datetime
    refresh_after: datetime
    degraded: bool = False
    diagnostic_code: RouteDiagnosticCode | None = None
    diagnostics: RouteDiagnostics = Field(default_factory=RouteDiagnostics)


class ResolveRouteResponse(BaseModel):
    evaluation_capture: dict[str, Any] | None = None
    execution_metrics: dict[str, Any] | None = None
    route_key: str
    route_state: Literal["FRESH", "MISSING", "STALE"]
    sources: list[RoutedSource] = Field(default_factory=list)
    router_version: str
    taxonomy_version: Literal["routing-taxonomy-v2"] = TAXONOMY_VERSION
    stale_route_used: bool = False
    degraded: bool = False
    diagnostic_code: RouteDiagnosticCode | None = None
    diagnostics: RouteDiagnostics = Field(default_factory=RouteDiagnostics)
    evaluation_trace: dict[str, Any] | None = None


class StoredRouteResponse(RouteDocument):
    route_state: Literal["FRESH", "STALE"]
