<a id="estabilización-e2e-fullcold-en-kind--22122026"></a>
# E2E FULL / COLD stabilization in KIND - 22/12/2026

<a id="estado-de-la-aceptación"></a>
## Status of acceptance

**GO - Superada.** Four computed attempts of up to five, of which three created orders and consumed coupia. The three orders created ended `VALIDATED`. The fourth attempt is the integral acceptance of the runner, FULL / COLD and viewer. No separate campaign orders of 20 documents have been published.

<a id="repositorio-y-entorno"></a>
## Repository and environment

- Rama `feature/assermetry-ux-v2`, commit `774f672f64144bdc1a2b46b0d8eca44db8dbfa87`. Working tree initially clean. The `git diff --stat postTFM...HEAD` comparison covers 149 files, 10.294 insertions and 2.816 deletion. The last commit includes Kafka delivery at least once, validator concurrence, S03 authentication and v3 consensus. Working tree end with local stabilization changes and this report, without commit or push. Partial generation, classification, errors, closure, runner and viewer were reviewed from their existing contracts.
- Exclusive context `kind-trust-news`, three nodes Ready Kubernetes 1.29.2. Traefik and Keycloak respond in `https://localhost:7443`, route OIDC `/auth`, API `/backend`. `apis-frontend` profile updated by Skaffold. `BLOCKCHAIN_ENABLED=false`, News Chain to zero replicas. PVC `evaluation-artifacts` Bound 5 Gi, preserved. S03 and S07a preserved by existing overlay. In the end, `scripts/check_configured_secrets.sh --phase infra` and `--phase apis` passed S03 (1 and 9 services respectively), presence of Secrets and CA Kafka, PKCS12, validity, SAN and chain verification. All the deploys of the local profile were Ready after the resumption of Skaffold, with the PVC retaining the original UID.
- Authentication by OAuth `tnapi-e2e-evaluation-kind` client, `e2e-evaluation-kind` integration, `76aa5651-f1a2-4516-b2f4-4a43c2727ec3` organization. High verified with the `provision_s03_organization` and `provision_s03_integration` fogs, `orders:create`, `orders:read`, `orders:list` actions, 25 `news_generation` and 0 `blockchain_validation` organizational and integration limits. 22/12/2027 expiration. The LIGHT charge is a generation by accepted publication, without block chain units. Identity is specifically authorized to capture. Private record ignored by Git `secrets/clients/api-e2e-evaluation-kind.json`, 0600 mode. No human role has been assigned administrator.
- The initial deployment was ready. The image hashes were verified with a Skaffold reconstruction. The restart of the services caused a transitory HTTP 502 in the preflight and restart during the initial probes. After stabilizing all the pods, `/capabilities` returned FULL, LIGHT and `/orders/list` returned zero orders of integration.

<a id="intento-1-contabilizado"></a>
## 1 attempt (recorded)

- `gold-v0-es-population-final-true-v1` case, `--validate-only` confirmed a document and an assertion. The GOLD case is atomic and requires official figures, date, geographical contextualization and INE sources. The available 11 GOLD are atomic cases.
- publication of the 22/12/2026, HTTP 500 after ACK of Kafka and correct booking / consumption of the quotas. Identity confirmed that the `d258efcb-836f-4e15-b7dd-6e3d71e88e6b` order existed. His authorized snapshot was recovered when he reached `VALIDATED` with an assertion and three completed validations and unanimous TRUE consensus, 1/1/2 weights and 1.0 decisive coverage. The effective model of the three validators was `qwen/qwen3-30b-a3b-instruct-2507`, provide OpenRouter, `EXT_ONLY_OFFICIAL`, `EXT_OFFICIAL_FIRST` and `LOCAL` strategies; effective configurations are maintained. `openai/gpt-oss-120b` generation using OpenRouter, 5.317 entry tokens, 338 output, an attempt; DEMOGRAPHY / STATISTICAL_DATA classification and ES jurisdiction. Router uses Exa and OpenRouter (`google/gemini-2.5-flash-lite` according to ConfigMap), Evidence Search uses Exa.
- Original `tests/data/evaluation/artifacts/kind-stabilization-20261222-attempt-01/` artifacts; recovered snapshot `recovered-order.json` inside that folder. Independent offline import `tests/data/evaluation/artifacts/kind-stabilization-20261222-attempt-01-recovered/`.
- The publication failed to serialize a native UUID of the MongoDB evaluation policy during `log_event`, after ACK. In addition, the generator lacked PVC FULL, the authorized hydration did not recover the generation device, and the subsequent projection of `validator_input` replaced the references of already registered search artifacts; the validators retained citations and verdicts but the consultation and chunks were lost from the snapshot. The figure with narrow space not separable produced a false numerical conflict of the evaluator even though it was equivalent to the GOLD with points of thousands.

<a id="intentos-2-3-y-4"></a>
## 2, 3 and 4 attempts

| I try. | Publication and follow-up results | Orden | Recovered State |
|---|---|---|---|
| 2 | HTTP 502 `Server disconnected`; own consultation confirmed that no other order was created. Conservatively counted. | No ID | No order |
| 3 | accepted publication, polling / export initial HTTP 502 during a new roll-out initiated by a pre-existing `skaffold dev -p apis-frontend`. | `eb1e8273-7a37-4755-a345-0a4623f7da33` | `VALIDATED`, three completed validations and TRUE consensus |
| 4 | accepted publication, terminal tracking, export FULL and run `COMPLETED`, code 0. | `fc27684d-ee65-4165-ad02-2d0adb5ec4bc` | `VALIDATED`, three completed validations |

- 2: `tests/data/evaluation/artifacts/kind-stabilization-20261222-attempt-02/`, Manifest `COMPLETED_WITH_ERRORS`. After waiting for readiness, the `/orders/list` query confirmed only the order of the 1 attempt.
- 3: `tests/data/evaluation/artifacts/kind-stabilization-20261222-attempt-03/`, `COMPLETED_WITH_ERRORS` manifest, recovered snapshots `recovered-order.json` and `recovered-terminal-order.json`. Independent offline import `tests/data/evaluation/artifacts/kind-stabilization-20261222-attempt-03-recovered/`. Skaffold's rollout interrupted the follow-up and postponed Kafka consumption approximately 116 seconds. The three responses were recovered by consumers after the deployment. FULL `COMPLETE/AVAILABLE` generation; present supply and recovery traces, 656, 656 and 652 chunks of the three validators respectively, two validator recovery references.
- 4: `tests/data/evaluation/artifacts/kind-stabilization-20261222-attempt-04/`, snapshot `815a8d4c-23fe-49b1-b43a-1fdeee5bb8c0-order.json`, viewer `815a8d4c-23fe-49b1-b43a-1fdeee5bb8c0-viewer.json`. The runner produced three results, zero errors and `COMPLETED` final. 18:49:51.845 UTC creation and 18:50:24.408 UTC closure (32,56 s). The state-by-state tracking works with the exclusive identity: `last_event=unavailable:ApiError` is the expected 403 denial of the optional endpoint `events:read`, outside the minimum chosen permits. The approved FULL snapshot contains the necessary comments. The initial retry GET also retried that 403 due to the legacy of HTTPError; the filter was adjusted to only retry HTTP 502/503/504 and network errors, and was verified with tests. E2E was not repeated after success.
- During the fourth order, Skaffold (PID 2051881 at that time) surveillance was reversibly paused with SIGSTOP, without deleting resources. It resumed with SIGCONT after the orders were completed. To avoid rollouts during the manual campaign, ensure that surveillance is temporarily inactive and that all deployments are Ready before launching the runner. Do not modify code or configuration until you are finished.

<a id="evidencia-de-aceptación-del-intento-4"></a>
## evidence of acceptance of the 4 attempt

- `evaluation-context-v1`, FULL / COLD and `run_id` policy equal to order_id. Population assertion correctly generated and classified `DEMOGRAPHY`, `STATISTICAL_DATA`, context ES and date 2025-01-01. OpenRouter `openai/gpt-oss-120b` generation; an attempt without repair. The three validators retain their effective OpenRouter `qwen/qwen3-30b-a3b-instruct-2507` model, 22/14/15 configuration versions according to EXT_ONLY_OFFICIAL / EXT_OFFICIAL_FIRST / LOCAL strategies; active model and policy configurations were not modified. Router uses Exa and the OpenRouter `google/gemini-2.5-flash-lite` classifier.
- Consensus persisted `consensus-v3`, `TRUE`, `ALL_DECISIVE_AGREE_TRUE`, gross weight 4, decisive coverage 1.0, three decisive votes and zero errors. The 1, 1, 2 weights of the EXT_ONLY_OFFICIAL, EXT_OFFICIAL_FIRST and LOCAL strategies appear in the detail of the Viewer and are not recalculated with historical weights. No decisive coverage appeared.
- All eight `COMPLETE/AVAILABLE` capture manifests; eleven unique 7.471.253 bytes references. Each reference was read in the Handler pod News using `load_artifact`, which verified order scope, size and real SHA256. Result `artifact_hash_and_size_verification=PASS count=11`.
- PVC UID `99f9ad17-4b1d-4365-9bc8-ce4426e9ffab` continuous, Bound 5 Gi, all seven types of writer / reader tested `uid=1000`, `cold=true`, `storage=rw`. evidence and preserved artifacts. The free space observed after the built was approximately 4,5 Gi in the shared filesystem (high use, 96%); the order budget is 128 MiB, 20 orders have a theoretical ceiling of 2,5 GiB. The capture of control used 7,13 MiB of unique references, and the linear extrapolation of 40 assertions is of the order of 285 MiB plus metadata / non-referenced artifacts. Check disk and PVC before and during the batch; do not clean cache or global data.
- real evidence obtained from the INE: 2 URLs by validator, 42/40/559 chunks captured, 4 selected for each validator, queries and accessible discards. Router is only run in LOCAL, `SKIPPED` for external strategies. Handoff and PASS citations for all three. In the generation there is a notice of `CONTEXT_ENTITIES_MISSING`'s benchmark because Spain is listed as location rather than entity; the geographical context is correct. The offline analyzer indicates `LOW_LEXICAL_COVERAGE` in recovery, a partial lexic metric, despite verdicts and citations PASS. No relevant technical incidents.
- `order-diagnostic-v1` contract validated with `validate_order_diagnostic`. `127.0.0.1:8765` real server: HTML, JavaScript, campaign index, order index, diagnosis and the three results devices and gross snapshot accessible by HTTP. In addition, the import rates of 1 and 3 attempts were checked. `node --check` of the PASS interface. Ofline analyzer executed, `analysis/analysis.json` and `analysis/analysis.md` available within the fourth attempt folder. Windows graphic session was not verified from this VM; the SSH operating tunnel is offered for the operator. `NOT_RECORDED` indicates lack of observation, `NOT_EVALUATED` absence of judgement of Benchmark, `SKIPPED` stage legitimately omitted, `ERROR` technical failure and `UNKNOWN` functional abstention. In the accepted case the stages executed have complete capture, external router omitted and three TRUE votes.
- Quota read with `inspect_s03`: active organization and integration, enabled Keycloak client, consumed `news_generation` 3, reserved 0, available 22 from 25; `blockchain_validation` 0/0. Enough for the next 20 publications. Credentials remain closed.
- Effective code verified with SHA256 in the containers: `api/common/utils/evaluation_projection.py` `9be42baafa5a8bd4e33afc9c7dbb5ae2bc5c462e2e68d56f04c1d53b01218901` matches in generator, News Handler, Router, Evidence Search and the three workers. `api/news-handler/main.py` `4efe126f1899b3c7e035669c1c37bf6d1cc229e5e455a21bd09199684d302551` matches News Handler. The concurrent Skaffold profile reclaimed images by detecting shared changes; corrections and effective UID were corroborated in the containers used by the accepted order.

<a id="consumo-y-estimación-de-la-campaña"></a>
## Consumption and marketing estimate

The fourth order recorded 82.330 tokens input, 1.913 output, five LLM calls available (one generation, three validators, a router classification), four calls from Evidence Search and one from Router discovery. Time backend 32,56 s. Historical `tests/evaluation/rates/local-2026-10-25.json` file prices: known cost of 0,02735747 USD, including 0,02000000 USD search and 0,00735747 USD LLM validation and classification. The `openai/gpt-oss-120b` rate is missing, so the total Viewer is unknown (`RATE_MISSING`).

- If the 20 orders were similar to the atomic case: approximately 1,65 million tokens input, 38.260 output, 100 search / discovery calls and 0,547 USD cost known, plus the 20 generations without fee.
- For the 40 stated annotated and assuming the consumption of validation by assertion of control, with 20 similar generations: about 3,19 million tokens input, 62.980 output, 200 search / discovery calls and 1,094 USD cost known, plus generation cost. The estimate is not a quotas or a maximum. The actual number generated, evidence size, classification, latency, repairs, redeals and rates may vary. The three attempts created consumed one generation each; the functional accounting of the quota does not measure tokens or search calls.

<a id="correcciones"></a>
## Corrections

- `tests/llm-benchmark/llm-benchmark.py` adds `Idempotency-Key` on request of publication to shared HTTP client and stranded parts of GET readings against transient errors. He's not retrying POST or 403. `tests/evaluation/core/order_execution.py` records the order_id as soon as it is received and validated level and confirmed cache.
- `k8s/s03/runtime/overlays/local/kustomization.yaml` enables COLD and FULL authorisation for accurate integration. `k8s/apis/generate-asertions/overlays/local/` rides the same PVC RWO, with the NodeSelector, fsGroup and UID 1000 of the other writers.
- `api/news-handler/main.py` serializes the event models in JSON mode to avoid native UUID in BSON and recovers the generation observations in the authorized export.
- `api/common/utils/evaluation_projection.py` preserves the above references by adding new observations, by deduplicating artifact_id and reflecting any hydration failure.
- `tests/evaluation/core/common_metrics.py` recognizes thousands of Unicode separators when comparing anchors and figures.
- Updated or added tests in `tests/evaluation/test_reporting.py`, `test_core.py`, `test_costs.py` and `tests/api/test_validator_source_orchestration.py`, `test_source_router.py`, `test_evidence_search_units.py`, `test_evaluation_policy.py`, `test_news_handler_document_shape.py`. The original annotations are maintained.
- Last suite before actual revalidation: **432 passed**, 3 deprecation warnings. The view's HTTP test needs socket loopback and was run along with the complete set of contracts. In previous phases, the FULL explicit, Kafka `getmany`, publication and cost-policy were corrected obsolete fixtures. The first sandbox test attempts were blocked by local sockets / threads and were interrupted before the final execution. After the retry GET correction, `tests/evaluation/test_reporting.py tests/llm-benchmark/test_llm_benchmark.py`: 40 passed was also executed.

<a id="selección-independiente-de-veinte-documentos"></a>
## Independent selection of 20 documents

The GOLD directory contains 11 documents. To reach 20 without editing ground truth, the six historical cases with verdict, two v1 compatibility resources and the v2 synthetic with UNKNOWN are added. The two compatibility resources share texts with their v2 versions and represent compatibility controls, so the unique news diversity is less than twenty. The long historical case is an exclusive generation fixture without verdicts and is excluded. `--validate-only` verified **20 datasets / 40 assertions annotated**; `--repetitions 1` runs exactly 20 sequential publications. The actually generated assertions may vary.

<a id="comandos-de-la-campaña-manual"></a>
## Manual campaign commands

Run from the root of the repository in the VM. Use these commands when the overall result of the report is GO. Check the context and deployment:

```bash
cd /home/adminu/blockchain/tfm
[ "$(kubectl config current-context)" = kind-trust-news ] || { echo 'Contexto incorrecto'; exit 1; }
kubectl --context kind-trust-news -n apis get deploy,pods,pvc
curl -kfsS https://localhost:7443/auth/realms/TrustNews/.well-known/openid-configuration >/dev/null
.venv/bin/python -m scripts.security.inspect_s03 --context kind-trust-news --family api --search e2e-evaluation-kind --limit 5
pgrep -af 'skaffold dev -p apis-frontend' || true
df -h .
```

If there is a `skaffold dev -p apis-frontend` session, wait for it to be stabilized before the batch. To avoid the observed concurrent rolls, pause that session with `kill -STOP <PID>` (use the real PID that shows `pgrep`) and verify readiness; once the batch is finished resume with `kill -CONT <PID>`. The pause is reversible and does not eliminate resources. An independent terminal is recommended for the campaign.

If the above access fails due to the absence of a port-forward, open another terminal in the VM and keep it active:

```bash
kubectl --context kind-trust-news -n kube-system port-forward --address 127.0.0.1 svc/traefik 7443:443
```

Load private credentials into the execution terminal, deactivating the shell layout:

```bash
set +x
mapfile -t credentials < <(.venv/bin/python -c 'import json; d=json.load(open("secrets/clients/api-e2e-evaluation-kind.json")); print(d["client_id"]); print(d["client_secret"])')
unset ASSERMETRY_ACCESS_TOKEN ASSERMETRY_USERNAME ASSERMETRY_PASSWORD
export ASSERMETRY_KEYCLOAK_CLIENT_ID="${credentials[0]}" ASSERMETRY_KEYCLOAK_CLIENT_SECRET="${credentials[1]}"
unset credentials
export PYTHONPATH=tests:api
```

Verify effective authentication and unconsumed capabilities, quota:

```bash
.venv/bin/python - <<'PY_PREFLIGHT'
from evaluation.core.order_execution import legacy_client
client, _ = legacy_client('https://localhost:7443/backend', False, 30)
cap = client.get('/capabilities')
assert cap['blockchain_enabled'] is False
assert 'FULL' in cap['evaluation']['levels']
orders = client.get('/orders/list')
print('FULL habilitado; órdenes propias:', len(orders))
PY_PREFLIGHT
```

Prepare the selection and revalidate the total:

```bash
args=(--dataset tests/data/benchmark/resources/cases/official-gold-v0)
for f in tests/data/benchmark/resources/cases/historical/pre-gold-v0/*.json; do
  [[ $f == *long-europe-2025-synthetic-v1.json ]] || args+=(--dataset "$f")
done
args+=(--dataset tests/data/benchmark/resources/cases/v_comptability --dataset tests/data/evaluation/resources/datasets/synthetic-population-v2.json)
.venv/bin/python -m evaluation.pipeline "${args[@]}" --mode full --publish --trace-level FULL --cache COLD --repetitions 1 --validate-only
```

Wait for `{"datasets": 20, "assertions": 40}`. For independent execution, reserve a new directory and keep the output in a brother file, as the runner requires that the output directory still does not exist:

```bash
campaign="tests/data/evaluation/artifacts/kind-manual-20-$(date -u +%Y%m%dT%H%M%SZ)"
set -o pipefail
.venv/bin/python -m evaluation.pipeline "${args[@]}" --mode full --publish --trace-level FULL --cache COLD --repetitions 1 --result-timeout 600 --base-url https://localhost:7443/backend --cost-rates tests/evaluation/rates/local-2026-10-25.json --output "$campaign" 2>&1 | tee "$campaign.log"
runner_rc=$?
printf 'runner_exit=%s\ncampaign=%s\n' "$runner_rc" "$campaign"
```

In another terminal, `tail -f <directorio-de-campaña>.log` allows to consult the `order.publish.complete`, `order.poll`, `order.terminal`, `run.persisted` and `campaign.complete` phases. The `manifest.json` lists the allocation / validator runs, not orders. The correct result requires 0, `manifest.status=COMPLETED`, 20 `*-order.json` snapshots with 20 different order_id and no technical errors in the validations. Review the terminal states, as some partial states are also accepted by the runner. To check the results and run the analyser:

```bash
.venv/bin/python - "$campaign" <<'PY'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
m = json.loads((p / 'manifest.json').read_text())
orders = [json.loads(f.read_text()) for f in p.glob('*-order.json')]
print('manifest:', m['status'], 'fallos:', len(m['failures']))
print('órdenes:', len(orders), 'ids distintos:', len({o['order_id'] for o in orders}))
for o in orders:
    print(o['order_id'], o.get('status'), o.get('evaluation', {}).get('level'), o.get('evaluation', {}).get('cache_mode'))
PY
.venv/bin/python -m evaluation.pipeline --analyze "$campaign"
```

After starting the viewer (separate terminal in the VM):

```bash
PYTHONPATH=tests:api .venv/bin/python -m evaluation.viewer.server --artifacts-root tests/data/evaluation/artifacts --host 127.0.0.1 --port 8765
```

From Windows open an SSH tunnel to the VM (replace `VM_PRIVADA` with the name or address of the VM that the operator usually uses):

```powershell
ssh -N -L 8765:127.0.0.1:8765 adminu@VM_PRIVADA
```

Open `http://127.0.0.1:8765/` in the Windows browser and select the campaign by name. If there's already an active viewer in that port, reuse it.

The current run does not allow a campaign to resume with an existing outcome. If you stop, keep the log, manifest and all snapshots. A publication may have created a order even if it did not return ID; authenticate and consult `/orders/list` with the reused client to reconcile it before publishing any remaining cases. To import an already downloaded order from `/orders/{order_id}?include_evaluation=true`, run `evaluation.pipeline --dataset <fichero-original> --mode full --order <snapshot.json> --output <directorio-nuevo>` without `--publish`. Do not launch the full selection again if you are not aware how many orders you created. The remaining balance of the quota must be at least twenty at the start of a new campaign. To recover a specific terminal snapshot, with the authentication variables already loaded, replace the ID and the output file with the reals:

```bash
order_id='UUID-DE-LA-ORDEN-EXISTENTE'
snapshot="${campaign}/recovered-${order_id}.json"
.venv/bin/python - "$order_id" "$snapshot" <<'PY_RECOVER'
import sys
from pathlib import Path
from evaluation.core.order_execution import legacy_client
from evaluation.core.artifacts import write_json
client, _ = legacy_client('https://localhost:7443/backend', False, 30)
order = client.get(f'/orders/{sys.argv[1]}?include_evaluation=true')
write_json(Path(sys.argv[2]), order)
print('orden:', order['order_id'], 'estado:', order['status'])
PY_RECOVER
```

Only after confirming the terminal state, import with `--order`. If the campaign was interrupted, create a new campaign that includes only files of the cases not yet published, from the data IDs and order_id that are recorded in the log. The original twenty-document selection must remain archived.
