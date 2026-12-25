<a id="estrategia-de-implementación-generate-assertions-en-dos-fases"></a>
# Implementation strategy: Generate Assertions in two phases

**Date:**17 November 2026.**Status:**design for review; not implemented or deployed.**Result of 20 real calls:**the [chained experiment](../../tests/generate-assertions-two-stage-live-probes-2026-11-17.md) found complete selection in two short synthetic cases, but only 3/9 chains reached `AssertionsDocumentV2` and no combination improved the total time against its only matched LEGACY measurement. The second call consumed the savings of the first. The audit found that the LEGACY scheme allowed 20 elements while its prompt requested 7; the comparison must be repeated with both equal limits.**This strategy remains as implementation hypothesis, not as accredited optimation.** Before building the selector or activating `TWO_STAGE`, the long test indicated below is needed. The proposed initial value remains `LEGACY`.

<a id="evidencia-que-condiciona-el-diseño"></a>
## Evidence that conditions the design

| Evidence | Consequence for implementation |
| --- | --- |
| The [historical study](../../tests/generate-assertions-prompt-history-2026-11-17.md) places the main jump in `v0.0.12`: from category and text to context and search. With the same model, the two case responses of 449 characters took 38,762–51,625 s in `v0.0.12` and 37,267–51,108 s in `v0.0.13`, compared to 14,725–29,955 s in the above variants. | Separating the selection of enrichment facts is a specific hypothesis. They are too small and short samples to promise a reduction in latency in long news. |
| [Prompts test](../../tests/generate-assertions-prompt-ab-2026-10-29.md) observed loss of denial and jurisdiction by shortening the current prompt, without improving time. | The 1 phase needs brief but explicit rules on denial, figures, dates and central facts. Phase 2 needs the original context enough to assign jurisdiction and build faithful searches. It is not enough to cut instructions. |
| The [model benchmark](../../tests/generate-assertions-openrouter-2026-10-31.md) found higher speed with `reasoning=minimal` and with another model, but worse F1, more repairs or failures. | In the first comparison, the supplier, model, temperature, limit of assertions and policy of reattempts are maintained. Changing the model is a different experiment. |
| The [Compendium of performance](../../tests/generate-assertions-performance-compendium-2026-11-15.md) points out that a repair can repeat the complete JSON and that Kafka processes one order at a time. | Measure both phases, repairs, publication and total time per order. Two sequential calls can be slower even if the isolated extraction improves. |

**Optimization order:**first try two phases with small intermediate output and a single enrichment lot; then adjust only the determinist fields that the server can already assign (taxonomy indexes and version) and the size of the windows, verifying coverage. If the traces show frequent repairs, study curved repair without creating another LLM client. Paralysing assertions or Kafka orders can increase capacity, but it does not show a latency improvement for news and requires other controls. The above results do not support starting by cutting the current prompt or reducing the reasoning / model. The sum of time and tokens of**ambas** phases should be compared to `LEGACY`.

<a id="contrato-que-permanece-estable"></a>
## Contract that remains stable

`LEGACY` means **the current `postTFM`** generator, not the `v0.0.11` prompt. The selector only alters the inside of the `generate-asertions` microservice. The common entry point will remain [`extract_assertions_from_text`](../../../api/generate-asertions/main.py), used by `/extraer` and by the consumer Kafka. Both strategies will return full and validated `List[Assertion]`.

After the selector will continue to use [`build_generated_document`](../../../api/generate-asertions/main.py), which calls [`build_assertions_document_v2`](../../../api/common/models/protocol_models.py). The final document will retain `AssertionsDocumentV2`, `EnrichedAssertion`, `assertions-document-v2`, `categoryId`, `topic_code`, `evidence_kind`, `taxonomy_version`, context, `search_hints`, `GeneratorInfo` and LIGHT / BLOCKCHAIN modes. `/extraer`, `assertions_generated` / `assertions_not_generated` messages, Kafka topics, quotas, index order and identifiers and the absence of `order_id` in the protocol document shall be retained. [`news-handler`](../../../api/news-handler/main.py), [`evidence-search`](../../../api/evidence-search/main.py), the validators and `news-chain` will receive the same model and communication interfaces.

`search_hints` is part of the useful contract, not just the scheme: Evidence Search prioritizes `suggested_queries` and combines time context, entities and places. It shall not be replaced by empty lists to speed up. For the same reason, published assertions must preserve verifiable negations, numbers, dates and jurisdiction.

<a id="selector-y-motor-único"></a>
## Single engine and selector

Enter `GENERATION_STRATEGY=LEGACY|TWO_STAGE` as the property of the generator ConfigMap, with initial `LEGACY` value and strict validation when starting. An unknown value must prevent the workman from starting; it must not activate another strategy silently. The property is process and applies equal to HTTP and Kafka. The ConfigMap comes by `envFrom`, so changing it requires you to deploy / restart and verify the effective value in the pod. It is not added to the payload of the orders.

The release within `extract_assertions_from_text` will be minimal: `LEGACY` calls the current `_call_configured_llm`; `TWO_STAGE` calls a single internal orchestrator that returns the same `Assertion` list. HTTP and Kafka maintain their response and publication functions. No HTTP client duplicates, reattempts policy, document construction, quotas management and messaging logic. `LLMRequest` and `acomplete_structured_with_repair` of [`common.llm`](../../../api/common/llm/factory.py) are reused for both phases.

The [LLM Admin](../../../api/admin/main.py) currently only persists and replicates supplier, model, temperature and version; its normalizer would rule out a strategy property. The first delivery will use the ConfigMap and record the effective strategy in metrics. If change from Admin is later required, it will be necessary to extend its component configuration contract in a coherent manner, the generator API, persistence and `desired/actual` check; adding the field only to the generator would not create a reliable central control.

```text
                    extract_assertions_from_text(text, trace)
                               │
                  GENERATION_STRATEGY
                    ┌──────────┴──────────┐
                    │                     │
                 LEGACY              TWO_STAGE
          _call_configured_llm     extracción → enriquecimiento
                    └──────────┬──────────┘
                         List[Assertion]
                               │
                      build_generated_document
                               │
                  AssertionsDocumentV2 → HTTP/Kafka
```

<a id="fase-1-seleccionar-afirmaciones-y-su-procedencia"></a>
## Phase 1: select claims and their provenance

Receive the full **a single-vez** news and use the same `LEGACY` supplier / model during the initial comparison. Its internal scheme calls for a list of up to `MAX_ASSERTIONS` candidates: autonomous `text`, one or more short literal `source_excerpts` or more and a stable local index. It may include global literary passages if date, jurisdiction or subject express themselves far from the statement. No category, `topic_code`, `evidence_kind`, standard entities or search queries are requested.

The selection prompt retains the proven criteria: facts that support the global thesis, a proposal for assertion, original language, negations, figures and exact dates, without opinions or ancillary introductory facts. A local validator checks the quantity, uniqueness, indices and literal presence of each passage in the input text. The statement may be reformulated; the support passage must exist. Semantic fidelity is not certified by textual coincidence only: the gold suite and human review cover that risk.

**Correction required by the experiment:** for four countries, `F1` and `F2` selected 4/4 facts, but left `2025` out of the text of three assertions; LEGACY did, too. The literary passages alone do not guarantee that the text is autonomous. The next test should include an explicit global anchorage of time and place at the intermediate output and reject, or repair with textual support, an assertion whose `text` omits a necessary global data. This rule should be applied in general to any news, not with specific logic for 2025 or for Benchmark countries.

If there are no valid candidates, the list is returned empty by the existing behavior of `assertions_not_generated`, without running the 2 phase. An absent reference, an excessive lot or an invalid JSON are repaired with the common policy; if they continue to fail, the order ends with explicit error. A partial lot is not published.

<a id="fase-2-enriquecer-un-lote-acotado"></a>
## Phase 2: enrich a coated lot

It receives only the selected candidates, their passages and adjacent windows from the original text, plus the necessary global passages. It does not repeat the full news by assertion. In the first version **a call is made for all the lote**; the parallelism by assertion is reserved for a later measurement because it increases calls, cost and complexity of failures. The windows are obtained by keeping positions from the original text; the [`chunker` de Evidence Search](../../../api/evidence-search/app/chunker.py) normalizes spaces and currently does not retain those positions, so it should not be reused without adapting its contract in general.

The internal response scheme uses the local index as a key and only requests semantic decisions: `categoryId`, `topic_code`, `evidence_kind`, `context`, `search_hints` and `context_confidence`. It does not allow the addition, omit, reorder or rewrite of candidates. The server adds `text`, `assertion_id`, `assertion_index` and `taxonomy_version` constant when building each `Assertion`; a single assembly function is then valid each `EnrichedAssertion`. [`routing_taxonomy.py`](../../../api/common/routing_taxonomy.py) and [`category_catalog.py`](../../../api/common/category_catalog.py) remain the only source of labels. Jurisdiction and compatibility theme / category are validated with current models. Absence data are unknown; no local rule should turn ambiguity into certainty.

**Correction required by the experiment:** the JSON Strict Schema allowed for jurisdictions and theme / category pairs that the semantic validators rejected. The compact variant failed 4/4 times; the complete variant passed 3/5. Enrichment must use the canon contract of jurisdiction and current compatibility, always pass through the domain models and record the causes of repair. It is not appropriate to quietly normalize `jurisdiction_code`, `applicable_country_codes` or an incompatible category: it could hide a change of meaning. The type of evidence needs a separate evaluation: in the valid chain of four claims it only coincided with the gold label in 1/4.

The 2 phase should produce autonomous consultations in the necessary context. In the face of a schematic error, the common repair is used on the bounded lot; if it fails, `assertions_not_generated` is issued. `LEGACY` is not automatically rereleased for the same order: it would duplicate calls and hide the failure. The operator can return to `LEGACY` for later orders by the property.

<a id="secuencia-de-implementación-y-verificación"></a>
## Implementation and verification sequence

1. **Comparative basis:** prepare synthetic or expressly authorized cases of short, medium and long length, with decisive facts at the beginning, medium and end; set manual references of negations, figures, jurisdictions, entities and searches. Capture times of request, supplier, repair, parseus and publication. Separate the Kafka waiting of the generation time. The cases of 78 and 449 characters of the historical study are insufficient for the problem of long news.
2. **Internal isolated engine:** define the two internal Pydantic models and the `TWO_STAGE` orchestrator; reuse `common.llm` and the V2 builder. Prove extraction, literal provenance, exact correlation of indices, classification, errors, empty output and partial non-publication. Keep the model and temperature equal in both phases so that `GeneratorInfo` continues to faithfully describe the result.
3. **Dispatch and property:** add the selector at the only entry point, with `LEGACY` default, and the versioned property of the ConfigMap. The contract tests should run both strategies by `/extraer` and Kafka, in LIGHT and BLOCKCHAIN, and compare the serialized form of `AssertionsGeneratedResponse` and `AssertionsDocumentV2`; also check the error event and that `order_id` does not enter the document.
4. **Benchmark matched:** adapt the [existing isolated executor](../../../tests/llm-benchmark/generate_assertions_isolated.py) to select the strategy, without creating another client or other metric engine. Run `LEGACY` and `TWO_STAGE` on the same news, same SHA, supplier, model, temperature, maximum and retry configuration. Alternate the order and repeat enough to estimate p50 / p95; account for all attempts, repairs, tokens and cost for full news. manually review the fidelity of the claims and measure that `search_hints` recovers useful evidence in the existing flow.
   - **Door before implementation:** first build a long synthetic news battery with essential facts at the beginning, center and end, dates / jurisdictions expressed only once, negations and quantifiers. Prompt prototypes and schema in the isolated executor, with the final models / ICs as validators. In the two short cases already measured, the chains were between 20% and 80% slower in median per case; this figure should not be moved to long news or promised acceleration before they were measured.
5. **Activation controlled:** first deploy with `LEGACY`, check the effective value and contracts; activate `TWO_STAGE` only after exceeding the comparison of quality, total time and agreed cost. A change to `LEGACY` in the same image and its rollout is the reversion route. The kind / local evidence does not replace acceptance in Hetzner / K3s.

The adoption criterion is **sustained improvement of the full time of long news without loss of central statements, negations, figures, jurisdiction, classification or utility of search**, and without unacceptable increase of failures or cost. The numerical thresholds are set after a sufficient long base is available. If the second call consumes the savings of the first, `LEGACY` is preserved and compact output or selection of passages is studied as a separate experiment.

<a id="observabilidad-y-alcance-del-cambio"></a>
## Observability and scope of change

The external model [`GenerationEvaluationTrace`](../../../api/common/models/async_models.py) has `extra="forbid"`. To preserve your contract, the current fields will show the total order (`structured_attempts`, `repair_used`, `duration_seconds`, `usage` and added times); the times, tokens and failures of each phase will be recorded in internal metrics / logs with the order identifier and the phase name, without news content, prompts or answers. If it is decided to present this breakdown in the public record, a coordinated and additive change of the model and its consumers, which is assessed separately, will be required.

It is not proposed to modify `news-handler`, Evidence Search, validators, topics, Blockchain / IPFS or protocol models in this implementation. The work is limited to the internal engine of the generator, its configuration and the necessary tests to demonstrate contract equivalence and quality. This document does not activate any strategy or authorize deployment.
