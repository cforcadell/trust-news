# Assermetry Architecture

Current reference reconciled with `postTFM` / `563f64f` for the v0.0.14
documentary closure. The code and environment manifests define implementation;
this document does not establish acceptance of a live deployment.

Assermetry is an **Evidence-Based Verification Engine**: it collects and
structures research material, justifications and complementary assessments.
Evidence is central; consensus helps summarize and locate disagreement.
Neither a verdict nor a blockchain record guarantees factual truth.
[Product introduction](../../README.md) · [Release evidence](../releases/v0.0.14.md).

## Components and Boundaries

```mermaid
flowchart TD
    U[GUI / API consumer] --> CF[Cloudflare and Traefik]
    CF --> GUI[Static GUI /gui/]
    CF --> KC[Keycloak /auth]
    CF --> GW[Gateway /backend]
    GW --> NH[News Handler]
    GW --> AD[Admin via authorized routes]
    NH <--> K[Kafka]
    K <--> GA[Generate Assertions]
    K <--> V[Validators]
    NH --> DB[(MongoDB)]
    AD --> DB
    V -->|LOCAL| SR[Source Router]
    V --> ES[Evidence Search]
    SR --> DB
    ES --> DB
    K -. BLOCKCHAIN .-> IP[IPFS API]
    K -. BLOCKCHAIN .-> NC[News Chain]
    NC --> ETH[Private Ethereum]
```

Logical arrows summarize calls and events; concrete topics and consumers are
in [Kafka messaging](kafka-messaging-and-use-cases.md). Router returns eligible
domains to the validator, which passes them to Evidence Search. Evidence
Search does not call Router. Search and LLM adapters live in
[common providers](common-providers.md), without dependencies on service modules.

| Component | Owner responsibility | Contract |
| --- | --- | --- |
| Gateway | Verified identity, authorization, public routing and effective ownership | [Gateway](apis/gateway.md) |
| News Handler | Orders, events, lifecycle, validator catalog and consensus snapshots | [News Handler](apis/news-handler.md) |
| Generate Assertions | Structured extraction, taxonomy checks and candidate-level discard | [Generator](apis/generate-asertions.md) |
| Validators | Category-compatible assessment, citation reconstruction and dependency failures | [Validation](apis/validate-asertions.md) |
| Source Router | Discovery/classification, eligible domains and reusable profiles/routes | [Router](apis/source-router.md) |
| Evidence Search | Document acquisition, provenance, chunks and citable contexts | [Evidence Search](apis/evidence-search.md) |
| Admin | Quotas, integration resolution and authorized runtime configuration | [Admin](apis/admin.md) |
| IPFS and News Chain | Optional content references and Ethereum workflow | [IPFS](apis/ipfs.md), [News Chain](apis/news-chain.md) |

The repository retains `asertions` in service paths. Shared models live in
`api/common/models/`; the GUI runtime is `web_classic/app/`.

## Lifecycle and Modes

1. Gateway derives actor, organization and permissions from verified identity.
2. News Handler accepts publication, reserves applicable quota and records an order.
3. Kafka requests generation or continues with supplied assertions. Valid
   candidates survive individual schema/taxonomy failures; empty or failed
   generation produces the corresponding error transition.
4. Active automatic validators are selected by `categoryId`. Each assignment
   freezes type, strategy and effective weight for new v3 orders.
5. Each validator returns an assessment or an execution error. RAG contexts
   and citations remain connected to their canonical retrieved material.
6. News Handler persists responses and updates assertion results and order
   state, including partial/error closure and the existing order deadline.

LIGHT stores operational data in MongoDB and uses Kafka without requiring
IPFS or Ethereum for results. Validator registration/configuration events
and the persisted catalog allow LIGHT recovery while News Chain is off.
BLOCKCHAIN adds document CIDs and contract references through the existing
services; it has separate activation gates and defaults to OFF.

The historical order-deadline design remains in
[the lifecycle design](designs/order-validation-deadline-design-2026-11-21.md).
A GUI polling timeout is not an order deadline. v0.0.14 does not add the
proposed universal individual-validator deadline.

## Evidence and Consensus

Memory uses model knowledge, delegated search retains unverified declared
links, and RAG retrieves contexts through Evidence Search. The three current
workers are RAG with external official-only, external official-first and
LOCAL routing strategies. Deterministic and human types are modeled but lack
automatic executors. Specialized corporate, public, scientific or expert
validators remain future extensions.

Canonical context identifiers and hashes establish the identity and integrity
of delivered excerpts. They do not prove source authority, semantic support
of a justification or completeness of the investigation. Source classification
and relevance ranking are separate from factual evaluation.

New orders use consensus-v3: positive finite configurable weights, defaults
1 for types/external RAG and 2 for LOCAL RAG, no reputation multiplier or
minimum decisive-coverage threshold. Completed TRUE/FALSE totals decide; ties
or no decisive votes yield UNKNOWN. Errors and pending responses do not vote.
Stored historical orders preserve v2 or legacy behavior without backfill.
[Validator algorithms and historical weights](validator-summary.md).

## Messaging, Recovery and Capacity

The shared `api/common/utils/kafka_delivery.py` implements at-least-once
processing with manual offsets, bounded retries, acknowledged publication and
commits of successful partition prefixes. A rebalance or crash can repeat
processing and inference. There is no SQLite inbox / outbox, no messaging PVC
and no exactly-once claim. Benchmark SQLite is an independent offline index.

LIGHT has five tasks and a proportional window of 30 uncommitted records per
worker. The manifests define three workers and one Source Router replica.
Router budgets are 90 s classification, 120 s total and 135 s client timeout.
Evidence Search has a 90 s per-call timeout and a 120 s validator request
budget shared by at most two attempts. These are dependency limits, not a
universal 180 s validation guarantee. Expanded resilience tests remain optional
for software release; quota and access gates retain their own required scope.

## Evaluation and Runtime Settings

The prod policy is exclusively **OFF/WARM**. Functional evidence and
justifications remain available with OFF. SUMMARY, FULL and COLD require
authorized development evaluation; FULL uses private shared artifact storage.
A run ID alone never enables capture. Kafka and MongoDB receive bounded
projections and artifact references rather than full diagnostic text.

[Viewer contract](../tests/benchmark-viewer-contract.md) ·
[Evaluation and offline analysis](../tests/evaluation.md) ·
[LLM defaults by environment](llm.md) ·
[Administrative override precedence](llm-runtime-configuration.md).

## Security and Deployment

Only `/gui/`, `/backend` and `/auth` use the existing perimeter. GUI OIDC
`TrustNewsWeb`, refresh/logout, server permissions, `trust-admin` versus
`trust-read-all`, organization isolation and LIGHT/BLOCKCHAIN capabilities
remain mandatory. The four owner's [Cloudflare BLOCK rules](../security/cloudflare-ux2-constraints.md)
are independent constraints; a frontend change must not require changing them.
No tokens, content or evidence belong in persistent browser storage.

Internal APIs, databases, Kafka, IPFS, Ethereum RPC and observability stay
private. Credentials and PKI stay outside versioned operational configuration.
Nginx serves only GUI runtime assets. See [OAuth/S03](../security/s03-api-integrations.md),
[Kafka TLS](../security/s07a-kafka-tls.md) and [the backlog gates](../backlog.md).

Use the [local runbook](../deploy/skaffold-local.md),
[Hetzner runbook](../deploy/skaffold-server.md) and
[common operations](../deploy/k8s-common.md). kind results do not prove Hetzner
acceptance. Hetzner is single-node preproduction. Candidate publication,
deployment, acceptance, Git tagging and commercial admission are separate
decisions under [the release procedure](../deploy/gitlab-github-release-workflow.md).

## Evolution and Limits

Versioned [designs](designs/) are proposals and dated decisions, not a catalog
of active behavior. The [release sheet](../releases/v0.0.14.md) distinguishes
implementation, recorded tests, experiments and pending operational acceptance.
[Issues](../issues.md) stay open where implementation lacks acceptance.
The [roadmap](../next_releases.md) starts at v0.0.15 and proposes evidence
quality and user research productivity measurements alongside verdict accuracy.
