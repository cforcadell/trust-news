# Validators Assermetry: workers, types and behavior

## Objective

This document describes how the validation workers of Assermetry work, which types of validators exist, which algorithm executes each and which modules intervene in the flow.

In the current implementation a worker is an instance of the microservice `api/validate-asertions`. Each worker is identified by its `ACCOUNT_ADDRESS`, publishes configuration through the existing registry/events, and, if automatic, listens for compatible validation requests. IPFS and on-chain registration apply when BLOCKCHAIN is enabled; LIGHT registration and its persisted MongoDB catalog do not require a running chain.

## General vision of the worker

Each `validate-asertions` pod fulfils four responsibilities:

1. **Identity and registration**
   - Use `ACCOUNT_ADDRESS` and `PRIVATE_KEY` as the validator's identity.
   - Build a `ValidatorConfig` with `name`, `type`, `provider`, `model`, dates and `status`.
   - Upload that configuration to IPFS.
   - Record or update the validator in the smart contract with its categories (`VALIDATOR_CATEGORIES`) and the configuration CID.
   - Publish a `new_validator_config` event so that `news-handler` updates its operating cache.

2. **API administrativa**
   - It displays endpoints such as `/registrar_validador`, `/desregistrar_validador`, `/admin/config` and `/verificar`.
   - Allows changing provider, model or categories from the endpoint admin.

3. **Automatic validation worker**
   - Only active if `VALIDATOR_TYPE` belongs to the automatic types: `1`, `2` or `3`.
   - Raise a blockchain listener for `ValidationRequested` events.
   - Raise a Kafka consumer for `LIGHT` requests in `TOPIC_LIGHT_VALIDATION_REQUESTS`.
   - Convert each request to `assertion-validation-payload-v2`, execute the algorithm of the configured type and devuelve/verifica the result.

4. **Persistence of the outcome**
   - In `BLOCKCHAIN` mode, it generates a validation document, uploads it to IPFS and calls `addValidation` in the smart contract.
   - In `LIGHT` mode, it does not touch blockchain or IPFS for the result; it responds by Kafka with `light_validation_completed`.

<a id="modulos-principales"></a>
## Main modules

| Module | Responsibility |
|---|---|
| `api/validate-asertions/main.py` | Worker/API validation. Select algorithm by `VALIDATOR_TYPE`, call LLM, call `evidence-search` when it applies, listen to Kafka/blockchain and record results. |
| `api/common/models/async_models.py` | Define `ValidatorType`, `ValidatorConfig`, weights by type, Kafka models and normalization of results. |
| `api/common/models/protocol_models.py` | Define `assertions-document-v2` and `assertion-validation-payload-v2`, used both in LIGHT and BLOCKCHAIN. |
| `api/common/utils/validator_registry.py` | Filter active, automatic and compatible validators with a category. |
| `api/common/utils/scoring.py` | Calculates weights by validator and results weighted by assertion. |
| `api/source-router` | Discover, rank, and cache domain profiles and routes only for the RAG `LOCAL` strategy. |
| `api/evidence-search/main.py` | Run the RAG plan, retrieve documents with Exa/Tavily, cache and return standardized evidence. |
| `api/news-handler/main.py` | Orchestra commands, generates LIGHT requests, consumes responses and calculates weighted results. |
| `api/news-chain/main.py` | Listen to on-chain events, retrieve IPFS documents and forward requests/results to backend via Kafka. |

## Types of validators

The types are defined in `ValidatorType`:

| ID | Type | Automatic | Default weight v3 | Behavior |
|---:|---|---|---:|---|
| 1 | `LLM_MEMORY_VALIDATION` | Yes | 1.00 | Validate with internal knowledge of the model and reasoning. |
| 2 | `LLM_SEARCH_VALIDATION` | Yes | 1.00 | Validate with LLM and search online when provider/model supports it. |
| 3 | `RAG_EVIDENCE_VALIDATION` | Yes | 1.00 | Validated with LLM, but using evidence recovered by `evidence-search`. |
| 4 | `DETERMINISTIC_VALIDATION` | No | 1.00 | Reserved for non-LLM validators with deterministic rules. In the current worker, it does not run automatic listeners. |
| 5 | `HUMAN` | No | 1.00 | Represents humana/manual. Validation In the current worker only registra/configura is not automatically validated. |

LOCAL RAG has its own v3 override, default **2**; external RAG defaults to 1. Historical v2 weights are listed only in the historical section below.

`1`, `2` and `3` are the only types that run `validate_payload_v2()`. `4` and `5` types can exist as a validator configuration, but `validate-asertions` does not create LLM client or boot Kafka/blockchain listeners for them.

## Common automatic validation algorithm

For any automatic type the base flow is:

1. Receive a `assertion-validation-payload-v2` request.
2. Check that the worker is automatic and has initialized AI client.
3. If the type is RAG (`VALIDATOR_TYPE=3`), request evidence from `evidence-search`.
4. Build the prompt with specific prompt of the type, serialized news context, evidence only in RAG and assertion text.
5. Send the prompt to the configured provider (`mistral`, `gemini`, `openrouter` or `grok`).
6. JSON model pairing with `resultado`, `descripcion` and optionally `confidence`, `sources` and `evidence_used`.
7. For RAG, check the references against the recovered corpus and convert any `TRUE` / `FALSE` without verifiable support to `UNKNOWN`.
8. For delegated online search, keep voting as a non-documentary signal and move your optional links to `sources_declared` with `PROVIDER_SEARCH_UNVERIFIED` base.
9. For memory, identify the base as `MODEL_KNOWLEDGE` and do not publish quotes as evidence used.
10. Return by Kafka in LIGHT or register in IPFS/blockchain in BLOCKCHAIN.

## Classification by behavior

### 1. Memory LLM (`LLM_MEMORY_VALIDATION`)

**Algorithm:** direct inference with LLM.

The worker uses the prompt `LLM_MEMORY_VALIDATION_PROMPT`. The model reasons about assertion with its internal knowledge and context included in the payload. It does not call `evidence-search` and does not activate online search.

**Variables clave:**`VALIDATOR_TYPE=1`, `LLM_MEMORY_VALIDATION_PROMPT`.**Expected use:** Validator fast and cheap, useful as initial signal. It provides no retrieved documentary evidence. Its v3 default weight is 1; the older 0.25 belongs only to historical v2 orders.

### 2. LLM with online search (`LLM_SEARCH_VALIDATION`)

**Algorithm:** LLM inference and online supplier capacity.

The worker uses `LLM_SEARCH_VALIDATION_PROMPT` and delegates the search capability to provider/model.. He does not call the `evidence-search` microservice and therefore does not require sources or present optional links from the provider as provided evidence. The current implementation requires OpenRouter; other providers are reserved until explicit integration of their web tools is available.

In OpenRouter, when `VALIDATOR_TYPE=2`, the model automatically transforms with `:online` suffix. For example, `openai/gpt-5-mini` passes to `openai/gpt-5-mini:online`.

**Variables clave:**`VALIDATOR_TYPE=2`, `LLM_SEARCH_VALIDATION_PROMPT`.**Expected use:** non-documentary signal with more time context than type 1, but without control or verification of the corpus consulted. Its optional sources remain as `sources_declared` and its base is `PROVIDER_SEARCH_UNVERIFIED`. Its v3 default weight is 1; the older 0.50 belongs only to historical v2 orders.

### 3. RAG with evidence (`RAG_EVIDENCE_VALIDATION`)

**Algorithm:**Recovery of evidence + strict validation with LLM.

The RAG worker orchestrates a mandatory strategy. With `LOCAL` he calls `source-router` first, receives `preferred_sources[]` with standardized metadata and sends them to Evidence Search. With `EXT_OFFICIAL_FIRST` or `EXT_ONLY_OFFICIAL` he calls Evidence Search directly without local domains. Finally he injects the evidence recovered in `RAG_EVIDENCE_VALIDATION_PROMPT`.

The RAG prompt requires validation only with the evidence provided. If there is insufficient evidence, the expected behavior is `UNKNOWN` or equivalent insufficiency.

**Key variables:**`VALIDATOR_TYPE=3`, `SOURCE_ROUTER_URL`, `EVIDENCE_SEARCH_URL`, `EVIDENCE_SEARCH_STRATEGY` and `RAG_EVIDENCE_VALIDATION_PROMPT`.**Subbehaviors RAG:**

| Variant | Configuration | Behavior |
|---|---|---|
| RAG LOCAL | `EVIDENCE_SEARCH_STRATEGY=LOCAL` | Source Router discovers and classifies domains; Evidence Search is restricted to eligible domains. |
| RAG Preferred Officer | `EVIDENCE_SEARCH_STRATEGY=EXT_OFFICIAL_FIRST` | The provider priorities official sources and then allows for a general search. |
| Official RAG only | `EVIDENCE_SEARCH_STRATEGY=EXT_ONLY_OFFICIAL` | The provider searches for official sources and Evidence Search discards unofficial results. |
| RAG without search credentials | Empty `API_KEY_PROVIDER` | It fails explicitly; it does not create placeholders or static domains. |
| RAG with Exa/Tavily | `API_KEY_PROVIDER` configured | Run real queries, merge results, deduplicate URLs and limit results. |

**Expected use:** Validator of greater operational confidence because the decision is linked to evidence explicitly recovered. Its default weight is `1.00`; this is a configurable aggregation input, not proof of factual superiority.

### 4. Deterministico (`DETERMINISTIC_VALIDATION`)

**Algorithm:**exact rules or programmatic checks.

This type is defined for validations that do not depend on LLM: for example, validations against official databases, format rules, cryptographic checks or deterministic APIs.

In the current worker there is no automatic implementation for this type. If `VALIDATOR_TYPE=4`, the service is registered as a validator, but does not create AI client or listen to automatic requests.

**Expected use:** maximizes confidence when the domain allows for objective testing. That's why its weight is `1.00`.

<a id="5-humano-human"></a>
### 5. Human (`HUMAN`)

**Algorithm:** manual decision external to the automatic worker.

This type represents a human validator or an organization that issues validations outside of the automatic flow of `validate-asertions`.

In the current worker there is no automatic list for `HUMAN`. It is used as classification and configuration, not as LLM agent.

**Expected use:** auxiliary or audit signal. Its v3 configuration default is 1, but there is no automatic human executor. The old 0.10 belongs only to historical v2 orders; a formal review workflow remains future work.

## Execution modes

### Modo LIGHT

`news-handler` selects validators from your cache with `light_validators_for_category()`. The filter requires active validator, automatic type (`1`, `2` or `3`) and support of the category of the assertion.

For each assertion and validator, it publishes a `light_validation_request` in Kafka. The worker who matches `validator_id == ACCOUNT_ADDRESS` processes the message and responds with `light_validation_completed`.

LIGHT does not publish the document in IPFS or record the validation in blockchain. It saves results in Mongo with sources, evidence, confidence, error and response time.

### Modo BLOCKCHAIN

The assertion document is uploaded to IPFS and registered on-chain. When the contract issues `ValidationRequested`, the corresponding automated worker retrieves and validates the `AssertionsDocumentV2` from IPFS, locates the assertion by `assertion_index`, builds `assertion-validation-payload-v2`, executes the algorithm, uploads the validation document to IPFS and records the result with `addValidation`. Any previous form of the document is rejected.

`news-chain` also listens to contract events and forwards traces/results to Kafka to keep the backend synchronized.

## Setup by worker

The current classification of each worker is decided by environment variables:

| Variable | Funcon |
|---|---|
| `VALIDATOR_NAME` | Public name of the validator in its IPFS config. |
| `VALIDATOR_TYPE` | algorithm / behavior. Type |
| `VALIDATOR_CATEGORIES` | Categories the validator accepts. |
| `AI_PROVIDER` | LLM supplier: `mistral`, `gemini`, `openrouter`, `grok` or `none`. |
| `MODEL` | Model used by the supplier. |
| `API_URL` | Endpoint of the supplier. |
| `TEMPERATURE` | LLM temperature. |
| `EVIDENCE_SEARCH_URL` | Internal micro-service evidence URL. |
| `EVIDENCE_SEARCH_STRATEGY` | Mandatory RAG strategy: `LOCAL`, `EXT_OFFICIAL_FIRST` or `EXT_ONLY_OFFICIAL`. Not defined for other types. |

In Kubernetes, `k8s/apis/validate-asertions/base/configmap-common.yaml` defines defaults and prompts. Local overlays specialize each worker. In the current local configuration:

| Worker | Type | Provider/model | Behavior |
|---|---:|---|---|
| `worker-1` | 3 | OpenRouter + `meta-llama/llama-3.1-8b-instruct` | RAG `EXT_ONLY_OFFICIAL`. |
| `worker-2` | 3 | OpenRouter + `qwen/qwen3-30b-a3b-instruct-2507` | RAG `EXT_OFFICIAL_FIRST`. |
| `worker-3` | 3 | OpenRouter + `mistralai/mistral-small-24b-instruct-2501` | RAG `LOCAL`. |

## Scoring and weighted result

### Consensus-v3 (Phase 1)

New orders snapshot the configured weights in MongoDB when the order is created. The validator type and strategy are frozen when News Handler assigns the validators. The effective weight equals the configured value, independently of model and reputation.

| Type / strategy | Default weight |
|---|---:|
| `LLM_MEMORY_VALIDATION` | 1 |
| `LLM_SEARCH_VALIDATION` | 1 |
| `RAG_EVIDENCE_VALIDATION` with `LOCAL` | 2 |
| `RAG_EVIDENCE_VALIDATION` with external strategies | 1 |
| `DETERMINISTIC_VALIDATION`, `HUMAN`, other types | 1 |

The LOCAL override is a configuration key, `RAG_EVIDENCE_VALIDATION_LOCAL`. The real validator type remains 3. TRUE and FALSE weights determine the result. A tie or no decisive votes gives UNKNOWN. UNKNOWN is informative and pending or failed responses do not contribute. The response includes indicators for unanimity, disagreement, disagreement with preselected domains, absence of their decisive confirmation, provisional status and pending/unanswered counts.

Configuration is stored in the separate MongoDB document `validator_consensus_weights_v3`. Existing Admin GET/PUT `/config/validator-type-weights` exposes it. The GUI uses the existing authenticated component route `/backend/admin/llm/components/consensus` with the same trust-admin authorization. Changes affect subsequently created orders. The existing per-assertion distribution and decision contract is extended, and News Handler persists the consensus on each accepted validation or deadline closure. The GUI continues to derive the global document result from assertion verdicts.

The administrative GET returns, for example:

```json
{
  "config_id": "validator_consensus_weights_v3",
  "version": "consensus-v3",
  "weights": {
    "LLM_MEMORY_VALIDATION": 1,
    "LLM_SEARCH_VALIDATION": 1,
    "RAG_EVIDENCE_VALIDATION": 1,
    "DETERMINISTIC_VALIDATION": 1,
    "HUMAN": 1,
    "RAG_EVIDENCE_VALIDATION_LOCAL": 2
  },
  "updated_at": null
}
```

A PUT accepts a partial weight map, for example `{"weights":{"RAG_EVIDENCE_VALIDATION_LOCAL":2.5}}`. Values must be positive finite numbers. Admin creates the new configuration on startup if absent, leaving the legacy configuration document available to historical orders.

Example with two FALSE votes of weight 1 and one LOCAL TRUE vote of weight 2:

```json
{
  "verdict": "UNKNOWN",
  "decision_status": "NO_CONSENSUS",
  "reason_code": "TRUE_FALSE_WEIGHT_TIE",
  "consensus_policy_version": "consensus-v3",
  "scores": {"TRUE": 2, "FALSE": 2, "UNKNOWN": 0},
  "indicators": {
    "disagreement": true,
    "preselected_disagreement": true,
    "preselected_unconfirmed": false,
    "unanimous": false,
    "pending_count": 0,
    "unanswered_count": 0,
    "provisional": false
  }
}
```

Historical orders use their existing consensus and frozen weights. Historical records without a stored result remain readable with the legacy consensus-v2 algorithm and its historical weight lookup. Existing records are not backfilled. No Kafka or IPFS/blockchain document schema change is required.

### Reading a graded assessment

Summary groups assertions by category. Workbench uses the same category for its badge and filter. The consensus detail shows the recorded verdict's explanation, individual validator outcomes and frozen weights. The order phase distinguishes provisional from final conclusions, including orders closed with outstanding validations.

| Recorded verdict | Agreement across the assigned validators | Category |
| --- | --- | --- |
| TRUE | All completed TRUE, at least two assigned | Supported |
| TRUE | Any other case | Favourable assessment |
| UNKNOWN | Any case | Inconclusive |
| FALSE | Any case except full agreement | Unfavourable assessment |
| FALSE | All completed FALSE, at least two assigned | Refuted |

A single assigned validator is identified as an individual assessment. Decisive coverage is the fraction of total assigned weight cast as TRUE or FALSE. At or below one half, the GUI flags limited coverage. For example, two abstentions of weight 1 and one TRUE vote of weight 2 produce a favourable assessment with 50% in favour, 50% abstaining and limited coverage. LOCAL disagreement describes conflicting decisive votes involving the preselected-domain validator.

### Historical consensus-v2

Consensus-v2 froze the validator type weight and reputation for each
validation created under that policy. Their product is the effective weight. Legacy records without a
snapshot use a dynamic lookup and are marked accordingly. Type weights are
configurable; the code defaults are:

| Type | Default weight |
|---|---:|
| `LLM_MEMORY_VALIDATION` | 0.25 |
| `LLM_SEARCH_VALIDATION` | 0.50 |
| `RAG_EVIDENCE_VALIDATION` | 1.00 |
| `DETERMINISTIC_VALIDATION` | 1.00 |
| `HUMAN` | 0.10 |

Reputation defaults to `1.0`. Completed results contribute their effective
weight to `TRUE`, `FALSE` or the `UNKNOWN` abstention bucket; execution errors
are counted and excluded from voting. Decisive coverage is the combined
`TRUE` and `FALSE` weight divided by all completed weight. No completed votes,
no decisive votes, coverage at or below 0.5, or a weighted tie returns
`UNKNOWN` with a corresponding status and reason. Otherwise, the greater
decisive weight determines the verdict. The response includes distributions,
counts, policy version and per-validator details. These weights and results are
not calibrated probabilities or proof of factual correctness.

## Classification summary

| Clase | Tipos | Source of truth | Automation | Operational trust |
|---|---|---|---|---|
| LLM puro | `LLM_MEMORY_VALIDATION` | Knowledge of the model + context | Alta | Baja-media |
| LLM online | `LLM_SEARCH_VALIDATION` | LLM Provider with Search | Alta | Media |
| RAG | `RAG_EVIDENCE_VALIDATION` | Evidence recovered and cached | Alta | Alta |
| Programme | `DETERMINISTIC_VALIDATION` | Exact rules / APIs | Not implemented in current worker | Very high if implemented by domain |
| Manual | `HUMAN` | Revision humana | Not implemented in current worker | Depends on the external process |
