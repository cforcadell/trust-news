# Shared provider infrastructure

`api/common/llm` centralizes provider selection, sync/async HTTP execution,
timeouts, retry policy, error mapping, structured JSON parsing and usage
metadata. It supports the existing Gemini, OpenRouter, Mistral and Grok
(OpenAI-compatible) providers. Business prompts and response schemas remain in
`generate-asertions`, `validate-asertions` and `source-router`.

`api/common/search` centralizes `SearchProvider`, `SearchRequest/SearchResult`,
the Exa and Tavily adapters, URL/domain normalization, provider selection,
timeouts, retries and errors. Its consumers are `evidence-search` and
`source-router`; query construction, routing policy, evidence chunks and
grounding remain with their owning services. Source Router and Evidence Search
(used by assertion validation) can each select Exa or Tavily independently.

Both consumers use the same provider-neutral local rate limiter. Each process
spaces the start of external search/extraction attempts by
`1 / RATE_LIMITING_PER_SECOND`; the initial setting is enabled at 0.8 calls/s
(1.25 s minimum spacing) with a 30 s total wait budget per provider operation.
Search retries acquire another turn. HTTP 429 responses apply a local shared
cooldown, honoring `Retry-After` when valid or using bounded exponential
backoff with jitter otherwise. The limiter does not hold its coordination lock
while HTTP is in flight and does not accumulate permits while idle.
Disabling spacing does not suppress provider-mandated 429 cooldowns.

The current Kubernetes deployments run one Uvicorn worker per pod. The
limiter is process-local, so its effective scope is one pod in these
deployments. Replicas multiply aggregate throughput; rolling updates can
temporarily add pods, and restart resets limiter state. Pods may therefore
start calls simultaneously, and these limits do not guarantee compliance with
a provider-wide account quota.

Provider selection remains independent per service through `SEARCH_PROVIDER`.
The selected adapter reads its credential from the provider-neutral
`API_KEY_PROVIDER` key in that service's existing Secret. The key's value must
belong to the provider selected for that service; use separate Secret values
where services use different providers or accounts. This keeps the credential
contract unchanged as additional provider adapters are added. The services
can use any of the four Exa/Tavily combinations, without coupling their
provider choice. No automatic provider fallback is performed.
Evidence Search cache keys include the backend configuration; Source Router
routes already record and validate their discovery provider/configuration.
During a provider-change rollout, old and new Source Router pods can alternate
writes to the same route key; complete a controlled cutover before relying on
a stable route cache.

Provider-neutral `primary` and `fallback` profiles select modes within the
same provider. The Router ConfigMap selects Exa `lite`/`auto`. Tavily uses
`advanced` by default; `TAVILY_FALLBACK_DEPTH` can configure an alternate depth.
The adapter exposes no alternate mode when fallback is absent or matches the
primary mode. Source Router can still recover with a revised query in the
primary mode after discovering candidates. See [Router fallback and
recovery](apis/source-router.md#fallback-and-recovery) for triggers, profile
reuse, stale routes and COLD behavior.

Provider features are not identical: the Tavily adapter cannot prove live freshness for URL
extraction. Direct HTTP document acquisition still applies independently of
provider selection. Do not switch a deployment that requires provider-proven
live extraction to Tavily without first validating the effective acquisition
policy.

The dependency direction is one-way: common packages do not import service
modules.

## Process-local search response cache

Common Search caches normalized successful search responses before consumer-specific processing. Exa, Tavily and registered providers use the same engine. Cache hits bypass provider rate limiting and HTTP execution. Identical concurrent misses share one operation within an event loop; stored responses are process-wide. Every caller receives an independent copy. A cancelled waiter leaves the operation available to other waiters; cancellation of the last waiter cancels the shared operation.

| Setting | Default | Constraint |
| --- | --- | --- |
| `SEARCH_CACHE_ENABLED` | `true` | Boolean |
| `SEARCH_CACHE_TTL_SECONDS` | `3600` | Positive, at most `86400` seconds |
| `SEARCH_CACHE_EMPTY_TTL_SECONDS` | `60` | Nonnegative, at most result TTL; zero disables empty-result storage |
| `SEARCH_CACHE_MAX_BYTES` | `67108864` | Positive storage budget per process |
| `SEARCH_CACHE_MAX_ENTRIES` | `4096` | Positive entry limit |

Expiry uses a monotonic clock from successful completion and is fixed. Reading an entry does not extend its lifetime. Expired entries are removed on cache access or statistics inspection and are never served. The budget counts serialized response bytes, key storage and an allowance for entry overhead; it is not a process RSS limit. LRU eviction and the entry limit bound stored responses. Oversized or non-JSON responses remain usable and are not stored. Exceptions, including 429 and timeout failures, are not cached.

Keys include provider identity, operation, effective result limits, complete search request, backend endpoint/options and credential scope. Credentials and raw queries are not included in cache logs or exposed keys. Provider replacement, configuration changes and credential rotation produce a different identity. Settings changes clear stored entries on the next enabled access. No cross-process or cross-service reuse is provided; restart loses cache state.

`search_cache_scope(enabled=False)` bypasses reads, writes and in-flight sharing. Source Router uses it for forced refresh and Evidence Search for authorized COLD requests, preserving existing evaluation authorization. A nested enabled scope cannot override an outer bypass. Extraction operations continue through their existing document/extraction policies and do not use this search-response cache.

Responses expose `provider_cache.status` as HIT, MISS, SHARED or BYPASS with scope `local_process`. Common Search logs these outcomes without request contents. `search_response_cache.stats()` exposes hit, miss, sharing, expiry, eviction, storage and bypass counters plus current storage/entry/in-flight counts. Evidence Search retains cache provenance in request traces and excludes hits/shared deliveries from its provider-call count. Logical delivery lineage remains recorded separately from whether an HTTP operation was necessary.

Both service base ConfigMaps explicitly set the defaults above. Replicas and workers maintain separate budgets and cache contents. Existing route, evidence-response and document caches retain their own expiry policies. The 24-hour bound applies to this Common Search response cache, not those higher-level caches. Local tests use fake clocks and simulated HTTP responses; real provider cost and latency savings require separate operational measurement.
