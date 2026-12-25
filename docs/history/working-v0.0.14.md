<a id="bitácora-archivada-de-v0014"></a>
# v0.0.14's work log archived

Documentary file of the 24-12-2026. It retains the previous local changes, results and decisions of each date. The lists of next steps describe that photograph; the current follow-up is in [working.md](../../working.md) and the acceptance pending in [the tab v0.0.14](../releases/v0.0.14.md).

Updated: 2026-12-22 (Europe / Paris). Rama `postTFM`, candidate `563f64fec4f4c1849c094dc3c697e2e42243fac8`. The reference sheet of scope is in [ficha v0.0.14](../releases/v0.0.14.md).

<a id="estado-vigente--preparación-de-hetzner"></a>
## Current State - Hetzner preparation

- **Git:** feature `e8f6ebd` fused in `postTFM` using `563f64f`. Clean Checkout when starting this update. The owner contributed push and `ls-remote` of GitHub and GitLab with the same SHA; the remote ones have not been reconsulted. This documentary edition is not yet included in that commit.
- **Kafka:** common engine at-least-once without SQLite, without PVC or exclusive CI rates of diaries. ACK publication, successful prefix by partition, continuous replacement of squares, five LIGHT tasks and 30 window records per worker. The retention of old newspapers and their topology are no longer pending from the candidate. Expanded resilience campaigns remain optional.
- **Consensus:** v3 for new orders, default weights 1/1/2 with LOCAL = 2, independent and frozen configuration; historical orders retain v2. `774f672` implementation, real kind control accepted 22-12; Hetzner acceptance pending.
- **Kind:** the [22-12 report](../../docs/tests/kind-evaluation-stabilization-2026-12-22.md) records four attempts, three created orders and all VALIDATED. The fourth completed FULL / COLD runner, generation, validation and consensus v3 in 32,56 s, with eight complete manifests and eleven verified references. Seven types of writer / reader access the PVC, including Generate Assertions; export and hydration of generation are already resolved for that control. view checked by HTTP, no Windows graphics session.
- **Tracability:** the report part of `774f672` and verifies local corrections using container file hashes; these corrections were incorporated in `e8f6ebd`. It does not credit images built from the `563f64f` Merge. Documents correct 432 tests and other 40 tests after the GET adjustment, not adding them as unique tests or repeating them here.
- **Coverage:** the report prepares 20 documents but does not record its campaign run. The title of the commit does not allow it to be declared accepted. Kold FULL / COLD with GPT-OSS-120B does not replace the prod OFF / WARM acceptance with GPT-5 Nano neither the GUI / OIDC matrix or the specific Router error scenarios.

<a id="pendientes-actuales-y-próximo-paso"></a>
## Current challenges and next step

1. Publish this documentary update when authorized by the owner; if you change HEAD, set the new SHA final as a candidate for CI and deployment.
2. Run preflight GitLab over `postTFM`, `PIPELINE_ACTION=preflight`, `PROFILE=apis-frontend-prod`, `DEPLOY_ENVIRONMENT=prod`, `BLOCKCHAIN_ENABLED=OFF`. There is no result of the pipeline in this conversation.
3. Before deploying, reconcile the S03 audiences of Generate and Validator to News Handler in Hetzner and verify new tokens; the previous repair is only credited in kind. Prepare pre-condition and roll back.
4. Displete the authorized candidate and check images, readiness, resources and effective configuration. Accept OFF / WARM and SUMMARY / FULL / COLD rejection, functional data, errors / closure, v3 consensus and historical v2, GUI / OIDC, permissions, isolation and quotas. BLOCKCHAIN only if enabled. Record GO / NO-GO Hetzner.
5. non-blocking development: physical retention of artifacts, extended campaigns and remaining graphical acceptance of the viewer. Do not reopen export / hydration or storage of the generator already covered by the kind control.

This review only updates documentation: no commitment, push, pipeline, deployment or interference.

<a id="histórico-hasta-el-21-12--no-usar-como-lista-de-pendientes-vigente"></a>
## Historical up to 21-12 - do not use as a list of pending work in force

The following sections retain the evidence and decisions of each date. The references to SQLite, retreated topology rates, FULL acceptance absence or no commitment describe that moment; the previous current state prevails.

<a id="decisiones-de-alcance"></a>
## Scope decisions

- The 1 point of the list of pending (Kafka accreditation: P0-01 / P0-02 audit) and the 2 point (newspaper retention: P0-03) move to non-mandatory improvements. It is excluded to implement the 3 point of that list (individual deadline per validator: P0-04) in v0.0.14. The P0-05 and P1-01 findings only retain their applicable prod criteria.
- The reason communicated to rule out the individual Deadline is a 180 s timeout for all validations. The checkout does not show that global limit: Source Router has 135 s on the client, Evidence Search 120 s of request budget, the LLM timeout is per operation and the order closure is over at 30 minutes. The decision does not provide for individual termination in 180 s.
- They block the promotion only the faults that affect the prod profile; the exclusive development and FULL pending work do not block prod.
- In prod the level of evaluation allowed is only OFF, with cache WARM; SUMMARY, FULL and COLD are still in development. The common engine already rejects SUMMARY, FULL and COLD in the prod profile, even for administrators and integrations; CI verifies the renderized profile and the code, and after deploying checks the applied ConfigMap. The candidate is not accepted.
- Any change must reuse existing fogs and contracts. No commitment, push, or deployment for this job.

<a id="estado-comprobado-al-20-12-histórico"></a>
## Status tested to 20-12 (historical)

- `06c66a4`-based code: Kafka retracts, `KAFKA_MAX_RETRIES=3`-bound, terminal daily and generator response conservation; individual acceptance and discard diagnosed of invalid assertions; `VALIDATED_WITH_ERRORS` closure if there were discards. Local verification of the assertions fix: 94 API / contract tests, 28 of isolated Benchmark and 14 files of correct front unit tests. There is no acceptance integrated into kind and the prod candidate.
- The kind `dab5975e-b9ca-4cb9-b279-17e5acc15c89` order was left in `ASSERTIONS_REQUESTED` by an assertion with incompatible category / theme. The local fix reproduces the case; the historical order did not relaunch or change.
- The kind `fb1c4e2c-4d49-484b-a533-d39932db0109` order closed the 20-12 to the 18:00:04 UTC as `VALIDATED_WITH_ERRORS`: 18/18 answers, complete 17 and one in error. Worker 3, strategy LOCAL, assertion 1: Source Router completed two Exa discoveries and did not record final classification; the client exhausted 180 s. Code `SOURCE_ROUTER_FAILED`, text `The read operation timed out`, `retryable=false`, except wrapped. route does not persist at 18:07 UTC; pod without rebeginnings. The exact internal operation that was left waiting is not proven.
- The Source Router fix is `f73314d`-based. The actual deployment and environmental acceptance coverage have not been verified in this analysis.
- The owner confirms "E2E OK tests" in this conversation. The environment, orders / campaign, scenarios and SHA are missing and are used to associate them with the specific prod criteria; their confirmation is kept separate from independent verification.
- Router and Validator Fix Verification: 95 correct focused tests; two pre-existing HTTP tests not executed because they are blocked when opening the test server on this sandbox. The local and prod overlay of Router and worker 3 contain the new limits when rendering Kustomize.
- Daily topology: `check-runtime-topology.py` checks overlay and effective resources with one engine. CI validates the render, captures PVC identity before deployment and verifies replica, strategy, ready pod, private PVC `Bound`, capacity and continuity of PVC / volume after. With Blockchain OFF, five consumers are checked; with ON, News Chain is added. The `strategy` duplicate key was corrected. Local verification: two tests of the voucher and reins in both correct ways; CI is not run and the actual candidate is checked.

<a id="corrección-local-de-source-router--pendiente-de-aceptación"></a>
## Local correction of Source Router - pending acceptance

1. 90 s configurable headlines for classification, 120 s for complete resolution and 135 s for customer. The classification retains valid results from previous attempts and admits a second attempt after the transport timeout within the same budget.
2. Existing recovery of compatible previous profiles and degraded result with `CLASSIFICATION_TIMEOUT` diagnosis if applicable. Only qualified and eligible candidates are used.
3. Without safe sources after a technical failure, validation ends in `ERROR`; a legitimate absence of sources retains `UNKNOWN/ROUTER_NO_SOURCE`. The exception involved maintains the realizable condition of the timeout.
4. start, end and duration traces by route and attempt without either prompt or response. It is not validated in kind, including late response, simultaneous loading and E2E closure.

<a id="pendientes-registrados-al-20-12-histórico"></a>
## Lingers registered to 20-12 (historical)

- **Prod:** accept the spread of errors under the current contract, verify the effective rejection of evaluation other than OFF / WARM in the candidate, effective topology, added closure of orders and applicable GUI / OIDC / LIGHT / BLOCKCHAIN routes. To type the candidate Hetzner / K3s and record GO / NO-GO. The correction of Source Router retains its own integrated acceptance.
- **Non-mandatory improvements:** tests with real replacement, replay and idemptency Kafka broker; retention policy and capacity of persistent newspapers. They don't block the promotion.
- **DEA:** complete FULL, artifacts, benchmarks, viewer and evaluation campaigns. These pending work do not block prod as long as their prod functional and safety contracts are preserved.
- No orders have been relaunched or inferences have been generated in this analysis. The `f73314d` commission already existed at the start of this documentary update.

<a id="próximo-paso-registrado-al-20-12-histórico"></a>
## Next recorded step to 20-12 (historical)

Link the E2E tests confirmed by the owner to their environment, orders, scenarios and SHA served. Close only the prod criteria that these evidence cover; run the CI preflight, check OFF / WARM and the effective topology in the candidate, and review it separately.

<a id="2026-12-21--eliminación-de-sqlite-kafka"></a>
## 2026-12-21 - Elimination of SQLite Kafka

- scope: owner's document, character / assermetry-ux-v2. No daily migration or deployment. Checkout initially clean.
- Inventory: kafka_delivery.py, Generate Assertions, Validator, News Handler, IPFS, News Chain and consumer of Admin quotas. Five manifests base with runtime-state; CI and the daily tests.
- Plan: ACK from the producer, concurrent processing with prefix commitment by partition and rebalancing; recover offices from functional status, check blockchain effects; remove PVC / CI exclusive and adapt tests / documentation. Risks: transition Mongo prior to publication, repeated quotas, ambiguous transaction and late responses.
- Implemented common at-least-once (ACK explicit, concurrent batches, preferred by partition, rebalancing / cancellation, retries and reconnection); deleted results, local inbox / outbox. The six consumers and producers are adapted; LIGHT 5 concurrence is preserved.
- Adjusted LIGHT / BLOCKCHAIN transitions to recover offices from Mongo; Quota Kafka with functional identity and atomic update; chain consultation and nonce pending to reconcile records / votes. Ambitious windows require real evidence.
- Withdrawn five PVC base and its mounts; removed specific Job CI and its two scripts / test. RollingUpdate for generation and IPFS; Recreate preserved for orchestrator and wallets / events. You don't touch the cluster.
- First targeted execution: 92 PASS, 3 double test errors from News Handler. Fixed-to-be-recovery corrections and evaluated these three cases: 3 PASS. Twelve affected overlay (local / prod, three workers) are reborn with LoadRestrictionsNone, without runtime volume. IPFS direct manifest to be verified.
- Architecture documentation, version, backlog, issues, roadmap and deployment updated. To complete new ACK, quotas and security checks, review blockchain event sources and document acceptance limits.
- Additional check: 22 PASS (ACK of simulated producer, Kafka idempotent charge, TLS, S03 security, V2 models). The validation audit writing was corrected to upsert by identity and its focused test (1 PASS) was tested; the six selected offset / ACK scenarios gave PASS. Direct IPFS Manifesto inspected correctly. Sintax Python and diff --check right.
- The observer blockchain reattempts the block against publication failure, and the automatic worker rebuilds the response from a miner vote and IPFS, even if the ACK is lost. Current contracts allow repeated records / votes; chain and nonce pending consult reduce risk, but the atomicity against ambiguous broadcast is not credited without real Broker / Geth. It is also not yet possible to demonstrate that inference is not initiated after order closure when the worker only knows the Kafka application. No S03 policies are expanded to check for order data.
- The previous decision is supplemented: to prevent the start of expensive work on closed orders, an internal eligibility consultation was added in News Handler (only boolean, S03 Generate and Validator identities, specific call per operation, without Gateway route). It is necessary to reconcile the audiences declared in s03-keycloak-clients.json before deployment. No live reconciliation. 6 PASS of eligibility / policy and 1 PASS of closed generation without inference.
- Additional evidence: 2 PASS failed HTTP publications with closing and release of quotas; 2 PASS ACK before the failed commit and five concurrent tasks. The consumer is explicitly cancelled when the services are turned off and reconnected after failure. Syntax Python / JSON, no executable references to SQLite Kafka and diff --check PASS.
- Delivery status: local implementation and verified focused regression; pending actual acceptance Kafka / MongoDB / Geth, group rebalancing with broker and LIGHT / SMART end-to-end with the candidate, including S03 reconciliation. External chain events without Kafka request depend on native recovery and the observer window after reboot; an operation already initiated can continue after closure or revocation. There are no commit, push, or changes in the cluster.

<a id="2026-12-21--diagnóstico-orden-orden-kind-01-kind"></a>
## 2026-12-21 - Order-KIND-01 (kind) order diagnosis

- kind-trust-news. order LIGHT created 18:57:50 UTC, closed 18:58:23 UTC, VALIDATED_WITH_ERRORS, 0 pending work. The 9 validations (3 assertions × 3 workers) record ERROR / KAFKA_RETRIES_EXHAUSTED / HTTPStatusError.
- Correlation: 12 GET HTTP 401 in each worker, before inference. The new-issued token test of assermetry-validator: no assermety-news-handler audience; internal endpoint returns 401 Invalid token. Cause: declarative configuration of new unreconciled audiences in live Keycloak.
- kind-applied operating fix: reconciliation exclusively of declared `assermetry-generate` and `assermetry-validator` customers by the new `--audiences-only` reusable mode of `reconcile_s03_keycloak.py`. PASS result: 2 and 4 audiences verified respectively, without export or rotation of credentials. Port-forward temporary closed.
- Verification from the four pods with fresh token: all contain News Handler audience, closed order GET HTTP 200 / allowed = false; cross-operation denied with HTTP 403. No inferences are executed and no historical order is changed.
- Additional local fix: single renewal of the rejected token to 401, replacement reuse in concurrent calls and classification of HTTP 401/403 as permanent errors with HTTP code and status. The conciliation instructions are updated before redeployments.
- The following are the following: 4 PASS (401 with token replaced, 401 persistent, 403 without renewal, and terminal error with status and correlation). kind; additional changes in renewal and diagnosis are in the checkout and pending of next deployment. No commitment or push.
- Previous Tokens: 300 life s verified; last token of the three workers 18:57:51 UTC (defeated since 19:02:51 UTC), 18:55:01 UTC generator. The previous cached tokens have already expired at the close of the diagnosis. The four pods can request the corrected token without reboot.

<a id="2026-12-21--latencia-orden-orden-kind-02-kind"></a>
## 2026-12-21 - Order latency order-KIND-02 (kind)

- order LIGHT with 3 assertions and 9 COMPLETED validations. Validation 19:16:00.270–19:16:49.612 UTC, 49.34 s. correct previous order order-KIND-03: 18:45:15.484–18:45:42.107 UTC, 26.62 s. Factor 1.85. The order ordered-KIND-01 immediately before ended with 9 401 errors and does not serve to compare inferences.
- News Handler published the nine applications between 19:16:00.307 and 19:16:01.398 UTC. The three workers started assertion 1 to 19:16:00.7–0.9. The answer reached 19:16:18.7 (worker 3), 27.7 (worker 1), 29.7 (worker 2). Each worker started assertions 2 and 3 only after their first response, although they were both in Kafka since the second 1. The last two did solparate inside each worker. Last response to 19:16:49.6.
- Cause in checkout / deployment: consume_at_least_once () gets a batch with getmany (max_records = concurrency) and waits for gather () of the whole batch before reading again. The first fitch received only the first request from each worker, imposed a batch barrier and left the other four places idle. The validation lock is by (order_id, idAssertion), so it did not block different assertions.
- previous correct order: nine requests published in 0.62 s, nine answers between 2.9 and 26.6 s. There was effective overlap from the beginning, according to persisting events. In the current order the first assignment took 18–29 s per worker and the second wave ended 5–20 s later. functional evidence: 9/9 COMPLETED, no errors or timeout. The Qwen model appears in 8/9 answers; a model-free route resolved without a call LLM. There are no broken-down metrics of Source Router / Evidence Search to attribute those 18–29 s to a specific provider.

<a id="2026-12-21--corrección-del-paralelismo-kafka"></a>
## 2026-12-21 - Correction of parallelism Kafka

- Implemented continuous consumption in `api/common/utils/kafka_delivery.py`: replenishes squares while receiving and processing, without waiting for the full batch. The active task limit equal to the existing concurrence and unconfirmed record window, which is double that capacity (5 tasks LIGHT and up to 10 records pending per worker). Commit of the successful prefix by partition; if a record fails, the window is drained before rewind from the unconfirmed first. A fitch that crosses a rebalancing force reconnection from the confirmed offsets.
- `kafka_record_timing`-correlated techniques with order / assertion / validator and topic / partition / offset: wait Kafka, processing, publication up to ACK and total.
- Focus tests: 29 PASS (including step-by-step arrival, five squares, replacement after completion behind a hole, prefix failure, failed commit and rebalancing). Real E2E check with the new candidate pending. No deployment, no commitment, no push.

<a id="2026-12-21--comparativa-de-las-tres-órdenes-después-del-cambio-kafka"></a>
## 2026-12-21 - Comparison of the three orders after change Kafka

- kind, three last orders LIGHT, all of them. 0 pendent. order-KIND-04: 3 assertions /9 answers, generation 1.40 s, from creation to closure 24.22 s, validation 21.87 s. order- KIND-05: 6/18, absent generation metrics (not crediting generation), total 38.28 s, validation 37.41 s. order- KIND-06: 6/18, generation 2.11 s, total 91.53 s, validation 88.08 s. In front of the previous 3 assertions order- KIND-02 (49.34 (the first of these three improvements the 56%.
- Effective Kafka (only records with response publication): in order-KIND-04 all the waiting ≤ 0.24 s and concurrent execution of the three assertions in each worker. In order -KIND-05 the first four entered immediately and the last two waited ~ 10–19. In order-KIND-06 worker 1 (EXT_ONLY_OFFICIAL) finished six UNKNOWN without LLM, wait ≤ 0.45 s; worker 2 (EXT_OFFICIAL_FIRST) last two with 11.54–12.14 s of tail; worker 3 (LOCAL) first four with ≤ 0.26 s of tail, fifth 23.62 s of tail and sixth 39.37 s. In worker 3 the execution of six was 27.19,42.85,21.61,43.04,27.47,43.71. ACK of the sixth 0.005 s.
- critical route comparing the two of 6 assertions: the sixth LOCAL rose from 17.56 s of tail + 15.06 s of execution (32.62 s) to 39.37 + 43.71 (83.08 s); + 21.81 s in tail and + 28.65 s in processing. In the latter, the Kafka records of other validators are received and discarded, but they occupy completed records behind an pending prefix. The three claims for assertion share 0 partition. The limit of 10 pending records of the engine restricts the effective entry of the fifth / sixth despite having running positions; the worker 3 begins the sixth to 19:43:30.232 and ends 19:44:13.781. First assignment starts 19:42:46.708.
- Last assignment LOCAL: Source Router responds 19:43:54.397 (~ 24.2 s from the beginning), classification of the Portuguese legal context 19.31 s according to log; Evidence Search HTTP 200 to 19:44:01.019 (~ 6.6 s after), rest up to Kafka ~ 12.8 s (includes LLM and postprocessing, without exact attribution by phase). Italian legal route also had classification 22.21 s. ACK does not explain the delay. No additional or updated code orders have been released.

<a id="2026-12-21--ampliación-de-ventana-kafka-light"></a>
## 2026-12-21 - Window Extension Kafka LIGHT

- At the owner's request, the limit of records pending confirmation is changed from two to six times the concurrence. Each LIGHT worker with five active tasks now has a window of 30 records. The proportional formula for the other consumers of the common engine and the successful prefix commitment by partition is retained.
- Specific regression with 31 records received in the same partition and the first blocked offset: exactly 30 is allowed before releasing the first, without premature confirmations and with maximum five active tasks. When the gap is resolved, the remaining record is processed and 31 offset is confirmed. The battery is focused: 30 PASS, two unit warnings. The candidate is to be measured in kind. No commitment, no push.

<a id="2026-12-21--consenso-ponderado-fase-1"></a>
## 2026-12-21 - weighted consensus phase 1

- Analysis: the existing gene consents to v2 of scoring.py multiplied weight per reputation and ruled out decisions with decisive coverage ≤ 0,5. News Handler calculated results when reading and frozen weights when receiving each validation; Admin had internal PET / PUT weights with 0–1 range and GUI of a consensus render. The current configuration of the three workers shares RAG_EVIDENCE_VALIDATION (3); the owner confirmed that only LOCAL should receive 2 weight.
- Policy implementation is consistent with -v3 for new orders, validator_consensus_weights_v3 independent Mongo configuration (1 weight for types and external RAG, RAG_EVIDENCE_VALIDATION_LOCAL = 2 override). The weights are frozen when creating order, the type / strategy / weight effective when assigning validators. Calculation of TRUE / FALSE in sum, tie or decisive absence UNKNOWN; UNKNOWN informed without minimum coverage, pending / errors excluded. Atomic persistence of results by response and by closure, including debline audit; without duplicating evidence in the stored result.
- Admin validates finite positive numbers and saves in the new document, with initial defaults when starting. The GUI uses GET / PUT of the resource consents to the existing administrative parametrized route / backend / admin / llm / components / {component}, with the approval of trust-admin and proxy to the internal weight API. No change of declared public routs, methods, mTLS or contracts Kafka / IPFS / blockchain. Assertions view and detail includes discrepancy, weight, tie, unanimity, LOCAL confirmation and provisional.
- The historical orders retain their -v2 consensus and the old configuration document. Stored results are served when they exist; legacy records without frozen results follow their historical calculation when reading, without migration or automatic writing.
- Tests: first targeted backend regression 84 PASS; final scaring / snapshot / closing / Admin / roles 44 PASS; LIGHT 1 PASS office, BLOCKCHAIN record cases and 3 PASS automatic closure; 14 files of front test PASS and valid E2E configuration (2 cases). The nine combinations of the table and the changes of weights, duplicates, arrival order and pending work have coverage. Sintax Python / JS and diff --check PASS. No deployment, commit / push or real inferences. The skill assermetry-front cited by AGENTS is not present in the checkout; they reviewed the available architecture, guide-client and canonical restrictions Cloudflare.

<a id="2026-12-21--revisión-previa-al-commit"></a>
## 2026-12-21 - Pre-commit review

- Review of outstanding changes to HEAD: 48 files, modified 45 and deleted 3; branch without advanced commitments to local remote reference, without new visible or set files. Six real identifiers of orders were replaced in the notes added by aliases. Focus of the lines added with private key patterns, JWT, tokens of providers, literary / URI credentials, kubeconfig data, identifiers and high entropy chains. No sensitive coincidences after writing; benign coincidences of fixture, policy constant and loopback verified. Uninstalled dedicated secret scanning tools. Not all the history and files ignored outside the pending changes have been certified. No commitment, no push.
