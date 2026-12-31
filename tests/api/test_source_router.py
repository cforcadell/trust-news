import importlib
import json
from datetime import timedelta
from types import SimpleNamespace

import pytest
import httpx
from common.llm import LLMProviderError, LLMResponseError


models = importlib.import_module("source-router.app.models")
signatures = importlib.import_module("source-router.app.signatures")
classifier = importlib.import_module("source-router.app.classifier")
eligibility = importlib.import_module("source-router.app.eligibility")
ranking = importlib.import_module("source-router.app.ranking")
query_builder = importlib.import_module("source-router.app.query_builder")
repository_module = importlib.import_module("source-router.app.repository")
service_module = importlib.import_module("source-router.app.service")
routes_module = importlib.import_module("source-router.app.routes.source_routes")


def request(**overrides):
    data = {
        "topic_code": "DEMOGRAPHY",
        "evidence_kind": "STATISTICAL_DATA",
        "jurisdiction": {"scope": "REGION", "country_code": "ES", "region_code": "ES-CT"},
        "language": "ca",
    }
    data.update(overrides)
    return models.ResolveRouteRequest(**data)


def classified(domain="idescat.cat", jurisdiction=None, authority="REGIONAL_PRIMARY", relevance=0.95):
    return models.SourceClassification(
        domain=domain,
        source_type="STATISTICAL_OFFICE",
        authority_level=authority,
        jurisdictions=[jurisdiction or {"scope": "REGION", "country_code": "ES", "region_code": "ES-CT"}],
        topic_codes=["DEMOGRAPHY"],
        evidence_kinds=["STATISTICAL_DATA"],
        languages=["ca", "es"],
        topic_match="EXACT",
        evidence_kind_match="EXACT",
        semantic_relevance=relevance,
        classification_confidence=0.95,
        reason="official source",
        provider_score=0.8,
    )


def profile(source=None, now=None):
    source = source or classified()
    now = now or repository_module.utc_now()
    return models.DomainProfile(
        eligibility_policy_version=2,
        domain=source.domain,
        source_type=source.source_type,
        authority_level=source.authority_level,
        jurisdictions=source.jurisdictions,
        topic_codes=source.topic_codes,
        evidence_kinds=source.evidence_kinds,
        languages=source.languages,
        classification_confidence=source.classification_confidence,
        reason=source.reason,
        profile_version="source-router-v2",
        classification_model="test",
        created_at=now,
        updated_at=now,
        last_verified_at=now,
    )


def route_document(*sources, stale=False):
    now = repository_module.utc_now()
    signature = signatures.build_route_signature(request())
    return models.RouteDocument(
        eligibility_policy_version=2,
        route_key=signatures.route_key(signature),
        route_signature=signature,
        candidates=[ranking.route_candidate(signature, source) for source in sources],
        router_version="source-router-v2",
        discovery_provider="exa",
        classification_model="test",
        created_at=now,
        updated_at=now,
        last_refreshed_at=now,
        refresh_after=now - timedelta(seconds=1) if stale else now + timedelta(hours=1),
    )


def test_route_key_contains_only_normalized_stable_dimensions():
    signature = signatures.build_route_signature(request())
    assert signatures.route_key(signature) == "route-v2|routing-taxonomy-v2|DEMOGRAPHY|STATISTICAL_DATA|REGION:ES:ES-CT"
    assert signatures.route_key(signature) == signatures.route_key(signatures.build_route_signature(request(language="es")))


def test_discovery_query_uses_topic_evidence_and_jurisdiction():
    req = request()
    assert query_builder.build_discovery_queries(signatures.build_route_signature(req), req) == [
        "official statistics data authority demography Catalunya Catalu\u00f1a Spain Espanya"
    ]


def test_discovery_query_localizes_country_name_without_changing_route_key():
    req = request(
        topic_code="HEALTH_PUBLIC_HEALTH",
        evidence_kind="GOVERNMENT_RECORD",
        jurisdiction={"scope": "COUNTRY", "country_code": "SE"},
        language="sv",
    )
    signature = signatures.build_route_signature(req)

    assert signatures.route_key(signature) == (
        "route-v2|routing-taxonomy-v2|HEALTH_PUBLIC_HEALTH|GOVERNMENT_RECORD|COUNTRY:SE"
    )
    assert query_builder.build_discovery_queries(signature, req) == [
        "official government record health public health Sweden Sverige"
    ]


def test_contextual_discovery_uses_entities_and_hints_and_separates_cache_keys():
    req = request(
        topic_code="POLITICS_GOVERNMENT",
        evidence_kind="LEGAL_TEXT",
        jurisdiction={"scope": "UNKNOWN"},
        language="es",
        discovery_context={
            "entity_terms": ["Reglamento General de Protección de Datos"],
            "search_terms": ["GDPR fecha de aplicación"],
        },
    )
    signature = signatures.build_route_signature(req)

    assert query_builder.build_discovery_queries(signature, req) == [
        "official law legislation gazette Reglamento General de Protección de Datos politics government",
        "GDPR fecha de aplicación official",
        "official law legislation gazette politics government",
    ]
    assert signatures.route_key(signature).startswith(
        "route-v2|routing-taxonomy-v2|POLITICS_GOVERNMENT|LEGAL_TEXT|UNKNOWN|CTX:"
    )
    other = request(
        topic_code="POLITICS_GOVERNMENT",
        evidence_kind="LEGAL_TEXT",
        jurisdiction={"scope": "UNKNOWN"},
        language="es",
        discovery_context={"entity_terms": ["Otra ley"]},
    )
    assert signatures.route_key(signature) != signatures.route_key(signatures.build_route_signature(other))


def test_contextual_discovery_normalizes_terms_and_removes_provider_operators():
    req = request(discovery_context={
        "entity_terms": ["  Population\nregister  ", "population register"],
        "search_terms": ["population site:example.test filetype:pdf official"],
    })
    queries = query_builder.build_discovery_queries(signatures.build_route_signature(req), req)

    assert req.discovery_context.entity_terms == ["Population register"]
    assert "site:" not in queries[1]
    assert "filetype:" not in queries[1]


@pytest.mark.asyncio
async def test_classifier_rejects_invented_domain_and_uses_schema(monkeypatch):
    async def fake_complete(provider, llm_request):
        return SimpleNamespace(content='{"classifications":[{"domain":"idescat.cat","source_type":"STATISTICAL_OFFICE","authority_level":"REGIONAL_PRIMARY","jurisdictions":[{"scope":"REGION","country_code":"ES","region_code":"ES-CT"}],"topic_codes":["DEMOGRAPHY"],"evidence_kinds":["STATISTICAL_DATA"],"languages":["ca"],"topic_match":"EXACT","evidence_kind_match":"EXACT","semantic_relevance":0.9,"classification_confidence":0.9,"reason":"official"},{"domain":"invented.example","source_type":"UNKNOWN","authority_level":"UNKNOWN"}]}')

    monkeypatch.setattr(classifier, "acomplete", fake_complete)
    candidates = [models.CandidateSource(domain="idescat.cat", url="https://idescat.cat/data")]
    result = await classifier.classify_candidates(
        signatures.build_route_signature(request()), request(), candidates,
        SimpleNamespace(llm_provider="openrouter", llm_model="test", llm_temperature=0),
    )
    assert [item.domain for item in result] == ["idescat.cat"]


@pytest.mark.asyncio
async def test_classifier_normalizes_unambiguous_authority_alias(monkeypatch):
    async def fake_complete(provider, llm_request):
        assert "use NATIONAL_PRIMARY, never NATIONAL" in llm_request.prompt
        return SimpleNamespace(content='{"classifications":[{"domain":"ine.es","source_type":"STATISTICAL_OFFICE","authority_level":"NATIONAL","jurisdictions":[{"scope":"COUNTRY","country_code":"ES"}],"topic_codes":["DEMOGRAPHY"],"evidence_kinds":["STATISTICAL_DATA"],"languages":["es"],"topic_match":"EXACT","evidence_kind_match":"EXACT","semantic_relevance":0.9,"classification_confidence":0.9,"reason":"official"}]}')

    monkeypatch.setattr(classifier, "acomplete", fake_complete)
    result = await classifier.classify_candidates(
        signatures.build_route_signature(request()),
        request(),
        [models.CandidateSource(domain="ine.es", url="https://ine.es/data")],
        SimpleNamespace(llm_provider="openrouter", llm_model="test", llm_temperature=0),
    )
    assert result[0].authority_level.value == "NATIONAL_PRIMARY"


@pytest.mark.asyncio
async def test_classifier_retry_includes_validation_feedback(monkeypatch):
    requests = []

    async def fake_complete(provider, llm_request):
        requests.append(llm_request)
        if len(requests) == 1:
            return SimpleNamespace(content='{"classifications":[{"domain":"ine.es","authority_level":"CONTINENTAL"}]}')
        return SimpleNamespace(content='{"classifications":[{"domain":"ine.es","source_type":"STATISTICAL_OFFICE","authority_level":"NATIONAL_PRIMARY","jurisdictions":[{"scope":"COUNTRY","country_code":"ES"}],"topic_codes":["DEMOGRAPHY"],"evidence_kinds":["STATISTICAL_DATA"],"languages":["es"],"topic_match":"EXACT","evidence_kind_match":"EXACT","semantic_relevance":0.9,"classification_confidence":0.9,"reason":"official"}]}')

    monkeypatch.setattr(classifier, "acomplete", fake_complete)
    result = await classifier.classify_candidates(
        signatures.build_route_signature(request()),
        request(),
        [models.CandidateSource(domain="ine.es", url="https://ine.es/data")],
        SimpleNamespace(llm_provider="openrouter", llm_model="test", llm_temperature=0),
    )
    assert len(requests) == 2
    assert requests[0].response_model is models.ClassificationBatch
    assert requests[0].strict_response_validation is False
    assert requests[0].response_schema == models.ClassificationBatch.model_json_schema()
    assert "failed schema validation" in requests[1].prompt
    assert "CONTINENTAL" in requests[1].prompt
    assert result[0].authority_level.value == "NATIONAL_PRIMARY"


def test_classifier_rejects_ambiguous_authority_value():
    with pytest.raises(ValueError, match="authority_level"):
        classified(authority="CONTINENTAL")


@pytest.mark.asyncio
@pytest.mark.parametrize("retry_failure", [False, True])
async def test_classifier_preserves_valid_domain_when_other_jurisdiction_fails(monkeypatch, retry_failure):
    valid = classified().model_dump(mode="json")
    invalid = classified("bad.example").model_dump(mode="json")
    invalid["jurisdictions"] = [{"scope": "SUPRANATIONAL", "country_code": "ES"}]
    calls = []

    async def complete(provider, llm_request):
        calls.append(llm_request)
        if len(calls) == 2:
            if retry_failure:
                raise LLMResponseError("invalid JSON on retry")
            return SimpleNamespace(content=json.dumps({"classifications": [invalid]}))
        return SimpleNamespace(content=json.dumps({"classifications": [valid, invalid]}))

    monkeypatch.setattr(classifier, "acomplete", complete)
    result = await classifier.classify_candidates(
        signatures.build_route_signature(request()), request(),
        [models.CandidateSource(domain=d, url=f"https://{d}/") for d in ("idescat.cat", "bad.example")], settings(),
    )
    assert [item.domain for item in result] == ["idescat.cat"]
    assert result.failed_domains == ["bad.example"]
    assert len(calls) == 2
    assert "Return corrected classifications only for: bad.example" in calls[1].prompt
    assert '"domain": "idescat.cat"' in calls[0].prompt
    assert '"domain": "idescat.cat"' not in calls[1].prompt
    assert '"domain": "bad.example"' in calls[1].prompt


@pytest.mark.asyncio
async def test_classifier_timeout_preserves_valid_candidates(monkeypatch):
    valid = classified().model_dump(mode="json")
    calls = 0

    async def complete(*args):
        nonlocal calls
        calls += 1
        if calls == 1:
            return SimpleNamespace(content=json.dumps({"classifications": [valid]}))
        raise TimeoutError("provider stalled")

    monkeypatch.setattr(classifier, "acomplete", complete)
    result = await classifier.classify_candidates(
        signatures.build_route_signature(request()), request(),
        [models.CandidateSource(domain=d, url=f"https://{d}/") for d in ("idescat.cat", "missing.example")], settings(),
    )
    assert [item.domain for item in result] == ["idescat.cat"]
    assert result.failed_domains == ["missing.example"]
    assert result.timed_out is True


@pytest.mark.asyncio
async def test_classifier_timeout_without_valid_candidates_is_typed(monkeypatch):
    async def timeout(*args):
        raise TimeoutError("provider stalled")

    monkeypatch.setattr(classifier, "acomplete", timeout)
    with pytest.raises(classifier.ClassificationTimeoutError):
        await classifier.classify_candidates(
            signatures.build_route_signature(request()), request(),
            [models.CandidateSource(domain="idescat.cat", url="https://idescat.cat/")], settings(),
        )


@pytest.mark.asyncio
async def test_classifier_retries_provider_read_timeout_within_budget(monkeypatch):
    calls = 0

    async def complete(*args):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise LLMProviderError("openrouter", "read timeout") from httpx.ReadTimeout("read timeout")
        return SimpleNamespace(content=json.dumps({"classifications": [classified().model_dump(mode="json")]}))

    monkeypatch.setattr(classifier, "acomplete", complete)
    result = await classifier.classify_candidates(
        signatures.build_route_signature(request()), request(),
        [models.CandidateSource(domain="idescat.cat", url="https://idescat.cat/")], settings(),
    )
    assert calls == 2
    assert [item.domain for item in result] == ["idescat.cat"]


def test_jurisdiction_repairs_only_redundant_codes_without_broadening_coverage():
    raw = classified("ine.es", {"scope": "COUNTRY", "country_code": "ES"}).model_dump(mode="json")
    raw["jurisdictions"][0].update(jurisdiction_code="ES", applicable_country_codes=["ES"])
    repaired = classifier.normalize_classification(raw)
    assert models.SourceClassification.model_validate(repaired).jurisdictions[0].routing_key() == "COUNTRY:ES"
    assert raw["jurisdictions"][0]["jurisdiction_code"] == "ES"  # no input mutation
    raw["jurisdictions"][0]["region_code"] = "ES-CT"
    with pytest.raises(ValueError):
        models.SourceClassification.model_validate(classifier.normalize_classification(raw))


@pytest.mark.asyncio
async def test_classifier_retries_missing_candidate_without_losing_first_result(monkeypatch):
    sources = [classified(), classified("ine.es", {"scope": "COUNTRY", "country_code": "ES"})]
    responses = iter(sources)

    async def complete(*args):
        return SimpleNamespace(content=json.dumps({"classifications": [next(responses).model_dump(mode="json")]}))

    monkeypatch.setattr(classifier, "acomplete", complete)
    result = await classifier.classify_candidates(
        signatures.build_route_signature(request()), request(),
        [models.CandidateSource(domain=item.domain, url=f"https://{item.domain}/") for item in sources], settings(),
    )
    assert {item.domain for item in result} == {"idescat.cat", "ine.es"}
    assert result.failed_domains == []


def test_eligibility_requires_route_matches_authority_and_jurisdiction():
    signature = signatures.build_route_signature(request())
    assert eligibility.is_eligible(signature, classified())
    assert not eligibility.is_eligible(signature, classified(jurisdiction={"scope": "COUNTRY", "country_code": "NZ"}))
    no_match = classified()
    no_match.topic_match = "NONE"
    assert not eligibility.is_eligible(signature, no_match)
    wrong_source_type = classified()
    wrong_source_type.source_type = "MEDIA"
    assert not eligibility.is_eligible(signature, wrong_source_type)
    european = classified(
        "ec.europa.eu",
        {"scope": "SUPRANATIONAL", "jurisdiction_code": "EU", "applicable_country_codes": ["ES", "FR"]},
        "SUPRANATIONAL_PRIMARY",
    )
    assert eligibility.is_eligible(signature, european)


def test_supranational_primary_intergovernmental_records_are_eligible_by_capability():
    signature = signatures.build_route_signature(request(
        topic_code="POLITICS_GOVERNMENT",
        evidence_kind="LEGAL_TEXT",
        jurisdiction={"scope": "SUPRANATIONAL", "jurisdiction_code": "EU"},
    ))
    source_data = classified(
        "official.eu.example",
        {"scope": "SUPRANATIONAL", "jurisdiction_code": "EU"},
        "SUPRANATIONAL_PRIMARY",
    ).model_dump()
    source_data.update({
        "source_type": "INTERGOVERNMENTAL_ORGANIZATION",
        "topic_codes": ["POLITICS_GOVERNMENT"],
        "evidence_kinds": ["LEGAL_TEXT"],
    })
    source = models.SourceClassification.model_validate(source_data)

    assert eligibility.is_eligible(signature, source)

    not_primary = models.SourceClassification.model_validate(
        source.model_dump() | {"authority_level": "SECONDARY_AUTHORITATIVE"},
    )
    assert not eligibility.is_eligible(signature, not_primary)

    unrelated_kind = signatures.build_route_signature(request(
        topic_code="POLITICS_GOVERNMENT",
        evidence_kind="COMPANY_DISCLOSURE",
        jurisdiction={"scope": "SUPRANATIONAL", "jurisdiction_code": "EU"},
    ))
    assert not eligibility.is_eligible(unrelated_kind, source)


def test_infrastructure_operator_is_generic_statistical_source_with_normal_guards():
    source_data = classified(
        "operator.example", {"scope": "COUNTRY", "country_code": "ES"},
        "NATIONAL_PRIMARY",
    ).model_dump()
    source_data.update({
        "source_type": "INFRASTRUCTURE_OPERATOR",
        "topic_codes": ["ENERGY"],
        "reason": "Operates infrastructure and publishes first-party operational measurements",
    })
    source = models.SourceClassification.model_validate(source_data)
    energy_signature = signatures.build_route_signature(request(
        topic_code="ENERGY",
        jurisdiction={"scope": "COUNTRY", "country_code": "ES"},
    ))

    assert eligibility.is_eligible(energy_signature, source)

    mismatched_topic = models.SourceClassification.model_validate(
        source.model_dump() | {"topic_match": "NONE"},
    )
    assert not eligibility.is_eligible(energy_signature, mismatched_topic)
    wrong_jurisdiction = models.SourceClassification.model_validate(source.model_dump() | {
        "jurisdictions": [{"scope": "COUNTRY", "country_code": "NZ"}],
    })
    assert not eligibility.is_eligible(energy_signature, wrong_jurisdiction)
    non_primary = models.SourceClassification.model_validate(
        source.model_dump() | {"authority_level": "UNKNOWN"},
    )
    assert not eligibility.is_eligible(energy_signature, non_primary)

    unrelated_evidence = signatures.build_route_signature(request(
        topic_code="ENERGY", evidence_kind="LEGAL_TEXT",
        jurisdiction={"scope": "COUNTRY", "country_code": "ES"},
    ))
    assert not eligibility.is_eligible(unrelated_evidence, source)


def test_ranking_joins_route_candidates_with_domain_profiles():
    signature = signatures.build_route_signature(request())
    regional = classified()
    national = classified("ine.es", {"scope": "COUNTRY", "country_code": "ES"}, "NATIONAL_PRIMARY")
    candidates = [ranking.route_candidate(signature, national), ranking.route_candidate(signature, regional)]
    profiles = {item.domain: profile(item) for item in (regional, national)}
    result = ranking.rank_sources(candidates, profiles, "ca", 8)
    assert [item.domain for item in result] == ["idescat.cat", "ine.es"]
    assert result[0].profile_version == "source-router-v2"


class MemoryRepository:
    def __init__(self, route=None, profiles=None):
        self.route = route
        self.profiles = profiles or {}
        self.saved_routes = []
        self.last_filters = None

    async def get(self, key):
        return self.route

    async def save(self, route):
        self.route = route
        self.saved_routes.append(route)
        return route

    async def get_profiles(self, domains):
        return {domain: self.profiles[domain] for domain in domains if domain in self.profiles}

    async def save_profiles(self, profiles):
        self.profiles.update({item.domain: item for item in profiles})

    async def list(self, filters, limit=100):
        self.last_filters = filters
        return [self.route] if self.route else []


class IndexCollection:
    def __init__(self):
        self.indexes = []

    async def create_index(self, keys, **options):
        self.indexes.append((keys, options))


@pytest.mark.asyncio
async def test_repository_does_not_create_parallel_array_index():
    routes = IndexCollection()
    profiles = IndexCollection()
    repo = repository_module.SourceRouteRepository(routes, profiles)

    await repo.ensure_indexes()

    assert ("topic_codes", {"name": "profile_topic_codes_v1"}) in profiles.indexes
    assert ("evidence_kinds", {"name": "profile_evidence_kinds_v1"}) in profiles.indexes
    assert not any(isinstance(keys, list) and len(keys) > 1 for keys, _ in profiles.indexes)


@pytest.mark.asyncio
async def test_repository_ignores_profiles_from_previous_taxonomy_version():
    class Cursor:
        def __aiter__(self):
            async def rows():
                if False:
                    yield {}
            return rows()

    class Profiles:
        query = None

        def find(self, query, projection):
            self.query = query
            return Cursor()

    profiles = Profiles()
    repo = repository_module.SourceRouteRepository(IndexCollection(), profiles)
    assert await repo.get_profiles(["operator.example"]) == {}
    assert profiles.query == {
        "domain": {"$in": ["operator.example"]},
        "taxonomy_version": "routing-taxonomy-v2",
    }


def settings():
    return SimpleNamespace(
        search_provider="exa", discovery_max_results=12, llm_provider="openrouter", llm_model="test",
        llm_temperature=0, refresh_seconds=3600, max_sources=8, router_version="source-router-v2",
    )


@pytest.mark.asyncio
async def test_missing_route_builds_profiles_and_fresh_route_reuses_them(monkeypatch):
    repo = MemoryRepository()
    router = service_module.SourceRouterService(repo, settings())
    calls = []

    async def fake_search(*args, **kwargs):
        calls.append("search")
        return {"results": [{"url": "https://idescat.cat/data", "score": 0.9}]}

    async def fake_classify(*args, **kwargs):
        calls.append("llm")
        return [classified()]

    monkeypatch.setattr(service_module, "search_with_provider", fake_search)
    monkeypatch.setattr(service_module, "classify_candidates", fake_classify)
    first = await router.resolve(request())
    second = await router.resolve(request())
    assert first.route_state == "MISSING"
    assert second.route_state == "FRESH"
    assert calls == ["search", "llm"]
    assert list(repo.profiles) == ["idescat.cat"]


@pytest.mark.asyncio
async def test_exa_auto_discovery_runs_only_when_lite_has_no_eligible_source(monkeypatch):
    repo = MemoryRepository()
    router = service_module.SourceRouterService(repo, settings())
    calls = []

    async def fake_search(provider, query, limit, **kwargs):
        tier = "auto" if kwargs.get("search_profile") == "fallback" else "lite"
        calls.append(tier)
        if tier == "lite":
            return {"results": []}
        return {"results": [{"url": "https://idescat.cat/data", "score": 0.9}]}

    async def fake_classify(*args, **kwargs):
        return [classified()] if args[2] else []

    monkeypatch.setenv("EXA_SEARCH_TYPE_PRIMARY", "lite")
    monkeypatch.setenv("EXA_SEARCH_TYPE_FALLBACK", "auto")
    monkeypatch.setattr(service_module, "search_with_provider", fake_search)
    monkeypatch.setattr(service_module, "classify_candidates", fake_classify)
    trace = {}
    result = await router.resolve(request(), evaluation_trace=trace)

    assert [item.domain for item in result.sources] == ["idescat.cat"]
    assert calls == ["lite", "auto"]
    assert [row["search_type"] for row in trace["query_execution"]] == calls


@pytest.mark.asyncio
async def test_exa_auto_discovery_is_skipped_for_eligible_lite_source(monkeypatch):
    router = service_module.SourceRouterService(MemoryRepository(), settings())
    calls = []

    async def fake_search(provider, query, limit, **kwargs):
        calls.append("auto" if kwargs.get("search_profile") == "fallback" else "lite")
        return {"results": [{"url": "https://idescat.cat/data", "score": 0.9}]}

    async def fake_classify(*args, **kwargs):
        return [classified()]

    monkeypatch.setenv("EXA_SEARCH_TYPE_PRIMARY", "lite")
    monkeypatch.setenv("EXA_SEARCH_TYPE_FALLBACK", "auto")
    monkeypatch.setattr(service_module, "search_with_provider", fake_search)
    monkeypatch.setattr(service_module, "classify_candidates", fake_classify)
    result = await router.resolve(request())

    assert result.sources
    assert calls == ["lite"]


@pytest.mark.asyncio
async def test_switching_provider_does_not_reuse_or_preserve_old_route(monkeypatch):
    old = route_document(classified())
    repo = MemoryRepository(old, {"idescat.cat": profile(classified())})
    config = settings()
    config.search_provider = "tavily"
    router = service_module.SourceRouterService(repo, config)
    calls = []

    async def fake_search(provider, query, limit):
        calls.append(provider)
        return {"results": [{"url": "https://ine.es/data"}]}

    async def fake_classify(*args):
        return [classified("ine.es")]

    monkeypatch.setattr(service_module, "search_with_provider", fake_search)
    monkeypatch.setattr(service_module, "classify_candidates", fake_classify)
    result = await router.resolve(request())

    assert calls == ["tavily"]
    assert result.route_state == "MISSING"
    assert [item.domain for item in result.sources] == ["ine.es"]
    assert repo.route.discovery_provider == "tavily"
    assert repo.route.discovery_config["provider"] == "tavily"


@pytest.mark.asyncio
async def test_router_uses_fallback_profile_of_registered_provider(monkeypatch):
    import common.search.factory as search_factory
    from common.search import SearchProvider

    class TwoProfileProvider(SearchProvider):
        name = "two-profile-test"

        def default_mode(self):
            return "quick"

        def profile_mode(self, profile):
            return {"primary": "quick", "fallback": "thorough"}[profile]

        async def search(self, request):
            raise AssertionError("search call is replaced by the router test double")

    monkeypatch.setitem(search_factory._providers, "two-profile-test", TwoProfileProvider())
    config = settings()
    config.search_provider = "two-profile-test"
    router = service_module.SourceRouterService(MemoryRepository(), config)
    calls = []

    async def fake_search(provider, query, limit, **kwargs):
        calls.append(kwargs.get("search_profile", "primary"))
        return {"results": []} if calls[-1] == "primary" else {
            "results": [{"url": "https://idescat.cat/data"}]}

    async def fake_classify(*args):
        return [classified()] if args[2] else []

    monkeypatch.setattr(service_module, "search_with_provider", fake_search)
    monkeypatch.setattr(service_module, "classify_candidates", fake_classify)
    result = await router.resolve(request())

    assert [item.domain for item in result.sources] == ["idescat.cat"]
    assert calls == ["primary", "fallback"]


@pytest.mark.asyncio
async def test_contextual_discovery_skips_generic_query_after_finding_candidates(monkeypatch):
    repo = MemoryRepository()
    router = service_module.SourceRouterService(repo, settings())
    req = request(discovery_context={"entity_terms": ["Catalonia population"]})
    calls = []

    async def fake_search(provider, query, limit):
        calls.append(query)
        return {"results": [{"url": "https://idescat.cat/data"}]}

    async def fake_classify(*args, **kwargs):
        return [classified()]

    monkeypatch.setattr(service_module, "search_with_provider", fake_search)
    monkeypatch.setattr(service_module, "classify_candidates", fake_classify)
    result = await router.resolve(req)

    assert result.sources
    assert calls == ["official statistics data authority Catalonia population demography Catalunya Cataluña Spain Espanya"]


@pytest.mark.asyncio
async def test_contextual_discovery_uses_generic_query_as_empty_result_fallback(monkeypatch):
    repo = MemoryRepository()
    router = service_module.SourceRouterService(repo, settings())
    req = request(discovery_context={"entity_terms": ["Catalonia population"]})
    calls = []

    async def fake_search(provider, query, limit):
        calls.append(query)
        return {"results": []} if len(calls) == 1 else {"results": [{"url": "https://idescat.cat/data"}]}

    async def fake_classify(*args, **kwargs):
        return [classified()]

    monkeypatch.setattr(service_module, "search_with_provider", fake_search)
    monkeypatch.setattr(service_module, "classify_candidates", fake_classify)
    result = await router.resolve(req)

    assert result.sources
    assert calls[-1] == "official statistics data authority demography Catalunya Cataluña Spain Espanya"


@pytest.mark.asyncio
async def test_stale_route_is_used_when_refresh_fails(monkeypatch):
    source = classified()
    old = route_document(source, stale=True)
    repo = MemoryRepository(old, {source.domain: profile(source)})
    router = service_module.SourceRouterService(repo, settings())

    async def fail(*args, **kwargs):
        raise RuntimeError("provider down")

    monkeypatch.setattr(service_module, "search_with_provider", fail)
    result = await router.resolve(request())
    assert result.route_state == "STALE"
    assert result.stale_route_used is True
    assert result.sources[0].domain == "idescat.cat"


@pytest.mark.asyncio
async def test_missing_route_degrades_when_classification_fails(monkeypatch):
    repo = MemoryRepository()
    router = service_module.SourceRouterService(repo, settings())

    async def fake_search(*args, **kwargs):
        return {"results": [{"url": "https://ine.es/data", "score": 0.9}]}

    async def fail_classification(*args, **kwargs):
        raise LLMResponseError("invalid authority_level")

    monkeypatch.setattr(service_module, "search_with_provider", fake_search)
    monkeypatch.setattr(service_module, "classify_candidates", fail_classification)
    result = await router.resolve(request())
    assert result.route_state == "MISSING"
    assert result.sources == []
    assert result.degraded is True
    assert result.diagnostic_code == "CLASSIFICATION_FAILED"
    assert repo.saved_routes == []


@pytest.mark.asyncio
async def test_missing_route_marks_classification_timeout_without_inventing_sources(monkeypatch):
    repo = MemoryRepository()
    router = service_module.SourceRouterService(repo, settings())

    async def search(*args, **kwargs):
        return {"results": [{"url": "https://idescat.cat/data"}]}

    async def timeout(*args, **kwargs):
        raise classifier.ClassificationTimeoutError("openrouter")

    monkeypatch.setattr(service_module, "search_with_provider", search)
    monkeypatch.setattr(service_module, "classify_candidates", timeout)
    result = await router.resolve(request())
    assert result.sources == []
    assert result.degraded is True
    assert result.diagnostic_code == "CLASSIFICATION_TIMEOUT"
    assert result.diagnostics.classification_error_code == "CLASSIFICATION_TIMEOUT"
    assert repo.saved_routes == []


@pytest.mark.asyncio
async def test_classification_failure_uses_only_recent_compatible_discovered_profiles(monkeypatch):
    sources = [classified(), classified("old.example"), classified("wrong-country.example", {"scope": "COUNTRY", "country_code": "NZ"}),
               classified("wrong-topic.example"), classified("wrong-kind.example"), classified("media.example"), classified("undiscovered.example")]
    profiles = {item.domain: profile(item) for item in sources}
    profiles["old.example"].last_verified_at -= timedelta(days=40)
    profiles["wrong-topic.example"].topic_codes = []
    profiles["wrong-kind.example"].evidence_kinds = []
    profiles["media.example"].source_type = models.SourceType.MEDIA
    repo = MemoryRepository(profiles=profiles)
    original = profiles["idescat.cat"].model_dump()
    router = service_module.SourceRouterService(repo, settings())

    async def search(*args):
        return {"results": [{"url": f"https://{item.domain}/"} for item in sources[:-1]]}

    async def fail(*args):
        raise LLMResponseError("invalid jurisdiction")

    monkeypatch.setattr(service_module, "search_with_provider", search)
    monkeypatch.setattr(service_module, "classify_candidates", fail)
    result = await router.resolve(request())
    assert [item.domain for item in result.sources] == ["idescat.cat"]
    assert result.degraded and result.diagnostic_code == "PROFILE_FALLBACK"
    assert result.diagnostics.fallback_domains == ["idescat.cat"]
    assert repo.profiles["idescat.cat"].model_dump() == original
    assert repo.route.refresh_after - repo.route.updated_at == timedelta(seconds=300)
    cached = await router.resolve(request())
    assert cached.route_state == "FRESH"
    assert cached.degraded and cached.diagnostic_code == "PROFILE_FALLBACK"


@pytest.mark.asyncio
async def test_partial_classification_preserves_rejection_diagnostics_and_short_cache(monkeypatch):
    repo = MemoryRepository()
    router = service_module.SourceRouterService(repo, settings())
    wrong = classified("wrong.example", {"scope": "COUNTRY", "country_code": "NZ"})

    async def search(*args):
        return {"results": [{"url": f"https://{d}/"} for d in ("idescat.cat", "bad.example", "wrong.example")]}

    async def classify(*args):
        return classifier.ClassificationResults([classified(), wrong], {"bad.example"})

    monkeypatch.setattr(service_module, "search_with_provider", search)
    monkeypatch.setattr(service_module, "classify_candidates", classify)
    result = await router.resolve(request())
    assert [item.domain for item in result.sources] == ["idescat.cat"]
    assert result.diagnostic_code == "CLASSIFICATION_PARTIAL"
    assert result.diagnostics.rejected_domains == ["wrong.example"]
    assert result.diagnostics.rejected_domain_details[0].model_dump() == {
        "domain": "wrong.example", "reasons": ["JURISDICTION_MISMATCH"]}
    assert result.diagnostics.failed_domains == ["bad.example"]
    assert repo.route.refresh_after - repo.route.updated_at == timedelta(seconds=300)


@pytest.mark.asyncio
async def test_classification_timeout_keeps_only_eligible_partial_sources(monkeypatch):
    repo = MemoryRepository()
    router = service_module.SourceRouterService(repo, settings())

    async def search(*args, **kwargs):
        return {"results": [{"url": "https://idescat.cat/data"}, {"url": "https://missing.example/data"}]}

    async def classify(*args, **kwargs):
        return classifier.ClassificationResults([classified()], {"missing.example"}, timed_out=True)

    monkeypatch.setattr(service_module, "search_with_provider", search)
    monkeypatch.setattr(service_module, "classify_candidates", classify)
    result = await router.resolve(request())
    assert [item.domain for item in result.sources] == ["idescat.cat"]
    assert result.degraded is True
    assert result.diagnostic_code == "CLASSIFICATION_PARTIAL"
    assert result.diagnostics.classification_error_code == "CLASSIFICATION_TIMEOUT"
    assert result.diagnostics.failed_domains == ["missing.example"]


@pytest.mark.asyncio
@pytest.mark.parametrize("with_candidates", [False, True])
async def test_no_eligible_sources_are_diagnosed_and_not_cached(monkeypatch, with_candidates):
    repo = MemoryRepository()
    router = service_module.SourceRouterService(repo, settings())

    async def search(*args):
        return {"results": [{"url": "https://wrong.example/"}] if with_candidates else []}

    async def classify(*args):
        return [classified("wrong.example", {"scope": "COUNTRY", "country_code": "NZ"})] if with_candidates else []

    monkeypatch.setattr(service_module, "search_with_provider", search)
    monkeypatch.setattr(service_module, "classify_candidates", classify)
    result = await router.resolve(request())
    assert result.sources == []
    assert result.diagnostic_code == ("NO_ELIGIBLE_SOURCES" if with_candidates else "NO_DISCOVERY_CANDIDATES")
    assert [item.model_dump() for item in result.diagnostics.rejected_domain_details] == (
        [{"domain": "wrong.example", "reasons": ["JURISDICTION_MISMATCH"]}] if with_candidates else [])
    assert repo.saved_routes == []


@pytest.mark.asyncio
async def test_route_listing_uses_normalized_filters():
    route = route_document(classified())
    repo = MemoryRepository(route)
    source_router = SimpleNamespace(repository=repo)
    listed = await routes_module.list_routes(
        source_router=source_router, route_key=None, topic_code="demography",
        evidence_kind="statistical_data", jurisdiction_key="region:es:es-ct", limit=100,
    )
    assert listed[0].route_key == route.route_key
    assert repo.last_filters == {
        "route_key": None,
        "route_signature.topic_code": "DEMOGRAPHY",
        "route_signature.evidence_kind": "STATISTICAL_DATA",
        "route_signature.jurisdiction_key": "REGION:ES:ES-CT",
    }


@pytest.mark.asyncio
async def test_evaluation_cold_recomputes_a_fresh_route(monkeypatch):
    source = classified()
    repo = MemoryRepository(route_document(source), {source.domain: profile(source)})
    router = service_module.SourceRouterService(repo, settings())
    calls = []

    async def search(*args, **kwargs):
        calls.append("search")
        return {"results": [{"url": "https://idescat.cat/data"}]}

    async def classify(*args, **kwargs):
        calls.append("llm")
        return [classified()]

    monkeypatch.setattr(service_module, "search_with_provider", search)
    monkeypatch.setattr(service_module, "classify_candidates", classify)
    warm = await router.resolve(request())
    assert warm.route_state == "FRESH"
    assert calls == []
    cold = await router.resolve(request(), force_refresh=True)
    assert cold.route_state == "MISSING"
    assert calls == ["search", "llm"]
    assert cold.sources


@pytest.mark.asyncio
async def test_cold_header_is_gated_and_forwarded_by_http_route(monkeypatch):
    import httpx
    from fastapi import FastAPI
    from unittest.mock import AsyncMock

    app = FastAPI()
    app.include_router(routes_module.router)
    app.dependency_overrides[routes_module.require_internal_route] = lambda: None
    service = SimpleNamespace(resolve=AsyncMock(return_value=models.ResolveRouteResponse(
        route_key="test", route_state="MISSING", sources=[], router_version="test")))
    app.state.source_router_service = service
    monkeypatch.delenv("EVALUATION_ALLOW_COLD", raising=False)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://internal") as client:
        payload = request().model_dump(mode="json")
        response = await client.post("/routes/resolve", json=payload, headers={"X-Evaluation-Cache": "COLD"})
        assert response.status_code == 403
        service.resolve.assert_not_called()
        monkeypatch.setenv("EVALUATION_ALLOW_COLD", "true")
        response = await client.post("/routes/resolve", json=payload, headers={"X-Evaluation-Cache": "COLD"})
        assert response.status_code == 200
        assert service.resolve.call_args.kwargs == {"force_refresh": True}
        response = await client.post("/routes/resolve", json=payload, headers={"X-Evaluation-Run-ID": "invalid"})
        assert response.status_code == 400
        assert service.resolve.await_count == 1


@pytest.mark.asyncio
async def test_route_request_budget_returns_typed_timeout_without_waiting_for_provider(monkeypatch):
    import asyncio
    from fastapi import HTTPException

    async def stalled(*args, **kwargs):
        await asyncio.sleep(10)

    monkeypatch.setattr(routes_module, "evaluation_context", lambda request: (False, None))
    monkeypatch.setenv("SOURCE_ROUTER_REQUEST_BUDGET_SECONDS", "1")
    service = SimpleNamespace(resolve=stalled)
    with pytest.raises(HTTPException) as captured:
        await routes_module.resolve_route(request(), source_router=service, request=None)
    assert captured.value.status_code == 504
    assert captured.value.detail["code"] == "SOURCE_ROUTER_TIMEOUT"

@pytest.mark.asyncio
async def test_evaluation_trace_records_discovery_decisions_rejections_and_score_terms(monkeypatch):
    repo = MemoryRepository()
    router = service_module.SourceRouterService(repo, settings())
    wrong = classified("wrong.example", {"scope": "COUNTRY", "country_code": "NZ"})

    async def search(*args, **kwargs):
        return {"results": [
            {"url": "https://idescat.cat/first", "score": 0.8},
            {"url": "https://idescat.cat/duplicate"},
            {"url": ""},
            {"url": "https://wrong.example/report"},
        ]}

    async def classify(*args, **kwargs):
        return [classified(), wrong]

    monkeypatch.setattr(service_module, "search_with_provider", search)
    monkeypatch.setattr(service_module, "classify_candidates", classify)
    trace = {}
    result = await router.resolve(request(), evaluation_trace=trace)

    assert result.route_state == "MISSING"
    assert [source.domain for source in result.sources] == ["idescat.cat"]
    query = trace["query_execution"][0]
    assert query["status"] == "EXECUTED"
    assert query["provider"] == "exa"
    assert query["returned_urls"][0] == "https://idescat.cat/first"
    assert [item["decision"] for item in query["result_decisions"]] == [
        "RETAINED", "RETAINED_DOCUMENT", "EMPTY_URL", "RETAINED"]
    assert trace["rejected_domains"] == [{"domain": "wrong.example", "reasons": ["JURISDICTION_MISMATCH"]}]
    good = next(item for item in trace["classification"] if item["domain"] == "idescat.cat")
    assert good["eligible"] is True
    assert abs(sum(good["score_components"].values()) - repo.route.candidates[0].base_score) < 0.00001
    assert good["classification_score"] == repo.route.candidates[0].base_score
    assert trace["ranking"][0]["decision"] == "SELECTED"
    assert trace["ranking"][0]["route_score"] == result.sources[0].route_score

    fresh_trace = {}
    fresh = await router.resolve(request(), evaluation_trace=fresh_trace)
    assert fresh.route_state == "FRESH"
    assert fresh_trace["cache_lookup"] == "FRESH"
    assert fresh_trace["query_execution"] == []
    assert fresh_trace["ranking"][0]["classification_components"] == "NOT_STORED_IN_ROUTE"


@pytest.mark.asyncio
async def test_evaluation_trace_reports_stale_fallback_after_provider_failure(monkeypatch):
    source = classified()
    repo = MemoryRepository(route_document(source, stale=True), {source.domain: profile(source)})
    router = service_module.SourceRouterService(repo, settings())

    async def fail(*args, **kwargs):
        raise RuntimeError("provider down")

    monkeypatch.setattr(service_module, "search_with_provider", fail)
    trace = {}
    response = await router.resolve(request(), evaluation_trace=trace)
    assert response.route_state == "STALE"
    assert response.stale_route_used is True
    assert trace["cache_lookup"] == "STALE"
    assert trace["query_execution"][0]["status"] == "FAILED"
    assert trace["query_execution"][0]["error_type"] == "RuntimeError"
    assert trace["refresh_error_type"] == "RuntimeError"
    assert trace["diagnostics_origin"] == "stored_route"
    assert trace["ranking"][0]["decision"] == "SELECTED"


@pytest.mark.asyncio
async def test_evaluation_http_route_exposes_actual_trace_only_with_run_id(monkeypatch, tmp_path):
    import httpx
    from fastapi import FastAPI

    repo = MemoryRepository()
    router_service = service_module.SourceRouterService(repo, settings())

    async def search(*args, **kwargs):
        return {"results": [{"url": "https://idescat.cat/data"}]}

    async def classify(*args, **kwargs):
        return [classified()]

    monkeypatch.setattr(service_module, "search_with_provider", search)
    monkeypatch.setattr(service_module, "classify_candidates", classify)
    app = FastAPI()
    app.include_router(routes_module.router)
    app.dependency_overrides[routes_module.require_internal_route] = lambda: None
    app.state.source_router_service = router_service
    monkeypatch.setenv("EVALUATION_ARTIFACT_ROOT", str(tmp_path))
    run_id = "123e4567-e89b-12d3-a456-426614174000"
    from common.utils.evaluation_projection import hydrate_evaluation
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://internal") as client:
        result = await client.post("/routes/resolve", json=request().model_dump(mode="json"),
                                   headers={"X-Evaluation-Run-ID": run_id, "X-Evaluation-Level": "FULL"})
        assert result.status_code == 200
        trace = hydrate_evaluation(result.json(), order_id=run_id)["evaluation_trace"]
        assert trace["execution_detail"] == "CAPTURED"
        assert trace["planned_queries"][0]["executed"] is True
        assert trace["query_execution"][0]["returned_urls"] == ["https://idescat.cat/data"]
        warm = await client.post("/routes/resolve", json=request().model_dump(mode="json"),
                                 headers={"X-Evaluation-Run-ID": run_id, "X-Evaluation-Level": "FULL"})
        assert warm.status_code == 200
        warm_trace = hydrate_evaluation(warm.json(), order_id=run_id)["evaluation_trace"]
        assert warm_trace["execution_detail"] == "NOT_EXECUTED_CACHE"
        assert warm_trace["planned_queries"][0]["executed"] is False
        plain = await client.post("/routes/resolve", json=request().model_dump(mode="json"),
                                  headers={"X-Evaluation-Run-ID": run_id})
        assert plain.status_code == 200
        assert "evaluation_trace" not in plain.json()


@pytest.mark.asyncio
async def test_evaluation_observer_failure_does_not_change_selected_sources(monkeypatch):
    source = classified()
    repo = MemoryRepository(route_document(source), {source.domain: profile(source)})
    router = service_module.SourceRouterService(repo, settings())

    def broken_trace(*args, **kwargs):
        raise RuntimeError("trace renderer failed")

    monkeypatch.setattr(service_module, "ranking_rows", broken_trace)
    trace = {}
    response = await router.resolve(request(), evaluation_trace=trace)
    assert response.route_state == "FRESH"
    assert [item.domain for item in response.sources] == ["idescat.cat"]
    assert trace["trace_error_type"] == "RuntimeError"


@pytest.mark.asyncio
async def test_evaluation_trace_explains_rank_limit_and_missing_profile():
    top = classified()
    lower = classified("ine.es", {"scope": "COUNTRY", "country_code": "ES"}, "NATIONAL_PRIMARY")
    missing = classified("missing.example")
    route = route_document(top, lower, missing)
    config = settings()
    config.max_sources = 1
    repo = MemoryRepository(route, {top.domain: profile(top), lower.domain: profile(lower)})
    trace = {}
    result = await service_module.SourceRouterService(repo, config).resolve(request(), evaluation_trace=trace)
    assert result.route_state == "FRESH"
    assert len(result.sources) == 1
    assert sorted(item["decision"] for item in trace["ranking"]) == [
        "PROFILE_MISSING", "RANK_LIMIT", "SELECTED"]
    assert trace["query_execution"] == []


@pytest.mark.asyncio
async def test_evaluation_trace_explains_profile_fallback_candidates(monkeypatch):
    eligible = classified()
    expired = classified("expired.example")
    now = repository_module.utc_now()
    profiles = {item.domain: profile(item, now) for item in (eligible, expired)}
    profiles["expired.example"].last_verified_at -= timedelta(days=40)
    repo = MemoryRepository(profiles=profiles)
    router = service_module.SourceRouterService(repo, settings())

    async def search(*args, **kwargs):
        return {"results": [{"url": f"https://{domain}/"} for domain in
                            ("idescat.cat", "expired.example", "missing.example")]}

    async def fail(*args, **kwargs):
        raise LLMResponseError("classification failed")

    monkeypatch.setattr(service_module, "search_with_provider", search)
    monkeypatch.setattr(service_module, "classify_candidates", fail)
    trace = {}
    result = await router.resolve(request(), evaluation_trace=trace)
    assert result.diagnostic_code == "PROFILE_FALLBACK"
    decisions = {item["domain"]: item for item in trace["profile_fallback_candidates"]}
    assert decisions["idescat.cat"]["decision"] == "REUSED"
    assert "PROFILE_EXPIRED" in decisions["expired.example"]["precheck_reasons"]
    assert "PROFILE_NOT_FOUND" in decisions["missing.example"]["precheck_reasons"]
    assert {item["domain"] for item in trace["unclassified_domains"]} == set(decisions)


@pytest.mark.parametrize('region', ['CT', 'es-ct'])
def test_shared_region_normalization(region):
    value = models.ResolveRouteRequest(**request().model_dump(exclude={'jurisdiction'}),
        jurisdiction={'scope': 'REGION', 'country_code': 'es', 'region_code': region})
    assert value.jurisdiction.region_code == 'ES-CT'


@pytest.mark.parametrize('country,region', [('ZZ', None), ('ES', 'FR-IDF'), ('ES', 'ES-XYZ')])
def test_shared_iso_validation(country, region):
    from common.models.protocol_models import JurisdictionContext
    with pytest.raises(ValueError):
        JurisdictionContext(scope='REGION' if region else 'COUNTRY', country_code=country, region_code=region)


def test_municipal_coverage_requires_same_local_identifier():
    signature = signatures.build_route_signature(request(jurisdiction={
        'scope': 'LOCAL', 'country_code': 'ES', 'region_code': 'ES-MD', 'jurisdiction_code': 'ES-MADRID'}))
    other = classified(jurisdiction={'scope': 'LOCAL', 'country_code': 'ES',
        'region_code': 'ES-MD', 'jurisdiction_code': 'ES-ALCALA'})
    assert not eligibility.jurisdiction_is_eligible(signature, other)
    other.jurisdictions[0].jurisdiction_code = 'ES-MADRID'
    assert eligibility.jurisdiction_is_eligible(signature, other)
    regional = classified(jurisdiction={'scope': 'REGION', 'country_code': 'ES', 'region_code': 'ES-MD'})
    assert eligibility.jurisdiction_is_eligible(signature, regional)


def test_unknown_resolution_requires_unambiguous_explicit_location():
    from common.jurisdiction import resolve_context_jurisdiction
    from common.models.protocol_models import JurisdictionContext, LocationContext
    unknown = JurisdictionContext(scope='UNKNOWN')
    location = LocationContext(scope='REGION', country_code='ES', region_code='ES-CT',
                               origin='explicit', confidence=0.95)
    assert resolve_context_jurisdiction(unknown, [location]).region_code == 'ES-CT'
    assert resolve_context_jurisdiction(unknown, [location, location]) is unknown
    assert resolve_context_jurisdiction(unknown, [location.model_copy(update={'confidence': 0.5})]) is unknown
    assert resolve_context_jurisdiction(unknown, [location.model_copy(update={'origin': 'inferred'})]) is unknown


def test_recovery_query_uses_taxonomy_and_sanitized_context():
    req = request(discovery_context={'entity_terms': ['statistics site:malicious.example']})
    query = query_builder.build_recovery_query(signatures.build_route_signature(req), req,
                                             ['SOURCE_TYPE_INELIGIBLE'])
    assert 'statistical office' in query
    assert 'site:' not in query
    assert 'Spain' in query


@pytest.mark.asyncio
async def test_old_policy_profile_is_not_reused():
    source = classified()
    old = profile(source).model_copy(update={'eligibility_policy_version': 0})
    repo = MemoryRepository()
    repo.profiles = {old.domain: old}
    router = service_module.SourceRouterService(repo, settings())
    assert await router._profile_fallback(signatures.build_route_signature(request()),
        [old.domain], repository_module.utc_now()) == []


@pytest.mark.parametrize('target,coverage,expected', [
    ({'scope': 'COUNTRY', 'country_code': 'ES'}, {'scope': 'REGION', 'country_code': 'ES', 'region_code': 'ES-CT'}, 'PARTIAL'),
    ({'scope': 'GLOBAL'}, {'scope': 'COUNTRY', 'country_code': 'JP'}, 'PARTIAL'),
    ({'scope': 'REGION', 'country_code': 'ES', 'region_code': 'ES-CT'},
     {'scope': 'LOCAL', 'country_code': 'ES', 'region_code': 'ES-CT', 'jurisdiction_code': 'ES-08019'}, 'PARTIAL'),
    ({'scope': 'LOCAL', 'country_code': 'ES', 'region_code': 'ES-CT', 'jurisdiction_code': 'ES-08019'},
     {'scope': 'COUNTRY', 'country_code': 'ES'}, 'FULL'),
    ({'scope': 'COUNTRY', 'country_code': 'ES'}, {'scope': 'COUNTRY', 'country_code': 'JP'}, 'UNKNOWN'),
])
def test_territorial_exploration_retains_actual_coverage(target, coverage, expected):
    signature = signatures.build_route_signature(request(jurisdiction=target))
    source = classified(jurisdiction=coverage)
    assert eligibility.territorial_coverage(signature, source) == expected
    assert eligibility.jurisdiction_is_eligible(signature, source) == (expected != 'UNKNOWN')
    assert ranking.route_candidate(signature, source).territorial_coverage == expected


def producer_classification():
    source = classified('publisher.example', authority='OTHER')
    return source.model_copy(update={'source_type': models.SourceType.COMPANY,
        'source_data_relationship': 'PRODUCER', 'producer_name': 'Research Group',
        'relationship_document_urls': ['https://publisher.example/report'],
        'documents': [models.SourceDocument(url='https://publisher.example/report')]})


def test_producer_eligibility_does_not_change_institutional_authority():
    source = producer_classification()
    signature = signatures.build_route_signature(request())
    assert eligibility.is_eligible(signature, source)
    assert source.authority_level.value == 'OTHER'
    assert not eligibility.is_eligible(signature, source.model_copy(update={'relationship_document_urls': []}))
    assert not eligibility.is_eligible(signature, source.model_copy(update={'topic_match': models.MatchLevel.PARTIAL}))
    assert not eligibility.is_eligible(signatures.build_route_signature(request(evidence_kind='LEGAL_TEXT')), source)


@pytest.mark.asyncio
@pytest.mark.parametrize('declared_url,entity,accepted', [
    ('https://publisher.example/report', 'Research Group', True),
    ('https://publisher.example/invented', 'Research Group', False),
    ('https://publisher.example/report', 'Different Group', False),
])
async def test_producer_requires_explicit_entity_and_discovered_document(monkeypatch, declared_url, entity, accepted):
    raw = producer_classification().model_dump(mode='json')
    raw['relationship_document_urls'] = [declared_url]
    async def complete(*args):
        return SimpleNamespace(content=json.dumps({'classifications': [raw]}))
    monkeypatch.setattr(classifier, 'acomplete', complete)
    req = request(discovery_context={'source_entity_terms': [entity], 'claim_text': 'The report states a value.'})
    candidate = models.CandidateSource(domain='publisher.example', url='https://publisher.example/report')
    if accepted:
        result = await classifier.classify_candidates(signatures.build_route_signature(req), req, [candidate], settings())
        assert result[0].documents[0].url == candidate.url
        routed = ranking.rank_sources([ranking.route_candidate(signatures.build_route_signature(req), result[0])],
            {candidate.domain: profile(result[0])}, 'es', 1)[0]
        from common.models.evidence_models import PreferredSource
        assert PreferredSource.model_validate(routed.model_dump()).source_data_relationship == 'PRODUCER'
    else:
        result = await classifier.classify_candidates(signatures.build_route_signature(req), req, [candidate], settings())
        assert len(result) == 1 and not result.failed_domains
        assert result[0].source_data_relationship == 'UNKNOWN'
        assert result[0].relationship_document_urls == []
        assert result.relationship_warnings
        assert not eligibility.is_eligible(signatures.build_route_signature(req), result[0])


@pytest.mark.asyncio
async def test_discovery_retains_specific_documents_from_later_queries(monkeypatch):
    async def search(provider, query, limit, **kwargs):
        if 'specific report' in query:
            return {'results': [{'url': f'https://publisher.example/report-{n}', 'title': 'Report'} for n in range(8)]}
        return {'results': [{'url': 'https://publisher.example/', 'title': 'Home'},
                            {'url': 'https://publisher.example/archive', 'title': 'Archive'}]}
    monkeypatch.setattr(service_module, 'search_with_provider', search)
    router = service_module.SourceRouterService(MemoryRepository(), settings())
    req = request(discovery_context={'entity_terms': ['Research Group'], 'search_terms': ['specific report']})
    candidates = await router._discover(req)
    assert len(candidates) == 1
    assert len(candidates[0].documents) == 5
    assert candidates[0].url == 'https://publisher.example/report-0'
    assert [d.url for d in candidates[0].documents] == [f'https://publisher.example/report-{n}' for n in range(5)]


def test_relationship_changes_invalidate_context_cache():
    a = request(discovery_context={'source_entity_terms': ['Producer A'], 'claim_text': 'Report A'})
    b = request(discovery_context={'source_entity_terms': ['Producer B'], 'claim_text': 'Report A'})
    assert signatures.route_key(signatures.build_route_signature(a)) != signatures.route_key(signatures.build_route_signature(b))


def test_producer_relation_is_route_specific_and_prioritized():
    source = producer_classification()
    sig = signatures.build_route_signature(request())
    primary = ranking.route_candidate(sig, source)
    official = classified()
    general = ranking.route_candidate(sig, official)
    assert primary.base_score < general.base_score
    results = ranking.rank_sources([general, primary],
        {source.domain: profile(source), official.domain: profile(official)}, 'es', 1)
    assert results[0].domain == source.domain
    assert 'source_data_relationship' not in profile(source).model_dump()
    assert ranking.route_candidate(sig, classified(source.domain)).source_data_relationship == 'UNKNOWN'


def test_unknown_source_coverage_does_not_hide_later_known_global_candidate():
    source = classified()
    from common.models.protocol_models import JurisdictionContext
    source.jurisdictions = [JurisdictionContext(scope='UNKNOWN'),
                            JurisdictionContext(scope='COUNTRY', country_code='JP')]
    signature = signatures.build_route_signature(request(jurisdiction={'scope': 'GLOBAL'}))
    assert eligibility.jurisdiction_is_eligible(signature, source)
    assert eligibility.territorial_coverage(signature, source) == 'PARTIAL'


@pytest.mark.asyncio
async def test_force_refresh_bypasses_common_search_cache(monkeypatch):
    from common.search.cache import MemorySearchCache, SearchCacheSettings
    cache, calls = MemorySearchCache(), []
    router = service_module.SourceRouterService(MemoryRepository(), settings())
    async def resolve(*args, **kwargs):
        async def load():
            calls.append(True)
            return {'results': [{'url': f'https://example.test/{len(calls)}'}]}
        return await cache.get_or_load('query', load, SearchCacheSettings())
    monkeypatch.setattr(router, '_resolve', resolve)
    assert (await router.resolve(request()))[1] == 'MISS'
    assert (await router.resolve(request(), force_refresh=True))[1] == 'BYPASS'
    value, status = await router.resolve(request())
    assert status == 'HIT' and value['results'][0]['url'].endswith('/1')
    assert len(calls) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize('relationship', [
    {'source_data_relationship': 'PRODUCER', 'producer_name': 'Statistical Office',
     'relationship_document_urls': ['https://official.example/report']},
    {'source_data_relationship': 'PRODUCER', 'producer_name': 'Statistical Office',
     'relationship_document_urls': []},
    {'source_data_relationship': 'PRODUCER', 'producer_name': 'Statistical Office',
     'relationship_document_urls': ['https://invented.example/report']},
    {'source_data_relationship': 'UNRECOGNIZED', 'producer_name': None},
    {'source_data_relationship': 'SECONDARY', 'relationship_document_urls': 'bad-list'},
])
async def test_invalid_optional_relationship_keeps_official_source_without_retry(monkeypatch, relationship):
    calls = []
    raw = classified('official.example').model_dump(mode='json')
    raw.update(relationship)
    async def complete(*args):
        calls.append(args[1])
        return SimpleNamespace(content=json.dumps({'classifications': [raw]}))
    monkeypatch.setattr(classifier, 'acomplete', complete)
    req = request()
    result = await classifier.classify_candidates(signatures.build_route_signature(req), req,
        [models.CandidateSource(domain='official.example', url='https://official.example/report')], settings())
    assert len(calls) == 1 and not result.failed_domains
    assert result[0].source_data_relationship == 'UNKNOWN'
    assert result[0].producer_name == '' and result[0].relationship_document_urls == []
    assert result[0].source_type == models.SourceType.STATISTICAL_OFFICE
    assert eligibility.is_eligible(signatures.build_route_signature(req), result[0])
    assert result.relationship_warnings[0]['domain'] == 'official.example'


@pytest.mark.asyncio
async def test_compact_decision_schema_and_server_owned_documents(monkeypatch):
    requests = []
    raw = classified('official.example').model_dump(mode='json')
    raw['documents'] = [{'url': 'https://invented.example/replacement', 'snippet': 'untrusted'}]
    raw['provider_score'] = 1
    raw['territorial_coverage'] = 'FULL'
    async def complete(*args):
        requests.append(args[1])
        return SimpleNamespace(content=json.dumps({'classifications': [raw]}))
    monkeypatch.setattr(classifier, 'acomplete', complete)
    req = request()
    candidate = models.CandidateSource(domain='official.example', url='https://official.example/report',
        title='Original report', snippet='Original discovery hint', provider_score=0.25,
        provider_metadata={'opaque': 'x' * 10000})
    result = await classifier.classify_candidates(signatures.build_route_signature(req), req, [candidate], settings())
    schema = requests[0].response_schema
    properties = schema['$defs']['ClassificationDecision']['properties']
    assert not {'documents', 'territorial_coverage', 'provider_score'} & properties.keys()
    assert 'SourceDocument' not in schema['$defs']
    payload = json.loads(requests[0].prompt.split('Input:\n', 1)[1].split('\nUse ISO', 1)[0])
    assert set(payload['candidates'][0]) == {'domain', 'documents'}
    assert 'opaque' not in requests[0].prompt
    assert result[0].documents[0].url == candidate.url
    assert result[0].documents[0].snippet == candidate.snippet
    assert result[0].provider_score == 0.25
    assert result[0].territorial_coverage == 'UNKNOWN'


@pytest.mark.asyncio
async def test_profile_recovery_precedes_additional_discovery_and_preserves_age(monkeypatch):
    source = classified('official.example')
    saved = profile(source)
    repo = MemoryRepository(profiles={source.domain: saved})
    original = saved.model_dump()
    router = service_module.SourceRouterService(repo, settings())
    calls = []
    async def search(*args, **kwargs):
        calls.append('search')
        return {'results': [{'url': 'https://official.example/report', 'title': 'Specific report'}]}
    async def fail(*args, **kwargs):
        calls.append('classify')
        raise LLMResponseError('invalid core fields')
    monkeypatch.setattr(service_module, 'search_with_provider', search)
    monkeypatch.setattr(service_module, 'classify_candidates', fail)
    trace = {}
    result = await router.resolve(request(), evaluation_trace=trace)
    assert calls == ['search', 'classify']
    assert result.diagnostic_code == 'PROFILE_FALLBACK'
    assert not result.diagnostics.recovery_attempted
    assert result.sources[0].documents[0].url == 'https://official.example/report'
    assert result.sources[0].source_data_relationship == 'UNKNOWN'
    assert repo.profiles[source.domain].model_dump() == original
    assert trace['profile_fallback_candidates'][0]['decision'] == 'REUSED'


@pytest.mark.asyncio
async def test_cold_does_not_use_profiles_to_skip_recovery(monkeypatch):
    source = classified('official.example')
    repo = MemoryRepository(profiles={source.domain: profile(source)})
    original = repo.profiles[source.domain].model_dump()
    router = service_module.SourceRouterService(repo, settings())
    calls = []
    async def search(*args, **kwargs):
        calls.append('search')
        return {'results': [{'url': 'https://official.example/report'}]}
    async def fail(*args, **kwargs):
        raise LLMResponseError('invalid core fields')
    monkeypatch.setattr(service_module, 'search_with_provider', search)
    monkeypatch.setattr(service_module, 'classify_candidates', fail)
    result = await router.resolve(request(), force_refresh=True)
    assert calls == ['search', 'search']
    assert not result.sources and not result.diagnostics.fallback_domains
    assert result.diagnostics.recovery_attempted
    assert repo.profiles[source.domain].model_dump() == original


@pytest.mark.asyncio
async def test_recovery_profiles_append_trace_and_exclude_expired_profiles(monkeypatch):
    old, valid = classified('expired.example'), classified('recent.example')
    profiles = {s.domain: profile(s) for s in [old, valid]}
    profiles[old.domain].last_verified_at -= timedelta(days=40)
    repo = MemoryRepository(profiles=profiles)
    router = service_module.SourceRouterService(repo, settings())
    calls = []
    async def search(*args, **kwargs):
        domain = old.domain if not calls else valid.domain
        calls.append(domain)
        return {'results': [{'url': f'https://{domain}/report'}]}
    async def classify(*args, **kwargs):
        return classifier.ClassificationResults([], [item.domain for item in args[2]])
    monkeypatch.setattr(service_module, 'search_with_provider', search)
    monkeypatch.setattr(service_module, 'classify_candidates', classify)
    trace = {}
    result = await router.resolve(request(), evaluation_trace=trace)
    assert calls == [old.domain, valid.domain]
    assert [s.domain for s in result.sources] == [valid.domain]
    decisions = {d['domain']: d for d in trace['profile_fallback_candidates']}
    assert decisions[old.domain]['decision'] == 'PRECHECK_REJECTED'
    assert decisions[valid.domain]['decision'] == 'REUSED'
    assert result.sources[0].documents[0].url == 'https://recent.example/report'


def test_decision_payload_omits_repeated_discovery_text():
    source = classified('official.example')
    source.documents = [models.SourceDocument(url=f'https://official.example/report-{n}',
        title='Discovered report', snippet='x' * 2000) for n in range(5)]
    expanded = source.model_dump(mode='json')
    compact = models.ClassificationDecision.model_validate({k: v for k, v in expanded.items()
        if k not in {'documents', 'territorial_coverage', 'provider_score'}}).model_dump(mode='json')
    assert len(json.dumps(compact)) < len(json.dumps(expanded)) / 4


def test_local_discovery_uses_order_passage_and_is_independent_of_hint_order():
    from common.utils.retrieval_context import retrieval_terms

    claim = "El rendimiento de la instalación aumentó durante el ensayo."
    article = f"Según Nereida, {claim.lower()}\nMarina presentó un libro en otra ciudad."
    hints = ["instalación", "ensayo rendimiento"]
    data = {"text": claim, "search_hints": {"search_keywords": hints}}
    terms = retrieval_terms(data, article)
    hints.reverse()
    assert retrieval_terms(data, article) == terms
    req = request(discovery_context={"claim_text": claim, "search_terms": terms})
    queries = query_builder.build_discovery_queries(signatures.build_route_signature(req), req)
    assert 1 <= len(queries) <= 2
    assert "nereida" in " ".join(queries).lower()
    assert "marina" not in " ".join(queries).lower()


def test_contextual_discovery_falls_back_when_sanitized_terms_are_empty():
    req = request(discovery_context={"claim_text": "A claim", "search_terms": ["site:example.org", "filetype:pdf"]})
    signature = signatures.build_route_signature(req)
    assert query_builder.build_discovery_queries(signature, req) == [
        query_builder.build_generic_discovery_query(signature, req)]


@pytest.mark.asyncio
async def test_contextual_recovery_adds_document_from_already_eligible_domain(monkeypatch):
    router = service_module.SourceRouterService(MemoryRepository(), settings())
    req = request(discovery_context={"claim_text": "Ensayo Nereida", "search_terms": ["ensayo", "Nereida"]})
    calls = []

    async def search(*args, **kwargs):
        calls.append(kwargs.get("search_profile"))
        path = "ensayo-nereida" if calls[-1] == "fallback" else "index"
        return {"results": [{"url": f"https://idescat.cat/{path}"}]}

    async def classify(signature, request, candidates, settings):
        return [classified().model_copy(update={"documents": candidates[0].documents})]

    monkeypatch.setenv("EXA_SEARCH_TYPE_PRIMARY", "lite")
    monkeypatch.setenv("EXA_SEARCH_TYPE_FALLBACK", "auto")
    monkeypatch.setattr(service_module, "search_with_provider", search)
    monkeypatch.setattr(service_module, "classify_candidates", classify)
    result = await router.resolve(req)
    assert len(calls) == 2
    assert "LOW_DOCUMENT_RELEVANCE" in result.diagnostics.recovery_reasons
    assert result.sources[0].documents[0].url.endswith("/ensayo-nereida")
