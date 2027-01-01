<a id="bitácora-de-assermetry--siguiente-ciclo"></a>
# Assermetry Work Log — Next Cycle

## 2026-12-27 — Local search-provider rate limiting

- Added a shared per-process limiter for Common Search operations and retries. The configured start rate is 0.8 calls/s (1.25 s spacing) with a 30 s operation wait budget; 429 responses honor `Retry-After` or apply local jittered backoff. Rate-limit failures remain explicit technical errors.
- Kubernetes defaults now select Tavily for Source Router and Exa for Evidence Search. Each existing Secret supplies its selected provider's credential through the shared `API_KEY_PROVIDER` key; the key value is provider-specific, not its name. No secret values were changed. Both deployments run one Uvicorn worker per pod, so replicas and rolling updates multiply effective aggregate throughput.
- Updated Common Search, service and Kubernetes operations documentation. The focused suites passed: 170 tests across Common Search, Source Router and Evidence Search; Kustomize validation passed for local and prod overlays.
- KIND nodes are available, but the cluster has no Source Router/Evidence Search deployments, ConfigMaps or required Secrets. E2E deployment was not run because its prerequisites (especially provider credentials and S03/local service setup) are absent. No cluster resources were changed.
- No production deployment, commit or push was performed.

## 2026-12-26 — Validator type and evidence strategy icons

- Added shared validator identity icons beside names in validation details, the validator catalog and its detail view. The type icon covers each known validator type. Source-based validation adds a distinct icon for official-only search, official-first search or preselected domains.
- The validation view resolves the strategy recorded for that execution through its existing evidence policy helper. The catalog reads the configured strategy. Each icon has an ES/EN accessible label and tooltip.
- Local checks covered the three source policies, other validator types, unknown types, JavaScript syntax, all 14 frontend unit files and the offline E2E configuration. A synthetic mobile Chrome rendering checked icon legibility in dark mode. No live order or deployment was used.

## 2026-12-26 — Graded assertion consensus

- Implemented an additive order-read assessment for LIGHT and BLOCKCHAIN. Summary and Workbench share the five category keys. The detail uses frozen assigned weights, distinguishes abstentions from missing votes, and marks individual assessments, limited coverage and order phase.
- The API derives the assessment in memory. Persisted verdicts, weight configuration and publication workflows retain their existing contracts. Historical records without a reliable denominator show unavailable percentages.
- Backend regression covered scoring, order deadlines, document shape and validator cache safety. All 106 tests passed with three dependency deprecation warnings. All 14 frontend unit files passed. The two E2E campaign configurations validated offline.
- Synthetic Chrome checks compared Summary and Workbench/Consensus across ES/EN, light/dark and 1280/390 CSS pixels. All 16 combinations passed, including category filters and horizontal overflow checks. Two pre-change desktop captures provide a baseline. [Visual evidence](docs/tests/consensus-assessment) and [test procedure](tests/frontend/e2e/README.md#graded-consensus-checks).
- Acceptance evidence is local. Deployed OIDC journeys and operational release acceptance remain open.

<a id="2026-12-24--cierre-documental-de-v0014"></a>
## 2026-12-24 — v0.0.14 Documentation Closure

- Verified base: `postTFM`, HEAD `563f64fec4f4c1849c094dc3c697e2e42243fac8`; 16 commits since the local `v0.0.13d` tag. Initial changes in `docs/version.md` and `working.md` were preserved in the version archives.
- Scope, decisions, and evidence are consolidated in [the v0.0.14 sheet](docs/releases/v0.0.14.md) and [the archived work log](docs/history/working-v0.0.14.md). Historical results were not rerun or attributed to a deployed merge SHA.
- README repositioned as an Evidence-Based Verification Engine; the cross-cutting audit is in [the documentation report](docs/releases/v0.0.14-documentation-audit.md). Validation and its limits are recorded there.
- `docs/version.md` is prepared for v0.0.15 without inventing development or tests. Pending work is in the [backlog](docs/backlog.md), [issues](docs/issues.md), and [roadmap](docs/next_releases.md).
- Final validation: 102 Markdown files, 785 local links/anchors; one pre-existing reference to the missing frontend skill. External links: 30/41 accessible, 11 unverifiable. Prod policy and viewer contract: 18 passed; diff --check passed. Documentation assessment: conditional GO, without Hetzner operational acceptance.
- Documentation only: no functional or configuration changes, orders, inference, external campaigns, commit, push, merge, tag, publication, or deployment.

<a id="seguimiento-activo"></a>
## Active Follow-up

1. Review the documentation closure and separately authorize commit/publication when appropriate. Any new documentation SHA requires updating the candidate identification.
2. For v0.0.14, reconcile the S03 generation/validator audiences in Hetzner using fresh tokens, preflight, rollback, and deployment of the exact candidate according to the [procedure](docs/deploy/gitlab-github-release-workflow.md).
3. Accept OFF/WARM, functional contracts, errors/closure, GUI/OIDC/permissions, v3 consensus, and historical compatibility on that candidate. Record environment, SHA/images, and scenarios without substituting kind evidence.
4. Keep commercial/beta access authorization separate from development work and optional resilience improvements; do not reintroduce SQLite journals, their PVCs, or a discarded individual deadline.

## 2026-12-27 — Source Router jurisdiction and eligibility recovery

Owner authorized implementation and inclusion in v0.0.14. Work proceeds through the existing execution engines.

1. Completed locally — shared jurisdiction normalization, prompt consistency and ISO validation.
2. Completed locally — hierarchical eligibility and a single decision/rejection implementation.
3. Completed locally — structured diagnosis, cache policy compatibility and targeted recovery.
4. Completed locally — regression tests and documentation of evidence and remaining limits.

The wider design includes contextual UNKNOWN resolution, partial classification recovery and a versioned municipal catalogue. Ambiguous geography must remain unresolved. No live provider campaign or deployment is included in local acceptance.

### Progress 1 — Shared territorial contract implemented

- Added `common.jurisdiction` and reused it in the strict shared model and classifier. Validates ISO countries/subdivisions and parent consistency, normalizes unambiguous ISO suffixes and redundant fields, and rejects URLs/ambiguous codes. Pinned the existing Router dependency `pycountry==24.6.1` consistently in Python service requirements because the common model is shared across services.
- Corrected the contradictory LOCAL/REGION generation prompt. UNKNOWN can resolve from exactly one explicit COUNTRY/REGION location with confidence >= 0.9. This threshold is an implementation decision requiring benchmark calibration. Inferred entities and ambiguous/multiple locations do not establish territorial competence.

### Progress 2 — Eligibility and diagnostics implemented

- Selection and rejection traces now share one predicate engine. Municipal coverage requires the same local identifier, with broader competent national/regional coverage retained.
- Added structured unresolved-jurisdiction, rejection-count and recovery fields. Rejection counts are occurrences and can overlap per domain.
- Added an eligibility policy version to route/profile persistence. Legacy routes and fallback profiles are excluded. New profile classifications replace territorial coverage instead of accumulating historic jurisdictions.
- Bounded discovery recovery uses rejection reasons and the existing evidence taxonomy. It classifies new domains only and retains the existing outer request timeout and classifier attempt limits.
- Added regression cases for ISO normalization, invalid/cross-country regions, municipal isolation and conservative UNKNOWN recovery. Verification in progress.

### Progress 3 — Local verification completed

- The combined protocol-v2, validator orchestration and Source Router suites passed 103 tests with two existing dependency warnings. Command: `PYTHONPATH=api:tests .venv/bin/python -m pytest tests/api/test_protocol_v2_models.py tests/api/test_validator_source_orchestration.py tests/api/test_source_router.py -q --disable-warnings --maxfail=1`.
- Sandbox execution blocked in the HTTP TestClient. The same suites passed outside the sandbox. Intermediate failures exposed enum normalization and empty-discovery fallback regressions, both corrected and included in the successful regression run.
- Initial stages 1–3 above are implemented. The broader design remains partially complete. Pending items include a verified international municipal catalogue and alias resolution, institution-based UNKNOWN inference, recovery within a partially malformed single-domain classification, richer per-coverage provenance, and benchmark/calibration with actual providers. Existing valid domains continue to survive failures of other domains.
- Proposed benchmark acceptance remains >=90% fewer format errors, >=60% fewer avoidable empty routes, zero incompatible sources in negative controls, <=15% additional mean cost and <=20% additional P95 latency. These are unverified targets and require a baseline. No runtime benefit is claimed from unit tests.
- LIGHT/BLOCKCHAIN deployment acceptance, real provider campaigns and operational release acceptance remain pending. No commit, push or deployment performed.

### Progress 4 — Adjacent-service regression and final checks

- Generate Assertions and Evidence Search suites passed 109 tests with two dependency warnings. Combined local coverage is 212 passing tests across five suites. Final shared-prompt integration was rechecked with the original 103 tests.
- `git diff --check` passed. The wider design remains partially complete as itemized above. The implementation and evidence are included as a post-closure v0.0.14 follow-up, outside its historic candidate SHA.

## 2026-12-27 — Territorial exploration, source/data relationship and document retention

Owner authorized implementation of three reusable engines. Existing changes are preserved.

1. Completed locally — allow compatible subdivisions while preserving document coverage.
2. Completed locally — route-specific producer relationship supported by discovered documents and explicit source entities.
3. Completed locally — bounded multi-document retention and reuse by Evidence Search's existing retrieval engine.
4. Completed locally — contract/regression tests and release documentation. No live campaign, commit, push or deployment.

### Progress 1 — Territorial exploration implemented

- Broad COUNTRY and GLOBAL requests now explore compatible narrower coverage. REGION can explore its own local subdivisions; different municipalities and unrelated countries remain excluded for narrower requests.
- Added route-specific FULL/PARTIAL/UNKNOWN territorial coverage, propagated through Evidence Search into the shared validation prompt. FULL describes territorial coverage only. It does not certify documentary support. Request jurisdiction is retained.

### Progress 2 — Source/data relationship implemented

- Added shared PRODUCER/DISTRIBUTOR/SECONDARY/UNKNOWN metadata. A producer exception requires an explicit SOURCE entity, discovered supporting URLs, an exact topic/evidence match and a known institutional type. It applies to research, statistics, disclosures, statements and primary documents, without upgrading institutional authority or relaxing legal/electoral evidence requirements.
- Producer metadata is route-specific and is absent from reusable domain profiles. Claim text and cited source entities participate in route identity. Verified producer candidates receive ranking priority. Evidence Search retains article-origin independence separately; discovery metadata alone never establishes a factual verdict.

### Progress 3 — Multi-document discovery and retrieval implemented

- Retain up to five normalized distinct HTTP(S) documents per domain, bounded titles/snippets and exact-domain association. Later contextual queries take priority over earlier generic pages. Supporting relationship URLs must be among discovered documents.
- Persist documents with route candidates and forward them through the shared PreferredSource contract. Evidence Search consumes them using existing fetch, SSRF, extraction, deduplication and citation checks. Hints receive at most half the candidate budget, diversified by domain, leaving space for new search results.
- Eligibility policy version 2 excludes routes and fallback profiles built with the previous policy. Existing records are retained. Updated strict consumers must be deployed before enabling new Router payloads.
- The first regression run passed 207 tests. Additional citation/generation regression then passed 239 tests with two dependency warnings. Final tracing and isolation checks are being verified.

### Progress 4 — Final local acceptance

- Six suites passed 242 tests with two dependency deprecation warnings: Source Router, validator source orchestration, Evidence Search, protocol-v2, Generate Assertions and evidence grounding. Executed outside the sandbox to avoid its known HTTP TestClient blockage.
- Final checks include country/global exploration with partial coverage, municipal isolation, cited-producer eligibility, invented/cross-domain URL rejection, relationship separation between routes, contextual multi-document retention, route handoff, extraction of retained documents despite empty fresh search, and producer attribution limited to the supporting URL.
- `git diff --check` passed. No order ID, named institution, city or domain was introduced as a production exception. The five-document and half-budget limits are initial engineering choices. Model classification, municipal catalogue depth and document relevance remain limitations requiring a provider benchmark.
- All three authorized implementation steps are complete locally. No live campaign, deployment, commit or push was performed. Existing pending changes were retained.

## 2026-12-27 — Common Search process-local response cache

Owner authorized implementation. Existing pending changes are retained.

1. Completed locally — bounded TTL/LRU response cache and identical in-flight search sharing.
2. Completed locally — provider-neutral keys, isolated response copies and COLD bypass through existing consumers.
3. Completed locally — expiry, memory, cancellation, provider and integration regression tests.
4. Completed locally — operational configuration and v0.0.14 follow-up documentation. No deployment or live inference campaign.

### Progress 1 — Memory cache implemented

- Common Search stores normalized successful search responses in a process-local bounded TTL/LRU engine. Default result TTL 3,600 s, empty TTL 60 s, maximum TTL 86,400 s, storage budget 64 MiB and 4,096 entries. Expiry is fixed from successful completion, uses monotonic time and is checked before reuse. No provider-specific implementation was added.
- Keys include the effective request/provider settings and credential scope. Hits return isolated copies. Errors and oversized/non-serializable responses are not stored. Statistics cover hits, misses, sharing, expiry, eviction, bypass and current storage.

### Progress 2 — Concurrency, COLD and configuration integrated

- Identical concurrent misses share one operation per event loop. Individual cancellation preserves remaining waiters; last-waiter cancellation stops the shared request. Completed responses can be reused across event loops within the process.
- Source Router forced refresh and Evidence Search authorized COLD requests bypass reads/writes/sharing using the shared context policy. Extraction is outside this search-response cache. Existing route/document/evidence TTLs remain independent.
- Cache statuses are retained in request traces. Evidence Search excludes response hits/shared deliveries from provider-call counts. Both service base ConfigMaps explicitly carry the cache settings. No runtime resources were changed.

### Progress 3 — Regression verified

- 297 tests passed with two dependency deprecation warnings across nine suites, including new fake-clock expiry, max-24-hour validation, LRU/byte limits, independent copies, failure recovery, cancellation, credential/config/provider identity, Exa/Tavily simulated HTTP reuse and COLD integration tests.
- The first regression attempt exposed an existing test that compared a literal import statement. It now verifies imported symbols through the Python AST, preserving the shared-layer contract across harmless import reordering.
- Operational savings are unmeasured. The byte limit is bounded cache storage with overhead allowance, not a process RSS limit. Expired entries are removed lazily and cannot be served. No live order, inference campaign, deployment, commit or push.

### Progress 4 — Configuration and documentation verified

- Source Router and Evidence Search local/prod overlays all render successfully with `kubectl kustomize --load-restrictor LoadRestrictionsNone`. Their existing shared S03 patch paths require that option; default Kustomize load restrictions rejected the initial render attempt. Output was discarded without exposing generated configuration.
- Common provider documentation records settings, TTL behavior, scope, concurrency/cancellation, COLD bypass, counters and extraction exclusion. v0.0.14 records this post-closure implementation and the 297-test evidence.
- `git diff --check` passed. All authorized cache steps are complete locally. The cache's hard 24-hour validity ceiling does not change higher-level route/evidence/document cache lifetimes. No resources were applied and no live provider call, commit or push was made.

## 2026-12-27 — Router classification latency corrections

Owner authorized corrections after read-only diagnosis of two slow orders. All changes use existing engines; existing pending changes are preserved.

1. Completed locally — isolate invalid optional relationships from institutional classification.
2. Completed locally — slim LLM decision schema and reconstruct delivery documents on the server.
3. Completed locally — reuse compatible failed-domain profiles before recovery discovery, preserving COLD and verification age.
4. Completed locally — regression tests, deterministic size comparison and documentation. No live order, inference campaign, commit, push or deployment.

### Progress 1 — Optional relationship isolation implemented

- SourceRelationshipMetadata is shared by the LLM decision schema and delivery metadata. Invalid/missing producer identity, malformed optional fields or undiscovered relationship URLs remove the entire optional relationship and its eligibility exception. Institutional classification remains validated independently.
- Relation removal is reported as structured relationship warnings and logged without treating it as a failed domain or triggering an LLM retry. Base taxonomy/jurisdiction errors remain subject to the existing selective retry.
- Negative tests preserve exclusion of private sources that lose the producer exception. Valid named producers retain existing document-backed behavior.

### Progress 2 — Compact LLM decisions implemented

- ClassificationDecision shares the institutional field/validator engine but excludes documents, territorial coverage and provider scores from the response schema. SourceClassification remains the complete server delivery contract.
- The server reconstructs delivery documents from retained discovery hints and computes routing coverage/scores. Legacy echoed runtime fields are ignored in model replies. Input candidates contain domain and documents once, excluding repeated primary snippets and opaque provider metadata. Selective retries reuse the same bounded input representation.

### Progress 3 — Profiles checked before recovery discovery

- Existing recent-compatible-profile checks now run for failed domains before deciding on recovery discovery. Usable profiles suppress that extra search/classification round. New failed domains from a recovery tier are checked separately without overwriting earlier trace decisions.
- Reused profiles retain their verification age, receive current discovered document hints, and do not inherit producer relationships. COLD bypasses profile recovery. Fresh explicit rejections do not become fallback candidates.
- Four affected suites passed 223 tests with two dependency warnings, including ten new regression cases. Final adjacent-service/cache checks and deterministic size evidence are pending.

### Progress 4 — Final local verification

- Nine suites passed 307 tests with two dependency deprecation warnings: Common Search/cache/rate limiter, Source Router, Evidence Search, validator orchestration, protocol-v2, generation and grounding. Earlier regression runs passed 213 tests and then 223 tests after the ten new cases were added. The producer negative controls now assert relation removal and ordinary ineligibility instead of expecting whole-domain rejection.
- Deterministic synthetic serialization comparison, eight domains with five 2,000-character document snippets each: expanded output 87,041 bytes, compact output 3,089 bytes; expanded input 100,777 bytes, compact input 83,753 bytes. Delivery/decision schemas are 4,727/4,077 bytes. Temporary evidence is `/tmp/source-router-classification-size.json`. These are shape comparisons, not measured provider usage or latency.
- Source Router API documentation and the v0.0.14 follow-up record the corrected contracts and recovery ordering. `git diff --check` passed. No live order, inference campaign, deployment, commit or push was performed. Previous changes remain intact.


## LOCAL validator fallback — 2026-12-31

### Step 1 — Contracts and implementation plan

- Owner approved implementation of the proposed design. Initial working tree was clean.
- Reuse validator evidence orchestration and existing external strategies. Default FALLBACK_BEHAVIOUR is EXT_ONLY_OFFICIAL, with EXT_OFFICIAL_FIRST and DISABLED supported.
- Trigger once on no eligible routed sources or no citable LOCAL evidence. Technical failures retain existing error handling.
- Resolve fallback weight per assertion from order-frozen weights in News Handler and use it in assessment projections. Preserve assignment snapshots and historical records.
- Pending: implementation, focused local tests, documentation and final checks.

### Step 2 — Retrieval and frozen weights implemented

- Added validated environment configuration and registration metadata. LOCAL routing invokes the existing Evidence Search policies, clears routed restrictions for fallback and replaces the final evidence bundle. Missing sources and missing citable contexts trigger one fallback. Technical errors retain existing handling.
- Both retrieval attempts share the original Evidence Search retry budget. Startup validates the variable before starting consumers. Effective search policy is persisted in LIGHT, BLOCKCHAIN/IPFS and completion payloads.
- Assignment snapshots now include the fallback policy. News Handler resolves external fallback weight from frozen order weights and validates the transition against that snapshot. Stored per-assertion weights take precedence in assessment projections when fallback was applied. Historical snapshots without the policy remain unchanged.
- Explicit default added to LOCAL worker overlays for local and production. API documentation describes operation, rollout prerequisite and compact trace limitations.
- First test invocation needed PYTHONPATH=api:tests. The initial corrected run found an expected extra fallback call in an existing header test, which was updated to check all three calls. Focused run then passed 109 tests with two dependency warnings.
- Pending: final regression after successful-fallback and technical-error cases, diff checks and final report. No deployment or live inference has run.

### Step 3 — Verification complete

- Final focused regression passed 151 tests with two dependency deprecation warnings. Command: `PYTHONPATH=api:tests .venv/bin/python -m pytest tests/api/test_validator_source_orchestration.py tests/api/test_validation_scoring.py tests/api/test_order_validation_deadline.py tests/api/test_evaluation_policy.py tests/api/test_protocol_v2_models.py -q --disable-warnings`.
- Coverage includes default/invalid/disabled configuration, both fallback strategies, empty route, empty and non-citable LOCAL retrieval, successful final evidence delivery, technical-error isolation, evaluation headers across all calls and frozen per-assertion weights with customized values.
- `git diff --check` passed. Implementation and API documentation are complete for local validation. No commit, push, deployment, paid inference or live order was performed.
- Operational acceptance remains pending after deployment. Existing assignment snapshots without the fallback policy keep their historical weight. Pending validators use the assigned LOCAL weight until the effective strategy arrives. Detailed provider observations from a replaced first search are summarized rather than retained in full; final response observations remain available through the existing evaluation projection.
