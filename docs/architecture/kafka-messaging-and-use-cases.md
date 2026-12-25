# Annex: Kafka courier and cases of use Assermetry

## General Vision

Assermetry uses Kafka as an asynchronic bus between microservices. The main pattern is:

1. news-handler creates an order and publishes a petition.
2. A specialized microservice consumes that request.
3. The microservice publishes a response or event.
4. news-handler consumes responses, updates MongoDB and advances the order status.

The main order collection is maintained in MongoDB using News Handler's `MONGO_COLLECTION` (`news` in the current manifests). Events use `MONGO_EVENTS_COLLECTION` (`events` in the current manifests).

## Services involved

| Service | Rol |
|---|---|
| news-handler | Main Orchestrator, API consumed by frontend/gateway, command status, validator cache |
| generate-asertions | Generates assertions from text |
| ipfs-fastapi | Upload and read documents from IPFS |
| news-chain | Integrates smart contract and listens to blockchain events |
| validate-asertions | Validator validation worker |
| evidence-search | Internal HTTP service for RAG evidence; does not consume Kafka |
| admin | Assessments and model recommendations |

<a id="topics-principales"></a>
## Main Topics

Names can be set by environment, but the usual values are:

| Topic | Productor | Consumer | Main messages |
|---|---|---|---|
| fake_news_requests_generate | news-handler | generate-asertions | generate_assertions |
| fake_news_requests_ipfs | news-handler | ipfs-fastapi | upload_ipfs |
| fake_news_requests_blockchain | news-handler | news-chain | register_blockchain |
| fake_news_requests_validate | news-chain or inherited flow | validate-assertions / inherited orchestration | request_validation |
| fake_news_requests_light_validation | news-handler | validate-asertions | light_validation_request |
| fake_news_responses | All workers | news-handler | responses and events |

Note: in code there are historical faults trustnews.validation.requests and trustnews.validation.responses, but the current ConfigMaps point the flow light to fake_news_requests_light_validation and fake_news_responses.

<a id="entrega-at-least-once-y-reintentos"></a>
## At-least-eleven and retracts delivery

Generate Assertions, News Handler, Validator, IPFS, News Chain and Admin share `api/common/utils/kafka_delivery.py`'s `consume_at_least_once()` engine. Kafka keeps the group's messages and offsets. Each producer uses native idemptency, projection and an application budget of 3,5 MiB. A publication is only considered confirmed after receiving the ACK from the broker.

Consumers disable self-commit. The execution window replaces places as records arrive and finish tasks, until the concurrence is configured (five tasks for LIGHT). The unconfirmed log window is limited to six times that concurrence (30 records per worker LIGHT). Each partition confirms the offset following the last processed message of its consecutive prefix. If there is an earlier failure, the subsequent messages of that partition can be repeated. The rebalancing cancels the tasks of the revoked generation and delegates their recovery to group Kafka.

The `kafka_record_timing` event correlates order, assertion, validator, topic, partition and offset. It records the waiting from the timestamp Kafka, processing including the redeals, the publishing time up to ACK and the total running time.

`KAFKA_MAX_RETRIES=3` provides three additional retracts to the initial attempt, with exponential waiting of 2, 4 and 8 seconds and 30 seconds ceiling. Permanent errors do not consume additional retries. When functional correlation exists, the engine can publish a compact terminal error; it confirms the offset only after its ACK. If the terminal resolution fails, keep the offset pending and try again after waiting. The attempt counter is kept in memory.

The at-least-11 delivery allows you to repeat inferences and searches even after you have published a response before confirming the offset. News Handler uses MongoDB's assignments, transitions and results to keep the order status and avoid reopening a finished one. The users of generation and validation consult the eligibility of the operation before starting work. The internal consultation returns a boolean and uses existing S03 service identities. An order can end between the consultation and an operation already initiated. The consumption of quotas is identified by functional operation. In lockchain, the status of the chain and the outstanding transactions are consulted before resending; real acceptance of these scenarios is required. A HTTP without ACK post returns error and uses the state and the order's quotas to solve the failure.

Private delivery volumes are removed from the base manifests. Kafka is the source of message recovery; the evaluation storage and the other PVC are maintained. The loss of intermediate results implies possible repetition of recoverable operations. No exact guarantee is claimed -eleven.

<a id="acciones-kafka-normalizadas"></a>
## Standard Kafka actions

### generate_assertions

Posted by news-handler a fake_news_requests_generate.

Payload conceptual:

{"action": "generate_assertions," "order_id": "uuid," "payload": {"text": "text of the news," "validation_mode": "BLOCKCHAIN" - 124; LIGHT "}

Expected response:

{
  "action": "assertions_generated",
  "order_id": "uuid",
  "payload": {
    "text": "texto original",
    "assertions": [
      {
        "idAssertion": "1",
        "text": "asercion factual",
        "categoryId": 1
      }
    ],
    "publisher": "generate-asertions",
    "validation_mode": "BLOCKCHAIN | LIGHT",
    "assertions_document": {
      "schema_version": "assertions-document-v2",
      "assertions": []
    }
  }
}

If failed, statements_not_generated is published with error and number of attempts.

## Use case 1: normal publication with blockchain

Objective: to publish a news story, generate assertions, upload document to IPFS, register post in blockchain and request automatic validations.

Flow:

1. Customer calls news-handler, usually POST / publicNew.
2. news-handler creates order in MongoDB with initial status.
3. news-handler publishes generation_assertions in fake_news_requests_generate.
4. generate-assertions consumes, generates assertions and publishes assertions_generated in fake_news_responses.
5. news-handler consume assertions_generated.
6. If validation_mode=BLOCKCHAIN, valida/normaliza statements-document-v2 and publishes upload_ipfs in fake_news_requests_ipfs.
7. ipfs-fastapi uploads document to IPFS and responds ipfs_uploaded.
8. news-handler consumes ipfs_uploaded, saves cid and publishes register_blockchain in fake_news_requests_blockchain.
9. news-chain records the post in the contract. The contract selects validators by category.
10. news-chain publishes blockchain_registered in fake_news_responses.
11. news-handler saves postId, tx_hash, assertions, validations expected by assertion and validators_pending.
12. The contract issues ValidationRequested for each validador/asercion.
13. Each validation-aserstions instance listens to blockchain events filtered by its ACCOUNT_ADDRESS.
14. If VALIDATOR_TYPE is automatic, it validates the assertion: type 1 memory, type 2 online, type 3 RAG.
15. validate-aserstions uploads validation document to IPFS and registers validation in blockchain.
16. news-chain detects or consumes validation and publishes validation_completed.
17. news-handler consumes validation_completed, updates validations, recalculates pending and, if it all ends, marks status=VALIDATED.
18. The order endpoint returns assertion_results with weighted scores.

## Use case 2: LIGHT validation without blockchain/IPFS

Objective: to validate assertions quickly using Kafka, without registering news or validations in blockchain.

Flow:

1. Client publishes with validation_mode=LIGHT.
2. Assertions are generated as in normal flow.
3. news-handler detects validation_mode=LIGHT upon receiving assertions_generated.
4. Don't send IPFS or blockchain.
5. Create local document and calculate active validators from validators_cache by on-chain category.
6. Non-automatic validators filter: excludes DETERMINISTIC_VALIDATION and HUMAN.
7. Post a message by asercion/validador in fake_news_requests_light_validation with action=light_validation_request and assertion-validation-payload-v2 online.
8. Each worker validate-asers consumes the topic, but only processes messages whose validater_id matches your ACCOUNT_ADDRESS.
9. The worker validates according to VALIDATOR_TYPE and publishes light_validation_completed in fake_news_responses.
10. news-handler saves validation in order and in validations collection.
11. When no outstanding, mark the command as VALIDATED.

light_validation_request conceptual payload:

{
  "action": "light_validation_request",
  "order_id": "uuid",
  "payload": {
    "validation_mode": "LIGHT",
    "assertion_index": 0,
    "idAssertion": "1",
    "assertion_text": "asercion",
    "categoryId": 1,
    "validator_id": "0x...",
    "original_text": "texto completo",
    "correlation_id": "order:assertion:validator"
  }
}

Concept answer light_validation_completed:

{
  "action": "light_validation_completed",
  "order_id": "uuid",
  "payload": {
    "validation_mode": "LIGHT",
    "assertion_index": 0,
    "idAssertion": "1",
    "validator_id": "0x...",
    "categoryId": 1,
    "verdict ': 1,
    "description": "...",
    "confidence": "HIGH",
    "sources": [],
    "sources_declared": [],
    "evidence_used": [],
    "evidence_validation": {
      "status": "UNVERIFIED | VERIFIED | UNSUPPORTED | NOT_APPLICABLE",
      "basis": "PROVIDER_SEARCH_UNVERIFIED | RETRIEVED_EVIDENCE | MODEL_KNOWLEDGE"
    },
    "correlation_id": "order:assertion:validator",
    "error": null
  }
}

## Use case 3: RAG validator with evidence-search

Objective: to validate an assertion using external evidence managed by Assermetry, not by the LLM provider.

Worker Configuration:

- VALIDATOR_TYPE: "3"
- EVIDENCE_SEARCH_URL: "http://evidence-search.apis.svc.cluster.local:8074"

Flow:

1. The worker receives a request for validation by blockchain event or Kafka light.
2. For `LOCAL`, run `POST /routes/resolve` on Source Router; `EXT_*` strategies omit this step.
3. Source Router consults `source_routes_v2` and `domain_profiles_v1`; in MISSING/STALE discovers real URLs, ranks in a LLM batch and applies elegibilidad/ranking in code.
4. The worker runs `POST /search/evidence`; with `LOCAL` attached `preferred_sources[]` complete.
5. Evidence Search query Exa/Tavily and build evidencia/chunks; does not know path memory.
6. The worker injects the evidence into the RAG prompt by `common/llm`.
7. The LLM must respond using those evidence only.
8. The answer may include confidence and evidence_used.
9. news-handler keeps those fields and frontend shows them.

## Use case 4: Validator online via OpenRouter

Objective: to use a model with online search of the supplier.

Configuration:

- VALIDATOR_TYPE: "2"
- AI_PROVIDER: "openrouter"
- MODEL: "openai/gpt-5-mini"

Behavior:

- The worker does not call evidence-search; the online search is derived from `VALIDATOR_TYPE=2`.
- For OpenRouter, send the model with suffix :online.
- The prompt asks to search for current information; it does not require sources because Assermetry does not receive the supplier's private corpus.
- The vote is retained with `basis=PROVIDER_SEARCH_UNVERIFIED`.
- Optional links are published as `sources_declared`; never as `evidence_used`.

## Use case 5: human or deterministic validator

Objective: to register validators that should not yet participate in automatic validation.

Deterministic configuration:

- VALIDATOR_TYPE: "4"
- AI_PROVIDER: "none"

Human configuration:

- VALIDATOR_TYPE: "5"
- AI_PROVIDER: "none"

Behavior:

- They're registered against smart contract.
- They post or update cache validator config.
- They don't raise automatic validation listeners.
- They don't consume Kafka light.
- They don't call LLM.
- They don't call evidence-search.

## Validator configuration events

When a validator is registered, updates config or bootes, validate-aserstions publishes new_validator_config in fake_news_responses.

Payload conceptual:

{
  "action": "new_validator_config",
  "order_id": "",
  "payload": {
    "validator": "0x...",
    "ipfs_hash": "Qm...",
    "config": {
      "name": "...",
      "type": 3,
      "provider": "openrouter",
      "model": "...",
      "status": 1
    },
    "categories": [1, 2],
    "source": "startup_existing",
    "timestamp": "ISO-8601"
  }
}

news-handler consumes this event and updates validators_cache.

The cache adds operating fields that are not part of IPFS:

{
  "validator_type": 3,
  "reputation": 1.0,
  "metrics_reset_at": null
}

## Result calculation after validation messages

News Handler persists assertion results when processing responses and closing
orders. New orders use consensus-v3, with their weight configuration frozen at
creation and validator type/strategy/effective weight frozen at assignment.
Defaults are 1 per type/external RAG and 2 for LOCAL RAG. There is no reputation
multiplier, division by validator count or minimum decisive coverage rule.

Only completed TRUE/FALSE votes compete by weight. UNKNOWN is an abstention;
pending / error responses do not vote. Equal TRUE / FALSE weight or no decisive
votes returns UNKNOWN with a reason. The result includes disagreement and
provisional indicators. A LOCAL TRUE of weight 2 versus two external FALSE
votes of weight 1 each is a tie, not a factual majority.

Historical orders preserve v2 and legacy behavior without automatic migration.
See [validator consensus](validator-summary.md) and the shared
[scoring implementation](../../api/common/utils/scoring.py). The removed
pre-v2 example that divided weights by validator count is not current policy.

## Relevant order states

| State | Meaning |
|---|---|
| ASSERTIONS_REQUESTED | It was requested to generate assertions |
| DOCUMENT_CREATED | locally prepared document |
| IPFS_UPLOADED | Document uploaded to IPFS |
| BLOCKCHAIN_REGISTERED | Notice registered in smart contract |
| VALIDATION_PENDING | There are still validations |
| VALIDATED | All expected validations ended |
| NO_VALIDATORS_AVAILABLE | No validators for the category |
| QUOTA_EXCEEDED | Cuota insuficiente |

<a id="trazabilidad"></a>
## Tracability

news-handler records each event in MongoDB at db.events.

Main fields:

- order_id
- action
- topic
- timestamp
- payload

Validations are also saved in db.validations.

Main fields:

- order_id
- postId
- idAssertion
- idValidator
- approval
- tx_hash
- payload
- response_time_seconds

<a id="consideraciones-operativas"></a>
## Operational considerations

- All consumers must be idepotent: news-handler ignores duplicate validations by order_id + idAssertion + idValidator.
- new_validator_config can arrive without order_id; it is processed as a global cache event.
- In light mode, correlation_id allows linking request / response.
- In blockchain mode, the contract is the source of truth for on-chain applications and validations.
- evidence-search is not exposed by gateway/frontend; it is only used by internal network of namespace apis.
