# Releases

This document brings together consolidated software scope through v0.0.14. The v0.0.14 entry records the requested documentation closure; it does not claim that Git tagging, remote publication, or operational acceptance has taken place. A software release, its Git tag, and operational acceptance for customers are separate states. The [v0.0.13c](releases/v0.0.13c.md) sheet preserves its historical snapshot; unreleased versions are in [next_releases.md](next_releases.md), and pending work is in [backlog.md](backlog.md).

## v0.0.14 — Evidence-based verification, UX and reliability

**Software documentation closure as of 24-12-2026; tagging, publication, and acceptance of the candidate in Hetzner remain pending.** Analyzed base: `postTFM` / `563f64fec4f4c1849c094dc3c697e2e42243fac8`. The closing edits are not yet part of that SHA. [Complete release sheet](releases/v0.0.14.md) · [Documentation audit](releases/v0.0.14-documentation-audit.md) · [Archived work log](history/working-v0.0.14.md).

- GUI UX 2.x: workbench, individual assertion/evidence/validation review, preselected domains, tracking, and provisional/final states; full GUI acceptance remains pending.
- Weighted v3 consensus for new orders, configurable LOCAL=2, and frozen weights; historical v2 semantics preserved without automatic backfill.
- Kafka at-least-once without SQLite or messaging PVCs, ACK and prefix commits, bounded retries, five tasks, and a window of 30 LIGHT records per worker; inference may repeat after failures. Partial generation and dependency errors with budgets and typed diagnostics.
- OFF/SUMMARY/FULL capture, WARM/COLD, viewer, and offline analysis are authorized development capabilities. Prod retains OFF/WARM only. F01-C MoE is a local experiment and does not replace the prod generator.
- Evidence: the 22-12 kind FULL/COLD control and recorded suites, without an accredited twenty-document campaign or acceptance of the merge in Hetzner. [Tests and limits](releases/v0.0.14.md#pruebas-y-evidencia-disponible).
- **Conditional documentation GO; no operational GO.** Preflight, S03 audiences, candidate images/configuration, and functional/GUI/consensus acceptance remain pending. FULL retention and expanded Kafka resilience are optional improvements; autonomous-access gates remain in the backlog.

<a id="v0013b--plataforma-de-demos-controladas"></a>
## v0.0.13b — Controlled Demo Platform

**Status: software work recorded in `postTFM`; NO-GO for customer access.** `d8b97af` documented v0.0.13b, but no local `v0.0.13b` tag or verified promotion to `main` exists. Pipeline `#3070111046` and K3s health evidence correspond to `722c1d57`, not the later documentation commit. S02/S03/S07a, S11-D, and S12-D lack full acceptance on an exact candidate in Hetzner. Hetzner/K3s is preproduction; production does not exist. [Archived scope and gates](releases/v0.0.13b.md) · [Candidate sheet](deploy/candidate-v0.0.13b-k3s.md).

- Guided LIGHT/SMART demos, Blockchain OFF, general/administrative mTLS, and at most two invited organizations with separate identities, disposable data, and limited validity.
- S02/S03/S07a require verification of effective integration and completion of Hetzner acceptance; S11-D/S12-D test edge, isolation, cost, deletion, and rollback on the same candidate. S01 requires linking preflights to the deployed SHA and accepting residual risks for the window.
- Until S05, guests may not start work that incurs costs; every authorized execution is supervised by the operator. If that limit cannot be enforced, only internal demos are allowed.
- Closure enables only the demos described in [the v0.0.13b sheet](releases/v0.0.13b.md#puertas-de-apertura-de-demos). It does not close v0.0.13, remove mTLS, or establish autonomous beta or production readiness.

<a id="etiquetado-pendiente-de-v0013b"></a>
### Pending v0.0.13b Tagging

No local tag or verified promotion to both `main` branches exists. Before tagging, fix the approved candidate, compare its contents with effective Hetzner/K3s evidence, and complete the demo gates. Follow the [general release procedure](deploy/gitlab-github-release-workflow.md#6-release) with explicit authorization. This documentation update creates or publishes no tags.

<a id="v0013c--generación-y-cierre-de-órdenes"></a>
## v0.0.13c — Generation and Order Closure

**Historical status as of 03-12-2026: the operator reported publication on GitLab and GitHub.** In that snapshot, the remote tag and SHA had not been checked, the local `postTFM` checkout was at `2eab4fb`, and the quota correction awaited commit. The local `origin/main..postTFM` reference contained 41 commits, 30 through `d8b97af`. [Local inventory and pending acceptance](releases/v0.0.13c.md).

- Generate Assertions: strategy/prompt tests, a versioned prompt separating facts, a 120-second HTTP/GUI timeout, and design documentation. Isolated tests do not establish improved production quality or speed.
- GUI: displays generation time and propagates `source_url` when publishing imported news.
- Deadline closure included in `43ef063`: configurable order deadline, `VALIDATED_AUTOMATICALLY`, audited late responses, and partial GUI results. [Design](architecture/designs/order-validation-deadline-design-2026-11-21.md). Historical order migration has not run.
- Uncommitted local v0.0.13c correction: atomic reservation, consumption, and release of human generation quota; removal of the second Kafka charge, with identity/transition rules shared with integration quotas. [kind evidence and limits](security/kind-quota-validation-2026-12-01.md). This is a partial S05 advance; inclusion in a candidate and Hetzner acceptance remain to be checked.
- **GO/NO-GO:** requires a single-SHA candidate, preflights, and effective Hetzner/K3s verification; customer NO-GO remains while v0.0.13b demo gates are open. Autonomous access is not enabled.

<a id="v0013d--integraciones-oauth-y-cuotas-idempotentes"></a>
## v0.0.13d — OAuth Integrations and Idempotent Quotas

**Status: released by the 13-12-2026 planning decision; the historical review did not establish a tag or full acceptance. On 24-12, the local `v0.0.13d` tag was verified at `f0005abe3fadd6ffa04c3788fdfd76fa5c1b38a4`, without a new remote check or operational acceptance.** Scope is limited to repository implementation and recorded evidence. Released does not mean GO for customers, beta, or production.

- S03 API integration engine: a new client per integration, organization association, authorized actions, quota, lifecycle, and isolation; `TrustNewsWeb` retains GUI login. `TrustNewsApi` is rejected for new integrations, but effective retirement requires an environment check. [Contract](security/s03-api-integrations.md).
- Idempotent human/OAuth generation quotas with reservation, consumption or release, and an operation associated with the order. Code and local tests cover double charging; acceptance of concurrency, replay, failures, and spending remains in [backlog.md](backlog.md).
- CI uses the supplied K3s CA and TLS name verification, supplied `known_hosts`, and `StrictHostKeyChecking=yes`; the old ISSUE-003/004 configuration no longer matches the checkout. Operational acceptance requires preflight and evidence from the deployed SHA.
- Hetzner OAuth campaign on 13-12: one LIGHT order reached `VALIDATED`, and exact deletion of two disposable resources was verified, according to that campaign's operational record (the active work log contains only the current cycle). Replay, cross-organization isolation, rotation, and the OFF cycle were outside that result. The production overlay declares OAuth ON; its effective state and image provenance require verification on promotion.
- S04, full S05/S06/S07b/S08→S09/S10 closure, S11/S12, and remaining OAuth acceptance move to [backlog.md](backlog.md). They are outside the released scope.

<a id="v0013--estabilización-funcional"></a>
## v0.0.13 — Functional Stabilization

**Status: deployed in Hetzner preproduction; functional validation and acceptance pending.** The operator reported deployment and successful pod, rollout, SMART, and Blockchain OFF checks. Deployment alone does not establish acceptance or a release tag. [Details and appendices](releases/v0.0.13.md) · [Issues](issues.md) · [Historical deployment guide](deprecated/deploy/main-posttfm-hetzner-smart-light.md) · [Current runbook](deploy/skaffold-server.md).

- LIGHT flow and v2 assertion contract integrated with generation, validation, Kafka, and persistence; BLOCKCHAIN path through CID, IPFS, and registration with error/retry states.
- Consensus-v2 with explicit votes, weights, abstentions, errors, and reasons; canonical RAG citations from delivered, eligible contexts.
- Dynamic Source Router, closed taxonomy, route-v2, versioned caches, and configurable DIRECT/PROVIDER/SMART Evidence Search, with HTML/PDF extraction and auditable provenance.
- Owner-isolated queries, JWT audience/client checks, sanitized links, UTC/ISO dates, terminal states, and partial-order summaries in GUI/API.
- Full --publish evaluation, the eleven-case Official Gold v0 corpus, viewer, offline analysis, generation/routing/retrieval traces, observed costs, and strict local regression.
- LIGHT diagnostics: [SMART, 31-10](../tests/data/evaluation/artifacts/e2e-20261031-181209/report.md), 19/22 strict E2E units and 22 VALIDATED orders; [DIRECT, 01-11](../tests/data/evaluation/artifacts/e2e-20261101-101658/report.md), 12/22, 88/139 extracted documents, and three grouped execution failures. Manifests declare a dirty tree, and the observed generation configuration changed; these results establish neither a causal comparison nor a stable factual release.
- LIGHT deployment uses SMART and keeps Blockchain disabled; DIRECT remains a diagnostic campaign. Functional validation through the Hetzner edge, resolution or formal acceptance of P1 issues, gold approval, and the remaining [acceptance checks](releases/v0.0.13.md#validación-y-aceptación-pendientes) remain pending.

## v0.0.12 - Closure of the perimeter and administrative access

- `assermetry.com` was published using Cloudflare with strict TLS and the
Hetzner's origin limited to its verified networks.
- The mTLS general temporary condition was maintained for the later beta gate (now `v0.0.15`) and mTLS protection
Permanent Administrative Office of Keycloak.
- OIDC was aligned with the canonical issuer and log login, session were checked,
  renovation of the token and loget.
- Gateway rejected the petitions without JWT and accepted a valid JWT with the role
  expected administrative.
- The Light and Blockchain tours were completed under protected access.
- The maintenance lock locked valid user and administrator sessions
and allowed both access to be recovered by disableting it.
- The base line closed the node and the 29 pods prepared without
Restarts, nine `Bound` PVC and observability available.
- `ISSUE-001` remains mitigated and its resolution is moved to `v0.0.13`.
- Controlled revocation of a disposable administrative certificate
is now scheduled for `v0.0.15`.

[Complete detail of v0.0.12 closure](releases/v0.0.12.md).

## v0.0.11 - Validators with evidence and renewal of the frontend

- Economic model recommendation endpoints were added through a
API router.
- The Keycloak login theme, the frontend style and the
presentation of validation results.
- Support was incorporated in Spanish and English.
- Monitoring of MongoDB and Kafka was added by Kafdrop.
- Admin and normal users separated and one user adopted
application for APIs.
- The Pydatic models and common functions were centralized.
- Validators were classified as:
`LLM_MEMORY_VALIDATION`, `LLM_SEARCH_VALIDATION`, `RAG_EVIDENCE_VALIDATION`, `DETERMINISTIC_VALIDATION` and `HUMAN`.
- The `evidence-search` service was created, with an abstracted search provider,
Exa support, preferred domain profiles, cache and download content to chunks for RAG validators.
- A RAG validator with preferred domains and two RAG validators was configured
additional models, without such restriction.
- Online search validators support `LOCAL`, `NONE` modes,
`EXT_OFFICIAL_FIRST` and `EXT_ONLY_OFFICIAL`.
- The assertion generator limits each assertion to a single fact and uses the
standard categories throughout the chain.
- Traefik became the common Ingress of local and productive environments.

The historical source left unconfirmed proof that Light mode does not send validations when validators do not exceed health check.

## v0.0.10 - Validators configuration and v2 assertion protocol

- The settings of each validator are stored in IPFS and your hash remains
registered in blockchain during discharge, upgrade and drop.
- The contract issues `new_validator_config` and allows to recover validators with
Your configuration hashes.
- `validate-assertions` synchronizes the settings recorded when booting,
when changing the administrative configuration and de-coding a validator.
- `news-chain` exposes validators, listens to on-chain changes, recovers
IPFS configuration and publishes the relevant events in Kafka.
- `news-handler` maintains a cache of validators, updates it by
events and saves the applicable settings along with each validation.
- Added queries by hash, supplier and model, with recovery
optional validations and links to your orders.
- Gateway protects and routes new endpoints with the same security model
that the rest of the API.
- The frontend allows you to list validators, consult their settings and browse
from its validations to related orders.
- The shared Pydatic models were moved to the common module.
- The v2 assertion protocol was introduced for generation, validation, mode
Light and blockchain, with rich payloads, search context, domain selection, cache and RAG responses.
- The services of assertions, validation, chain and search for evidence
adopted the new form of payload and evidence metadata persist.

The versioned settings of a validator contain name, type, supplier, model, high and update dates, low date and status.

## v0.0.9.1 - Current consumption of quotes

- Fees are deducted when consuming the service.
- `news-handler` processes the received events and generates the assertions
  corresponding.

## v0.0.9 - Limit Rate and User Management

- Key control and rate limitation were incorporated.
- Users have consumption limits for the generation of assertions and
  Validation.
- An administrative module was added to manage new users.
- The Python tests were updated.
- Gateway automatically drifts and applies `client_id` to endpoints of
orders.
- The frontend restricts the visibility of the orders to the effective customer.

## v0.0.8 - Gateway, Keycloak and productive preparation

- They optimized and hardened the Dockerfiles.
- Keycloak's integrated.
- A unique Gateway was incorporated, with public APIs and integration with Keycloak.
- Nginx directs calls exclusively through the Gateway.
- Kafka works in KRaft mode, without ZooKeeper.
- Strict validation of the issuer, hostname and HTTPS was added.
- Volatile configuration moved to environment variables and were added
`.env` files without secrets.
- Automatic testing validates the creation and consultation calls of
  orders previously obtaining a token OAuth.
- Profiles and productive deployment configurations were prepared.
