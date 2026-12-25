---
name: assermetry-e2e-chain
description: "Trace, implement, or test the complete Assermetry order chain from publication through LIGHT or BLOCKCHAIN closure, including Kafka, evidence, validators, and E2E tests."
---

<a id="cadena-e2e-de-órdenes"></a>
# E2E Order Chain

Use `docs/architecture/kafka-messaging-and-use-cases.md` as the initial map and verify each hop in `api/news-handler/main.py`, `api/common/utils/kafka_contracts.py`, `api/common/models/async_models.py`, and the workers. Do not assume that a historical sequence in the document matches the current checkout.

<a id="recorrido-que-debe-quedar-trazable"></a>
## Path That Must Remain Traceable

1. Publication through Gateway → quota reservation → order and `order_id` in News Handler → Generate Assertions request/response.
2. LIGHT: canonical document, validator assignment, Kafka requests/responses, and evidence obtained through `validate-asertions` → Source Router → Evidence Search when the policy requires it. This does not require IPFS or a blockchain transaction.
3. BLOCKCHAIN: document in IPFS, registration through `news-chain`, assignments, validation, and integrity in IPFS/the contract. Check actual code events and requests before claiming how each worker is triggered.
4. In both modes, News Handler consolidates responses, votes, and states. Review duplicates, late responses, deadline closure, `VALIDATED_AUTOMATICALLY`, errors, and missing validators without inventing votes. HTTP 202 proves only initial acceptance.

For tests, start with the contracts and cases in `tests/api/`, then use `tests/frontend/e2e/run-regression.js --validate` to validate configuration; that option does not execute orders. Real E2E tests in `tests/frontend/e2e/README.md` and `scripts/security/run_s03_campaign.py` can consume quota, LLM calls, and infrastructure: use only an authorized campaign and budget, count failed or ambiguous writes too, and retain `order_id`, the log, and the cleanup plan. Distinguish local fixtures, kind, and Hetzner/K3s; verify terminal state and evidence for each hop before declaring PASS.

An E2E prompt must specify mode, environment, identity, budget, prerequisites, observables per hop, stopping condition, uncertainty handling, and exact cleanup.
