<a id="compendio-de-estrategias-para-acelerar-generate-assertions"></a>
# Compendium of strategies to accelerate Generate Assertions

**Date:**2026-11-15**Status:**compendium and candidate design of C in two phases; no new implementation or measurements.**Problem reported:**long news whose generation exceeds 90 s. There is no trace of one of these orders in this analysis that attributes time to a specific phase.**17 November Update:** the [later comparison of 20 calls chained](generate-assertions-two-stage-live-probes-2026-11-17.md) did not back up C in two short synthetic cases: 3/9 chains produced valid V2 document and all took longer than its single LEGACY base line. The [the mid-term decision and competition strategies](generate-assertions-strategy-competition-2026-11-17.md) prioritized testing compact semantic output in a call. That [20 back-test compact calls](generate-assertions-compact-single-call-2026-11-17.md) also did not find a variant that retains quality, reliability and speed at the same time. The C preference below is the historical conclusion of this document, prior to both tests; LEGACY is still the initial route.

<a id="fuentes-y-conclusión-conjunta"></a>
## Sources and joint conclusion

This document compares two independent analyses provided for this review and the prior analysis of the repository. His proposals were compared with [the generator](../../api/generate-asertions/main.py), [the common LLM client](../../api/common/llm/factory.py), [the versioned configuration](../../k8s/apis/generate-asertions/configmap.yaml), [the model benchmark](generate-assertions-openrouter-2026-10-31.md) and [the test of proppts](generate-assertions-prompt-ab-2026-10-29.md).

The three analyses agree on phase-by-step measurement, reduction of unnecessary work on request and specific treatment of extensive texts. After reviewing the dependence of a local semantic classifier, the **first candidate to develop is C: light extraction and LLM enrichment in two faces**. A, B and D remain as alternatives to compare if C does not improve full time while maintaining quality.

| Analysis | Proposed priority | The amount of the aid is not less than the amount of the aid. | Adjustment after contrast to the repository |
| --- | --- | --- | --- |
| **Appendix A:** performance analysis | Two-phase extraction and then hybrid architecture with fragments, local rules and global selection. | Distinguish enrichment extraction; it requires textual provenance and provides the cost of repairing an entire JSON. | Its percentages, deadlines and thresholds are hypothetical. Cut the example JSON or the prompt rules as the first optimization is hit with the local prompt test; local rules need clear limits. |
| **Deputy B: Flow Review and Benchmark** | Instrumentation and retracts; then compact output; fragmentation for long inputs if the time profile advises. | It is latent of a request, waiting in Kafka and total time; it proposes route for difficulty and coated attendance. | `MAX_ASSERTIONS=20` is the default value of the code; the 7-fixed versioned ConfigMap. Difficult routing and HTTP reuse remain the hypothesis that need to be measured. |
| **Previous analysis of this conversation** | real ways; compete between pre-selection of passages, fragmentation with global selection and reduction of output. | He noted that existing benchmarks were too short and that quality should include denial, jurisdiction and searches. | Extractive selection may also lose central facts and should only be adopted after measuring its coverage. |

<a id="hechos-comprobados-y-límites-de-la-evidencia"></a>
## Evidence-based facts and limits

| Finding | evidence and scope |
| --- | --- |
| The generator sends the full text and simultaneously requests statements, classification, context and consultations. | `build_assertions_prompt` and `AssertionBatch` in [main.py](../../api/generate-asertions/main.py). There's no segmentation route to the news in that module. |
| An invalid response can cause another call with the complete JSON and validation error. | `acomplete_structured_with_repair` in [factory.py](../../api/common/llm/factory.py) and [main.py](../../api/generate-asertions/main.py) repair prompt. The transport failures have additional retracts. |
| The consumer Kafka is waiting for one order to finish before taking the next. | `consume_and_process` in [main.py](../../api/generate-asertions/main.py). This can raise the waiting in line; it alone does not show that an isolated generation late 90. |
| The versioned configuration indicates `MAX_ASSERTIONS=7`, `HTTP_TIMEOUT=60` and `LLM_MAX_RETRIES=3`. | [configmap.yaml](../../k8s/apis/generate-asertions/configmap.yaml). The code has other default values and supports administrative configuration; the effective value of the pod has not been verified here. `LLM_TIMEOUT`, if it exists, prevails over `HTTP_TIMEOUT` in the client. |
| There is already a race of generation, but it does not disaggregate each retraction or the previous time in line. | `GenerationEvaluationTrace` in [async_models.py](../../api/common/models/async_models.py); [viewer](../architecture/designs/benchmark-viewer-plan.md) expressly indicates that internal retracts are not exposed. |
| Comparative tests do not represent long articles. | The model benchmark used five news from **78 to 103 features**, two repetitions per configuration. The prompttest used three texts from**220 to 349 features**, one replication per variant. These lengths come from cases that are `tests/data/benchmark/resources/cases/`-versioned. |
| Changing the model alone or shortening the prompt has not shown a safe quality improvement. | In the [benchmark](generate-assertions-openrouter-2026-10-31.md), the fastest options lost F1 or reliability. In [Prompts test](generate-assertions-prompt-ab-2026-10-29.md), removing the example or compacting instructions did not reduce the median and resulted in loss of denial, jurisdiction or consultation details. The samples are small. |

**No measured results are:** the improvement percentages (15–70%), the development hours (49–81 h), the example of 90 → 68 s, the 1.800/1.000 tokens thresholds and the `p95 < 45 s` target of the first analysis. They serve to formulate assumptions or budgets, not to estimate the outcome of this system. Nor can it be claimed that the extensive JSON is the dominant cause of the 90 s without a long trace.

<a id="alternativas-en-competencia"></a>
## Alternatives in competition

The latency column describes the expected mechanism, not a quantified reduction.

| Candidata | Mecanismo | Pros | Contras and condition for adoption |
| --- | --- | --- | --- |
| **A. compact output on a**call | Keep the news complete; ask only the semantic fields that the LLM must decide. Build identifiers, indices and code constants by means of existing builders. | A single journey to the provider; reduces generation of JSON and possible format errors; lower flow change. | Keep reading the whole article. It must be shown that the output tokens are reduced without degrading context, taxonomy or consultations.**Not equivalent to only cutting the prompt**, already tested with an unfavourable result. |
| **B. Extractive selection of passages and a final call** | Select fragments relevant to the thesis, store citations and original positions, and send a tied selection to the current structured generator. | Reduces the input text without multiplying full generation calls; preserves the final contract. | A selector can omit the decisive statement, especially if it appears in the middle or away from the headline. You need to measure *recall* selection before using it. |
| **C. Light extraction and enrichment in two faces** | A call identifies statements and supporting fragments; a second enriches only those selected, preferably in a bounded batch. | It is a selection and structural development; it allows each cost to be observed and optimized. | It's two sequential phases. If both receive the full article or the second one generates too much, it may take longer. A `relevance` score of the model is not calibrated quality. |
| **D. Candidates for parallel fragment and global selection** | Segment by section, produce short candidates with limited concurrence, eliminate duplicates and choose overall up to seven before final enrichment. | You can reduce wall time in very long news; process information located in any section. | Increase calls, billed tokens and pressure on the provider's limits. Global selection is indispensable: the objective is central facts, not all facts. We must preserve relationships between sections and manage partial failures without publishing incomplete batches. |
| **E. Local rules for intoxicos** fields | Standardize derivative values, validate taxonomies compatibility and solve only semantic cases with LLM. | Avoid asking the model for known data; it could reduce output and repairs. | A new local NLP (`spaCy`, `dateparser`, etc.) adds dependencies and maintenance. Inimplicit dates, negations, entities referred to by pronouns and jurisdiction require interpretation; they should not be filled with dubious rules. First adapt validators and existing common models. |
| **F. Selective repair and reattempt budgets** | Measure each attempt; correct locally only determinist errors and refer only elements that require semantic judgment to the LLM. Limit the accumulated wait according to explicit policy. | It improves the latency tail when there are errors or repairs; it avoids regenerating complete batches by a field. | Do not speed up the first valid response. A too short Deadline raises the failures; the final result must exceed Pydantic and keep all the selected claims. |
| **G. Kafka and HTTP** order match | Several flight orders with limits, offset confirmation and idemptency by `order_id`; study reusing HTTP connections. | Reduces waiting between orders and improves process capacity when there is load. | It does not necessarily reduce the duration of a single news. It requires to review delivery, duplicates, reinitiations and quotas of the provider. |
| **H. cache and progress visible**| cache for exact article / configuration hash; progress events without publishing provisional assertions as definitive. | Repeated improvement and user experience. | Cache does not help new news; semantic similarity can reuse obsolete facts. Progress does not reduce the time of generation. |**Relationship between candidates:** D already contains the overall selection of *map-reduce*; they are not two independent redeployments. If C shows quality but the first phase is still slow with long articles, B or D can be studied without changing the final contract.

<a id="recomendación-de-experimentación"></a>
## Recommendation for experimentation

1. **Set the base line with real orders:** separate publication in Kafka, wait until start of processing, order construction, each HTTP attempt, repair, parseus and response publication. Record input lengths and tokens, cache, reasoning and output when the provider offers them; save only metrics and summary errors, without texts or keys in operational log. Distinguish the latency of the generator from the subsequent validation and the complete experience in the GUI.
2. **Prepare a versioned set of short, medium and long news:** includes negations, figures, dates, ambiguous entities, several jurisdictions and decisive facts at the beginning, medium and end. manually review key statements and supporting fragments. The `official-gold-v0` suite is useful as short regression, not as a sufficient sample of long items.
3. **Compare with the same base and model:** run the current flow and C on exactly the same items, with set call settings and budget. Measuring p50 and p95 with enough repetitions to interpret variability; also counting retracts, repairs, failures and real cost. If C does not improve long news without losing quality, contrast B and D with the same base. A single run doesn't decide the winner.
4. **Choose by full quality and time:** compare *recall* of central statements, accuracy, atumicity, text fidelity, negations, numbers, jurisdiction, entities, time context, contract validity and `search_hints` utility to find evidence. The human review decides semantic errors that the automatic matching does not solve. Also measure whether the new output worsen Evidence Search or subsequent validation.
5. **Adopt the simplest variant that exceeds the quality rates:** set the latin, cost and allowable quality loss thresholds after measuring the long base. The figures of the first analysis can be treated as aspirations to debate, never as a prediction or an agreed criterion.

<a id="coherencia-de-implementación-si-se-abre-desarrollo"></a>
## Implementation coherence if development is opened

- Keep `AssertionsDocumentV2`, LIGHT / BLOCKCHAIN and current Kafka events as final contract. [build_assertions_document_v2](../../api/common/models/protocol_models.py) already normalizes the indexes and identifiers of the final statements.
- Reuse `LLMRequest`, validation and repair of [common.llm](../../api/common/llm/) instead of creating another customer or engine of retracts.
- [Evidence Search ya divide texto](../../api/evidence-search/app/chunker.py); study to extract or adapt this mechanism as a common module for both functions. Its current version normalizes spaces and does not retain exact positions, so a selection with original fragments needs to expand that contract before reusing it.
- `search_hints` supports empty lists in the model, but [Evidence Search consumes them](../../api/evidence-search/main.py). Generate them on demand or remove them from the first result requires measuring the downstream effect and reviewing the interservice contract.
- If you add selection by length, parametrize and test the strategy engine for all texts. The thresholds are experimental parameters, not coded exceptions for a specific news.

<a id="diseño-candidato-c-extracción-y-enriquecimiento-en-dos-fases"></a>
## Candidate design: C, extraction and enrichment in two phases

<a id="decisión-y-límite"></a>
### Decision and limit

The first phase will use the LLM to select and write up to `MAX_ASSERTIONS` central statements of the **news complete**. The second will use LLM to complete `categoryId`, `topic_code`, `evidence_kind`, jurisdiction, entities, time, context confidence and `search_hints`**only for the chosen assertions**. The code will assign indexes and identifiers, validate the result and build the V2 document. This prevents creating a local semantic classifier: existing catalogues restrict and validate labels, but do not inprove their meaning.

C is a candidate for comparison, not a proven speed improvement. The two calls are sequential and the first one continues to read the full article. The design only compensates if the reduction of the extraction work and the lower enrichment context exceed the cost of that second call.

<a id="flujo-y-contratos-internos"></a>
### Internal flow and contracts

```text
Noticia original
  → fase 1: extracción LLM breve, selección global y fragmentos de apoyo
  → validar cantidad, unicidad y apoyo en el texto
  → recuperar ventanas de contexto del artículo para las elegidas
  → fase 2: enriquecimiento LLM de un lote acotado
  → validar correspondencia exacta, taxonomía y esquema final
  → build_assertions_document_v2
  → respuesta HTTP o evento Kafka ya existente
```

- **Phase output 1:** ordered list of candidates with autonomous `text` and a literal fragment of support or reference to their position. He does not ask for classification, jurisdiction or search objects. Select the facts whose falsehood would change the global thesis and keep figures, dates and negations. If there are no verifiable facts, return empty list, as the current prompt allows.
- **2 phase entry:**each selected statement, its support passage, contiguous context and the global data required for the news. The enrichment processes the complete batch or the attached batches;**does not receive the whole article again for each** claim. The size and shape of the windows will be fixed with real cases to avoid losing the context inferred from another section.
- **Phase output 2:** the semantic fields required by [`EnrichedAssertion`](../../api/common/models/protocol_models.py), associated with the stable position of each candidate. You cannot add, omit, reorder or rewrite 1 phase claims. The server assigns `assertion_id`, `assertion_index` and the fixed version of taxonomy when building [`AssertionsDocumentV2`](../../api/common/models/protocol_models.py).
- **External contract:** `/extraer`, `assertions_generated`, `assertions_not_generated`, LIGHT and BLOCKCHAIN keep current models. The same phase orchestrator will be called by HTTP and Kafka; there will be no two implementation of C.

The verification of textual support must accept faithful reformulations, but the fragment cited must exist in the original article. This mechanical check alone does not prove that the claim is semantically correct. If an assertion depends on distant passages, the second phase needs both windows; an absent context will not be invented to force the scheme.

<a id="reutilización-y-configuración"></a>
### Reuse and configuration

The implementation would be based on `LLMRequest` and [`common.llm`](../../api/common/llm/) for both calls and for structured repair. [`EnrichedAssertion`](../../api/common/models/protocol_models.py) already valid `categoryId` and its compatibility with `topic_code`; [`routing_taxonomy.py`](../../api/common/routing_taxonomy.py) and [`category_catalog.py`](../../api/common/category_catalog.py) will be the only sources of labels. The selection and assembly logic will be in a single internal engine of the generator, with Pydantic contracts separated by phase. The [Evidence Search Divider](../../api/evidence-search/app/chunker.py) can be adapted to a shared module if the windows need segmentation; its current version normalizes spaces and does not maintain exact positions.

For a controlled comparison, a generator strategy property could select the current flow or C during the tests. The `ASSERTION_CLASSIFICATION_VERIFY_ENABLED` property of the A + C design is not required, which is discarded: **the second phase of C produces the classification and the context, does not value a local** classification. The existing configuration mechanisms will be reviewed before adding a new property or extending the administration; the [LLM administrative contract](../../api/admin/main.py) only manages to provide, model, temperature and version. After deciding to adopt, two other fogs should be avoided indefinitely.

<a id="fallos-y-observabilidad"></a>
### Failed and observable

| Status | Projected behaviour |
| --- | --- |
| 1 phase returns zero valid candidates. | Use the existing `assertions_not_generated` result without calling the 2 phase. |
| 1 phase returns women candidates without traceable support or exceeds the maximum. | Reject or repair by common policy; do not send non-verifiable claims to the 2 phase. |
| 2 phase omits, adds or alters an assertion, or produces incompatible classification. | Try the structured repair attached to the batch; if you remain invalid, issue `assertions_not_generated`. Do not publish a subset quietly. |
| Timeout, rerun out or misprovide at any stage. | Maintain the existing error semantics and record phase, attempt, duration and type of failure. |

Expand the [current track](../../api/common/models/async_models.py) with duration and tokens by phase, real repairs, repairs, number of candidates and cause of discard. Separar also expects Kafka and publication. The operating log will contain metadata and summary errors, without keys, prompts or raw text of the news.

<a id="prueba-de-la-hipótesis-y-puertas-de-adopción"></a>
### Proof of the hypothesis and adoption rates

1. **Base line:** measure real long orders to distinguish time from extraction, repair, tail and subsequent validation. The previous benchmark of very short texts does not allow to estimate the savings.
2. **Comparison matched:** current flow against C, same model, provide, configuration, articles and repetitions. Confirm the two calls and all repairs or redeals; measure p50 / p95, cost and success rate per full article.
3. **Quality:** review with cases vertically the central statements omitted or added, negations, figures, jurisdiction, entities, dates and autonomy of `search_hints`. Check the V2 contract and the effect of the queries in Evidence Search, not just the validity of the JSON.
4. **Decision:**activate C only if it improves the full time of long news without degrading quality or availability according to thresholds set after measuring the base line. If the 1 phase continues to dominate time, study the selection of passages or parallel fragmentation as a later experiment.**State:** C is the development candidate. This document does not modify code, effective configuration or deployments.
