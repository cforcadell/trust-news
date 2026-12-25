<a id="plan-de-implementación-visor-local-de-órdenes-de-evaluación"></a>
# Implementation plan: local viewer of evaluation orders

**Historical Plan in phases, not current acceptance status.**The current contract is in [benchmark-viewer-contract.md](../../tests/benchmark-viewer-contract.md); kind control of 22-12 and pending development work are in [v0.0.14](../../releases/v0.0.14.md). Prod follows OFF / WARM.**Updated:**2026-10-01**Global status:**implemented 0–6 phases; comprehensive verification with external services still pending.**Next operational step:** generate a new campaign with external services and capture COLD to review real data; human annotations remain to be decided.

<a id="objetivo-y-decisiones-cerradas"></a>
## Objective and closed decisions

Build a `web_classic` independent front to visually diagnose **orders already saved** by `llm_benchmark` / `evaluation.pipeline` evaluation. Navigation: → campaign replay / order → Generate Assertions → assertion → validator → Source Router → Evidence Search → delivery of → evidence LLM / → citations consensus. Each module opens a table and allows you to reach the original observation.

- Only new artifacts that comply with the contract defined in the 0 phase shall be allowed. The historical lots and the SQLite index shall not be migrated.
- The viewer will read of completed or saved orders, without live follow-up, publication of orders or calls to suppliers.
- Future evaluation traces will save the **all** text from chunks, including those discarded. This capture shall be limited to the evaluation mode and the format shall be versioned.
- No authentication or user management for this local / tunnel view.
- Automatic checks will never present an inference as fact: `PASS`, `FAIL`, `PARTIAL`, `NOT_EVALUATED` and `SKIPPED` must keep different meanings. Valid citation means identity / eligibility, not semantic support.
- An order may have several statements and validators; Generate Assertions is a **stage by**order. Router and subsequent stages are represented by assertion / validator, as observed.**Architecture chosen:** independent front with HTML / CSS and native JavaScript modules, served by a small local Python server of reading only to indexe campaigns and deliver views by order. A front-end unit installation is avoided and the viewer works without a network. The server will read files under a set-up device root, without altering manifest, orders or results. `analysis.json` can be used as a derivative summary, but the detail will be built from the versioned artifacts. Any human notation, if incorporated, will be kept apart from the original artifacts.

<a id="contrato-visual-y-reglas-comunes"></a>
## Visual contract and common rules

The chain must show state, count of findings and observed cause of each node. Colors: green `PASS`; red `FAIL`; amber `PARTIAL`; grey `NOT_EVALUATED` / `SKIPPED`. The color will be accompanied by text and icon. A one-stage failure does not automatically color as a failure all subsequent stages: the dependence and the state of each one is shown.

The links between views will use campaign, order, assertion, validator, `run_id`, query, URL, `source_id`, `chunk_id` and `context_id`. Source IDs are local to each response: different validation sources will never be joined just by matching in `source-1`.

A search served from cache will show the plan and the result cached with **not tag run in this** order. Router `FRESH`, `STALE` and `MISSING`, reused route, injected routes and omitted search should be distinguished. The view will not rebuild missing results from logs or invent applied consultations.

<a id="fases-y-criterios-de-cierre"></a>
## Closing factors and criteria

<a id="fase-0--contrato-y-caso-de-referencia--completada"></a>
### 0 phase - Contract and case reference · Completed

- [x] Define a versioned scheme for the order diagnostic trail, linked to the existing `evaluation-result-v1` or its successor. Include identity, provenance, stages, status, observations and `missing_reason`.
- [x] Define campaign / repetition / order / assertion / validator ratio and how incomplete or error orders are represented.
- [x] Separate observation, automatic check and human notation. Specify which fields are mandatory, optional and `NOT_EVALUATED`.
- [x] Prepare a small order fixture with two statements, two validators, a cached route, a download failure, selected / discarded chunks and an invalid quote.
- [x] Document the contract and update this plan with final routes, version and decisions made.

**Close:** an example device is valid against the contract and allows to travel the entire chain, including data gaps, without consulting services.

<a id="fase-1--índice-local-y-primera-navegación--completada"></a>
### 1 phase - Local index and first navigation · Completed

- [x] Create the project separate from the front and your local artifact reading server.
- [x] List campaigns, orders saved and repetitions; show status, date, dataset, number of claims, validations and errors.
- [x] Open → order by asserting → validator and draw the chain of modules with existing states; open the JSON of each stage from your panel.
- [x] Read files on demand; show format errors or broken references without tumbling the entire campaign.

**Close:**the 0 phase fixture mounted as a new campaign is run through HTTP without external services. The viewer does not modify artifacts.**Implemented:**`tests/evaluation/viewer/server.py` indexes campaign folders and serves diagnostics and devices on demand; `static/index.html`, `app.js` and `style.css` allow you to select campaign, order, assertion, validator and stage, see states, checks and JSON. A poorly formed diagnostic file appears as a mistake without hiding the other orders. A reference to an absent device shows error when opening it.**Verified:** 9 contract / server tests pass; `node --check` and Python syntactic compilation pass. Current limitation: the interface has not yet been tested in real browser and the runner does not yet issue `order-diagnostic-v1` diagnoses; the 2 phase will begin that integration. Local command: `PYTHONPATH=tests python3 -m evaluation.viewer.server --artifacts-root tests/data/evaluation/artifacts`.

<a id="fase-2--diagnóstico-de-generate-assertions--completada"></a>
### 2 phase - Generate Assertions Diagnosis · Completed

- [x] Capture in the evaluation trail, by order, original text, effective generator configuration, times, number of attempts, scheme repairs, structured result and summary errors; do not save raw response from the supplier.
- [x] To represent all expected and generated claims, including omissions, duplicates and extra claims. Record matching and score as *heuristica*.
- [x] Extend the revised dataset annotations to allow for the fragment of origin and, if there are, category, theme, type of evidence and expected context.
- [x] The original text / statement table is divided. Text detail, `categoryId`, `topic_code`, `evidence_kind`, entities, places, jurisdiction, time, `origin`, trust and `search_hints`.
- [x] Determinist checks of the presence of dates / figures / negations / entities and correspondence of annotated fields. Semantic fidelity remains `NOT_EVALUATED` without human review.

**Close:**is detected an omitted statement, an extra one and a loss of temporal context in the fixture of evidence, and each finding links to its observation. The stage is shown only once in order.**Implemented:**`tests/evaluation/viewer/build.py` creates `<parent_run_id>-viewer.json` for `--publish` and `--order`; the latter copies the order to the campaign directory. The builder retains all the statements generated, intertwined with an explicit heuristic and compares figures, dates, negations, category, theme, type of evidence and annotated context. `api/generate-asertions/main.py` encloses model metadata, temperature, structured attempts, repair, duration and typed error when `EVALUATION_CAPTURE_GENERATION=true`; `api/news-handler/main.py` keeps them out of the published document. `datasets.py` supports `source_excerpt`, `expected_topic_code`, `expected_evidence_kind` and `expected_context`. The interface adds expected / generated table and context detail / queries.**Verified:**focused tests of builder and worker pass; offline import of a saved order issued a valid diagnosis with 3 statements and 9 validations. The runner ended with 1 code for technical errors present in that order, not by the viewer.**Limit:** recorded attempts count initial structured calls / repair; internal transport reattempts are not exposed. Without the capture variable, model comes from the document and the times / attempts remain `null`. Semantic fidelity requires review.

<a id="fase-3--diagnóstico-de-source-router--completada"></a>
### Phase 3 - Source Router Diagnosis · Completed

- [x] Instrument the evaluation mode to keep search of discovery, supplier, URLs returned, deduplicated domains, classified, rejected and selected candidates, with individual motive of each discards.
- [x] Save cache status and provenance, previous / recalculated route and rating score breakdown for each candidate. In cache, distinguish current decision of historical diagnosis stored.
- [x] Table by domain with type, authority, jurisdiction, score, position, motif and comparison with `acceptable_domains` when they exist.
- [x] Present `NOT_EVALUATED` for domain correction without revised notation; show separately the absence of domains and classification failures.

**Close:**an order allows to explain what was sought, what domain was recovered, why it entered or left and if a route was reused.**Implemented:**after user authorization, `api/source-router/app/service.py` adds optional observation without replacing the algorithm: each search records query, supplier, URLs and discards via empty URL, invalid or duplicate domain; the classification retains its fields, eligibility, individual motif and score terms. `evaluation_trace.py` calculates explanations of eligibility and ranking only reading (base, language bonus, limit and absence of profile). The fallback informs if the profile is missing, expired, does not fit into theme / type or does not exceed eligibility; preserved candidates from an earlier route and the type of soda error are recorded. `source_routes.py` only links this trace with `X-Evaluation-Run-ID` and distinguishes planned, executed, fresh route, failed refreshment and historical origin of diagnoses. The view shows URLs tables, classifications, components and ranking, in addition to the domains noted as acceptable. If an observation function fails, Router retains the decision and records `trace_error_type`.**Verified:**30 Router tests pass, including search / deduplication, rejection by jurisdiction, score, fresh cache, ranking limit, absent profile, fallback and observer failure. 17 validator tests pass, including evaluation header only in LIGHT. The integrated Router suite, validator, Evidence Search and viewer adds 83 approved tests; `node --check` and `git diff --check` pass. Chrome headless opened the Router panel with six tables, URL and `SELECTED` decision, without rendering error. The fixed versions of `pycountry`, `web3` and `base58` were installed in the `.venv` to run the tests; `hexbytes` came as a dependence on `web3`.**Limits:** a `FRESH` route does not run new discovery and the cached document does not retain URLs or historical motives per candidate; the interface shows `NOT_EXECUTED_CACHE` and only the recalculated ranking on current profiles. A domain without valid classification has `NO_VALID_CLASSIFICATION` motive, no individual semantic cause of LLM. No new campaign against external suppliers has been launched from this environment.

<a id="fase-4--diagnóstico-de-evidence-search-y-chunks--completada"></a>
### Phase 4 - Diagnosis of Evidence Search and Chunks · Completed

- [x] Save by query **really realized** supplier, mode, filters, URLs received, duplicates, discards by policy / limit and error or empty result. To point out plans not implemented by limit or cache.
- [x] Save by URL download, `fetch_status`, length, document type, relationship to origin, number of chunks and contexts; keep URL even if download fails.
- [x] Save in evaluation artifacts the text of all chunks and the breakdown of score (lexic value and each bonus), position, signs, selection, reason for discards and resulting context. Keep the chunk → context → source ratio.
- [x] URLs table; when opening a URL, adjustable chunk table with expansible and highlighted text from the selected. Indicate limits per source / global, overlapping windows and non-citable fragments.
- [x] Show the data reference evidence next to what is recovered when it exists; do not declare semantic support from lexic coincidence.

**Close:**for any recovered source can explain which queries and filters brought it, how many chunks produced and why the contexts delivered were selected.**Implemented:**`api/evidence-search/main.py` records in evaluation the actually executed consultations, supplier / filters, URLs returned, duplication / limit, policy discards, typed errors, empty results, cache status, effective limits, download, content type and failure. `chunk_ranker.py` retains lexic score and signal bonuses; `chunker.py` records the decision of each window (selection, overlap, minimum length, limit). Each `evaluation_chunks` includes full text, index, range, signals, breakdown, selection and `context_ids`. The validator spreads the evaluation ID to Evidence Search with `EVALUATION_CAPTURE_PIPELINE=true`. The IU has queries / URLs, downloads, chunk-table and text / expansible contexts; it shows the references entered in the dataset.**Verified:**16 Evidence Search tests pass, including capture of selected and discarded chunks, context relationship, evaluation header, cached result and exclusion of the extra text from the shared cache; 10 tests of the viewer pass and one is omitted due to lack of `jsonschema` in `.venv`; validated JS syntax.**Limits:** a cached response cannot rebuild discarded chunks, so `NOT_RECORDED_ON_CACHE_HIT` indicates; to analyze them you have to activate `EVALUATION_CAPTURE_COLD=true` on the validator and `EVALUATION_ALLOW_COLD=true` on Router and Evidence Search. The page chunks whose download fails or is disabled do not exist; URL and cause is preserved. The bonuses explain ranking, not semantic relevance.

<a id="fase-5--entrega-llm-citas-y-consenso--completada"></a>
### Phase 5 - Delivery, LLM, citations and consensus · Completed

- [x] Compare registered hash recovery and input of the validator; represent absence of hash as `NOT_EVALUATED`.
- [x] Join the **evidence of that** validation by (`source_id`, `context_id`), showing contexts delivered, cited and rejected. Distinguish non-existing ID, non-citable context, no valid quote and quote.
- [x] Show model, version, original / effective verdict, errors, time, grounding and degradation motive to `UNKNOWN`.
- [x] Show votes, abstentions, errors, weights and reason for consensus against the expected result.
- [x] Add filters by stage, finding code, case, repetition and validator; comparison of repetitions of the same claim.

**Close:**an invalid quote is located in the correct text / context and can be followed up to the verdict and consensus.**Implemented:**`build.py` compares recovery / delivery hashes and emits only `PASS` when both exist and match. The diagnosis of citations uses only the contexts given in this validation; it distinguishes non-existing source, non-existing context, non-citable context and eligible quotation, and retains the reasons for the audit. With `EVALUATION_CAPTURE_PIPELINE=true`, `validate-asertions` sends Kafka the original IDs declared by LLM as `evaluation_citation_trace`; `news-handler` keeps them in the order and `orders.py` passes them to the snapshot. This trace does not change grounding or the public document. The LLM view shows supplier / model, configuration, time, original / effective verdict, grounding and errors. Consensus is summarized from `assertion_results`: vote, weight, abstentions, errors, reason and distribution; it does not duplicate the long texts of `details` in the snapshot. Case, repeat, validator, module and code filters; comparison on demand of the same case / validator between campaign orders.**Verified:**4 building tests cover invalid quote by source / context, non-citable context, `UNKNOWN` degradation, original IDs and vote summary. The offline import of a real order issued 9 validations and three votes for a consensus; it ended `COMPLETED_WITH_ERRORS` by existing validation errors (CLI code 1). Syntax JS / Python validated.**Limits:** the previous orders or without the capture option may lack original IDs rejected; the viewer uses the audit available and declares the hole. Citation identity does not show semantic support. The comparison uses the case heuristically matched and does not group unmatched statements.

<a id="fase-6--revisión-final-y-operación--completada-alcance-disponible"></a>
### Phase 6 - Final review and operation · Completed (available scope)

- [x] Valid a complete campaign and a technical failure order; review `SKIPPED`, `NOT_EVALUATED`, cache and partial results.
- [x] Documenting start command, artifacts structure, diagnostic limits and how to regenerate a campaign with detailed traces.
- [x] Check extensive tables, keyboard navigation, state contrast and long text display.
- [x] Decide on human annotations: your writing is different until the user confirms it; no original artifact is modified. The proposed format maintains order, author / date, label, note and exact reference.
- [x] Update this plan and `docs/tests/evaluation.md` with routes, executed checks and real limitations.

**Close:**the viewer starts locally with a documented command and allows to complete a order review without going to service logs.**Review and operation:**`docs/tests/evaluation.md` documents boot, order import, capture variables and limits. Chrome headless opened a campaign generated by offline import of a real order with 9 validations, sailed by Evidence Search, Dates and Consensus and loaded the comparison. The presence of 3 summary votes was found and the case remains technical failures in the report; the import process returns 1 code by `COMPLETED_WITH_ERRORS`, but the snapshot was issued and the viewer opened it. The interface clears the loop of observations and chunk texts to expand them, adds symbol and text to the state color and visible focus on controls.**Verified:**at the initial closure of this phase passed 35 focused tests and one was omitted due to the absence of `jsonschema`; `node --check` and Chrome headless confirmed no errors. The Router / Validator units were then installed, phase 3 was completed and integrated verification achieved 83 approved tests.**Existing limits:** has not been implemented a new campaign against external services. The writing of human notes differs until confirmation is available. The browser with screen reader has not been manually tested.

<a id="decisión-pendiente-que-no-bloquea-las-fases-06"></a>
## Unbound decision not to block 0–6 phases

**Manual Annotations:** recommended for marking incorrect extraction, invented context or irrelevant evidence when gold data are missing. It has not yet been confirmed if the user wants to write these notes. The interface and contract will distinguish from the beginning automatic observations and human judgment; writing will be a further extension if approved.

<a id="registro-de-avance"></a>
## Progress record

Update this section **when each phase is completed or when a** decision is changed. Do not mark a complete phase until you meet your closing criteria. In each update record date, files touched, check run, limits and next step. Keep the original artifacts immutable.

| Date | Phase | Status | Changes and verification | Next step |
| --- | --- | --- | --- | --- |
| 2026-10-01 | Plan | Completed | Proposal divided into phases; no implementation. | Phase 0: contract and fixture. |
| 2026-10-01 | 0 | Completada | `order-diagnostic-v1` documented in `docs/tests/benchmark-viewer-contract.md`; scheme, reference validator and fixture in `tests/evaluation/viewer/`. 7 focused tests pass. The runner still doesn't emit this artifact. | Phase 1: local server and navigation interface for saved diagnoses. |
| 2026-10-01 | 1 | Completada | Python and independent IU server without front dependencies; navigation and JSON on demand. 9 focused tests and syntax JS / Python pass. No real browser test yet. | Phase 2: capture and diagnose Generate Assertions. |
| 2026-10-01 | 2 | Completada | Snapshot issued by `--order` / `--publish`; optional worker trail, gold notes and generation table. 10 focused tests pass; real offline import generated valid snapshot (3 claims, 9 validations). | Phase 3: record and show decisions of Source Router. |
| 2026-10-01 | 3 | In progress | Aditive race and domain table; lack of internal instrumentation of discovery / ranking. Automatic review refused to replace `resolve`; Router / Validator tests blocked by `pycountry` / `hexbytes` absent in `.venv`. | Complete independent phases and review specific alternative for Router. |
| 2026-10-01 | 4 | Completada | Optional capture of actual queries, URLs, downloads, all chunks and window decisions; IU with adjustable table and expansible context. 16 tests of Evidence Search and 10 of the viewer pass; an optional test omits `jsonschema`. | Phase 5: delivery, citation, LLM and consensus. |
| 2026-10-01 | 5 | Completada | Validation-linked dates, optional trace of original IDs, hashes, LLM, summary consensus, filters and comparison between repetitions. 4 build and smoke offline real tests (9 validations, 3 votes) pass; CLI returns 1 for previous order errors. | Phase 6: operation and final review. |
| 2026-10-01 | 6 | Completed in available scope | Guide in `docs/tests/evaluation.md`, focus and text next to color, long text render. 35 focused tests pass (1 omitted); Chrome headless sailed a real imported campaign and comparison. Human notes deferred due to lack of confirmation. | Resolve Router 3 phase and check fresh campaign with available services. |
| 2026-10-01 | 3 | Completada | After authorisation: additive contact / URLs, classification, rejection, ranking, cache and fallback. 30 Router, 17 validator and 83 integrated tests pass; Chrome headless shows new tables. | Generate new campaign with external services and COLD capture; manual notes pending decision. |

<a id="puntos-de-partida-en-el-repositorio"></a>
## Starting points in the repository

- `docs/tests/evaluation.md`: existing modes, artifacts, metrics and offline analysis.
- `tests/evaluation/core/models.py`, `orders.py`, `artifacts.py`: Validation, order import and persistence.
- `tests/evaluation/pipeline/analyze.py`: current checks and states.
- `api/generate-asertions/main.py`, `api/common/models/protocol_models.py`: generation and fields of claims.
- `api/source-router/app/service.py`, `ranking.py`, `models.py`: queries, cache, classification and ranking.
- `api/evidence-search/main.py`, `app/chunk_ranker.py`, `app/chunker.py`: search, download, ranking, windows and chunk metadata.
- `docs/tests/benchmark-viewer-contract.md`, `tests/evaluation/viewer/order-diagnostic-v1.schema.json`, `tests/evaluation/viewer_contract.py`: formal contract, reference rules and fixture for the viewer.
