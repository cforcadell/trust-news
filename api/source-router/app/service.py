import logging
import math
import os
from copy import copy
from dataclasses import is_dataclass, replace
from datetime import timedelta

from common.utils.retrieval_context import candidate_text, relevance, words
from common.llm import LLMProviderError, LLMResponseError
from common.search import get_search_plan, search_with_provider, search_cache_scope
from common.search.normalization import normalize_domain, normalize_url
from common.models.evidence_models import SourceDocument
from common.routing_taxonomy import MatchLevel

from .classifier import ClassificationTimeoutError, classify_candidates
from .config import Settings
from .eligibility import eligible_sources, territorial_coverage
from .evaluation_trace import classification_score_components, ranking_rows, rejection_reasons
from .models import (
    CandidateSource,
    DomainProfile,
    ResolveRouteRequest,
    ResolveRouteResponse,
    RejectedDomainDetail,
    RouteDocument,
    RouteDiagnostics,
    SourceClassification,
)
from .query_builder import build_discovery_queries, build_generic_discovery_query, build_recovery_query
from .ranking import classification_score, rank_sources, route_candidate
from .repository import SourceRouteRepository, utc_now
from .signatures import build_route_signature, route_key


logger = logging.getLogger(__name__)


def retained_documents(documents, target, supporting=()):
    """Bound each domain's hints after ranking and preserve its verified references."""
    unique = {}
    for document in documents:
        unique.setdefault(normalize_url(document.url), document)
    references = {normalize_url(url) for url in supporting}
    return sorted(unique.values(), key=lambda document: (
        normalize_url(document.url) not in references,
        -relevance(target, candidate_text(document.model_dump())),
    ))[:5]


class SourceRouterService:
    def __init__(self, repository: SourceRouteRepository, settings: Settings):
        self.repository = repository
        self.settings = settings
        self.llm_provider = settings.llm_provider
        self.llm_model = settings.llm_model
        self.llm_temperature = settings.llm_temperature
        self.llm_config_version = 0

    def llm_runtime_config(self) -> dict:
        return {
            "provider": self.llm_provider,
            "model": self.llm_model,
            "temperature": self.llm_temperature,
            "config_version": self.llm_config_version,
            "credentials_configured": {
                "openrouter": bool(os.environ.get("OPENROUTER_API_KEY") or os.environ.get("API_KEY")),
                "gemini": bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("API_KEY")),
                "mistral": bool(os.environ.get("MISTRAL_API_KEY") or os.environ.get("API_KEY")),
                "grok": bool(os.environ.get("GROK_API_KEY") or os.environ.get("API_KEY")),
            },
        }

    def update_llm_runtime_config(
        self,
        *,
        provider: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        config_version: int | None = None,
    ) -> dict:
        allowed = {"openrouter", "gemini", "mistral", "grok"}
        if provider is not None:
            normalized = provider.strip().lower()
            if normalized not in allowed:
                raise ValueError("provider no soportado")
            self.llm_provider = normalized
        if model is not None:
            normalized_model = model.strip()
            if not normalized_model:
                raise ValueError("model no puede estar vacío")
            self.llm_model = normalized_model
        if temperature is not None:
            if not math.isfinite(temperature) or temperature < 0:
                raise ValueError("temperature debe ser un número finito mayor o igual que cero")
            self.llm_temperature = float(temperature)
        if config_version is not None:
            if int(config_version) <= 0:
                raise ValueError("config_version debe ser positivo")
            self.llm_config_version = int(config_version)
        return self.llm_runtime_config()

    def classifier_settings(self) -> Settings:
        if is_dataclass(self.settings):
            return replace(
                self.settings,
                llm_provider=self.llm_provider,
                llm_model=self.llm_model,
                llm_temperature=self.llm_temperature,
            )
        # Test and embedding callers historically supplied a lightweight
        # settings object rather than Settings. Keep the effective config
        # isolated from that shared object as well.
        effective = copy(self.settings)
        effective.llm_provider = self.llm_provider
        effective.llm_model = self.llm_model
        effective.llm_temperature = self.llm_temperature
        return effective

    async def _discover(self, request: ResolveRouteRequest, trace: dict | None = None,
                        search_profile: str = "primary", search_mode: str | None = None,
                        select_profile: bool = False, recovery_reasons=None) -> list[CandidateSource]:
        signature = build_route_signature(request)
        candidates: dict[str, CandidateSource] = {}
        target = request.discovery_context.target_words()
        generic_query = build_generic_discovery_query(signature, request)
        queries = ([build_recovery_query(signature, request, recovery_reasons)]
                   if recovery_reasons else build_discovery_queries(signature, request))
        for query in queries:
            # Contextual discovery is preferred. The generic taxonomy query is
            # retained as a fallback, but does not consume a provider request
            # after contextual queries already produced candidates.
            if request.discovery_context.has_terms() and query == generic_query and candidates:
                continue
            query_trace = None
            if trace is not None:
                query_trace = {"query": query, "provider": self.settings.search_provider,
                               "requested_results": self.settings.discovery_max_results,
                               "status": "EXECUTED", "returned_urls": [], "result_decisions": []}
                if search_mode:
                    query_trace["search_type"] = search_mode
                    query_trace["search_mode"] = search_mode
                query_trace["search_profile"] = search_profile
                trace.setdefault("query_execution", []).append(query_trace)
            try:
                response = await search_with_provider(
                    self.settings.search_provider, query, self.settings.discovery_max_results,
                    **({"search_profile": search_profile} if select_profile else {}))
            except Exception as exc:
                if query_trace is not None:
                    query_trace.update(status="FAILED", error_type=type(exc).__name__)
                raise
            if query_trace is not None:
                query_trace["provider_cache"] = response.get("provider_cache")
                query_trace["returned_urls"] = [str(row.get("url") or "") for row in response.get("results") or []]
                query_trace["outcome"] = "RESULTS" if query_trace["returned_urls"] else "EMPTY"
            logger.info("Discovery route_key=%s provider=%s query=%r requested_results=%s urls=%s",
                        route_key(signature), self.settings.search_provider, query,
                        self.settings.discovery_max_results,
                        [row.get("url") for row in response.get("results") or []])
            query_documents = {}
            for row in response.get("results") or []:
                url = str(row.get("url") or "").strip()
                domain = normalize_domain(url)
                if query_trace is not None:
                    reason = "EMPTY_URL" if not url else "INVALID_DOMAIN" if not domain else (
                        "RETAINED_DOCUMENT" if domain in candidates else "RETAINED")
                    query_trace["result_decisions"].append({"url": url, "domain": domain or None, "decision": reason})
                if not url or not domain:
                    continue
                try:
                    document = SourceDocument(url=url, title=str(row.get("title") or "")[:1000],
                        snippet=str(row.get("content") or row.get("snippet") or "")[:2000])
                except ValueError:
                    continue
                fresh = query_documents.setdefault(domain, [])
                fresh.append(document)
                if domain in candidates:
                    candidate = candidates[domain]
                    candidate.documents = retained_documents([*fresh, *candidate.documents], target)
                    candidate.url = candidate.documents[0].url
                    candidate.title = candidate.documents[0].title
                    candidate.snippet = candidate.documents[0].snippet
                    continue
                candidates[domain] = CandidateSource(
                    domain=domain,
                    url=url,
                    title=row.get("title") or "",
                    snippet=row.get("content") or "",
                    provider_score=row.get("score"),
                    provider_metadata=row.get("provider_metadata") or {},
                    documents=[document],
                )
        return list(candidates.values())

    async def _rank_route(self, route: RouteDocument, request: ResolveRouteRequest, trace: dict | None = None):
        profiles = await self.repository.get_profiles([item.domain for item in route.candidates])
        target = request.discovery_context.target_words()
        sources = rank_sources(route.candidates, profiles, request.language, self.settings.max_sources, target)
        if trace is not None:
            try:
                trace["ranking"] = ranking_rows(route, profiles, request.language, sources, target)
            except Exception as exc:
                logger.warning("Evaluation ranking trace failed", exc_info=True)
                trace["trace_error_type"] = type(exc).__name__
        return sources

    async def _profile_fallback(self, signature, domains, now, trace: dict | None = None, *, candidates=()):
        """Reuse only recent, compatible profiles of discovered but failed domains."""
        profiles = await self.repository.get_profiles(list(domains))
        candidate_documents = {item.domain: item.retained_documents() for item in candidates}
        sources = []
        if trace is not None:
            trace_start = len(trace.get("profile_fallback_candidates", []))
            trace.setdefault("profile_fallback_candidates", []).extend([
                {"domain": domain, "precheck_reasons": ["PROFILE_NOT_FOUND"], "decision": "PRECHECK_REJECTED"}
                for domain in domains if domain not in profiles])
        for profile in profiles.values():
            if trace is not None:
                reasons = []
                if profile.profile_version != self.settings.router_version or profile.eligibility_policy_version != 2:
                    reasons.append("PROFILE_VERSION_MISMATCH")
                if profile.last_verified_at + timedelta(seconds=self.settings.refresh_seconds) <= now:
                    reasons.append("PROFILE_EXPIRED")
                if signature.topic_code not in profile.topic_codes:
                    reasons.append("PROFILE_TOPIC_MISMATCH")
                if signature.evidence_kind not in profile.evidence_kinds:
                    reasons.append("PROFILE_EVIDENCE_KIND_MISMATCH")
                trace.setdefault("profile_fallback_candidates", []).append({"domain": profile.domain,
                    "precheck_reasons": reasons})
            if (profile.eligibility_policy_version != 2
                    or profile.profile_version != self.settings.router_version
                    or profile.last_verified_at + timedelta(seconds=self.settings.refresh_seconds) <= now
                    or signature.topic_code not in profile.topic_codes
                    or signature.evidence_kind not in profile.evidence_kinds):
                continue
            source = SourceClassification(
                **profile.model_dump(include={
                    "domain", "source_type", "authority_level", "jurisdictions",
                    "topic_codes", "evidence_kinds", "languages", "classification_confidence",
                }),
                documents=candidate_documents.get(profile.domain, []),
                topic_match=MatchLevel.EXACT,
                evidence_kind_match=MatchLevel.EXACT,
                reason="Reused previously classified domain profile after classification failure",
            )
            sources.append(source)
        eligible = eligible_sources(signature, sources)
        if trace is not None:
            accepted = {source.domain for source in eligible}
            for item in trace.get("profile_fallback_candidates", [])[trace_start:]:
                if item["precheck_reasons"]:
                    item["decision"] = "PRECHECK_REJECTED"
                elif item["domain"] in accepted:
                    item["decision"] = "REUSED"
                else:
                    source = next((value for value in sources if value.domain == item["domain"]), None)
                    item["decision"] = "ELIGIBILITY_REJECTED"
                    item["rejection_reasons"] = rejection_reasons(signature, source) if source else []
        return eligible

    async def _profiles_from_classifications(
        self,
        classifications: list[SourceClassification],
        now,
    ) -> list[DomainProfile]:
        existing = await self.repository.get_profiles([item.domain for item in classifications])
        profiles = []
        for item in classifications:
            previous = existing.get(item.domain)
            jurisdictions_by_key = {
                value.routing_key(): value
                for value in item.jurisdictions
            }
            profiles.append(DomainProfile(
                eligibility_policy_version=2,
                domain=item.domain,
                source_type=item.source_type,
                authority_level=item.authority_level,
                jurisdictions=list(jurisdictions_by_key.values()),
                topic_codes=list(dict.fromkeys((previous.topic_codes if previous else []) + item.topic_codes)),
                evidence_kinds=list(dict.fromkeys((previous.evidence_kinds if previous else []) + item.evidence_kinds)),
                languages=list(dict.fromkeys((previous.languages if previous else []) + item.languages)),
                classification_confidence=item.classification_confidence,
                reason=item.reason,
                profile_version=self.settings.router_version,
                classification_model=self.llm_model,
                classification_config_version=self.llm_config_version,
                created_at=previous.created_at if previous else now,
                updated_at=now,
                last_verified_at=now,
            ))
        return profiles

    async def resolve(self, request: ResolveRouteRequest, *, force_refresh: bool = False,
                      evaluation_trace: dict | None = None) -> ResolveRouteResponse:
        with search_cache_scope(enabled=not force_refresh):
            return await self._resolve(request, force_refresh=force_refresh, evaluation_trace=evaluation_trace)

    async def _resolve(self, request: ResolveRouteRequest, *, force_refresh: bool = False,
                       evaluation_trace: dict | None = None) -> ResolveRouteResponse:
        signature = build_route_signature(request)
        key = route_key(signature)
        now = utc_now()
        previous = None if force_refresh else await self.repository.get(key)
        search_plan = get_search_plan(self.settings.search_provider)
        discovery_config = search_plan["cache_config"]
        # Routes from another backend or search policy must not be served as
        # fresh, preserved during refresh, or reused after a failed refresh.
        if previous and (previous.eligibility_policy_version != 2
                         or previous.discovery_provider != self.settings.search_provider
                         or previous.discovery_config is not None
                         and previous.discovery_config != discovery_config):
            previous = None
        if evaluation_trace is not None:
            evaluation_trace.update(cache_lookup="BYPASSED_COLD" if force_refresh else
                                    "FRESH" if previous and previous.refresh_after > now else
                                    "STALE" if previous else "MISSING",
                                    previous_route_present=previous is not None,
                                    query_execution=[], classification=[], rejected_domains=[],
                                    ranking=[], preserved_domains=[])
        if previous and previous.router_version == self.settings.router_version and previous.refresh_after > now:
            sources = await self._rank_route(previous, request, evaluation_trace)
            return ResolveRouteResponse(
                route_key=key, route_state="FRESH", sources=sources, router_version=previous.router_version,
                degraded=previous.degraded, diagnostic_code=previous.diagnostic_code,
                diagnostics=previous.diagnostics,
            )

        initial_state = "STALE" if previous else "MISSING"
        execution_metrics = {"provider": self.llm_provider, "model": self.llm_model, "usage": []}
        try:
            primary_search_type = search_plan["primary_mode"]
            fallback_search_type = search_plan["fallback_mode"]
            candidates = await self._discover(
                request, evaluation_trace,
                search_mode=primary_search_type,
                select_profile=search_plan["primary_requires_selection"])
            diagnostics = RouteDiagnostics(discovered_domains=[item.domain for item in candidates],
                unresolved_jurisdiction=signature.jurisdiction.scope.value == "UNKNOWN")
            if evaluation_trace is not None and candidates:
                evaluation_trace["classification_provider"] = self.llm_provider
                evaluation_trace["classification_model"] = self.llm_model
            classification_timed_out = False
            try:
                classified = await classify_candidates(signature, request, candidates, self.classifier_settings())
                classification_timed_out = bool(getattr(classified, "timed_out", False))
                if classification_timed_out:
                    diagnostics.classification_error_code = "CLASSIFICATION_TIMEOUT"
                diagnostics.failed_domains = list(getattr(classified, "failed_domains", []))
                diagnostics.relationship_warnings = [RejectedDomainDetail(**item)
                    for item in getattr(classified, "relationship_warnings", [])]
                execution_metrics["usage"].extend(getattr(classified, "usage", []))
                if evaluation_trace is not None and candidates:
                    evaluation_trace["classification_usage"] = getattr(classified, "usage", [])
            except (LLMProviderError, LLMResponseError) as exc:
                logger.warning("Classification failed route_key=%s; checking prior profiles", key, exc_info=True)
                classification_timed_out = isinstance(exc, ClassificationTimeoutError)
                diagnostics.classification_error_code = "CLASSIFICATION_TIMEOUT" if classification_timed_out else "CLASSIFICATION_FAILED"
                classified = []
                diagnostics.failed_domains = diagnostics.discovered_domains.copy()
                if evaluation_trace is not None:
                    evaluation_trace["classification_error_type"] = diagnostics.classification_error_code
            checked_fallback_domains = set(diagnostics.failed_domains)
            fallback = [] if force_refresh else await self._profile_fallback(
                signature, diagnostics.failed_domains, utc_now(), evaluation_trace, candidates=candidates)
            context = request.discovery_context
            target = context.target_words()
            eligible = eligible_sources(signature, classified)
            best = max((relevance(target, candidate_text(d.model_dump())) for source in eligible
                        for d in source.documents), default=0)
            low_coverage = bool(target and eligible and best < 0.4)
            if ((fallback_search_type or candidates)
                    and ((not eligible and not fallback) or low_coverage)):
                diagnostics.recovery_attempted = True
                diagnostics.recovery_reasons = sorted({reason for item in classified
                    for reason in rejection_reasons(signature, item)})
                if low_coverage:
                    diagnostics.recovery_reasons.append("LOW_DOCUMENT_RELEVANCE")
                try:
                    recovery_request = request
                    if low_coverage:
                        documents = [candidate_text(d.model_dump()) for source in eligible for d in source.documents]
                        closest = max(documents, key=lambda text: relevance(target, text), default="")
                        missing = target - words(closest)
                        recovery_request = request.model_copy(deep=True)
                        recovery_request.discovery_context.search_terms = sorted(context.search_terms,
                            key=lambda term: relevance(missing, term), reverse=True)
                    tier_candidates = await self._discover(
                        recovery_request, evaluation_trace, search_profile="fallback",
                        search_mode=fallback_search_type or primary_search_type,
                        select_profile=bool(fallback_search_type) or search_plan["primary_requires_selection"],
                        recovery_reasons=diagnostics.recovery_reasons or ["NO_VALID_CLASSIFICATION"])
                    for source in classified:
                        extra = next((c for c in tier_candidates if c.domain == source.domain), None)
                        if extra:
                            source.documents = retained_documents(
                                [*source.documents, *extra.retained_documents()], target, source.relationship_document_urls)
                    known_domains = {item.domain for item in candidates}
                    new_candidates = [item for item in tier_candidates if item.domain not in known_domains]
                    if new_candidates:
                        auto_classified = await classify_candidates(
                            signature, request, new_candidates, self.classifier_settings())
                        candidates.extend(new_candidates)
                        classified.extend(auto_classified)
                        execution_metrics["usage"].extend(getattr(auto_classified, "usage", []))
                        new_failed = list(getattr(auto_classified, "failed_domains", []))
                        diagnostics.failed_domains.extend(new_failed)
                        diagnostics.relationship_warnings.extend(RejectedDomainDetail(**item)
                            for item in getattr(auto_classified, "relationship_warnings", []))
                        if not force_refresh:
                            fallback.extend(await self._profile_fallback(signature,
                                [domain for domain in new_failed if domain not in checked_fallback_domains],
                                utc_now(), evaluation_trace, candidates=new_candidates))
                        if evaluation_trace is not None:
                            evaluation_trace.setdefault("classification_usage", []).extend(
                                getattr(auto_classified, "usage", []))
                except Exception as exc:
                    logger.warning("Discovery fallback failed route_key=%s error=%s", key, exc)
            diagnostics.discovered_domains = [item.domain for item in candidates]
            diagnostics.classified_domains = [item.domain for item in classified]
            classifications = eligible_sources(signature, classified)
            eligible_domains = {item.domain for item in classifications}
            rejected = [item for item in classified if item.domain not in eligible_domains]
            diagnostics.rejected_domains = [item.domain for item in rejected]
            diagnostics.rejected_domain_details = [
                RejectedDomainDetail(domain=item.domain, reasons=rejection_reasons(signature, item))
                for item in rejected
            ]
            for detail in diagnostics.rejected_domain_details:
                for reason in detail.reasons:
                    diagnostics.rejection_counts[reason] = diagnostics.rejection_counts.get(reason, 0) + 1
            if evaluation_trace is not None:
                try:
                    evaluation_trace["classification"] = [{
                        "domain": item.domain, "source_type": item.source_type.value,
                        "source_data_relationship": item.source_data_relationship,
                        "producer_name": item.producer_name,
                        "relationship_document_urls": item.relationship_document_urls,
                        "documents": [d.url for d in item.documents],
                        "territorial_coverage": territorial_coverage(signature, item),
                        "authority_level": item.authority_level.value, "reason": item.reason,
                        "jurisdictions": [value.model_dump(mode="json") for value in item.jurisdictions],
                        "topic_match": item.topic_match.value,
                        "evidence_kind_match": item.evidence_kind_match.value,
                        "semantic_relevance": item.semantic_relevance,
                        "classification_confidence": item.classification_confidence,
                        "provider_score": item.provider_score,
                        "score_components": classification_score_components(signature, item),
                        "classification_score": classification_score(signature, item),
                        "eligible": item.domain in eligible_domains,
                        "rejection_reasons": rejection_reasons(signature, item) if item.domain not in eligible_domains else [],
                    } for item in classified]
                    evaluation_trace["rejected_domains"] = [
                        item.model_dump(mode="json") for item in diagnostics.rejected_domain_details
                    ]
                except Exception as exc:
                    logger.warning("Evaluation classification trace failed", exc_info=True)
                    evaluation_trace["trace_error_type"] = type(exc).__name__
            profiles = await self._profiles_from_classifications(classifications, now)
            await self.repository.save_profiles(profiles)

            diagnostics.fallback_domains = [item.domain for item in fallback]
            if evaluation_trace is not None:
                evaluation_trace["failed_domains"] = diagnostics.failed_domains.copy()
                evaluation_trace["unclassified_domains"] = [
                    {"domain": domain, "reason": "NO_VALID_CLASSIFICATION"}
                    for domain in diagnostics.failed_domains]
                evaluation_trace["fallback_domains"] = diagnostics.fallback_domains.copy()
                evaluation_trace["fallback_reason"] = "RECENT_COMPATIBLE_PROFILE" if fallback else None
            classifications.extend(fallback)
            # Fallback profiles are deliberately not re-saved: their verification date
            # must not be extended by a failed classification.
            diagnostic_code = None
            if diagnostics.failed_domains:
                diagnostic_code = ("PROFILE_FALLBACK" if fallback else
                                   "CLASSIFICATION_PARTIAL" if classified else
                                   "CLASSIFICATION_TIMEOUT" if classification_timed_out else "CLASSIFICATION_FAILED")
            elif not candidates:
                diagnostic_code = "NO_DISCOVERY_CANDIDATES"
            elif not classifications:
                diagnostic_code = "NO_ELIGIBLE_SOURCES"
            logger.info("Routing selection route_key=%s diagnostic=%s details=%s", key, diagnostic_code, diagnostics.model_dump())

            if not classifications:
                if previous:
                    if evaluation_trace is not None:
                        evaluation_trace["diagnostics_origin"] = "current_resolution"
                    return ResolveRouteResponse(execution_metrics=execution_metrics,
                        route_key=key, route_state="STALE", sources=await self._rank_route(previous, request, evaluation_trace),
                        router_version=previous.router_version, stale_route_used=True,
                        degraded=True, diagnostic_code=diagnostic_code, diagnostics=diagnostics,
                    )
                return ResolveRouteResponse(execution_metrics=execution_metrics,
                    route_key=key, route_state="MISSING", sources=[], router_version=self.settings.router_version,
                    degraded=bool(diagnostics.failed_domains), diagnostic_code=diagnostic_code, diagnostics=diagnostics,
                )

            current = {item.domain: route_candidate(signature, item) for item in classifications}
            if previous:
                for old in previous.candidates:
                    if evaluation_trace is not None and old.domain not in current:
                        evaluation_trace["preserved_domains"].append(old.domain)
                    current.setdefault(old.domain, old)
            route = RouteDocument(
                eligibility_policy_version=2,
                route_key=key,
                route_signature=signature,
                candidates=list(current.values()),
                router_version=self.settings.router_version,
                discovery_provider=self.settings.search_provider,
                discovery_config=discovery_config,
                classification_model=self.llm_model,
                classification_config_version=self.llm_config_version,
                created_at=previous.created_at if previous else now,
                updated_at=now,
                last_refreshed_at=now,
                refresh_after=now + timedelta(seconds=min(self.settings.refresh_seconds, 300)
                                              if diagnostics.failed_domains else self.settings.refresh_seconds),
                degraded=bool(diagnostics.failed_domains),
                diagnostic_code=diagnostic_code,
                diagnostics=diagnostics,
            )
            await self.repository.save(route)
            return ResolveRouteResponse(execution_metrics=execution_metrics,
                route_key=key,
                route_state=initial_state,
                sources=await self._rank_route(route, request, evaluation_trace),
                router_version=route.router_version,
                degraded=route.degraded,
                diagnostic_code=route.diagnostic_code,
                diagnostics=route.diagnostics,
            )
        except Exception as exc:
            error_code = getattr(exc, "error_code", None)
            if evaluation_trace is not None:
                evaluation_trace["refresh_error_type"] = type(exc).__name__
                if error_code:
                    evaluation_trace["refresh_error_code"] = error_code
            if previous:
                if evaluation_trace is not None:
                    evaluation_trace["diagnostics_origin"] = "stored_route"
                logger.warning(
                    "Route refresh failed route_key=%s error_code=%s; reusing stale route",
                    key,
                    error_code,
                    exc_info=True,
                )
                return ResolveRouteResponse(execution_metrics=execution_metrics,
                    route_key=key,
                    route_state="STALE",
                    sources=await self._rank_route(previous, request, evaluation_trace),
                    router_version=previous.router_version,
                    stale_route_used=True,
                    degraded=True,
                    diagnostic_code=previous.diagnostic_code,
                    diagnostics=previous.diagnostics,
                )
            raise
