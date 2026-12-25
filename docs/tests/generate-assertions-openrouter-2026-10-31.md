<a id="benchmark-aislado-de-generateassertions--2026-10-31"></a>
# Benchmark isolated from GenerateAssertions - 2026-10-31

<a id="alcance-y-controles"></a>
## scope and controls

This benchmark invoked OpenRouter directly from the test performer.
Reuse the prompt and the scheme of the
`api/generate-asertions/main.py`; does not call Assermetry, Kafka, services
database and Kubernetes. No change in production configuration.

Before the execution it was verified that `EVIDENCE_EXTRACTION_MODE` was in
`DIRECT`. Gemini (B4) was excluded from this execution.

The main campaign used five *gold * cases, two repetitions and three cases
configurations: B0, B1 and B2. The plan published before the calls provided for
30 main executions, 3 *preflights*, 33 minimum calls and a cost of
USD 0,0191014. Each HTTP attempt, including a transport retraction or a
scheme repair, is recorded and consumes the limit.

<a id="resultado-de-la-campaña-completa"></a>
## The result of the full campaign

Articles: [manifest](../../tests/data/evaluation/artifacts/generate-assertions-openrouter-two-more-b0-b2-20261031/manifest.json), [metric](../../tests/data/evaluation/artifacts/generate-assertions-openrouter-two-more-b0-b2-20261031/metrics.json) and [detail tabular](../../tests/data/evaluation/artifacts/generate-assertions-openrouter-two-more-b0-b2-20261031/comparison.csv).

| Configuration | Executions | Success | p50 | p95 | F1 of extraction | Repairs | Cost of executions (USD) | Cost included *preflight* (USD) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| B0 · `openai/gpt-5-nano` | 10 | 100% | 12,019 s | 17,565 s | 1,000 | 0% | 0,01131150 | 0,01214800 |
| B1 · `openai/gpt-5-nano` with `reasoning=minimal` | 10 | 90% | 2,181 s | 6,609 s | 0,667 | 20% | 0,00152409 | 0,00186946 |
| B2 · `openai/gpt-4.1-nano` | 10 | 70% | 4,478 s | 5,183 s | 0,286 | 80% | 0,00285152 | 0,00319264 |

The campaign completed the 30 executions and recorded 45 calls to the provider:
30 main attempts, 10 schema repairs and 5 *preflights*. The cost
real known is USD 0,01721010, a 9,9% below the previous estimate.
The costs are calculated from the work log of each call of the provider, too.
when an execution row ends up failing after a billing response.

<a id="lectura-de-los-resultados"></a>
## Reading of the results

- B0 was the only successful and perfect F1 configuration in the ten cases.
  It is the quality reference option, with the highest latency and cost.
- B1 greatly reduces latency and cost, but it loses quality and presents a
  I failed. `minimal` mode did not report tokens of reasoning in this sample.
- B2 had the highest repair rate and three failures; it is not an alternative
  reliable for this flow despite its low cost.

The p95 percentile is descriptive: each configuration has only ten
and so should not be interpreted as a robust estimate of
production.

<a id="muestra-parcial-b3"></a>
## Partial sample B3

The initial session without Gemini left a campaign interrupted before completing
the matrix. Their artifacts remain in
[the partial manifest](../../tests/data/evaluation/artifacts/generate-assertions-openrouter-two-more-no-gemini-20261031/manifest.json).

Only B3 has two complete main executions in that campaign: latency
average 265,315 s, F1 0,000 and USD cost 0,00889644. It does not mix with the
comparison from above because it does not reach the two repetitions of the five
cases. No more B3 calls were sent to respect the agreed total limit.

<a id="límites-y-contabilidad-global"></a>
## Global accounting and limits

The two campaigns of this band recorded 65 calls and USD 0,03770656. Al
include the persistent artifacts of the previous tandas, the total is 84
known calls and USD 0,06124167. Both values remain below
the authorised limits of 100 calls and EUR 0,50.

<a id="reproducibilidad"></a>
## Reproducibility

The executor and his tests are in:

- `tests/llm-benchmark/generate_assertions_isolated.py`
- `tests/llm-benchmark/test_generate_assertions_isolated.py`

The unit suite ended with 12 tests. The executor supports a
Community policy, economic policy, economic policy, economic policy
configurations, segment resumption and correct accumulation of the
Failed billing costs.
