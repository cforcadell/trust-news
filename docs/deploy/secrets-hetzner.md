<a id="secrets-y-certificados-para-hetznerk3s"></a>
# Secrets and certificates for Hetzner / K3s

This guide compares the `create-secrets.sh` used on the server with the Secrets contracts of the kind overlay and the `infra-prod` and `apis-frontend-prod` profiles. The Secrets are prepared before reconciling each profile. The script uses `kubectl apply`; it does not remove the active Secret before updating it.

The values, private keys and `.env` files remain in the private `~/trust-news/secrets/` directory of host Hetzner, which has no checkout Git. In the development repository, `/secrets/` is excluded by `.gitignore`. Do not reuse the CA or kind certificates. The internal CA S03 / Kafka is different from the public certificate Cloudflare Origin CA.

<a id="qué-cubría-el-script-anterior-y-qué-faltaba"></a>
## What was covered by the previous script and what was missing

| Namespace | It was already in the server script. | No additional for current profiles |
| --- | --- | --- |
| `infra` | `mongodb-secret`, `keycloak-admin-secret`, `keycloak-db-secret`, `mongo-express-secret` | `s03-internal-ca`, `s03-tls-keycloak`, `s07a-kafka-broker` |
| `apis` | `validator-secret-{1,2,3}`, `api-keys`, `news-chain-secrets`, `news-handler-secrets`, `gate-config`, `mongodb-secret`, `search-secret`, `mongodb-app-secret`, `source-router-enc` | `s03-internal-ca`, nine `s03-tls-*`, seven `s03-client-*`, `s07a-kafka-ca` |
| `blockchain` | `ethereum-secrets` | None for the Secret of Credentials. `ethereum-keystores` is applied as a manifest of the overlay blockchain, not created by this script. Only deploy blockchain when authorized and their credentials are in the environment. |
| `kube-system` | `trustnews-origin-tls` | None; the certificate and the Cloudflare Origin key are independent of S03 / Kafka. |
| `frontend` | Nothing on the script glued | `gitlab-pull-secret` is managed separately, if the namespace front needs to download private images. See § 3.4 of [skaffold-server.md](skaffold-server.md#34-pull-secret). |

The nine TLS Secrets of `apis` are for inventory services: `gateway`, `admin-service`, `news-handler`, `generate-asertions`, `source-router`, `evidence-search` and `validate-service-{1,2,3}`. The seven S03 Secrets of the client are `s03-client-assermetry-{gateway,admin,news-handler,generate,source-router,evidence-search,validator}`. A single Secret `validator` serves the three workers.

Kind also generates `infra/keycloak-tls-secret` with its local certificate. Hetzner should not copy it: the internal TLS of Keycloak uses `infra/s03-tls-keycloak`; the public TLS of Traefik uses `kube-system/trustnews-origin-tls` separately.

`gate-config`, `news-handler-secrets` and `mongodb-secret` of `apis` are kept in the script for compatibility with existing operating files. The verification of the current Preflight application secrets requires `source-router-enc`, `api-keys`, `search-secret`, `mongodb-app-secret` and `validator-secret-{1,2,3}`; do not remove the others without first reviewing the manifests and use of this environment.

<a id="0-instalar-las-herramientas-del-repositorio-en-hetzner"></a>
## 0. Install the repository tools in Hetzner

The operating profile of GitLab `PIPELINE_ACTION=sync-scripts`, `PROFILE=scripts-hetzner` copy from **the SHA of the pipeline** al host `~/trust-news` of the SSH user. The job is manual; does not require that K3s is started, does not run Skaffold nor creates Secrets. Reuse `scripts/ci/sync-remote-files.sh`, which requires known host key, installs each atomic replacement file and checks SHA-256. The normal deployment `apis-frontend-prod` runs the same inventory before the rollout.

| route in Hetzner | Versioned files installed | Uso |
| --- | --- | --- |
| `scripts/` | `check_configured_secrets.sh`, `create-secrets.sh`, `print-secrets-parameters.sh` | Check Secrets in kind or K3s; create Secrets only in K3s; list parameter names without values |
| `scripts/security/` | `check_s03_configured_secrets.sh`, `migrate_s03_owners.py`, `provision_s03_gui_user.py`, `provision_s03_integration.py`, `provision_s03_organization.py`, `manage_s03.py`, `inspect_s03.py`, `reconcile_s03_keycloak.py` | Check S03, migrate owners' associations, manage GUI users and OAuth / organizations integration with quotas and check their inventories from the TUI ASCII |
| `scripts/k8s/` | `backup-mongodb.sh`, `restore-mongodb.sh`, `backup-postgresql.sh`, `restore-postgresql.sh`, its common modules `backup-artifact.sh` and `postgresql-archive.sh`, `set-blockchain-mode.sh`, `start-k3s-cluster.sh`, `stop-k3s-cluster.sh`, `scale_env.sh` | K3s operation; backup / restore also run from an operator with access to Kubernetes, preferably off-server to keep back off-node |
| `scripts/k8s/infra/` | `reconcile-keycloak-web-prod.sh` | Reconciliation of the web client and maintenance of the shared audience scope; `sync-scripts` just install the file and don't run it |
| `docs/security/` | `s03-local-services.json`, `s03-keycloak-clients.json`, `s03-owner-migration.json`, `s03-gui-user-provisioning.md`, `s03-api-integrations.md` | Inventory and non-secret S03 configuration, more web user management instructions and API integrations |
| `k8s/infra/kafka/` | `kafdrop.properties` | Configuration without credentials included in `infra/s07a-kafka-broker` |
| `secrets/`, `secrets/pkis/` and `secrets/clients/` | No file | Private `0700` directories created if missing; `pkis/` hosts CA, certificates, keys and PKCS12, and `clients/` `.env` S03 of **host** |

The profile does not synchronize `.env`, `.pem`, `.p12`, `.crt`, `.key`, backups, `secrets/old/` or `scripts/old/`; it does not delete previous files either. The `.env` are still in `~/trust-news/secrets/`. S03 customers are saved in `~/trust-news/secrets/clients/` and `create-secrets.sh` to change that route with `S03_CLIENTS_DIR`. The internal PKI files S03 / Kafka must be placed **manualmente**in `~/trust-news/secrets/pkis/` with restricted access. In particular, move `tls-keycloak.crt` and `tls-keycloak.key` there before `--phase infra`. By decision of the operator, the certificate and the**Cloudflare Origin** key remain in `$HOME/trustnews-origin-ca/`; `--phase edge` keeps that independent route.

From a local copy of the repo you can also install exactly the same inventory, without opening a pipeline:

```bash
bash scripts/ci/sync-operations-scripts.sh \
  --host "$HETZNER_HOST" --user "$HETZNER_USER" --port 2222 \
  --identity "$HETZNER_KEY" --known-hosts "$HOME/.ssh/known_hosts" \
  --target-root /home/sysadmin/trust-news
```

In Hetzner, run from `~/trust-news`; both vouchers and the creator search for `docs/security/s03-local-services.json` from the installed route. `scripts/check_configured_secrets.sh --phase infra|apis` also serves in kind from the repo, always after the Secrets exist. `create-secrets.sh` consumes private host files and points to the active Kubernetes context: check `kubectl config current-context` before invoking it. Start, stop and scale are reserved for K3s; copy the scripts does not run them.

<a id="1-preparar-una-pki-interna-nueva"></a>
## 1. Prepare a new internal PKI

Do it once for the environment. If there is already a S03 / Kafka CA used by services, **reutilizala**: do not execute CA creation or replace only a few certificates. A rotation must be planned as a coordinated change and keep material for rollback.

The example generates CA and service certificates in the host's private `~/trust-news/secrets/pkis/` directory. Each certificate has a service SAN Kubernetes, EKU `serverAuth` and 90 day validity. Kafka shares this CA, as in kind, and also includes the DNS of the pod KRalt. The Keycloak pair is called `tls-keycloak.crt` and `tls-keycloak.key`; if a existing pair is moved, **no run the generation block of a new PKI**. First get your CA back and check that the certificate is valid against it and has the SAN `keycloak.infra.svc.cluster.local`.

From `~/trust-news` after synchronizing support files, with `openssl` and `python3` installed:

```bash
set -euo pipefail
umask 077
export S03_PKI_DIR="$HOME/trust-news/secrets/pkis"
install -d -m 700 "$S03_PKI_DIR"

# Esta parte solo es para una PKI nueva. No mezclar con material existente.
test ! -e "$S03_PKI_DIR/ca.crt" && test ! -e "$S03_PKI_DIR/ca.key"
test ! -e "$S03_PKI_DIR/tls-keycloak.crt" && test ! -e "$S03_PKI_DIR/tls-keycloak.key"
test ! -e "$S03_PKI_DIR/broker.p12" && test ! -e "$S03_PKI_DIR/kafka-tls.env"
openssl req -x509 -newkey rsa:3072 -nodes -sha256 -days 1825 \
  -subj '/CN=TrustNews Hetzner Internal CA' \
  -keyout "$S03_PKI_DIR/ca.key" -out "$S03_PKI_DIR/ca.crt"
chmod 600 "$S03_PKI_DIR/ca.key"

issue_server_cert() {
  local namespace="$1" service="$2" extra_dns="${3:-}" filename="${4:-$1-$2}"
  local stem="$S03_PKI_DIR/$filename"
  local dns="$service.$namespace.svc.cluster.local"
  local sans="DNS:$dns,DNS:$service.$namespace.svc"
  local csr="$stem.csr" ext="$stem.ext"

  test ! -e "$stem.crt" && test ! -e "$stem.key"
  [[ -z "$extra_dns" ]] || sans="$sans,DNS:$extra_dns"
  openssl req -new -newkey rsa:2048 -nodes -sha256 \
    -subj "/CN=$dns" -keyout "$stem.key" -out "$csr"
  chmod 600 "$stem.key"
  cat > "$ext" <<EOF
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=$sans
EOF
  openssl x509 -req -sha256 -days 90 \
    -in "$csr" -CA "$S03_PKI_DIR/ca.crt" -CAkey "$S03_PKI_DIR/ca.key" \
    -CAcreateserial -out "$stem.crt" -extfile "$ext"
  rm -f "$csr" "$ext"
}

issue_server_cert infra keycloak '' tls-keycloak
while IFS=$'\t' read -r namespace service; do
  [[ "$namespace" == apis ]] && issue_server_cert "$namespace" "$service"
done < <(python3 - docs/security/s03-local-services.json <<'PY'
import json, sys
with open(sys.argv[1], encoding='utf-8') as source:
    for row in json.load(source):
        print(f"{row['namespace']}\t{row['service']}")
PY
)
issue_server_cert infra kafka kafka-0.kafka.infra.svc.cluster.local

# PKCS12 del broker y contraseña privada que consumirá create-secrets.sh.
test ! -e "$S03_PKI_DIR/broker.p12" && test ! -e "$S03_PKI_DIR/kafka-tls.env"
S07A_STORE_PASSWORD="$(openssl rand -hex 32)"
export S07A_STORE_PASSWORD
openssl pkcs12 -export -name kafka \
  -in "$S03_PKI_DIR/infra-kafka.crt" \
  -inkey "$S03_PKI_DIR/infra-kafka.key" \
  -certfile "$S03_PKI_DIR/ca.crt" \
  -out "$S03_PKI_DIR/broker.p12" \
  -passout env:S07A_STORE_PASSWORD
printf 'KEYSTORE_PASSWORD=%s\n' "$S07A_STORE_PASSWORD" > "$S03_PKI_DIR/kafka-tls.env"
chmod 600 "$S03_PKI_DIR/broker.p12" "$S03_PKI_DIR/kafka-tls.env"
unset S07A_STORE_PASSWORD
```

The command ends if you detect CA, certificate or PKCS12 existing; you do not step on them. If there is only part of the files, investigate and recover the protected copy before continuing. Do not copy `ca.key` to the cluster: only `ca.crt` is uploaded.

The `kafka` identity must verify both names of the list:

```text
kafka.infra.svc.cluster.local
kafka-0.kafka.infra.svc.cluster.local
```

S03 client credentials are not generated at this step. They are reconciled to Keycloak after `infra-prod` is available; see § 4.

<a id="2-crearactualizar-secrets-de-infra"></a>
## 2. Create / update `infra` Secrets

The default private directory for the script files is `$HOME/trust-news/secrets`. It must contain the same `.env` already used by the server script, and `pkis/` must contain `ca.crt`, `tls-keycloak.crt`, `tls-keycloak.key`, `broker.p12` and `kafka-tls.env`. The previous name `infra-keycloak.*` is not sought. For the Kafka Secret, the gene combines the manifests generated by `kubectl` for the files and the `.env`, because `kubectl create secret generic` does not support `--from-file` and `--from-env-file` together. If an execution is interrupted after some Secrets are applied, the cause is corrected and the phase repeated; `kubectl apply` rereconcile the same names. To apply the infrastructure block:

```bash
bash scripts/create-secrets.sh --phase infra
bash scripts/check_configured_secrets.sh --phase infra
```

This block updates `infra/mongodb-secret`, `infra/keycloak-admin-secret`, `infra/keycloak-db-secret` and `infra/mongo-express-secret`, and creates / updates:

- `infra/s03-internal-ca` with `ca.crt`;
- `infra/s03-tls-keycloak` with `tls.crt` and `tls.key`;
- `infra/s07a-kafka-broker` with `broker.p12`, `ca.crt`, `KEYSTORE_PASSWORD` and `kafdrop.properties`.

The MongoDB password should continue to match the accounts already initialized in the PVC. Updating the Secret does not by itself change the persistent credentials of MongoDB.

<a id="3-crearactualizar-secrets-de-apis"></a>
## 3. Create / update `apis` Secrets

After deploying `infra-prod`, wait for Keycloak and reconcile the S03 customers following § 3.3 of [skaffold-server.md](skaffold-server.md#33-identidad-tls-y-credenciales-s03). The directory must contain an `.env` per client with `S03_CLIENT_ID` and `S03_CLIENT_SECRET`, with the name `<client-id>.env`.

Once there are these files:

```bash
bash scripts/create-secrets.sh --phase apis
bash scripts/check_configured_secrets.sh --phase apis
```

This block preserves and updates the application secrets of the previous script, and adds:

- `apis/s03-internal-ca` with the same CA as `infra`;
- `apis/s03-tls-*` for the nine inventory services;
- `apis/s03-client-*` for the seven service clients;
- `apis/s07a-kafka-ca` with the same `ca.crt` used by the broker.

The `apis` preflight checks the equality of the S03 CA and Kafka copies, in addition to the validity, SAN, chain and key / certified partner where it applies. Do not continue if it fails.

<a id="4-secuencia-de-despliegue"></a>
## 4. Absorption sequence

1. Confirm K3s context, recoverable backup, namespace and planned checkout / SHA. Do not use the kind context.
2. Prepare or reuse the internal PKI, and provide the `infra` Secrets with `--phase infra`.
3. Run `scripts/check_configured_secrets.sh --phase infra`; if you pass, deploy `infra-prod` from the authorized SHA.
4. To wait for Keycloak; to reconcile S03 clients against the realm of that environment and to review that their `.env` remained in `secrets/clients/` of the host with private permits.
5. Run `scripts/create-secrets.sh --phase apis` and then `scripts/check_configured_secrets.sh --phase apis`.
6. Only if the preflight passes, will you deploy `apis-frontend-prod` from the same SHA. Keep `BLOCKCHAIN_ENABLED=OFF` for the LIGHT / SMART profile planned.
7. Check rolls and effective configuration in K3s. The local kind result does not constitute acceptance of Hetzner.

To complete the public TLS, if it is required to update it, use `--phase edge` after checking the Cloudflare Origin certificate separately. The private image flow (`gitlab-pull-secret`) is kept separate, according to [skaffold-server.md §3.4](skaffold-server.md#34-pull-secret). Blockchain can be supplied with `--phase blockchain` only when this phase is planned.

<a id="5-rutas-privadas-y-variables"></a>
## 5. private and variable routes

The script uses these values by default and allows to overwrite them by environment:

| Variable | Default value |
| --- | --- |
| `SECRETS_DIR` | `$HOME/trust-news/secrets` |
| `S03_PKI_DIR` | `$SECRETS_DIR/pkis` (or `$HOME/trust-news/secrets/pkis` without `SECRETS_DIR`) |
| `S03_CLIENTS_DIR` | `$SECRETS_DIR/clients` (or `$HOME/trust-news/secrets/clients` without `SECRETS_DIR`) |
| `ORIGIN_TLS_CERT` | `$HOME/trustnews-origin-ca/assermetry-origin.pem` |
| `ORIGIN_TLS_KEY` | `$HOME/trustnews-origin-ca/assermetry-origin.key` |

To run from another session or check out, export the corresponding route before calling the script. Do not activate `set -x` in sessions with sensitive variables, passwords or routs.

<a id="6-respaldo-de-keycloakpostgresql"></a>
## 6. Keycloak / PostgreSQL back

The same synchronization inventory installs `backup-postgresql.sh`,
`restore-postgresql.sh` and its shared modules along with the
MongoDB. The PostgreSQL gems accept `--namespace`, `--selector`, `--pod` and
`--container`; by default select the only pod `app=keycloak-db` from
`infra`, contenedor `postgres`. Leen `POSTGRES_DB`, `POSTGRES_USER` and
`POSTGRES_PASSWORD` inside the pod, without printing its values. The copy is created
in the machine that runs the script, not within the PVC.

```bash
umask 077
install -d -m 700 "$HOME/keycloak-db-backups"
backup_file="$HOME/keycloak-db-backups/keycloak-$(date -u +%Y%m%dT%H%M%SZ).archive.gz"
bash scripts/k8s/backup-postgresql.sh --output "$backup_file"
bash scripts/k8s/restore-postgresql.sh --input "$backup_file"
```

The first script produces `FILE`, `FILE.manifest` and `FILE.sha256`, as does the
Engine MongoDB. The second, without `--apply`, checks check, gzip, format of
PostgreSQL file, base name and destination; no data changes. Keep the
three files together outside the VM Hetzner, with restricted access. A copy
created on the server itself remains local until it is moved and verified
its integrity in the external destination. These controls do not replace a
restoration tested in an isolated environment.

The real restoration requires stopping customers / scriptures, keeping the lock of
maintenance and an explicit recovery decision. Only then, with
the correct destination and protected backup, use
`restore-postgresql.sh --input "$backup_file" --apply --replace-database`:
the engine eliminates and recends the file base and loses the scriptures
later. Never rehearse that mode on the active PVC.
