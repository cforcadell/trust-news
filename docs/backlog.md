<a id="backlog-activo-tras-el-cierre-documental-de-v0014"></a>
# Active Backlog After v0.0.14 Documentation Closure

This record preserves the scope previously listed as full v0.0.13d closure that has not been implemented or accepted. Local OAuth and quota implementation belongs to the [released scope](releases.md#v0013d--integraciones-oauth-y-cuotas-idempotentes), but does not by itself satisfy these gates. Each closure requires evidence from the same SHA, configuration, and environment; P0 takes immediate priority.

<a id="seguridad-admisión-y-operación"></a>
## Security, Admission, and Operations

| Package | Pending work | Gate |
| --- | --- | --- |
| S04 | `NetworkPolicy` with `default-deny`, minimum rules, and enforcement tests between sensitive services. | Before autonomous access. |
| S05 | Accept organization/integration quotas under concurrency, replay, failures, and spending limits; reconcile reservations and Kafka at-least-once, including lost ACK, rebalance, and persistent effects. | Before autonomous access. |
| S06 | Organization, user, and integration status/validity; effective revocation and policy for work in progress. | Before autonomous access. |
| S07b | Producer/consumer identity, ACLs by topic/action, and Kafka event policy/idempotency. | Before autonomous access. |
| S08 → S09 | Encrypted external backup and isolated restoration of MongoDB and Keycloak; then supported MongoDB migration with a rehearsed return path. | Restore before migrating or admitting data that must be retained. |
| S10 | JWKS caching, rotation, and bounded failure on top of existing cryptographic verification. | Before autonomous access. |
| S11/S12 | Full acceptance of edge, isolation, spending, deletion, messaging, recovery, and LIGHT/SMART regression with effective SHA/images in Hetzner. | Before autonomous opening. |
| S03/OAuth | Complete negative, replay/conflict/quota, cross-organization isolation, rotation, and suspension tests in Hetzner; verify effective retirement of `TrustNewsApi` and regression of `TrustNewsWeb`. | Before declaring integration GO. |

The S02/S03/S07a and S11-D/S12-D guided-demo gates retain their own scope in [v0.0.13b](releases/v0.0.13b.md); a partial campaign does not close them.

<a id="calidad-y-producto"></a>
## Quality and Product

- [ISSUE-017](issues.md#issue-017---representative-evaluation-of-factual-quality-and-adverse-content): approve the gold reference set, expand the corpus, and repeat factual acceptance.
- [ISSUE-021](issues.md#issue-021---a-recovered-source-can-self-confirm-the-news-and-circumvent-documentary-policy) and [ISSUE-026](issues.md#issue-026---recuperación-directa-de-fuentes-primarias-insuficiente): address primary-source acquisition and documentary policy with representative tests.
- [ISSUE-025](issues.md#issue-025---timeout-de-evidence-search-deja-validadores-sin-decisión) and [ISSUE-027](issues.md#issue-027---una-orden-publicada-queda-sin-estado-terminal-por-timeout-de-sondeo): reproduce timeout and terminal closure with observable timings and transitions.
- Two-stage assertion generation: unimplemented proposal; evaluate quality, latency, and cost before deciding whether to adopt it.

The [v0.0.14 GUI](releases/v0.0.14.md) includes progress on ISSUE-009, ISSUE-010, and ISSUE-020; it does not close pending mandatory review, export, or real acceptance. Follow-up continues in v0.0.15. Autonomous beta moves to v0.0.15; this backlog retains its blockers without claiming an unverified closure date.

<a id="continuidad-por-hito"></a>
## Continuity by Milestone

| Milestone or scope | Pending work | Status and effect |
| --- | --- | --- |
| v0.0.14 acceptance in Hetzner | S03 audiences, preflight/rollback, SHA/images, OFF/WARM, errors/closure, GUI/OIDC, permissions, v3 consensus/historical orders | Existing prod gates in the release sheet; not completed by documentation closure |
| v0.0.15 beta | ISSUE-009/010/020 and pending GUI acceptance; mandatory review and reusable export where absent | Partial implementation and local tests; issues remain open |
| v0.0.15 before autonomous access | S04–S12 and remaining S03 work from the security table | Retain required scope/evidence; do not declare closure based on implementation |
| v0.0.15–v0.0.16 evaluation | Protocol for evidence usefulness, justification quality, manual research/LLM with Internet access, time, and additional searches | Proposed goals; no demonstrated savings or superiority |
| Development without prod blocking | Physical FULL retention, expanded campaigns, graphical viewer acceptance, and F01-C/model evaluation | FULL/hydration accepted in the 22-12 kind control; do not list them as absent again |
| Optional resilience | Additional broker, replay, rebalance, and persistent-effect campaigns | No new release blocker; S05/S07b retain autonomous-access gates |
| Documentation hygiene | Missing frontend skill referenced by AGENTS and GUI guides | Restore the skill from its authorized source in a separate task; do not invent its instructions |

Kafka SQLite journals, their PVCs, and dedicated gates are removed from the current scope. An individual validator deadline was discarded for v0.0.14. Benchmark SQLite remains a valid offline index, unrelated to message delivery.
