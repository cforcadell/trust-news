<a id="diseño-generación-progresiva-de-aserciones"></a>
# Design: progressive generation of assertions

Date: 2026-11-21. Status: design; no implementation or deployment.

<a id="contrato-y-alcance"></a>
## Contract and scope

- `POST /assertions/generate` of the Gateway and `POST /extraer` of the generator will accept the `stream: bool = false` query parameter. Without it, they will retain the JSON, the HTTP codes and the current behavior. An OAuth client can request `stream=true` explicitly.
- `GUI_STREAM_GEN_ASSERTIONS`, with initial value `"false"`, is added to `k8s/apis/gateway/configmap.yaml`. `GET /capabilities` will expose `gui_stream_gen_assertions` for GUI to send `stream=true` in Generate Assertions and Publish Order. The property only decides what the GUI requests: it does not alter the default value or activate streaming for other OAuth customers.
- `POST /orders/publishNew` will also accept `stream: bool = false` as a reference parameter. The answer will remain `202` with the same body. The option activates only the preliminary generation views of that order; the rest of the LIGHT / BLOCKCHAIN process remains the same.
- The current Pydantic input and output models are maintained exactly: `TextoEntrada`, `PublishRequest`, `GenerateAssertionsRequest` and its payload, `Assertion`, `AssertionsGeneratedResponse`, `AssertionsNotGeneratedResponse` and `AssertionsDocumentV2`. The new transport frameworks and the preliminary view event will have separate contracts. In `stream=true`, the last HTTP frame will contain the current `AssertionsGeneratedResponse` unchanged.

<a id="evidencia-y-piezas-que-se-reutilizan"></a>
## Evidence and parts that are reused

| Component | Current operation | Proposed adaptation |
| --- | --- | --- |
| `api/common/llm` | `LLMRequest` derives the Pydantic scheme; `acomplete_structured_with_repair` validates the lot and allows a repair. The suppliers only have `complete` / `acomplete`. | Extend the common supplier and factory with an asynchronous structured streaming operation and the same validation, reattempts and repair. Do not create another extraction implementation in the generator. |
| `api/generate-asertions/main.py` | `/extraer` checks the quantity, generates the lot and builds a single response; the consumer Kafka publishes a single final result. | Use the same prompt, scheme, parser, builder and final response; issue preliminary views only from complete and valid assertions. |
| `api/gateway/main.py` | `proxy_request` validates the internal transport and reads the entire response before returning JSON. `/capabilities` already provides an execution property to the GUI. | Expand the existing proxy to send the flow back without storing it fully and keep its internal authentication. Publish the property in `/capabilities`. |
| `api/news-handler/main.py` | `publishNew` sends `GenerateAssertionsRequest` to Kafka; `assertions_generated` starts the LIGHT / BLOCKCHAIN chain. `GET /orders/{id}` allows for a survey. | Save a separate preliminary projection in the order; the current final result remains the only trigger of the chain. |
| `web_classic/app/js/app.js` | Generate Assertions awaits `response.json()`; Publish Order sans the order every 3 s and uses `status` for visual status. | Read progressive frames with authenticated `fetch`; show preliminary during the survey and maintain state visual change as a closure of the Public Order. |

<a id="generación-directa-por-http"></a>
## Direct generation by HTTP

1. The Gateway validates the OAuth token, calculates `client_id` and builds the internal URL with `stream` typed. Never send a browser-provided `client_id`. The generator checks the cube before opening the flow.
2. With `stream=false`, the current route is exactly run. With `stream=true`, the response uses `application/x-ndjson`; it is consumed by `fetch` and `ReadableStream`, compatible with the current `Authorization: Bearer`. Each line is a complete JSON with `type` and `seq`.
3. The frames are `start`, `assertion`, `reset`, `complete` and `error`. `assertion` has a single `Assertion` validated and marked as preliminary; `reset` invalidate previous preliminary measures after a new attempt or repair; `complete` carries the existing `AssertionsGeneratedResponse` in full and is the **single** success indicator; `error` is terminal. A connection closure without `complete` or `error` is an incomplete generation.
4. The GUI adds rows as `assertion` frames arrive, without enabling "Publish with assertions" or presenting a message of success while they are preliminary. In `complete`, replace the rows with `payload.assertions_document.assertions` of the final response, enable the publication and show an explicit message: "Finalized generation: N assertions." An `error`, timeout or premature closure removes or invalidates the preliminary rows and shows the reattempt action.
5. A single reusable incremental parser in `common.llm`, parametered by the `response_model` list field, accepts only complete objects from the `assertions` array of the structured JSON. Decodifies UTF-8 between chunks, recognizes chains and escapes, imposes maximum buffer and `MAX_ASSERTIONS` size, validates each object with `Assertion` and does not expose fragments. When finished, validate the complete lot with `AssertionBatch`, apply the existing repair where appropriate, call `build_generated_document` and issue `complete` with the final response. The final IDs / indexes come from the final document; the GUI replaces, not concatene, the result.
6. The quota maintains a single check and one update per generation completed, also if there was a reattempt or repair. The coupon error is returned before the first frame. After opening the flow, the errors travel in `error`, because the HTTP code can no longer be changed.

<a id="publish-order-por-kafka"></a>
## Publish Order for Kafka

1. The GUI adds `?stream=true` to `/orders/publishNew` only if the capacity is active; the API customers who do not request it retain the current flow. `PublishRequest` and `GenerateAssertionsRequest` sent to Kafka remain identical. News Handler transmits the intention in an *header* Kafka (`stream=true`) and records it as an operating metadata of the order, outside the assertions document.
2. The worker reads the header; absent is equal to `false`. If active, use the same progressive generation engine as `/extraer` and send separate `assertion_preview` events to the response topic. Each event contains `order_id`, a generation identifier, attempt number, sequence and a validated `Assertion`. No partial `assertions_generated` is issued.
3. News Handler validates the new event with a model of its own event, deduplicates by generation / attempt / sequence and saves the views in `generation_preview`, separate from `assertions`, `document`, validations and canonical state. A reboot event cleans the previous projection. The event record only keeps forward metadata, without duplicating the preliminary text. The messages of the same order, including the reboot and the final result, carry Kafka `order_id` key to keep your order; the transition to `ASSERTIONS_REQUESTED` is continued before issuing the application.
4. The GUI gets `generation_preview` with the existing `/orders/{id}` survey and shows each new assertion in the process view and in the assertions tab, identified as "provisional." The three-second polling limits visual frequency; no WebSocket / SSE channel is added for orders.
5. Only the final `assertions_generated`, validated as today, replaces the projection with `assertions` and `document`, cleans `generation_preview` and starts IPFS / validation according to mode. `assertions_not_generated` invalidate the projection and conserves the `ASSERTIONS_NOT_AVAILABLE` terminal state. The GUI retains its state visual indicator to point to the purpose of Publish Order; the preliminary rows are never treated as a published document or as a validated result.

<a id="soporte-del-proveedor-y-recuperación"></a>
## Support of the supplier and recovery

- The common supplier states whether it can do structured streaming. For a supplier or model that does not support it, or when the supplier explicitly rejects the **ing parameter before producing** content, the engine uses the current structured call (`stream=false`). The request HTTP requested as stream retains its NDJSON frames and ends with `complete`; Publish Order keeps the normal survey. Register the effective diagnostic mode, without any raw or prompt responses.
- If a transmission fails after issuing preliminary views, they are invalidated by `reset` before a reattempt allowed by the common policy. If the error is final, `error` is issued in HTTP or `assertions_not_generated` in Kafka. A repair can replace all preliminary views; a subset will never be published as a final result.
- The actual structured streaming support shall be tested by configured supplier / model. The capacity shall not be inferred only from the commercial name of the model. Even if there is support, some suppliers can deliver the lot in a single chunk: in that case the correction is maintained and there will be no early rows.
- The Gateway proxy should keep the internal HTTP session open during iteration, close the connection when cancelling and respect S03 / mTLS. Check the unbuffered response transmission through the Ingress. An aborted `fetch` or a closed tab stops the direct view; in published orders, the Kafka processing continues and the projection is recovered when the order is reopened.

<a id="pruebas-de-aceptación-antes-de-activar-la-propiedad"></a>
## Acceptance tests before activating the property

1. The exact comparison of Pydantic schemes and JSON responses for `stream=false`, with no changes in existing OAuth calls.
2. HTTP flow with chunks starting UTF-8, quotes and objects; one row only after validating each complete object; Single and mandatory `complete`. Empty lot, invalid JSON, repair, retry, timeout and disconnection.
3. Supplier / model without streaming: degradation to the current structured route, without double publication or double charge of quota.
4. Publish Order LIGHT and BLOCKCHAIN: visible partial projection, order and event duplication, recharge of GUI, canonical final transition, error after progress and absence of downstream actions before the final result.
5. `GUI_STREAM_GEN_ASSERTIONS=false`: the GUI and the orders behave like now. With `true`, both GUI actions request stream; a call OAuth without the parameter remains in `false` and one with `stream=true` can choose the flow.
6. Extreme to extreme test through Gateway, S03 and Ingress that measures the time of the first complete object, progressive arrival and completion. The availability of the mode shall not be credited only with unitary evidence of the parser.

<a id="límite-de-la-propuesta"></a>
## Limit of the proposal

It's streaming delivery and presentation. It does not change the prompt, the selection of assertions, the quality of the model and the speed of calculation of a news. The only valid document for the chain remains the complete batch `AssertionsDocumentV2`.
