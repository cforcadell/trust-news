---
name: assermetry-gui-client
description: "Analyze or test Assermetry GUI user journeys and write acceptance prompts covering identity, OIDC, orders, and permissions. Also use assermetry-frontend for visual or frontend code changes."
---

<a id="cliente-gui"></a>
# GUI Client

Read `AGENTS.md` and `.agents/skills/assermetry-frontend/SKILL.md` before editing `web_classic/app/`. This skill focuses on user journeys and client acceptance; the frontend skill holds the design, navigation, Cloudflare, and Nginx distribution details.

The client served under `/gui/` uses Keycloak `/auth`, OIDC `TrustNewsWeb`, and `fetchWithAuth` toward `/backend` (`web_classic/app/js/app.js`). Review login, refresh, logout, and in-memory state cleanup; editing/import, generation, and publication; history and detail; validators and administration. Backend capabilities govern LIGHT/BLOCKCHAIN. `trust-read-all` controls the global order view, and `trust-admin` controls administration; also verify authorization on the server.

When preparing a test or GUI prompt, cover ES/IN, light/dark themes, desktop/mobile, keyboard/focus, empty/error states, perimeter 403 versus permission 403, pending/terminal orders, and logout. Do not store content, evidence, or tokens in persistent browser storage or automatically retry an uncertain publication. The four Cloudflare rules are in `docs/security/cloudflare-ux2-constraints.md`.

Use `node --test tests/frontend/unit/*.test.js` for local logic and `node tests/frontend/e2e/run-regression.js --validate` for configuration. Real E2E creates orders and requires an authorized campaign. Distinguish simulated Chrome, GUI acceptance with real OIDC, and general release GO; record limits and results in `working.md` for ongoing work.
