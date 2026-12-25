<a id="incidencias-y-estado-del-repositorio"></a>
# Incidences and status of the repository

**Historical inventory with reconciliation of the documentary closure to 24-12-2026.** The descriptions and results dated are preserved; the next delta prevails as current follow-up.

- v0.0.14 consolidates GUI UX 2.x and v3 consensus for new orders, with historical semantics v2 preserved. The old sections that describe v2 are evidence of that policy, not the current default value.
- ISSUE-009/010/020 remains open: there are workbench, editable assertions, individual evidence and local tests, but there are still mandatory review, reusable export and real acceptance. They continue in v0.0.15; they are not closed because there is code.
- ISSUE-007/008/019 have new v3 implementation and recorded tests / kind control; lack of tie matrix, errors, pending work and historical compatibility in the Hetzner candidate. They are not declared to be operatively resolved.
- ISSUE-025/027: units and budgets, typed errors, Kafka recovery and added closure incorporated; kind control of 22-12 is coated evidence, not reproduction of the entire original failure matrix. They remain to be specifically accepted.
- ISSUE-017: FULL generation / validation, export and hydration accredited to an kind control; the 20-document campaign is not accredited. Future evaluation includes utility and sufficiency of evidence, substantiation, research time and additional searches; there is no proven superiority.
- S03 audiences, which are operationally corrected in kind: conciliation with new tokens in Hetzner still pending. F01-C and FULL / COLD are development; prod conserves OFF / WARM.

[scope and evidence v0.0.14](releases/v0.0.14.md) · [Backlog per milestone](backlog.md).

**Photo prior:** inventory revised to 13-12 and update GUI to 19-12. "Included" means code implementation, not Hetzner acceptance. [v0.0.13d](releases.md#v0013d--integraciones-oauth-y-cuotas-idempotentes) is marked with a scope-cut; the blocks are still in [backlog.md](backlog.md). Historical SMART and DIRECT campaigns used `da356fdf` with dirty tree and do not credit the current code. The two-stage generation is still not implemented.

## Management

States: **Open → In progress → Pending validation → Solved**.**Mitigated**retains the cause; a failed validation reopens the incidence.**Discarded** requires justification. Each change records commit, case, environment and evidence; no credentials or personal data are saved.

Gravity: **P0**Critical/loss commitment of data/unavailability;**P1**Safety, flow or incorrect essential result;**P2**Degradation with alternative;**P3** Cosmetics. Work order and blocking are decided separately. 005–008 move from historical P0 to P1 by functional impact: continuing blocking the cloud of 13, except for validating 008. Its urgency is not reduced.

| ID | Severity | Alcance de v0.0.13 | Current and subsequent state |
| --- | --- | --- | --- |
| 001 | P1 | Yes: safe refreshment and fusion of validators events | Concurrent test and 3×3 pending in Kind / Hetzner |
| 002 | — | Historically resolved | Solved from 2026-08-19 |
| 003–004 | P1 | No: CA K3s and SSH hardening in CI | Checkout implementation: CA / TLS and `known_hosts` name set; preflight and effective SHA acceptance pending |
| 005–006 | P1 | Yes: UTC / ISO dates and terminal presentation | LIGHT / BLOCKCHAIN browser matrix pending work |
| 007–008 | P1 | Yes: consensus -v2 and exclusion of vote errors | Matrix tie, timeout and rery in destination |
| 009–010 | P1 | No: mandatory human review and reusable report | Progress GUI: editable assertions, Summary and evidence by assertion; no mandatory review, reusable export and real acceptance. Open; v0.0.15 tracking |
| 011–012 | P1 | Yes: isolation by owner and validation JWT | Pending evidence with two negative identities and tokens |
| 013–014 | P1 | Yes: canonical citations and partial order summary | Full-length route and browser test in destination |
| 015–016 | P1 | Yes: Router Source and Strict Local regression | pending work external providers, deployment and browser |
| 017 | P1 | Yes: runner, corpus, viewer and traces | Open: SMART 19/22 and DIRECT 12/22 e2e strict; gold not approved |
| 018–019 | P1 | Yes: locally corrected healthy links and counters / polling | Log to browser and matrix of arrivals / duplicates / errors |
| 020 | P2 | Partial: strict detection of overflow | Local synthetic corrections and tests to 320/390 px and ES / IN; physical mobile pending, screen reader and real environment. Open; v0.0.15 tracking |
| 021 | P1 | Partial: origin, metadata, official filter and acquisition engine | Open: inaccessible primary, copies and documentary policy |
| 022 | P2 | Yes: taxonomy and route-v2 | Realineation and cache metrics in Hetzner |
| 023 | P1 | Yes: BLOCKCHAIN v2 record by CID | Test pending in destination |
| 024 | P1 | No: local credential withdrawal | Open; pre-shared or destination remediation |
| 025 | P1 | Partial: Traces and management of timeout | Open: Induced failure and stable repetition |
| 026 | P1 | Yes: measurable DIRECT engine; recovery correction not included | Open: 88/139 Useful and Primary downloads inaccessible |
| 027 | P1 | Partial: polling and diagnosis | Open: an DIRECT order was left DOCUMENT_CREATED after the screening timeout |

**The inclusion in a release does not close an incidence.** P1 are evaluated according to its gate and scope: not all quality improvement and a development pending block the release of software. The applicable prod acceptance is in the reference sheet v0.0.14 and the autonomous admission rates in backlog. The operational acceptance of 003/004 is still pending. The review and the mode of extraction should be identified in the pods. A short campaign after each correction and the complete subsequent batch must keep manifest, orders and traces. The SMART / DIRECT comparison does not isolate the acquisition: they also changed temperature and configuration version.

<a id="incidencias-previas-revisadas"></a>
## Previous, revised incidents

### ISSUE-001 - Initialization race in the LIGHT validator cache

- **Historical finding:** a startup selected only one of three validators; a manual refresh later recovered nine validations for three assertions. `load_validators_cache_from_chain` could replace a valid cache with an empty response and a late refresh could overwrite a concurrent validator event.
- **Locally implemented (2026-10-06):** refresh now fetches before mutation, rejects empty or unusable snapshots, preserves the last valid cache after HTTP/schema failures, and commits a non-empty snapshot atomically. Event updates use the same lock and copy-on-write cache, initialize the cache even while news-chain is degraded, and remain authoritative until a newer chain timestamp catches up. Event-only validators missing from a stale snapshot are retained; internal cache provenance is not exposed by the UI endpoint.
- **Local evidence:** six focused tests cover empty, failed and malformed refreshes, atomic replacement, an event arriving during an in-flight stale refresh, an event absent from the returned snapshot, degraded initialization and preservation of the three LIGHT validators. The related orchestration/scoring selection passes 76 tests; the clean global regression passes 284 API and 42 frontend tests.
- **Pending closure:** deploy the same revision and prove a concurrent restart plus config events and a 3 assertions × 3 validators LIGHT run without manual refresh in Kind and Hetzner.

<a id="issue-002---secret-oidc-no-vacio-como-valor-por-defecto-en-tests"></a>
### ISSUE-002 - Secret OIDC does not empty as default value in tests

- **Resolved:** deleted default value; operator confirmed that it was not
productive secrecy. No productive rotation is required for this finding.
- **Follow-up:** check by secure means if the historical test card
remains active; the fixture must still fail soon if configuration is missing (016).

### ISSUE-003 - IC does not authenticate the K3s API with its CA

- **Implemented in the checkout:** `.gitlab-ci.yml` delivery `K3S_CA_B64` to `scripts/ci/prepare-kube-access.sh`, which sets CA in kubeconfig, eliminates `insecure-skip-tls-verify` and checks the resulting configuration.
- **Apt to accept:** shows in the preflight of the candidate SHA the rejection of CA or name TLS wrong before actions on the cluster and to match it with the deployment. The P0 / S01 target advanced is stored in [the historical sheet reference](releases/v0.0.13b.md).

### ISSUE-004 - CI does not set the server SSH key

- **Implemented in the checkout:** CI requires `HETZNER_SSH_KNOWN_HOSTS_B64`; `prepare-kube-access.sh` verifies the host input and uses `StrictHostKeyChecking=yes` with the file provided.
- **Apt for acceptance:** to check the key with a verified print outside the SSH channel, to demonstrate failure with missing or changed key and to document the rotation in the preflight of the candidate SHA.

### ISSUE-005 - Dates, time zones and time states inconsistent with the results GUI

- **Locally implemented (2026-10-06):** new orders and events use zoned ISO 8601 in UTC at the API boundary; the GUI has a single strict parser and rejects ambiguous dates with slashes. Historical orders, events and validations were removed from the local `kind-trust-news` MongoDB by explicit product decision, so legacy date parsing is no longer supported.
- **Pending closure:** deploy the same revision and verify local ES/IN presentation, offsets and a daylight-saving transition in a real LIGHT and BLOCKCHAIN order. Decision messaging remains coordinated with 006.

### ISSUE-006 - provisional/final status mixed in process screen

- **Locally implemented (2026-10-06):** `renderOrderProcess` now derives one presentation from terminology, valid responses, errors, sufficiency and consensus. Terminal orders render a final result, including separate messages for errors, insufficient evidence, no consensus and no valid responses; they are never labeled provisional.
- **Pending closure:** browser validation of the terminal-state matrix in deployed LIGHT and BLOCKCHAIN flows.

### ISSUE-007 - Global verification and consensus calculation do not explain draws or decisions

- **Status:** locally resolved and validated (2026-09-07).
display and check with real LIGHT/BLOCKCHAIN paths in browser.
- **Cause:** `calculate_assertion_result` normalized the accumulated by number of
answers and selected with `max` between TRUE/FALSE/UNKNOWN. The tie was resolved in order of keys, UNKNOWN competed as factual statement and the GUI reused the scores as percentages without explaining the decision.
- **Historical policy (2026-09-07):** `consensus-v2`, centralized in
`api/common/utils/scoring.py`, with minimal decisive coverage `0.5` (required to be strictly superior) and `tie_epsilon=1e-9`. Distinguish `CONSENSUS`, `WEIGHTED_MAJORITY`, `NO_CONSENSUS`, `INSUFFICIENT_EVIDENCE` and `NO_VALID_RESPONSES`; UNKNOWN is abstaining and ERROR is excluded.
- **Contract:** adds `verdict`, `decision_status`, `reason_code`, gross weights,
decisive weight quota, coverage, abstention, margin, counting and policy version. `winner` and `scores` are preserved as legacy aliases: `winner` is null and void without factual decision and `scores` now represents gross weights, not probabilities or the previous average.
- **Reproducibility:** the new LIGHT and BLOCKCHAIN responses keep type,
Type weight, reputation, effective weight and `validator-weights-v1`. Previous records maintain the fallback to current cache/configuration and are identified by `legacy_dynamic_weight=true`; do not rewrite Blockchain or MongoDB.
- **GUI:** presents motive, decisive votes, abstentions, errors and weight
TRUE/FALSE/UNKNOWN in ES/IN. Percents are labeled as weight quota decisivo/completado. The documentary and state is conservative (`SUPPORTED`, `CONTRADICTED`, `MIXED`, `PARTIALLY_VERIFIED`, `INCONCLUSIVE`); FALSE+UNKNOWN is partial and not "Demented".
- **Exams:** 38 Python focused tests and Node consensus suites,
Status and evidence pass. Python regression: **181 PASS, 2 FAIL**; the known bugs of 015 and 016 remain exactly. JS syntax correct.
- **Pending for ISSUE-017:** calibration with evaluation corpus,
`min_winner_share` or other statistical thresholds, and `HUMAN=0.1` weight review. That value does not express automatic epistemological authority.

### ISSUE-008 - Timeout Validators treated as a valid result

- **Delivered advance:**backend, models and GUI distinguish `ERROR`; tests
The original diagnosis no longer describes the entire current code.
- **Pending:** induce real timeout in LIGHT/BLOCKCHAIN and validate message,
count, final status and absence of voto/evidencia; try individual retry without duplicates. The final presentation is coordinated with 006 and 019.

### ISSUE-009 - Extraction flow and unrevisable statement classification

- **Progress in the checkout:** `renderEditableAssertionsTable` allows to edit text and category, add and delete assertions; `publishWithAssertions` publishes the revised version. The interface also retains automatic publication. It does not require the review of each assertion, nor is there a comprehensive acceptance of the journey with real identity and services.
- **Close at v0.0.14:** human path text → extraction → revision → confirmation
→ validation; explicit automatic API. Test units, dates, denial, composite statements and context; do not confuse category with truthfulness.

### ISSUE-010 - Result does not present main evidence or reusable report

- **Progress on the checkout:** Summary shows the assertions and their results; Workbench presents sources, fragments, validations and consensus by assertion. There is no exportable and reusable report implemented or documentary acceptance with real services.
- **Close in v0.0.14:** original text, verdict, source, date, fragment and
Visible and exportable limitations. Differentiate Blockchain traceability from factual evidence; use "Check Content" consistently.

<a id="hallazgos-nuevos--2026-09-05"></a>
## New findings - 2026-09-05

### ISSUE-011 - Consultation of validations without effective isolation

- **Status:** resolved and deployed in Hetzner (2026-09-06).

- **Cause:** Gateway omitted identity in `/validators/cache/{hash}/validations`;
News Handler assumed `admin=True` and could return orders from others.
- **Implemented:** Gateway derives the owner of the token and encodes the
filters; News Handler requires identity and filters validations, texts, links and statistics. The `admin` parameter does not expand access, nor does `trust-admin`.
- **Local validation:**15 HTTP Gateway tests → News Handler with two
owners and simulated collections; include subpoenas by parameters, missing identity, empty scope and orphan orders.
- **Pending evidence:** repeat the deployed Gateway → News Handler flow with two real identities and preserve results for indirect links and exports. This internal endpoint relies on identity transmitted by Gateway and must remain internal. Organizations are single-user in the current model; do not infer isolation of routes not exercised.

### ISSUE-012 - JWT without audience validation or client presenter

- **Status:** resolved and deployed in Hetzner (2026-09-06).

- **Original cause:** `get_current_user` disabled `aud` validation and
did not require a list of `azp/client_id`. Source: `api/gateway/main.py`.
- **Implemented:** mandatory `TrustNewsGateway` audience and client list
Local verification: 6 helpers tests and 11 JWT probes signed correctly; the latter are not yet incorporated into the suite.
- **Target validation:** confirm Keycloak configuration and negative tokens for both client presenters in Hetzner. The reconciliation script also needs a portable `sh` check because local `sh -n` rejects its `<<<` syntax.
- **Close:** `TrustNewsGateway` audience, presenters allowed
  (`TrustNewsWeb` and `TrustNewsApi`) and negative token tests valid for
  another API / client. The organizations are single users; no
  additional model of organizational roles.

### ISSUE-013 - Verdicts without proven evidence and automatic attribution

- **Locally valid (2026-09-06):**RAG requires URL, fragment and membership
A documentary verdict TRUE/FALSE without support is degraded to UNKNOWN; invented, empty or foreign to the corpus is rejected. Retrieved evidence, `evidence_used` and `sources_declared` are distinguished.
- **Types:** memory and delegated search can emit a signal without sources,
identified respectively as `MODEL_KNOWLEDGE` and `PROVIDER_SEARCH_UNVERIFIED`; not presented as documentary evidence. RAG retains only proven evidence.
- **Evidence:** Grounding tests, contracts and UI; LIGHT order
`943346a6-1071-45f2-b97c-f10d746c150a` executed with three RAG validators and persistence of verificadas/rechazadas evidence in MongoDB.
- **Reinforcement implemented (2026-09-19, `d7b4308`):** the model reference
must include a unique, citationable, and server-created `context_id`. URL, title, text, hash and public chunk are reconstructed exclusively from that canonical context. Recovered ambiguos/no identifiers, non-citationable text and sources that are the original document are rejected; the supplier snippets are left as a diagnosis, never as an citation.
- **New local validation:**27 grounding and Evidence Search tests pass;
cover invented, ambiguous, non-quota context, injected URL/texto and original source. The cache incorporates `citation_contract=retrieved-context-id-v1` to prevent the reuse of incompatible responses.
- **Formal closure:**E of the three types and routes
Kafka/IPFS/MongoDB/navegador, especially BLOCKCHAIN and the target environment. Validate at-least-once replay, offsets, quota idempotence and ambiguous blockchain submission against real services. The semantic implication check between affirmation and quote is maintained as scope of ISSUE-017.
- **Limit discovered:** check that an appointment belongs to the corpus does not prove
Independency and quality of the source. Self-confirmation and documentary eligibility are separated in ISSUE-021 so as not to reopen the scope already implemented.

### ISSUE-014 - Summary breaks with missing weighted results

- **Locally solved (2026-10-06):** the count/function collision was removed and the fallback is covered for current partial orders without weighted results, including completed and error responses. Legacy order compatibility was removed from scope after the local historical dataset was deleted.
- **Evidence:** clean local regression passes 284 API tests and 42 frontend tests; deployed browser validation remains part of 005/006.

### ISSUE-015 - Local selection of sources without accredited regional relevance

- **Status:** locally resolved and validated; MongoDB was re-established in
`kind-trust-news`. Pending deployment and execution with external suppliers.
- **Deleted cause:** `LOCAL` used a massive static allowlist without
Proven regional relevance. Evidence Search mixed domain selection and recovery, and could manufacture placeholders without supplier.
- **Implyd:** internal microservice `source-router`; current discovery by
`common/search`, a batch classification by `common/llm`, rejection of invented domains, strict geographical eligibility, deterministic ranking and `source_routes_v2` FRESH/STALE/MISSING. memory Validators orchestrate `source-router → evidence-search(preferred_sources)` only for RAG+LOCAL.
- **Deleted:**Static profiles/seeds/generadores and collections
`evidence_domain_profiles`/`evidence_normalization_configs`. Bootstrap explicitly removes them. External RAG strategies are maintained as `EXT_OFFICIAL_FIRST` and `EXT_ONLY_OFFICIAL`; `NONE` is removed.
- **Validation:** unit tests cover regional, national and EU routes,
standard signature, FRESH cache, stale failback, rejection of invented domains and `router -> evidence-search` order. The script was applied and double-checked on local MongoDB. The E2E LIGHT of 2026-09-19 resolved four `FRESH` routes and restricted search to their domains before calling Evidence Search; all 12 validators ended and the order was left `VALIDATED`. It was not repeated in BLOCKCHAIN and the target environment.
- **Follow-up:** Italian route classified
`gazzettaufficiale.biz` as `OFFICIAL_GAZETTE/NATIONAL_PRIMARY` at `gazzettaufficiale.it` level. You must correct the profile or enter a denial of mirror before considering stable documentary eligibility.
- **Limit remaining:** PDF extraction and fine documentary classification is
they are dealt with in ISSUE-021; the stability of the signature is resolved in ISSUE-022.

### ISSUE-016 - Regression with false positives and incomplete diagnosis

- **Historical diagnosis:** the mobile E2E captured document and viewport widths without failing on overflow; early exits could omit HTTP/console failures; the API test requirements did not collect the whole local suite and lacked `hexbytes`, PyJWT and document-extraction dependencies.
- **Locally implemented (2026-10-06):** `tests/run-local-regression.sh` creates a disposable environment from pinned dependencies and runs the local API and frontend suites. The E2E runner now fails on horizontal overflow at 390 px for the result and home views, and finalizes HTTP/loading/console diagnostics on both success and early failure. Configuration still fails before creating an order when credentials are absent.
- **Local evidence:**dependency installation and `pip check` succeed from a clean environment; 284 API tests and 42 frontend tests passed on 2026-10-06 and were reproduced on 2026-10-15 against `b9003cf` plus the current working tree.**Pending closure:** run the strict browser regression against the same deployed revision in LIGHT and BLOCKCHAIN and retain identity/revision metadata and artifacts.

### ISSUE-017 - Representative evaluation of factual quality and adverse content

- **Release status (2026-11-01):**evaluation engine, published campaigns, viewer, offline analysis and traces are included in v0.0.13. SMART campaign 31-10 recorded 19/22 strict e2e units and 21/22 correct decisions, with 22 orders VALIDATED. DIRECT campaign of 01-11 recorded 12/22 and 16/22 respectively, plus a non-evaluable decision; there were 19 orders VALIDATED, two VALIDATED_WITH_ERRORS and one DOCUMENT_CREATED. The corpus has the same eleven hashes, but the observed temperature of generation changed from 0,0 to 0,1 and config_version from 30 to 0. Not to attribute exclusive causality to the mode of acquisition. Diverging categories and UNKNOWN or anti-gold decisions persist. Gold without independent approval:**ISSUE-017 remains open**.
- **Current state:** benchmark infrastructure now exists: the historical OpenRouter CLI records profiles, repeated LIGHT orders, SQLite history, cost/latency estimates and comparisons; shared evaluation runners provide full, gold-domain, gold-evidence and replay modes, versioned artifacts, campaign summaries, a local viewer and offline `--analyze` per validation. See [evaluation.md](tests/evaluation.md) and [llm-benchmark.md](tests/llm-benchmark.md). This is implementation progress, not factual-quality certification.
- **Corpus and campaign (2026-10-17):**the active corpus has 11 atomic cases, six `TRUE` and five `FALSE`, after removing the false population by provisional / definitive ambiguity. All six sources follow `CANDIDATE`. The published one-case repeat campaign generated eleven orders LIGHT and 33 validator records; ten orders remained `VALIDATED` and one `VALIDATED_WITH_ERRORS`. The report counts**9/11 units assertion × correct e2e repetition and 2/11 incorrect**, not 9/33. Two validators gave a verdict contrary to the gold, although the consensus of their orders was correct. One case has a disadjustment of the extraction category and another lost two validation times per timeout. The result is diagnosis, non-factual accreditation.
- **Comparison limited:** the 2026-10-16 18:08 UTC campaign recorded 12 orders and 39 validator records, with `CONSENSUS_ERROR`, `ROUTER_NO_SOURCE` and two executions without citable context; 17 does not show these incidents. The corpus, the review and the dirty tree changed, so there is no causal comparison or improvement rate attributable only to `c84bb6e`'s Source Router modification.
- **Coverage gap:** the candidate set has no independent human approval, `UNKNOWN`/abstention cases, adversarial content, PDFs or representative scale. Acceptance thresholds and the simple LLM-plus-web-search comparison are not fixed. Historical pre-gold resources are retained only for deliberate regression and cannot be merged into current acceptance metrics.
- **Observed evaluation:** the 2026-09-29 three-repetition official-statistics run saved 27 validator records and five upstream HTTP 429 failures. The recovered pipeline report marks 2/9 assertion/repetition units end-to-end correct under its strict technical/error criteria. It cannot establish product quality or routing correctness: the case has no reviewed acceptable domains or reference sources. The artifacts are local and Git-ignored until retained durably.
- **Close:** type and freeze the gold; set thresholds before an acceptance campaign; repeat the same hash and review with zero technical errors, compatible extraction and correct consensus; analyze separately the two wrong verdicts by means of frozen evidence and human semantic review. Add a `UNKNOWN` abstention batch and extend coverage without mixing it with the current metric. Keep manifest, orders, shapes, configuration and simple comparison with LLM + web search. The campaign is the main closing path, and `gold-evidence` / `gold-domains` are a point counterfactual to isolate causes.

### ISSUE-018 - Evidence links without validating the schema

- **Status:** resolved and deployed in Hetzner (2026-09-06).

- **Reproduced in isolated rendering:** `renderEvidenceLinks` conserves
`href="javascript:void(0)"`; `safeText` escapes HTML, but does not validate protocols. The model accepts fonts as free dictionaries. A payload has not been executed in the browser nor tested exploitation with the deployed CSP.
- **Close:** accept HTTP(S) only on server and client; inert text for URLs
invalid; tests with dangerous schemes and malformed links.
- **Impplemented (2026-09-06):** sanitation in evidence models and
Link validation in rendering. Malformed URLs do not invalidate the entire object; they are preserved in `url_text`/`source_url_text`, only to display escaped text. Absent or invalid hosts, invalid ports, dangerous schemas and ambiguous characters are rejected.
- **Local validation:** 38 URL/model Python tests and 15 rendering tests passed in the recorded run. The fix is recorded as deployed in Hetzner; preserve a browser check of invalid and valid links before marking target validation complete.

### ISSUE-019 - Total of contradictory validations during the process

- **Noted in Blockchain:** two statements, six pending and card
‘0/4’. `buildVerificationSummary` prioritizes partial requests over other counts. It can produce premature percentages or messages.
- **Close:** an authoritative source for expected / received / error / pending;
always total=received+pending, not exceeding 100 %. Prove partial arrival, duplicates and retrying in both modes.
- **Locally implemented (2026-09-19, `d7b4308`):** the summary prioritizes the
Complete validation requests, calculates pending as the maximum between the persistent field and the difference against the completed ones, and the polling tab retains the Process until you have a clean terminal render. The three status/polling Node tests pass. The closing matrix is missing: partial arrival, duplicates, retrying, induced error and both modes.

### ISSUE-020 - Mobile overflow and inconsistent interface language

- **Reproduced:** 847 px document with 390 px viewport in LIGHT and
BLOCKCHAIN; navigation occupies much of the screen and the warning comes out of the visible width. In Spanish, "valid", "errors" and "Publish News" appear.
- **Progress local of UX 2.x:** Chrome tests with synthetic data to 320 and 390 px did not detect page overflow in sampled views; ES / IN, navigation and focus were corrected. The previous historical observation does not in itself describe the current checkout. It does not replace physical mobile, screen reader or real perimeter.
- **Objective v0.0.14:** without horizontal page scroll at 390 px, compact navigation,
Content warnings and accessible result; ES/IN complete and consistent actions. Validate keyboard and focus, not just viewport size.

<a id="hallazgos-nuevos--2026-09-11"></a>
## New findings - 2026-09-11

### ISSUE-021 - A recovered source can self-confirm the news and circumvent documentary policy

- **Status of release (2026-11-01):** the engine DIRECT / PROVIDER / SMART, the provenance, the after-search filter and the diagnoses are included; the independent and semantic recovery is not closed. SMART produced 126 citable documents from the provider text with zero HTTP downloads. DIRECT measured 88/139 documents extracted and 115/222 HTTP 2xx responses; the latter include 27 202 responses without EUR-Lex text. The DIRECT traces also record 16 ACCESS_DENIED, five FETCH_FAILURE and three RATE_LIMITED. A citable source of the gold appeared in 49/66 SMART and 22/64 DIRECT validations. The identity of the subpoena does not show that it supports the statement. Solve the general acquisition of primary, copy and documentary rule before closing.
- **Status:** partially resolved. Reproduced in the LIGHT order
`355f6090-cec0-4ed3-a29a-46763fe66cc6`, first assertion.
- **Impact:** all three RAG validators issued TRUE using the
The quotation is literal and surpasses the ISSUE-013 grounding, but it is not independent corroboration.
- **Original causes:** the original URL is lost after importing the text; Source Router
allows media if they comply with jurisdiction; `EXT_ONLY_OFFICIAL` guides the provider but does not filter its response; the validator passes only domains to Evidence Search and loses metadata; the recoverer rejects PDF, so the primary localized IEA report did not provide usable context.
- **Close:** propagate source URL/domain; classify primary source,
secondary, copy and relationship to the document submitted; apply the policy after recovering results; keep metadata from the router; extract PDF with page and auditable error. A submitted source or copy cannot be the only decisive evidence. For a claim attributable to a study, the primary document recovered or the actual verdict is UNKNOWN.
- **Implemented:** origin URL/domain travel in `v2` contracts; Evidence Search retains source type, authority, score, profile version and relation to origin; `EXT_ONLY_OFFICIAL` filters after retrieval. Grounding rejects `relationship_to_origin=ORIGINAL` against the canonical `context_id`, so a free model URL/text/hash cannot bypass that check.
- **Remaining mechanism:** `document_type` is still `UNKNOWN`; same URL becomes `ORIGINAL`, same domain `UNKNOWN`, and another domain `INDEPENDENT`. Different domains can repeat the same wire story or study, so this classification is not proof of independence. PDF extraction with page and auditable fragment, copy/derived-source detection and a primary-source rule for attributed claims remain open.
- **Return:** the order indicated should prioritize and quote the IEA report.
This cannot be recovered, Freedom Digital can be preserved as context or track, without producing TRUE/FALSE documentary alone.
- **Relationship:** expands the factual quality of 017; does not invalidate grounding
Syntactic of 013 nor the geographical eligibility resolved by 015.
- **Historical campaign published 2026-10-17:** `SOME_SOURCES_UNUSABLE` appears in 27 of 33 validations: `eur-lex.europa.eu` da `empty_text` 21 times and `europarl.europa.eu` 12, in addition to 403 and connection errors from other sources. There are alternative citable contexts, but warning is a systematic loss of primary source, not semantic support test. The handoff and the citations pass on the 31 validations that ended; that attests to context identity, not independence or implication of the verdict. The post-campaign download and standardization changes were again measured in the 31-10 and 01-11 campaigns, summarized above; primary recovery remains open.
- **Close additional:** in legal and institutional cases recover text and auditable fragment from primary sources, or record a precise cause and a secure abstention; verify PDF, HTML, readdresses and anti-bot with final URL and status. Reduce recovery warnings without silently replacing the primary source with secondary content.

### ISSUE-022 - Subcategories and free types generate duplicate or too wide routes

- **Status:** pending validation. Closed taxonomy and `route-v2` are coded and the local `kind-trust-news` collections were realigned; Hetzner deployment, indexes and route/cache behavior still need evidence. Before the change, nearby combinations created different routes and free `subcategory` values fragmented the cache.
- **Impact:** synonyms, tildes, translations or variable choices create
new entries; at the same time, a broad thematic route can reuse sources discovered for a particular study. It increases cost and can degrade relevance without producing an explicit failure.
- **Causes:** the signature only normalizes spaces and capitals; there is no catalogue or
subcategories alias; `claim_type_for_assertion` can choose the first `preferred_source_type` in alphabetical order; authors and title influence discovery, but do not separate from thematic memory.
- **Implemented:** `subcategory` is removed and free values replaced
by `topic_code`, `evidence_kind`, `source_type`, `authority_level` and jurisdiction of `routing-taxonomy-v1`. Pydantic and JSON Schema reject invented values and combinations tema/categoria incompatible. The signature is `route-v2|taxonomy|topic|evidence|jurisdiction`; text, entity and date are left out of the thematic cache and used in the specific documentary search.
- **Realignment:** new `source_routes_v2` collections,
`domain_profiles_v1` and `evidence_search_cache_v2`. The `scripts/k8s/realign-source-routing-mongodb.sh` idepotent script removes obsolete data, secures indexes and records the version; CI runs `--apply` and `--check`.
- **Close:** deploy the same revision and run MongoDB realignment in Hetzner; check indexes and prove that equivalent aliases share a key while distinct topics do not. Record new-route rate, reuse, collisions and `OTHER` candidates. Reopen design only if these checks expose an actual defect.

### ISSUE-023 - The BLOCKCHAIN registry loses the fields of the v2 assertions contract

- **Reproduced (2026-09-19):** the E2E GUI Blockchain published the order
`11ea41f6-c315-4c13-9ab8-00fbbcc686f0`, generated four assertions and uploaded the document to IPFS (`QmQrPwqsPZafEvCuZ1xvoTk5XwNk2Z4bQJ3QkoAd4eedBo`). The order was left in `BLOCKCHAIN_PENDING`, without `post_id` or `tx_hash`.
- **Cause:** after `ipfs_uploaded`, `news-handler` converts the v2 document with
`to_chain_assertion()` and delivers it to `RegisterBlockchainRequest`. That conversion retains only `idAssertion`, `text` and `categoryId`, while the `RegisterBlockchainPayload` model also requires `topic_code`, `evidence_kind` and `context`. The Pydatic validation rejects the four assertions and `handle_blockchain_request` captures the error; the flow continues to mark the order as pending although it never publishes `register_blockchain`.
- **Impact:** no post or transaction created and no request or receipt
Blockchain validations. GUI case cannot satisfy CID/post/tx/IPFS or reach `VALIDATED`.
- **Solution (2026-09-20):** `register_blockchain` uses now
`register-blockchain-v2` and transports only CID and publisher. `news-chain` recovers and validates IPFS `AssertionsDocumentV2`, derives its categories and sends only these to the existing contract. The response uses compact mappings and `news-handler` combines them with MongoDB canonical document. Request or registration failures persist as `BLOCKCHAIN_ERROR` with stage, code and retry capacity; no fictitious slope is announced.
- **Associated correction:** the listers of `news-chain` and
`validate-asertions` unpack IPFS `{cid, content}` response before validating V2; an invalid event no longer ends the lister of a validator.
- **Closing validation:**28 focused tests pass.
`synthetic-blockchain-01` created the `a237441b-f1aa-4c32-8468-fe79163f865c`, CID `QmNaWX2Ra7SKUzoswZERE7GGHwFpRxT3WZVwHaaWCbpXR3`, post `36` and `0x019cff71a2bf46fea9a5840f7b1426ad1b0fa44eb740b779caea2e64861a051b` transaction order. He reached `VALIDATED` with four assertions, twelve validations and zero pending work; he checked IPFS tab, desktop / mobile and no unexpected HTTP / console errors. Articles: `/tmp/assermetry-e2e-blockchain-v2-retry-20260920`.
- **Limit:** This evidence is from the local cluster, not from the target environment.

<a id="hallazgo-nuevo--2026-10-15"></a>
## New finding - 2026-10-15

<a id="issue-024---credencial-oidc-en-texto-claro-en-el-lanzador-local"></a>
### ISSUE-024 - OIDC credential in clear text in the local launcher

- **State:** open. The ignored local `launch_e2e.sh` file directly exports a client identifier and a secret OIDC before publishing a campaign. `git check-ignore` confirms that the file is excluded by `.gitignore`; it has not been found as a versioned file and therefore an exposure in the Git history is not inferred.
- **Impact:** any copy, capture, backup or access to the workspace can reveal the credential and allow the customer to use according to his / her permission. It also contradicts the documentary contract of providing secrets only through the environment or an external warehouse.
- **Close:** remove the literal value of the script and require already defined variables or load from a non-versioned local mechanism; check for a safe channel if the credential remains active and rotate or revoke it if appropriate; review artifacts and the versioned history without printing values; demonstrate that the launcher fails soon when configuration is missing and that no evidence is kept secret.

<a id="hallazgos-de-la-campaña-publish--2026-10-17"></a>
## Findings of the public campaign - 2026-10-17

<a id="issue-025---timeout-de-evidence-search-deja-validadores-sin-decisión"></a>
### ISSUE-025 - Timeout of Evidence Search leaves validators without decision

- **Release status (2026-11-01):** SMART campaign of the 31-10 ended without technical error, but this does not reproduce or close the required induced timeout. DIRECT recorded two Source Router and one ORDER_POLL timeout, which are also followed in 026/027; they are not a proven repetition of the original cause of Evidence Search.
- **Historical evidence:** the `328bb1ce-4de2-411a-8e1f-fc99eee1fc8d` order in the `EU_RENEWABLE_SHARE_2023_FALSE` case ended `VALIDATED_WITH_ERRORS`. Two of three validators recorded `stage=EVIDENCE_SEARCH`, `code=TECHNICAL_ERROR`, `message=timed out`; the third responded `FALSE`. The report groups this as an execution failure that affects an e2e unit, even if there are two failed validator records. [17-10 campaign report](../tests/data/evaluation/artifacts/gold-v0-published-20261017T083319Z/report.md).
- **Impact:** is lost validation coverage and the terminal state may appear to be a sufficient decision when two votes were not issued. It is overlapped with 008/019's error presentation, but the operational search cause requires self-tracking.
- **Diagnosis pending:** locate the limit that expired (client, Evidence Search, provide or download), measure duration by stage, concurrence and retracts, and check if post-timeout work was performed. The artifact only shows `timed out`; it does not yet identify the internal cause.
- **Close:** correct the limit or the blocking work and run the case again by using `full --publish` in the same displayed review. Require three terminal decisions without a timeout; induce a controlled failure to verify explicit and recoverable errors without fictitious, counter and idempowerful 008/019 votes. Repeat the 11 cases and keep traces and latences.

<a id="hallazgos-de-la-comparación-smartdirect--2026-11-01"></a>
## Comparison findings SMART / DIRECT - 2026-11-01

<a id="issue-026---recuperación-directa-de-fuentes-primarias-insuficiente"></a>
### ISSUE-026 - Direct recovery of insufficient primary sources

- **Status: Open**, P1. The configurable acquisition engine enters v0.0.13; the useful recovery in DIRECT is not accepted.
- **Evidence:** [DIRECT campaign](../tests/data/evaluation/artifacts/e2e-20261101-101658/report.md), 88/139 documents extracted (63,3%), 115/222 HTTP 2xx (51,8%) responses. 27 202 responses without removable body come from EUR-Lex; Europarl accumulates ten denied accesses, electric system-ree.es five download failures and edpb.europa.eu three responses with tax limitation. There were 18 candidate substitutions: five recovered a document and thirteen were exhausted. A text-free 2xx response is not useful download.
- **Impact:** citable reference documents go from 49/66 SMART validations to 22/64 DIRECT; the DIRECT campaign got 12/22 units e2e strict. This is observed association, not causal attribution: it also changed the observed configuration of generation.
- **Close:** to correct by general policies of acquisition, redirection, retry and fallback, without exceptions for URLs or specific cases. Repeat DIRECT / SMART on a clean review, same models and parameters, frozen corpus and controlled configuration; compare primary sources, auditable content, freshness, abstention, latency, cost and result e2e. Coordinate independence and semantic support with 017/021.

<a id="issue-027---una-orden-publicada-queda-sin-estado-terminal-por-timeout-de-sondeo"></a>
### ISSUE-027 - A published order is left with no terminal status per survey timeout

- **Status: Open**, P1. The polling and its diagnoses are part of v0.0.13, but the case failed in the DIRECT campaign.
- **Evidence:** [DIRECT campaign](../tests/data/evaluation/artifacts/e2e-20261101-101658/report.md), EU_PARLIAMENT_MEMBERS_FALSE case, 1 repeat: the order was DOCUMENT_CREATED and the importer grouped ORDER_POLL_ERROR, TimeoutError, "The read operation timed out." The report counts a non-evaluable decision and an operatively failed unit.
- **Close:** to locate if the survey client, order consultation or publication expired; save times and states of each transition. Ensure that a reading error is not confused with a terminal state, try recovery and retraction idempotent, and repeat the case plus the batch with zero orders pending. Coordinate the meter and error matrix with 008/019/025.
