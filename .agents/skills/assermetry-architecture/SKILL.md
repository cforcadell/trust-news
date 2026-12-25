---
name: assermetry-architecture
description: "Analyze or design cross-cutting Assermetry changes involving services, data, security, LIGHT/BLOCKCHAIN modes, and deployment. Also use this skill to write architecture prompts grounded in the repository."
---

<a id="arquitectura-de-assermetry"></a>
# Assermetry Architecture

Work from the current checkout. Read `AGENTS.md` and check the branch, pending changes, and current documentation before attributing behavior to the system. `docs/README.md` provides orientation; `docs/architecture/TrustNews_detailed.md` and `docs/architecture/designs/` provide design context, but code and manifests determine what is implemented. Do not turn a historical proposal into an active capability.

<a id="recorrido"></a>
## Walkthrough

1. Trace the affected path from `api/gateway/main.py` through `api/news-handler/main.py`, the contracts in `api/common/models/`, Kafka, workers, and, where applicable, Source Router, Evidence Search, IPFS, and `news-chain`. Use `docs/architecture/kafka-messaging-and-use-cases.md` as an index and verify its claims against the code.
2. Identify the owner of each datum and transition: identity/authorization in Gateway and `api/common/security/`, orders and closure in News Handler, contracts in `api/common/models/`, consensus in `api/common/utils/scoring.py`, and deployment in `k8s/`. Distinguish LIGHT from BLOCKCHAIN and functional data from evaluation traces.
3. Before designing an API, function, or module, look for an equivalent implementation. Explain what is reused, which contract changes, how previous state migrates, and which consumers must change together. If a cross-cutting change is better, apply it consistently to equivalent functionality.
4. Separate local, kind, and Hetzner/K3s evidence. A unit test, document, or SHA does not prove deployed behavior. Consult `docs/version.md`, `docs/releases.md`, `docs/next_releases.md`, and `docs/backlog.md` when the design affects release scope.

An architecture prompt must specify the objective, complete path, invariants, starting files, LIGHT/BLOCKCHAIN cases, migration, acceptance criteria, and expected evidence. If the user asks for analysis first, provide the proposal and risks before editing. Do not include commit, push, or deployment instructions without explicit authorization.
