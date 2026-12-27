# Assermetry Kubernetes - server/Hetzner Deployment

Runbook operating the Hetzner environment. This document contains only:

- the current technical photograph;
- repeatable deployment, verification and recovery procedures;
- the next steps that have not yet been implemented.

The released scope is in [`releases.md`](../releases.md), the [`backlog.md`](../backlog.md) open Gates, the [`next_releases.md`](../next_releases.md) roadmap and the [`issues.md`](../issues.md) incidents. The common procedures are in [`k8s-common.md`](k8s-common.md).

Hetzner / K3s is currently **preproduction**. `-prod` names are technical profile and overlay identifiers; they do not credit production. This guide also serves another K3s after adapting domain, issue, Ingress, certificates and CI checks to the destination.

<a id="guía-rápida-de-k3s"></a>
## K3s Quick Guide

1. **Cluster clean:** check context, storage, registration, DNS and edge; apply `./skaffold deploy -p setup` and prepare [§3](#3-secrets-productivos) Secrets and Certificates. To initially unfold `infra-prod` with `build.json` of the same SHA, wait for Keycloak, restore or create realm / base customers and complete MongoDB and S03 service customers. Follow the [Detailed sequence](#62-controlled-installation-or-reconstruction).
2. Then launch the protected `traefik-prod`, `infra-prod` and `apis-frontend-prod` pipelines separately with `BLOCKCHAIN_ENABLED=OFF`. The CI unfolds with Skaffold and reconciles the Keycloak web client; do not repeat that adjustment after a correct job.
3. **existing cluster:** keep status, CA and Secrets; review context, backups, PVC, SHA / digests and mode. For application only changes, launch `apis-frontend-prod`; for infrastructure changes, `infra-prod` and then APIs. Rotate credentials and certificates with the S03 / S07a procedure where appropriate.
4. Check ready, effective configuration, TLS, JWKS and approved / denied routs from the edge. The kind acceptance does not credit Hetzner or open the external demos on its own.

To install only the operating scripts and support files versioned in the host, launch the web pipeline with `PIPELINE_ACTION=sync-scripts` and `PROFILE=scripts-hetzner`; it is a profile of CI, not Skaffold. The inventory, private routs and use of `secrets/pkis/` are detailed in [secrets-hetzner.md](secrets-hetzner.md#0-instalar-las-herramientas-del-repositorio-en-hetzner).

Do not record here chronologies of tests, attempts of pipeline, identifiers, IP addresses, fingerprints, tokens, certificates or personal data.

---

## 1. Current photo

### 1.1 Platform and profiles

| Scope | State in force |
| --- | --- |
| Plataforma | K3s in a single Hetzner node |
| Domain | `https://assermetry.com`, Proxified by Cloudflare |
| Ingress | Trafik over `websecure` |
| Origin TLS | Cloudflare Origin CA in `kube-system/trustnews-origin-tls` |
| Identity | Keycloak, realm `TrustNews` and display name `Assermetry` |
| Issuer | `https://assermetry.com/auth/realms/TrustNews` |
| Profiles | `setup`, `traefik-prod`, `infra-prod`, `blockchain-prod`, `news-chain-prod` and `apis-frontend-prod` |
| Productive overlay | Keycloak, Gateway and Ingress use `prod-domain` |
| Entry to origin | `TCP/443` only from the verified Cloudflare networks |
| Closed ports | `80/tcp`, `6443/tcp` and the rest of public application ports |

Public contract after completing the `/gui` cutover:

```text
https://assermetry.com/          -> 302 de Cloudflare a /gui/
https://assermetry.com/gui       -> 302 de Cloudflare a /gui/
https://assermetry.com/gui/      -> frontend
https://assermetry.com/backend   -> Gateway
https://assermetry.com/auth      -> Keycloak
```

Internal services, databases, Kafka, IPFS, RPC, panels and administrative APIs remain as `ClusterIP`, without Ingress or NodePort.

### 1.2 Cloudflare

The five custom rules are occupied and retain this order:

| Orden | Regla | Operational status |
| ---: | --- | --- |
| 1 | `Maintenance lock - assermetry.com` | Selective; check it before each window |
| 2 | `Permanent mTLS - administration` | Active and permanent |
| 3 | `Temporary mTLS gate - assermetry.com` | Keep until `v0.0.15` transition |
| 4 | `Permanent block - non-public resources` | Activa |
| 5 | `Permanent block - unexpected backend methods` | Activa |

The lock exists and, as long as there are no redirects in an earlier phase, it can block the entire hostname. The operator verifies its state before each working window and records the result in operational evidence. See [`version.md`](../version.md) and [`working.md`](../../working.md) for the last reported observation.

The Free Managed Rulet is enabled. The only rule of rate limiting, `Expensive backend operations per IP`, protects the costly operations of the Gateway with the operating threshold of 5 requests for 10 seconds and 10 seconds mitigation. Login, refresh and Polling are not part of that rule.

The hostname mTLS association is preserved. The permanent rule of administration must require valid customer certificate for these paths (without exceptions by method):

```text
/auth/admin
/auth/admin/*
/auth/realms/master
/auth/realms/master/*
/backend/admin/llm
/backend/admin/llm/*
```

The last two are the LLM configuration console. This inclusion is permanent: it does not depend on the time rule, a feature flag or the local environment. Administrative LLM configuration endpoints requires client-certificate authentication.

As long as the time rule is active:

- an administrative route without a certificate is consistent with the permanent rule;
- a non-administrative route without a certificate matches the time rule;
- a valid certificate allows for continuation until subsequent checks;
- a revoked certificate must be rejected.

`v0.0.15` provides for the withdrawal of the temporary condition of mTLS. The administrative rule, including `/backend/admin/llm` and `/backend/admin/llm/*`, remains.

In that same window the time rule is replaced by a permanent `default deny` rule of paths. `/` and `/gui` single redirects do not consume Custom Rules slots. If the maintenance lock is retained, the final composition still occupies five rules: lock, administrative mTLS, non-public resources, Gateway methods and `default deny`. If the lock is removed by a separate operational decision, four remain; the previous three permanent rules alone do not block routes such as `/wp-admin/` in Cloudflare.

### 1.3 Traefik, observability and baseline

Traefik is installed using the `traefik-prod` profile, fixes the `41.0.2` chart and uses:

- `externalTrafficPolicy: Local`;
- `forwardedHeaders.insecure: false`;
- `kubernetesIngress.strictPrefixMatching: true`;
- Cloudflare official networks in `websecure.forwardedHeaders.trustedIPs`;
- JSON log accesses without headers or query parameters;
- Helm upgrades with `--atomic`.

Loki and Grafana use persistent PVC, test and store data and datasource after reacting their pods. Fluent Bit includes `kube-system` to collect Traefik logs.

The historical v0.0.12 operational baseline is summarized in [`v0.0.12.md`](../releases/v0.0.12.md): 29 pods prepared, zero resets, nine PVC `Bound` and `Ready` node. It is the stable baseline for Phase 7 closure. 76% memory, `DNSConfigForming` and Loki's transient planning failure during the rollout are still under observation; they should not become permanent figures within this runbook.

---

## 2. Accesses and variables

The server must have:

- K3s and `kubectl` functional;
- Skaffold;
- SSH access by `2222/tcp` with key for deployment user;
- GitLab Runner with tag `hetzner-runner`;
- Docker for the build job;
- the secret of the GitLab Registry in the necessary namespaces.

CI/CD variables protected and masked:

```dotenv
HETZNER_IP=<ip-publica-hetzner>
HETZNER_USER=<usuario-ssh>
HETZNER_SSH_KEY_B64=<private-key-ssh-en-base64>
KUBECONFIG_DATA=<kubeconfig-en-base64>
PROFILE=apis-frontend-prod
```

`CI_REGISTRY`, `CI_REGISTRY_IMAGE`, `CI_REGISTRY_USER` and `CI_REGISTRY_PASSWORD` are provided by GitLab.

The `postTFM` branch must be protected when the deployment variables are `Protected`. The scope of the variables must match the environment of the job.

The deployment job opens a local `127.0.0.1:6443 -> Hetzner:127.0.0.1:6443` tunnel and forces the Kubeconfig endpoint to `https://127.0.0.1:6443`. This tunnel is for the K3s API and does not change the application's public issuer.

For interactive operation from an external team, check the public key to the SSH host through an independent channel and use strict `known_hosts`. In the current Hetzner the SSH port is `2222`; in another K3s use the set there. The examples use session variables (without recording their values):

```bash
export K3S_HOST=<host-o-ip>
export K3S_USER=<usuario>
export K3S_KEY=<ruta-clave-ssh>
export K3S_SSH_PORT=2222
ssh -i "$K3S_KEY" -p "$K3S_SSH_PORT" "$K3S_USER@$K3S_HOST" 'kubectl get nodes; kubectl get pods -A'
```

With local kubeconfig prepared for the server certificate, keep the API tunnel open and use `https://127.0.0.1:6443` as the context endpoint. Do not post `6443/tcp`:

```bash
ssh -N -i "$K3S_KEY" -p "$K3S_SSH_PORT" -L 6443:127.0.0.1:6443 "$K3S_USER@$K3S_HOST"
```

---

<a id="3-secrets-productivos"></a>
## 3. Productive secrets

`.env` files and cryptographic material are kept in the private `secrets/` directory on the Hetzner host; this host directory is not a Git checkout.

<a id="31-helpers-idempotentes"></a>
### 3.1 Helpers idempotent

```bash
apply_secret() {
  local namespace="$1"
  local name="$2"
  local file="$3"
  kubectl create secret generic "$name" \
    --from-env-file="$file" \
    -n "$namespace" \
    --dry-run=client -o yaml | kubectl apply -f -
}

apply_tls_secret() {
  local namespace="$1"
  local name="$2"
  local file="$3"

  set -a
  . "$file"
  set +a

  test -r "$TLS_CERT_FILE"
  test -r "$TLS_KEY_FILE"

  kubectl create secret tls "$name" \
    --cert="$TLS_CERT_FILE" \
    --key="$TLS_KEY_FILE" \
    -n "$namespace" \
    --dry-run=client -o yaml | kubectl apply -f -
}
```

Do not delete a Secret first to update it.

<a id="32-inventario-obligatorio"></a>
### 3.2 Compulsory inventory

| Namespace | Secret | Private |
| --- | --- | --- |
| `apis` | `validator-secret-1` | `worker-1.env` |
| `apis` | `validator-secret-2` | `worker-2.env` |
| `apis` | `validator-secret-3` | `worker-3.env` |
| `apis` | `api-keys` | `generate-asertions.env` |
| `apis` | `news-chain-secrets` | `news-chain.env` |
| `apis` | `news-handler-secrets` | `news-handler.env` |
| `apis` | `gate-config` | `gateway.env` |
| `apis` | `mongodb-secret` | `mongodb.env` |
| `apis` | `search-secret` | `search.env` |
| `apis` | `mongodb-app-secret` | `mongodb-app.env` |
| `apis` | `source-router-enc` | `source-router.env` |
| `infra` | `mongodb-secret` | `mongodb.env` |
| `infra` | `keycloak-admin-secret` | `keycloak.env` |
| `infra` | `keycloak-db-secret` | `keycloak-db.env` |
| `infra` | `mongo-express-secret` | `mongo-express.env` |
| `blockchain` | `ethereum-secrets` | `ethereum.env` |
| `kube-system` | `trustnews-origin-tls` | `tls-origin.env` |
| `infra` | `s03-internal-ca`, `s03-tls-keycloak` | CA and TLS S03 certificate of Keycloak |
| `apis` | `s03-internal-ca`, `s03-tls-{admin-service,evidence-search,gateway,generate-asertions,news-handler,source-router,validate-service-1,validate-service-2,validate-service-3}` | same CA S03 and one TLS certificate per service |
| `apis` | `s03-client-*` | a private `.env` per S03 service client |
| `infra` | `s07a-kafka-broker` | `broker.p12`, `ca.crt`, `KEYSTORE_PASSWORD`, `kafdrop.properties` |
| `apis` | `s07a-kafka-ca` | the same public `ca.crt` of Kafka |

Implementation:

```bash
apply_secret apis validator-secret-1 worker-1.env
apply_secret apis validator-secret-2 worker-2.env
apply_secret apis validator-secret-3 worker-3.env
apply_secret apis api-keys generate-asertions.env
apply_secret apis news-chain-secrets news-chain.env
apply_secret apis news-handler-secrets news-handler.env
apply_secret apis gate-config gateway.env
apply_secret apis mongodb-secret mongodb.env
apply_secret apis search-secret search.env
apply_secret apis mongodb-app-secret mongodb-app.env
apply_secret apis source-router-enc source-router.env

apply_secret infra mongodb-secret mongodb.env
apply_secret infra keycloak-admin-secret keycloak.env
apply_secret infra keycloak-db-secret keycloak-db.env
apply_secret infra mongo-express-secret mongo-express.env

apply_secret blockchain ethereum-secrets ethereum.env
apply_tls_secret kube-system trustnews-origin-tls \
  "$HOME/trustnews-origin-ca/tls-origin.env"
```

`MONGO_APP_USER` and `MONGO_APP_PWD` must match the user created by MongoDB's bootstrap. After lifting MongoDB the [`k8s-common.md`](k8s-common.md#7-mongodb-bootstrap)'s idepotent procedure is executed.

The Secrets S03 / S07a are provided by the [S03](../security/s03-skaffold.md) and [S07a](../security/s07a-kafka-tls.md) procedures; the names and keys are requirements of the manifesto, not Git credentials generators. The `source-router.env` contains `OPENROUTER_API_KEY` and `API_KEY_PROVIDER` with a credential for the provider selected by `SEARCH_PROVIDER`. Reuse the credentials of other consumers only if the policy of quota and traceability of the environment allows.

Before each Hetzner deployment, check the Secrets from the GitLab preflight (same SHA and tunnel to K3s). For manual validation from the SHA candidate checkout:

```bash
PROFILE=infra-prod bash scripts/check_configured_secrets.sh --phase infra
PROFILE=apis-frontend-prod bash scripts/check_configured_secrets.sh --phase apis
```

The chosen phase is run before its corresponding deployment. Do not continue if the script fails. `infra` validates the Broker Secret; `apis` also validates the CA Secret of APIs and its equality with the CA of the broker. The engine includes existing S03 checks and verifies application secrets without showing values; for the sequence, see [Secrets de Hetzner](secrets-hetzner.md).

<a id="33-identidad-tls-y-credenciales-s03"></a>
### 3.3 Identity TLS and S03 credentials

The `infra-prod` and `apis-frontend-prod` profiles include S03 in their
manifest. **Before the next deployment of those profiles**, provide
the internal CA and the `s03-tls-*` Secrets of the environment, with the
SAN certificates indicated in [S03 with Skaffold](../security/s03-skaffold.md).
`infra-prod` requires `s03-tls-keycloak`; `apis-frontend-prod` requires
`s03-internal-ca` in `apis`, the certificates of the nine APIs and the clients
Service. The CI runs the S03 preflight of the corresponding phase before
of the deploy. The Job runs `scripts/check_configured_secrets.sh --phase infra`
o `--phase apis`, which groups the preflight S03 with S07a and the Secrets of
application required by the profile. Do not use kind certificates or `.env` in Hetzner.

When preparing the S03 activation in preproduction or production, hand-reconcile
the `TrustNews` realm against the Keycloak of the environment. The conciliator conserves
existing identities and writes an `.env` per client in a directory
private host; never shows values. The endpoint must be
a forward port- to the Keycloak of the environment and administrative credentials
they introduce in the session environment, not as arguments of the process:

In the host, run the conciliator with a Python environment that has `httpx` installed; `sync-scripts` installs the file, but does not pack Python. The example uses the virtual operating environment of the host:

```bash
umask 077
install -d -m 700 "$HOME/trust-news/secrets/clients"
(
  read -r -p 'Keycloak admin user: ' KC_ADMIN_USER
  read -r -s -p 'Keycloak admin password: ' KC_ADMIN_PASSWORD
  printf '\n'
  export KC_ADMIN_USER KC_ADMIN_PASSWORD
  export KC_ADMIN_URL='http://127.0.0.1:18080/auth'
  "$HOME/trust-news-ops-venv/bin/python" scripts/security/reconcile_s03_keycloak.py \
    --output-dir "$HOME/trust-news/secrets/clients"
)
```

After reconciling the customers, create / update the `apis` Secrets
with the common operating engine. Read `.env` of `secrets/clients/` and do not show
its values:

```bash
bash scripts/create-secrets.sh --phase apis
bash scripts/check_configured_secrets.sh --phase apis
```

The preflight checks, from the service inventory, that each Secret
is present, that `S03_CLIENT_ID` matches and that `S03_CLIENT_SECRET` is not
empty and not containing a placeholder. Also check the two CA, the keys
TLS, validity, SAN, key / certificate correspondence and chain of each
Service. The overlay already consume those Secrets and enable S03. The preflight
does not replace the remote authentication test; complete it according to the runbook
S03. Keep `.env` private until
complete that operation and withdraw them after the procedure
host's operation.

### 3.4 Pull secret

```bash
for ns in apis infra frontend blockchain; do
  kubectl create secret docker-registry gitlab-pull-secret \
    --docker-server=registry.gitlab.com \
    --docker-username=<gitlab-deploy-token-user> \
    --docker-password=<gitlab-deploy-token-password> \
    --docker-email=<email> \
    --namespace="$ns" \
    --dry-run=client -o yaml | kubectl apply -f -

  kubectl patch serviceaccount default \
    -n "$ns" \
    -p '{"imagePullSecrets":[{"name":"gitlab-pull-secret"}]}'
done
```

---

## 4. Domain, Traefik and TLS

### 4.1 Declarative configuration in force

`infra-prod` usa `k8s/infra/keycloak/overlays/prod-domain`.
`apis-frontend-prod` usa:

- `k8s/apis/gateway/overlays/prod-domain`;
- `k8s/ingress/overlays/prod-domain`.

All three Ingress use `host: assermetry.com` and `websecure`. The frontend serves HTTP within the cluster; Traefik finishes TLS and routes `/gui`, `/backend` and `/auth`. A `StripPrefix` middleware eliminates `/gui` before delivering the request to the frontend nginx. There is no Ingress catch-all for `/`.

Do not deploy overlays `local` or `prod` with `localhost` issuer over Hetzner.

### 4.2 Origin CA

The private file `tls-origin.env` reference material, does not contain PEM:

```dotenv
TLS_CERT_FILE=/home/sysadmin/trustnews-origin-ca/assermetry-origin.pem
TLS_KEY_FILE=/home/sysadmin/trustnews-origin-ca/assermetry-origin.key
TLS_CA_FILE=/home/sysadmin/trustnews-origin-ca/cloudflare-origin-ca-rsa-root.pem
```

Before applying:

```bash
test -r "$TLS_CERT_FILE"
test -r "$TLS_KEY_FILE"
test -r "$TLS_CA_FILE"

openssl verify -CAfile "$TLS_CA_FILE" "$TLS_CERT_FILE"
openssl x509 -checkend 2592000 -noout -in "$TLS_CERT_FILE"
openssl x509 -in "$TLS_CERT_FILE" -noout -ext subjectAltName |
  grep -q 'DNS:assermetry.com'
```

Check that certificate and key form a couple, apply the Secret and validate the
consumer:

```bash
openssl x509 -in "$TLS_CERT_FILE" -pubkey -noout |
  openssl pkey -pubin -outform PEM |
  sha256sum

openssl pkey -in "$TLS_KEY_FILE" -pubout -outform PEM |
  sha256sum

apply_tls_secret kube-system trustnews-origin-tls \
  "$HOME/trustnews-origin-ca/tls-origin.env"

kubectl get tlsstore default -n kube-system \
  -o jsonpath='{.spec.defaultCertificate.secretName}{"\n"}'
```

The two prints must match and `TLSStore/default` must return `trustnews-origin-tls`. Keep the previously validated material for rollback. Cloudflare revocation is only done after the service is recovered or if there is loss or compromise of the key.

### 4.3 Tunnel diagnosis

The tunnel is a diagnostic tool. It does not restore the old `localhost` issuer.

```bash
ssh -i ./id_rsa_hetzner_deploy -p 2222 \
  -L 9443:127.0.0.1:9443 \
  <usuario>@<hetzner-ip> \
  -t "kubectl port-forward --address 127.0.0.1 \
      -n kube-system svc/traefik 9443:443"
```

Validate SNI, hostname and chain:

```bash
openssl s_client \
  -connect 127.0.0.1:9443 \
  -servername assermetry.com \
  -verify_hostname assermetry.com \
  -CAfile origin_ca_rsa_root.pem \
  -verify_return_error </dev/null
```

For HTTP requests, the canonical hostname is preserved:

```bash
curl --resolve assermetry.com:9443:127.0.0.1 \
  --cacert origin_ca_rsa_root.pem \
  https://assermetry.com:9443/gui/
```

The discovery should continue to publish:

```text
https://assermetry.com/auth/realms/TrustNews
```

https://assermetry.com/auth/admin/master/console/

To diagnose an internal service without publishing it, open a temporary tunnel from the operator's equipment. Replace namespace, service and ports as appropriate; the direct HTTP omite Traefik and Cloudflare:

```bash
ssh -i "$K3S_KEY" -p "$K3S_SSH_PORT" \
  -L <puerto-local>:127.0.0.1:<puerto-remoto> \
  "$K3S_USER@$K3S_HOST" \
  -t 'kubectl port-forward --address 127.0.0.1 -n <namespace> svc/<servicio> <puerto-remoto>:<puerto-servicio>'
```

Examples of internal ports: Admin API `apis/admin-service:8400`, Gateway `apis/gateway:8500`, Evidence Search `apis/evidence-search:8074`, Source Router `apis/source-router:8075`, Grafana `infra/grafana:3000` and Mongo Express `infra/mongo-express:8081`. When you close, stop the `port-forward` and check that there are no active tunnels left. To validate OIDC or TLS from end to end, use the domain and CA of the origin or the real edge.

---

## 5. Cloudflare and firewall

### 5.1 Pre-check

Before an operating window:

1. Confirm the deliberate status of the lock.
2. Confirm that the five rules retain the documented order.
3. Confirm that the administrative and temporary mTLS rule are active.
4. Confirm that the Free Managed Rulet and the limit rate are active.
5. Check Security Events without copying IP, Ray ID, Rule ID or sensitive data.
6. Confirm in Hetzner that `443/tcp` only supports Cloudflare and that `80/tcp` and
   `6443/tcp` is still closed.

There are no custom rule-free slots in the current plan.

### 5.2 Expected behaviour of the lock

Before creating the Single Redirects, with the lock enabled all `assermetry.com` is locked even for a valid user or administrator. After creating them, `/` and `/gui` respond with the `302` before reaching WAF; the `/gui/` destination and the rest of the hostname do remain locked. If a window requires an absolute `403` for the entire host, also disable those two redirects while the lock is enabled.

With the lock disabled:

- `/` and non-administrative routes require temporary certification;
- administrative routes are attributed to the mTLS rule on a permanent basis;
- non-public resources and unexpected methods remain blocked;
- Gateway requires JWT on protected routes.

The change in status of the lock does not alter DNS, TLS, mTLS, firewall, Keycloak or Kubernetes.

<a id="53-reglas-permanentes"></a>
### 5.3 Permanent rules

The administrative rule covers:

```text
/auth/admin
/auth/admin/*
/auth/realms/master
/auth/realms/master/*
```

The non-public resource rule blocks, at a minimum, OpenAPI, Swagger, Redoc and `.git` routes from the public hostname.

The Gateway method rule allows only `GET`, `HEAD`, `POST` and `OPTIONS` under `/backend`.

The body limit is 5 MiB both in Traefik and Gateway.

### 5.4 Redirects and public border after withdrawal of the general mTLS

Create two Single Redirects, initially with `302` and preserving the query:

```text
(http.host eq "assermetry.com" and http.request.uri.path eq "/")
  -> https://assermetry.com/gui/

(http.host eq "assermetry.com" and http.request.uri.path eq "/gui")
  -> https://assermetry.com/gui/
```

Do not use a hostname wildcard: unknown routes must continue to the WAF rule that blocks them, not become `/gui/`.

After checking `/gui/`, add as last Custom Rule:

```text
(http.host eq "assermetry.com" and
 not (
   starts_with(http.request.uri.path, "/gui/") or
   http.request.uri.path eq "/backend" or
   starts_with(http.request.uri.path, "/backend/") or
   http.request.uri.path eq "/auth" or
   starts_with(http.request.uri.path, "/auth/")
 ))
```

Action: `Block`. Comparison remains capital sensitive. Keep URL Normalization, Free Managed Rulet and the limit rate rule on. Exact redirects are evaluated before WAF and are final; therefore `/` and `/gui` are not excluded in `default deny`. If a redirect is disabled by mistake, the path is blocked instead of reaching the source. This allowslist reduces the public surface, but does not replace WAF over valid payloads within `/backend`, `/auth` or `/gui`.

---

## 6. Deployment

<a id="61-perfiles-productivos"></a>
### 6.1 Productive profiles

| Profile | Scope |
| --- | --- |
| `setup` | Namespaces |
| `traefik-prod` | Production Traefik |
| `infra-prod` | MongoDB, Kafka, IPFS, Keycloak and observability |
| `blockchain-prod` | Geth resources (zero replica up to `BLOCKCHAIN_ENABLED=ON`) |
| `news-chain-prod` | Blockchain integration, displayed by the ON mode script |
| `apis-frontend-prod` | APIs, Gateway, Frontend and Domain Log-ins |

`infra-basic` is for kind only; the current K3s of preproduction uses `infra-prod`.

### 6.2 Controlled installation or reconstruction

In a clean K3s, the current CI does not by itself complete the first start:
`traefik-prod` checks the ConfigMap of Keycloak before `infra-prod`, and the
Job `infra-prod` rereconciles the web client before Skaffold has created
the realm and the base customers. The initial preparation is **manual**, one single
then; subsequent deployments follow the protected pipeline.

1. Confirm K3s, PVC / storage context, access to the registry, DNS,
   certificate of origin and border rules. Run `./skaffold deploy -p
   setup`. Prepare a secret, regular secrets, CA / TLS S03 and Kafka S07a
   according to [§3](#3-secrets-productivos) and [S07a](../security/s07a-kafka-tls.md).
   K3s overlay uses existing Secrets; Skaffold doesn't generate them.
   Before the initial infrastructure deployment, run the preflight
   integrated `bash scripts/check_configured_secrets.sh --phase infra` from
   the check-out with access to the destination K3s. Includes S03, Kafka S07a and
   Secrets required by the profile.
2. Build the CI profile `infra-prod` for the chosen SHA and download
   its `build.json` device (cascade per day). In a checkout of **same SHA**
   with K3s access prepared, run only once:

   ```bash
   kubectl config current-context
   ./skaffold deploy --build-artifacts=build.json -p infra-prod
   kubectl rollout status statefulset/keycloak-db -n infra
   kubectl rollout status deployment/keycloak -n infra
   kubectl rollout status statefulset/mongodb -n infra
   ```

   This command applies the same profile and the images published by CI; no
   runs the post-deployment of the `infra-prod` Job. Do not use `skaffold run` with
   local images for a remote K3s.
3. Restore the expected status of Keycloak or configure the `TrustNews` realm
   and its customers base `TrustNewsWeb` / `TrustNewsApi` according to
   [Common Keycloak](k8s-common.md#8-keycloak-and-assessed-contributions).
   Skaffold doesn't create that state. Run the [bootstrap MongoDB](k8s-common.md#7-mongodb-bootstrap)
   And the [web reconciliation](#65-keycloak-idepotent-alignment) once.
4. Reconciling S03 service customers, creating their Secrets from the `.env`
   and pass `bash scripts/check_configured_secrets.sh --phase apis`
   before the deployment of the API profile, as indicated by [§3.3](#33-identidad-tls-y-credenciales-s03). Close the accesses
   used for Keycloak.
5. Launch and wait for protected pipelines `traefik-prod`, `infra-prod` and
   `apis-frontend-prod` in that order, with `BLOCKCHAIN_ENABLED=OFF`. The CI
   executes preflight, deployment Skaffold and web reconciliation. CI keeps
   Geth and `news-chain` to zero replica and retains Kafka.
6. To enable blockchain, run the pipeline with
   `PROFILE=apis-frontend-prod` and `BLOCKCHAIN_ENABLED=ON`. CI applies
   `blockchain-prod`, start Geth and `news-chain`, and then enable APIs.
7. If blockchain was enabled, check contract and categories; run the
   complete verification of the chosen mode.

In an existing **K3s**, do not repeat the supply steps if CA, certificates,
realm, customers and Secrets are still valid. Check back, PVC, context,
SHA / digests and mode before [normal update](#64-normal-update).
If the environment still uses Kafka PLAINTEXT, the change to TLS requires a window
coordinated and rollback prepared; not treat it as a routine redeployment.

Hand-held Pipelines:

```dotenv
PROFILE=traefik-prod
PROFILE=infra-prod
PROFILE=blockchain-prod
PROFILE=news-chain-prod
PROFILE=apis-frontend-prod
```

Do not combine profiles in a single window if a failure is being diagnosed.

### 6.3 Contract

If the current contract is retained, verify that bytecode exists:

```bash
export CONTRACT_ADDRESS=0x<direccion-trust-news>
kubectl exec -it geth-rpc-endpoint-0 -n blockchain -- \
  geth attach --exec "eth.getCode('$CONTRACT_ADDRESS')"
```

If you change the contract, upgrade `CONTRACT_ADDRESS` on all consumer productive overlays before deploying APIs and regenerating the ABI when applicable.

### 6.4 Normal update

```bash
git checkout postTFM
git fetch origin main
git merge origin/main
git status --short
git push gitlab postTFM
```

In GitLab, the pipeline is run over `postTFM` with the profile corresponding to the changed component. For a normal application update:

```dotenv
PROFILE=apis-frontend-prod
BLOCKCHAIN_ENABLED=OFF
```

`BLOCKCHAIN_ENABLED=OFF` is the normal value. With `ON`, the post-phase
deployment uses `set-blockchain-mode.sh`: wait, Geth, unfold
`news-chain-prod` with `build.json` images and reboot APIs. With
`OFF`, block new auditable orders, requires no BLOCKCHAIN orders
and leaves Geth and `news-chain` to zero replicas. Kafka doesn't stop.

The initial migration to `/gui` also modifies Trafik. With the lock enabled, run `PROFILE=traefik-prod` first and then `PROFILE=apis-frontend-prod`. Later deployments that do not change Traefik return to only the application profile.

The display uses:

```bash
skaffold deploy --build-artifacts=build.json --profile="$PROFILE"
```

Do not use `kubectl apply`, `helm upgrade` or hand patches as a substitute for the pipeline except in an explicit recovery procedure.

### 6.5 Keycloak idepotent alignment

Reconciliation is a requirement of deployment in Hetzner, not an optional manual step. GitLab YAML automatically executes it after `infra-prod` and `apis-frontend-prod` rollout. Shared script:

- updates and verifies `frontendUrl` of the `TrustNews` realm;
- verifies `TrustNewsWeb` URLs, redirects, post-logout and Web Origins;
- creates `trustnews-gateway-audience` and its mapper only when absent, preserving the scope ID and existing client assignments on later deployments;
- creates the mapper with `TrustNewsGateway` as the access-token audience and checks its configured audience;
- assigns that default scope to `TrustNewsWeb`; the integration provisioner assigns it to each API client;
- checks the web client and mapper configuration.

`TrustNewsGateway` is the protected resource audience. The script does not create users or roles and does not print credentials. Existing integration clients retain their audience assignment across `infra-prod` and `apis-frontend-prod` rollouts.

Do not run a second manual step after a correct pipeline. If the job fails or a modified configuration needs to be recovered outside the pipeline, run from the root of the repository, with `kubectl` and `python3` available:

```bash
./scripts/k8s/infra/reconcile-keycloak-web-prod.sh
```

The script ends with `keycloak_web_alignment=PASS` only after validating the read state of Keycloak. If `TrustNewsWeb` does not exist exactly once, it fails before modifying the realm or client. Repeating it retains the same result. The expected productive contract is Root URL `https://assermetry.com/gui`, Home URL `https://assermetry.com/gui/`, redirects and post-logout `https://assermetry.com/gui/*`, and Web Origin `https://assermetry.com`.

After a correct reconciliation, users must close and
reauthenticate to get a new token access with
`aud=["TrustNewsGateway"]`. A correct login with an old token does not credit
the audience configuration.

---

## 7. Current verification

### 7.1 Kubernetes

```bash
kubectl get pods -A
kubectl get pvc -A
kubectl get ingress -A
kubectl get svc -A
kubectl rollout status deployment/traefik -n kube-system
kubectl get secret trustnews-origin-tls -n kube-system
kubectl get tlsstore default -n kube-system
```

Inner services should not appear with Ingress, NodePort or LoadBalancer. The only web edge is Traefik.

The S03 / S07a acceptance also requires checking the Secrets by name and key without showing values, ready pods, JWKS by HTTPS with CA and verified hostname, HTTPS Traefik→Gateway and expected results of authenticated and denied routs. Follow the [matriz S03](../security/s03-skaffold.md#comprobaciones-y-rotación) and record separate evidence of kind and K3s. A declared configuration or a correct rollout does not replace these tests.

<a id="72-dominio"></a>
### 7.2 Domain

Before testing the lock status is checked. If enabled, the general `403` is the expected result.

With the lock disabled and a valid temporary certificate:

- `/gui/`, its assets and discovery respond;
- the issuer is exactly the canonical;
- login, refresh and logout work;
- Gateway rejects without JWT and accepts a valid JWT;
- LIGHT completes its flow; validate blockchain only when `BLOCKCHAIN_ENABLED=ON`;
- `/backend/docs`, Swagger, Redoc and OpenAPI return `404` or are blocked in
the edge;
- Administrative routes require Keycloak certificate and authentication.

In the temporary certificate withdrawal window, the following is added:

- `/` and `/gui` return `302` to `/gui/` from Cloudflare;
- `/wp-admin/`, `/.env`, `/phpmyadmin/` and a random path return `403`;
- `/gui-malicious`, `/backend-malicious` and `/auth-malicious` return `403`;
- `/gui/`, `/backend/*` and `/auth/*` continue to reach their own controls;
- login, refresh, logout and LIGHT run without certificate of user; validate
  blockchain in a deployment with `BLOCKCHAIN_ENABLED=ON`;
- administrative routes continue to reject customers without a certificate.

From an external network it must also be verified that the direct IP of the source and the ports `80` and `6443` do not allow access.

<a id="73-observabilidad"></a>
### 7.3 Observability

```bash
kubectl get pvc loki-data grafana-data -n infra
kubectl get pods -n infra
kubectl top nodes
kubectl top pods -A
```

The persistence of Loki can be verified without printing raw logs:

```bash
tests/operations/verify-loki-persistence.sh --execute
```

For Grafana, a port-forward carried by SSH is used; the Service is not published. Check errors and rejections in Loki/Grafana without exporting tokens, headers, bodies, IPs or Cloudflare identifiers.

<a id="74-viewer-de-evaluación"></a>
### 7.4 Evaluation Viewer

Prefer to run the read-only viewer on the local checkout with downloaded artifacts, linked to loopback:

```bash
PYTHONPATH=tests:api .venv/bin/python -m evaluation.viewer.server \
  --artifacts-root tests/data/evaluation/artifacts --host 127.0.0.1 --port 8765
```

If the artifacts are only on the K3s server, run the same command there and open from the operator's team an `ssh -N -i "$K3S_KEY" -p "$K3S_SSH_PORT" -L 18765:127.0.0.1:8765 "$K3S_USER@$K3S_HOST"` tunnel; access `http://127.0.0.1:18765/`. Stop the Viewer and tunnel at the end. E2E versus K3s can consume quotas and providers; follow [the contract of evidence](../../tests/frontend/e2e/README.md) in an authorized window.

---

## 8. Operation and recovery

Rollback Application:

Before running a rollback, review the resources and specific reviews of the
deployment and the window recovery plan. `rollout undo` only restores
the template of each Deployment; does not restore data, Secrets, Services or
ConfigMaps. The following commands are examples per resource and do not demonstrate
that the previous review is the correct destination.

```bash
kubectl rollout undo deployment/gateway -n apis
kubectl rollout undo deployment/news-handler -n apis
kubectl rollout undo deployment/evidence-search -n apis
kubectl rollout undo deployment/frontend-web -n frontend
kubectl rollout status deployment/gateway -n apis --timeout=180s
```

For a roll back TLS the Secret is reapplied with the previous validated material and
The `TLSStore`, chain, SNI and hostname checks are repeated.

The removal of PVC belongs only to a complete reconstruction, explicitly authorized and with the processing of data decided. It is not used as routine repair:

```bash
kubectl get pvc -n infra
kubectl get pvc -n blockchain
```

Active PVC destructive restorations are prohibited. According to [backlog vigente](../backlog.md), S08 requires encrypted external copy and isolated restoration before data is stored; S09 migrates MongoDB after that test. The demos only allow disposable data as long as that gate is not exceeded.

---

<a id="9-siguientes-pasos"></a>
## 9. Next steps

The current rates and pending are in [version.md](../version.md); the
operational sequence and the latest evidence, in [working.md](../../working.md).
The criteria for future versions are maintained in [next_releases.md](../next_releases.md).

<a id="mensajería-kafka-v0014"></a>
### Kafka v0.0.14 messaging

The S03 conciliation described in this document should incorporate the audiences of Generate Assertions and Validator into News Handler before deploying the candidate. Consumers consult a boolean of eligibility with the service identity. The PVC message delivery has been removed from the manifests; the recovery uses the Kafka offsets.
