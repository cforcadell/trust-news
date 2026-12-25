---
name: assermetry-apis
description: "Design, implement, or review the contracts and behavior of Assermetry's Gateway, News Handler, and internal service APIs; prepare API change prompts without breaking GUI or OAuth clients."
---

<a id="apis-de-assermetry"></a>
# Assermetry APIs

Start with `AGENTS.md`, the actual route in `api/gateway/main.py`, and the corresponding internal endpoint. The reference pages in `docs/architecture/apis/` help locate services; confirm the method, schema, response, and security in the current code. The public API remains under `/backend`; internal calls use the policy in `api/common/security/engine.py` and `runtime-policy.json`.

<a id="contrato-de-cambio"></a>
## Change Contract

- Reuse the models in `api/common/models/async_models.py`, `protocol_models.py`, `evidence_models.py`, and `order_models.py` before creating another one. Check who serializes and validates each message, including errors, optional fields, old messages, and late responses.
- Preserve the owner and organization derived from verified identity; do not accept client-supplied `client_id`, `org_id`, or roles as authorization. `trust-admin` and `trust-read-all` have different responsibilities. Also review `api/common/security/integration-routes.json` when a route serves integrations.
- For orders, check quota reservation/consumption/release, `Idempotency-Key` where applicable, HTTP 202 versus terminal status, deadlines in `api/common/utils/order_lifecycle.py`, duplicates, and calculations in `api/common/utils/scoring.py`. Preserve the fields read by GUI and OAuth when projecting traces or responses.
- If a limit or timeout changes, follow the request through Gateway, service, ConfigMap, consumer, and proxy. Avoid increasing Kafka message size or ordinary persistence for an optional trace.

An API prompt must specify the existing route and method, authorized actor, input/output model, compatibility, errors, consumers, tests, and evidence by environment. First look for equivalent tests in `tests/api/`; run the focused tests with the `.venv` environment and check `git diff --check`. Do not present mocks as acceptance of OAuth or the real perimeter.
