---
name: assermetry-oauth-client
description: "Design, implement, or test Assermetry S03 OAuth integration clients using client_credentials, permissions, isolation, quotas, and idempotency; write OAuth acceptance prompts separately from GUI login."
---

<a id="cliente-oauth-de-integración"></a>
# OAuth Integration Client

Consult `docs/security/s03-api-integrations.md`, `api/common/security/integration-routes.json`, `api/common/security/engine.py`, and the Gateway, News Handler, and Admin endpoints. Check the effective checkout and environment state before relying on documentation claims. `TrustNewsWeb` is the human OIDC client; a GUI test does not establish a `client_credentials` integration. Shared `TrustNewsApi` is being retired: new integrations need their own identity and active association.

<a id="contrato-del-consumidor"></a>
## Consumer Contract

- Identity is resolved on the server using signature, issuer, audience, `azp`, and `sub`, plus an active association with `integration_id` and `org_id`. A client does not gain human roles or access to another organization's orders. Use only actions declared in the route catalog and also verify the internal recipient.
- For operations that incur costs, send a valid `Idempotency-Key`. Reusing an identifier with a different body must fail; reservation, consumption, or release affects both organization and integration limits. HTTP 202 requires following `order_id` to a terminal state; a creation timeout is ambiguous and does not authorize blind resubmission.
- Preserve the current rejection of BLOCKCHAIN for integrations until its specific acceptance. Do not automatically migrate credentials, quotas, or orders from the shared client.

For provisioning/rotation/suspension/deletion, use the existing `scripts/security/provision_s03_integration.py` engine: preview first, explicit Kubernetes context, and a reviewed plan; secrets belong only in private files outside Git. For E2E, consult `docs/security/run-s03-campaign.md` and `scripts/security/run_s03_campaign.py`; separate PREPARE, VERIFY ON, TEST, CLEANUP, and VERIFY OFF, with exact budget and cleanup. An OAuth prompt must identify environment, integration, actions, quotas, own/cross-organization cases, idempotency, ambiguous responses, deployment evidence, and GO/NO-GO criteria. Do not confuse an accepted order with completion of the full campaign.
