<a id="análisis-de-modularidad-y-acoplamiento-del-repositorio"></a>
# Modularity analysis and repository coupling

Date: 17 October of 2026. Scope: `api/`, `web_classic/`, `smart-contracts/`, `tests/`, `scripts/`, `k8s/` and documentation. It excludes installed units, generated artifacts and data volumes. It is a static review: the risks of concurrence and recovery are deducted from the code; they have not been replicated with active infrastructure.

<a id="resumen-ejecutivo"></a>
## Executive summary

The base has useful limits: shared Pydantic contracts, centralized LLM and search providers, scaring and evidence utilities, and separate `source-router` on routes, service, repository and rules. The dominant problem is the concentration of **orchestration and mutable** state in a few input files. It mainly affects `news-handler`, `evidence-search`, `news-chain` and the classic interface. There is also a quota operation distributed between services that allows you to lose concurrent updates.

I recommend refactorizing **cases of use and data limits**, within existing services. There is no evidence that adding microservices, a new event framework or a generic repository hierarchy improves this prototype.

<a id="método-y-mapa-del-código"></a>
## Code method and map

Versioned files were invented and definitions, input flows, access to data, external calls, shared contracts, testing and deployment were reviewed. In Python's own `api/`, `scripts/` and `tests/` there are 148 files and a 27.526 lines; this figure includes tests and scripts, and serves only to size the review. The focal points are `news-handler/main.py` (2.540 lines), `validate-asertions/main.py` (1.499), `admin/main.py` (1.407), `evidence-search/main.py` (1.350), `news-chain/main.py` (924), `generate-asertions/main.py` (715) and `web_classic/app/js/app.js` (4.698).

| Area | Observed architectural state | Decision |
| --- | --- | --- |
| `api/common/models`, `common/llm`, `common/search`, `common/utils/scoring.py`, `common/utils/evidence.py` | Shared contracts and algorithms, with specific tests. | To preserve; to expand only in the face of real duplication. |
| `api/source-router/app` | Separate routes, service, repository, classification, eligibility and ranking. | Use as an internal separation reference, without copying its structure mechanically. |
| `api/news-handler`, `api/evidence-search`, `api/news-chain` | HTTP input, consumers, rules, persistence and external customers live together in `main.py`. | Extract the most risk flows on an incremental basis. |
| `api/validate-asertions`, `api/generate-asertions`, `api/admin` | Recognizable but concentrated responsibilities; repeated execution configuration in two workers. | Selective separation and reuse of common rules. |
| `web_classic/app/js` | A global application with overwritten functions and evidence that extract source text. | Divide by screen and replace position-dependent tests in the file. |
| `smart-contracts/contracts/TrustNews.sol`, `k8s/`, `scripts/`, `tests/evaluation/` | No clear need for general restructuring was found. The contract concentrates a cohesive domain; evaluation tests are already divided into `core`, `pipeline` and `viewer`. | Change only when playing specific functionalities. |

<a id="hallazgos-priorizados"></a>
## Priority findings

<a id="p1-orquestador-de-órdenes-acoplado-a-transporte-estado-y-persistencia"></a>
### P1. Orders' Orchestra coupled to transport, status and persistence

**Evidence.**[`process_kafka_message`](../../api/news-handler/main.py#L804) occupies 650 lines and fork for `action` generation, IPFS, chain record and LIGHT / BLOCKCHAIN validations. In the same module are the endpoints of publication, selection of validators, quotas, Mongo, Kafka, consistency checks and article extraction. [`update_order`](../../api/news-handler/main.py#L199) accepts both direct fields and Mongo operators and modifies the dictionary received with `pop`; the handlers build transitions through dispersed updates. The two validation response branches share instantaneous construction, storage, pending count and terminal state ([LIGHT](../../api/news-handler/main.py#L1255), [BLOCKCHAIN](../../api/news-handler/main.py#L1340)).**Impact.**Changing a transition requires understanding the full cycle and promotes accidental differences between modalities. The `asyncio.Lock` per order ([705 line](../../api/news-handler/main.py#L705)) protects within a process, but does not constitute a guarantee between replicas; a complete document update can step on another. This is an architectural risk, not a proven data loss.**Mejora.** Extract first small handlers per event, maintaining `main.py` as HTTP / Kafka adaptation. Create a domain function to apply a validation and calculate pending / common state to both modalities; keep the payload differences in adapters. Encapsulate the necessary Mongo operations behind specific functions (`guardar_validación`, `marcar_estado`, etc.) and, for concurrent updates, use atomic operations or version condition where appropriate. Do not create a generic state engine.

<a id="p1-cuotas-lectura-y-escritura-repartidas-con-riesgo-de-sobrescritura"></a>
### P1. quotas: reading and writing distributed at risk of overwriting

**Evidence.**[`common/utils/quotas_client.py`](../../api/common/utils/quotas_client.py#L7) exposes GET and PATCH of absolute value. `generate-asertions` reads `consumed` and sends `cons_news + 1` ([642–669 lines](../../api/generate-asertions/main.py#L642)); `news-handler` repeats the pattern for generation and validation ([911–928 lines](../../api/news-handler/main.py#L911), [1373–1376](../../api/news-handler/main.py#L1373), [1942–1992](../../api/news-handler/main.py#L1942)). The administrative PATCH applies `$set` to the counter ([1319 line](../../api/admin/main.py#L1319)), while the coupon consumer uses `$inc` ([235 line](../../api/admin/main.py#L235)). There are, therefore, several updating routes and different policies.**Impact.**Two requests that read the same value can send the same increase and lose one. The separate limit check of the writing may also allow concurrent consumption above the limit. The `+1` adjustment followed by `-1` when publishing pregenerated assertions adds a transitional state and complexity.**Mejora.**Define in `admin` a unique operation of**book / consume Quota** with atomic conditional update and idempotent operation key. Get both workers to call that operation via `quotas_client`. To define a single rule of when it is charged and when it is compensated; to migrate each route after evidence of concurrence and reattempt. Avoid changing the billing semantics without explicitly deciding.

<a id="p1-recuperación-del-listener-de-cadena-concentrada-en-un-bucle-largo"></a>
### P1. Recovery of chain list concentrated on a long loop

**Evidence.**[`blockchain_event_listener`](../../api/news-chain/main.py#L532) occupies 245 lines and mix block reading, three-event decoding, IPFS recovery, message construction and Kafka publication. It initiates `last_block` with the current height ([536 line](../../api/news-chain/main.py#L536)); after the sweep it assigns `last_block = latest` ([770 line](../../api/news-chain/main.py#L770)). When reading a block or processing an event, it continues within the sweep.**Impact.**In a reboot there is no durable cursor to recover blocks that occurred during the stop. In a partial failure, moving up to `latest` can leave events without a reattempt. The current form of the loop makes it difficult to verify these cases thoroughly.**Mejora.** Separate `decode_event`, `build_message` and `publish_event` from the iteration of blocks. Continue a confirmed block cursor after correctly publishing all its events and resume from it; use `(tx_hash, log_index)` identifier to deduplicate. Add restart, block-half failure and playback tests. It is an improved reliability of the chain limit / Kafka, without the need for a new service.

<a id="p1-búsqueda-de-evidencia-en-una-sola-operación-de-413-líneas"></a>
### P1. Search for evidence in a single 413 operation

**Evidence.**[`search_evidence`](../../api/evidence-search/main.py#L938) prepares politics and cache, generates consultations, runs searches, diversifies, applies fallback, enriches documents, builds evaluation traces and persists the response. The enrichment logic is also in [`build_evidences_with_optional_contexts`](../../api/evidence-search/main.py#L647), of some 125 lines, with bifurcations for fitch, ranking, cityability and traces. `app/chunker.py`, `chunk_ranker.py` and `document_fetcher.py` modules already exist, so there is a usable modular base.**Impact.**A change of search policy can alter cache, traces or fallback indirectly. It is difficult to try an isolated stage without preparing global status.**Mejora.** Extract the search plan, the execution / fallback and the function response assembly with explicit inputs and outputs. Keep the HTTP and response validation route. Pass the supplier, cache and relevant options as flow dependencies, without generalizing all customers. Keep the evaluation traces as optional flow data, verifying that `evaluation_chunks` is not stored in cache ([1288–1294 lines](../../api/evidence-search/main.py#L1288)).

<a id="p2-frontend-global-y-declaraciones-duplicadas"></a>
### P2. Global border and duplicate statements

**Evidence.**[`app.js`](../../web_classic/app/js/app.js#L1) is loaded as a classic script ([`index.html`, 251 line](../../web_classic/app/index.html#L251)) and concentrates browsing status, requests, polling, filing orders, explorer and LLM administration. `renderTableData` is declared in [2093](../../web_classic/app/js/app.js#L2093) and [3696](../../web_classic/app/js/app.js#L3696); `renderValidationsTree` in [2016](../../web_classic/app/js/app.js#L2016) and [4183](../../web_classic/app/js/app.js#L4183). Subsequent declarations prevail in the same area. Several unit tests locate functions with `source.indexOf` and evaluate fragments with `vm.runInContext` ([example](../../tests/frontend/unit/evidence-links.test.js#L9)), which binds them to the order and textual format.**Impact.**The effective version of a function is not evident when reading its first appearance; deleting or editing the wrong one is easy. Global status and text-extraction tests slow down re-use and screen changes.**Mejora.** Remove inactive definitions after comparing behavior. First separate pure logic of orders / evidence and API access; then main screen drivers. Use native ES modules or classic files with an explicit name space; maintain a small bridge for existing `onclick` during migration. Prove export functions or actual DOM behavior, not text-localized fragments. Do not enter an interface framework just to divide this file.

<a id="p2-worker-de-validación-con-límites-poco-explícitos"></a>
### P2. Validation worker with unexplicit limits

**Evidence.**[`validate-asertions/main.py`](../../api/validate-asertions/main.py#L1) combines log and configuration of the validator, administrative API, LIGHT listeners and chain, router / search, LLM and publication. [`validate_payload_v2`](../../api/validate-asertions/main.py#L452) blends evidence preparation, audit hash, called LLM, response interpretation and grounding. The use of `AI_PROVIDER`, `VALIDATOR_TYPE`, `ai_validator` and global configuration complicates running the case of isolated use.**Impact.**A validation mode modification can touch input, decision and output at once. It is difficult to reuse the same validation process from Kafka and chain.**Mejora.** Extract a `validate_assertion` with search-injectable units and LLM, and a typed result that both inputs adapt. Keep the grounding in `common/utils/evidence.py`, which is already shared. Separate administration / registration only when working on these flows.

<a id="p2-administración-llm-mezcla-políticas-de-recomendación-y-aplicación-de-configuración"></a>
### P2. LLM Administration blends recommendation policies and configuration application

**Evidence.**[`admin/main.py`](../../api/admin/main.py#L1) contains quotas and customers, validators discovery, persistence and application of LLM configuration, OpenRouter catalog and recommendation calculation. `build_deployed_recommendation` ([505 line](../../api/admin/main.py#L505)) occupies some 113 lines. `generate-asertions` and `validate-asertions` repeat models and configuration update validators ([Generator](../../api/generate-asertions/main.py#L159), [validator](../../api/validate-asertions/main.py#L164)), although the extra fields of the validator have their own semantics.**Impact.**Configuration rules may differ between workers. The administrative module requires many units to be charged to test recommendations or quotations.**Mejora.** Move the pure calculation of recommendations to one local module and the operations of quotas to another. Share only the base contract and identical configuration validations; leave specific extensions on each worker. Do not try to unify all administrative endpoints.

<a id="p3-ruta-duplicada-en-gateway"></a>
### P3. Double path in gateway

**Evidence.**`GET /auth/is-admin` and `check_admin_status` are defined twice in [`gateway/main.py`, 282 and 342 lines](../../api/gateway/main.py#L282). Both are recorded in the same router included by the application ([480 line](../../api/gateway/main.py#L480)).**Impact.**The route and the OpenAPI scheme are ambiguous for maintenance and future modifications, although today both bodies seem equivalent.**Mejora.** Keep a single definition and add a simple method / route uniqueness check to the gateway tests. It's a small correction, not a refactorization project.

<a id="plan-de-implementación-ordenado"></a>
## Ordered implementation plan

| Orden | Specific delivery | Output check |
| --- | --- | --- |
| 1 | Freeze event / state contracts and case of reattempt of orders. Remove `process_kafka_message` and common validation application handlers without changing payloads. | LIGHT and BLOCKCHAIN tests with duplicates, off-order events, validator error and terminal transition; same Kafka / Mongo scheme visible. |
| 2 | Centralize reservation / consumption of quotas in `admin`, with conditional writing and idempower, and migrate customers. | Two competing applications do not lose increases or exceed the limit; retrying the same operation does not charge twice. |
| 3 | Continue `news-chain` cursor and separate decoding / publication by event. | Reboot and partial failure reproduce pending without duplicating effects. |
| 4 | Divide `search_evidence` by plan, execution and response using `app/`. | `LOCAL`, `EXT_OFFICIAL_FIRST`, `EXT_ONLY_OFFICIAL`, cache and evaluation traces cases retain contract and expected results. |
| 5 | Remove overwritten JS functions; extract pure logic from orders / evidence and then screens. | Tests call actual modules; navigation, polling, filters and evidence representation work in IU tests. |
| 6 | Extract case of validator use and pure administration policies. Solve the double path of the gateway. | LIGHT / chain inputs produce the same domain result; LLM configuration and recommendations maintain their contracts; no duplicate routes. |

Each delivery must be a small and reversible change. Before moving code, set the corresponding observable contract with evidence; then compare the results of the existing API, front and evaluation tests. The [`tests/run-local-regression.sh`](../../tests/run-local-regression.sh#L1) script covers an important part of the API / front area, but excludes several integrations: the verification of Kafka, Mongo, IPFS and chain requires specific test environments or double.

<a id="límites-y-criterios-para-evitar-sobreingeniería"></a>
## Limits and criteria for avoiding overengineering

- Do not divide files by length only: `source-router` and the Solidarity contract contain consistent responsibilities. The priority is based on coupling, duplication and operational consequences.
- Do not move specific rules of a service to `common` for comfort. Share only contracts or algorithms actually used by several services; keep business logic close to the data owner.
- Do not redesign all Kafka events or the persistence model at once. To maintain the external contract and migrate one transition at a time.
- Do not replace the front or change the framework as a modularity requirement. Modules and behaviour tests are sufficient for the observed problem.
- The review is static. Especially in the concurrence of quotas and block recovery, the proposed tests must confirm the behavior before closing each finding.
