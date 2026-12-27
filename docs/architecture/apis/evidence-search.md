# Evidence Search

`api/evidence-search` recovers specific documents for RAG validators. It does not uncover authorities, does not classify domains, and does not consult `source-router`.

Prod capture is OFF/WARM. Detailed evaluation traces are private, authorized
development artifacts rather than ordinary production response promises.
The code default for acquisition is DIRECT; the current Kubernetes ConfigMap
selects SMART. Runtime settings and per-response extraction policy determine
what was actually used. [Evaluation contract](../../tests/benchmark-viewer-contract.md).

Assertion evidence search and provider extraction use the backend selected by
`SEARCH_PROVIDER`; Evidence Search supports either Exa or Tavily. The shared Common Search layer
applies a process-local 0.8 calls/s limit (1.25 s minimum spacing) to external
attempts, with a 30 s total wait budget per provider operation. Retries consume
new turns; HTTP 429 responses establish a local cooldown. Each of the current
two pods runs one Uvicorn worker and has independent limiter state, so their
aggregate rate can reach 1.6 calls/s. Rolling updates can temporarily increase
it, and restarts reset state; this is not a global provider-quota guarantee.
Configure `API_KEY_PROVIDER` in the existing Secret with a key for the provider
selected by `SEARCH_PROVIDER`. Provider changes require updating the setting
and matching Secret value; the service does not automatically fail over to
another provider.
Tavily's adapter cannot prove live freshness for URL extraction, so validate
the configured acquisition policy before switching a deployment that requires
provider-proven live extraction.

## Contract v2

`POST /search/evidence` receives:

- `assertion`: Full `assertions-document-v2` assertion.
- `origin_document`: URL/domain of the news, or both to `null` if unknown.
- `search_policy`: A RAG strategy, boundaries and `preferred_sources`.

There are only three strategies:

| Strategy | Dominions | Plan |
|---|---|---|
| `LOCAL` | Required `preferred_sources` produced by Source Router | Restricted search and refill within those same domains |
| `EXT_OFFICIAL_FIRST` | Do not accept `preferred_sources` | Preferential official request and then general search |
| `EXT_ONLY_OFFICIAL` | Do not accept `preferred_sources` | Official single request and subsequent deterministic filter by `source_type` |

`NONE` does not exist. The autonomous web search is already represented by `LLM_SEARCH_VALIDATION` and does not go through this service.

The answer contains the plan executed as structured objects, the resolution of normalized domains and evidences. Each evidence retains `source_type`, `authority_level`, `route_score`, `profile_version` and `relationship_to_origin`. The original document may appear as context, but grounding does not admit it as independent decisive evidence.

`provider_trace` is the stable audit trail for calls to Exa/Tavily. Every planned request has a `plan_sequence`; every HTTP request actually attempted also has a sequential `provider_call_id`, `call_sequence`, UTC start/end timestamps, duration and an `EXECUTED` or `FAILED` status. `SKIPPED` requests have no call identifier and do not count as provider calls. Every returned URL records its provider rank and decision (`RETAINED`, `DUPLICATE`, policy drop or budget exclusion), while every final evidence contains all its `provider_call_ids` and its first provider call.

On a cache hit, `provider_trace.requests` is empty and its summary reports zero calls for the current validation. If the cached entry was created with the current contract, `cached_origin_requests` preserves the historical calls that originally retrieved those URLs. Legacy cache entries explicitly report `NOT_RECORDED_LEGACY_CACHE`; the service and viewer never infer a call count from a query plan or from the number of URLs.

A source is citable when Evidence Search obtains document text under the configured extraction policy and generates contexts with `context_id`, `text_sha256` and `citation_eligible=true`. The default `DIRECT` mode downloads the URL and produces `origin=fetched_document`. Optional `SMART` mode can use full `raw_content` already returned by Search and produces `origin=provider_extracted`. With `EVIDENCE_ALLOW_PROVIDER_EXTRACT=true`, SMART can call the provider's URL extractor after direct HTTP fails; `PROVIDER` can use Search text or that extractor without direct HTTP. This extra call has a per-request budget. Highlights and snippets alone never qualify. A Search copy carries `freshness_status=UNKNOWN`; requiring known freshness makes SMART use direct HTTP, then a provider URL extraction only if its adapter proves a live read. If no method succeeds, URL, title and snippet remain for diagnosis but contexts are empty and `citation_status=unavailable`. See [implementation plan and progress](../designs/evidence-retrieval-engine-plan.md).

Each attempted source reports `acquisition_attempts` and `document_provenance` (method, provider, URLs, reception time, freshness status, text hash and optional snapshot ID). The response carries both the legacy `evidence_bundle_hash` and additive `evidence_bundle_hash_v2`, which binds delivered context text to declared provenance. Full document text is stored in content-addressed MongoDB snapshots when it fits the configured limit; a snapshot ID supports later verification of the declared document hash. This establishes integrity of the acquired copy, not authenticity of the original website.

`extraction_policy` records the effective mode, provider extraction allowance and budget, freshness requirement and snapshot reuse age in each response. It lets evaluators compare campaigns without guessing the active service configuration.

The retrieval pipeline detects HTML, PDF and textual payloads from their content before trusting the HTTP header. Each source reports the effective format/extractor, HTTP status, downloaded bytes, individual attempts and a stable failure object (`stage`, `code`, `retryable`). Candidate selection is round-robin by domain and limits concentration from one host.

If the first documents do not yield enough citationable contexts, the service first consumes unused candidates already returned by the provider. This does not issue another search and never downloads the same URL twice. Only after that pool is exhausted does the existing policy-safe provider refill run: `LOCAL` remains inside the routed domains and `EXT_ONLY_OFFICIAL` remains official-only. The response exposes `retrieval_summary` (budgets, extracted/citationable documents, failure counts and stop reason) and `cache_policy`.

The validator selects only `context_id`; it does not control the URL or the text that persists. Validate Asers reconstructs `evidence_used` from the canonical context and rejects missing or ambiguous identifiers.

MongoDB saves `evidence_search_cache_v2` and the short-lived shared URL outcome collection `evidence_unusable_urls_v1`, both with TTL. The latter lets every replica defer a recently unusable URL in favour of another candidate from the same provider response. The response-cache key includes standardized assertion, origin, full strategy, routed profiles and search backend settings, including the retrieval contract version. Changing any of them separates the cache entry. Positive responses use the normal TTL; empty or retryable failures use a short negative TTL; non-retryable unusable documents use an intermediate TTL. The new version does not reuse old responses, so it does not require deleting the collection.

Relevant tuning variables are `EVIDENCE_CANDIDATE_MULTIPLIER`, `EVIDENCE_MAX_RESULTS_PER_DOMAIN`, `EVIDENCE_TARGET_CITABLE_SOURCES`, `EVIDENCE_SEARCH_TRANSIENT_FAILURE_TTL_SECONDS`, `EVIDENCE_SEARCH_UNUSABLE_TTL_SECONDS`, `EVIDENCE_UNUSABLE_URL_TTL_SECONDS` and `EVIDENCE_UNUSABLE_URL_MAX_ENTRIES`.

`DELETE /admin/cache` empties that cache exclusively. Old collections are removed by `scripts/k8s/realign-source-routing-mongodb.sh`.
