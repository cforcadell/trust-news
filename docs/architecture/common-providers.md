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

Provider features are not identical: Tavily has no alternate search-depth
fallback profile, and its adapter cannot prove live freshness for URL
extraction. Direct HTTP document acquisition still applies independently of
provider selection. Do not switch a deployment that requires provider-proven
live extraction to Tavily without first validating the effective acquisition
policy.

The dependency direction is one-way: common packages do not import service
modules.
