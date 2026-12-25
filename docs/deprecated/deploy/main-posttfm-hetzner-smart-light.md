<a id="v0013-despliegue-light-en-hetzner-desde-posttfm"></a>
# v0.0.13: deployment LIGHT in Hetzner from `postTFM`

> **HISTORIC - do not run as runbook.**Photo of v0.0.13 and his attempts to deployment. For the current state and procedure, see [version.md](../../version.md) and [skaffold-server.md](../../deploy/skaffold-server.md).**Documentary review: 2026-11-02. v0.0.13 State: Deploying; the operator reported the deployment on Hetzner and provided correct check-ups of pods, rollouts, SMART and Blockchain OFF. Functional validation by the edge and acceptance continue abiertas.**The built-in scope and the pending are in [detail of v0.0.13](../../releases/v0.0.13.md) and [issues.md](../../issues.md). The initial comparison of this guide used `postTFM` (`20b8bb2`) and local reference `origin/main` (`3a7f519`); the subsequent candidate is `ad40321369bfd901022df19995369d719c65ba3a`. Before promoting you have to do `git fetch` and repeat the comparison. The local branch `main` pointed to `736cf67` (2025-07-05) and was not a current base. In the initial comparison, the references differed (3 commitments only in `origin/main`, 54 only in `postTFM`): promotion requires reconciliation, testing and review.**Mode of Evidence Search: SMART.**The `20b8bb2` commit and the current ConfigMap select SMART; the overlay production inherits that value. Local campaigns [SMART](../../../tests/data/evaluation/artifacts/e2e-20261031-181209/report.md) and [DIRECT](../../../tests/data/evaluation/artifacts/e2e-20261101-101658/report.md) are diagnostic; DIRECT obtained 12/22 strict e2e units and three execution failures against 19/22 and zero technical failures in SMART. It also changed the observed generation configuration. No campaign alone can be accepted in Hetzner. A future change to DIRECT requires further versioned review and validation.**Upgrade preflight, 2026-11-14:** the local checkout compares the reference `gitlab/main` (`02907aefa44cbd185a3517d8018fbf224b2c336d`, 2026-11-03) to `postTFM` (`4eedd59ee0a4976b01c810ac6cf037a0f4ea6ad1`, 2026-11-13). From the common base there are 14 commitments exclusive by branch. These local references do not prove the current state of the remote; repeat `git fetch` and the comparison in the candidate SHA. For the change of configuration, `postTFM` adds S03, Kafka TLS S07a and Source Router / OpenRouter / Exa; validate all its Secrets with the engine described below before deploying.

The commands of this guide are instructions for the operator, not a performance record. The editable repository is in the VM with Kind; Hetzner does not receive a file simply by the fact that it is modified there. The copy / restoration scripts and the versioned transition to Blockchain `OFF` only exist in Hetzner after an explicit synchronization or copy made by the CI from a published commission.

<a id="resultado-ejecutivo"></a>
## Executive outcome

| Objective | `postTFM` status | Consequence |
| --- | --- | --- |
| Blockchain disabled by default | `.gitlab-ci.yml` fixed `BLOCKCHAIN_ENABLED=OFF`; `set-blockchain-mode.sh` also uses `OFF` if the variable is missing. The Geth StatefulSet and the `news-chain` Deployment declare zero replicas. | To deploy LIGHT, use `PROFILE=apis-frontend-prod`, `BLOCKCHAIN_ENABLED=OFF` explicitly. Check the ConfigMap and the pods after; the value of CI is not enough. |
| Evidence Search Mode | The current commit and checkout set SMART. Overlay production includes the base without overwriting it; the Deployment declares two replicas. | Check SMART on the SHA, ConfigMap and both pods; a mode change requires new review and testing. |
| Documentary acquisition | `EVIDENCE_ALLOW_PROVIDER_EXTRACT: "false"`. SMART uses full `raw_content` of Search if valid and then direct HTTP; DIRECT uses HTTP directly. | None of them add the fallback `provider_extract` after an 403 with this configuration. Enable it would require versioned change, cost measurement and acceptance. |
| State of v0.0.13 | documented development scope; release Deploying. | To move to validate does not amount to publishing or labelling it. P1 incidents and acceptance tests persist. |

<a id="alcance-real-del-diff"></a>
## real diff scope

Local comparison of the `gitlab/main...postTFM` common base: **159 changed files, 6 956 added lines and 1 161 removed**; branches have 14 exclusive commitments per side. This photograph uses local refs and may become obsolete. Before setting an SHA, refresh the branches with `git fetch` and review `git diff gitlab/main...postTFM`, as well as solve the exclusive commitments of each branch.

| Area | Changes relevant to deployment and acceptance |
| --- | --- |
| The flow of orders | LIGHT / BLOCKCHAIN separation, mode spread by Gateway, News Handler and validators; gate of new auditable orders when turning off Blockchain. Kafka and LIGHT services remain active. |
| Extraction / LLM | The structure of the system is shared, the pattern / prompt changes and the assessment metadata are changed; the overall production of Generate Assertions is passed from Gemini to OpenRouter `openai/gpt-5-nano`. To reveal quality and latency; an isolated test of the model does not represent the complete GUI route. |
| Search and evidence | New Dynamic Router Source and taxonomy; uncoupled search providers; Evidence Search incorporates engine `DIRECT` / `PROVIDER` / `SMART`, download HTML / PDF, acquisition traces, snapshot, negative history, cache and retro budget. Old route / cache collections are replaced. |
| Validation and consensus | contract of citations `context_id`, abstention / explicit errors, scoring, timeouts / bounded retries and diagnostic capture. LIGHT validators depend on Kafka, Router and Evidence Search; with `OFF` they do not expect Geth. |
| API / safety / GUI | JWT with audience and client, isolation of orders / validations, administrative routes; front under `/gui` with middleware StripPrefix and strict prefix match Traefik; changes of states, dates, evidence, languages and cost view. Migration to `/gui` involves validating Traefik, innings, readdresses and Keycloak together. |
| Infrastructure | profile production incorporates Source Router, resources / tests and two replica of Evidence Search; pipeline adds TLS preflow, MongoDB realignment before rollout, Blockchain mode change and `/gui` checks. The risks of SSH / K3s authentication of the CI persist. |
| Tests/artifacts | New API, front, E2E, evaluation, viewer and DIRECT / SMART comparator suites. The presence of a test or an artifact does not prove that the current commission has passed against Hetzner. |

Reference files: [Skaffold](../../../skaffold.yaml), [CI](../../../.gitlab-ci.yml), [Blockchain mode](../../../scripts/k8s/set-blockchain-mode.sh), [inventory of operational scripts](../../../scripts/ci/sync-operations-scripts.sh), [synchronization engine](../../../scripts/ci/sync-remote-files.sh), [acquisition engine](../../../api/evidence-search/app/acquisition.py), [ConfigMap Evidence Search](../../../k8s/apis/evidence-search/base/configmap.yaml), [server runbook](../../deploy/skaffold-server.md).

<a id="lectura-de-los-manifiestos-productivos"></a>
## Reading of the productive manifests

`apis-frontend-prod` includes the overlay production of Evidence Search and the new Source Router, in addition to the three validators, Gateway, News Handler, Generate Assertions, front and entry. `evidence-search` takes the configuration by `envFrom`; a change of ConfigMap only reaches new processes. The pipeline applies manifests and the operator must **verify / restart if appropriate** the pods: do not infer the way of YAML or an updated ConfigMap with old pods. Evidence Search declares 2 replicas, `requests` of 250m/ 256Mi, limit of 1 CPU / 1Gi and tests `/health`; `/health` does not check Exa, MongoDB and the quality of the results.

With SMART, the engine accepts `raw_content` Search complete (minimum 120 characters, no blocking page) and only if it doesn't work try HTTP direct. DIRECT ignore that text and download the URL. `EVIDENCE_REQUIRE_KNOWN_FRESHNESS=false` supports the text of the provider whose date of capture is **unknown**. `EVIDENCE_DOCUMENT_REUSE_MAX_AGE_SECONDS=0` prevents the reuse of documentary snapshots. `SEARCH_INCLUDE_RAW_CONTENT=true` requests text from the provider, but DIRECT He doesn't use it as a document. `EVIDENCE_ALLOW_PROVIDER_EXTRACT=false` prevents additional external extraction per URL. In metric, 2xx does not imply useful text: the campaign DIRECT registered 27 responses 202 empty.

With `BLOCKCHAIN_ENABLED=OFF`, the script creates / updates `apis/blockchain-mode` with `false`, reinitiates Gateway / News Handler / validators, checks that there are no BLOCKCHAIN orders pending and Geth and `news-chain` scale to zero. **No** eliminates Kafka and PVC. The application profile still builds the `news-chain` image and applies other components, including IPFS; `OFF` means that the Blockchain execution is disabled, not all of its artifacts are gone. The shutdown may fail if auditable orders are in progress. In a previous installation without ConfigMap, the references are optional and the Python processes have `false` as default value, but the effective `false` must be confirmed after the pipeline.

<a id="riesgos-que-exigen-decisión-antes-de-pulsar-deploy"></a>
### Risks that require decision before pressing `deploy`

1. **Migration of MongoDB prior to the rollout.**The `deploy` Job runs `realign-source-routing-mongodb.sh --apply` and then `--check`. If the `source-routing-storage-v2` marker is missing, the script makes `drop()` of `source_routes_v2`, `domain_profiles_v1` and `evidence_search_cache_v2`; it also eliminates four old collections. Do not delete orders, but you can delete routes / profiles / cache and leave the previous application without your collections during the change. Inventory the collections and create / verify the MongoDB copy of the 3**before** step to launch the job. Not to assume that `--check` is a dryrun of `--apply`.
2. **Rollback Partial.** The `rollback` Job only tries `kubectl rollout undo deployment -n apis`; do not reverse the MongoDB migration or the front / innings / Traefik / Keycloak. It also does not replicate the preparation of the `.kube_access` SSH tunnel, so its correct execution is not demonstrated. The actual rollback should be a component and data-tested plan; not depend on that job as a guarantee.
3. **CI and red.** The CI still uses `ssh-keyscan` without a verified host key and `--insecure-skip-tls-verify=true` for K3s (ISSUE-003/004). Solve them or expressly approve the risk / restriction of a private demo before using the pipeline. The preflight of the origin TLS certificate does not compensate for those two points.
4. **Mode and Documental.** The candidate commit selects SMART. Local campaigns share gold and declared commit, but changed observed generation parameters and were not executed in Hetzner. The observed fall with DIRECT and inaccessible primary documents block the assertion of improvement or stability in this way. Check SMART in-destination, repeat with comparable configuration and record 017/021/026 incidents.
5. **Credential.**The `launch_e2e.sh` helper contains a**local**, not Hetzner, credential and is not part of the deployment production. Treat it separately; do not present it as a requirement for access to the server.

<a id="procedimiento-paso-a-paso-actualización-de-un-hetzner-existente"></a>
## Step-by-step procedure: updating an existing Hetzner

This flow presupposes K3s, namespaces, the secrets of the existing previous installation, Traefik and `infra-prod`; the new `source-router-enc` is prepared in step 2. An installation from scratch should follow [skaffold-server.md](../../deploy/skaffold-server.md#62-controlled-installation-or-reconstruction) in order `setup → secretos → traefik-prod → infra-prod → apis-frontend-prod` and include `source-router-enc` as indicated in step 2; do not start `blockchain-prod` or `news-chain-prod` for a deployment LIGHT. The operator needs protected access to GitLab, SSH / K3s and Cloudflare lock / mTLS status. Do not keep secrets, tokens, IP or certificates in this document or in test devices.

<a id="entornos-de-ejecución"></a>
### Implementation environments

| Etiqueta | Location and content | What runs there |
| --- | --- | --- |
| **VM-KIND** | Development VM with the `/home/adminu/blockchain/tfm` checkout. Here are the unpublished changes and the local kind cluster. | Git, diff review, local tests and `sync-remote-files.sh`. An unchanging `kubectl` can point to Kind; check it before playing production. |
| **HETZNER** | Host `trust-news-prod`. The operating directory is `/home/sysadmin/trust-news/scripts/k8s`; it is not a complete checkout and is not updated when saving files in VM-KIND. | Maintenance of host and, after copying the scripts, operations against the local K3s production. |
| **GITLAB-RUNNER** | Checkout ephemeral of the pipeline commission inside the container of the job. | Build, Skaffold, migration and mode change through the SSH tunnel to K3s. At the end of the job, that checkout is not a persistent Hetzner installation. |

The following blocks indicate their environment. Before any `kubectl` in **VM-KIND**, check `kubectl config current-context`; do not use the Kind context to interpret the Hetzner status. In**HETZNER**, `kubectl` uses the host K3s. The CI uses its own kubeconfig and tunnel.

<a id="1-congelar-la-revisión-y-revisar-el-diff"></a>
### 1. Freeze the review and review the diff

**[VM-KIND]** from `/home/adminu/blockchain/tfm`:

```bash
git fetch origin main postTFM
git fetch gitlab postTFM
git switch postTFM
git status --short
git log -1 --format='%H %ci %s'
git log -1 --format='%H %ci %s' origin/main
git rev-list --left-right --count origin/main...postTFM
git --no-pager diff --stat origin/main postTFM
git --no-pager diff --check origin/main postTFM -- .gitlab-ci.yml skaffold.yaml k8s
```

`--no-pager` prints the full `diff --stat` output and returns to the prompt; if the viewer showing `:` or `:...skipping...` is already opened, go out with `q`. The last observed comparison (`20b8bb2` versus `3a7f519`, with 3 and 54 exclusive commitments) ended without errors and with the clean tree. After any edition of this guide, review and record the changes before publishing the SHA of deployment; `git diff --check` only checks spaces and does not amount to a clean tree. If there were changes in `main`, integrate and test its content before sending GitLab; do not force a push or merge blind. Record the final SHA and clean state. Check that `gitlab/postTFM` points to the commitment that is intended to be deployed; if not, publish **ese** commitment with `git push gitlab postTFM` after review. Do not use `git push origin postTFM` per inertia: `origin` has two set push destinations.

<a id="2-validar-el-candidato-local-y-preparar-secretos-productivos"></a>
### 2. Validate the local candidate and prepare productive secrets

**[VM-KIND, local context Kind]** These checks only render or validate the contents of the checkout:

```bash
kubectl kustomize k8s/apis/evidence-search/overlays/prod
kubectl kustomize k8s/apis/validate-asertions/overlays/prod/worker-1 --load-restrictor=LoadRestrictionsNone
kubectl kustomize k8s/ingress/overlays/prod-domain
node tests/frontend/e2e/run-regression.js --validate
```

Inspect in the renderized output `EVIDENCE_EXTRACTION_MODE: SMART`, `EVIDENCE_ALLOW_PROVIDER_EXTRACT: "false"`, two replica of Evidence Search, reference to `blockchain-mode` and route `/gui`. A dirty tree is not used as a release review. The validator manifests require `--load-restrictor=LoadRestrictionsNone` for their references outside the overlay. Run `tests/run-local-regression.sh` and the relevant evaluation suites; save the exact SHA result. Static validation does not replace an E2E.

<a id="preparar-secretos-y-accesos-a-apis-del-candidato"></a>
#### Prepare secrets and access to candidate APIs

Compare these requirements with **reales** Secrets from `apis` before launching `deploy`. Overlay production does not generate the Secrets from Git; a correct ConfigMap does not provide the credentials. Use private files outside the repository and the idempotent procedure of [productive secrets](../../deploy/skaffold-server.md#3-secrets-productivos). The following names and keys correspond to the manifests of this candidate:

| Consumer | Secret in `apis` | Key requirements with production configuration | Change from `origin/main` |
| --- | --- | --- | --- |
| Source Router | `source-router-enc` | `OPENROUTER_API_KEY` and `EXA_API_KEY` **o** `API_KEY_PROVIDER` with an Exa credential | New secret: The Deployment does not start if it is missing. Use OpenRouter to classify and Exa to discover sources in MISS / STALE. |
| Generate Assertions | `api-keys` | `OPENROUTER_API_KEY` | The Secret already existed, but the overlay production changes `AI_PROVIDER` from Gemini to OpenRouter (`openai/gpt-5-nano`). Check that the OpenRouter key is present and enabled for that model. |
| Evidence Search | `search-secret` | `EXA_API_KEY` **o** `API_KEY_PROVIDER` with an Exa credential | The Secret already existed and `SEARCH_PROVIDER=exa` remains the value production. The specific key `EXA_API_KEY` has priority over the generic. |
| Source Router and Evidence Search | `mongodb-app-secret` | Credentials of the application base already documented in the runbook | The existing Secret is reused; no other MongoDB account is created for Source Router. |

`TAVILY_API_KEY` is only necessary if `SEARCH_PROVIDER` to `tavily` is explicitly changed to the corresponding consumer; it also supports `API_KEY_PROVIDER` if it contains a Tavily credential. Additional LLM providers and their keys are not requirements of this profile. `EVIDENCE_ALLOW_PROVIDER_EXTRACT=false` avoids additional removal calls per URL, but SMART can use the text returned by the Exa search. Confirm in the accounts of Exa and OpenRouter permissions, available model, quota and budget enough for Source Router, Generate Assertions and the two replicas of Evidence Search; no public API, an Ingress or a new port for Source Router is added.

Prepare a file for each Secret to be created or updated in a private operator directory. For example, `source-router.env` must contain the OpenRouter key and an Exa key according to the first line of the table; `generate-asertions.env` and `search.env` must contain the keys to their respective **lines in addition to any existing keys that**is to be retained. Before updating an existing Secret, invent your keys and prepare a complete file to avoid losing previous configuration. Use real values, never `replace-me`.**[VM-KIND with tunnel and production kubeconfig]** These commands do modify Hetzner. Confirm first that the context resolves the API production, not the Kind, and that `PRIVATE_SECRETS_DIR` points to the private directory:

```bash
kubectl create secret generic source-router-enc -n apis \
  --from-env-file="$PRIVATE_SECRETS_DIR/source-router.env" \
  --dry-run=client -o yaml | kubectl apply -f -

# Solo si faltan las claves requeridas o hay que rotarlas:
kubectl create secret generic api-keys -n apis \
  --from-env-file="$PRIVATE_SECRETS_DIR/generate-asertions.env" \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl create secret generic search-secret -n apis \
  --from-env-file="$PRIVATE_SECRETS_DIR/search.env" \
  --dry-run=client -o yaml | kubectl apply -f -
```

Set `PRIVATE_SECRETS_DIR` with the operator's private route before running those commands; protect the files and do not upload them to Git or CI artifacts. Check the presence of Secrets and unprinted key names:

```bash
kubectl describe secret source-router-enc api-keys search-secret mongodb-app-secret -n apis
```

Also check that the keys are not empty or set out as an example. The [k8s-common.md](../../deploy/k8s-common.md#9-source-router-and-evidence-search) common runbook still calls the `source-router-llm-secret` router secret; for **this** Deployment the effective name is `source-router-enc`. The [reconciliation Keycloak](../../../scripts/k8s/infra/reconcile-keycloak-web-prod.sh) script adds the client scope `trustnews-gateway-audience` and the mapper that emits `aud=TrustNewsGateway` for `TrustNewsWeb` and `TrustNewsApi` at the end of the pipeline. It's OIDC configuration, not a new API key or a secret client. Before the change check that both customers exist in the `TrustNews` realm; then get new tokens and check audience, client and protected routs in the 6 step. If reconciliation fails, do not open traffic.

<a id="3-preparar-la-ventana-de-cambio-y-la-recuperación"></a>
### 3. Prepare the change window and recovery

- Activate **maintenance lock** of Cloudflare before stopping scriptures or shutting down the node; confirm the temporary mTLS rule and record the desired state for the window. Do not remove the general mTLS from v0.0.13. Confirm access to Hetzner Console and an independent SSH recovery medium before starting the window.
- Inspect pods, PVC, capacity, search secrets / MongoDB, quota of the provider and status of Kafka / Keycloak. Confirm that the previous review and its images are still available.
- Inventory the collections that `realign-source-routing-mongodb.sh` will play. Create and verify the backup of the MongoDB application base with the following procedure. If the copy fails or cannot be saved outside the server, **do not run the job**; a Deploits roll back will not restore the data.
- If Blockchain was `ON`, don't assume it can be turned off immediately. Check up the outstanding auditable orders and wait for them to finish; the pipeline will abort if there are. The only exception of previous scaling is the `--stop-chain-runtime` controlled action documented below.
- Decide and record ISSUE-003/004 treatment. If there is no acceptance or correction, the production deployment has no closed safety gate.

**[HETZNER]** At the host SSH session, the minimum readings against your K3s are:

```bash
kubectl get nodes
kubectl get pods -A
kubectl get pvc -A
kubectl get pv -o wide
kubectl get cm blockchain-mode -n apis --ignore-not-found
kubectl get deploy evidence-search source-router news-handler gateway -n apis --ignore-not-found
kubectl get statefulset -n blockchain
```

<a id="copia-de-mongodb-antes-del-deploy"></a>
#### Copy of MongoDB before deploy

The backup that protects against server loss is created from **VM-KIND**, with a production tunnel / kubeconfig and sufficient space outside of CX33. The script reads `MONGO_APP_DATABASE` of the pod `infra/mongodb`, uses the credentials already in the container, exports that base with `mongodump --archive` and compresses the flow into VM-KIND. Do not fly `admin`, `config` or `local`; the Secrets and users of the installation must be kept separately. The output contains potentially sensitive data: save with restricted permits and encode it if it is transported or stored in another service. Maintaining the maintenance lock and stopping / waiting for producers who write in MongoDB to obtain a consistent logical cut; if a component is paused, record their original replica. The script does not stop scriptures by itself.

<a id="sincronizar-los-scripts-con-hetzner"></a>
#### Synchronize the scripts with Hetzner

**[VM-KIND]** First synchronize the tools versioned with the Hetzner operating directory. The engine installs regular files by means of a remote staging, publishes them with the permissions of each group and compares its SHA-256 with the checkout. The exact inventory, support files and independent profile of CI `sync-scripts` / `scripts-hetzner` are in [secrets-hetzner.md](../../deploy/secrets-hetzner.md#0-instalar-las-herramientas-del-repositorio-en-hetzner). The synchronization does not delete private files or old copies; review any inherited script before using it again.

`HETZNER_HOST`, `HETZNER_USER` and `HETZNER_KEY` must be defined in VM-KIND; `HETZNER_KEY` is the route to the private key. The SSH confidence saved on another team is not shared with this VM: before synchronizing, check that VM-KIND `~/.ssh/known_hosts` contains the previously verified 2222 port key. The engine uses `StrictHostKeyChecking=yes` and aborts if it does not exist or change.

```bash
cd /home/adminu/blockchain/tfm
bash scripts/ci/sync-operations-scripts.sh \
  --host "$HETZNER_HOST" \
  --user "$HETZNER_USER" \
  --port 2222 \
  --identity "$HETZNER_KEY" \
  --target-root /home/sysadmin/trust-news

ssh -i "$HETZNER_KEY" -p 2222 "$HETZNER_USER@$HETZNER_HOST" \
  'test -x /home/sysadmin/trust-news/scripts/k8s/backup-mongodb.sh &&
   test -x /home/sysadmin/trust-news/scripts/k8s/restore-mongodb.sh &&
   test -x /home/sysadmin/trust-news/scripts/k8s/backup-postgresql.sh &&
   test -x /home/sysadmin/trust-news/scripts/k8s/restore-postgresql.sh &&
   test -r /home/sysadmin/trust-news/scripts/k8s/backup-artifact.sh &&
   test -r /home/sysadmin/trust-news/scripts/k8s/postgresql-archive.sh &&
   test -x /home/sysadmin/trust-news/scripts/k8s/set-blockchain-mode.sh'
```

`apis-frontend-prod`'s `deploy` Job repeats this synchronization from its ephemeral checkout before modifying MongoDB or Kubernetes using `OPERATIONS_ROOT=/home/sysadmin/trust-news`. The independent profile allows you to install the scripts before preparing the Secrets, without waiting for the deploy. Install `backup-mongodb.sh` on the CX33 does not make an external copy created there: the backup of this procedure is run from VM-KIND and is kept outside the server.

**[VM-KIND with production context]** Create and validate the backup outside Hetzner:

```bash
mkdir -p -m 700 "$HOME/mongodb-release-backups"
backup_file="$HOME/mongodb-release-backups/pre-v0.0.13-$(date -u +%Y%m%dT%H%M%SZ).archive.gz"
scripts/k8s/backup-mongodb.sh --namespace infra --output "$backup_file"
scripts/k8s/restore-mongodb.sh --namespace infra --input "$backup_file"
```

The latest **only command validates** gzip, SHA-256, base name and destination; does not change data. Store `*.archive.gz`, `*.manifest` and `*.sha256` together, record route, hash, UTC time, SHA Git and external storage. Check that the backup was finished before turning off the server. An isolated restoration test is the strongest verification; the integrity check does not show that the entire application can start. Check the storage class of the PVC MongoDB: server snapshots do not include Cloud Volume Attachments.

Keycloak uses another PostgreSQL base. The synchronization inventory also
install `backup-postgresql.sh` and `restore-postgresql.sh`, which keep the
same three-way artifacts and have no mutation check. Run them from
an operator with K3s context and protected storage outside the server,
following [secrets-hetzner.md §6](../../deploy/secrets-hetzner.md#6-respaldo-de-keycloakpostgresql).
The MongoDB backup does not cover Keycloak.

To restore from **VM-KIND with production context**, keep the lock, stop the scriptures and choose a destination MongoDB with the same `MONGO_APP_DATABASE`. Test first in an isolated environment and review the base / target name shown by the command without `--apply`. The actual**erase operation removes the complete application base**, restores the file collections and indexes and recesses the application user with the destination pod secrets. Lose all post-backup scriptures; do not fuse data. Do not run it on an application of incompatible version or without an explicit recovery decision:

```bash
scripts/k8s/restore-mongodb.sh --namespace infra --input "$backup_file"
scripts/k8s/restore-mongodb.sh --namespace infra --input "$backup_file" --apply --replace-database
```

Do not use `init-mongodb-server.sh` as a restore step: it includes the realignment of collections and could remodify them. If the restore is interrupted after the deletion, keep the application blocked and repeat with a verified file or recover the isolated destination.

<a id="apagar-tomar-snapshot-y-arrancar-el-cx33"></a>
#### Turn off, take snapshot and start the CX33

After the MongoDB backup, keep the lock active and confirm that there are no ongoing orders or pending scriptures. Keep access to Hetzner Console; SSH will be interrupted when it is turned off. **[VM-KIND]**open the connection and**[HETZNER]** request the clean off:

```bash
ssh -i "$HETZNER_KEY" -p 2222 "$HETZNER_USER@$HETZNER_HOST"
sudo systemctl poweroff
```

The two lines represent consecutive steps: the second is executed **inside**of the meeting of the CX33. Wait in Hetzner Console the server to appear as**Off**; do not take the snapshot while it is shutdown. In the right project, open**Snapshot → Take Snapshot**, select the CX33 and describe it with a UTC date, SHA of Git and purpose `pre-v0.0.13`. Wait for the creation to end and the image to be available. Register your identifier outside the repository and activate the protection against erasing if used in this project. Only then will you re-turn on the**same server**from Console and wait for SSH and K3s are available. Hetzner [recommends turning off the server to ensure the consistency of the image](https://docs.hetzner.com/cloud/servers/backups-snapshots/faq/); the snapshot covers the server disk,**No.** The Cloud Volume Attachments. The logical backup of MongoDB It is still necessary to recover that base without rebuilding the entire disk.

Check the SSH identity against the previously trusted footprint; an unexpected host key requires research before continuing. Do not automatically accept a new print. Open **a new SSH session with came** and run `kubectl get nodes`, `kubectl get pods -A` and `kubectl get pvc -A`; the node must be `Ready` and the critical volumes and services recovered. Keep the lock during host update.

<a id="actualizar-paquetes-del-sistema-y-comprobar-el-endurecimiento"></a>
#### Update system packages and check hardening

**Observation after reboot reported by the operator (1 of November 2026, 15:18 UTC):**the welcome message identifies Ubuntu 24.04.4 LTS, Kernel `6.8.0-147-generic`, use of `/` of the 38,6 %, memory of 83 % and 5 %.**57 available updates**, an additional security update associated with ESM Apps disabled and offers Ubuntu 26.04.1 LTS. The operator reports that he took a snapshot; keep his identifier out of Git and check on Hetzner Console that it is finished and available, as well as if taken with the server off. The login confirms access to a session, but does not in itself demonstrate that K3s, the PVCthe SSH access per key and the firewall are recovered. This observation does not prove that it has been implemented `apt-get upgrade`the ESM update has been resolved and there is no logical backup of the ESM MongoDB.**Preflight of packages received after reboot:**`apt-get update` ended without errors; `apt-get -s upgrade` simulation proposes exactly**57 updates, no installation or removal and no retained**package. `/` has 44 GiB available from 75 GiB; `free -h` shows 3,5 GiB memory available and unused 8 GiB swap. The plan includes `netplan`, `cloud-init`, `iproute2` and `qemu-guest-agent` (access / network), `containerd` and `runc` (containers), and `gitlab-runner` / `gitlab-runner-helper-images` from**18.10.1 to 19.5.2**from the GitLab (CI) external repository. It is a simulation: the `Inst` and `Conf` lines do not show that they have been installed. The `pro security-status --esm-apps` output lists nine covered packages, but does not identify an pending ESM update; reconsult it after updating `ubuntu-pro-client` and refresh indices. The previous notice of the MOTD may be outdated.**[HETZNER]**In the SSH session, confirm distribution, kernel, real space and memory before updating packages. With the 83% memory observed, review `free -h` and capacity during operation. Use `apt` for Ubuntu 24.04.4; review the simulation and the retained packages before applying it, and attend to configuration changes, especially SSH and network.**Do not run `do-release-upgrade` to 26.04.1 or update K3s in this window**: require another plan and validation.

```bash
cat /etc/os-release
uname -r
df -h /
free -h
swapon --show
sudo apt-get update
sudo apt-get -s upgrade
apt list --upgradable
pro security-status --esm-apps
```

The major jump of GitLab Runner is out of this window. temporarily retain your two packages and check the result before updating the rest. Keep the current SSH session open and answer any questions about network configuration files or SSH; do not automatically replace the local configuration:

```bash
sudo apt-mark hold gitlab-runner gitlab-runner-helper-images
apt-mark showhold
sudo apt-get upgrade

apt list --upgradable
pro security-status --esm-apps

sudo sshd -t
sudo sshd -T | awk '$1=="port" || $1=="pubkeyauthentication" || $1=="passwordauthentication" || $1=="kbdinteractiveauthentication" || $1=="permitrootlogin" {print}'

systemctl is-active k3s gitlab-runner
kubectl get nodes
kubectl get pods -A
kubectl get pvc -A

if test -e /run/reboot-required; then
  cat /run/reboot-required.pkgs
else
  echo "reboot_not_required"
fi
```

The 57 packages are confirmed by the simulation, but the previous output does not prove their installation. After the change, it is normal for `apt list --upgradable` to continue to show `gitlab-runner` and `gitlab-runner-helper-images`; `apt-mark showhold` must confirm that both are still being held. Updating these packages to 19.5.2 requires a separate window with compatibility review, job test and explicit hold removal; do not run `apt-mark unhold` during this procedure. Check in GitLab that the runner is still available before starting the `build` Job. If `/run/reboot-required` exists, follow the next restart step and repeat the checks. `apt-get upgrade` without ESM Apps does not install an exclusive patch of that service; activation of Ubuntu Pro or an alternative requires a separate decision **if the new query confirms that it is still pendente**. [Ubuntu explains the MOTD's ESM notice](https://documentation.ubuntu.com/pro-client/en/latest/explanations/motd_messages/) and [how to interpret `pro security-status`](https://ubuntu.com/pro-client/docs/en/docs/explanations/how_to_interpret_the_security_status_command/).**Result observed on 1 November 2026:** 55 updates were installed without new or deleted packages; `gitlab-runner` and `gitlab-runner-helper-images` were held in 18.10.1. `pro security-status --esm-apps` did not show a specific pending ESM update. `sshd -t` finished correctly and the effective configuration returned 2222 port, enabled key authentication, password and keyboard interaction disabled and disenabled root access. K3s and GitLab Runner were `active`, the `Ready` node, all the ready pods and the nine PVC `Bound`. The visible rebeginnings of the pods correspond to the start of the host about 15 minutes before the reading, not to the deployment of v0.0.13.

The AppArmor update showed the `/var/lib/dpkg/info/apparmor.postinst: 148: [: Illegal number: yes` notice, although the package was finished and recharged the profiles. `/run/reboot-required.pkgs` returned `apparmor`, so this **update requires reboot before the pipeline**. After reboot, check further `systemctl is-active apparmor` and `sudo aa-status`; do not continue if AppArmor is inactive, there are profiles with error or `journalctl -b -p err` shows a related failure.**Result observed after reinitiation:**AppArmor, K3s and GitLab Runner are active; AppArmor loads its profiles and keeps container processes in enforce mode. `Ready`The nine of them. PVC follow `Bound`, the Runner's two packages continue to be held and the new SSH connection per key in the port 2222 works. However, the start**does not exceed the ordinary stability gate**: the kernel recorded multiple process OOM `geth` near 2 GiB, `news-chain` is in `CrashLoopBackOff` and the three validators appear `Unknown`. The Geth StatefulSet continue to want a replica each. This degradation belongs to the previous version; the ability to disable Blockchain is part of the candidate version and is not yet installed.**[HETZNER]** Collect the diagnosis without reboot or scaling components manually:

```bash
kubectl describe node trust-news-prod
kubectl top node
kubectl top pods -A --sort-by=memory
kubectl get pods -A -o wide
kubectl get events -A --sort-by='.lastTimestamp'
kubectl describe pod -n apis -l app=news-chain
kubectl logs -n apis deployment/news-chain --previous --tail=200
kubectl describe pod -n apis -l app=validate-worker
kubectl get statefulset -n blockchain
kubectl get pod -n blockchain -o custom-columns='NAME:.metadata.name,READY:.status.containerStatuses[0].ready,RESTARTS:.status.containerStatuses[0].restartCount,LAST_REASON:.status.containerStatuses[0].lastState.terminated.reason,LAST_EXIT:.status.containerStatuses[0].lastState.terminated.exitCode'
```

The observed OOM are cgroup and affect Geth; they do not in themselves amount to a global OOM of the node. Determine with `describe`, metrics and events which container reached its limit and why the validators were left `Unknown`, and keep the output as previous evidence. As the destination of this review is LIGHT with Blockchain `OFF`, do not extend memory or hide the failure with repeated rebeginnings.

**Do not yet run the full mode `BLOCKCHAIN_ENABLED=OFF scripts/k8s/set-blockchain-mode.sh`.** That mode and support `blockchain-mode` belong to the new version. The old pods do not interpret the new ConfigMap and do not provide for themselves the gate of new orders. During the entire transition, Cloudflare's maintenance lock must remain active and verified; it is the one that prevents external orders from entering the old version.

The pendant query is read-only and uses MongoDB of `infra`
with the base and collection declared in `news-handler-config`; does not require that
`news-handler` is available. The local file cannot be run by its
route in Hetzner; use the synchronized copy in the operating directory.

**[HETZNER]** Run and store the number obtained:

```bash
cd /home/sysadmin/trust-news
scripts/k8s/set-blockchain-mode.sh --check-pending
```

If you return a number greater than zero or cannot consult it, stop the transition and solve the pending orders with the previous Blockchain version. If you return zero and the diagnosis confirms that storage, MongoDB, Kafka, K3s and the runner are available, this degradation does not block the pipeline: the controlled deployment is the mechanism that installs the new functionality and removes the Geth load.

**Decision observed in this window:** the query found two orders and the operator authorized to cancel them. The `set-blockchain-mode.sh` copy in Hetzner was updated before the joint action was executed.

<a id="detener-el-runtime-blockchain-saturado"></a>
#### Stop the saturated runtime Blockchain

If Geth continues to saturate CPU or cause OOM before the pipeline, an early and reversible stop of the runtime is allowed. This action rechecks the pending orders and scale only `deployment/news-chain` and the StatefulSet `geth-bootnode`, `geth-miner` and `geth-rpc-endpoint` to zero. Keep your PVC, Kafka, MongoDB, Gateway, News Handler and LIGHT services.

Presumably: have completed the **VM-KIND → HETZNER**synchronization above and verify that the maintenance lock is still active. If the gate returns zero,**[HETZNER]**:

```bash
cd /home/sysadmin/trust-news
MAINTENANCE_LOCK_CONFIRMED=true scripts/k8s/set-blockchain-mode.sh --stop-chain-runtime

kubectl get deployment news-chain -n apis
kubectl get statefulset -n blockchain
kubectl get pods -n blockchain
kubectl top node
```

The action fails without explicit confirmation of the maintenance lock, if you cannot consult MongoDB or if you find outstanding Blockchain orders. The expected outcome after completion is zero replicas desired for `news-chain` and the three StatefulSet, disappearance of the Geth pods and CPU / memory descent. Do not delete data or PVC. Skaffold and the new version's new version's engine OFF will re-declare the state during the pipeline.

For the current decision to cancel the two orders, **[HETZNER]** run the joint action after resynchronizing the script:

```bash
cd /home/sysadmin/trust-news
CANCEL_PENDING_CONFIRMED=true \
MAINTENANCE_LOCK_CONFIRMED=true \
scripts/k8s/set-blockchain-mode.sh --cancel-pending-and-stop-chain

scripts/k8s/set-blockchain-mode.sh --check-pending
kubectl get deployment news-chain -n apis
kubectl get statefulset -n blockchain
kubectl get pods -n blockchain
kubectl top node
```

Action does not erase orders. Change only the current Blockchain orders to `FAILED`, put `validators_pending=0` and save `cancellation.code=BLOCKCHAIN_DISABLED_BY_OPERATOR`, motif, previous status and UTC date. Then check the gate again, scale the runtime to zero and repeat the check. The final end of the gate must be zero.

**Result observed:** the action cancelled two orders, one from `VALIDATION_PENDING` and one from `BLOCKCHAIN_PENDING`; climbed `deployment/news-chain` and the StatefulSets `geth-bootnode`, `geth-miner` and `geth-rpc-endpoint`; and ended after again checking that there was no pending. The later reading of all the namespaces no longer showed `news-chain` and `blockchain` pods. All the remaining pods appeared `Running/Ready`, including the three validators. Do not register the order identifiers in Git.

<a id="verificar-la-parada-y-preparar-el-commit"></a>
#### Check the stop and prepare the commit

**[HETZNER]** Confirm the desired state and that reduced the pressure from the node:

```bash
cd /home/sysadmin/trust-news
scripts/k8s/set-blockchain-mode.sh --check-pending
kubectl get deployment news-chain -n apis -o custom-columns='NAME:.metadata.name,DESIRED:.spec.replicas,READY:.status.readyReplicas'
kubectl get statefulset -n blockchain -o custom-columns='NAME:.metadata.name,DESIRED:.spec.replicas,READY:.status.readyReplicas'
kubectl get pods -n blockchain
kubectl top node
kubectl get events -A --sort-by='.lastTimestamp' | tail -40
```

In the copy run during this window, a correct gate with zero pending work does not print the number and ends without error after the container selection notice. The local version is corrected to display `Pending blockchain orders: 0` in future synchronizations. `news-chain` and the three StatefulSet should show `DESIRED=0`; no Blockchain pod should remain; and no new OOM should appear after the stop.

**Result observed:** the gate ended without error, `news-chain` and the three StatefulSet showed `DESIRED=0`, and there was no left any Pod resource in the namespace `blockchain`. The node dropped to 191 millicores / 4% CPU and 3624 MiB / 46% memory. The `BackOff` events of Geth and `news-chain` are pre-scaling; the subsequent events record `ScalingReplicaSet`, `Killing` and `SuccessfulDelete` about two minutes before reading. The Loki and Keycloak test failures belong to the previous start and both pods currently appear `Running/Ready`.

The only subsequent warning is `DNSConfigForming` in CoreDNS: the host delivered more nameservers than the admitted ones and Kubernetes omitted some. It does not show a DNS failure on its own, but it must be checked before the pipeline.

<a id="validar-dns-y-ausencia-de-nuevos-oom"></a>
#### Validar DNS and absence of new OOM

**[HETZNER]** Run a DNS query from a temporary pod and check the kernel from the stop:

```bash
kubectl delete pod dns-check -n default --ignore-not-found
kubectl run dns-check -n default --image=busybox:1.36 --restart=Never \
  --command -- sh -c 'nslookup kubernetes.default.svc.cluster.local && nslookup kafka.infra.svc.cluster.local && nslookup mongodb.infra.svc.cluster.local'
kubectl wait -n default --for=jsonpath='{.status.phase}'=Succeeded pod/dns-check --timeout=60s
kubectl logs -n default pod/dns-check
kubectl delete pod dns-check -n default
sudo journalctl -k --since '10 minutes ago' --no-pager | grep -Ei 'oom|out of memory|killed process' || echo no_new_kernel_oom
```

The three queries must return the cluster addresses, the pod should end in `Succeeded` and the journal should not contain a post-stop OOM. If resolution fails, keep the maintenance lock and review `/etc/resolv.conf` and `resolv-conf` K3s settings before the pipeline. If you go on, go back to **VM-KIND**, review all outstanding changes - including the new `scripts/ci/sync-remote-files.sh` -, run local validations and create / publish the candidate commit. The CI can only use content included in that commit.**Result observed:** the temporary pod ended in `Succeeded` and the consultations to `kubernetes.default.svc.cluster.local`, `kafka.infra.svc.cluster.local` and `mongodb.infra.svc.cluster.local` returned internal directions of the cluster by CoreDNS (`10.43.0.10`). The pod was removed at the end and the journal returned `no_new_kernel_oom`. The previous `DNSConfigForming` warning is not preventing resolution within the cluster and no new OOM has occurred since the Geth stop.

<a id="revisar-y-publicar-el-commit-candidato-desde-vm-kind"></a>
#### Review and publish the candidate commission from VM-KIND

**[VM-KIND]** Review and publish without forcing the push:

```bash
cd /home/adminu/blockchain/tfm
bash -n scripts/k8s/set-blockchain-mode.sh scripts/ci/sync-remote-files.sh
git status --short
git diff --check
git diff -- .gitlab-ci.yml docs/deploy/main-posttfm-hetzner-smart-light.md scripts/k8s/set-blockchain-mode.sh scripts/ci/sync-remote-files.sh
git add .gitlab-ci.yml \
  docs/deploy/main-posttfm-hetzner-smart-light.md \
  scripts/k8s/set-blockchain-mode.sh \
  scripts/ci/sync-remote-files.sh
git diff --cached --check
git status --short
git commit -m "Add controlled LIGHT deployment transition"
git push gitlab postTFM
```

**Result observed:** the candidate commission was published in GitLab and GitHub. The local checkout was clean in the `postTFM` branch, with `HEAD` and `origin/postTFM` in `ad40321369bfd901022df19995369d719c65ba3a` (`ad40321`, `previa a deploy`).

<a id="preflight-de-secrets-en-hetzner"></a>
#### Preflight de Secrets in Hetzner

The repository verifies a single engine for this control: [check_configured_secrets.sh](../../../scripts/check_configured_secrets.sh). **GitLab automatically runs it on the preflight job before `deploy`** using the Kubernetes tunnel of the job and the check out of that SHA. It is also repeated at the beginning of the `deploy` Job; a failed result stops the pipeline before modifying resources.

If a manual check is required, run from a `postTFM` checkout in the candidate SHA, with `kubectl` pointing to K3s of Hetzner and from the root of the repository. Never copy the isolated script: use the S03 inventory and its common verifier.

```bash
PROFILE=infra-prod bash scripts/check_configured_secrets.sh --phase infra
PROFILE=apis-frontend-prod bash scripts/check_configured_secrets.sh --phase apis
```

Run each phase immediately before the relevant profile: `infra` before `infra-prod`; after reconciling Keycloak and creating the Client Secrets, `apis` before `apis-frontend-prod`. The `infra` phase CA and TLS of Keycloak and the Secret S07a of the broker; it does not yet require `apis/s07a-kafka-ca`, which is created when applying the APIs overlay. The `apis` phase validates the clients, CA and S03 service certificates; both Secrets S07a and the equality of their CA; and the API, MongoDB and validators keys consumed by the profile. The engine checks presence, non-empty values and placeholders; for Kafka valid also, SAN, use `serverAuth`, PKCS12, password and chain against the CA of the broker. Don't print values. `EXA_API_KEY` and `API_KEY_PROVIDER` are consumer-based alternatives. The preflight does not check that the provider accepts the key or its quota / budget.

If any of the phases fail, do not run `deploy`: provide or correct the Secrets with the private [§ 3 of productive secrets](../../deploy/skaffold-server.md#3-secrets-productivos) procedures, repeat the corresponding preflight and demand `Preflight de Secrets OK`.

If it has been approved that Source Router shares the same validated credentials of Generate Assertions and Evidence Search, **[HETZNER]** can be created `source-router-enc` copying the data encoded between Secrets, without decoding, printing or storing them on disk:

```bash
set +x
copy_status=0
openrouter_b64="$(kubectl get secret api-keys -n apis -o jsonpath='{.data.OPENROUTER_API_KEY}')"
search_key=EXA_API_KEY
search_b64="$(kubectl get secret search-secret -n apis -o jsonpath='{.data.EXA_API_KEY}')"
if [ -z "$search_b64" ]; then
  search_key=API_KEY_PROVIDER
  search_b64="$(kubectl get secret search-secret -n apis -o jsonpath='{.data.API_KEY_PROVIDER}')"
fi

if [ -z "$openrouter_b64" ] || [ -z "$search_b64" ]; then
  echo "ERROR: no se pueden reutilizar las credenciales de origen" >&2
  copy_status=1
else
  cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: Secret
metadata:
  name: source-router-enc
  namespace: apis
type: Opaque
data:
  OPENROUTER_API_KEY: ${openrouter_b64}
  ${search_key}: ${search_b64}
EOF
fi
unset openrouter_b64 search_b64 search_key
test "$copy_status" -eq 0
```

If Source Router must have its own credentials, quotation or traceability, do not reuse the above: create `source-router-enc` from the private file described in step 2. In both cases, repeat **Tall**the preflight and demand the only final `Preflight de Secrets OK` result. Do not run the pipeline with a failure even if the interactive shell has returned to the prompt.**Result previously reported by the operator:** passed the previous preflight for `source-router-enc` (OpenRouter and Exa / API_KEY_PROVIDER), `api-keys`, `search-secret`, `mongodb-app-secret` and the three Validators Secrets. This result does not include the S03 / S07a checks that now run the integrated engine; repeat the `infra` and `apis` phases in the SHA candidate. The previous validation of keys also does not prove acceptance of the provider, quota or budget. The previous blockade due to the absence of `source-router-enc` had been resolved in that execution.

<a id="comprobar-el-sha-y-ejecutar-el-pipeline-de-gitlab"></a>
#### Check the SHA and run the GitLab pipeline

In GitLab, open the `postTFM` branch pipeline and check before running `build` or `deploy` that exactly shows the `ad40321369bfd901022df19995369d719c65ba3a` commit. Keep `PROFILE=apis-frontend-prod`, set `BLOCKCHAIN_ENABLED=OFF` and keep the maintenance lock active throughout the pipeline. If the SHA does not match, do not run the jobs and review the selected branch and the origin of the pipeline.

The Job Production sequence for `BLOCKCHAIN_ENABLED=OFF` should be:

1. With the active maintenance lock, see that there are no Blockchain orders pending.
2. Run `set-blockchain-mode.sh --prepare-off`. This action only creates or updates `blockchain-mode=false`; it does not restart the old deploments.
3. Unfold with Skaffold the new `news-handler`, validators and `gateway`, which already consume `blockchain-mode` and start in LIGHT mode.
4. Run the complete engine after deployment. This reinitiates new consumers and `news-chain` scale and the StatefulSet Geth to zero.

The CI contains this sequence and runs the following command within **GITLAB-RUNNER**, from the ephemeral checkout of the commit and with its tunnel to K3s. It is not a command that the operator must now run in VM-KIND or Hetzner:

```bash
BLOCKCHAIN_ENABLED=OFF scripts/k8s/set-blockchain-mode.sh
```

This step is only valid when the images and manifestations of the candidate version have already been deployed. It preserves Kafka and LIGHT services, reinitiates new consumers of `blockchain-mode` and scale `news-chain` and Geth to zero. After the job, repeat from HETZNER the check of pods and events: LIGHT validators must be left `Running/Ready`, `news-chain` and StatefulSet Geth must have zero desired replicas, and no new Geth OOM should appear. Only then will the maintenance lock be removed following the subsequent verifications of this guide.

Check the expected effective result: **`port 2222`, `pubkeyauthentication yes`, `passwordauthentication no`, `kbdinteractiveauthentication no` and `permitrootlogin no`**. If `Match` rules exist in `sshd_config`, repeat `sshd -T -C` with real user, host and source address: the global outcome may not represent the policy of that connection. Keep the session open while testing**another**connection with the key authorized from VM-KIND. Test also without key from another terminal: it must be rejected without offering password login or interactive keyboard; if a password prompt appears, cancel it and stop the deployment. An existing or correct `sshd -t` session does not on its own prove that the new access continues to work. [Ubuntu documents the effective order of `sshd_config` and the pre-start check](https://ubuntu.com/server/docs/how-to/security/openssh-server/).**[VM-KIND]** Run the connection tests against Hetzner:

```bash
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -i "$HETZNER_KEY" -p 2222 "$HETZNER_USER@$HETZNER_HOST" 'id -un'
ssh -o PubkeyAuthentication=no -o PreferredAuthentications=password,keyboard-interactive -o NumberOfPasswordPrompts=1 -p 2222 "$HETZNER_USER@$HETZNER_HOST" true
```

The second test must end with a denied authentication; **do not enter a passing** if requested. Check if `apt list --upgradable` leaves packages pending and solve them or document the reason before continuing. Also check the CX33: `2222/tcp` firewall in Hetzner, only from the authorized administrative / runner origins, `443/tcp` only from verified Cloudflare ranges and `22/tcp`, `80/tcp`, `6443/tcp` and internal ports closed from the Internet. In the host, review `sudo ss -lntp` and the firewall rules you really use (`ufw` / `nftables`); a list of sockets does not replace the test from an external network. Confirm that API K3s is only reached by the SSH tunnel of the [guide K3s](../../deploy/skaffold-server.md#2-accesses-and-variables) and that Cloudflare retains lock and mTLS.

If `/run/reboot-required` exists, run `sudo systemctl reboot` during this window and wait for the CX33 to return. In this execution there is and points out `apparmor`; the reboot is mandatory. Then repeat **todas**the SSH, firewall, node, pods and PVC checks.**[HETZNER]** Run:

```bash
systemctl is-active apparmor k3s gitlab-runner
sudo aa-status
sudo journalctl -b -p err --no-pager
apt-mark showhold
apt list --upgradable
```

Register system version, kernel, updated packages, snapshot and results, without credentials or prints in Git. **Do not start the display pipeline** if AppArmor / K3s, MongoDB, Kafka, Runner or PVC are not available; if access by key was altered; if login was enabled without key; if the port exposure changed; if the snapshot is not available; or if there are Blockchain orders pending. The already identified degraded state of Geth, `news-chain` and the old validators is the controlled exception: with zero pending and active maintenance lock, the pipeline installs the OFF mode that must recover it. Solve any other problem with the active lock and access of Console; a complete version of the snapshot overwrites the changes to the disk after its capture.

<a id="4-construir-y-desplegar-desde-gitlab"></a>
### 4. Build and deploy from GitLab

In GitLab, `Build > Pipelines > Run pipeline`, branch `postTFM`, explicit variables:

```dotenv
PROFILE=apis-frontend-prod
BLOCKCHAIN_ENABLED=OFF
```

Run / Wait `build` and check that `build.json` belongs to the SHA the chosen job; `deploy` requires that file even though `needs: build` be optional. Wait for the preflight to pass TLS. **Before you launch `deploy`, confirm the point 3 complete: backup MongoDB, off and snapshot available, host update and security /K3s**. At the beginning, the GITLAB-RUNNER checkout installs and verifies the versions of the SHA of the operational scripts and their support files in `OPERATIONS_ROOT` of Hetzner. Then realises MongoDB, check the pending orders and prepare `blockchain-mode=false` without reboot the old pods. Skaffold apply the images and the engine runs the complete deactivation with the new code: restart its consumers and scale Geth /`news-chain` At zero. Finally, rollouts are checked, `/gui` and reconciliation Keycloak. Do not replace this process with patches `kubectl apply` or `helm upgrade` manuals.

If the jump includes the initial migration from Traefik to `/gui` and is not yet applied in the destination, follow the controlled sequence of the enabled lock runbook: separate `PROFILE=traefik-prod` pipeline, validation, and **after**`apis-frontend-prod`. If Traefik `/gui` already exists and did not change, do not unnecessarily redeplete `traefik-prod`. For a new installation, run infrastructure profiles first according to the runbook, each in separate pipeline.**Result reported by the operator:** deployment completed correctly. No job outputs or the SHA of the pipeline were shared here. The subsequent K3s checks are recorded in step 5.

<a id="5-verificar-el-estado-efectivo-no-solo-los-manifiestos"></a>
### 5. Verify the effective state, not just the manifests

**First reported check:**`kubectl get pods --all-namespaces` showed all the pops listed in `Running` and Ready. Evidence Search had two `1/1` pods; Source Router, Gateway, News Handler, Generate Assertions, the three validators and front also appeared `1/1`, without rebeginning in their current ages. The old `infra` and `kube-system` pods showed 26-hour rebeginnings, with no current flaws in that output. This list did not report any desired replicas or ConfigMaps; the subsequent check that completes the step is recorded below.**Result reported by the operator:**the Rollouts of Evidence Search, Source Router, News Handler, Gateway and front ended correctly. The ConfigMap reports `SMART` for Evidence Search and `false` for Blockchain; the Evidence Search Deployment is `2/2`, `news-chain` is `0/0` and the StatefulSet `geth-bootnode`, `geth-miner` and `geth-rpc-endpoint` have zero ready replicas. Both of the PCs of Evidence Search report `SMART` in their surroundings. With these outputs, the 5 step is verified.**[HETZNER]** With the local host K3s, after the pipeline:

```bash
kubectl rollout status deployment/evidence-search -n apis --timeout=180s
kubectl rollout status deployment/source-router -n apis --timeout=180s
kubectl rollout status deployment/news-handler -n apis --timeout=180s
kubectl rollout status deployment/gateway -n apis --timeout=180s
kubectl rollout status deployment/frontend-web -n frontend --timeout=180s
kubectl get cm evidence-search-config -n apis -o jsonpath='{.data.EVIDENCE_EXTRACTION_MODE}{"\n"}'
kubectl get cm blockchain-mode -n apis -o jsonpath='{.data.BLOCKCHAIN_ENABLED}{"\n"}'
kubectl get deployment evidence-search -n apis -o jsonpath='{.status.readyReplicas}{"/"}{.spec.replicas}{"\n"}'
kubectl get deployment news-chain -n apis --ignore-not-found
kubectl get statefulset -n blockchain
```

The expected outcome for this release is SMART, `false`, `2/2` Evidence Search and zero desired replicas of `news-chain` and the existing StatefulSet Geth. Check **each pod** from Evidence Search, because `envFrom` is read when starting:

```bash
for pod in $(kubectl get pod -n apis -l app=evidence-search -o name); do
  printf '%s: ' "$pod"
  kubectl exec -n apis "$pod" -- printenv EVIDENCE_EXTRACTION_MODE
done
kubectl get ingress frontend-ingress -n frontend
kubectl get middleware frontend-strip-gui -n frontend
```

If SHA, ConfigMap and pod discrete, stop acceptance and diagnose the rollout; do not take the chosen mode for active. Resume any paused producer for MongoDB copy with its original replicas and check it before the functional test. Review the errors of the plutonium and the metrics of Search / HTTP, citable sources, latency and cost. Green `/health` does not credit documentary recovery or correct verdicts.

<a id="6-validar-por-el-borde-real-y-tomar-la-decisión"></a>
### 6. Valid by the real edge and make the decision

**State reported by the operator:** the maintenance lock is disabled during a GUI test window. Confirm in Cloudflare that the temporary general mTLS and the administrative rule are still active; when the lock is completed, return the lock to the agreed operating status and record the result. A functional test from the outside requires the lock to allow the pass and the customer to submit a valid mTLS certificate.

<a id="comprobación-externa-de-seguridad-durante-la-ventana"></a>
#### External security check during window

The [2 external evaluation report](../../deploy/assermetry-external-pentest-2026-11-02.md) expands the routing, methods, CORS, TLS and headers tests, with their scope and pending work.

**2026-11-02, 18:49–18:51 UTC.** From VM-KIND, read-only requests were sent to the public domain, without a client certificate or JWT and without following redirections. HTTPS responses came from Cloudflare and the server certificate verification was completed correctly. No credentials or orders were sent.

| Verification | Result observed | scope of conclusion |
| --- | --- | --- |
| `GET /` and `GET /gui` | `302` a `https://assermetry.com/gui/` | It matches the documented Single Redirects, which can be run before the WAF. |
| `GET /gui/`, discovery OIDC, `/backend/auth/is-admin` | `403` | Without a client certificate, these routes are not accessed; the HTTP code alone does not identify the exact rule. |
| `GET /auth/admin/`, `/backend/admin/llm`, `/backend/openapi.json`, `/backend/docs`, `/.git/config` | `403` | They were not exposed to this test without a certificate. It takes attribution in Cloudflare Security Events to demonstrate each permanent rule. |
| `GET http://assermetry.com/gui/` | `403` of Cloudflare, without HTTPS redirection | It did not serve the HTTP application content in this route; it separately checked the expected redirection policy. |
| TLS 1.0 / 1.1 | The negotiation failed | The edge rejected these versions from this client. |
| TLS 1.2 / 1.3 | Correct negotiation, valid server certificate and `403` response | The TLS transport was confirmed; the `403` corresponds to a later HTTP control. |

In the inspected `302` and `403` responses, `Strict-Transport-Security` did not appear; this does not determine whether the header is added to the `200` with certified responses. The operator must check in Cloudflare Security Events what rule produced the `403`, and prove with valid customer certificate that the GUI / OIDC work while the same uncertified routs remain blocked. With a certificate but without JWT, check that Gateway rejects a protected route; check also the administrative access with and without role. The effective configuration of the Hetzner firewall and the direct origin have not been tested.

**Functional test reported by GUI capture:**from `https://assermetry.com/gui/` is displayed a protected session and a order in LIGHT mode marked `Completada`, with 5/5 stages and 9/9 validation responses. The screen shows `Mixta` and, in the summary of statements, one confirmed and two rejected. The validator response counter shows three confirmed, five rejected and one non-conclusive; they are different aggregations in the interface. The last visible update is `02/11/2026, 19:52`. This capture shows that the GUI flow reached a terminal result by the public domain; it does not allow to check the mTLS certificate presented, the attribution of Cloudflare rules, the sources of the evidence tab, the factual accuracy and the isolation between users. The order identifier and the Git capture user name are not recorded.**Second capture, tab evidence of the same order:**the three decisions added are `TRUE` for Spain (> 49 million inhabitants in 2025), `FALSE` for Germany (annual negative inflation in 2025) and `FALSE` for France (100% renewable electricity in 2025). The visible votes are 3 `TRUE`; 2 `FALSE` and 1 `UNKNOWN`; and 3 `FALSE`, respectively. The German `UNKNOWN` vote reports that Evidence Search did not deliver ciable contexts and that the LLM was not called for such validation. It is an explicit abstention within a completed order, not a visible technical failure of the whole order; it requires to review traces and documentary coverage before extrapolating quality. As an independent contrast to the facts, [INE](https://www.ine.es/dyngs/Prensa/es/CensoVariables2025.html) published 49.128.297 inhabitants to 1 January 2025; [Destatis](https://www.destatis.de/EN/Press/2026/01/PE26_019_611.html) reported positive inflation of 2,2% on average per year and 1,8% per year in December; [RTE](https://analysesetdonnees.rte-france.com/en/annual-review-2025/generation) reported a renewable 27% and a nuclear 68,1% in the French generation of 2025. The three decisions in this sample are in line with these official sources. The capture teaches names and extracts, but does not itself credit URL, date, document identity or exact correspondence of each citation; open `Verificación con fuentes` and review the links and fragments of each validator before closing the traceability.**Operator's subsequent confirmation:**verification with sources of this order has been validated. It is recorded as a manual check reported by the operator, without a copy of the links or fragments of the interface in this document. The abstention of a validator due to the lack of citable contexts remains a cover of this execution; the acceptance of the corpus and the remaining safety tests are evaluated separately.**Conflict of methods confirmed in the expression communicated by the operator:** the rule of Cloudflare matches any `PUT` to `/backend` and its subrouts, including `/backend/admin/llm/components/{component}` and `/backend/admin/llm/validators/{validator_id}`. Gateway declares these methods and the GUI uses them to apply LLM configuration changes. If the rule is enabled with `Block` action, those updates will be blocked in Cloudflare. Confirm action, status and possible exceptions in Cloudflare; adjust the policy to allow only the necessary administrative `PUT` with mTLS, JWT and role before giving the LLM console per operative. The previous requests without a certificate do not verify the production effect of this rule.

With the lock in the agreed state and a temporary certificate authorized, check `https://assermetry.com/gui/`, resources, login / logout, canonical OIDC issue, Gateway with / without JWT, absence of Swagger / OpenAPI public and isolation of administrative routs. Run an LIGHT order from the GUI; check that BLOCKCHAIN is not offered or rejected for new orders, and that the final response has traceable sources / citations. Check from another network. Direct access to `port-forward` only helps diagnosis: does not test Cloudflare, Traefik or mTLS.

**[VM-KIND]**Run a published LIGHT campaign on the official corpus with authorized test, cougar and window credentials, following [evaluation.md](../../tests/evaluation.md); `--publish` consumes suppliers. The documented runner does not in itself implement an mTLS client certificate, so**no** uses `--no-verify-tls` as a production shortcut or claim that a tunnel execution is equivalent to edge-proof. Prepare a test access that preserves TLS / mTLS or complete that runner capacity before crediting the E2E by the edge. Save SHA, image, case hashes, validator settings, report and no secret errors.

To claim that one mode exceeds the other, run cold and matched campaigns in a comparable review / configuration, one by mode, and use `evaluation.pipeline.compare_modes` according to [the plan of the engine](../../architecture/designs/evidence-retrieval-engine-plan.md#2026-10-28--subfase-4a-comparador-de-campañas). Set model, temperature, configuration version and gold; compare citable source coverage, accuracy, disagreements / abstentions, `freshness_status`, p50 / p95, calls and cost. The local campaigns of the 31-10 and 01-11 are evidence of an observed regression, not a closed causal comparison. With the current ConfigMap `provider_extract` will follow to zero; evaluating it requires a separate versioned change.

**GO for controlled deployment:**SHA clean and correct artifacts, full external backup MongoDB, available CX33 snapshot, validated host update, SSH access only by key, proven firewall / K3s, accepted migration with recovery, authorized CI, green rollouts, SMART and OFF observed in all relevant pods, functional edge and LIGHT.**NO GO to remove v0.0.13 from Deploying or publish it:** P1 without resolution or without formal postponement, unapproved corpus, verdicts / unacceptable sources or evidence required in unaccredited [detail of v0.0.13](../../releases/v0.0.13.md).

<a id="7-fallo-y-reversión"></a>
### 7. Fault and reversal

If you fail before `skaffold deploy`, keep the state and diagnose realignment / gate; do not relaunch blind. If you fail later, identify what changed (MongoDB, images, mode, front, innings, Keycloak) before you reverse. Job `rollback` is not enough to restore all the change and its access to the cluster must be verified. Any change between SMART and DIRECT or images should be made with a versioned commit / configuration and the protected pipeline, unless exceptional recovery is authorized; **no** recover old collections on a new application without checking compatibility. Keep the lock if the edge is inconsistent and record the final state of mTLS / Cloudflare.

Back to the previous tag / commit and restore **solo**MongoDB allows you to recover code, manifests and that base if there are also reconstructed images, Secrets and compatible configuration.**It does not reconstruct the entire**: Keycloak system by itself, using another PostgreSQL base with PVC, Kafka / IPFS and other components have their own status; certificates, credentials, Cloudflare rules, external configuration and content of other PVC are not in Git or in this file. For complete reconstruction, inventory and copies of these states, set version and a tested restore are needed in an isolated cluster. For a roll back of this release, keep the same temporary cut between code and data and validate the contracts between services before opening traffic.

Only after validating Hetzner and meeting the Deploying output gate in [detail of v0.0.13](../../releases/v0.0.13.md): update the [issues.md](../../issues.md) evidence, reconcile `postTFM` with `origin/main`'s exclusive commitments, promote by PR / MR to `main` in both remote and create the [gitlab-github-release-workflow.md](../../deploy/gitlab-github-release-workflow.md#6-release) label. The documentary scope is closed, but no work commission is labeled for the mere fact that the pipeline is finished.
