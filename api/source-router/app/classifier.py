import asyncio
import json
import logging
import os

import httpx

from common.models.evidence_models import SourceRelationshipMetadata
from common.jurisdiction import JURISDICTION_CODE_RULES, normalize_jurisdiction
from common.llm import LLMProviderError, LLMRequest, LLMResponseError, acomplete, parse_structured_json
from common.routing_taxonomy import AuthorityLevel
from common.search.normalization import normalize_domain, normalize_url

from .config import Settings
from .models import CandidateSource, ClassificationBatch, ResolveRouteRequest, RouteSignature, SourceClassification, ClassificationDecision
from .signatures import route_key


logger = logging.getLogger(__name__)


class ClassificationResults(list):
    """Valid classifications plus unresolved domains for retries and auditing."""

    def __init__(self, values, failed_domains, usage=None, *, timed_out=False, relationship_warnings=None):
        super().__init__(values)
        self.failed_domains = sorted(failed_domains)
        self.usage = usage or []
        self.timed_out = timed_out
        self.relationship_warnings = relationship_warnings or []


class ClassificationTimeoutError(LLMProviderError):
    """The route classification budget expired without a usable result."""

    def __init__(self, provider: str):
        super().__init__(provider, "Source classification time budget exhausted")


def normalize_classification(row):
    """Repair redundant codes only; never expand geographic coverage."""
    if not isinstance(row, dict):
        return row
    result = dict(row)
    jurisdictions = result.get("jurisdictions")
    if not isinstance(jurisdictions, list):
        return result
    result["jurisdictions"] = [normalize_jurisdiction(value) for value in jurisdictions]
    return result


def validated_relationship(row, documents, cited_names):
    """Drop an unsupported optional relationship without weakening base eligibility."""
    unknown = SourceRelationshipMetadata().model_dump()
    try:
        relation = SourceRelationshipMetadata.model_validate({
            name: row[name] for name in SourceRelationshipMetadata.model_fields if name in row})
    except ValueError:
        return unknown, "RELATIONSHIP_SCHEMA_INVALID"
    discovered = {normalize_url(d.url): d.url for d in documents}
    try:
        if any(normalize_url(url) not in discovered for url in relation.relationship_document_urls):
            return unknown, "RELATIONSHIP_URL_NOT_DISCOVERED"
    except ValueError:
        return unknown, "RELATIONSHIP_URL_NOT_DISCOVERED"
    if relation.source_data_relationship == "PRODUCER":
        names = {name.strip().casefold(): name for name in cited_names}
        if relation.producer_name.strip().casefold() not in names:
            return unknown, "PRODUCER_ENTITY_NOT_CITED"
        if not relation.relationship_document_urls:
            return unknown, "PRODUCER_DOCUMENT_MISSING"
        relation.producer_name = names[relation.producer_name.strip().casefold()]
    relation.relationship_document_urls = list(dict.fromkeys(
        discovered[normalize_url(url)] for url in relation.relationship_document_urls))
    return relation.model_dump(), None


CLASSIFIER_PROMPT = """You classify discovered web sources for routing factual evidence searches.
Return exactly one JSON object with a top-level \"classifications\" array.
Return one classification for each candidate and only candidates in the input. Never return a bare JSON array.
Do not decide eligibility, selection, ranking, or truth. Do not add domains.
Classify stable domain properties (source_type, authority_level, jurisdictions, topics,
evidence kinds and languages) separately from this route's match fields.
Use INFRASTRUCTURE_OPERATOR for entities whose enduring institutional role is operating
shared physical or digital infrastructure and publishing first-party operational data.
Do not use it merely because a company owns infrastructure or reports about it.
This is an organization type, not a subject-area label; determine topic and evidence
matches independently from the candidate's actual content and the requested route.
The only allowed authority_level values are: {authority_levels}.
Use these exact authority_level values. For example, use NATIONAL_PRIMARY, never NATIONAL.
Use only enum values exposed by the JSON schema for every other taxonomy field. Never invent taxonomy values.
Allowed match values are EXACT, PARTIAL, NONE and UNKNOWN.
source_data_relationship is PRODUCER, DISTRIBUTOR, SECONDARY or UNKNOWN.
PRODUCER means the explicitly cited entity produced the requested report/data.
Use producer_name exactly from claim_metadata.discovery_context.source_entity_terms.
If no source entity is cited, use UNKNOWN and empty relationship fields, even for
an official office publishing its own data. Its institutional classification is independent.
Return decisions only. Never echo documents, snippets, titles, territorial_coverage or provider_score.
For PRODUCER require an EXACT topic and evidence match and cite supporting URLs
from this candidate's discovered documents in relationship_document_urls.
A company can produce original research or statistics without being a government
institution. Do not upgrade its institutional authority. Do not classify a source
as PRODUCER merely because it mentions the entity or requested topic.
DISTRIBUTOR and SECONDARY do not grant primary-source eligibility.
Never invent URLs. documents are discovery hints, not verified or citable evidence.
Jurisdiction rules (null means JSON null, not a string):
- COUNTRY: country_code is required; region_code and jurisdiction_code must be null;
  applicable_country_codes must be [].
- REGION: country_code and region_code are required; jurisdiction_code must be null;
  applicable_country_codes must be [].
- LOCAL: country_code, region_code and jurisdiction_code are required;
  applicable_country_codes must be [].
- SUPRANATIONAL: jurisdiction_code is required (for example EU); country_code and
  region_code must be null; applicable_country_codes lists supported member countries.
- GLOBAL and UNKNOWN: all codes must be null and applicable_country_codes must be [].
Use the source's actual coverage. Never invent missing country or membership codes.
Input:\n{payload}""" + "\n" + JURISDICTION_CODE_RULES

CLASSIFICATION_MAX_ATTEMPTS = 2


async def classify_candidates(
    signature: RouteSignature,
    request: ResolveRouteRequest,
    candidates: list[CandidateSource],
    settings: Settings,
) -> list[SourceClassification]:
    if not candidates:
        return []
    candidate_documents = {normalize_domain(c.domain): c.retained_documents() for c in candidates}
    candidate_payloads = [{"domain": normalize_domain(c.domain), "documents": [
        document.model_dump() for document in candidate_documents[normalize_domain(c.domain)]]}
        for c in candidates]
    payload = {
        "route_signature": signature.model_dump(),
        "claim_metadata": request.model_dump(),
        "candidates": candidate_payloads,
    }
    prompt = CLASSIFIER_PROMPT.format(
        authority_levels=", ".join(item.value for item in AuthorityLevel),
        payload=json.dumps(payload, ensure_ascii=False),
    )
    allowed = {normalize_domain(candidate.domain) for candidate in candidates}
    provider_scores = {normalize_domain(candidate.domain): candidate.provider_score for candidate in candidates}
    accepted: dict[str, SourceClassification] = {}
    usage = []
    relationship_warnings = []
    key = route_key(signature)
    budget = max(1.0, float(os.getenv("SOURCE_ROUTER_CLASSIFICATION_BUDGET_SECONDS", "90")))
    deadline = asyncio.get_running_loop().time() + budget
    timed_out = False
    for attempt in range(CLASSIFICATION_MAX_ATTEMPTS):
        remaining = deadline - asyncio.get_running_loop().time()
        if remaining <= 0:
            timed_out = True
            break
        started = asyncio.get_running_loop().time()
        try:
            logger.info("Classification attempt started route_key=%s attempt=%s candidates=%s", key, attempt + 1, len(allowed - accepted.keys()))
            response = await asyncio.wait_for(acomplete(
                settings.llm_provider,
                LLMRequest(
                    prompt=prompt,
                    model=settings.llm_model,
                    temperature=settings.llm_temperature,
                    response_model=ClassificationBatch,
                    # A malformed row must not discard valid classifications.
                    # The provider still receives the complete strict schema.
                    strict_response_validation=False,
                ),
            ), timeout=remaining)
            logger.info("Classification attempt finished route_key=%s attempt=%s seconds=%.3f", key, attempt + 1, asyncio.get_running_loop().time() - started)
            reported_usage = getattr(response, "usage", None)
            usage.append(reported_usage.model_dump(mode="json") if reported_usage else {})
        except TimeoutError:
            timed_out = True
            logger.warning("Classification attempt timed out route_key=%s attempt=%s seconds=%.3f", key, attempt + 1, asyncio.get_running_loop().time() - started)
            break
        except (LLMProviderError, LLMResponseError) as exc:
            if isinstance(getattr(exc, "__cause__", None), httpx.TimeoutException):
                logger.warning("Classification provider timed out route_key=%s attempt=%s seconds=%.3f", key, attempt + 1, asyncio.get_running_loop().time() - started)
                if accepted:
                    timed_out = True
                    break
                if attempt + 1 < CLASSIFICATION_MAX_ATTEMPTS and asyncio.get_running_loop().time() < deadline:
                    continue
                raise ClassificationTimeoutError(settings.llm_provider) from exc
            if not accepted:
                raise
            logger.warning("Classification retry failed route_key=%s; retaining valid domains=%s", key, sorted(accepted), exc_info=True)
            break
        feedback = []
        try:
            batch = parse_structured_json(response.content)
            if not isinstance(batch, dict) or not isinstance(batch.get("classifications"), list):
                raise LLMResponseError("Expected an object containing a classifications array")
            for row in batch["classifications"]:
                domain = normalize_domain(str(row.get("domain") or "")) if isinstance(row, dict) else ""
                if domain not in allowed or domain in accepted:
                    continue
                try:
                    normalized = normalize_classification(row)
                    normalization_changed = normalized != row
                    documents = candidate_documents[domain]
                    relationship, warning = validated_relationship(normalized, documents,
                        request.discovery_context.source_entity_terms)
                    decision = ClassificationDecision.model_validate({
                        **{name: value for name, value in normalized.items()
                           if name not in {"documents", "territorial_coverage", "provider_score"}},
                        **relationship,
                    })
                    item = SourceClassification.model_validate({**decision.model_dump(),
                        "documents": [d.model_dump() for d in documents]})
                    if warning:
                        relationship_warnings.append({"domain": domain, "reasons": [warning]})
                        logger.info("Classification optional relationship removed route_key=%s domain=%s reason=%s",
                                    key, domain, warning)
                except ValueError as exc:
                    detail = f"{domain}: {exc}"
                    feedback.append(detail)
                    logger.warning("Classification rejected route_key=%s domain=%s attempt=%s errors=%s input=%s",
                                   key, domain, attempt + 1, str(exc)[:2000], json.dumps(row, ensure_ascii=False)[:4000])
                    continue
                if normalization_changed:
                    logger.info("Classification normalized redundant jurisdiction codes route_key=%s domain=%s", key, domain)
                item.provider_score = provider_scores.get(domain)
                accepted[domain] = item
        except LLMResponseError as exc:
            feedback.append(str(exc))
        missing = allowed - accepted.keys()
        if not missing:
            break
        # Retry only unresolved candidates. Repeating the full first prompt
        # makes the model reclassify valid domains and inflates both latency
        # and output tokens while the accepted rows are already retained.
        retry_payload = {
            **payload,
            "candidates": [item for item in candidate_payloads if item["domain"] in missing],
        }
        prompt = CLASSIFIER_PROMPT.format(
            authority_levels=", ".join(item.value for item in AuthorityLevel),
            payload=json.dumps(retry_payload, ensure_ascii=False),
        ) + (
            "\n\nYour previous JSON response failed schema validation or omitted candidates:\n"
            f"{' '.join(feedback)[:3000]}\nReturn corrected classifications only for: {', '.join(sorted(missing))}."
            " Use the jurisdiction rules above and return the complete JSON object."
        )

    missing = allowed - accepted.keys()
    logger.info("Classification finished route_key=%s accepted=%s failed=%s", key, sorted(accepted), sorted(missing))
    if not accepted:
        if timed_out:
            raise ClassificationTimeoutError(settings.llm_provider)
        raise LLMResponseError(
            f"Source classification failed for domains: {', '.join(sorted(missing))}"
        )
    return ClassificationResults(accepted.values(), missing, usage, timed_out=timed_out,
                                 relationship_warnings=relationship_warnings)
