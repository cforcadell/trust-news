<a id="generate-assertions-una-llamada-con-salida-compacta"></a>
# Generate Assertions: a compact output call

**Date:**17 November 2026.**Status:** 20 real requests isolated to OpenRouter; no product code, configuration or deployment was changed.

<a id="diseño-de-la-prueba"></a>
## Test design

The current `LEGACY` was compared with three variants of **a single**. They all used `openai/gpt-5-nano`, the same OpenRouter, `json_schema` strict and `provider.require_parameters=true`, without `reasoning=minimal`, forced temperature, retracts or repairs. `MAX_ASSERTIONS=7` was set**before**to import `AssertionBatch`, so the LEGACY scheme and the three compact had the same limit. The [test executor](../../tests/llm-benchmark/generate_assertions_compact_probe.py) reuses the transport and the metrics of the [existing isolated Benchmark](../../tests/llm-benchmark/generate_assertions_isolated.py); it does not invoke the microservice, Kafka, database, quotas or Kubernetes. The maximum cost scheduled was USD 0,20; the real cost was**USD 0,06895840**.

| Variant | What the LLM decides | What the test code is |
| --- | --- | --- |
| `LEGACY` | `AssertionBatch` document complete, with the current prompt and scheme. | Use existing V2 builders. |
| `C1_semantic` | `text`, category, theme, evidence, full context, trust and `search_hints`; does not generate IDs or version. | Assign ID, index and fixed version; valid `Assertion`, `EnrichedAssertion` and `AssertionsDocumentV2`. |
| `C2_jurisdiction_key` | The same as C1, but expresses jurisdiction by means of a scope and code key, plus `applicable_country_codes`. | Expand a finite grammar (`GLOBAL`, `UNKNOWN`, `COUNTRY:XX`, `SUPRANATIONAL:CODE`, `REGION:XX:XX-SUBCODE`, `LOCAL:XX:XX-SUBCODE:LOCALCODE`); valid with current models. Do not consult lists of countries or entities. |
| `C3_wire` | The same semantic fields in short keys, including free names of entities, places, dates and consultations. | Expand field names and the jurisdiction key; it values current models. |

The **code does not infer entities, countries, dates, themes, categories, types of evidence or consultes**from a name configuration. The only tables are enums and fine catalogues already versioned. The free fields remain the responsibility of the LLM. The schemas sent measured 6.574 characters in LEGACY, 6.072 in C1, 5.434 in C2 and 4.043 in C3. In the case of 255 characters, the prompts measured respectively 8.773, 5.340, 4.751 and 5.120 characters. Reduce the input size**no** guarantees less tokens of reasoning or output.

Three versioned synthetic resources were used: [E, three statistical facts and 255 characters](../../tests/data/benchmark/resources/cases/historical/pre-gold-v0/eu-official-statistics-2025-v2.json); [N, four facts from different countries and 449 characters](../../tests/data/benchmark/resources/cases/historical/pre-gold-v0/eu-news-2025-v2.json); and [L, six facts distributed in 2.321 characters](../../tests/data/benchmark/resources/cases/historical/pre-gold-v0/long-europe-2025-synthetic-v1.json), created for this test. E and N were repeated twice per variant; L, once. The order of the variants was alternated. A HTTP call is equivalent to a test; **20 calls, 20 billing answers, zero** repairs.

<a id="las-20-respuestas"></a>
## The 20 answers

`Entrada/salida` are tokens reported by OpenRouter; in parentheses, tokens of reasoning included in the output are shown. `Queries` counts assertions with at least one explicit `suggested_query`. `Válido` means that you passed the domain models and the V2 document, not that the classification is correct.

| No. | Case | Variant | Seconds | Entry / output (reasoning) | USD | Facts | Queries | Contract |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | E | LEGACY | 40,463 | 3.701 / 5.913 (5.184) | 0,00255025 | 3 | 3/3 | Valid |
| 2 | E | C1 | 56,966 | 2.735 / 8.777 (8.000) | 0,00364755 | 3 | 3/3 | Valid |
| 3 | E | C2 | 58,774 | 2.491 / 8.839 (8.320) | 0,00366015 | 3 | 0/3 | Valid |
| 4 | E | C3 | 44,981 | 2.485 / 7.595 (7.040) | 0,00316225 | 3 | 3/3 | Valid |
| 5 | N | C3 | 69,554 | 2.508 / 10.569 (9.792) | 0,00435300 | 4 | 4/4 | Valid |
| 6 | N | C2 | 51,415 | 2.514 / 8.769 (7.872) | 0,00363330 | 4 | 0/4 | Invalid: `applicable_country_codes` in `COUNTRY` |
| 7 | N | C1 | 68,149 | 2.758 / 10.235 (8.640) | 0,00411670 | 4 | 4/4 | Valid |
| 8 | N | LEGACY | 51,969 | 3.724 / 7.113 (5.888) | 0,00303140 | 4 | 4/4 | Valid |
| 9 | E | C1 | 48,232 | 2.735 / 7.478 (6.656) | 0,00301275 | 3 | 3/3 | Invalid: `applicable_country_codes` in `COUNTRY` |
| 10 | E | C3 | 53,471 | 2.485 / 9.346 (8.832) | 0,00375897 | 3 | 3/3 | Valid, but misclassification |
| 11 | E | LEGACY | 29,790 | 3.701 / 5.310 (4.480) | 0,00214777 | 3 | 3/3 | Valid |
| 12 | E | C2 | 49,391 | 2.491 / 8.119 (7.296) | 0,00326847 | 3 | 0/3 | Valid |
| 13 | N | C2 | 35,490 | 2.514 / 5.240 (4.736) | 0,00211226 | 4 | 0/4 | Valid, no explicit hints |
| 14 | N | LEGACY | 55,691 | 3.724 / 9.999 (8.832) | 0,00402452 | 4 | 4/4 | Valid |
| 15 | N | C3 | 48,270 | 2.508 / 7.029 (6.272) | 0,00283332 | 4 | 4/4 | Valid |
| 16 | N | C1 | 54,023 | 2.758 / 9.177 (8.192) | 0,00369350 | 4 | 4/4 | Valid |
| 17 | L | C3 | 55,196 | 2.904 / 9.432 (8.256) | 0,00381432 | 6 | 6/6 | Invalid: incompatible theme and category |
| 18 | L | LEGACY | 57,942 | 4.120 / 10.636 (9.152) | 0,00446040 | 6 | 6/6 | Valid |
| 19 | L | C1 | 86,071 | 3.154 / 11.416 (10.048) | 0,00460890 | 6 | 6/6 | Valid |
| 20 | L | C2 | 45,262 | 2.910 / 7.567 (6.528) | 0,00306862 | 6 | 0/6 | Valid, no explicit hints |

<a id="calidad-y-tiempo-agregados"></a>
## Added quality and time

The four variants selected the 3, 4 and 6 facts expected in each response, with their negations and main figures. This coverage does not amount to quality of classification or search. In the following table, the matches with gold are diagnostic: some synthetic corpus evidence labels support interpretation and no actual source recovery was evaluated. Jurisdiction is compared by expected country; `Queries` requires non-empty lists, without certification of utility.

| Variant | V2 document valid | Median 5 calls | Cost of 5 calls | Gold category | Tema gold | evidence gold | Country | Year in `text` | explicit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| LEGACY | 5/5 | 51,969 s | USD 0,01621434 | 16/20 | 20/20 | 13/20 | 20/20 | 17/20 | 20/20 |
| C1 | 4/5 | 56,966 s | USD 0,01907940 | 17/20 | 19/20 | 13/20 | 19/20 | 17/20 | 20/20 |
| C2 | 4/5 | 49,391 s | USD 0,01574280 | 16/20 | 18/20 | 8/20 | 20/20 | 20/20 | **0/20** |
| C3 | 4/5 | 53,471 s | USD 0,01792186 | **10/20** | 16/20 | 11/20 | 17/20 | 20/20 | 20/20 |

In total, the provider reported 150.016 tokens of reasoning between 168.559 tokens de output (**89,0 %**). C1/C2/C3 reduced the added input tokens against LEGACY, but C1 and C3**increased**The median mixed of five cases per variant is not a p50 production; L has one execution and there is no reliable p95.**Fault that prevents the adoption of a compact:**

- C1 reduced entry, but was slower and more expensive overall; its second E failed by list of countries incompatible with `COUNTRY`. In L was 86,1 s against 57,9 s of LEGACY.
- C2 was fast in L (45,3 s), but returned **zero `search_keywords` and zero `suggested_queries` in its 20 assertions**. In L, he also used `evidence_kind=GENERAL` for six, including figures and policy decisions. The V2 model allows empty lists and `GENERAL`; Evidence Search has a text / context-based backup query, but it was not measured that it recovered as well. The speed coincides with the omitted semantic work, so**is not an equivalent quality improvement**. An N also failed for `applicable_country_codes` in `COUNTRY`.
- C3 maintained explicit claims, but in the second E assigned `DEMOGRAPHY` and 10 category to the three events, although two dealt with inflation and energy; Pydantic accepted it. In L he assigned 1 category to **the six** events, causing incompatibilities of taxonomy. The compression of field names did not guarantee stable classification.
- LEGACY passed the contract on the five calls, although he also omitted `2025` in three texts of the second N. The improvement of the time autonomy of C2 / C3 is real in these examples, but does not compensate for its evidence, consultation or category failures.

<a id="enriquecimiento-por-código-límite-universal"></a>
## Code enrichment: universal limit

**Secure to evaluate or reuse:**assign ID, index and `taxonomy_version` through the existing builder; expand a finite representation of**solo**jurisdiction when LLM has explicitly decided scope and codes, followed by `JurisdictionContext`; validate `TOPIC_CATEGORY_IDS` compatibility. From this finite catalogue, seven themes have only one category allowed and could be received by a general rule; the others need semantic decision. This possible simplification was not tested here. There is also a [Evidence Search](../../api/evidence-search/main.py) backup query formed from `text` and context; using it as a generator hints substitute requires comparing real recovery and avoiding duplicating the query engine.**It should remain semantic:** entity and place names, time reference inferred, non-explicit territorial scope, factual assertion, category when there are several valid, `evidence_kind`, useful consultations and degrees of confidence. None can be resolved with a closed list of entities. The code can verify form, provenance and compatibility, but not convert ambiguous data into certainty.

<a id="decisión"></a>
## Decision

**Do not adopt C1, C2 or C3.** The single-call compact strategy remains a hypothesis, but this formulation did not achieve quality and speed at the same time. A next variant would have to require non-empty hints, preserve the classification of evidence and pass semantic evaluation, not just Pydantic. It must be measured with more long news, alternated repetitions and later search. Until then, `LEGACY` remains as an initial route and current models and ICs are preserved.

Detailed results, prompts, responses and `usage` are in `/tmp/generate-assertions-compact-20261117/`, outside the repository and without credentials. The [synthetic L case](../../tests/data/benchmark/resources/cases/historical/pre-gold-v0/long-europe-2025-synthetic-v1.json) and the test performer are versionable; it was not made commit or push.
