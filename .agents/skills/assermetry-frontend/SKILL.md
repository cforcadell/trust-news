---
name: assermetry-frontend
description: "Design, implement, review, or test Assermetry's static Vanilla JS GUI and user journeys, preserving navigation, API contracts, evidence semantics, accessibility, ES/EN, themes, Cloudflare constraints, and Nginx artifact boundaries."
---

# Assermetry Frontend

Read `AGENTS.md` and inspect equivalent implementations before designing or
editing. This guide restores the frontend skill removed in commit `82ef4ff`,
consolidating its former references and checking them against the current GUI.
Use [assermetry-auth](../assermetry-auth/SKILL.md) for identity/session and
authorization changes and [assermetry-tests](../assermetry-tests/SKILL.md) for
test execution. Do not duplicate their engines or procedures here.

## Implementation and distribution

The GUI is static HTML/CSS/Vanilla JS in `web_classic/app/`: `index.html`,
`js/app.js`, `js/i18n.js`, `css/style.css`, and `css/ux2.css`. Preserve this
workflow; do not introduce a framework, build pipeline, or one-off renderer for
a case already supported by shared functions. Inspect consumers and tests before
changing selectors, handlers, payload fields, or presentation helpers.

Keep the base `/gui/`, public requests under `/backend`, and Keycloak under
`/auth` through the existing Gateway. `web_classic/Dockerfile` copies a reviewed
runtime file allowlist into Nginx. Do not replace it with a directory-wide copy:
skills, tests, fixtures, development files, credentials, and private configuration
must not enter the served artifact. When adding a runtime asset, update its
references, Dockerfile allowlist, and the matching distribution test together.
Inspect `k8s/` ingress/configuration for the deployed prefix and Nginx behavior;
do not assume `web_classic/nginx_k8s.conf` alone defines the effective perimeter.

## Shared design and interaction patterns

Reuse semantic tokens in `ux2.css`, local Inter fonts and SVG icons, existing
button/form/table/tab/status patterns, and the `I18N` dictionaries. Keep medium
information density, readable neutral surfaces, restrained borders, and the
existing teal action/navigation accent. Apply improvements to the shared pattern
across equivalent views rather than accumulating per-screen overrides.

Keep ES/EN dictionaries and translated visible/accessible labels aligned. Respect
the system's initial light/dark choice and the user's preference. Show status in
text as well as color. Check visible focus, keyboard operation, reduced motion,
zoom, long content, loading, empty, partial, permission and error states.

Use `labelTableCells` and the existing responsive table patterns. Long IDs and
URLs must wrap without expanding the viewport; genuine horizontal scroll areas
need keyboard access and a localized accessible name. Mobile menu focus/inert
behavior and desktop collapsed-menu labels must remain usable.

## Navigation and functional coverage

Preserve the current section structure: New verification, Verifications,
Validators, expandable Audit tools, and conditional Administration. Account
controls group language, theme, identity and logout. Order detail has four main
tabs: `summary`, `workbench`, `process`, and `audit`. Reuse hash/history navigation
under `/gui/#...`, browser back/forward, and existing legacy-link handling; do not
add server routes or put article text, evidence, or tokens in URLs/history state.

Before a redesign, map the affected existing actions and states:

- Creation: URL import and text editing, generate/review/edit/add/delete
  assertions and categories, automatic or reviewed publication, mode selection,
  quotas, progress, timeouts, errors and duplicate-submit protection.
- History: filters, ID search, pagination, refresh, technical columns and global
  read under the existing permission. Prefer the backend's bounded article
  preview to hashes in ordinary lists; do not fetch each order's detail merely
  to enrich rows.
- Detail: shared original article text, recorded result/coverage, assertion
  master/detail Workbench, evidence, validator votes/weights, consensus, Process
  polling/events, and mode-dependent Audit/integrity data.
- Validators and Administration: list/detail/filter/statistics, LLM configuration,
  consensus settings and recommendations with the existing server permissions.
  Do not add API-key management to the GUI.

Preserve `orderViewRevision`, view reset, stale-response guards, polling lifecycle,
pending/terminal transitions including `VALIDATED_AUTOMATICALLY`, and navigation
while processing. Drafts remain in memory between screens and are cleared on
logout. Reuse `submitPublication` and its in-flight guard; do not automatically
retry an uncertain publication. If the task is presentation-only, keep behavior,
timing, payloads, action availability and business semantics unchanged.

## Evidence semantics and security boundaries

Render the backend's recorded result; do not recalculate business consensus in
an independent UI implementation. Coverage and weighted vote shares are not
probabilities of factual truth. Distinguish TRUE/FALSE/UNKNOWN, pending/failed
validators, incomplete coverage, retrieved/used/declared evidence, documentary
opinions, and technical errors. Missing evidence is not contradiction; valid
citation identity does not demonstrate semantic support. Do not expose private
model reasoning or label ordinary metadata as such.

Reuse text escaping, safe URL/link handling, existing renderers and
`fetchWithAuth`. Review dynamic HTML, attributes and inline handlers when changing
rendering. Do not persist tokens, drafts, content or evidence in browser storage.
Keep backend capabilities, server authorization and organization isolation;
hiding a button never grants or enforces access.

Read `docs/security/cloudflare-ux2-constraints.md` before changing resources,
requests or auth navigation. It is the single canonical source of all four BLOCK
expressions. Preserve independent BLOCK 1, verified/non-revoked mTLS and allowed
namespaces, blocked API-documentation/Git paths, and allowed backend methods
GET/HEAD/POST/OPTIONS/PUT. Do not require perimeter changes to support the GUI.

## Validation and frontend prompt contract

For GUI code changes, start with syntax and relevant existing unit tests:

```bash
node --check web_classic/app/js/app.js
node --check web_classic/app/js/i18n.js
node --test tests/frontend/unit/*.test.js
node tests/frontend/e2e/run-regression.js --validate
git diff --check
```

Inspect `cloudflare-compat.test.js`, navigation/publication/progress, Workbench,
preview, evidence, consensus and audit unit tests for the affected behavior.
For visual work, also check actual browser rendering on desktop/mobile, ES/EN,
light/dark, keyboard/focus, zoom, overflow, console and network errors. Synthetic
fixtures can exercise UI states without paid providers; they do not prove live
OIDC, API authorization, mTLS, or Cloudflare behavior. Syntax/unit/configuration
checks alone do not establish a visual review or full WCAG conformance.

Real E2E uses `tests/frontend/e2e/README.md` and can create LIGHT and BLOCKCHAIN
orders by default. Select authorized cases explicitly, honor write/call budgets,
and retain created IDs and cleanup results. Do not deploy solely to complete a
local UI or documentation task. Distinguish implementation, local/synthetic
checks, authenticated browser acceptance, and release approval.

A frontend prompt must identify the user journey/screens, existing helpers and
contracts, functional scope, preserved auth/permissions/capabilities, responsive
and accessibility states, languages/themes, asset-distribution constraints,
test levels and acceptance evidence. Record progress in `working.md` when
requested; report remaining development and real acceptance separately.
