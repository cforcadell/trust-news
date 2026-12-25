# Shared Assermetry Evaluation

## Product evaluation scope

Assermetry is an Evidence-Based Verification Engine. Verdict accuracy is only
one proposed evaluation dimension. Source authority/quality, evidence
relevance/sufficiency, citation integrity, semantic grounding of justifications,
fact coverage and identification of nuances/disagreement need reviewed
references. User studies should measure research time, additional searches,
cost and latency against manual investigation and a general-purpose LLM with
Internet access under comparable tasks and budgets. These are future goals;
lexical matching and valid citation IDs do not demonstrate semantic support,
time saved or superiority. Generated justifications are not model internal reasoning.

Prod enforces OFF/WARM. SUMMARY/FULL/COLD and the viewer are authorized
development evaluation capabilities; a run ID alone leaves capture OFF.
Private FULL artifacts and their physical retention have separate operational
requirements. [Contract](benchmark-viewer-contract.md) ·
[kind control and limits](kind-evaluation-stabilization-2026-12-22.md).

## Test data layout

All test inputs and generated outputs live under `tests/data/<type>/`. Evaluation datasets are in `tests/data/evaluation/resources/datasets`; viewer fixtures are in `tests/data/evaluation/resources/viewer-fixtures`; campaigns and viewer-readable order diagnostics are in `tests/data/evaluation/artifacts`. Benchmark, frontend E2E, and historical statistics follow the same `resources` / `artifacts` split. Resources are versioned fixtures; artifacts are local, ignored output retained by run ID and must not be overwritten.

LLM Benchmark answers which validator model or configuration performs best. Pipeline Evaluation answers where Assermetry fails and which recorded observations support that attribution. Both use `tests/evaluation/core` for datasets, execution, evidence bundles, deterministic matching, artifacts, and LIGHT order publishing/polling.

The historical `tests/llm-benchmark/llm-benchmark.py` remains available for OpenRouter profile changes, SQLite history, estimated budgets, authentication, and restoration. Its new repetitions also export `repetition-NN/evaluation/<run_id>.json`. Public functions remain available in that script. Historical export works with the Python standard library only; URL and domain normalization is shared without loading search providers. V1 verdict aliases are normalized to `TRUE` or `FALSE` in evaluation artifacts.

## Runners and flags

Run these commands from the repository root with `PYTHONPATH=tests` (and `:api` when running tests). Both commands use the same flags unless a restriction below says otherwise:

```bash
python -m evaluation.llm_benchmark --dataset synthetic-population-v2 --validate-only
python -m evaluation.pipeline --dataset tests/data/benchmark/resources/cases/official-gold-v0 --mode full --publish --repetitions 3
```

| Flag | Meaning and accepted values |
|---|---|
| `--dataset ID_OR_PATH` | Dataset ID, JSON file, or directory. Repeat it to combine datasets. Required unless `--mode replay` supplies an artifact. Dataset IDs resolve in `tests/data/evaluation/resources/datasets` and root-level benchmark case resources; nested active or historical suites are selected by explicit file/directory path. |
| `--tag FAMILY:VALUE` | Repeatable AND filter. A selected assertion must match every tag across its case and assertion tags. Tags are non-empty `family:value` strings. |
| `--mode VALUE` | Execution mode: `full`, `gold-domains`, `gold-evidence`, or `replay`. Defaults to `gold-evidence` for LLM Benchmark and `full` for Pipeline Evaluation. |
| `--model PROVIDER:MODEL` | Repeatable direct validator configuration. Providers are `openrouter`, `gemini`, `mistral`, or `grok`; model must be non-empty. Required for direct execution, forbidden with `--publish` or `--order`. |
| `--temperature NUMBER` | Finite non-negative LLM temperature; default `0.0`. |
| `--repetitions INTEGER` | Positive runs for each selected assertion/configuration; default `1`. `--order` requires exactly `1`. |
| `--cache VALUE` | `WARM`, `COLD`, or `FROZEN`. Frozen modes require `FROZEN`; live modes accept only `WARM` or `COLD`. Omit it to select `FROZEN` for gold evidence/replay and `WARM` otherwise. |
| `--replay-artifact PATH` | `evaluation-result-v1` artifact used by `--mode replay`. The artifact must pass bundle integrity and dataset/case/expected identity checks. |
| `--order PATH` | Existing order JSON for offline `full` import. It performs no network or LLM calls and cannot be combined with models, cache, publish, counterfactuals, or repetitions other than one. |
| `--publish` | Runs the existing authenticated LIGHT pipeline with deployed validators. It requires `--mode full` and cannot be combined with models, cache, order, or counterfactuals. |
| `--base-url URL` | Backend used only by `--publish`; default `https://localhost:7443/backend`. |
| `--verify-tls` / `--no-verify-tls` | Enable or disable TLS verification for `--publish`; default false for local certificates. |
| `--result-timeout SECONDS` | Positive maximum wait for a published order; default `600`. |
| `--counterfactuals` | With live `--mode full`, also runs `gold-domains` when `acceptable_domains` exists and `gold-evidence` when `reference_evidence` exists. It is forbidden with `--order` and `--publish`. |
| `--router-url URL` | Source Router URL for direct live modes; default `http://localhost:8075`. |
| `--evidence-search-url URL` | Evidence Search URL for direct live modes; default `http://localhost:8074`. |
| `--prompt-file PATH` | Specific RAG prompt template. Only its hash is persisted; replay rejects a different template before an LLM call. |
| `--output PATH` | New artifact directory. It must not already exist. Defaults to a UUID directory below `tests/data/evaluation/artifacts`; with `--analyze`, it selects a new analysis directory. |
| `--analyze CAMPAIGN_DIR` | Analyze saved run and order artifacts offline, without publishing orders or calling services or models. Writes `analysis.json` and `analysis.md` below `CAMPAIGN_DIR/analysis` unless `--output` is supplied. |
| `--validate-only` | Validates datasets and tag selection without calling services or LLMs. |

Technical errors return exit code 1. A completed run with incorrect verdicts returns 0; use the report’s quality criteria rather than the process exit code as promotion evidence.

## Progress logs

Both evaluation runners emit line-oriented, secret-free progress records prefixed with `EVALUATION_TRACE`, mirroring the historical benchmark’s trace style. Each record starts with `phase=...` and may include identifiers, execution mode, cache mode, counts, durations, statuses, verdicts, exception types, stable diagnostic codes, and sanitized failure reasons. It never includes prompts, evidence text, credentials, provider request bodies, or raw exception bodies.

Direct execution emits `campaign.prepared`, `run.start`, Router/Retrieval stage start and completion (or injected/skipped state), `validator_input.prepared`, validation and grounding phases, `run.persisted`, metrics, root-cause, report, and `campaign.complete`. `--publish` additionally emits repetition, order publishing, polling, terminal-order, and order-import phases. Failures emit `run.failed`, `repetition.failed`, or `campaign.failed` with a stage, diagnostic code, exception type, and actionable sanitized reason. Authentication, publication, polling timeout, and terminal-order failures are distinguished. The same detail is retained in `manifest.json`, each affected run artifact, and the grouped `execution_failures` section of `report.json` and `report.md`, so one failed order is shown once even when it affects several cases.

## Direct evaluation examples

```bash
python -m evaluation.llm_benchmark \
  --dataset synthetic-population-v2 --mode gold-evidence \
  --model openrouter:MODEL_A --model mistral:MODEL_B \
  --repetitions 3 --tag lang:es

python -m evaluation.llm_benchmark --mode replay \
  --replay-artifact tests/data/evaluation/artifacts/BATCH/RUN_ID.json \
  --model gemini:MODEL_C

python -m evaluation.pipeline --dataset /path/to/case-v2.json \
  --mode full --model openrouter:MODEL --counterfactuals --cache WARM

python -m evaluation.pipeline --dataset /path/to/case-v2.json \
  --mode gold-domains --model openrouter:MODEL --cache COLD
```

The synthetic fixture checks arithmetic and abstention only. Its URLs are not factual sources and it must not be used to certify factual quality. `--publish` uses the existing `ASSERMETRY_*` credentials and quota handling. It evaluates deployed validators with their actual reputation; use the historical CLI to compare complete configuration profiles.

A RAG evidence validator is not sent to its LLM provider when Evidence Search completes without a citable context. It returns a deterministic `UNKNOWN` with `NO_CITABLE_EVIDENCE`; the viewer records the LLM stage as skipped, while preserving the retrieval response for diagnosis. In `LOCAL` mode Router is a required predecessor: if it returns no eligible domains, neither Evidence Search nor the LLM is called; the abstention is recorded as `ROUTER_NO_SOURCE`.

A direct pipeline case may include `pipeline_assertion`, which must validate as the existing `EnrichedAssertion` model, commonly copied from an order. Extraction is then `NOT_EVALUATED`. With several directly selected Pipeline validators, the existing consensus algorithm uses explicit reputation `1` and current RAG weights; artifacts identify it as `evaluation_models_equal_reputation`.

## Dataset v1 and v2

The compatible container is `id`, `news`, and `assertions`. V1 retains its fields and historical verdict aliases. V2 accepts `TRUE`, `FALSE`, or `UNKNOWN` and optional per-assertion references:

```json
{
  "schema_version": 2,
  "id": "my-resource-v2",
  "news": "Dataset-author-reviewed news text",
  "tags": ["lang:es", "topic:statistics"],
  "assertions": [{
    "id": "MY_CASE",
    "text": "Reviewed assertion",
    "expected_verdict": "TRUE",
    "required_terms": ["discriminating term"],
    "approximate_values": [{"value": 24.5, "tolerance": 0.5, "aliases": ["a quarter"]}],
    "acceptable_domains": ["ine.es", "ec.europa.eu"],
    "reference_facts": ["Reviewed reference fact"],
    "reference_sources": [{"id": "report", "url": "https://example.org/report", "relation": "SUPPORTS"}],
    "reference_evidence": [{"text": "Reviewed excerpt", "source": "report", "relation": "SUPPORTS"}]
  }]
}
```

This is a schema example, not a factual case. `reference_evidence.source` is an HTTP(S) URL or a `reference_sources` ID. Relations are `SUPPORTS`, `CONTRADICTS`, and `NEUTRAL`; neither relations nor gold verdicts are sent to a model. An explicit empty `reference_evidence: []` supplies zero evidence, while an absent field makes GOLD_EVIDENCE unavailable. Dataset authors review reference material; appearing in gold data does not imply official authority.

`approximate_values` declares reviewed numeric equivalences used by deterministic diagnostics. A generated assertion matches an annotation when it contains a number within `tolerance` or one of its `aliases`; no unannotated semantic equivalence is inferred.

`acceptable_domains` measures routing. Exact domains and their DNS subdomains match; another URL on the same domain can be valid. Domain recall measures coverage and does not require every acceptable domain for routing to pass.

## Tags

Tags are extensible `family:value` strings rather than closed enums. Suggested families are:

| Family | Example values |
|---|---|
| `lang:` | `es`, `ca`, `en` |
| `jurisdiction:` | `ES`, `EU`, `CAT`, `GLOBAL` |
| `topic:` | `politics`, `economy`, `statistics`, `health`, `science`, `technology` |
| `difficulty:` | `easy`, `medium`, `hard` |
| `temporal:` | `current`, `historical`, `time-sensitive` |
| `evidence:` | `official`, `multiple-source`, `conflicting`, `insufficient` |
| `expected:` | `decisive`, `unknown`, `abstention` |

When assertion filtering is used, the original news stays intact and only selected assertions are diagnosed.

## Modes and cache behavior

| Mode | Router | Retrieval | Validator |
|---|---|---|---|
| `FULL_PIPELINE` / `full` | Live service | Live service | Selected configuration, or deployment with `--publish` |
| `GOLD_DOMAINS` / `gold-domains` | Injected from acceptable domains | Live LOCAL strategy | Selected configuration |
| `GOLD_EVIDENCE` / `gold-evidence` | Skipped | Injected from references | Same bundle for every model |
| `VALIDATOR_REPLAY` / `replay` | Skipped | Injected from artifact | Selected model |

GOLD_DOMAINS injects `UNKNOWN` source type and authority: an acceptable domain is not assumed official. A single counterfactual repetition is controlled evidence, not a variability study.

`WARM` uses normal caches. `COLD` bypasses stored routes, forces discovery/classification, and bypasses Evidence Search cache reads. Set `EVALUATION_ALLOW_COLD=true` in both local services or they return HTTP 403. COLD does not delete global collections; newly computed results follow the ordinary write path. It does not use domain profiles as failed-classification fallback or reuse a stale route. In WARM, a reused stale route is recorded as a cache hit rather than a recomputation.

`FROZEN` requires gold evidence or replay and makes no Router/Search calls. Cache state records `router_cache_hit`, `evidence_cache_hit`, `route_recomputed`, and `evidence_recomputed`; `null` means unknown. The historical `--clear-evidence-cache` only clears Evidence Search and is not COLD.

## Evidence hashes and replay

`evidence-bundle-v1` computes SHA-256 over canonical JSON in original source/context order: source ID, URL, relation to origin, context ID, actual text hash, and citation eligibility. It normalizes Unicode NFC, line endings, outer whitespace, and scheme/host case while preserving internal whitespace and ordering. It computes text hashes from delivered text and never trusts an incoming `text_sha256`.

Evidence Search returns `evidence_bundle_hash` even on cache hits. The validator records `validator_input_evidence_bundle_hash` before prompt rendering. Evaluation compares both boundaries deterministically; old orders without an upstream hash remain `NOT_EVALUATED`, rather than reconstructing an assumed upstream value. The RAG renderer includes only citation-eligible contexts.

Replay verifies the bundle, rerenders the original context, verifies prompt and response-contract hashes, and rejects a different dataset, expected assertion, or prompt template before an LLM call. It never stores a complete prompt. Gold evidence supports an attribution in replay only when its bundle equals the bundle delivered to the validator.

## Metrics, root cause, and reports

Extraction uses the historical `required_terms` and category matching when available. Routing reports `acceptable_domain_found`, `domain_recall_at_k`, and `first_acceptable_domain_rank`. Retrieval reports results, fetch outcomes, citable contexts, reference-domain presence, and lexical fact coverage. Lexical coverage is an approximation, not semantic equivalence, and no LLM acts as judge.

Validation compares the effective verdict with `TRUE`, `FALSE`, or `UNKNOWN`. `UNNECESSARY_ABSTENTION` requires decisive annotated support or contradiction. Production `evaluate_evidence_grounding()` validates citation identity and eligibility, not semantic entailment.

Root cause is deterministic and conservative: differing boundary hashes produce `HANDOFF_EVIDENCE_MISMATCH`; extraction failure produces `EXTRACTION_ERROR`; invalid responses, citation failures, grounding failures, and technical failures use their corresponding codes. When an assertion and its delivered citable evidence both match an explicit `approximate_values` annotation but the validator returns `FALSE`, evaluation reports `VERDICT_EVIDENCE_CONTRADICTION`. A correct validator with an incorrect aggregate yields `CONSENSUS_ERROR`. Same-assertion, same-configuration, same-template counterfactuals can establish router or retrieval causes; sufficient frozen gold evidence can establish `LLM_WRONG_VERDICT` or `LLM_UNNECESSARY_ABSTENTION`. Otherwise the result is `UNDETERMINED`. Frozen evidence failures are never attributed to the router. Counterfactuals never cross datasets or repetitions.

The Viewer diagnosis separates the result of the check from its cause and impact by `origin`, `nature`, `severity` and `impact`. A domain deviation, taxonomy or gold configuration is an incidence of benchmarking and not an operating failure. Before inheriting `expected_verdict`, the pairing man checks determinist incompatibilities of figures, dates and negation; a `INCOMPATIBLE` match remains visible, but its validations and consensus remain `NOT_EVALUATED`. `accepted_evidence_kinds` allows to declare several equivalent classifications while maintaining `expected_evidence_kind` as a historical preference. If unusable sources cause a abstention in a decisive gold, the diagnosis attributes `RETRIEVAL_CAUSED_ABSTENTION` to recovery and does not label `UNKNOWN` as LLM error.

Each assertion/validator run has its own UUID and an `evaluation-result-v1` envelope with assertion, expected result, stages, cache state, timings, errors, metrics, and public provenance. Historical CLI exports also contain calculated metrics and root cause, including `NOT_EVALUATED` handoffs for old orders. Direct service experiments send and log `X-Evaluation-Run-ID`.

A campaign directory contains `manifest.json`, one `<run_id>.json` per completed call, `report.json`, and `report.md`; `--publish` also writes its order. JSON writes are atomic. Interrupted campaigns retain completed runs and a `RUNNING` manifest. Existing campaign directories are never overwritten. Artifact writing filters credential-like keys and never persists provider exception bodies or raw metadata.

LLM reports group by configuration and mode, including accuracy, verdict distribution, grounding, citations, abstention, invalid responses, errors, latency, and provider-reported tokens. Direct-call cost is `null`; historical estimates remain in the historical benchmark. Pipeline reports count assertion/repetition units rather than validators or counterfactuals. Generated assertions without a gold match are retained as `OBSERVATION_ONLY`: their validations and technical errors remain visible, while they are excluded from accuracy and end-to-end denominators. A GOLD-only campaign has no end-to-end pass count, and root-cause counts need not sum to case totals.

## Offline per-validation analysis

Analyze an existing campaign, including a campaign left `RUNNING` by a reporting failure:

```bash
PYTHONPATH=tests python3 -m evaluation.pipeline \
  --analyze tests/data/evaluation/artifacts/CAMPAIGN_ID
```

This creates `analysis/analysis.json` and `analysis/analysis.md` without changing the original manifest, run artifacts, orders, or reports. The analysis directory must be new; use `--output PATH` to select another new directory. The same flag is available from `evaluation.llm_benchmark`. It reads only recorded observations, so it needs no credentials, services, provider access, or `pydantic`.

Each validation reports extraction, selected domains, retrieved URLs and fetch outcomes, citable contexts, recorded evidence handoff hashes, cited source/context IDs, verdict, production grounding audit, consensus, and sanitized provider HTTP status when available in a saved order. The JSON includes stage statuses and findings; Markdown includes a campaign table and one section per validation. Missing `acceptable_domains` means routing correctness is `NOT_EVALUATED`, although selected domains remain visible. Missing reference sources/facts means source relevance is `NOT_EVALUATED`; citation identity and eligibility do not establish semantic support. Missing evidence boundary hashes leave handoff `NOT_EVALUATED`.

## Tests without real providers

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tests:api python -m pytest \
  tests/evaluation tests/llm-benchmark/test_llm_benchmark.py \
  tests/api/test_source_router.py tests/api/test_evidence_search_units.py \
  tests/api/test_validator_source_orchestration.py \
  tests/api/test_evidence_grounding.py tests/api/test_validation_scoring.py \
  tests/api/test_common_search.py tests/api/test_protocol_v2_models.py \
  tests/api/test_common_llm.py tests/api/test_llm_runtime_configuration.py -q
```

The tests use mocked providers, HTTP, and repositories. They require no API keys, Kafka, MongoDB, blockchain, or external evaluation framework.

<a id="visor-local-de-órdenes-guardadas"></a>
## local viewer of saved orders

`web_classic`'s independent viewer reads new campaigns with `<parent_run_id>-viewer.json`, `<parent_run_id>-order.json` and `<run_id>.json` files. No searches or calls to the LLM. It starts from the root of the repository:

```bash
PYTHONPATH=tests:api .venv/bin/python -m evaluation.viewer.server \
  --artifacts-root tests/data/evaluation/artifacts --host 0.0.0.0 --port 8765
```

Open `http://127.0.0.1:8765/`. To create the diagnosis from a saved order, use `--order RUTA_A_LA_ORDEN --mode full --dataset ID_DEL_DATASET --output CARPETA_NUEVA` with `evaluation.pipeline`; `--publish` also emits the diagnosis by saving a new order. The above artifacts are not migrated. The contract, routs and limits are in [benchmark-viewer-contract.md](benchmark-viewer-contract.md); the step advance is in [benchmark-viewer-plan.md](../architecture/designs/benchmark-viewer-plan.md).

To capture model, attempts and repair of Generate Assertions in published orders, configure `EVALUATION_CAPTURE_GENERATION=true` in `generate-asertions`. For Router, Evidence Search and original citations, configure `EVALUATION_CAPTURE_PIPELINE=true` in `validate-asertions`. To force Router and Evidence Search to recalculate during that capture, add `EVALUATION_CAPTURE_COLD=true` in the validator and `EVALUATION_ALLOW_COLD=true` in **ambos** services. Cold capture is necessary to see the chunks discarded when the response already existed in cache. The full text of all the chunks extracted is stored in the evaluation device; it is not added to the shared cache. The pages whose download fails do not produce chunks.

The semantic correction of an assertion, the actual support of an evidence and the adequacy of a domain without revised notation remain human judgments. The Viewer distinguishes those gaps as `NOT_EVALUATED`; a valid ID citation only attests identity and eligibility. The consensus table summarizes votes, weights and motives that are already recorded in the order. It does not modify or record the original artifacts.

In Router, the evaluation trail differs planned and executed consultations, URLs returned, duplication, rejection for eligibility and ranking per candidate. A reused `FRESH` route contains no new search: the viewer shows historical lists as such and leaves URLs without rebuilding or individual motifs that were not saved in the route document. The detailed Router capture is activated with the same `EVALUATION_CAPTURE_PIPELINE=true` of the LIGHT validator; the normal requests keep their response without `evaluation_trace`.

<a id="costes-por-validación-orden-y-campaña"></a>
## Validation, order and campaign costs

The Viewer has a **Costes** tab in campaign and order. Rebuilds a call record observed from the snapshots: validation LLM tokens, generation attempts, Router classification and Router / Evidence Search requests. Each event retains `run_id`, component, provider / model, units, applied rate and USD amount. The amounts are dedoubled by event ID. A response from cache without new call does not generate the cost of providing.

The rates are provided by `--cost-rates RUTA` when the evaluation is initiated. The CLI validates the file and saves a `cost-rates.json` copy in the campaign; `launch_e2e.sh` supports `EVALUATION_COST_RATES_FILE=RUTA`. Format:

```json
{
  "schema_version": "evaluation-cost-rates-v1",
  "currency": "USD",
  "llm": [{
    "provider": "PROVEEDOR", "model": "MODELO",
    "input_usd_per_million_tokens": "0.00",
    "output_usd_per_million_tokens": "0.00"
  }],
  "search": [{"provider": "BUSCADOR", "usd_per_call": "0.00"}]
}
```

It replaces the names and amounts by the rates contracted. The absent rows are `RATE_MISSING`. If a provider does not deliver tokens, it is `USAGE_MISSING`; a failed search at a positive rate is `BILLING_UNKNOWN` because its billing is not proven. If the trace of an executed search is missing, `TRACE_MISSING` appears. `known_usd` is the calculable sum and `total_usd` is worth `null` if there is at least one event without calculable cost or no events. The observed answers and searches are recorded; internal unprocessed redeals, commercial credits or discounts and costs of accommodation, storage and local network are out. Old campaigns can be inspected without fees and will keep their consumption as unknown.

`launch_e2e.sh` uses by default `tests/evaluation/rates/local-2026-10-25.json`. It is a picture of public prices consulted the 25-10-2026, not an invoice or a contract: you have to review the effective model and the rates before a later campaign, or replace it with `EVALUATION_COST_RATES_FILE`. The card covers the models set up for generation, Source Router and the three local workers; if Admin changed a hot model, `RATE_MISSING` will appear until added. The LLM prices are per million tokens input / output and do not discount cache, promotions or credits. Sources: [GPT-5 Nano](https://openrouter.ai/openai/gpt-5-nano/pricing), [Gemini 2.5 Flash Lite](https://openrouter.ai/google/gemini-2.5-flash-lite/pricing), [Call 3.1 8B](https://openrouter.ai/meta-llama/llama-3.1-8b-instruct/overview), [Qwen3 30B Instruct 2507](https://openrouter.ai/qwen/qwen3-30b-a3b-instruct-2507), [Mistral Small 3](https://openrouter.ai/mistralai/mistral-small-24b-instruct-2501/pricing) and [Exa](https://exa.ai/pricing).

The search fee is optional for `search_type`, `included_results` and `usd_per_additional_result` next to `usd_per_call`. In new settings, `search_profile` indicates `primary` or `fallback` and `search_type` retains the effective mode of the adapter for the calculation of rates and for reading old campaigns. The local card Exa Lite (0,004 USD) and Auto (0,007 USD) difference per search up to 10 results; the generic price Exa applies to previous traces without level. Each additional result observed is estimated at 0,001 USD. If a track does not save the number of URLs returned, that event is `RESULT_COUNT_MISSING` instead of applying only the base. The [Exa documentation](https://exa.ai/docs/contents/quickstart) indicates that text and highlights of up to 10 Search results are included. The card rate estimates list price; the actual billing may vary according to discounts, mode and detail recorded by Exa.

The summary distinguishes `priced_events` and `unknown_reasons`; it shows "-" as a known cost if no event, never 0 USD, has been valued. LIGHT and BLOCKCHAIN validators keep `llm_usage` and `resolved_model` of the actual response and are kept by the importer in the LLM stage. These services must be deployed before launching a new campaign to record consumption. The campaigns already implemented cannot recover tokens or traces absent from the verdict. In addition, a fee card with the prices contracted is required to obtain amounts; no price of the provider is inferred and no estimates are presented as actual costs.

The campaign, order, validator and component aggregates come from the same call record, without adding up to the shared events twice. They include observed input / output tokens, their separate costs and search costs (Exa or other charging provider). In one order, the first row adds all components; the validator rows can be deployed to check individual calls. A search is attributed to the validator who requested it, even if its provider is not a LLM. A non-price / use component conserves `total_usd=null`; the known cost should not be confused with the total invoiced.

Kubernetes configuration of the `EVALUATION_CAPTURE_GENERATION=true` active generator and the `EVALUATION_CAPTURE_PIPELINE=true` active validator common. They must be deployed before new orders are published. In fresh routes, Router also reports the use of classification; in reused routes from cache there is no new call to the LLM. Internal retracts that fail before returning a user-friendly response and the real discounts of the provider cannot be estimated from these traces.
