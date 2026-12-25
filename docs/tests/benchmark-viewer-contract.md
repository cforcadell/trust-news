<a id="contrato-de-órdenes-para-el-visor-order-diagnostic-v1"></a>
# contract of orders for the Viewer (`order-diagnostic-v1`)

This contract defines **a diagnosis by order and resuscitation saved**. The Viewer reads the diagnosis as a navigation index and uses the original artifacts to open complete data. It does not apply to direct executions without `order_id`, nor does it transform old campaigns.

0 phase files:

- Schemes: `tests/evaluation/viewer/order-diagnostic-v1.schema.json`.
- Identity and reference validation: `tests/evaluation/viewer_contract.py`.
- Self-contained sample: `tests/data/evaluation/resources/viewer-fixtures/order-diagnostic-v1.json`.

Executions `--publish` and imports `--order` published `<parent_run_id>-viewer.json` with `<parent_run_id>-order.json` and `<run_id>.json` existing. The route will be solved **inside the campaign folder**; `artifact_refs` contains routs concerning that folder. `tests/evaluation/viewer/build.py` writes the JSON The fixture illustrates the contract: its relative routs are examples and do not correspond to real order files.

<a id="identidad-y-cardinalidad"></a>
## Identity and cardinality

`identity` includes `campaign_id`, `dataset_id`, `order_id` and `repetition` (from 1). `parent_run_id` is optional: it exists in the `--publish` flow, but may not be available when importing a local order. `artifact_refs.order` points to the original order and `artifact_refs.results` sets each `run_id` with its result file.

`order.generation` appears **once by** order. `order.assertions[]` contains all the statements generated, including those that do not marry the dataset. `validations[]` contains one input per (`assertion_id`, `validator_id`), with unique `run_id`; each `run_id` must be shown exactly once in `artifact_refs.results`. An unvalidated claim remains in `order.assertions[]` without `validations[]` entry. If the order fails before generating statements, both lists may be empty and `order.generation` explains the failure.

`source_id`, `chunk_id` and `context_id` live **within a** validation. It is valid that two validations have `source-1`; they do not necessarily represent the same URL. A citation is only resolved against the contexts given in the same validation. `checks[].observation_refs` uses absolute JSON pointers to the diagnosis and serves to jump from finding to observation.

<a id="etapas-y-estados"></a>
## Stages and states

Each stage has `execution_status`, `assessment`, `observations` and `checks`:

| Campo | Values | Meaning |
| --- | --- | --- |
| `execution_status` | `COMPLETED`, `FAILED`, `SKIPPED`, `NOT_RECORDED` | What happened in the execution. A cache reading may be `COMPLETED` even if no new search was made. |
| `assessment` | `PASS`, `FAIL`, `PARTIAL`, `NOT_EVALUATED`, `SKIPPED` | The result of the available checks. Control the color of the node. |
| `missing_reason` | Mandatory text for `NOT_EVALUATED` and `SKIPPED` | It explains why there is no trial or why the stage was omitted. |
| `observations` | Subject matter | Data actually collected; its structure depends on the stage and can grow without changing this version. |
| `checks` | List of `{code,status,detail,observation_refs?}` | Automatic trials based on observations. There may be overrun and failed checks. |

`NOT_RECORDED` indicates a catch lagoon. `SKIPPED` indicates a stage that was deliberately not executed. `NOT_EVALUATED` allows to show observations without affirming its correction. The lack of `acceptable_domains` leaves the Router quality in `NOT_EVALUATED`, even if the domains are known. Citing a valid pair (`source_id`, `context_id`) test identity and eligibility; semantic relevance or support requires revised references or human notation.

The stages of each validation are `router`, `evidence_search`, `handoff`, `llm`, `citations` and `consensus`. Their comments may include:

| Etapa | Planned comments |
| --- | --- |
| Generate Assertions (`order.generation`) | Configuration, attempts / repair, expected / generated statements and matching. |
| Router | Root / cache status, discovery consultations, URLs, candidates, classifications, discards and score breakdown. |
| Evidence Search | Plan and consultations actually executed, filters, URLs, downloads, full chunks, broken score and contexts. |
| Handoff | Hash recovered and hash input of the validator. |
| LLM | Configuration, times, summary error, original and effective verdict. |
| Citations | The parties referred to above, the context given, eligibility and the reason for the rejection. |
| Consensus | Votes, weights, abstentions, errors, verdict and decision code. |

A `FRESH` route presents the cached decision and marks that the **discovery query was not executed in that** order. The same applies to Evidence Search with `cached=true`: the plan consultation may be shown, but `executed=false`. A deleted URL or chunk is recorded with motive; the text of all chunks is left in the evaluation track, even if it was not selected.

<a id="observaciones-juicios-y-anotaciones"></a>
## Observations, trials and annotations

`observations` retains the view; `checks` contains automatic conclusions. No human assessments are written in the original artifact. If the manual notes are approved, they will live in a versioned side file, referring to `order_id`, `run_id` and a JSON pointer. This format will be decided in the 6 phase.

The evaluation devices may contain news and chunks. The viewer shows them as text, never as executable HTML. The detailed capture is activated only in evaluation; the scheme does not require complete prompts, raw responses of the provider or credentials. Hashes and error codes allow for the diagnosis of delivery and failure without such data.

<a id="validación-de-la-muestra"></a>
## Validation of the sample

From the root of the repository:

```bash
PYTHONPATH=tests python3 -m pytest tests/evaluation/test_viewer_contract.py -q
```

The sample covers two statements and two validators, one reused `FRESH` route, one failed download, chosen and discarded chunks, a result of Caught Evidence Search, a non-existing `source_id` citation and a `NOT_EVALUATED` stage. The evidence also checks invalid cross-references.

<a id="captura-por-orden"></a>
## Order capture

The `evaluation` order is fixed with `evaluation-context-v1` version, `OFF` level, `SUMMARY` or `FULL`, `WARM` or `COLD` cache and execution identifier. The default is `OFF`. The configuration travels through the Kafka correlations and messages; `news-handler` rejects a response that states a policy other than that of the saved. An old message without politics is interpreted as `OFF`. The capture requires an identity authorized by the server; `FULL` requires private and available `EVALUATION_ARTIFACT_ROOT` before accepting the order. The failed capture does not change the verdict, and its manifesto indicates `NOT_CAPTURED`, `TRUNCATED` or `COMPLETE`.

Functional data retain verdict, states, errors, evidence recovered and used, verified citations, selected domains, search policy, model, use LLM and visible times on all three levels. `OFF` eliminates `evaluation_trace`, `evaluation_citation_trace`, `provider_trace`, `retrieval_summary`, `evaluation_chunks` and `chunks_metadata` from Kafka and from ordinary persistence. `SUMMARY` retains compact counts, states and metrics. `FULL` writes the detail in private artifacts with SHA-256 hash and verifiable references; Kafka and Mongo receive a manifesto, not the mass text. The current limits are 8 MiB per artifact, 32 MiB per validation and 128 MiB per order, with 30 days declared retention. The availability of the volume sharing and its erasing should be checked operationally before using `FULL` in a real environment.

Generate Assertions retains metadata of provide, model, temperature, version, duration, state, type of error, number of statements, repair and structured calls when the level requests capture. No prompts, raw answers, or credentials. If the capture was not active, the viewer should indicate that the trace was not recorded.

Additional entries in a case may include `source_excerpt` (`news` text), `expected_topic_code`, `expected_evidence_kind` and `expected_context` with lists of entity names, places and time values, plus a partial jurisdiction. The matching of claims and the detection of lexic losses are explicit approaches; they do not certify semantic fidelity.

<a id="captura-disponible-desde-la-fase-4"></a>
## Capture available from 4 phase

With `FULL` per order, the validator sends the evaluation context to Router and Evidence Search. In a fresh response, `evaluation_trace.query_execution` records plan / status of each request, provide, filters, URLs and decision on duplication or limit; `policy_drops` identifies discards by official type. `evidences[].evaluation_chunks` contains the chunks extracted, including those not selected, with text, score, position, decision and `context_ids`. This detail is left in the private artifact; the shared cache does not keep it.

The capture of chunks requires fresh search and correct text download. With cache `WARM`, `chunk_detail=NOT_RECORDED_ON_CACHE_HIT` and `query_execution=[]`; the discarded chunks cannot be rebuilt from the shared cache. The order can request `COLD` if Router and Evidence Search have `EVALUATION_ALLOW_COLD=true`; for direct executions use `--cache COLD`. A failed download retains URL, status, error and type of content when available. The score does not certify semantic support.

<a id="citas-y-consenso-fase-5"></a>
## citations and consensus (5 phase)

With `FULL`, the validator retains `evaluation_citation_trace` as a private device with the original `source_id`, `context_id` and `supports` declared by the LLM and audit codes. The snapshot resolves each pair against the contexts delivered **in that validation** and distinguishes non-existing source, non-existing context and non-citable context. In unprocessed orders use the standard citations and the available audit; a rejected citation whose original ID does not persist can be left without individual detail. The consensus stage copies `assertion_results`'s motive, distribution and summary votes / weights, without replicating the full `details` texts.

<a id="traza-detallada-de-source-router-fase-3"></a>
## Detailed track of Source Router (3 phase)

`X-Evaluation-Run-ID` identifies an execution and only retains `OFF`. Direct calls must explicitly declare `X-Evaluation-Level: SUMMARY` or `FULL` and have server authorization. Prod only supports OFF / WARM and rejects SUMMARY / FULL / COLD. The response carries `evaluation_capture`; the detail of `evaluation_trace` is recovered from the authorized private device, without altering the persistent route. `cache_lookup` indicates `FRESH`, `STALE`, `MISSING` or `BYPASSED_COLD`; `planned_queries[]` separates planned consultation run and `query_execution[]` saves by call provider, URL returned, standard domain, decision (`RETAINED`, `DUPLICATE_DOMAIN`, `EMPTY_URL`, `INVALID_DOMAIN`) and typed error. `classification[]` retains type, authority, jurisdiction, coincidences, exact and component base score, eligibility and reasons for exclusion. `ranking[]` lists all route candidates with base, language bonus, final score, range or discard (`RANK_LIMIT`, `PROFILE_MISSING`). `profile_fallback_candidates[]` reports why each profile was reused or rejected, and `preserved_domains[]` separates retained candidates from a previous route.

A fresh cache route does not make a discovery in that order: `execution_detail=NOT_EXECUTED_CACHE`, `query_execution=[]`. The stored diagnostic lists are labeled `diagnostics_origin=stored_route`; their individual URLs and historical motifs are not rebuilt. The ranking shown is calculated with current profiles and retains `classification_components=NOT_STORED_IN_ROUTE` to not present an invented historical breakdown. A partial classification failure retains the domain with `NO_VALID_CLASSIFICATION`, without attributing an individual cause not observed to LLM.
