<a id="diseño-propuesto--reintentos-errores-y-cierre-integral-de-una-orden-e2e"></a>
# Proposed design - Reattempts, errors and comprehensive closure of an E2E order

Date: 2026-12-20. Target: v0.0.14. Status: proposal for the owner's review.

**Update 21-12:**the delivery architecture described in this historical design is replaced by the [contrato Kafka at-least-once](../kafka-messaging-and-use-cases.md#entrega-at-least-once-y-reintentos). The proposals for newspaper management are being discarded.**Decision of subsequent scope:** the owner discards to implement the individual time period per validator (point 3 of the list of pending work; P0-04 audit) in v0.0.14. The acceptance of Kafka is updated in the current version sheet; the retention of evaluation devices remains non-mandatory. The paragraphs of this proposal that depend on these extended time limits or evidence remain a background, without constituting prod promotion criteria. The checkout does not credit a global 180 s timeout for all validations; see [current version sheet](../../releases/v0.0.14.md).

<a id="1-objetivo-y-alcance"></a>
## 1. Objective and scope

An accepted order must reach an observable terminal state, even if Generate Assertions fails, an internal API, a supplier, an Kafka, IPFS, blockchain publication or validation. Each failure must be correlated with the order and operation concerned. When valid results exist, their usefulness is preserved and the part that failed is shown. The closure must be recoverable after rebeginning, regardless of whether the GUI, an OAuth client or a campaign are consulting the order.

This proposal integrates 1, 2 and 4 priorities of [v0.0.14](../../releases/v0.0.14.md). It uses the shared Kafka engine, existing error contracts, News Handler's conciliator, order models and current consensus. Apply to LIGHT and BLOCKCHAIN when enabled, to automatic publication and with proportionate assertions and to all consumers of the API. The evaluation, benchmarking and export tools FULL follow their own acceptance in development.

The acceptance of a POST, the closure of a order and the quality of its result are three different facts. HTTP 202 means that there is an accepted order with a persistent commitment to implementation. A terminal order may contain faults, partial results or lack assertions. An E2E campaign assesses whether that result matches the expected scenario.

**Historical view:** section 2 describes the checkout of the 20-12, not the final candidate. `774f672` removed SQLite, its PVC and exclusive dating. The proposed individual deadlines were discarded; expanded resilience and retention campaigns continue to be non-mandatory.

<a id="2-estado-verificado-en-el-código-al-20-12-histórico"></a>
## 2. Status verified in code to 20-12 (historical)

`feature/assermetry-ux-v2`'s `82ef4ff`-based checkout was reviewed, including local reattempt changes. The inspection is static; the previous battery of 124 correct tests corresponds to the local implementation of reattempts, without new evidence of actual execution.

| Component | Current behaviour | Brecha for integral closure |
| --- | --- | --- |
| Gateway | It spreads HTTP statements of the service and translates communication exceptions to 502. | The reading / timeout failure and the original cause are condensed; after an ambiguous POST there may be an order even if the client does not receive his ID. |
| Publication and quota | News Handler reserves quota, saves the order and sends Kafka in separate steps. | A failure between these steps leaves `CREATED` or `ASSERTIONS_REQUESTED`; the ordinary conciliator lacks coverage for these states. A accepted shipment in the outbox can still be left with a broker. |
| Generate Assertions | Publishes `assertions_not_generated` if it fails to extract or becomes empty; local change retains success and error results for replay without repeating inference. | The generation error is text and set number of reattempts, with insufficient phase diagnosis, HTTP status and effective number of calls. Exceptions when building the response or exhausting the inbox remain in the local newspaper. |
| Kafka shared | `KAFKA_MAX_RETRIES=3` additional reattempts, exponential waiting, permanent errors and terminal failure persisted in SQLite. The producer keeps out box and fill. | The terminal inbox failure is not automatically moved to the order. The producer records a long-term acceptance even without ACK of the broker; several callers record a publication as confirmed. The replay has a first blocking message and does not manage maturity per operation. |
| News Handler | Valid messages and record some ineligible; control `persist_validation_result()` races by review and time. | Some schematic errors, policy discrepancy, unresolvable postId or coupon check end in `return`; the event can be audited without producing a terminal result. A failure after moving to `DOCUMENT_CREATED` can make the generation replay discarded as old before completing the assignment. |
| IPFS | I'm using a loop of my own and I'm making exceptions. | It lacks an increase failure response equivalent to the other stages; an order can remain in `IPFS_PENDING`. |
| News Chain | Emit `blockchain_registration_failed` with stage and possible transaction hash. | The register uses its own consumer; after an ambiguous confirmation the transaction must be reconciled before resending. The old responses can update later states if the transition is not conditioned. |
| Validators | LIGHT and BLOCKCHAIN have `ERROR` and `ValidationErrorDetails` responses; Evidence Search already has a request budget and circuit breaker. | A supplier or thread lock can exhaust squares without exception; Router and Evidence Search wrappers lose part of the timeout classification. The result delivery failures do not necessarily reach the orchestrator. |
| Source Router / Evidence Search | They reuse profiles, apply fallback and maintain acquisition diagnoses. Evidence Search returns 502 if all your searches fail. | Some exceptions of fallback or classification are only left in optional logs or traces. We must distinguish recovered success, degradation with useful evidence, genuine absence of results and supplier failure. |
| Closure | `expire_validation_order()` only wins `VALIDATION_PENDING`; real error responses count as completed; absences are audited. | The pre-validation phases have no time-limit; the current closure does not cancel or limit each individual validation. |
| GUI and E2E | Each consumer has its own list of terminal and term states. | GUI and Smoke E2E omit `BLOCKCHAIN_ERROR` as terminal. The historical benchmark omits also `VALIDATED_AUTOMATICALLY`. OAuth / S03 is waiting until 600 s per phase and accepts error states in certain scenarios. The GUI uses the return validation period; the smoke uses a limit of its own, by default five minutes. |

Implementation references: [Gateway](../../../api/gateway/main.py), [News Handler](../../../api/news-handler/main.py), [Generate Assertions](../../../api/generate-asertions/main.py), [IPFS](../../../api/ipfs/main.py), [News Chain](../../../api/news-chain/main.py), [validator](../../../api/validate-asertions/main.py), [Kafka](../../../api/common/utils/kafka_delivery.py), [contracts Kafka](../../../api/common/utils/kafka_contracts.py), [life cycle](../../../api/common/utils/order_lifecycle.py), [GUI](../../../web_classic/app/js/app.js), [smoke E2E](../../../tests/frontend/e2e/ui-smoke-test.js), [OAuth campaign](../../../scripts/security/s03_campaign_public.py), [benchmark](../../../tests/llm-benchmark/llm-benchmark.py).

<a id="3-propuesta-de-arquitectura"></a>
## 3. Proposal for architecture

```mermaid
flowchart TD
  C[GUI / OAuth] --> G[Gateway]
  G --> N[News Handler: order and persistent operations]
  N --> K[Kafka: requests and responses]
  K --> A[Generate Assertions]
  K --> I[IPFS / News Chain si BLOCKCHAIN]
  K --> V[Validators]
  V --> R[Source Router / Evidence Search]
  A --> K
  I --> K
  V --> K
  K --> N
  N --> M[(MongoDB: status, results and audit)]
  M --> W[Time-frame and operations reconciliator]
  W --> N
  M --> G
  G --> C
```

News Handler owns the order transitions and their closure. The executing services are the owners of their operations, results and evidence of error. Gateway retains the rules of authentication, permissions and quota. E2E tools observe states and errors through existing APIs. The four BLOCK rules of Cloudflare, OIDC `TrustNewsWeb`, OAuth and the policies of owner and organization are preserved.

<a id="31-una-operación-lógica-por-etapa-o-asignación"></a>
### 3.1. A logical operation by stage or assignment

Expand `OperationalMessage` and common contracts with optional, versioned and non-evaluation operational metadata. Each operation has a stable identifier derived from `order_id`, stage and, in the case of validation, assertion and validator. The instructions and answers correlate that identity; the historical messages maintain their current correlation by orderId or postId. The `message_id` of each application or result is stable in its redeliveries. The technical identity Kafka topic / partition / offset determines the group's recovery; the logical identity avoids duplicating its effects.

The functional transitions of MongoDB keep the document, the assignments and the confirmation of the office. Kafka recovers the applications whose offset is still pending. Functional effects require stable identity and reconciliation with their sources of truth.

Internal States of an operation: `PENDING`, `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `EXPIRED`. A failure with sending or ambiguous effect remains reconcilable until your deadline; the history retains uncertainty even if the order is closed. Public projection can summarize these states by the phases of the Process, maintaining the `status` field of order and the existing validations.

<a id="32-un-motor-de-transición-y-recuperación"></a>
### 3.2. A transition and recovery engine

Extend `order_lifecycle.py` and reuse the conditional pattern of `persist_validation_result()` and `expire_validation_order()`. The persistence of News Handler transitions should check expected phase, operation identifier and order review. A terminal transition and its audit intention are kept together; an idempotent event is later materialized if the process falls between both steps.

The current 30 second conciliator is extended from `VALIDATION_PENDING` to all phases of new orders. It must recover a interrupted stage when there is still budget and close the maturities expressly. In particular, an order in `DOCUMENT_CREATED` with incomplete assignment or `IPFS_UPLOADED` with registration not yet issued is resumed from its persistent intention. A mistake in the reconciliation of an order is recorded and allows to process the remaining batches. The absence of consumers, a fully fallen broker or the loss of an PVC also do not leave the order pending indefinitely: the missing MongoDB Deadline allows it to be closed after retrieving News Handler and its database. A total lack of availability of both prevents updating the status until the service is restored; the effective maturity must be processed when the access is recovered.

The duplicate or late-generation, registration and validation responses are reconciled for audit and possible outstanding external effects. A terminal state is maintained in a stable manner. The valid result data received before closure remain available.

<a id="4-política-común-de-reintentos"></a>
## 4. Common policy on spare parts

Keep `KAFKA_MAX_RETRIES=3` with your current semantic of three additional retracts to the initial attempt. Internally use a total attempt budget per operation along with an absolute Deadline. The existing names of LLM and search `LLM_MAX_RETRIES` and `SEARCH_MAX_RETRIES` currently mean total attempts; to preserve their effective behavior during migration and document their units. Reuse the logic of the existing shared factories and circuit breakers.

| Status | Proposed policy | Responsable |
| --- | --- | --- |
| HTTP 400, 401, 403, 404, 422, invalid scheme, permanent configuration error | Finish operation with a cleft cause. An 404 of individual content allows to continue other sources. | Service calling / common adapter |
| HTTP 408, connection, reading timeout, 500/502/503/504 | a limited retraction of a safe operation, exponential waiting, random dispersion and residual Deadline. | Name of the call |
| HTTP 429 of the provider | Respect `Retry-After` when available and fit in budget. Cancel the expired operation; limit to 10 minutes from the validation allocation. | Factories / adapters |
| HTTP 429 of platform name, permissions or identity | Result of rejection of API. The client does not automatically reboot a publication. | Gateway/News Handler |
| HTTP 200 incomplete, invalid JSON or incorrect IA scheme | Consider the call complete only after reading and validating the answer. A guided repair of the LLM shares the call budget and time of the generator. | LLM and consumer service |
| Unexpected derogation | Classify in common, record the type and maintain the execution failures. retracted only when the operation is safely reproducible. | execution engine |
| Kafka without ACK, shipping or disconnection timeout | Keep the pending offset up to ACK or terminal resolution; for HTTP sources solve the functional and the cuta state. | Motor Kafka |
| Kafka corrupt record, invalid contract, excessive size | Final transport or entry failure; if correlation can be verified, report the affected stage. | Motor Kafka / receptor |
| Failed to process a message | local retries; when exhausted, publish a correlated terminal notification and confirm only after ACK. | Motor Kafka |
| Blockchain with ambiguous external effect | Consult intention, hash and transaction receipt; forward only the same transaction where appropriate and within the deadline. | News Chain / validator |
| Successful Fallback or inaccessible individual source | Keep incidence and recovery. If the remaining functional evidence allows to complete the work, continue with valid result and actual coverage. | Router / Evidence Search / Validator |

The Kafka engine recovers delivery and saved results. The factories control retracts of the provider's real calls, including repairs and fallback resources. The budget of an operation already started persists or is recovered by its identity; redelivering a message does not give a new budget to external calls that are already recorded as made. In the face of a fall during a call whose provider does not offer idemptency, record the ambiguous attempt and reconcile before repeating. The semantics of Kafka remains delivered at least once with idempotent effects at the application level.

The shipment must be temporarily curtailed. A cancelled ACK wait can leave an ambiguous effect. The recipients consult the eligibility before starting work and issue late audit for already executed responses. The consumer recovers the outstanding offsets from the broker.

<a id="5-plazos-globales-y-por-operación"></a>
## 5. global and per operation Deadlines

Initial proposal for configuration, pending validation with real times. A timeout should not be increased in isolation to resolve a block.

| Proposed or existing property | Initial value | Implementation |
| --- | ---: | --- |
| `ORDER_EXECUTION_DEADLINE_MINUTES` (new) | 45 min | Absolute roof since persisting acceptance of the order |
| `GENERATION_DEADLINE_SECONDS` (new) | 300 s | From the generation office, including tail Kafka, LLM, repair and publication |
| `IPFS_DEADLINE_SECONDS` (new) | 120 s | Up and response |
| `BLOCKCHAIN_REGISTRATION_DEADLINE_SECONDS` (new) | 300 s | Registration and reconciliation of confirmation |
| `VALIDATION_EXECUTION_DEADLINE_SECONDS` (new) | 600 s | From the persisting allocation of each pair, including tail and dependencies; the 429 are within the same gateway |
| `ORDER_VALIDATION_DEADLINE_MINUTES` (current) | 30 min | added Deadline from the validation start, limited by the global Deadline |
| `KAFKA_MAX_RETRIES` (current) | 3 | processing retracts within the time available |

The values are a starting proposal and can be adjusted after a representative acceptance of load and latency. The global limit is set once the order is created; the stages and assignments dates are limited at that moment. The configuration setting affects new orders. Each expired assignment without conclusive information is marked as an individual audited absence. If all assignments are finished or expired, the order can be closed before the added limit; if any absence remains `VALIDATED_AUTOMATICALLY` and `VALIDATION_DEADLINE_EXCEEDED`, with the dates of each recorded pair. If the current value of the validation Deadline is `0`, the absence of a specific limit of that phase is maintained, while the new approved global ceiling rules the new order. This extended semantics requires explicit acceptance in the design.

News Handler calculates, saves and spreads absolute UTC dates by authenticated internal metadata. The following calls use the minimum of your set-up timeout and the remaining time. The tail, full response time, parseus, retrays, publication and storage consume the same budget. The units should receive the Deadline and apply it to blocking readings as well; `asyncio.wait_for()` around `asyncio.to_thread()` only limits the call waiting and does not stop the thread. Effective network and cooperative cancellation and timeouts are required, with a sharp execution of synchronous tasks; if a unit does not allow safe interruption, it is isolated before releasing capacity for new jobs. A late task is recorded and does not alter a terminal result.

The global deadline is a maximum, not a systematic waiting time. A known final failure immediately closes its operation and can immediately close the order if no useful operations remain. A real error reported by a validator is terminal response and no longer consumes Deadline waiting for that response.

<a id="6-contrato-común-de-errores-y-propagación"></a>
## 6. common contract of errors and propagation

Reuse `ValidationErrorDetails` as the basis for a common operating contract, extending it with compatible optional fields. `AssertionsNotGeneratedPayload` and `BlockchainRegistrationFailedPayload` retain their historical fields and incorporate `error_details`; the absence of new fields in historical data is interpreted according to their previous scheme. The format avoids turning raw responses from providers, private texts, headers, credentials or internal URLs. Functional diagnoses are available in OFF, SUMMARY and FULL. The expanded traces remain subject to the authorized capture.

| Campo | Function |
| --- | --- |
| `stage`, `code`, `message`, `status_code`, `retryable` | current contract; structured cause, secure message and original HTTP status if there is |
| `service`, `dependency`, `operation_id` | Stable location of the failure and the E2E jump |
| `attempts`, `max_attempts`, `retry_exhausted`, `terminal_reason` | Distinguish whether the error would allow retraction of whether the budget was exhausted or final |
| `occurred_at`, `deadline_at`, `error_id` | Tracability and idemptency of incidence |
| `response_received`, `effect_status` where applicable | Differing real response, absence, delivery failure and ambiguous external effect |

Conceptual example of a Source Router timeout after the available budget:

```json
{
  "stage": "SOURCE_ROUTER",
  "code": "SOURCE_ROUTER_TIMEOUT",
  "message": "Se agotó el plazo para resolver fuentes",
  "service": "validate-asertions",
  "dependency": "source-router",
  "operation_id": "<orden>:validation:<asercion>:<validador>",
  "retryable": true,
  "attempts": 1,
  "retry_exhausted": true,
  "terminal_reason": "DEADLINE_EXCEEDED"
}
```

Differing the observed HTTP status of a local classification of timeout. If there was no response HTTP, `status_code` is absent; Gateway can map a timeout of its own to 504 without attributing it to the provider. Customers retain the existing HTTP code and `detail` field; the structured detail is added in a compatible way. Direct requests to Generate Assertions return the corresponding HTTP failure and its correlation; in asynchronous publication, the same type of failure is expressed by the state and result of the order. An 401/403 from an external provider is identified as a dependency credentials failure, retaining its original code in `error_details` and using a customer dependence error code. The 401/403 of the Gateway continue to indicate authentication and user authorization.

<a id="61-transporte-de-errores-kafka"></a>
### 6.1. Kafka error transport

Reuse `assertions_not_generated`, `validation_completed` / `light_validation_completed` with `execution_status=ERROR` and `blockchain_registration_failed` for functional failures of these stages. Incorporate a single generic internal action, proposed `operation_failed`, in `kafka_contracts.py` for infrastructure, delivery, processing and stages without error result model (e.g. IPFS). The action has an operation identity, phase, evaluation context and `error_details`. Use the existing response topic with internal authorization and validation of assignment membership. It does not require new public endpoints.

The consumer retries the transitory errors with local budget. A correlated terminal resolution only allows to confirm the offset after ACK. If the publication fails, it keeps the offset pending. News Handler resolves functional status and avoids recursive chains of error responses; non-correlated records remain diagnosed by logs.

Review the existing `terminal_message()` mechanism so that the oversize identifies the correct stage and identity. A failure to deliver a valid response is recorded as a delivery failure, distinguishing it from a real failed execution. The functional document, when generated and stored, is preserved and is sought to be recovered by the identity of the operation. Maintain the current limit of 3,5 MiB and the exclusion of voluminous traces.

<a id="62-admisión-cuota-y-publicación-ambigua"></a>
### 6.2. Admission, quota and publication ambiguous

A rejected request before the order (authorization, quota, format) is continued returns the corresponding HTTP error. For an accepted request, the initial intention and identity of the coupon should be continued together with the order. If Kafka is temporarily unavailable and the intention is durable, return 202 with `order_id` and pending release status. If the reserved quota could not yet be reconciled, the state must reflect it and the conciliator decides with the same operating identity before doubling effects or releasing a quota that could be consumed later.

Reuse `Idempotency-Key` and existing booking / consumption / release. Propose a stable key by GUI publication action in memory and keep it during the recovery of an ambiguous response, as in OAuth. The recovery of the operation must locate an existing order even if the original POST had not returned 202 and the reserve was pending. The isolation of the owner, organization, integration and footprint of the request remains mandatory. The same identifier should never create another order or another charge; a request with different content reusing the key is rejected. The PET retracts are safe within your observation deadline.

<a id="7-política-de-cierre-y-continuación-con-fallos"></a>
## 7. Policy of closure and continuation with failure

Keep current states and add failure phase, cause, closing time and incident summary. A terminal result describes the route actually executed. Partial verification retains all available valid evidence and votes. The unconfirmed blockchain effects remain visible as uncertain; it is not automatically changed to LIGHT, as they are different contracts and guarantees.

| Case | Proposed terminal state | Result |
| --- | --- | --- |
| Exhausted generation, error of providing, invalid scheme or expired Deadline without assertions | `ASSERTIONS_NOT_AVAILABLE` | Original text, structured and metric generation failure; without starting validations |
| Prior failure to admit the order | Error HTTP original | No new order; reconcile reserve if it became existing |
| Failure to prepare / allocate or to continue the document after admission | `FAILED` with phase and code | Keep assertions available and cause |
| Final quota exceeded during implementation | `QUOTA_EXCEEDED` | Keep assertions and cause |
| IPFS or failed or expired lockchain record | `BLOCKCHAIN_ERROR` | Keep document / assertions, CID or hash when they exist and state of integrity; without affirming confirmed registration |
| Eligible non-validator completed allocation | `NO_VALIDATORS_AVAILABLE` | Assertions available, no votes |
| All expected validations end and succeed | `VALIDATED` | Consensus in accordance with current policy |
| All assignments have known outcome and some failure | `VALIDATED_WITH_ERRORS` | Partial valid results, actual errors and identified release failures; even when all fail |
| One or more assignments remain unverifiable when the Deadline is defeated | `VALIDATED_AUTOMATICALLY` | "Automatically completed," available results, audited absences and deadline cause |

Distinguish by assertion / validator valid results, real error responses, terminal release / delivery failures and absences. The infrastructure failure of an assignment is recorded with its origin in the relevant operation, without creating a vote or attributing to the validator a response that it did not issue. `missing_pairs()` and `completed_status()` must evolve in common to account for known outcomes; `validations` retains the actual validator results. A lack of response is retained as an audited absence. Consensus, weights and citations are calculated on valid votes according to `scoring.py`; if there is none, `NO_VALID_RESPONSES` / `ALL_VALIDATIONS_FAILED` is maintained where appropriate. `UNKNOWN` for lack of legitimate evidence differs from a technical failure.

The sum of valid results, response errors, terminal infrastructure failures, absences and outstanding should be in line with actual allocations. When you finish, you're zero. Non-assignment assertions are accounted for separately. The order incorporates `closed_at`, `closure_reason`, effective gateway and a summary of errors / degradation, including phase and recovered incidents. Functional data should be equal for OFF, SUMMARY and FULL with the same responses and conditions.

<a id="8-contrato-único-de-observación-e2e"></a>
## 8. Single observation contract E2E

Publish state semantics by existing shared contracts and display in `/orders/{order_id}` additive information such as `is_terminal`, `closure_reason`, `closed_at`, global gateway, summary of operations and errors. The 202 response includes the effective Deadline. Error summaries should be compact, with root cause, accountants and audit references. The current event endpoint limits the response to 100 records and lacks guaranteed order. Propose stable order and event identifier, with optional paging on the same route and list format compatibility; the order summary should include relevant terminal errors even if events exceed the limit. An 404 of empty events or an unavailability of that consultation is recorded as an observation incidence, differentiated from the functional result known by the order detail. The `order_lifecycle.py` state list is the server reference; the GUI, campaigns and runners consult this information, with explicit compatibility for old versions. Do not use `startsWith("VALIDATED")` as a substitute for the evaluation of the result.

| Test dimension | Criterio |
| --- | --- |
| Admission | HTTP expected, operating identity, `order_id` if accepted, correct quota |
| Closure E2E | The terminal state recognized within the business gateway, with `closed_at` and `closure_reason` |
| Functional result | Expected status of case, assertions, documents, evidence, consensus and actual coverage |
| Reliability | Typically incorrect and correct phase, award of attempts, absence of blockades, reconciliation of effects and late response |
| Security | Identity, owner, permission and proper quotation; no leakage of errors between organizations |
| Observability | History of states, recovered errors or terminal and evidence available even if the scenario fails |

One case of injected failure is PASS if you get exactly the planned closure and the corresponding audit. The normal case requires `VALIDATED` and the expected functional criteria. `VALIDATED_WITH_ERRORS` or `VALIDATED_AUTOMATICALLY` in a normal case reflect a terminal execution with degradation and a failed E2E result if that degradation was not explicitly admitted in the case. A safety test can accept the expected outcome while the quality result is recorded separately.

Adapt `tests/evaluation/core/order_execution.py` and `wait_for_order()` reused by evaluation / benchmark to always keep the last snapshot of the order and its events, including the final error states. `order_id` the POST, before checking additional conditions of evaluation. OAuth of `scripts/security/s03_campaign_public.py` must use the same semantic of terminality and keep detailed causes, even if no assertions appear.

In the GUI, the tracking uses the server date and recognizes `BLOCKCHAIN_ERROR` and the other terminals. The incidents of providing, generating, transporting, absence and validation appear in Summary, Process and Audit with secure codes and messages in ES / IN. The IU distinguishes connection error when you check the order execution error order. A temporary PET failure can be retried or resumed without other news. The browser E2E must observe the same terminal status of the server and verify its exact representation. The observation window uses the missing Deadline plus a configurable margin of reconciliation and consultation, respecting an explicit external campaign limit; if this limit is reached without observing the closure, the diagnosis is timeout of observation and the order for subsequent consultation is kept. The product is not declared closed because the polling has been completed.

<a id="9-matriz-de-aceptación-propuesta"></a>
## 9. Proposed acceptance matrix

The cases are parametrized by stage, mode, type of failure and time of injection using fixtures and reusable adapters. Resilience cases should verify actual transitions and effects, not limited to the returned HTTP code.

| Case | Injection | The result required |
| --- | --- | --- |
| A1 | normal publication LIGHT and BLOCKCHAIN enabled | Final status, functional outcome and expected audit |
| A2 | Input, permission or quota error | correct HTTP, no duplicate order or unauthorized effects |
| A3 | POST 502/504 after saving intention | Recover the same ID with the same key, single coupon |
| G1 | Generate Assertions: 401/403/429/502, Python exception, incomplete JSON or invalid scheme | Typically-typed error, actual number of attempts, `ASSERTIONS_NOT_AVAILABLE` when budget is exhausted, text retention |
| G2 | Correct generation and fall before publishing | Replay of the persisting result, without repeating accredited inference |
| K1 | Broker dropped before shipment / ACK or reboot between reception and processing | State of correct release, recovery or auditable maturity, without double effect |
| K2 | Permanent message, excessive size, invalid contract or handler exhaustion | Release square; report correlated failure or absence to the Deadline; next message progresses |
| K3 | Non-publicable terminal notification, full or lost PVC | Recover intention if possible, closure by reconciliation, documented storage / delivery incidence |
| N1 | Dropping between `DOCUMENT_CREATED` and assignment or between stage and dispatch | Recover exact stage without dissolving work by premature deduplication |
| I1 | Inaccessible IPFS or invalid response | `BLOCKCHAIN_ERROR`, phase IPFS, document available |
| B1 | Ambitious lockchain, reverse transaction or late confirmation | Reconciliation of the same hash without new logical transaction; consistent closure / error and audit |
| V1 | One validator returns HTTP error or exception while others respond | `VALIDATED_WITH_ERRORS`, valid results preserved, real error without vote |
| V2 | HTTP 429 persistent, 200 without full body, process in place | Individual end within budget; known error or audited absence; continuity of other allocations |
| V3 | All validators fail or are not assigned any | Correct closure according to actual error or lack of allocation, absence of valid consensus |
| V4 | Late or duplicate response with concurrent closure | The final stable, noma and consensus without duplication |
| R1 | Individual source fails and fallback provides admissible evidence | Functional result valid with visible recovered incidence |
| R2 | All providers or essential classification fail | Visible stage failure; avoid making it genuine abstention |
| E1 | Time error when consulting GET, connection recovery | Runner conserves ID, retries observation without republishing, gets terminal snapshot |
| E2 | Compare OFF / SUMMARY / FULL with determinist responses in development; check only OFF / WARM in prod and rejection of other levels | The same functional outcomes, errors and quotas; FULL adds only approved diagnosis in development |

test execution order:

1. Unitaries and contract, no calls to IA, with controlled watches and simulated errors. Reuse `tests/api/test_order_validation_deadline.py`, `test_evaluation_policy.py`, `test_generate_assertions_units.py` and validator orchestration tests.
2. Local resilience integration with Kafka, MongoDB, reinitiations, simulated storage loss and controlled HTTP error injection. Try LIGHT and BLOCKCHAIN with your enabled capabilities; reconcile states and quota.
3. E2E in kind with reproducible profiles and controlled failures. The implementation with real providers requires an authorized budget, including the counting of ambiguous publications.
4. Acceptance of the same candidate in the prod / Hetzner profile, with the really enabled modes, OIDC / OAuth, quotas, isolation, visible errors and recovery. The specific checks of FULL, benchmarks and viewer are accepted in development and lack the blocking effect on prod while preserving active contracts.

<a id="10-secuencia-de-implementación-para-revisión"></a>
## 10. Implementation sequence for review

| Phase | Deliverable | Priority |
| --- | --- | --- |
| 1 | operating contract of error and correlation; standardization HTTP and common classification; shared terminal states | P0, prod and development |
| 2 | Peristide attempts, reconciliation of all phases and the idemptency of transitions; recovery of admission and quota | P0, prod and development |
| 3 | Durable notification of Kafka, ACK semantic, retry publication, IPFS adaptation and blockchain record with secure effect reconciliation | P0, prod and development |
| 4 | Absolute Deadline by operation, propagation to providers and HTTP, effective cancellation, concurrence limits and partial closure | P0, prod and development |
| 5 | Projection of errors and states in GUI, OAuth, campaigns and E2E runners; matrix acceptance | P0, prod and development |
| 6 | Exports FULL extended, quality campaigns / detail benchmark and viewer | development; independent closure |

The 1–5 phases form an integrated change of the chain; the optional contracts allow to migrate services without breaking historical consumers, but the acceptance of the product requires to demonstrate the joint route. Existing orders retain their already persistent shutdown and closing behaviour. New operations automatically receive the fields and limits of design. Any migration of outstanding historical orders requires a decision and review of its own; the [previous Deadline closing design](order-validation-deadline-design-2026-11-21.md) preview strategy would be reused.

Proposed decisions to the owner: accept the global ceiling from admission and the initial limits of section 5, maintain the automatic closure and existing terminal states, and use the operation identifier and the durable failure notification as common contract for the stages. The design approval precedes the implementation and actual testing.
