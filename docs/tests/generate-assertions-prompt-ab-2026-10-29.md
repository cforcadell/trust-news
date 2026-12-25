<a id="comparación-de-prompts-de-generate-assertions--2026-10-29"></a>
# Generate Assertions Prompts Comparison - 2026-10-29

Decision: **maintain the original prompt**. In this small test, remove the
example JSON or compact instructions reduced input tokens, but
did not improve latency and produced observable quality losses.

<a id="método"></a>
## Method

- `kind-trust-news` local cluster, `generate-asertions` service, model
  `openai/gpt-5-nano` configuration via OpenRouter. Same image, scheme
  structured and three texts for all variants.
- Cases: `eu-official-statistics-2025-v2`,
  `spain-official-statistics-2025-v2` and `eu-institutions-and-law-v1` of
  `tests/data/benchmark/resources/cases/historical/pre-gold-v0/`. Each case
  contains three factual statements.
- Only `PROMPT` was temporarily changed in the ConfigMap and the
  deployment before each batch. The generation was invoked within the pod
  by `extract_assertions_from_text`, without reading the key to the provider or
  consume user's name in `/extraer`. The duration and use of
  tokens registered by the service; no quotas or latency were measured HTTP.
- An execution by case and variant, in original order → without example →
  Compact. Therefore, time differences are not an estimate
  robust statistics and may include variation of the provider.

| Prompt | Instruction characteristics | Input Tokens, medium | Tokens de output, sum | Medium duration | Valid responses / repairs |
| --- | ---: | ---: | ---: | ---: | --- |
| Original | 3.841 | 3.701 | 21.201 | 52,0 s | 3/3; 0 |
| No example JSON | 2.689 | 3.386 | 26.637 | 56,5 s | 3/3; 0 |
| Compacto | 741 | 2.930 | 28.138 | 65,0 s | 3/3; 0 |

Case-by-case duration in the order indicated: original `52,0 / 48,5 / 55,8 s`;
without example `56,5 / 55,1 / 76,9 s`; compact `45,8 / 65,0 / 100,8 s`.
The nine responses contain three assertions and pass the Pydantic scheme,
But that doesn't amount to maintaining semantic quality.

<a id="revisión-de-calidad"></a>
## Quality review

- In the case of the RGPD, the original retains «se aplica desde 2018, no desde
  2020»; both shortened variants omit «no desde 2020» denial. The gold
  2020, in contradiction to the text of the
  input, so the automatic matching makes it incompatible
  even for the original. This difference was directly revised in the
  assertions generadas.
- In the case of Spain / Germany / France, the compact prompt assigns
  `jurisdiction.scope=GLOBAL` at the three assertions, while the original
  and the unillustrated variant assign respectively `COUNTRY/ES`,
  `COUNTRY/DE` and `COUNTRY/FR`. Also omit `100 %` in suggested consultations
  France.
- The unillustrated variant retains «según las estadísticas demográficas
  oficiales» in an assertion, although the original eliminates that attribution
  Not essential.
- The existing generation evaluator detects lexic pairing in the
  three cases, but his `PARTIAL` diagnoses include gold notes
  imperfect. This label has not been used as an equivalence test.

<a id="estado-final"></a>
## Final state

The complete original content of the ConfigMap was restored, the
deployment and it was found that it was available. The active `PROMPT` and the
other ConfigMap values match those prior to the test. I don't know.
modified the versioned ConfigMap and the production code.

The hypothesis that shortening only the prompt accelerates the generation is not left
backed by this sample. A next optimization would have to preserve
the denials and jurisdiction, and control the volume of tokens generated;
would require a new matching test before it is activated.
