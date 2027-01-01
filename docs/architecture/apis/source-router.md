# Source Router

Internal service used exclusively by `RAG_EVIDENCE_VALIDATION + LOCAL`. Discover real domains, rank candidates with closed enums, apply geographic eligibility and deterministic ranking, and separate two memories in MongoDB:

- `domain_profiles_v1`: Stable Domain Properties (`source_type`,
`authority_level`, jurisdictions, topics, types of evidence and languages).
- `source_routes_v2`: reusable routes formed by `topic_code`,
`evidence_kind`, canonical jurisdiction and, when present, a fingerprint of the
contextual discovery terms; they contain only references and scores.

```text
RouteSignature -> source_routes_v2 -> FRESH -> unir DomainProfile -> ranking
                                  `-> MISSING/STALE -> SearchProvider -> LLM batch
                                                     -> eligibility -> upsert
```

## Runtime limits

The manifests configure one replica, a 90 s classification budget, a 120 s
whole-resolution budget and a 135 s validator client timeout. The classifier
can retain already valid candidates and compatible WARM fallback profiles
without accepting unclassified domains. Typed failures distinguish technical
classification failure/timeout from legitimate absence of eligible sources.
These limits do not establish a universal individual-validator deadline.
Prod uses OFF/WARM; explicit authorized FULL/COLD belongs to development.

External discovery uses the provider selected by `SEARCH_PROVIDER`; Source
Router supports either Exa or Tavily. Common Search applies a process-local
minimum interval before each provider attempt. The configured initial rate is
0.8 calls/s, with a 1.25 s spacing and up to 30 s total wait budget per
provider operation. The pod runs one Uvicorn worker; each replica has its own
limiter and cooldown. Replica count and rolling updates multiply aggregate
throughput, while restarts reset state. This is not a provider-account-wide
quota guarantee. Configure `API_KEY_PROVIDER` in the existing Secret with a
key for the provider selected by `SEARCH_PROVIDER`. Change the provider and
corresponding Secret value together, then restart/roll out the deployment.
There is no automatic switch to another provider.

## API

`POST /routes/resolve` accepts `topic_code`, `evidence_kind`, `jurisdiction`,
`language` and an optional `discovery_context` containing bounded
`entity_terms` and `search_terms`. All taxonomy fields use the
`routing-taxonomy-v2` closed vocabulary. It returns `route_key`, `route_state`,
`router_version` and `sources[]` with domain, type, authority, jurisdictions,
score, and profile version. A `FRESH` path does not make external calls.

The key is:

```text
route-v2|routing-taxonomy-v2|TOPIC_CODE|EVIDENCE_KIND|JURISDICTION_KEY
route-v2|routing-taxonomy-v2|TOPIC_CODE|EVIDENCE_KIND|JURISDICTION_KEY|CTX:FINGERPRINT
```

The first form remains compatible with requests without discovery context. The
second prevents a route discovered for one entity or factual search intent from
being reused for another one. Raw assertion text is not part of the key; the
fingerprint is derived from normalized, bounded terms.

`GET /routes` supports `route_key`, `topic_code`, `evidence_kind`, `jurisdiction_key` and `limit` filters. `GET /routes/{route_key}` recovers an exact route. Both endpoints are Mongo-only and never run Discovery or LLM.

## Resolution and interconnection flow

The usual caller is `validate-asertions`. For an assertion in LOCAL mode, it
builds the payload from `assertion.topic_code`, `assertion.evidence_kind`,
`assertion.context.jurisdiction`, the context language, entity names and the
already structured search hints. `source-router` does not receive unrestricted
raw assertion text.

The resolution follows these steps:

1. `signatures.py` builds `RouteSignature` and the canonical `route_key`.
2. If there is a route whose `refresh_after` has not yet expired, your
domain profiles and recalculates the ranking without calling search engine or LLM.
3. For a `MISSING` or expired (`STALE`), `query_builder.py` generates up to two
contextual discovery queries from the leading entity and search hint. The
taxonomy-only query is retained as a fallback when contextual discovery returns
no candidates. Provider-specific operators are removed and terms are bounded.
ISO codes remain the internal representation and identity of the route, but
expand to complete geographical names — including the requested language when
available — before calling Exa or Tavily.
4. `classifier.py` ranks all candidates in an LLM batch. The output is
valid per candidate against `SourceClassification`; LLM describes properties and compatibility, but does not decide the selection or veracity.
5. `eligibility.py` applies deterministic rules: theme matching and
evidence, type of source allowed by `EVIDENCE_SOURCE_TYPES`, jurisdictional coverage and authority other than `UNKNOWN`/`OTHER`.
6. Eligible ratings update `domain_profiles_v1` and become
in `RouteCandidate`. `ranking.py` commands them; the default limit is `SOURCE_ROUTER_MAX_SOURCES` (8).
7. The path is persistent and `ResolveRouteResponse` is returned.

The rear connection is unidirectional: `validate-asertions` passes `sources[]` as `search_policy.preferred_sources` to `evidence-search`; the latter creates requests with `include_domains` and never calls Source Router again. If LOCAL does not receive eligible sources, the search is omitted with `no_eligible_local_sources`.

## Contracts and metadata

The metadata deliberately separates between route identity, stable profile and selection decision:

- `RouteSignature` contains `taxonomy_version`, `topic_code`, `evidence_kind`,
the complete `jurisdiction` and `jurisdiction_key`. The jurisdiction supports `GLOBAL`, `SUPRANATIONAL`, `COUNTRY`, `REGION`, `LOCAL` and `UNKNOWN`, with codes validated according to the scope.
- `DomainProfile` retains reusable domain properties: `source_type`,
`authority_level`, jurisdictions, topics, types of evidence, languages, `classification_confidence`, `classification_model`, `profile_version` and `last_verified_at`. A new classification replaces previous territorial coverage; a fallback does not prolong `last_verified_at`.
- `RouteCandidate` retains only the path dependent fields:
thematic and evidence coincidences, semantic relevance, supplier score, justification and `base_score`.
- `RoutedSource` is the metadata that crosses the boundary to Evidence Search:
domain, type, authority, jurisdictions, themes, supported evidence, languages, `route_score`, `rank`, `reason` and `profile_version`.

The `route_score` combines authority (30%), geographic specificity (25%), match of the type of evidence (16%), theme (14%), semantic relevance (8%), rating confidence (5%) and vendor score (2%). A bonus of 0.03 is added when the requested language is on the profile. The draws are resolved by domain to maintain reproducible results.

Evidence Search recopy this metadata in every evidence: `source_type`, `authority_level`, `route_score`, `why_selected` and `profile_version`. It also calculates `relationship_to_origin` (`ORIGINAL`, `INDEPENDENT` or `UNKNOWN`), so that evidence and decision of routing remain auditable from end to end.

The classifier cannot add domains or decide truthfulness. A candidate with the theme or evidence `NONE`, desconocida/no authority admitted or incompatible jurisdiction is ruled out. A failed refresh can reuse a `STALE` path; a failed `MISSING` does not manufacture domains.

In taxonomy v2, `INFRASTRUCTURE_OPERATOR` is a reusable institutional type for
entities whose enduring role is operating shared physical or digital
infrastructure and publishing first-party operational measurements. It is
eligible for `STATISTICAL_DATA`, but topic match, jurisdiction and authority
remain independent eligibility checks. It does not mean that every
infrastructure-owning company, press article or secondary report qualifies.
Routes and stored profiles from taxonomy v1 are not reused under v2.

## Fallback and recovery

Fallback is part of the existing resolution engine in
[`service.py`](../../../api/source-router/app/service.py). Each stage keeps the
requested topic, evidence kind and jurisdiction. Discovery recovery uses the
selected search provider; it does not switch between Exa and Tavily.

| Mechanism | Trigger | Behavior |
| --- | --- | --- |
| Generic discovery query | Contextual queries produce no candidates | Run the taxonomy/geography query. Skip it when contextual discovery already found candidates. |
| Recent domain profile | Classification fails or omits a discovered domain | Check compatible profiles before another discovery round. Reapply deterministic eligibility and retain current discovery documents. |
| Recovery discovery | No eligible classification or reusable profile remains, or eligible documents have low contextual relevance | Run one reason-directed recovery tier, using the provider's alternate mode when configured, otherwise its primary mode. |
| Previous route | Refresh fails or produces no eligible classifications or recovered profiles | Re-rank the compatible stored route and return `route_state=STALE`, `stale_route_used=true` and `degraded=true`. |

Recovery discovery requires either a configured alternate mode or candidates
from primary discovery. Therefore an empty primary result with no alternate
mode does not trigger an additional recovery tier. Low relevance means that
`claim_text` is present, normalized `search_terms` provide target words, and
the best document relevance among eligible classifications is below `0.4`.
Relevance is the fraction of target words found in the document's title, URL
and snippet. This is a lexical retrieval heuristic, not a
confidence or truthfulness score. Recovery prioritizes search hints containing
missing target terms and records `LOW_DOCUMENT_RELEVANCE`.

Only newly discovered domains are classified in the recovery tier. New documents
from an already classified domain can enrich its retained hints without another
classification. Failed new domains receive the same profile checks. Valid
classifications survive a recovery-discovery failure; recovery does not remove
the normal eligibility, extraction or citation requirements.

Authorized COLD/forced refresh bypasses stored routes, profile fallback and
the Common Search response cache. It still permits fresh discovery recovery.
WARM profile reuse requires the current router version, eligibility policy
version 2, matching topic/evidence and an unexpired `last_verified_at` under
`SOURCE_ROUTE_REFRESH_SECONDS`. Reuse does not extend that timestamp or inherit
producer relationships. A fresh explicit eligibility rejection is not replaced
with an old profile.

Previous-route compatibility checks cover eligibility policy, discovery provider
and stored discovery configuration. Legacy routes without `discovery_config`
remain readable for the same provider. A changed provider or recorded search
policy excludes the old route from fallback. The outer request deadline still
returns typed HTTP 504 when exhausted; stored-route fallback does not override
that deadline.

### Diagnostics and verification

Inspect `sources`, `degraded`, `diagnostic_code`, `stale_route_used` and
`diagnostics` together. `route_state=STALE` alone can also mean a successful
refresh of an expired route; `stale_route_used` identifies actual stored-route
reuse. Likewise, a recently cached degraded route can return `FRESH`.

`diagnostics.recovery_attempted` and `recovery_reasons` describe discovery
recovery; `fallback_domains` lists reused domain profiles. `PROFILE_FALLBACK`
identifies that profile recovery, while `classification_error_code` preserves
the technical classification failure. Under the authorized evaluation capture
policy, traces add `query_execution[].search_profile/search_mode/search_type`,
`profile_fallback_candidates`, `preserved_domains` and `diagnostics_origin`.
An exception-driven stale response carries stored diagnostics; a refresh with
no eligible sources carries the current resolution's diagnostics.

The existing [Router regression suite](../../../tests/api/test_source_router.py)
covers provider profiles, generic-query fallback, compatible and expired domain
profiles, COLD bypass, stale-route reuse, short degraded caching and contextual
recovery of documents from an already eligible domain. These simulated cases
do not establish live provider quality, cost or deployed acceptance.

<a id="partial-classification-and-recovery"></a>
### Partial classification

The LLM response is validated by candidate. Valid domains are retained between attempts; a correction is requested only of invalids or omitted ones, with a maximum of two calls. A format or supplier error in the second attempt also does not eliminate the valid results of the first attempt. Domains that do not appear in the discovery are not accepted.

The prompt explains the restrictions of each jurisdiction. Standardisation only eliminates unequivocal redundancys (e.g., `COUNTRY/ES` with `jurisdiction_code=ES`). It does not remove a real region or invent absent codes or member countries of a supranational entity; such cases require correction of the classifier.

For discovered domains whose classification fails, existing profiles of `domain_profiles_v1` can be reused. They must have the same version of the router, a more recent verification than `SOURCE_ROUTE_REFRESH_SECONDS`, include theme and type of evidence, and exceed the rules of authority, source type, and jurisdiction. This recovery does not update the date of profile verification. It does not incorporate domains without classifying or changing LOCAL to external search.

Partial or recovered routes carry `degraded=true` and expire in up to five minutes to allow reconstruction. The diagnosis is preserved in MongoDB and cache responses. An answer without eligible candidates does not create an empty route with 30 days expiration; if there is an earlier route it is reused as `STALE`.

Resolution has a configurable overall budget (`SOURCE_ROUTER_REQUEST_BUDGET_SECONDS`, default 120 s) and classification has a smaller budget (`SOURCE_ROUTER_CLASSIFICATION_BUDGET_SECONDS`, default 90 s). The LOCAL validator waits 135 s by default. A provider transport timeout can receive one additional classification attempt within the same budget; classifications already accepted remain available. A classification timeout without safe sources is reported as `CLASSIFICATION_TIMEOUT`. Exhausting the overall Router budget returns a typed HTTP 504. The validator treats technical classification failures without sources as `ERROR`; genuine absence of eligible or discovered sources still produces an `UNKNOWN` abstention. The first path is relevant to prod and desa; acceptance in kind and the target prod profile remains pending.

`diagnostic_code` distinguishes `CLASSIFICATION_PARTIAL`, `CLASSIFICATION_FAILED`, `PROFILE_FALLBACK`, `NO_DISCOVERY_CANDIDATES` and `NO_ELIGIBLE_SOURCES`. `diagnostics` lists domains that have been discovered, classified, rejected by eligibility, failed and recovered from profiles. `rejected_domain_details` persists each rejected domain together with deterministic reasons such as `JURISDICTION_MISMATCH`, `TOPIC_MISMATCH`, `EVIDENCE_KIND_MISMATCH`, `SOURCE_TYPE_INELIGIBLE` or `AUTHORITY_INELIGIBLE`. The validator keeps these fields in `evidence_search_response.route`, and continues to look for evidence when the degraded response contains sources.

Logs include the path key, query and URLs of the discovery, errors per candidate and the JSON of the rejected candidate (limited to 4000 characters). The complete raw response of the supplier is not stored. This trace allows to distinguish absence of results, schema errors and eligibility rejections.

Persistence variables: `SOURCE_ROUTES_COLLECTION=source_routes_v2`, `SOURCE_DOMAIN_PROFILES_COLLECTION=domain_profiles_v1` and `SOURCE_ROUTER_VERSION=source-router-v3`. The version change invalidates fresh routes generated before the two-tier discovery policy.

The search engine uses provider-neutral `primary` and `fallback` profiles. Each adapter maps them to its own modes and declares whether an alternate mode exists. Router recovery follows the triggers above; Evidence Search requests its fallback when full-text retrieval yields too few citable documents. The Router Kubernetes ConfigMap sets `EXA_PRIMARY_MODE=lite` and `EXA_FALLBACK_MODE=auto`; the older `EXA_SEARCH_TYPE_PRIMARY/FALLBACK` variables remain accepted. Tavily defaults to `TAVILY_PRIMARY_DEPTH=advanced` with no alternate mode; `TAVILY_FALLBACK_DEPTH` can opt into a second search depth. Recovery with the same mode remains possible when primary discovery returned candidates. Traces include `search_profile`, the effective `search_mode`, and the legacy-compatible `search_type` field.

Provider adapters own their endpoints (`EXA_API_URL` and `TAVILY_API_URL`, with `SEARCH_API_URL` as a compatibility fallback) and read credentials from the shared `API_KEY_PROVIDER` setting. Do not leave an Exa `SEARCH_API_URL` configured when switching to Tavily. Evidence-cache keys include only effective settings of the active adapter. New router documents store `discovery_config`; routes from another provider or a changed policy are neither served fresh nor reused after a failed refresh. Older routes without this field remain readable for the same provider until refreshed.

`SOURCE_ROUTER_DISCOVERY_MAX_RESULTS` controls the candidates requested by the router (12 application default; 10 in the Kubernetes ConfigMap). The shared search layer respects that value; `SEARCH_PROVIDER_MAX_RESULTS` is a common technical guardrail (50 application default; 10 in the Kubernetes ConfigMaps for Router and Evidence Search), not the functional limit of Evidence Search.

## Jurisdiction recovery and eligibility policy

The shared jurisdiction contract validates ISO 3166-1 countries and ISO 3166-2 subdivisions against the pinned `pycountry` catalogue. It verifies the subdivision's parent country and normalizes unambiguous subdivision suffixes. URLs and ambiguous local identifiers remain invalid. Generation and source classification share code-format instructions.

For an UNKNOWN assertion, the validator can use exactly one explicit COUNTRY or REGION location with confidence >= 0.9. Multiple, inferred, invalid or less-confident locations preserve UNKNOWN. Resolution logs the original and effective keys. The threshold is an initial engineering choice pending calibration. Location metadata does not carry municipal identifiers, so this recovery does not infer a municipality.

Municipal sources require an identical local identifier. A source covering the parent region or country can still qualify. Source type, authority, topic and evidence matching apply independently. Selection and evaluation use the same rejection engine.

Diagnostics expose `unresolved_jurisdiction`, overlapping `rejection_counts`, `recovery_attempted` and `recovery_reasons`. One discovery recovery uses the rejection reasons, existing evidence/source-type taxonomy and sanitized contextual terms. Only new domains are classified. Provider fallback modes and existing request/classification budgets still apply.

Routes and profiles record `eligibility_policy_version=2`. Legacy routes and fallback profiles are excluded without deletion. A new classification replaces previous territorial coverage. Initial refreshes can increase discovery/classification traffic after rollout.

Local acceptance does not establish a reduction in real empty routes, provider cost or latency. International municipal identifier resolution, recovery of valid jurisdictions within a partially malformed domain classification, and provider benchmarks remain follow-up work. An unresolved code remains rejected until it can be verified.


## Territorial exploration and cited producers

Broad requests retain their jurisdiction and can explore narrower sources: COUNTRY admits its regional/local sources, REGION admits local sources with the same region code, and GLOBAL admits sources with known narrower coverage. Different municipalities remain isolated for LOCAL requests. The route records FULL, PARTIAL or UNKNOWN territorial coverage. FULL describes spatial coverage and does not certify documentary support. Partial coverage alone cannot establish a broader aggregate.

The shared routing contract adds PRODUCER, DISTRIBUTOR, SECONDARY and UNKNOWN source/data relationships. PRODUCER requires a name from explicitly cited SOURCE entities and URLs actually retained from discovery. An eligibility exception applies only for exact topic/evidence matches, a known source type and research/statistics/disclosure/statement/primary-document evidence kinds. Institutional authority is retained. Documented producers receive ranking priority. Evidence Search labels a fetched document PRODUCER only if its URL is one of the relationship's supporting documents. The validator prompt distinguishes attributed publication from corroboration of the underlying fact. Article-origin independence and citation validation continue through the existing engine.

A domain retains up to five distinct HTTP(S) documents, with titles limited to 1,000 characters and snippets to 2,000. Later contextual search documents precede earlier generic results. Discovery hints are persisted in route candidates, never as reusable domain-profile relationships. Claim text and cited source entity names participate in route identity. Router and Evidence Search share the PreferredSource contract and preserve legacy defaults for missing fields.

Evidence Search diversifies document hints within at most half its candidate budget, leaving capacity for new provider search results. Hints pass through the existing extraction, SSRF, deduplication and citation checks. A title, URL or discovery snippet cannot become a documentary citation without the existing extraction checks. Request, extraction and source budgets remain effective.

Deploy updated strict consumers before enabling the expanded Router payload. Eligibility policy version 2 excludes earlier route/profile fallback policies without deleting records. Local tests establish contract behavior; provider quality, cost, latency and deployed LIGHT/BLOCKCHAIN acceptance require separate evidence. Jurisdiction catalogue depth and document classification remain limitations, including ambiguous municipal identifiers and cross-country aggregates.

## Classification latency corrections

The LLM response contract is `ClassificationBatch[ClassificationDecision]`. Institutional fields and validators are shared with the complete server-side `SourceClassification`, while discovered documents, territorial coverage and provider scores are absent from the model's response schema. Input candidates contain their domain and bounded documents once. Primary URL/title/snippet duplicates and opaque provider metadata are omitted from classification input. The server attaches the original retained documents and provider score after validating the decision. Legacy echoed runtime fields are ignored.

Relationship validation is independent of institutional validation. An unrecognized relationship, malformed optional field, undiscovered supporting URL or unsupported producer identity clears the entire optional relationship to UNKNOWN and removes its eligibility exception. The valid institutional classification remains available. Such corrections produce `diagnostics.relationship_warnings` and do not cause a domain retry. A private source that depended on the removed producer exception must still pass ordinary eligibility. Core taxonomy and jurisdiction failures retain selective retries. Complete delivery contracts continue to enforce document-domain association and producer proof requirements.

After primary classification, the Router checks recent compatible profiles for failed discovered domains before scheduling recovery discovery. An eligible profile can avoid that extra search/classification round. New failed domains from a recovery tier are checked separately. Both checks use the same existing profile policy, with current-time expiry, taxonomy/version, topic, evidence, authority and jurisdiction checks. Current discovery hints accompany reused profiles; producer relationships are not inherited and verification age is not extended. Fresh explicit rejections are not replaced with old profiles. COLD bypasses these profile checks.

Local regression covers official sources with invalid optional producer metadata, private sources losing their exception, server-owned documents, compact schemas, early profile recovery, unchanged verification age, expired-profile exclusion, cumulative trace decisions and COLD. A synthetic eight-domain/five-document fixture reduced serialized decision output from 87,041 to 3,089 bytes and input from 100,777 to 83,753 bytes. This compares serialization shapes, not measured provider tokens, latency or factual quality.
