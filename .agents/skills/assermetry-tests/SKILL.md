---
name: assermetry-tests
description: "Select, prepare, run, and interpret Assermetry tests, or write testing prompts: local Python/Node regression, deployed HTTP and GUI E2E, security, Kafka TLS, LLM benchmarks, evaluation, and operational probes."
---

# Assermetry Test Execution Guide

Paths and commands are relative to the repository root. Read `AGENTS.md` first.
This guide supports test selection, execution, diagnosis, and prompt writing;
it does not authorize a live campaign. Commands containing variables require
values selected for the requested scope, rather than invented credentials,
model IDs, budgets, or resource names.

## 1. Select the evidence required

| Question | Existing engine / suite | Prerequisites and effects |
| --- | --- | --- |
| Does backend behavior satisfy its contract? | `tests/api/test_*.py`, local selection below | Python dependencies; mocked external boundaries |
| Do connected Python components agree? | ASGI/repository/orchestration tests in `tests/api` | Same process; no proof of deployed services |
| Do GUI presentation and navigation rules hold? | `tests/frontend/unit/*.test.js` | Node; no browser, OIDC, or live backend |
| Do provisioning and campaign controls behave correctly? | `tests/security/test_*.py` | Mocked operational dependencies; no live identities created |
| Do evaluation and benchmark engines behave correctly? | `tests/evaluation`, `tests/llm-benchmark/test_*.py` | Mocked providers; viewer tests can open loopback sockets |
| Does a deployed service respond correctly? | Six external API files in section 4 | Deployed dependencies; may reset quotas or perform writes |
| Does a user journey work through the GUI? | `tests/frontend/e2e/run-regression.js` | Chrome, OIDC users, live backend; publishes orders |
| Does an existing session/order display correctly? | `ui-smoke-test.js` login/session/inspection modes | Live browser/authentication; no new order in those modes |
| Does Kafka enforce encrypted transport? | `tests/e2e/kafka_tls_transport.py` | Client pod, CA, broker; temporary topic and consumer group |
| Which extraction prompt/model works better? | `generate_assertions_isolated.py`, `generation_option_f.py` | Direct provider calls; explicit call and cost budgets |
| Which complete deployed configuration works better? | `llm-benchmark.py` | Exclusive development environment; config changes and LIGHT orders |
| Where does verification fail? | `evaluation.pipeline`, `evaluation.llm_benchmark` | Offline import/analysis or paid/live execution, depending on flags |
| Does the Solidity code compile? | Hardhat compile | Installed locked dependencies and compiler availability |
| Do Loki events survive a restart? | `tests/operations/verify-loki-persistence.sh` | Kubernetes/origin access; deliberate Loki restart |

`docs/tests/tests.md` is the general catalog. Use `docs/tests/evaluation.md`,
`docs/tests/llm-benchmark.md`, and `tests/frontend/e2e/README.md` for detailed
procedures. Dated experiment reports in `docs/tests/` describe historical
observations, not the current configuration or acceptance status.

## 2. Prepare once and keep execution bounded

1. Inspect `git status --short`, the affected code, equivalent tests, and the
   selected runner. Prefer `rg` and focused file reads; do not inventory generated
   responses or private artifact contents without a diagnostic reason.
2. Record whether the target is mocked, local processes, kind, or Hetzner/K3s.
   Before cluster actions, confirm the intended context/namespace and reachable
   endpoints without printing kubeconfig, Secrets, private keys, or credentials.
3. Use `.venv/bin/python` when its dependencies are available. The clean baseline
   script creates and removes a pinned disposable environment; it needs venv,
   package access/cache, and Node. Do not silently change dependency versions to
   make collection pass.
4. For live tests, establish identity/organization, mode, authorized order and
   provider-call limits, monetary budget, timeout, stopping rule, and exact
   cleanup/restoration. Count failed and ambiguous writes and paid preflights,
   retries, and repairs. A monetary estimate is not a provider billing ceiling.
5. Reuse session authorization. A documentation task alone authorizes neither a
   real test campaign nor deployment. Never commit or push without authorization.

Inputs belong under `tests/data/<type>/resources`; generated evidence belongs
under the corresponding `artifacts` directory, with a new run/campaign ID.
Check ignore rules before writing sensitive output. Keep credentials out of
commands, reports, fixtures, and version control. Preserve completed evidence
when a campaign stops; do not overwrite a previous campaign to retry it.

## 3. Local tests: backend, frontend, security, and test engines

The canonical clean local regression is:

```bash
tests/run-local-regression.sh
```

It installs `tests/api/requirements.txt`, runs `pip check`, runs the local API
selection, checks `app.js` and `i18n.js` syntax, and runs Node unit tests. It does
**not** run `tests/security`, `tests/evaluation`, benchmark-engine tests, live
HTTP/GUI integrations, or operational probes.

For a focused check in an existing environment, run the relevant file or pytest
node ID. For example:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=api:tests:. .venv/bin/python -m pytest -q \
  tests/api/test_order_validation_deadline.py
node --test tests/frontend/unit/*.test.js
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=api:tests:. .venv/bin/python -m pytest -q \
  tests/security
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=api:tests:. .venv/bin/python -m pytest -q \
  tests/evaluation tests/llm-benchmark/test_llm_benchmark.py \
  tests/llm-benchmark/test_generate_assertions_isolated.py \
  tests/llm-benchmark/test_generation_option_f.py
```

`api` exposes `common`, `tests` exposes `evaluation`, and `.` supports imports
from `scripts`. A loopback socket permission failure in viewer-server tests is
an execution-environment limitation; investigate before calling it a regression.

To run the local API selection without rebuilding the environment:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=api:tests:. .venv/bin/python -m pytest tests/api -q \
  --ignore=tests/api/test_extraer_integration.py \
  --ignore=tests/api/test_ipfs_integration.py \
  --ignore=tests/api/test_news-chain_integration.py \
  --ignore=tests/api/test_validator_api.py \
  --ignore=tests/api/test_news-handler.py \
  --ignore=tests/api/test_quotas.py
```

Do not use bare `pytest tests` or rely on `-m 'not integration'` for isolation:
`test_news-handler.py` and `test_quotas.py` make live calls without that marker.
Recheck exclusions when new network tests are introduced.

Choose existing tests by behavior:

| Behavior | Starting points in `tests/api/` |
| --- | --- |
| Extraction and LLM contracts | `test_generate_assertions_units.py`, `test_common_llm.py`, `test_llm_json.py`, `test_llm_runtime_configuration.py` |
| Models, documents, mode, deadlines | `test_protocol_v2_models.py`, `test_validation_mode_models.py`, `test_news_handler_document_shape.py`, `test_order_validation_deadline.py` |
| Routing, search, caching | `test_source_router.py`, `test_evidence_search_units.py`, `test_common_search*.py`, `test_validator_source_orchestration.py`, `test_validator_cache_safety.py` |
| Evidence and consensus | `test_evidence_grounding.py`, `test_evidence_urls.py`, `test_validation_scoring.py`, `test_validator_types_and_scores.py` |
| Authentication, isolation, transport | `test_gateway_jwt_claims.py`, `test_gateway_security.py`, `test_s03_security.py`, `test_s03_integrations.py`, `test_validator_validation_isolation.py`, `test_public_fetch.py`, `test_s07a_kafka_tls.py` |
| Evaluation capture and prod gates | `test_evaluation_policy.py`, `test_prod_evaluation_gate.py`, `test_document_store.py` |
| Static consistency and logging | `test_category_catalog_sync.py`, `test_single_line_logging.py` |

ASGI transports, fake repositories, and mocked providers exercise connected
code, not real DNS, Kafka, MongoDB, OIDC login, search results, or provider models.
Frontend units similarly do not establish browser acceptance.

When extending coverage, adapt the nearest fixture/parametrized test and shared
engine. Assert observable behavior and errors; avoid a new case-specific runner,
duplicated production logic, or tests that only match implementation wording.

## 4. Deployed HTTP integration and backend order flow

Read the selected file and `tests/api/conftest.py` before running it: historical
defaults can target internal ports and older contracts. Confirm endpoints,
authentication, synthetic client ownership, quota changes, and cleanup. Internal
service tests do not prove the public Gateway or Cloudflare perimeter works.

| File under `tests/api/` | Live dependencies and interpretation |
| --- | --- |
| `test_extraer_integration.py` | Keycloak, Admin, generation; creates/resets client quota and calls `/extraer` |
| `test_quotas.py` | Keycloak, Admin, Gateway; resets/exhausts quotas and attempts publication |
| `test_ipfs_integration.py` | IPFS API and IPFS; uploads then retrieves shared CID |
| `test_news-chain_integration.py` | news-chain/Ethereum; publication and queries; some checks accept HTTP 500 and therefore provide weak health evidence |
| `test_validator_api.py` | Validator API and applicable LLM/chain dependencies; verification and registration |
| `test_news-handler.py` | Full deployed backend; creates/resets quota, publishes, polls `VALIDATED`; omitted mode defaults to BLOCKCHAIN in the current contract |

Run only the authorized file, for example:

```bash
PYTHONPATH=api:tests:. .venv/bin/python -m pytest -q tests/api/test_ipfs_integration.py
```

Files with shared order/CID/client state must run as complete files in their
defined sequence, without parallel test distribution. In particular,
`test_news-handler.py` is not a LIGHT substitute: it needs the chain/IPFS gate
and has a short polling timeout. A test failure may still leave a real order or
quota mutation. Record it before considering a retry.

## 5. Browser GUI regression, login, and session probes

Read `tests/frontend/e2e/README.md`, `run-regression.js`, and the selected case.
Requirements: Node 22+, Chrome, the deployed GUI/Gateway/Keycloak, synthetic
users in the selected organizations, quotas, and eligible validators.

Validate the versioned definitions without Chrome, credentials, or orders:

```bash
node tests/frontend/e2e/run-regression.js --validate
```

For an authorized LIGHT campaign with the README credentials already configured:

```bash
ASSERMETRY_CASES=tests/data/frontend-e2e/resources/cases/light.json \
ASSERMETRY_STOP_ON_FAILURE=true \
  node tests/frontend/e2e/run-regression.js
```

Without `ASSERMETRY_CASES`, this runner selects **LIGHT and BLOCKCHAIN**. Activate
the latter only within its authorized scope. Do not inherit a historical release
gate from `docs/tests/tests.md` as the current release decision.

The orchestrator uses isolated Chrome profiles, runs cases sequentially, and
checks login, publication, terminal states, assertion/validation structure,
mode-specific metadata/tabs, HTTP/console failures, and desktop/mobile captures.
Review `manifest.json`, `summary.json`, case `report.json`, screenshots, and
`createdResources` in `tests/data/frontend-e2e/artifacts/<run-id>/`.

For the individual runner, use `ASSERMETRY_USERNAME` and `ASSERMETRY_PASSWORD`
as documented; it does not use the orchestrator's per-organization variable
names. These modes avoid creating another order:

```bash
ASSERMETRY_LOGIN_ONLY=true ASSERMETRY_INSPECT_ORDER_ID="$ORDER_ID" \
  node tests/frontend/e2e/ui-smoke-test.js
ASSERMETRY_LOGIN_ONLY=true ASSERMETRY_SESSION_PROBE=true \
  node tests/frontend/e2e/ui-smoke-test.js
```

The session probe checks refresh, authenticated listing, and logout. A plain
individual smoke without login-only flags can publish; without a versioned case
it uses an untracked `docs/fake_news/news.txt` that may be absent.

For reproducible state, configure the existing setup/cleanup hooks and
`ASSERMETRY_REQUIRE_MANAGED_STATE=true`. Hooks must target only the campaign's
synthetic identities/resources and preserve evidence. A PASS with
`managedState: false` is functional evidence without reproducible setup/cleanup.
The runner does not delete orders itself or reverse IPFS/chain effects.

Preserve `/gui/`, `/backend`, `/auth`, OIDC refresh/logout, server permissions,
organization isolation, ES/EN, and LIGHT/BLOCKCHAIN behavior. Keep the four
Cloudflare BLOCK rules unchanged and keep test/skill files outside the GUI
artifact. Consult [assermetry-frontend](../assermetry-frontend/SKILL.md) for
design, navigation, rendering and distribution invariants, and
[assermetry-auth](../assermetry-auth/SKILL.md) for both identity flows.

## 6. Shared evaluation: quality and root-cause diagnosis

Read `docs/tests/evaluation.md` and `tests/evaluation/core/cli.py`. Reuse
`tests/evaluation/core` for datasets, execution, matching, artifacts, and LIGHT
publishing; do not introduce a competing evaluator.

Start with a no-call dataset check:

```bash
PYTHONPATH=tests:api .venv/bin/python -m evaluation.pipeline \
  --dataset tests/data/benchmark/resources/cases/official-gold-v0 --validate-only
```

| Mode / operation | What executes | What it establishes |
| --- | --- | --- |
| `full --model provider:model` | Live Router, Retrieval, selected validator | Direct pipeline behavior; extraction can be unevaluated |
| `gold-domains --model provider:model` | Injected annotated domains, live Retrieval and validator | Controlled routing counterfactual |
| `gold-evidence --model provider:model` | Frozen reviewed evidence, paid validator | Model comparison with identical evidence; no Router/Search calls |
| `replay --replay-artifact PATH --model provider:model` | Integrity-checked frozen input, paid validator | Validator rerun; **not offline** |
| `full --publish` | Authenticated LIGHT order with deployed validators | Actual pipeline, quota, terminal order and recorded diagnostics |
| `full --order PATH` | Saved order import | Offline diagnosis of recorded data |
| `--analyze CAMPAIGN_DIR` | Saved campaign analysis | Offline per-validation observations and causes |

For live runs, select models, repetitions, annotations, and timeout within the
authorized budget. `--counterfactuals` adds executions to direct `full` mode;
it cannot be combined with `--publish` or `--order`. `--publish` cannot select
direct models. Consult the current CLI for cache flags: it currently accepts
WARM/COLD with publication, while some older documentation says to omit cache.

WARM uses normal caches; COLD requires `EVALUATION_ALLOW_COLD=true` in Router
and Evidence Search; FROZEN applies to gold evidence/replay. Do not label the
historical `--clear-evidence-cache` option as fully COLD.

Offline import, analysis, and viewing:

```bash
PYTHONPATH=tests:api .venv/bin/python -m evaluation.pipeline \
  --dataset "$DATASET_PATH" --mode full --order "$ORDER_JSON" --output "$NEW_CAMPAIGN_DIR"
PYTHONPATH=tests:api .venv/bin/python -m evaluation.pipeline --analyze "$CAMPAIGN_DIR"
PYTHONPATH=tests:api .venv/bin/python -m evaluation.viewer.server \
  --artifacts-root tests/data/evaluation/artifacts --host 127.0.0.1 --port 8765
```

Use a new campaign/output directory. Repeated analysis needs another new
`--output` directory. Serving on loopback avoids exposing private evaluation
data. Check `docs/tests/benchmark-viewer-contract.md` and
`docs/tests/kind-evaluation-stabilization-2026-12-22.md` before enabling capture:
prod remains OFF/WARM; SUMMARY/FULL/COLD are development capabilities with
separate storage and retention requirements.

Inspect manifests, run JSON, orders, reports, and recorded boundary hashes.
Technical failures return 1, but a completed run with wrong verdicts can return
0: quality acceptance must inspect the report. Synthetic arithmetic datasets
and lexical/citation matching do not certify factual correctness or semantic
support. Preserve `NOT_EVALUATED` and `OBSERVATION_ONLY`; report evaluated and
excluded denominators. Do not invent missing capture or infer causes from a
single incorrect verdict.

## 7. LLM benchmarks and prompt experiments

### Complete configuration profiles

Read `docs/tests/llm-benchmark.md`. This engine temporarily changes effective
OpenRouter configuration, publishes LIGHT orders, and restores initial values.
Use an exclusive development environment, existing authenticated admin/service
credentials, a reviewed profile/plan, and an authorized budget.

No-call validation:

```bash
.venv/bin/python tests/llm-benchmark/llm-benchmark.py validate-profiles
```

`generate-profiles --max-news-cost-usd VALUE` reads live configuration and prices
without publishing. For authorized execution:

```bash
.venv/bin/python tests/llm-benchmark/llm-benchmark.py run \
  --profile-plan "$PLAN_PATH" --repetitions "$REPETITIONS" \
  --require-costs --stop-on-failure
```

The plan supplies the cost cap; `--profile-plan` and `--profile` are mutually
exclusive. Preserve `restore.json`, configuration snapshots, per-run orders,
cost/quality results, and SQLite history under `tests/data/benchmark/artifacts`.
Verify restoration even after interruption; a local lock is not a cluster-wide
lock. Analyze existing history with `list-runs` and `compare`, not another paid
batch. The default historical case is not the active official-gold suite.

### Isolated extraction and configurable experiments

`tests/llm-benchmark/generate_assertions_isolated.py` imports the production
prompt/schema and calls OpenRouter directly, without exercising Assermetry
services or order quotas. It still makes billable calls.

1. Inspect `--help`, choose the dataset/matrix, and run `plan`. A supplied
   `--catalog PATH` makes catalog loading local; otherwise planning fetches the
   public model catalog. Preserve the catalog to keep the plan hash reproducible.
2. Review call count, compatibility, cost estimates, prompt/schema hashes, and
   repetitions. Use the same options/catalog for `run --approve-plan HASH`.
3. Supply explicit `--max-cost-usd` and `--max-provider-calls` from the authorized
   budget. `--preflight-only` is paid; preflights, repairs, and retries count.
   Use `--max-new-executions` / `--max-new-preflights` for bounded continuation.
4. Read provider-call accounting and failed-run artifacts as well as successful
   quality results. Resume only a compatible campaign with its existing ledger.

For configurable extraction/classification variants, inspect
`tests/llm-benchmark/generation_option_f.py` and `config/`. It supports
`--dry-run`, bounded `--max-calls`, `--max-cost-usd`, `--resume`, and
`--report-only`. Dry runs are separate from live resumptions. Reuse the engine
and configuration rather than copying a runner for each prompt variant.

`generate_assertions_compact_probe.py` and the dated prompt-history/AB/strategy
reports preserve narrower historical experiments. Inspect their fixed variants
and fixtures before use; they do not prove current production quality. Compare
quality, contract validity, coverage, errors/repairs, latency, tokens, and cost
on the same reviewed inputs and configurations. Do not select a winner on speed
alone or extrapolate a single fixture to production reliability.

## 8. Security and Kafka transport campaigns

Local security suites are covered in section 3. For live S03 identity, quota,
organization isolation, or perimeter checks, inspect
`scripts/security/run_s03_campaign.py` and the applicable plan under
`docs/security/` before selecting phases. Reuse the existing campaign,
provisioning, inspection, budget, and exact-cleanup engines. Consult
[assermetry-auth](../assermetry-auth/SKILL.md) for the chosen identity flow.

Record synthetic identities and owners, phase, positive/negative controls,
order budget, cost scope, IDs, and cleanup verification. Distinguish real
human OIDC from OAuth `client_credentials`, simulated JWT claims, and internal
service access. Local isolation tests do not establish a deployed perimeter.
Review-only or prepare-only instructions do not authorize the execute phase.

For Kafka, read `docs/security/s07a-kafka-tls.md` when available and inspect
`tests/e2e/kafka_tls_transport.py`. Run it in an authorized client pod with
`kafka-python`, a readable mounted CA, correct broker DNS, and topic permissions:

```bash
KAFKA_BROKER="$BROKER" KAFKA_CA_FILE="$CA_FILE" \
  python tests/e2e/kafka_tls_transport.py
```

This command assumes the script is present in that client's filesystem; do not
run it on the workstation against the default cluster DNS accidentally. The
script creates a UUID topic, produces and consumes via hostname-verified SSL,
checks that PLAINTEXT cannot connect, and attempts topic deletion in `finally`.
Require `tls_produce_consume=PASS`, `plaintext_rejected=PASS`, and deletion
evidence. If interrupted or cleanup fails, verify the recorded topic separately;
do not claim a clean cluster. This is transport evidence, not application E2E
or mutual-TLS identity acceptance.

## 9. Smart contracts, Loki, and historical statistics

From `smart-contracts`, with dependencies already installed:

```bash
npx --no-install hardhat compile
```

Compilation does not prove contract behavior. `tests/contracts/mocha/Token.js`
is a stale scaffold referencing a missing Token contract; `npm test` is a
placeholder. `tests/contracts/manual/testTrustNews.js` deploys and exercises
TrustNews with transactions and log output. Inspect its compatibility and use
an explicitly selected disposable network if requested; it is not an asserted
TrustNews regression suite or permission to write to a persistent chain.

For authorized Loki persistence maintenance, inspect the script's gates,
context, namespace, PVC, origin access, and required tools before:

```bash
tests/operations/verify-loki-persistence.sh --execute --probe-id "$PROBE_ID"
```

Use a unique valid probe ID. The script generates an origin request, verifies
ingestion, restarts Loki, and checks the same event remains. It expects a Bound
5Gi `local-path` PVC mounted at `/loki`; the gate does not identify a safe cluster
by itself. Retain before/after evidence and restart outcome. Do not include this
probe in ordinary regression or remove its explicit execution gate.

`docs/tests/stats.md` describes `api/stats` collectors with historical URLs,
identity, events, and date contracts. They are not current acceptance tests;
do not reactivate them against a deployment without adapting the shared
contract. Historical JSON/CSV are observations, not current test results.

## 10. Write an actionable test prompt and report

Use this template, filling only the fields needed for the selected level:

```text
Objective and behavior/contract to verify:
Affected files and nearest existing tests/engine:
Scope: review / local execution / live campaign; explicit exclusions:
Environment, SHA/dirty state, target endpoints/context/namespace:
Actor, organization, authentication flow, LIGHT/BLOCKCHAIN mode:
Dataset/cases, expected assertions, oracle and known evaluation gaps:
Prerequisites and setup; exact existing command with selected options:
Authorized orders, provider calls, cost scope, repetitions, timeout, stop rule:
Evidence to retain and acceptance criteria per stage:
Exact resource cleanup/configuration restoration and verification:
Required report: counts with denominators, failures, exclusions, uncertainty:
```

For ordinary code changes, start with the focused local tests and broaden only
for affected contracts or unresolved failures. Run live HTTP, GUI, or operational
checks only when their evidence is required and execution is authorized.

Report command/suite, environment, SHA/dirty state, pass/fail/skip counts,
meaningful denominators, artifact paths, real side effects, restoration/cleanup,
and remaining acceptance. Deduplicate incidents by order/run; distinguish
technical failures, functional misses, factual errors, and unavailable evidence.
HTTP 202 is acceptance, not completion; a terminal order is operational closure,
not proof that its verdict is correct. Keep local, kind, and Hetzner/K3s evidence
separate, and never turn a documentation review into a release GO claim.
