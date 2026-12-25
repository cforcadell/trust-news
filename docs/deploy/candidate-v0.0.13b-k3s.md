<a id="candidato-v0013b-para-hetznerk3s"></a>
# v0.0.13b Candidate for Hetzner / K3s

**Status: deployed in Hetzner / K3s, with OK health according to the operator; acceptance
pendente.** This reference sheet separates the result
static of the evidence repository that can only produce a pipeline
protected and the K3s cluster. It does not authorize deployment or the opening of demos.

**Reading of the work log:** the paragraphs and tables dated keep the state
known at every moment and are not current instructions. For the situation
current v0.0.13b and its Gates, consult [the closed sheet reference](../releases/v0.0.13b.md);
for the developing version, [version.md](../version.md) and
[working.md](../../working.md). The operator reported copies MongoDB and
PostgreSQL outside Hetzner; the isolated restoration is not yet demonstrated.
The operator's subsequent checks include S03 and Kafka in K3s, without
that this will set the exact candidate alone or close his or her acceptance.

2026-11-14 update: before this documentary update, the local checkout was clean in
`554a2382397275649774eb8cf659b9d1145504b9`. The operator reports that
synchronized the script corrected to Hetzner; the output that provided sample
Full `create-secrets.sh --phase infra` and the `infra` Secrets preflight
correct in K3s (S03 Keycloak and Kafka TLS). This is evidence of that phase of Secrets.
at the host session. The CI `infra-prod` preflight of the SHA itself started in
GitLab and failed before deployment: the Kafka voucher used
`base64 --decode`, option not allowed by BusyBox in the Alpine container of
Job. The Secret was legible, but its keys were misreported as
Absence and CA as invalid. Local correction changes to `base64 -d`;
is now in the clean local checkout `41dc2989325db70b1c545a7726d100883911a127`.
The operator then provided the full preflight log CI `infra-prod`:
`postTFM` `41dc2989` checkout, K3s and TLS access, S03
and Kafka OK, and `Job succeeded`. The prefix matches the full local HEAD
The log does not show Job ID or variable values.
selected. Removable backup, deployment and acceptance remain outstanding
functional. No complete snapshot or restoration has been confirmed.

PVC inventory provided by the operator the 2026-11-14: context K3s `default`,
nine PVC `Bound`. `infra` contains MongoDB, Keycloak / PostgreSQL, Kafka,
IPFS, Grafana and Loki; `blockchain` conserves three PVC from Geth. This inventory
did not confirm the storage class, the content of the copies or a
restoration proven.

Operator's back reading: the nine PVC use StorageClass `local-path`
with `rancher.io/local-path`. The PV routs and their
file system in the node before affirming that a server snapshot
I'd cover them. No external copy or restoration was confirmed.

The nine PV routs provided later are under `/var/lib/rancher/k3s/storage`;
The assembly contained in that directory must be identified. The operator claims
have a copy MongoDB, no external location, date, integrity or
restoration verified. A copy of the
Keycloak / PostgreSQL. `findmnt -T /var/lib/rancher/k3s/storage` returned
`/dev/sda1` as root file system (`ext4`). The PV point under that
directory; no nested assembly and confirm a snapshot
available and the consistency of the data of that cut.

The operator showed an MongoDB copy of the 14-11-2026 with manifest and checksum
on the server itself; external storage is still not accredited or
restoration. Parametered copy and
the same contract of artifact as MongoDB, and the
They added the synchronization inventory to Hetzner. The log contributed from the job
`sync-scripts` over `35c2a995` confirms its installation with SHA-256 and ends
in `Job succeeded`. The operator then ran the PostgreSQL backup of
`keycloak` in VM: `keycloak-20261114T183013Z.archive.gz`. The restore without
`--apply` verified the file and destination `infra/keycloak-db-0` without changing
data. The operator confirms the MongoDB and PostgreSQL backups outside of
Hetzner and asks to continue with that operational confirmation. No test has been performed
restoration in isolation. The new CI `infra-prod` preflight over `35c2a995`
pass: access K3s, TLS served, S03 and Kafka, with `Job succeeded`. The prefix
matches the full local HEAD `35c2a9955503b2605e1ba5b527c6e1505c3ec5ec`.
The `apis-frontend-prod` preflight of the same SHA failed before deploying:
The seven Secrets of S03 and `apis/s07a-kafka-ca` customers are missing;
The verification of the application credentials passed. The order of
`secrets-hetzner.md` requires first to deploy `infra-prod`, reconcile clients
with Keycloak and supply `--phase apis`; the API preflight was ordered before
That phase. confirmation remains pending before the deployment of infrastructure
current snapshot and maintenance lock.

The operator then provided the log of the `deploy` Job of `infra-prod` in
`35c2a995`: downloaded the `build.json` device, passed the preflight of Secrets
and started `skaffold deploy`; several `infra` resources were set up.
The job ended up failing to stabilize Kafdrop because it couldn't solve
`kafka.infra.svc.cluster.local`. Mongo Express also showed a failure of
`mongodb` resolution before Ready appeared, and Loki was left pending by
Insufficient CPU. The log does not credit the final state of CoreDNS, Kafka,
Keycloak and other pods. It is a partial deployment; diagnosis is required
I live before another deploy or move to `apis-frontend-prod`.

The later live reading provided by the operator shows node and CoreDNS
Ready, endpoint of CoreDNS present, all Deploys and StatefulSet of
`infra` Ready and endpoints of Kafka, MongoDB and Keycloak DB present. Kafdrop
He restarted twice and was left ready. This indicates post-
failure, but the job did not reach its final verification or reconciliation
Keycloak's website. Before retrying the same job with `build.json`, confirm
snapshot and maintenance lock; do not move to `apis-frontend-prod` yet.

The operator confirmed then active snapshot and maintenance lock. The reby
of the job `infra-prod` in the same SHA downloaded `build.json`, but returned to
Failed when Kafdrop could not solve Kafka's Service Headless while
The broker was still created. This is compatible with a start-up race. It
prepared a local Kafka waiting in the
Deployment Kafdrop, consistent with the already declared waiting for others
dependent services. The
existing S03 conciliator and its non-secret configuration, necessary for
phase `apis`. These changes require a new published SHA,
preflits and a controlled deployment; they are not active in K3s.

The operator then published the SHA on his own.
`d743b545fbfccf86e99b815c67de7459b1281848` with those five files;
The local checkout is clean. The preflight log `infra-prod` of this SHA
is cut right after `Preflight de Secrets OK`, no final job status.
The `apis-frontend-prod` preflight of the same SHA fails before deploying by
the seven Secrets S03 of customers and `apis/s07a-kafka-ca` absent. Phase API
remains pending customer reconciliation after completing `infra-prod`.

The operator provided the back log of the `deploy infra-prod` job in
`d743b545`: Skaffold stabilized all resources, including Kafdrop with its
Wait a minute. CI verification failed when running
`reconcile-keycloak-web-prod.sh`: `kubectl exec` selected by default
`s03-tls-proxy` and there is no `kcadm`. The job did not reach the
web reconciliation, the issue check and other
infrastructure. The explicit selection of the container was prepared locally
`keycloak` in the existing engine. Not published or executed; required
another SHA and the repetition of your Gates.

The operator then provided `35f781eb` logs: the `deploy infra-prod` Job
stabilized the nine resources, reconciled the web client of Keycloak with
`PASS` and verified the OIDC issue; `verify_mongodb_alignment` ended with
`aligned: true`. `sync-scripts` installed the S03 conciliator and its inventory.
In host Hetzner, the conciliator created seven service customers with
`s03_keycloak_reconciliation=PASS`. The operator moved his `.env` to
`~/trust-news/secrets/clients` and ran the `apis` phase with that explicit route.
`check_configured_secrets.sh --phase apis`'s input output passed to
nine S03, Kafka and the Application Secrets services, without showing values.
The Hetzner operating directory is not a Git checkout. The preflight is missing
CI `apis-frontend-prod` of the same SHA before its deployment.

The back log of preflight CI `apis-frontend-prod` in `35f781eb` is over
with `Job succeeded`: TLS served verified, Secrets S03 / Kafka and application
correct, and snapshot of reviews captured for 11 Deploys. That job
did not build or deploy APIs. The `deploy` pipeline remains pending
SHA with Blockchain OFF and effective verification in K3s.

`35f781eb`'s `deploy apis-frontend-prod` Job passed Secrets and captured 11
revisions; checked MongoDB aligned, zero BLOCKCHAIN orders pending and
He prepared the OFF mode. Skaffold applied part of the manifests, but failed in
the three Services `validate-service-{1,2,3}` because the port `8070` did not have
name next to port `s03-https:9443`. Final verification was not achieved.
The `rollback` automatic job restored the reviews of the 11 Deploits and
ended correctly, but did not wait for them to be available or to reverse
Services or ConfigMaps. The subsequent capture shows `news-handler` in `0/1`
with `CrashLoopBackOff`; the three validation services remain alone
`8070/TCP`. The log of the container reveals `security_protocol=SSL` without
`ssl_context` when creating `AIOKafkaProducer`. The effective image restored is
`v0.0.13-4-g5a1e011@sha256:4267ee68…` and the ConfigMap set `SSL`.
The current source code passes that context through the shared Kafka engine;
The new review / image must be identified before the recovery is decided.
The local correction adds `name: http` to the three Services prod,
consistent with its local equivalents. The profile's render shows 11
Services, no multiple anonymous ports or duplicate names. Keep the
lock, recover `news-handler` and then post a new SHA and repeat the
cats; do not reuse the failed deploy.

The next deployment also needs the gate of outstanding orders
It works with `news-handler` down. The local script now looks at MongoDB
directly, based on and collected `news-handler-config`; it was verified
with `kubectl` simulated for zero and two pending work. No publication and validation
that version in K3s before it is considered operational.

<a id="fotografía-local-2026-11-11"></a>
## Local photo, 2026-11-11

| Campo | Result found | To set the candidate |
| --- | --- | --- |
| Rama and base | `postTFM`, `HEAD=3c50add31740f710951926f993d3f700a52bf7c4`; 18 modified or deleted routs before creating this sheet reference | Choose and review the diff; publish an authorized immutable SHA. The current HEAD does not contain the GUI correction or the local certificate. |
| SHA in GitLab | The local `gitlab/postTFM` reference is in `62c5df69217a6fa8af7c3249da7c286bf2b487fa`; it may be outdated | Check the protected branch in GitLab before creating a pipeline. Do not infer the remote from this local reference. |
| Images | `infra-prod`: `keycloak`, `gateway`; `apis-frontend-prod`: `generate-asertions`, `validate-asertions`, `news-handler`, `news-chain`, `ipfs-api`, `evidence-search`, `source-router`, `gateway`, `admin`, `web-classic` | Save the `build.json` of the `build` Job of **same SHA** by profile, with image and digest. The artifact is a day-old. Compare with `imageID` of each container after deployment. `news-chain` is built even with Blockchain OFF; that does not mean that it is executed. |
| Existing cluster profiles | `infra-prod` and then `apis-frontend-prod` if S03 / S07a is incorporated; `traefik-prod` only when changing chart / Traefik configuration | Run each profile in a serial window, with pipeline and device specific to the same SHA. `setup` corresponds to a clean cluster. Do not run `blockchain-prod` or `news-chain-prod` for LIGHT / SMART OFF. |
| Static surrender | The five overlay of `infra-prod`, the thirteen of `apis-frontend-prod` and the one of `blockchain-prod` render; `s03-runtime` uses public issue `https://assermetry.com/auth/realms/TrustNews`, internal JWKS HTTPS and CA mounted; Evidence Search declares `SMART`; Geth declares zero replicas | Repeat the render in the published SHA and compare with the settings that actually receive the pods. The Secrets S03 / S07a are set out outside the repository in K3s. |
| Blockchain | `.gitlab-ci.yml` has `BLOCKCHAIN_ENABLED=OFF` by default; the mode is applied with `set-blockchain-mode.sh` after the API profile | Select `OFF` explicitly and check `apis/blockchain-mode=false`, effective value within Gateway / News Handler / validators, zero BLOCKCHAIN pending work before cutting, and zero Geth and `news-chain` replica after. |
| Preflight CI | `PIPELINE_ACTION=preflight` only supports `infra-prod` and `apis-frontend-prod`. Check Kubernetes access, certificate served by Traefik with CA and hostname, Secrets with `scripts/check_configured_secrets.sh` and, for API, capture reviews. It doesn't build or deploy. | Run it on the final protected SHA and store ID, time, profile and result. The engine checks S03, S07a (including chain and SAN) and the application secrets, without showing values; `deploy` repeats the phase before mutating resources. |
| Lock and concurrence | The guide documents a Mainance lock of Cloudflare; its current status is not proven. CI does not define `resource_group`. | The operator checks and records the lock status before the window, keeps external access closed during the change and avoids concurrent pipelines. Register responsible and criteria to open / close the window. |
| Observation | The guide provides Loki / Grafana, Ready state, routes, errors and cost | Set observation period, responsible and thresholds before deployment. Store only metrics and written results, without tokens, bodies, IP or Cloudflare identifiers. |
| Rollback | `rollout-revisions.sh` captures the reviews of ten Deploits API and `frontend-web`; the `rollback` Job restored the 11 reviews after the actual `apis-frontend-prod` in `35f781eb` failure. He did not expect availability: `news-handler` left `0/1` in the subsequent capture. Before the roll out, the CI runs `realign-source-routing-mongodb.sh --apply`, which can modify MongoDB. | Keep snapshot and artifact from the previous pipeline, image / digest, manifests, validated previous secrets and data backup. The job does not reverse Services, ConfigMaps, Ingress, Kafka, Keycloak, MongoDB or PVC; prepare component recovery and data before the window. The success of the job does not prove functional recovery. |

<a id="revisión-local-del-candidato-2026-11-13"></a>
## Local candidate review, 2026-11-13

| Area | Read-only results | Consequences for the candidate |
| --- | --- | --- |
| Checkout | Rama `postTFM`, `HEAD=3c50add31740f710951926f993d3f700a52bf7c4`; 19 modified / deleted versioned routs (`+400/-784`) and this yet untracked sheet reference. | SHA of `HEAD` does not include the revised local changes. To identify the changes that will enter the candidate before setting it. |
| Runtime frontend | Changes in responsive navigation and visual gate until you complete authentication; logout and page restoration hide the application. | Check the diff and acceptance of GUI / login as part of the exact SHA. |
| TLS local | `fullchain.pem` is currently self-signed for `localhost` with SAN `DNS:localhost`. `overlays/local` generates `trustnews-origin-tls` from that certificate and `privkey.pem`; `overlays/prod` does not contain that generator. `web_classic/Dockerfile` only copies `./app` to the image. | The / keypair certificate belongs to the local road and should not replace TLS / Secrets of K3s. |
| Clave TLS local | `web_classic/certs/privkey.pem` is used only with `overlays/local` for `localhost`; it is not used in Hetzner. The 13-11-2026 generated a new local pair and the route removed from the index and added to `.gitignore`. The previous key remains in the local Git history (observed commit `78638d9`, 2026-01-24); the live remote was not consulted. | Keep the pair alone in the local environment. No need to rotate TLS of Hetzner for this key; the K3s origin uses its independent Secret. The elimination of the index does not erase historical objects. |
| Documentation | README and runbooks link new guides; `docs/quick_start_local.md` and `docs/quick_start_hetzner.md` were removed. | Confirm that migration retains all the necessary procedures for the window. |
| Recovery | 13-11 photo: there were then no accredited copies; the operator subsequently reported external copies of MongoDB and PostgreSQL. The CI can apply `realign-source-routing-mongodb.sh --apply` before the roll API. | Check the backup and recovery procedure for the window; the isolated restoration remains undemonstrated. |

<a id="secuencia-de-fijación-y-ventana-sin-ejecución-en-esta-ficha"></a>
## Sequence of fixing and window, without execution in this reference sheet

2026-11-13 update: operator confirms closed local tests of the
S03 in kind. The current local preflight went to nine
services. This does not set a candidate or credit Hetzner / K3s.

1. Close diff review, solve local TLS key treatment
   versioned and select the SHA that the candidate will form. To publish it in the
   protected branch only with operator authorisation. Record SHA complete,
   time UTC and responsible. Any subsequent change requires another candidate.
2. In GitLab, select `PIPELINE_ACTION=preflight`, first with
   `PROFILE=infra-prod` and then `PROFILE=apis-frontend-prod`, both in the
   Same SHA. The preflight runs `scripts/check_configured_secrets.sh` in
   each phase before `deploy`; record both results. Check back
   recoverable and lock status. A correct preflight does not prove that the
   The subsequent deployment works.
3. When the window is authorized, keep the lock active and run the
   `infra-prod` protected pipeline with `BLOCKCHAIN_ENABLED=OFF`. Store
   your `build.json`; check Keycloak, Kafka TLS, JWKS and pods Ready. After
   run `apis-frontend-prod` on **same SHA** and with `OFF`, preserving
   your own `build.json` and snapshot reviews. Don't overlap the pipelines.
4. Compare each built direst with the `imageID` of the containers
   deployed. Read only non-sensitive variables allowed within the pods:
   `EVIDENCE_EXTRACTION_MODE`, `BLOCKCHAIN_ENABLED`, `S03_ENABLED`,
   `KEYCLOAK_ISSUER_URL`, `KEYCLOAK_JWKS_URL`, `KAFKA_SECURITY_PROTOCOL` and
   CA routs. Check Ready, TLS / JWKS, Kafka TLS, lock and positive routs and
   denied. The value of a ConfigMap does not replace the observation of the pod.
5. Observe errors, rejections, latency, quotas and cost during the window
   agreed. In the face of a deviation, keep the lock and decide to roll back with the
   previous snapshot. Restore ConfigMaps / Ingress / Secrets / data with your
   specific procedures where appropriate; re-check entry
   and OFF mode before removing the lock. A Deployments restoration no
   Revise scriptures and migrations from MongoDB.

<a id="evidencia-que-debe-adjuntarse-al-candidato-final"></a>
## evidence to be attached to the final candidate

Reading commands for the **after** window of the approved deployment;
run only after checking the K3s context. Do not print values of
Secrets or authentication leaders:

```bash
kubectl config current-context
kubectl -n apis get configmap blockchain-mode \
  -o jsonpath='{.data.BLOCKCHAIN_ENABLED}{"\n"}'
kubectl -n apis exec deployment/evidence-search -c evidence-search -- \
  python -c 'import os; print("EVIDENCE_EXTRACTION_MODE=" + os.getenv("EVIDENCE_EXTRACTION_MODE", "<absent>"))'
kubectl -n apis exec deployment/news-handler -c news-handler -- \
  python -c 'import os; print("BLOCKCHAIN_ENABLED=" + os.getenv("BLOCKCHAIN_ENABLED", "<absent>")); print("KAFKA_SECURITY_PROTOCOL=" + os.getenv("KAFKA_SECURITY_PROTOCOL", "<absent>"))'
kubectl -n apis get pods -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
kubectl -n frontend get pods -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
kubectl -n blockchain get statefulset \
  -o custom-columns=NAME:.metadata.name,REPLICAS:.spec.replicas
kubectl -n apis get deployment news-chain --ignore-not-found \
  -o custom-columns=NAME:.metadata.name,REPLICAS:.spec.replicas
```

Repeat the reading of variables in **each replica** if the Deployment has
more than one; `kubectl exec deployment/...` selects only one pod. Compare the
`imageID` with the dibests of the `build.json` of the corresponding profile.

| Evidence | Expected value |
| --- | --- |
| SHA GitLab protected and revised diff | A unique SHA for the two profiles; building tree without local changes |
| `build.json` of each effective profile and digests | Image, dibe built and `imageID` observed by container; match explained for `gateway`, built on both profiles |
| Render and effective configuration | Issuer, JWKS, CA, SMART, Kafka SSL and Blockchain OFF observed at destination |
| Preflight CI | Two SHA-same jobs, IDs / hours / result; TLS served with CA and verified hostel |
| Lock, observation and rollback | State before / during / after, responsible, previous snapshot, retained artifacts, thresholds and recovery result |

**Registered 13-11-2026:** missing the published SHA including the
chosen diff, its images / dibests, living verification of K3s and both
The candidate's preflyts.
The review of the local code versioned and a support are also pending
recoverable for data that the CI can modify. Hetzner has not been touched
nor GitLab to make this reference sheet.

<a id="auditoría-local-de-cierre-2026-11-15"></a>
## Local closure audit, 2026-11-15

This entry updates the status of the reference sheet; the above photographs are
They keep it as a record. The local checkout is in `postTFM`,
`b860ab991f10e8b66107e3fa9c59cd810e3c5fb3`. `origin/postTFM` matches
local, but that reference does not prove the current remote. The reference
local `gitlab/postTFM` remains in `62c5df6`; the only reading consultation at
GitLab remote did not end because this environment did not solve `gitlab.com`. There's no
local `v0.0.13b` label. The tree keeps documentary changes without commitment
in `docs/version.md`, `working.md`, `docs/releases.md`,
`docs/next_releases.md` and this reference sheet to assign the high OAuth API to
v0.0.13c and record the audit.

In the HEAD code are `name: http` in the 8070 port of the three
Production validation services, the shared TLS context for Kafka
used by News Handler and direct consultation to MongoDB of the gate of orders
BLOCKCHAIN to go. The operator confirms that v0.0.13b is deployed in
Hetzner / K3s; this deployment needs to be linked to an SHA and its effective images,
so this static review does not prove which version is running there. The key
Local TLS `web_classic/certs/privkey.pem` is not versioned and is listed in
`.gitignore`.
The active Kubernetes context on this machine is `kind-trust-news`; it does not
He consulted K3s. Nor was the case with the audit carried out any evidence or pipelines.

The evidence reported by the operator covers part of S03 and negative
S11-D's anonymous. They still do not link to the **SHA deployed** the two preflights
CI, `build.json` and digests by profile, effective images / configuration and
health in K3s, comprehensive acceptance S02 / S03 / S07a, positive and negative
remaining S11-D, S12-D campaign, recoverable backup and decision GO / NO-GO
from a specific window. v0.0.13b status remains **NO-GO for
clients** until they record those tests. The next verifiable step is
identify in GitLab the SHA and the pipelines that produced the deployment
existing and compare your artifacts with K3s. Only if a preflight of
SHA effective will have to be planned; no new deployment is assumed.

<a id="evidencia-posterior-del-pipeline-de-despliegue-2026-11-15"></a>
### posterior evidence of the deployment pipeline, 2026-11-15

The operator provides capture of the GitLab `#3070111046` pipeline, branch `postTFM`,
`722c1d57` (SHA full local
`722c1d570f8c85f36539bea356a2848a19d7cc5a`). The pipeline is shown
`Passed`; `build`, `check_phase6_origin_tls` and `deploy` Jobs appear
Right, while `rollback` was out of the way. The operator confirms
deployment and health OK in Hetzner; it clarifies that it has not confirmed acceptance
complete S02 / S03 / S07a, S11-D or S12-D. The capture does not show the profile
selected or `BLOCKCHAIN_ENABLED`; the operator then contributed the device
`build.json` of the `build` Job. Nor are the pipeline of
infrastructure, `imageID` troops and the full results of
S11-D / S12-D. It is recorded as evidence of CI and operational confirmation, without
to attribute to him the evidence that does not appear in it.

The `build.json` provided contains these images and digests:

| Imagen | Tag | Digest SHA-256 |
| --- | --- | --- |
| `generate-asertions` | `722c1d5` | `f112ff69550317265f388746970a0d9a123617f0870529a038b575c70f9839c9` |
| `validate-asertions` | `722c1d5` | `363fd41d01912dba821dafc2ec05c2a5175df75cd082599aedcb7ef157090870` |
| `news-handler` | `722c1d5` | `d2793ca90184ac5410f4fb0e9a991a3fb149f0abdbd9550b0f8713d477f1631a` |
| `news-chain` | `722c1d5` | `2cdaae18d877651e019c4466cce71698c5df1b7aba3a85b45796a4a4abe36631` |
| `ipfs-api` | `722c1d5` | `fde4bf73cc83e4288094bb5b73136ed3201392426ed19497f658ae29725d5fd3` |
| `evidence-search` | `722c1d5` | `99b42047e0036ce525cb2ad83a3bc7f28e6657952d549b4f166767d2074659c7` |
| `source-router` | `722c1d5` | `a5ffb30e881531aaaf39d03d4a394e64be68423d4b99844c212f62942a98bce9` |
| `gateway` | `722c1d5` | `c45bfc8ab38c0cff17d8550c91393cc017d99cf22deaf54932972e7bedce4e39` |
| `admin` | `722c1d5` | `2570f3150b6e4edcee86c2621fc38886159d81e488a8541723efe414afae7761` |
| `web-classic` | `722c1d5` | `7ac32f673e64c5d3f234219ec18d4698906bbbdd1c9af4a23fa60e55f57aa352` |

The local comparison shows that `722c1d57` is ancestor of
`b860ab991f10e8b66107e3fa9c59cd810e3c5fb3`; intermediate commitments
add operational scripts, tests and documentation, without changing API code,
K8s or `.gitlab-ci.yml` manifests. This allows the runtime to be separated from the
pipeline of subsequent changes of the S03 engine, whose synchronization and
execution are already registered by the operator in `working.md`.

The operator provided `build.json` before its expiry. The next step is
confirm the profile / mode of the pipeline. The correct pipeline and health
The notified does not replace the functional acceptance or an GO for customers.

<a id="inventario-de-pods-e-imágenes-comunicado-por-el-operador-2026-11-15"></a>
### Inventory of pods and images reported by the operator, 2026-11-15

From host Hetzner, the operator reported context `default` and collected
manually pods of the namespaces `apis` and `frontend`, because the engine of
inventory is not installed in `~/trust-news`. All the displayed pods
were included `Running` and its `ready=true` containers. The `imageID` reported
match the ten `build.json` digests: the nine API / web components
and the `gateway` divest used by the `s03-tls-proxy` sidecars. `news-chain`
does not appear among the pods, consistent with that it is not active in this profile.
The output does not include the namespace `blockchain`, so it does not determine itself
only if there are workloads Geth or other components there. It's a check.
the operational communication, not an independent consultation. The Commission has not yet made any progress in this area.
profile of the pipeline and confirm `BLOCKCHAIN_ENABLED` and effective modes
LIGHT / SMART in K3s; then the acceptance tests are continued.

<a id="configuración-efectiva-comunicada-por-el-operador-2026-11-15"></a>
### effective configuration communicated by the operator, 2026-11-15

In the context Hetzner `default`, the operator reported `apis/blockchain-mode`
with `BLOCKCHAIN_ENABLED=false`, `news-handler` with `BLOCKCHAIN_ENABLED=false`
and `KAFKA_SECURITY_PROTOCOL=SSL`, and `evidence-search` with
`EVIDENCE_EXTRACTION_MODE=SMART`. The StatefulSet `geth-bootnode`,
`geth-miner` and `geth-rpc-endpoint`, as well as the Deployment `news-chain`,
They were with zero replicas. This confirms the above readings, not the
Gateway and validators configuration and mode of each replica of
Evidence Search. The selected profile in the pipeline is still unevident.

In a later consultation, Gateway and the three validation workers
`BLOCKCHAIN_ENABLED=false` returned; the two replicas of Evidence Search
They returned `EVIDENCE_EXTRACTION_MODE=SMART`. Evidence Search showed
`BLOCKCHAIN_ENABLED=<absent>`, variable that does not correspond to its operating mode.
The effective state of Blockchain OFF is covered with these readings.
Gateway, News Handler and Validators, plus SMART in each Evidence replica
Search. The output remains operational evidence provided by the operator.

<a id="prueba-local-del-motor-s02-2026-11-15"></a>
### Local S02 Engine Test, 2026-11-15

Executed `PYTHONPATH=api .venv/bin/pytest -q
tests/api/test_public_fetch.py`: **9 passed**. The test covers destination policy,
mixed DNS and changing responses, loopback redirects, body/time limits, and TLS
with hostname/SNI verification. The TLS test opens an ephemeral server at
`127.0.0.1`; the first attempt under local isolation could not bind the socket
and passed when repeated with loopback permission. This is evidence for the
engine in the local checkout, not execution in Hetzner/K3s or end-to-end S02
acceptance. The `kubectl` available in this session uses `kind-trust-news`, so
the remote cluster was neither queried nor modified.

<a id="confirmación-operativa-de-s02-en-hetzner-2026-11-15"></a>
### Operator Confirmation of S02 in Hetzner, 2026-11-15

The operator states that S02 is also verified in Hetzner/K3s. This is recorded
as operator confirmation; no detailed result or artifact was supplied to link
the executed cases to the SHA/digests. The local
`tests/api/test_public_fetch.py` suite (9 passed) is separate evidence and does
not substitute for that preproduction acceptance. Next package: S03 acceptance
in Hetzner/K3s.

<a id="prueba-local-de-autorización-s03-2026-11-15"></a>
### Local S03 Authorization Test, 2026-11-15

At the operator's request, executed `PYTHONPATH=api .venv/bin/pytest -q
tests/api/test_s03_security.py`: **5 passed**. Tests covered 401 denials without
identity, without human identity, with the wrong service client, and with an
invalid JWT signature/issuer/audience/client/expiration. Access to another
owner's resource returned 403; access to the caller's own resource returned
200. Route policy used simulated verifiers and identities; the JWT test used
an ephemeral RSA key. This validates the engine locally, not Keycloak tokens
or routes deployed in Hetzner/K3s. This session still uses `kind-trust-news`;
S03 preproduction acceptance therefore remains pending.
