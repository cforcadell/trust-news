from common.routing_taxonomy import AuthorityLevel, EVIDENCE_SOURCE_TYPES, JurisdictionScope, MatchLevel

from .models import RouteSignature, SourceClassification


# An intergovernmental organisation can publish a primary legal or governmental
# record for its own supranational jurisdiction.  Its institutional role is
# equivalent to a government authority for those evidence kinds; treating the
# two labels as mutually exclusive leaves authoritative public registers out of
# LOCAL routes.
SUPRANATIONAL_OFFICIAL_EVIDENCE_KINDS = {
    "LEGAL_TEXT", "REGULATORY_DECISION", "GOVERNMENT_RECORD", "PUBLIC_STATEMENT",
}


def jurisdiction_is_eligible(signature: RouteSignature, source: SourceClassification) -> bool:
    target = signature.jurisdiction
    for jurisdiction in source.jurisdictions:
        if jurisdiction.scope == JurisdictionScope.GLOBAL:
            return True
        if target.scope == JurisdictionScope.GLOBAL and jurisdiction.scope != JurisdictionScope.UNKNOWN:
            return True
        if jurisdiction.scope == JurisdictionScope.SUPRANATIONAL:
            if target.scope == JurisdictionScope.SUPRANATIONAL:
                if jurisdiction.jurisdiction_code == target.jurisdiction_code:
                    return True
            elif target.country_code in jurisdiction.applicable_country_codes:
                return True
            continue
        if target.scope == JurisdictionScope.UNKNOWN:
            continue
        if target.scope == JurisdictionScope.SUPRANATIONAL:
            continue
        if jurisdiction.country_code != target.country_code:
            continue
        if jurisdiction.scope == JurisdictionScope.COUNTRY:
            return True
        if target.scope == JurisdictionScope.COUNTRY:
            return jurisdiction.scope in {JurisdictionScope.REGION, JurisdictionScope.LOCAL}
        if jurisdiction.region_code != target.region_code:
            continue
        if jurisdiction.scope == JurisdictionScope.REGION or target.scope == JurisdictionScope.REGION:
            return jurisdiction.scope in {JurisdictionScope.REGION, JurisdictionScope.LOCAL}
        if (target.scope == JurisdictionScope.LOCAL
                and jurisdiction.scope == JurisdictionScope.LOCAL
                and jurisdiction.jurisdiction_code == target.jurisdiction_code):
            return True
    return False


def territorial_coverage(signature, source):
    """Describe admissible source coverage without expanding its jurisdiction."""
    if not jurisdiction_is_eligible(signature, source):
        return "UNKNOWN"
    target = signature.jurisdiction
    for jurisdiction in source.jurisdictions:
        if jurisdiction.scope == JurisdictionScope.GLOBAL or jurisdiction.routing_key() == target.routing_key():
            return "FULL"
        if target.scope not in {JurisdictionScope.GLOBAL, JurisdictionScope.UNKNOWN}:
            if jurisdiction.scope == JurisdictionScope.SUPRANATIONAL and target.country_code in jurisdiction.applicable_country_codes:
                return "FULL"
            if jurisdiction.country_code == target.country_code:
                if jurisdiction.scope == JurisdictionScope.COUNTRY:
                    return "FULL"
                if (target.scope == JurisdictionScope.LOCAL and jurisdiction.scope == JurisdictionScope.REGION
                        and jurisdiction.region_code == target.region_code):
                    return "FULL"
    return "PARTIAL"


PRODUCER_EVIDENCE_KINDS = {
    "STATISTICAL_DATA", "RESEARCH_PUBLICATION", "COMPANY_DISCLOSURE",
    "PUBLIC_STATEMENT", "PRIMARY_DOCUMENT",
}


def is_documented_producer(signature, source):
    return (source.source_data_relationship == "PRODUCER"
            and bool(source.producer_name) and bool(source.relationship_document_urls)
            and signature.evidence_kind.value in PRODUCER_EVIDENCE_KINDS
            and source.topic_match == MatchLevel.EXACT
            and source.evidence_kind_match == MatchLevel.EXACT
            and source.source_type.value not in {"UNKNOWN", "OTHER"})


def source_type_is_eligible(signature: RouteSignature, source: SourceClassification) -> bool:
    """Accept the normal taxonomy mapping plus equivalent primary EU-style records."""
    if is_documented_producer(signature, source):
        return True
    if source.source_type in EVIDENCE_SOURCE_TYPES[signature.evidence_kind]:
        return True
    return (
        getattr(source.source_type, "value", source.source_type) == "INTERGOVERNMENTAL_ORGANIZATION"
        and source.authority_level == AuthorityLevel.SUPRANATIONAL_PRIMARY
        and signature.evidence_kind.value in SUPRANATIONAL_OFFICIAL_EVIDENCE_KINDS
    )


def rejection_reasons(signature: RouteSignature, source: SourceClassification) -> list[str]:
    """Evaluate each production predicate once for selection and diagnostics."""
    reasons = []
    if source.topic_match == MatchLevel.NONE:
        reasons.append("TOPIC_MISMATCH")
    if source.evidence_kind_match == MatchLevel.NONE:
        reasons.append("EVIDENCE_KIND_MISMATCH")
    if not source_type_is_eligible(signature, source):
        reasons.append("SOURCE_TYPE_INELIGIBLE")
    if not jurisdiction_is_eligible(signature, source):
        reasons.append("JURISDICTION_MISMATCH")
    if source.authority_level in {AuthorityLevel.UNKNOWN, AuthorityLevel.OTHER} and not is_documented_producer(signature, source):
        reasons.append("AUTHORITY_INELIGIBLE")
    return reasons


def is_eligible(signature: RouteSignature, source: SourceClassification) -> bool:
    return not rejection_reasons(signature, source)


def eligible_sources(signature: RouteSignature, sources: list[SourceClassification]) -> list[SourceClassification]:
    return [source for source in sources if is_eligible(signature, source)]
