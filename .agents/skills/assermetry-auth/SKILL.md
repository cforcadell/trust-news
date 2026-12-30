---
name: assermetry-auth
description: "Analyze, implement, or test Assermetry authentication and authorization for human GUI OIDC, S03 OAuth integrations, and internal service identity; prepare prompts covering sessions, permissions, organization isolation, quotas, and credential lifecycle."
---

# Assermetry Authentication and Authorization

Read `AGENTS.md` and verify the current implementation before proposing changes.
This skill consolidates the former GUI-client and OAuth-client auth guidance.
Use [assermetry-frontend](../assermetry-frontend/SKILL.md) for interface design and
user journeys, and [assermetry-tests](../assermetry-tests/SKILL.md) for execution
commands and evidence. Authentication flows share security engines but retain
different identities and permissions.

## Identify the actor and trust boundaries

| Actor | Entry and identity | Authorization source |
| --- | --- | --- |
| Human GUI user | `/gui/`, Keycloak `/auth`, OIDC `TrustNewsWeb`, bearer requests to `/backend` | Verified JWT, server roles, active memberships and resource ownership |
| External API integration | Dedicated confidential `tnapi-<integration_id>` client using `client_credentials` | Verified service-account token, active server binding, approved route/action, integration and organization limits |
| Internal service | Existing S03 service-account client and recipient audience | Shared runtime route policy, allowed caller, actor, user context and ownership checks |

Start with `api/gateway/main.py`, `api/common/security/engine.py`,
`api/common/security/runtime-policy.json`, and
`api/common/security/integration-routes.json`; follow the affected recipient in
News Handler, Admin, or generation. Read `docs/security/s03-api-integrations.md`
for context, but confirm `S03_ENABLED`, `S03_INTEGRATIONS_ENABLED`, allowed
clients, audiences, and active bindings in the requested environment. An overlay
or document does not establish deployed state.

Reuse the shared verifier, authenticated-call context, token forwarding, quota
client, and provisioning engines. Do not introduce a parallel JWT decoder,
alternate login path, or client-supplied identity shortcut. Preserve signature,
issuer, recipient audience, presenter (`azp`), subject (`sub`), actor and route
checks. Internal service authentication does not replace end-user authorization.

## Human GUI sessions

Inspect `web_classic/app/js/app.js`: Keycloak initialization, `fetchWithAuth`,
`checkAdminStatus`, `loadCapabilities`, `clearSessionView`, and logout handlers.
Keep `TrustNewsWeb`, the existing login/callback paths, token refresh, logout,
pre-authentication content gate, and sensitive-state cleanup. Use the existing
authenticated request helper rather than adding a second session manager.

Tokens, article text, evidence, and drafts remain in memory. Persist only the
existing language, theme, and menu preferences. Logout must stop polling and
clear sensitive views/state; verify that back/forward navigation or an old
asynchronous response cannot restore another session's data.

Treat `trust-admin` administration and `trust-read-all` global order access as
separate permissions. The GUI consumes `/backend/auth/is-admin`; UI visibility
is not authorization. Inspect Gateway and recipient checks as well. The legacy
`S03_ENABLED=false` branch has an admin fallback for global reads; do not extend
that fallback to S03. LIGHT/BLOCKCHAIN availability comes from backend
capabilities, not roles or a browser preference.

Distinguish expired/invalid authentication from an application permission denial
and a perimeter HTML 403. Do not redirect every 403 to login or display a
Cloudflare response as backend data. Preserve the four canonical rules in
`docs/security/cloudflare-ux2-constraints.md`, including independent BLOCK 1.

## External OAuth integrations

An integration is resolved by verified `issuer + azp + sub` and an active binding
containing `integration_id`, `org_id`, and quota identity. Human roles supplied
in its token do not grant administration or global read. Verify isolation between
different integrations in the same organization as well as across organizations;
do not reduce ownership checks to `org_id` alone.

The route catalog is the single source of allowed integration actions and
audiences; absent routes are denied. Check both Gateway and internal recipient.
`TrustNewsApi` is rejected as an integration in the current code. Do not adopt
its credentials, quotas, or orders, and do not recommend it for new clients.
Inspect existing legacy tools separately rather than weakening auth to make them
work. BLOCKCHAIN publication is currently rejected for integrations; preserve
that behavior until an explicitly authorized cross-cutting change is accepted.

Cost-bearing integration operations require the existing `Idempotency-Key`
contract. Reuse the same key/body for a replay of the same logical operation;
different payloads with the same key must conflict. Trace reservation,
consumption, and release through `api/common/utils/quotas_client.py` and Admin,
including organization and integration limits. Inspect the human accounting
path separately; do not impose an integration-only request contract on the GUI.
HTTP 202 requires polling `order_id` to a terminal state. An uncertain publication
must be reconciled before resubmission; a new key is a new operation.

## Provisioning and credential lifecycle

Reuse the relevant existing engine:

- `scripts/security/provision_s03_gui_user.py`: human user create/delete,
  memberships and quotas through the existing `TrustNewsWeb` client.
- `scripts/security/provision_s03_integration.py`: dedicated integration create,
  limits, rotation, suspension, reactivation and retirement.
- `scripts/security/provision_s03_organization.py`, `scripts/security/manage_s03.py`,
  and `scripts/security/inspect_s03.py`: organization management, shared operator
  interface and inspection; inspect supported options before use.
- `scripts/security/reconcile_s03_keycloak.py` and `scripts/security/render_s03_runtime.py`:
  existing client/audience and runtime policy reconciliation.

Read each engine's help and implementation first. Provisioners default to a
read-only plan and apply requires explicit context, context confirmation and
the reviewed plan hash. Preparing a prompt does not authorize applying a plan,
rotating a credential, granting a role, or deleting data. Reuse authorization
already given in the session and follow the engine's exact safeguards.

Credentials belong in private files outside Git and public artifacts. Preserve
the engines' directory/file permissions and redacted reporting. Keep private
PKI/Secrets separate from versioned operational configuration. For partial
failures, inspect disabled clients, bindings and quota records before retry;
retirement is not proof of order deletion or complete credential removal.

## Validation and prompt contract

Start with focused local tests in `tests/api/test_gateway_jwt_claims.py`,
`test_gateway_security.py`, `test_s03_security.py`, `test_s03_integrations.py`,
`test_validator_validation_isolation.py`, and the corresponding provisioning
tests in `tests/security/`. Mocked identities do not establish real OIDC login,
token issuance, deployed audience mapping, or mTLS/perimeter acceptance.

For live GUI checks, use the existing browser runner's login-only, session-probe,
or existing-order inspection modes when publication is unnecessary. For OAuth
campaigns, read `docs/security/run-s03-campaign.md` and
`scripts/security/run_s03_campaign.py`; keep PREPARE, VERIFY ON, TEST, CLEANUP,
and VERIFY OFF distinct and honor the authorized phase, budget and exact cleanup.

An auth prompt must state actor/flow, environment and SHA/configuration, route
and recipient, expected claims/binding, permissions, own/same-org/cross-org
cases, quotas/idempotency where relevant, session or credential lifecycle,
authorized writes/calls/cost, stopping rule, evidence and cleanup. Record 401,
permission 403, perimeter 403, 409 and 429 separately. Report local, kind and
Hetzner/K3s evidence separately; GUI OIDC acceptance does not certify external
OAuth acceptance or general release GO. Update `working.md` when the user asks
for a persistent progress log.
