<a id="documentación-de-assermetry"></a>
# Assermetry Documentation

The latest consolidated software scope is [v0.0.14](releases/v0.0.14.md), with Git tagging, publication, and operational acceptance still pending. The gates are in [backlog.md](backlog.md); [version.md](version.md) prepares the v0.0.15 cycle. The v0.0.13c snapshot is preserved in [its historical release sheet](releases/v0.0.13c.md). Hetzner/K3s is preproduction; technical profile and overlay names ending in `-prod` do not establish production readiness. Tests in kind do not establish the same result in Hetzner.

[Documentation closure report](releases/v0.0.14-documentation-audit.md) · [Archived v0.0.14 work log](history/working-v0.0.14.md). The README presents the evidence-based verification engine; the contracts distinguish citation integrity, semantic support, and sufficiency.

<a id="guías-vigentes"></a>
## Current Guides

- **Status and planning:** [release catalog through v0.0.14](releases.md),
  [v0.0.13b archive](releases/v0.0.13b.md), [roadmap from v0.0.15](next_releases.md), [backlog](backlog.md),
  [functional issues](issues.md), and [operational work log](../working.md).
- **Deployment:** [local kind](deploy/skaffold-local.md),
  [Hetzner/K3s](deploy/skaffold-server.md), [common procedures](deploy/k8s-common.md),
  [Hetzner Secrets](deploy/secrets-hetzner.md),
  [candidate sheet](deploy/candidate-v0.0.13b-k3s.md), and
  [GitLab/GitHub workflow](deploy/gitlab-github-release-workflow.md).
- **Security and integrations:** [S02 design](architecture/designs/s02-design.md),
  [S03 identity design](architecture/designs/s03-design.md),
  [OAuth integration design](architecture/designs/oauth-api-integrations-design.md),
  [Cloudflare perimeter and Hetzner deployment](deploy/skaffold-server.md#12-cloudflare),
  [Secrets inventory and preparation](deploy/secrets-hetzner.md), and
  [security tooling](../scripts/security/).
- **Tests:** [suite catalog and selection](tests/tests.md),
  [browser E2E](../tests/frontend/e2e/README.md),
  [evaluation](tests/evaluation.md), [LLM benchmark](tests/llm-benchmark.md),
  and [viewer contract](tests/benchmark-viewer-contract.md).
- **Architecture:** [overview](architecture/TrustNews_detailed.md),
  [APIs](architecture/apis/), [shared providers](architecture/common-providers.md),
  [Source Router fallback and recovery](architecture/apis/source-router.md#fallback-and-recovery),
  [Kafka messaging](architecture/kafka-messaging-and-use-cases.md),
  [validators](architecture/validator-summary.md), and
  [LLM configuration](architecture/llm-runtime-configuration.md).

The non-secret S03 JSON inventories used by scripts live in
[`../scripts/security/config/`](../scripts/security/config/). Detailed S03
campaign, provisioning, migration and TLS procedures, along with security
reports under `security/`, are local-only and are not distributed with the
repository.

<a id="evidencia-y-documentos-históricos"></a>
## Evidence and Historical Documents

Dated reports, audits, plans, and work logs under `architecture/`,
`tests/`, `security/`, `deploy/`, and `releases/` preserve conclusions from
their own date; they do not prove the effective current state. Check the version
and environment of each result. In particular, the evidence engine and viewer
plans contain decisions and their evolution; the API and viewer contracts are
the usage references.

Some reports link to `tests/data/*/artifacts/`: these outputs are local and
excluded from Git, so the links may not exist in another checkout. A report's
text does not replace verifiable preservation of its original artifacts.

Superseded procedures are retained in [deprecated/](deprecated/README.md)
for historical reference; do not execute their commands. When changing a path,
check repository references and automation before removing it.
