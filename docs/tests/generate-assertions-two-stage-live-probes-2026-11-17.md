<a id="pruebas-reales-encadenadas-de-generate-assertions"></a>
# Real chained evidence of Generate Assertions

**Date:**17 November 2026.**Repository:**`d8b97af281d78b7ea871a98d236cfc1119c4feb1`.**Status:** isolated experiment; no change in code, configuration, Kafka, database or deployment.

<a id="pregunta-y-diseño"></a>
## Question and design

Do a first quick selection call and a second full batch enrichment reduce `LEGACY` time without degrading the assertions or the V2 contract? **11 tests were run, 20 actual requests to OpenRouter**: two LEGACY calls (one per case) and nine two-call chains. There were no extra replacements, repairs, or requests. Both phases used `openai/gpt-5-nano`, `json_schema` strict and `provider.require_parameters=true`, as well as the current OpenRouter route; `reasoning=minimal` was not requested or temperature was fixed because the current client omits temperature when there is strict scheme. The requests were made directly to the provider with the transport of the [existing isolated Benchmark](../../tests/llm-benchmark/generate_assertions_isolated.py); the service was not invoked.

The only texts sent were these **synthetic resources versions**: [European statistics, 255 characters](../../tests/data/benchmark/resources/cases/historical/pre-gold-v0/eu-official-statistics-2025-v2.json) and [four countries, 449 characters](../../tests/data/benchmark/resources/cases/historical/pre-gold-v0/eu-news-2025-v2.json). It's regression tests, not verified news. The `F2+H2` combination of the second case was repeated once, according to the schedule set before sending the first request. The time of each call was measured with a monotonic watch; cost and tokens come from `usage` of OpenRouter. The cost of the campaign was**USD 0,04562499**.

**Deviation detected in the subsequent audit:**the LEGACY prompt requested maximum 7 assertions, as well as `F1/F2`, but its Pydantic class had captured the default value**`maxItems=20`**when imported; change `MAX_ASSERTIONS` to 7 then did not change the already built scheme. The two-phase extraction did send `maxItems=7`. No response exceeded four assertions, but the difference in the scheme and its tokens prevents the base line from being considered an exact replica of the production ConfigMap. A next comparison must set `MAX_ASSERTIONS=7`**before** to import the module. The time conclusions are limited to the requests actually sent.

<a id="prompts-y-esquemas-comparados"></a>
### Promotions and comparative schemes

| Variant | Instructions sent | required output |
| --- | --- | --- |
| `LEGACY` | `PROMPT` [ConfigMap actual](../../k8s/apis/generate-asertions/configmap.yaml) plus `build_assertions_prompt` [main.py](../../api/generate-asertions/main.py). | `AssertionBatch` complete: text, category, theme, type of evidence, context and search. |
| `F1_rapido` | "It draws up to 7 central, independent and verifiable factual statements... it retains subject, time, place, figures and negations... autonomous text and short literal passage... not classified or enriched." | `claims[{text,source_excerpts[]}]`; no taxonomy. |
| `F2_protegido` | It adds a criterion of global thesis, exclusion of opinion and accessory context, quantifiers such as "all" or “100 %”, attribution and retention of jurisdiction. | The same short scheme. |
| `H1_compacto` | batch of candidates, literary passages and news once; catalogue of categories, theme / category compatibility, ISO codes and short rules of context. | `enriched[{index,categoryId,topic_code,evidence_kind,context,search_hints,context_confidence}]`. |
| `H2_completo` | The same batch more catalogue of topics, exact compatibility, types of evidence and complete contract of current jurisdiction. | The same scheme; the experimental server links the semantic fields with the original text selected. |

Both enrichers received the full **once news by lote** to preserve the global context in these short tests. This is not yet a test of the long news window strategy. The text of `F1/F2` was immutable after the first call. Literal passages, cardinality, order, current models `Assertion` / `EnrichedAssertion` and `AssertionsDocumentV2` were validated in LIGHT mode. The response schemes had 528 characters for extraction, 6.070 for enrichment and 6.575 for LEGACY, without counting the rest of the body HTTP. The LEGACY prompt measured 8.773/8.967 characters for both cases; `F1`, 646/840; `F2`, 895/1.089. The enrichment prompts varied between 1.830 and 5.017 characters, according to version and candidates.

<a id="resultados-por-prueba"></a>
## Results by test

`E` = statistical case (3 facts); `N` = news from four countries (4 facts). `t1/t2` are seconds of calls; `tok1/tok2` are total tokens consumed per call; `USD` is total cost. "Valid" means that the answer reached `AssertionsDocumentV2`, not only that it was valid JSON.

| No. | Case | Prompts | t1 / t2 (s) | Total (s) | tok1 / tok2 | USD | Facts | final contract |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | E | LEGACY | 59,846 / — | 59,846 | 10.026 / — | 0,00271505 | 3 | Valid |
| 2 | E | F1 + H1 | 16,903 / 54,640 | 71,543 | 2.567 / 8.905 | 0,00392905 | 3 | Invalid: `jurisdiction_code` in `COUNTRY` |
| 3 | E | F1 + H2 | 18,015 / 54,044 | 72,059 | 2.371 / 10.660 | 0,00422960 | 3 | Valid |
| 4 | E | F2 + H1 | 26,553 / 45,178 | 71,731 | 3.117 / 8.401 | 0,00392925 | 3 | Invalid: `jurisdiction_code` in `COUNTRY` |
| 5 | E | F2 + H2 | 27,900 / 45,194 | 73,094 | 3.888 / 9.194 | 0,00412882 | 3 | Valid |
| 6 | N | LEGACY | 54,409 / — | 54,409 | 11.548 / — | 0,00331580 | 4 | Invalid: `applicable_country_codes` in `COUNTRY` |
| 7 | N | F1 + H1 | 20,461 / 52,435 | 72,896 | 2.228 / 7.755 | 0,00324050 | 4 | Invalid: duplicate codes in jurisdiction |
| 8 | N | F1 + H2 | 19,825 / 78,173 | 97,998 | 2.106 / 12.614 | 0,00476687 | 4 | Invalid: `COUNTRY` without `country_code` |
| 9 | N | F2 + H1 | 27,105 / 76,695 | 103,800 | 3.584 / 11.982 | 0,00546005 | 4 | Invalid: duplicate codes in jurisdiction |
| 10 | N | F2 + H2 | 26,084 / 85,939 | 112,023 | 3.844 / 10.841 | 0,00484325 | 4 | Invalid: `HEALTH_PUBLIC_HEALTH` with category 9 |
| 11 | N | F2 + H2, repeat | 18,497 / 76,385 | 94,882 | 2.982 / 12.562 | 0,00506675 | 4 | Valid |

The 1 phase took **16,9–27,9 s**(median 20,5 s); the 2 phase,**45,2–85,9 s**(median 54,6 s). The provider reported 99.904 tokens of reasoning between 111.440 tokens of output in the 20 calls (**89,6%**). The first phase was short in visible text, but consumed 1.536–3.392 tokens of reasoning per call; the saving of their structured response did not compensate for the second generation. The median of the E chains was 71,895 s (**+ 20,1%**versus the only one called E LEGACY); that of N, 97,998 s (**+ 80,1%** versus the only one called N LEGACY). They are descriptive differences, not confidence intervals; the base line N was also invalid.

<a id="cobertura-taxonomía-y-contexto"></a>
### Coverage, taxonomy and context

The first phase found 3/3 facts in E and 4/4 in N in **all nine** chains; all `source_excerpts` citations were literal substrings. It preserved “inflación negativa”, “inferior al 0 %”, “100 %”, “prohibió por completo” and “eliminó”. No outcome added a claim absent from the source text. This result measures selection of very short texts; it does not show that it will select the central facts of extensive news.

In E, LEGACY and the two valid chains coincided with the three gold labels of category, theme and evidence, and with the country of each assertion. The suggested searches were not empty. 11 it was right **3/4 gold categories**,**4/4 topics**,**1/4 types of evidence**and**4/4 countries**The category of education was 3, permitted by taxonomy, but other than gold 10; the types of evidence for Germany, Italy and Spain also did not match gold. They are the conjunctions of a diagnostic label, not a measure of factual truth: the set N is synthetic and its expected evidence was not tested with real search engine.

There is a loss of autonomy in the text: in the four N's statements, both LEGACY and all the first phases included **2025 only in the first**. The valid 11 output also did not recover the year in `context.temporal_context` of the other three; they were marked by `unknown` and several consultations omitted the date. A non-empty `search_hints` does not prove useful for Evidence Search. V2 models accept this output, but does not meet the goal of keeping all relevant time. In E, the three valid final outputs retained 2025 in the three texts.

The dominant errors were semantic, although OpenRouter returned JSON according to the syntactic scheme. `H1` obtained **0/4 valid documents**; in E he put at the same time `country_code` and `jurisdiction_code`, and in N he added `applicable_country_codes`. `H2` obtained**3/5**: one response N left `country_code` null and another one assigned a prohibited theme / category couple; its repetition did pass. LEGACY got**1/2**: N failed for `applicable_country_codes`. The errors explain why the strict scheme of the provider does not replace the repository domain validators. No repairs were made; production can be made and time and cost increase.

<a id="lectura-frente-a-la-estrategia-de-dos-fases"></a>
## Reading from the two-phase strategy

The [historical study](generate-assertions-prompt-history-2026-11-17.md) had located the jump of complexity in context, taxonomy and searches. This experiment is concrete: removing those fields from the **first**called accelerates the selection, but moving them to a**second called sequential**does not accelerate the final result in these two cases. The enrichment phase generated the greatest time and cost. [two phases](../architecture/designs/generate-assertions-two-stage-strategy-2026-11-17.md)'s strategy retains the external contract and remains a possible architecture, but**these tests do not justify activating it or claiming that it improves latencia**.

Before implementing it, the following useful comparison requires long synthetic news with decisive facts distributed along the text and a paired, repeated and valid base line. It is necessary to require: central fact coverage, verbatim citations, year / autonomous jurisdiction in each `text`, theme / category compatibility, `AssertionsDocumentV2` output, useful searches in Evidence Search, total time including repairs and cost per order. `H2` test with an explicit global window entry and context, and a more compact semantic scheme, is an improvement hypothesis; it should be measured with the same model and without relaxing the models / ICs. An additional step of local verification can only fill out determinist fields (indices and version), not invent year, jurisdiction, subject or evidence. Until this comparison is exceeded, the proposed property should continue with `LEGACY` as an initial value.

**Limits:** two 255/449 characters news, one base line per case, one repeat, same provider / model and without service network, Kafka, quota, real search or deployment. LEGACY `maxItems` disadjustment also limits equivalence. Absolute times include variability of the provider; they do not allow infer p95 or an improvement for long news. The detailed local traceability (prompts, responses and `usage`) is left in `/tmp/generate-assertions-two-stage-20261117/`, outside the repository and without credential results.
