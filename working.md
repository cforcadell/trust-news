<a id="bitácora-de-assermetry--siguiente-ciclo"></a>
# Assermetry Work Log — Next Cycle

## 2026-12-27 — Local search-provider rate limiting

- Added a shared per-process limiter for Common Search operations and retries. The configured start rate is 0.8 calls/s (1.25 s spacing) with a 30 s operation wait budget; 429 responses honor `Retry-After` or apply local jittered backoff. Rate-limit failures remain explicit technical errors.
- Kubernetes defaults now select Tavily for Source Router and Exa for Evidence Search. Each existing Secret supplies its selected provider's credential through the shared `API_KEY_PROVIDER` key; the key value is provider-specific, not its name. No secret values were changed. Both deployments run one Uvicorn worker per pod, so replicas and rolling updates multiply effective aggregate throughput.
- Updated Common Search, service and Kubernetes operations documentation. The focused suites passed: 170 tests across Common Search, Source Router and Evidence Search; Kustomize validation passed for local and prod overlays.
- KIND nodes are available, but the cluster has no Source Router/Evidence Search deployments, ConfigMaps or required Secrets. E2E deployment was not run because its prerequisites (especially provider credentials and S03/local service setup) are absent. No cluster resources were changed.
- No production deployment, commit or push was performed.

## 2026-12-26 — Validator type and evidence strategy icons

- Added shared validator identity icons beside names in validation details, the validator catalog and its detail view. The type icon covers each known validator type. Source-based validation adds a distinct icon for official-only search, official-first search or preselected domains.
- The validation view resolves the strategy recorded for that execution through its existing evidence policy helper. The catalog reads the configured strategy. Each icon has an ES/EN accessible label and tooltip.
- Local checks covered the three source policies, other validator types, unknown types, JavaScript syntax, all 14 frontend unit files and the offline E2E configuration. A synthetic mobile Chrome rendering checked icon legibility in dark mode. No live order or deployment was used.

## 2026-12-26 — Graded assertion consensus

- Implemented an additive order-read assessment for LIGHT and BLOCKCHAIN. Summary and Workbench share the five category keys. The detail uses frozen assigned weights, distinguishes abstentions from missing votes, and marks individual assessments, limited coverage and order phase.
- The API derives the assessment in memory. Persisted verdicts, weight configuration and publication workflows retain their existing contracts. Historical records without a reliable denominator show unavailable percentages.
- Backend regression covered scoring, order deadlines, document shape and validator cache safety. All 106 tests passed with three dependency deprecation warnings. All 14 frontend unit files passed. The two E2E campaign configurations validated offline.
- Synthetic Chrome checks compared Summary and Workbench/Consensus across ES/EN, light/dark and 1280/390 CSS pixels. All 16 combinations passed, including category filters and horizontal overflow checks. Two pre-change desktop captures provide a baseline. [Visual evidence](docs/tests/consensus-assessment) and [test procedure](tests/frontend/e2e/README.md#graded-consensus-checks).
- Acceptance evidence is local. Deployed OIDC journeys and operational release acceptance remain open.

<a id="2026-12-24--cierre-documental-de-v0014"></a>
## 2026-12-24 — v0.0.14 Documentation Closure

- Verified base: `postTFM`, HEAD `563f64fec4f4c1849c094dc3c697e2e42243fac8`; 16 commits since the local `v0.0.13d` tag. Initial changes in `docs/version.md` and `working.md` were preserved in the version archives.
- Scope, decisions, and evidence are consolidated in [the v0.0.14 sheet](docs/releases/v0.0.14.md) and [the archived work log](docs/history/working-v0.0.14.md). Historical results were not rerun or attributed to a deployed merge SHA.
- README repositioned as an Evidence-Based Verification Engine; the cross-cutting audit is in [the documentation report](docs/releases/v0.0.14-documentation-audit.md). Validation and its limits are recorded there.
- `docs/version.md` is prepared for v0.0.15 without inventing development or tests. Pending work is in the [backlog](docs/backlog.md), [issues](docs/issues.md), and [roadmap](docs/next_releases.md).
- Final validation: 102 Markdown files, 785 local links/anchors; one pre-existing reference to the missing frontend skill. External links: 30/41 accessible, 11 unverifiable. Prod policy and viewer contract: 18 passed; diff --check passed. Documentation assessment: conditional GO, without Hetzner operational acceptance.
- Documentation only: no functional or configuration changes, orders, inference, external campaigns, commit, push, merge, tag, publication, or deployment.

<a id="seguimiento-activo"></a>
## Active Follow-up

1. Review the documentation closure and separately authorize commit/publication when appropriate. Any new documentation SHA requires updating the candidate identification.
2. For v0.0.14, reconcile the S03 generation/validator audiences in Hetzner using fresh tokens, preflight, rollback, and deployment of the exact candidate according to the [procedure](docs/deploy/gitlab-github-release-workflow.md).
3. Accept OFF/WARM, functional contracts, errors/closure, GUI/OIDC/permissions, v3 consensus, and historical compatibility on that candidate. Record environment, SHA/images, and scenarios without substituting kind evidence.
4. Keep commercial/beta access authorization separate from development work and optional resilience improvements; do not reintroduce SQLite journals, their PVCs, or a discarded individual deadline.
