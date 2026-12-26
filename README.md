# Assermetry

**Evidence-Based Verification Engine**

Assermetry helps people and software investigate factual content. It breaks
content into verifiable claims, retrieves information from real sources,
selects relevant evidence and returns structured assessments with reviewable
justifications. The frontend and API make the collected sources, excerpts,
claims and results available for further review.

The main product asset is the evidence and its traceable connection to each
claim. The aim is to reduce repeated searching and document collection, help
users make informed decisions and increase their capacity to review factual
content. Time saved and comparative quality remain hypotheses to measure.

The documented software scope is [v0.0.14 — Evidence-based verification, UX
and reliability](docs/releases/v0.0.14.md). Git tagging, publication and
acceptance of the candidate in Hetzner/K3s are pending. Hetzner is
preproduction; profile names ending in `-prod` do not establish production
readiness. See the [release catalog](docs/releases.md),
[acceptance record](docs/releases/v0.0.14.md#criterios-de-cierre-de-v0014),
[documentation audit](docs/releases/v0.0.14-documentation-audit.md) and
[roadmap from v0.0.15](docs/next_releases.md).

Assermetry began as a Master's Thesis and remains a research and product
validation prototype with controlled access.

## Evidence First

The verification workflow follows this hierarchy:

1. **Evidence** provides documents and excerpts that can be inspected.
2. **Justifications** explain how the available evidence relates to a claim.
3. **Validators** contribute complementary assessments within their declared coverage.
4. **Consensus** summarizes those assessments and highlights disagreements.
5. **The user or consuming system** interprets the material and decides what to do.

`TRUE`, `FALSE` and `UNKNOWN` are useful structured outcomes. They are not a
guarantee of truth, and weighted consensus is not a calibrated factual
probability. Several validators can share the same source or model error.
Generated justifications are explanations for review, not access to a model's
internal reasoning.

A small numerical difference can make a claim literally incorrect while the
retrieved documents still answer most of the user's research question.
Disagreement about a verdict does not by itself make the investigation useless.

Different checks establish different things:

| Dimension | What the engine provides | Limit |
| --- | --- | --- |
| Source existence | Retrieved URLs and acquisition outcomes | A real website can contain incorrect information |
| Excerpt integrity and provenance | Canonical contexts, hashes and acquisition metadata | Integrity of an acquired copy does not authenticate the publisher |
| Evidence relevance | Retrieval ranking, routing and context selection | Ranking does not prove semantic relevance |
| Justification grounding | Citations checked against eligible contexts delivered to the validator | Valid citation identity does not prove semantic entailment |
| Evidence sufficiency | Assessments, abstentions, errors and disagreement indicators | A conclusion can still lack important facts or perspectives |

See [Evidence Search](docs/architecture/apis/evidence-search.md) and the
[evaluation guide](docs/tests/evaluation.md) for the implemented checks and
what remains unmeasured.

## From Content to Reviewable Results

```mermaid
flowchart LR
    A[Content] --> B[Atomic factual claims]
    B --> C[Category-compatible validators]
    C --> D[Sources and evidence]
    D --> E[Individual assessments and justifications]
    E --> F[Consensus and discrepancies]
    F --> G[Human or API consumer review]
```

The UX 2.x workbench supports content entry and import, assertion editing,
individual review of validations and evidence, preselected domains, process
events and provisional or final states. History and administrative views use
the existing server permissions. A complete mandatory human approval workflow
and reusable report export remain open in [ISSUE-009 and ISSUE-010](docs/issues.md).
Local frontend checks and kind evidence do not replace acceptance with real
OIDC, mobile devices, assistive technology and the deployed candidate.

Generation preserves valid assertions when individual candidates fail schema
or taxonomy checks and reports discarded candidates. Dependency budgets,
typed failures and terminal order states help expose incomplete work; they
do not guarantee every order will produce a factual conclusion.

The API uses the existing `/backend` namespace. The static GUI is served
under `/gui/`, and Keycloak under `/auth`. GUI login retains OIDC
`TrustNewsWeb`; controlled integrations use provisioned OAuth client
credentials. Tokens, content and evidence must not be stored in persistent
browser storage. Language, theme and menu preferences may persist.

## Validators Should Validate What They Know

Claims carry a strict `categoryId`; validators declare their supported
categories through `VALIDATOR_CATEGORIES`. The engine selects active,
compatible automatic validators. Declared coverage is a routing contract,
not proof of expertise. Categories remain broad and require evaluation.

| Type | Current worker support | Information used |
| --- | --- | --- |
| `LLM_MEMORY_VALIDATION` | Automatic | Model knowledge; no documentary retrieval |
| `LLM_SEARCH_VALIDATION` | Automatic with supported provider | Provider search; declared links are unverified by Assermetry |
| `RAG_EVIDENCE_VALIDATION` | Automatic | Retrieved contexts and canonical citations |
| `DETERMINISTIC_VALIDATION` | Modeled; non-automatic exector | Future rules, databases or official APIs |
| `HUMAN` | Modeled; no complete human workflow | Future expert contributions |

The current manifests configure three RAG workers using
`EXT_ONLY_OFFICIAL`, `EXT_OFFICIAL_FIRST` and `LOCAL`. LOCAL resolves eligible
domains through Source Router before Evidence Search retrieves documents.
Official-source ranking and classification do not establish factual authority
or guarantee that all primary sources can be acquired.

Corporate knowledge bases, public bodies, scientific repositories, official
APIs, deterministic rules and human experts are future extensions of this
architecture. They are neither existing integrations nor prerequisites for
the engine to provide useful research material today.

### Consensus and Historical Results

New orders use **consensus-v3**. Default weights are 1 for every validator
type and external RAG strategy, with a configurable **LOCAL RAG override of
2**. The order snapshots its weight configuration; validator type, strategy
and effective weight are frozen at assignment. Administrative changes require
`trust-admin` and affect subsequent orders.

Completed `TRUE` and `FALSE` votes compete by total weight. A tie or no
decisive votes yields `UNKNOWN`; abstentions are reported and errors and
pending responses do not vote. There is no minimum decisive coverage rule or
reputation multiplier in v3. Disagreement and provisional indicators remain
visible. Historical orders retain their earlier policy, including v2 and
legacy lookup where applicable, without an automatic backfill.

The Summary counts assertions across five grades. **Supported** and **Refuted** require matching decisive votes from every assigned validator and at least two validators. Other decisive results receive a **Favourable assessment** or **Unfavourable assessment**. An **Inconclusive** result includes weighted ties. The Workbench identifies individual assessments and shows how the frozen assigned weight divides between votes, abstentions, pending validations and failures or missing responses. These shares describe validator assessments and do not estimate the probability that a claim is true.

The [validator architecture](docs/architecture/validator-summary.md) describes
both algorithms and their limitations.

## Architecture and Operating Modes

```mermaid
flowchart TD
    UI[GUI or API client] --> GW[Gateway and verified identity]
    GW --> NH[News Handler]
    NH <--> K[Kafka]
    K <--> GA[Generate Assertions]
    K <--> V[Category-compatible validators]
    V -->|LOCAL| SR[Source Router]
    V --> ES[Evidence Search]
    SR -->|eligible domains via validator| ES
    NH --> DB[(MongoDB)]
    SR --> DB
    ES --> DB
    NH -. BLOCKCHAIN .-> IPFS[IPFS]
    K -. BLOCKCHAIN .-> NC[News Chain]
    NC --> ETH[Private Ethereum]
```

| Mode | Role |
| --- | --- |
| `LIGHT` | Kafka and MongoDB workflow without requiring IPFS or blockchain for validation results |
| `BLOCKCHAIN` | Optional IPFS documents and private Ethereum references for integrity, traceability and auditability |

Blockchain records references to submissions and results. It does not prove
factual truth. `BLOCKCHAIN_ENABLED=OFF` is the deployment default; enabling it
requires the existing operational and security gates.

Kafka processing is **at-least-once**, with manual offsets, acknowledged
publication and commits of successful consecutive records per partition.
The shared engine bounds retries and concurrency. LIGHT permits five tasks
and a window of 30 uncommitted records per worker. Failures can repeat work,
including inference; this is not exactly-once processing. Runtime Kafka
messaging uses no SQLite journal or messaging PVC. The benchmark's SQLite
history is separate. See [Kafka contracts and lifecycle](docs/architecture/kafka-messaging-and-use-cases.md).

MongoDB stores operational state, quota records, validator metadata and
retrieval caches. LIGHT can recover its validator catalog without a running
News Chain. Kubernetes and Skaffold define local kind and Hetzner/K3s profiles.
The [detailed architecture](docs/architecture/TrustNews_detailed.md) connects
these components to their API contracts.

## Configuration and Evaluation

Versioned defaults are environment-specific and may be overridden by
persistent administrative runtime settings. Production-profile generation
uses GPT-5 Nano; the local F01-C experiment uses GPT-OSS-120B through
Cerebras. Source Router has one replica. The current model and timeout
inventory is in [LLM configuration](docs/architecture/llm.md), with
[override rules](docs/architecture/llm-runtime-configuration.md).

| Profile | Evaluation capture | Cache | Status |
| --- | --- | --- | --- |
| `prod` | `OFF` only | `WARM` only | Enforced policy; candidate acceptance pending |
| Authorized development evaluation | `OFF`, `SUMMARY`, `FULL` | `WARM` or authorized `COLD` | Private artifacts and local tooling |

SUMMARY, FULL, COLD, the E2E viewer and model benchmarks are development or
explicitly authorized evaluation capabilities. FULL requires shared private
artifact storage; it is not enabled in prod. A run identifier alone does not
enable capture. OFF retains functional evidence, citations and justifications
while excluding evaluation extras. [Capture and viewer contract](docs/tests/benchmark-viewer-contract.md).

The recorded [kind stabilization](docs/tests/kind-evaluation-stabilization-2026-12-22.md)
accepted one complete FULL/COLD runner control and reports three created
orders reaching `VALIDATED`. It does not establish a twenty-document campaign,
prod acceptance, or comparative factual quality. F01-C remains experimental.

### What We Need to Measure

Proposed product evaluation goes beyond verdict accuracy:

- Source quality and authority; evidence relevance and sufficiency.
- Citation integrity and traceability; semantic grounding of justifications.
- Coverage of relevant facts, nuances and conflicting evidence.
- User research time, additional searches needed and task completion.
- Cost and latency per verification.

Future beta and pilot work should compare equivalent research tasks with
manual investigation and a general-purpose LLM with Internet access, using
reviewed references and matched budgets. No time-saving or superiority claim
has been demonstrated. See the [evaluation guide](docs/tests/evaluation.md),
[benchmark tools](docs/tests/llm-benchmark.md) and [roadmap](docs/next_releases.md).

## Installation and Operation

Start with the runbook for the intended environment:

- [Local kind setup](docs/deploy/skaffold-local.md): prerequisites, private environment files, bootstrap and Skaffold profiles.
- [Hetzner/K3s](docs/deploy/skaffold-server.md): private Secrets, TLS, manual CI and rollback.
- [Common Kubernetes procedures](docs/deploy/k8s-common.md): profiles, dependencies and blockchain mode.
- [GitLab/GitHub release procedure](docs/deploy/gitlab-github-release-workflow.md): preflight, candidate acceptance, promotion and subsequent tagging.

Private credentials and PKI stay outside versioned operational files. The
static Nginx artifact must contain only GUI runtime assets. It must not expose
tests, fixtures, skills, credentials or development configuration.

The perimeter must retain the owner's four independent Cloudflare BLOCK
constraints. The [Hetzner Cloudflare runbook](docs/deploy/skaffold-server.md#12-cloudflare)
covers deployment checks. General mTLS remains
in place pending a separately approved beta cutover; permanent administrative
mTLS, server permissions and organization isolation remain required.
`trust-admin` and `trust-read-all` grant different capabilities.

## Documentation and Tests

- [Documentation index](docs/README.md).
- [Test catalog and local suites](docs/tests/tests.md).
- [Frontend E2E guide](tests/frontend/e2e/README.md).
- [OAuth integration design](docs/architecture/designs/oauth-api-integrations-design.md) and [S03 identity design](docs/architecture/designs/s03-design.md).
- [Known issues](docs/issues.md) and [backlog](docs/backlog.md).
- [v0.0.14 scope and evidence](docs/releases/v0.0.14.md), [next cycle](docs/version.md) and [working log](working.md).

Historical reports retain the configuration and outcomes of their own date.
Some local artifacts are ignored by Git and are unavailable in a clean clone;
a report is not a substitute for its original evidence.

## Current Limits and Product Status

Quality is not established by a large, independently reviewed benchmark.
Semantic support, source independence and completeness remain open evaluation
questions. Retrieval depends on provider capabilities and source availability;
primary sources may be inaccessible. Automated workers are AI-based;
deterministic and human executors remain future work.

Hetzner uses a single node and is not highly available. Security, quotas,
recovery and admission gates remain in the backlog, with acceptance tied to
the exact deployed candidate. Software release, Git publication, deployment,
operational acceptance and commercial access are separate decisions.

Assermetry makes no claim of product-market fit or production readiness.
Licensing, intellectual property, provider terms, data handling and liability
must be resolved before commercial use. The repository has no standalone
license file granting commercial rights; its documented purpose remains
academic and research use.
