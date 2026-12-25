<a id="diseño-cierre-por-plazo-de-órdenes-con-validaciones-pendientes"></a>
# Design: Deadline closing of orders with pending validations

Date: 2026-11-21. Status: implemented in the repository; no deployment.

<a id="objetivo-y-alcance"></a>
## Objective and scope

Close as `VALIDATED_AUTOMATICALLY` an order that remains in `VALIDATION_PENDING` after a configurable Deadline, preserving the answers received and pointing out the ones that were missing. The Deadline begins when the start of the validation phase is continued, not when creating the order: generation, IPFS and blockchain have different times and failures. The closure does not cancel work already sent to Kafka, providers or blockchain; their late responses do not change the final snapshot.

<a id="evidencia-de-la-cadena-actual"></a>
## evidence of the current chain

- News Handler saves `validators`, `validations` and `validators_pending` in MongoDB. LIGHT and BLOCKCHAIN branches of `process_kafka_message` close the order when the counter reaches zero: `VALIDATED_WITH_ERRORS` if any response has `execution_status=ERROR`, `VALIDATED` if not.
- Gateway authenticates and makes proxy of the publication; it does not save the validations or necessarily receive all their answers. A browser or Gateway timer would not close orders if those processes were reinitiated.
- The GUI already considers any state that starts with `VALIDATED` to be terminal, but `buildVerificationSummary` treats as pending any order in which the responses received are less than expected. This should be distinguished from the deadline closure.
- News Handler has a consumer Kafka in the background and currently a single pod. The design should remain safe if the number of replicas is increased.

<a id="configuración-y-propietario-del-cierre"></a>
## Configuration and closing owner

The `ORDER_VALIDATION_DEADLINE_MINUTES` property in `gateway-config` is worth `30` by default and supports `0..1440`; `0` leaves the new orders without Deadline. Gateway removes any homonymous header received from the client and adds `X-Order-Validation-Deadline-Minutes` when you send `/orders/publishNew` and `/orders/publishWithAssertions`. News Handler validates and continues the value in the order. Thus, there is no dependence between the ConfigMaps and no change in the public model of publication. The already persistent deadlines remain in force if `0` is then set. The closure is run exclusively on News Handler, where the state is still.

The order saves `validation_started_at`, `validation_deadline_at` (UTC date can be consulted in MongoDB) and the actual limit used. The Deadline is fixed only once in the transition to `VALIDATION_PENDING`, both in LIGHT and BLOCKCHAIN. Changing property does not shorten or lengthen existing orders. The GUI / API input models do not need a new field; the publication response includes the effective limit for GUI to keep track before the expiry date appears in the detail.

<a id="motor-de-vencimiento-y-transición"></a>
## maturity and transition engine

1. A News Handler regular conciliator, for example every 30 seconds, check for `{status: 1, validation_deadline_at: 1}` index orders with `status=VALIDATION_PENDING` and expired Deadline. It processes limited batches; after a reboot it retakes from MongoDB. The accuracy of the closure is the Deadline plus a survey cycle.
2. For each order, you calculate the expected `(idAssertion, idValidator)` couples from `validators` and subtract the persistent `validations` responses; you don't trust only `validators_pending`, which may be outdated. If they all have arrived, use the same normal closing rule. If answers are missing, close `VALIDATED_AUTOMATICALLY` with `closure_reason=VALIDATION_DEADLINE_EXCEEDED`, `closed_at`, `unanswered_validations_count` and missing couples. It retains the actual validations; it does not invent `ERROR` results or votes.
3. The transition is made with an atomic conditional operation over the order. The persistence of each response and normal closure share a single transition engine and check the status and a version of the order. In the face of conflict, he reclamors and retries. A response that comes after the closure is recorded as late in the audit, but does not alter `validations`, quotas, consensus or status. The side effects of an accepted response are executed only after confirming its writing.
4. The `validation_deadline_exceeded` audit event records the applied limit, the responses received and absent and the final status. A determinist identifier or single index avoids duplicating the event if the process falls between the change of status and the event record. A new validator result is not published.

The normal closing rule of LIGHT and BLOCKCHAIN should be extracted to a single helper; do not add a third independent implementation of the count or terminal state. The current `asyncio.Lock` blockages serve only within a process and do not replace the atomic condition of MongoDB.

<a id="lectura-y-presentación"></a>
## Reading and presentation

- The API in detail retains the real answers and exposes the reason for the closure, the time and the number of missing answers. `validators_pending` goes to zero because the order no longer expects any more answers; the difference between expected and received is left in `unanswered_validations_count`.
- The GUI shows a final state with incidents and the "Closed by Deadline" notice; No validations did not respond. " It presents the available votes as a partial and inconclusive result where appropriate. It does not show "pending" nor a complete consensus just because the state starts with `VALIDATED`.
- The metrics distinguish `completed`, `error` and `unanswered`; the maturity is not counted as a response issued by a validator.

<a id="órdenes-anteriores-al-cambio"></a>
## pre-change orders

The orders without `validation_deadline_at` do not enter the ordinary conciliator. `scripts/operations/backfill_validation_deadlines.py` offers a non-scriptural preview and `--apply` mode: it derives the start of the `light_validation_request` or `blockchain_registered` event, assigns the Deadline with a conditional update and lets the conciliator close the wins. The unreliable event orders are omitted and counted; `updated_at` or `created_at` are not used as silent substitutes. Migration has not been implemented.

<a id="verificación-de-aceptación"></a>
## Acceptance verification

1. LIGHT and BLOCKCHAIN: all the answers come before the limit and keep `VALIDATED` or `VALIDATED_WITH_ERRORS` according to the real errors.
2. One or more answers are missing: `VALIDATED_AUTOMATICALLY` closure with partial result, cause and correct counts; no synthetic validations or invented votes.
3. Race between last response and conciliator: a single final stable state, a single closing and quotation event charged only for accepted answers.
4. Late response, Kafka event duplicate, reboot and two replicas: no reopening or double charge.
5. GUI: `VALIDATED_AUTOMATICALLY` is translated as "Automatically completed" and "Automatically completed"; `VALIDATED_WITH_ERRORS` as "Completed with errors" and "Completed with errors." Absence is visible and active orders continue to show progress.
6. Previous view and subsequent controlled execution of migration on historical data before claiming that old orders are covered.
