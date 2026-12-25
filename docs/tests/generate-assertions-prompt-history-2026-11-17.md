<a id="estudio-histórico-de-prompts-de-generate-assertions"></a>
# Historical study of Generate Assertions' prompts

**Date:**17 November 2026.**Status:** 15 real calls isolated to OpenRouter; no code, configuration or deployment changes.

<a id="alcance-y-método"></a>
## scope and method

`v0.0.13` tags were compared back. The versioned prompts are grouped into five variants: `v0.0.13`, `v0.0.12`, `v0.0.9.1`-`v0.0.11`, `v0.0.8`-`v0.0.9` and `v0.0.2`-`v0.0.7`. `v0.0.1` lacks a versioned ConfigMap and does not allow to rebuild its effective prompt. Within each group, the text of the ConfigMap's prompt is identical. The most recent tag of each group was tested. For `v0.0.12` and `v0.0.13`, the historical `build_assertions_prompt` function was also run from a temporary file, with its catalog and tag configuration; the above tags make up `PROMPT + Texto a analizar` directly.

The two entries are **synthetic and versions**: [short case of 78 characters](../../tests/data/benchmark/resources/cases/official-gold-v0/01-es-population-final-true-v1.json) and [medium case of 449 characters with four claims](../../tests/data/benchmark/resources/cases/v_comptability/eu-news-2025-v1.json). The second case was executed twice. No news was sent of non-versioned local artifacts. The automatic review rejected this first origin for possible private content; the versioned alternative allowed the completion of the test without that risk.

`openai/gpt-5-nano` was used in 15 applications, through OpenRouter, to reduce the effect of model change. In `v0.0.7`-`v0.0.12`, the historical prompt was sent as text and without scheme imposed by the API, following the OpenRouter route of those tags. The temperature was set at 0,1 for all these variants; some old versions used 0,3 in their historical configuration. In `v0.0.13`, his strict `json_schema` and `provider.require_parameters` were sent, as the common customer does. There were no retracts or repairs: one HTTP request for measurement. The time is from request to full response; it does not include Kafka, administration, subsequent validation or interface. The duration comes from the monotonic watch and the tokens and costs of `usage` of the provider.

<a id="evolución-del-trabajo-solicitado"></a>
## The work requested

| Tags | Prompt base in ConfigMap | Real request with medium case | required output and taxonomy | provide / model versioned |
| --- | ---: | ---: | --- | --- |
| `v0.0.2`–`v0.0.7` | 577 caracteres | 1.046 characters; 256 tokens input | Array JSON of `idAssertion`, `text`, `categoryId`; 10 general categories. | OpenRouter / `arcee-ai/trinity-large-preview:free` |
| `v0.0.8`–`v0.0.9` | 593 | 1.062; 259 tokens | Similarly, with a small drafting adjustment on the minimum context. | Gemini / `gemini-2.5-flash`; ConfigMap also contains Qwen for OpenRouter, inactive. |
| `v0.0.9.1`–`v0.0.11` | 594 | 1.063; 259 tokens | Same, with another small drafting adjustment. | Gemini / `gemini-2.5-flash`; Qwen is still set for OpenRouter, inactive. |
| `v0.0.12` | 8.694 | 10.425; 2.364 tokens | JSON object enriched: canonical category 1–10, free `subcategory`, place, entity, time and jurisdiction context, `search_hints` and trust. It does not yet require `topic_code`, `evidence_kind` or taxonomy. | OpenRouter / `google/gemini-2.5-flash-lite` |
| `v0.0.13` | 3.841 | 8.967 prompt characters plus 6.590 characters scheme; 3.724 tokens input | JSON object with canon category, 32 `topic_code`, 14 `evidence_kind`, `taxonomy_version=routing-taxonomy-v2`, theme / category compatibility, canon context, jurisdiction and `search_hints`. | OpenRouter / `openai/gpt-5-nano` |

The important difference appears between `v0.0.11` and `v0.0.12`: it is moved from extracting and classifying phrases to building the context and search queries by assertion. `v0.0.13` reduces the base text to `v0.0.12`, but adds routing catalogues and a strict scheme that increases the invoiced input. The small changes between `v0.0.7`, `v0.0.9` and `v0.0.11` do not amount to that contract jump.

<a id="tiempos-de-cada-respuesta"></a>
## Time of each response

Each cell includes seconds, total output tokens (including reasoning) and number of assertions. `C` is the short case; `M1` and `M2` are medium-case repetitions.

| Prompt | C | M1 | M2 | Median M1 / M2 | Cost of the three calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| `v0.0.7` | 13,393 s · 785 tok · 1 | 27,924 s · 3.300 tok · 4 | 29,955 s · 3.721 tok · 4 | 28,940 s | USD 0,00315805 |
| `v0.0.9` | 7,821 s · 641 tok · 1 | 14,725 s · 1.748 tok · 1 | 25,384 s · 2.778 tok · 4 | 20,055 s | USD 0,00210290 |
| `v0.0.11` | 11,453 s · 963 tok · 1 | 26,588 s · 2.841 tok · 4 | 20,361 s · 1.884 tok · 4 | 23,475 s | USD 0,00231130 |
| `v0.0.12` | 22,012 s · 2.325 tok · 1 | 51,625 s · 7.258 tok · 4 | 38,762 s · 5.495 tok · 4 | 45,194 s | USD 0,00618145 |
| `v0.0.13` | 28,189 s · 4.148 tok · 1 | 37,267 s · 5.512 tok · 4 | 51,108 s · 8.168 tok · 4 | 44,188 s | USD 0,00736449 |

**Total:**15 completed calls, 15 parseable JSON responses, no repair call; cost reported by the provider:**USD 0,02111819**. The six enriched responses of `v0.0.12` and `v0.0.13` pass their historical Pydantic models. The median of only two medium responses is descriptive; it is not calculated p95 nor presented as a production estimate.

In the medium case, the reasoning tokens were 4.224–5.952 in `v0.0.12` and 4.352–7.040 in `v0.0.13`, a majority of the billed output. This accompanies the increase in time and cost, although it does not allow to separate how much comes from the text of the prompt, the scheme, the number of fields or the internal behavior of the model.

<a id="campos-y-taxonomía-observados"></a>
## Fields and taxonomy observed

- `v0.0.7`, `v0.0.9` and `v0.0.11` returned only `idAssertion`, `text` and `categoryId`: no `topic_code`, `evidence_kind`, context or search. The first medium repetition of `v0.0.9` returned a single statement of four expected; therefore, a rapid response can also omit facts.
- `v0.0.12` returned context, `search_hints`, `context_confidence` and `subcategory`, without routing taxonomy. In the two medium repetitions it produced four assertions.
- `v0.0.13` returned four medium assertions with `[5, 9, 8, 3]` categories and `[HEALTH_PUBLIC_HEALTH, ENVIRONMENT, CULTURE, EDUCATION]` themes, compatible with its catalog. `evidence_kind` changed between the two repetitions, although the themes and categories coincided. His short response used `categoryId=10`, `topic_code=DEMOGRAPHY` and `evidence_kind=STATISTICAL_DATA`.

<a id="interpretación-y-siguiente-medición"></a>
## Interpretation and next measurement

The sample supports that **the simple to enriched output jump matches more input, output and latencia** under a fixed model. It places the main change in `v0.0.12`; `v0.0.13` adds taxonomy and strict format, at a higher cost, but not a median of more than `v0.0.12` in these two repetitions. It does not show that the prompt alone causes the current latences: between tags also changed the provider / historical model and here the output format changes with the contract. No long news or real order has been measured that takes 90 s.

To attribute the problem of long items, the following test should use an explicitly authorized **article for sending to the** provider or a versioned long synthetic case, with equal model, controlled and traces output formats for each attempt, repair and validation. This study does not in itself justify activating a two-phase architecture; first, the time and quality of the complete result should be compared.
