# LLM Use and Versioned Defaults

Reference checked against the v0.0.14 checkout on 24-12-2026. These are
manifest defaults, not observations of deployed models or recommendations
about current provider availability. Persistent administrative overrides can
change the effective model; record that configuration with each evaluation.

## Components

Generate Assertions extracts factual candidates and validates their schema
and taxonomy. Source Router classifies discovered domain candidates under
closed enums and deterministic eligibility rules. Validators assess assertions;
only RAG reconstructs documentary citations from contexts held by Assermetry.
Evidence Search retrieves documents without an LLM; News Handler aggregates
results without an LLM. Shared transports are in `api/common/llm/`.

| Component | Versioned prod default | Local distinction |
| --- | --- | --- |
| Generate Assertions | `openai/gpt-5-nano` | P23REG `openai/gpt-oss-120b`, `fp16`, experimental |
| Source Router | `google/gemini-2.5-flash-lite` | Same base default; one replica |
| Worker 1, RAG `EXT_ONLY_OFFICIAL` | `meta-llama/llama-3.1-8b-instruct` | Same configured model |
| Worker 2, RAG `EXT_OFFICIAL_FIRST` | `qwen/qwen3-30b-a3b-instruct-2507` | Same configured model |
| Worker 3, RAG `LOCAL` | `mistralai/mistral-small-24b-instruct-2501` | Same configured model |

Sources: [generator base](../../k8s/apis/generate-asertions/configmap.yaml),
[local experiment](../../k8s/apis/generate-asertions/overlays/local/patch-classification.yaml),
[Router](../../k8s/apis/source-router/base/configmap.yaml),
[worker 1](../../k8s/apis/validate-asertions/overlays/prod/worker-1/patch-resources.yaml),
[worker 2](../../k8s/apis/validate-asertions/overlays/prod/worker-2/patch-resources.yaml),
[worker 3](../../k8s/apis/validate-asertions/overlays/prod/worker-3/patch-resources.yaml).
Provider availability and suitability of these configured models require
separate verification before changing or deploying them; this audit made no
provider inference calls.

The local [P23REG configuration](../../tests/llm-benchmark/config/generate-assertions-quality/p1_interaction.json) extends semantic classification with per-claim time and territory rules. It preserves the named producer and study when the article attributes the result to them. See the [isolated comparison](../tests/generate-assertions-quality/generate-assertions-p1-interaction-2026-12-31.md).

## Configuration and Budgets

The [runtime configuration contract](llm-runtime-configuration.md) defines
ConfigMap/Secret defaults, MongoDB overrides and effective in-memory settings.
The external administrative LLM interface allows provider, model and
temperature with server-assigned versioning. It never accepts credentials.

Generator HTTP attempts default to 120 s; an explicit `LLM_TIMEOUT` takes
precedence. Router uses classification/total/client budgets of 90/120/135 s.
LIGHT concurrency is five per worker, with 30 uncommitted Kafka records per
worker. These limits do not establish end-to-end latency guarantees.

Consensus weights are independent of model cost or declared reasoning
capability. New orders use v3 defaults 1, with LOCAL RAG=2; historical v2
weights and reputation semantics remain in [the validator reference](validator-summary.md).
They are not calibrated accuracy estimates.

## Evaluation Before Adoption

Compare extraction fidelity, valid candidate coverage, evidence relevance and
sufficiency, citation integrity, semantic grounding, errors, cost and latency
on reviewed cases. Keep corpus, acquisition strategy and budgets comparable.
A newer or larger model does not itself establish improved verification.
Use [the isolated benchmark](../tests/llm-benchmark.md) for experiments and
[the evaluation guide](../tests/evaluation.md) for integrated measurements.
F01-C remains development-only. Prod enforces OFF/WARM; FULL/COLD and the
viewer require authorized development evaluation and private storage.

The [old model research note](../deprecated/architecture/llm-research-2026-09-20.md)
is archived because its candidate names and catalog claims were unverified
and its defaults and weighting discussion were superseded. Do not copy it
into environment configuration.
