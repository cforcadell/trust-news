# Assermetry Kubernetes - Local deployment

Runbook of the local environment with Kind and non-productive profiles of Skaffold. This document contains the current photograph, repeatable procedures and next steps. Historical evidence is not preserved here.

The shared procedures are in [`k8s-common.md`](k8s-common.md), the current version status in [`version.md`](../version.md) and the roadmap in [`next_releases.md`](../next_releases.md).

<a id="guía-rápida-de-la-vm-local"></a>
## Quick guide to local VM

1. In the VM, check `kubectl config current-context` (`kind-trust-news`). Only if the cluster is missing, create it with `kind create cluster --name trust-news --config kind-config.yaml`. Apply `./skaffold deploy -p setup`.
2. Keep the CA and existing private files. In the first installation, prepare S03 / S07a as in [infrastructure](#5-infraestructura-local). Run `./skaffold dev -p infra-basic` **o** `./skaffold dev -p infra`; wait for Keycloak and MongoDB. Complete MongoDB and Keycloak base and service customers before APIs.
3. Run `./skaffold deploy -p traefik` and `./skaffold dev -p apis-frontend`. Keep `BLOCKCHAIN_ENABLED=OFF` for LIGHT. Skaffold applies the S03 / S07a manifests with the inputs prepared.
4. To validate Secrets in kind, run `bash scripts/check_configured_secrets.sh --phase infra` after deploying infrastructure and `bash scripts/check_configured_secrets.sh --phase apis` after deploying APIs. Phase `infra` requires only the Broker Secret; `apis` also checks the CA that creates the APIs overlay and that matches the one of the broker. Both checks can be repeated when the two phases are deployed.
5. Open Traefik in VM loopback, tuned `7443` by SSH from the host and aligned the OIDC web client before the first login. Check `https://localhost:7443/gui/` and authenticated routs. The local acceptance of the S03 declarative path was closed the 13-11-2026 according to the operator's confirmation; this evidence does not credit Hetzner / K3s.

In an existing **cluster**, review context, PVC, CA and local files; do not recreate kind or regenerate cryptographic material in a normal redeployment. [E2E](#92-functional-matrix) campaigns are optional and do not credit K3s.

---

## 1. Current local photo

| Scope | State in force |
| --- | --- |
| Cluster | Kind, name `trust-news` |
| Web entry | `https://localhost:7443/gui/`, preserving hostname by redirecting or tunneling from host |
| Ingress | Overlay `k8s/ingress/overlays/local` with `host: localhost` |
| TLS | Local secret `trustnews-origin-tls` generated from `web_classic/certs/*` |
| Identity | Keycloak with `https://localhost:7443/auth/realms/TrustNews` issuer |
| APIs | Documentation available by local Skaffold port-forward |
| Cloudflare | No local intervention |
| mTLS | Cloudflare rules are not played in Kind |
| Production | No `prod` or `prod-domain` overlays are deployed |

Local profiles:

| Profile | Scope |
| --- | --- |
| `traefik` | Traefik local, chart `41.0.2` |
| `blockchain` | Geth private network maneuvers; starts to zero replicas |
| `news-chain` | Blockchain integration; applied when activating ON mode |
| `infra-basic` | Basic infrastructure without monitoring |
| `infra` | Complete infrastructure with Kafdrop, Fluent Bit, Loki and Grafana |
| `apis-frontend` | APIs, Gateway, frontend e Ingress local |

`infra-basic` and `infra` are alternatives. They must not be run simultaneously:

- use `infra-basic` for light local flow without monitoring;
- use `infra` when logs are needed, persistence of observability,
Grafana or Kafdrop.

`infra-basic` does not exist in production.

### 1.1 Access from VM host

The local environment runs within a VM. Skaffold's direct API port-forwards can listen on `0.0.0.0`; the VM adapter must be `host-only` or an equivalent private network, and the guest firewall must accept those ports only from the host address. The Traefik port-forward below listens on `127.0.0.1` and is reached through SSH. Do not use a bridge interface or an untrusted shared network with those listeners.

The full tour of Traefik must retain `localhost`: the Ingress and the IODC issuer depend on that hostname. From the host the hypervisor port is redirected to the VM or a tunnel opens, for example:

```bash
ssh -L 7443:127.0.0.1:7443 <usuario-vm>@<ip-privada-vm>
```

Then `https://localhost:7443/gui/` opens in the host. Do not replace hostname with VM IP to validate login or OIDC. The panels and APIs accessed by direct port-forward, without a canonical host rule, can be opened as `http://<ip-privada-vm>:<puerto>`. If no access is needed from the host, link port-forward to `127.0.0.1`.

---

## 2. Deployment flow

Orden:

1. Create or check the Kind cluster.
2. Crear namespaces.
3. Prepare the local PKI S03 and TLS Kafka S07a material before Skaffold.
4. Choose `infra-basic` or `infra`.
5. Run MongoDB bootstrap; with Keycloak ready, check the realm and customers
   and reconcile S03 service customers if there are not yet
   Local `s03-client.env`.
6. Unfold `traefik` and `apis-frontend` in LIGHT.
7. Aligning the local web / issue client and setting up quotas and functional data.
8. Activate lockchain only if an auditable flow is to be tested; deploy or
   check the contract then.
9. Run the local validation matrix.

In redeployments with CA and preserved credentials, the profiles apply S03 / S07a without later activator.

---

## 3. Cluster and namespaces

Only if the cluster is missing, create it:

```bash
kind create cluster --name trust-news --config kind-config.yaml
```

Create or check namespaces with the idempotent profile:

```bash
./skaffold deploy -p setup
kubectl get ns blockchain infra apis frontend
```

Recreating the cluster is destructive.

```bash
kubectl get pvc -A
docker volume ls
df -h /
```

When the reconstruction is decided:

```bash
kind delete cluster --name trust-news
kind create cluster --name trust-news --config kind-config.yaml
```

Additional cleaning of Docker images or volumes is executed separately and only after reviewing your targets.

---

## 4. Blockchain and contract (optional)

LIGHT starts without this profile. A direct Skaffold deployment of the
blockchain profile leaves its StatefulSets at zero replicas.

After having `infra` / `infra-basic` and `apis-frontend` active, enable the mode:

```bash
BLOCKCHAIN_ENABLED=ON bash scripts/k8s/set-blockchain-mode.sh
```

The script applies `blockchain`, scale the three Geth StatefulSet, unfold
`news-chain` and restart the affected APIs when the network is ready. Kafka,
workers LIGHT and `news-handler` are still active in both ways. To come back
a LIGHT, blocks new auditable orders, checks that no orders remain
BLOCKCHAIN in progress and scale the accessories pods to zero:

```bash
BLOCKCHAIN_ENABLED=OFF bash scripts/k8s/set-blockchain-mode.sh
```

Do not use `skaffold dev -p blockchain` or hand-scaled as a change of
mode: the design profile keeps Geth in zero replicas until the script
It's active.

Check nodes and logs:

```bash
kubectl get pods -n blockchain
kubectl logs -n blockchain -f geth-bootnode-0
kubectl logs -n blockchain -f geth-rpc-endpoint-0
kubectl logs -n blockchain -f geth-miner-0
```

Open the PRC only when necessary:

```bash
kubectl port-forward svc/geth-rpc-endpoint 8555:8555 -n blockchain
```

Deploy a local contract:

```bash
cd smart-contracts
npx hardhat run scripts/deployGeth.js --network privateGeth
```

Initialize categories:

```bash
cd smart-contracts
export CONTRACT_ADDRESS=0x<direccion-trust-news>
read -rsp "Contract owner private key: " DEPLOYER_PRIVATE_KEY
export DEPLOYER_PRIVATE_KEY
npx hardhat run scripts/initCategories.js --network privateGeth
npx hardhat run scripts/initCategories.js --network privateGeth
unset DEPLOYER_PRIVATE_KEY
```

The second execution verifies the power and should not create duplicate categories.

---

<a id="5-infraestructura-local"></a>
## 5. Local infrastructure

Before running `infra-basic` or `infra` in a new kind, prepare the PKI
S03 out of the repository. The script creates the ignored links you need
the local `secretGenerator` of Skaffold:

```bash
python3 scripts/security/s03_local_pki.py --output-dir /tmp/s03-kind-pki
python3 scripts/security/s07a_local_kafka_tls.py --pki-dir /tmp/s03-kind-pki
python3 scripts/security/render_s03_runtime.py --check
```

Store `/tmp/s03-kind-pki` and the files ignored between redeployments. If missing, follow [S03](../security/s03-skaffold.md) and [S07a](../security/s07a-kafka-tls.md) before continuing; do not regenerate a separate CA or PKCS12.

### 5.1 Basic profile

`infra-basic` includes Kafka, IPFS, MongoDB, Mongo Express and Keycloak; Kafdrop, Fluent Bit, Loki and Grafana belong to `infra`.

```bash
./skaffold dev -p infra-basic
```

Mongo Express is available at:

```text
http://localhost:8081
```

<a id="52-perfil-completo"></a>
### 5.2 Profile completo

`infra` adds Kafdrop, Fluent Bit, Loki and Grafana:

```bash
./skaffold dev -p infra
```

Services:

```text
Kafdrop:       http://localhost:9000
Grafana:       http://localhost:3000
Mongo Express: http://localhost:8081
```

If Mongo Express port-forward is interrupted:

```bash
kubectl port-forward --address 0.0.0.0 \
  -n infra svc/mongo-express 8081:8081
```

The listener is accessible from the host according to the private network model described in [1.1](#11-access-from-vm-host).

With either of the two profiles, then run the common bootstrap:

- [`k8s-common.md - MongoDB bootstrap`](k8s-common.md#7-mongodb-bootstrap).

In the first installation, wait for the services and complete the bootstrap:

```bash
kubectl rollout status deployment/keycloak -n infra
kubectl rollout status statefulset/mongodb -n infra
scripts/k8s/init-mongodb-server.sh
scripts/k8s/realign-source-routing-mongodb.sh --check
```

Skaffold does not create the `TrustNews` realm or the `TrustNewsWeb` and `TrustNewsApi` base customers. Restore or follow the [Keycloak configuration](k8s-common.md#8-keycloak-and-assessed-contributions) before reconciling the S03 customers. For the local conciliator, temporarily open in another VM terminal:

```bash
kubectl port-forward --address 127.0.0.1 -n infra svc/keycloak 18080:8080
```

Close that port at the end of the reconciliation.

---

## 6. Traefik, APIs and frontend

Install or update Traefik exclusively via Skaffold:

```bash
./skaffold deploy -p traefik
```

The profile fixes `41.0.2` chart, uses `k8s/traefik/values.yaml` and applies atomic upgrades. Do not run `helm upgrade` or patch the Deployment manually.

Check the driver:

```bash
kubectl rollout status deployment/traefik -n kube-system
kubectl get pods -n kube-system -l app.kubernetes.io/name=traefik
kubectl get ingress -A
```

If its local client files do not exist yet, first bring up
Keycloak with `infra-basic` or `infra` and reconcile its service clients. This
writes one ignored `s03-client.env` into each API overlay; Kustomize uses those
files to generate the `s03-client-*` Secrets during the API deployment. Run the
reconciliation from the repository root:

```bash
python3 scripts/security/reconcile_s03_keycloak.py --kind-local --local-overlays
```

Then deploy APIs and frontends:

```bash
./skaffold dev -p apis-frontend
```

For LIGHT start, after applying APIs:

```bash
BLOCKCHAIN_ENABLED=OFF bash scripts/k8s/set-blockchain-mode.sh
```

The Skaffold profiles already include sidecars, TLS, Secrets and S03 routes in their
manifest. Local `s03-client.env` credentials remain ignored by
Git and are reused in the following deploments. A
Activator after Skaffold. Keycloak must be ready before reconciling
the customers; CA and certificates are kept in `/tmp/s03-kind-pki`.
The complete order and contract of Secrets are in
[S03 with Skaffold](../security/s03-skaffold.md).

Open the full entry:

```bash
kubectl port-forward --address 0.0.0.0 \
  -n kube-system svc/traefik 7443:443
```

From the host, use the SSH tunnel of [1.1](#11-access-from-vm-host). For other diagnostic ports, add `-L <puerto>:127.0.0.1:<puerto>` only during operation.

main routes:

```text
https://localhost:7443/gui/
https://localhost:7443/backend/docs
https://localhost:7443/auth/admin/master/console/
```

Before running an E2E that publishes orders, check the OIDC route:

```bash
curl -k -sS -o /dev/null -w 'OIDC HTTP %{http_code}\n' \
  https://localhost:7443/auth/realms/TrustNews/.well-known/openid-configuration
```

`Connection refused` in 7443 indicates that the tunnel is missing. A local error
`[Errno 1] Operation not permitted` indicates that the process cannot open
connections from your sandbox; does not show that the customer's secret is
Wrong. OIDC 200 confirms the route, but does not validate the credentials.

Kind does not play Cloudflare Single Redirects: `/` must be routed and GUI tested directly in `/gui/`. Traefik's middleware removes that prefix before sending the request to the nginx frontend.

Align the local web client idempotently before trying login and logout:

```bash
KEYCLOAK_URL=https://localhost:7443/auth \
FRONTEND_URL=https://localhost:7443/gui \
WEB_ORIGIN=https://localhost:7443 \
./scripts/k8s/infra/reconcile-keycloak-web-prod.sh
```

This same step creates or verifies the client scope `trustnews-gateway-audience`
and assigns it by default to `TrustNewsWeb` and `TrustNewsApi`, so that the
new access tokens include `aud=TrustNewsGateway`. If there was already a session
open, log in and start again to get a new token.

The browser can display a notice by the local certificate.

Do not use the frontend's direct port-forward to validate the full application: it only serves the statics and leaves out `/backend` and `/auth`.

---

## 7. Secrets and configuration

Check Secrets without copying its contents to the repository:

```bash
kubectl get secrets -n infra
kubectl get secrets -n apis
```

The shared configuration of Keycloak and quotas is in:

- [`k8s-common.md - Keycloak y cuotas`](k8s-common.md#8-keycloak-and-assessed-contributions).

The functional configuration and operations of MongoDB are in:

- [`k8s-common.md - Evidence Search`](k8s-common.md#9-source-router-and-evidence-search);
- [`k8s-common.md - MongoDB`](k8s-common.md#10-mongodb-consultations-and-cleaning).

The frontend does not finish TLS or proxify `/backend` or `/auth`. Traefik publishes these routes through the Ingress manifests.

---

## 8. Endpoints locales

The table uses `localhost` as a canonical reference. For frontend and Keycloak it is preserved by redirection or tunnel. A direct HTTP port-forward displayed by Skaffold can use the private IP of the VM. Services that Skaffold links only to loopback require an explicit tunnel or port-forward with the same network criterion of [1.1](#11-access-from-vm-host).

| Service | URL | Profile |
| --- | --- | --- |
| Frontend | `https://localhost:7443/gui/` | `apis-frontend` |
| Admin API Swagger | `http://localhost:8400/docs` | `apis-frontend` |
| Gateway Swagger | `http://localhost:8500/docs` | `apis-frontend` |
| Evidence Search Swagger | `http://localhost:8074/docs` | `apis-frontend` |
| News Handler Swagger | `http://localhost:8072/docs` | `apis-frontend` |
| News Chain Swagger | `http://localhost:8073/docs` | `news-chain`, only with blockchain ON |
| IPFS FastAPI Swagger | `http://localhost:8060/docs` | `apis-frontend` |
| Assertion Generator Swagger | `http://localhost:8071/docs` | `apis-frontend` |
| Validator Worker 1 Swagger | `http://localhost:8070/docs` | `apis-frontend` |
| Validator Worker 2 Swagger | `http://localhost:8069/docs` | `apis-frontend` |
| Validator Worker 3 Swagger | `http://localhost:8068/docs` | `apis-frontend` |
| Mongo Express | `http://localhost:8081` | `infra-basic` or `infra` |
| Grafana | `http://localhost:3000` | `infra` |
| Kafdrop | `http://localhost:9000` | `infra` |
| Keycloak Admin | `https://localhost:7443/auth/admin/master/console/` | `apis-frontend` |

---

## 9. Local Validation Current

Local validates application and manifests without playing out the external controls of Cloudflare.

### 9.1 Render

The local Ingress uses the `web_classic/certs` certificate. If it regenerates, the
DNS name should match `localhost`; the generator reuses the key
existing and issue a certificate with SAN. Apply the local overlay to
update `trustnews-origin-tls` to kind:

```bash
bash web_classic/certs/create_certs.sh localhost
openssl verify -CAfile web_classic/certs/fullchain.pem \
  -verify_hostname localhost web_classic/certs/fullchain.pem
kubectl kustomize --load-restrictor=LoadRestrictionsNone \
  k8s/ingress/overlays/local | kubectl apply -f -
```

In the host browser, explicitly rely on this local certificate
self-signed before using the GUI; in `curl` commands, pass `--cacert` as in
the following checks. Do not use this certificate or your key in K3s.

```bash
kubectl kustomize --load-restrictor=LoadRestrictionsNone \
  k8s/ingress/overlays/local > /tmp/assermetry-ingress-local.yaml

rg -n 'host: localhost|path: /gui|frontend-strip-gui|gateway-strip-backend-prefix' \
  /tmp/assermetry-ingress-local.yaml
```

The render must not contain `prod-domain`, the public issuer or Cloudflare exclusive locks.

Further check the local border after deployment:

```bash
curl --fail --show-error --cacert web_classic/certs/fullchain.pem \
  -o /dev/null https://localhost:7443/gui/
curl --fail --show-error --cacert web_classic/certs/fullchain.pem \
  -o /dev/null https://localhost:7443/gui/css/style.css

test "$(curl --silent --output /dev/null --write-out '%{http_code}' \
  --cacert web_classic/certs/fullchain.pem https://localhost:7443/)" = "404"
test "$(curl --silent --output /dev/null --write-out '%{http_code}' \
  --cacert web_classic/certs/fullchain.pem https://localhost:7443/gui-malicious)" = "404"
```

### 9.2 Functional matrix

Validation should cover:

- login, refresh, logout and expiration;
- exclusive entry by `/gui/` and logout return to `/gui/`;
- navigation and role authorization;
- Polling and quotas;
- LIGHT flows and, when `BLOCKCHAIN_ENABLED=ON`, blockchain flows;
- valid and invalid methods;
- authentication absent, expired or manipulated;
- body within 5 MiB and above the limit;
- Gateway and Keycloak console documentation accessible locally;
- absence of relevant errors in Gateway, workers, Traefik and frontend.

Expected results of technical checks:

| Case | Outcome |
| --- | --- |
| Protected API without a token | `401` or `403` according to layer |
| Method not permitted | `405` |
| Body exceeding 5 MiB | `413` |
| Local documentation | Accesible |
| Rate limiting Cloudflare | No aplica |
| mTLS Cloudflare | No aplica |

When they change Gateway, Traefik or his manifests repeat this matrix before deploying in Hetzner.

<a id="93-e2e-y-viewer-opcionales"></a>
### 9.3 E2E and optional viewer

These campaigns can consume quotas and providers; set test and budget identity before they are implemented. With the active `7443` tunnel, the LIGHT Smoke uses `ASSERMETRY_USERNAME` and `ASSERMETRY_PASSWORD` loaded only in the session:

```bash
ASSERMETRY_CASE_FILE=tests/data/frontend-e2e/resources/cases/light.json \
  node tests/frontend/e2e/ui-smoke-test.js
```

For a published evaluation campaign, load `ASSERMETRY_KEYCLOAK_CLIENT_ID` and `ASSERMETRY_KEYCLOAK_CLIENT_SECRET` only in the session; the process may call external providers. Run with the active `7443` tunnel:

```bash
PYTHONPATH=tests:api .venv/bin/python -m evaluation.pipeline \
  --dataset tests/data/benchmark/resources/cases/official-gold-v0 \
  --mode full --publish --repetitions 1 \
  --output "tests/data/evaluation/artifacts/e2e-$(date +%Y%m%d-%H%M%S)"
unset ASSERMETRY_KEYCLOAK_CLIENT_SECRET
```

Only `phase=campaign.complete` credits the end of the campaign; check `execution_failures` if `COMPLETED_WITH_ERRORS` appears. The complete regression is documented in [E2E frontend](../../tests/frontend/e2e/README.md). It's not part of the routine start. To read the artifacts already generated, start in the VM:

```bash
PYTHONPATH=tests:api .venv/bin/python -m evaluation.viewer.server \
  --artifacts-root tests/data/evaluation/artifacts --host 127.0.0.1 --port 8765
```

From the host you can access `ssh -L 8765:127.0.0.1:8765 <usuario-vm>@<ip-privada-vm>` and `http://127.0.0.1:8765/`. When you finish, stop Viewer, tunnels and `skaffold dev` processes with `Ctrl+C`; the cluster and its volumes remain.

---

<a id="10-mantenimiento-local"></a>
## 10. Local maintenance

Status and consumption:

```bash
kubectl get pods -A
kubectl get pvc -A
docker system df
```

Stop `skaffold dev` processes first to prevent images from being imported again while cleaning is running.

Clear unused images within Kind nodes:

```bash
for node in trust-news-control-plane trust-news-worker trust-news-worker2; do
  docker exec "$node" crictl rmi --prune || true
done
```

`crictl rmi --prune` can keep temporary images uploaded by Skaffold because containerd maintains references with `import-<fecha>@sha256:<digest>` names. Always preview those references before deleting them:

```bash
for node in trust-news-control-plane trust-news-worker trust-news-worker2; do
  echo "=== $node ==="
  docker exec "$node" sh -c \
    'ctr --namespace k8s.io images list -q | grep "^import-" || true'
done
```

When there are no active Skaffold deployments, delete the temporary references by their exact name and then request a new CRI pruning:

```bash
for node in trust-news-control-plane trust-news-worker trust-news-worker2; do
  echo "=== Limpiando $node ==="

  docker exec "$node" sh -c '
    ctr --namespace k8s.io images list -q |
      grep "^import-" |
      while read -r ref; do
        ctr --namespace k8s.io images rm "$ref"
      done

    crictl rmi --prune
  '
done
```

Verify that there are no time references left and measure the recovered space:

```bash
for node in trust-news-control-plane trust-news-worker trust-news-worker2; do
  echo "=== $node ==="
  docker exec "$node" sh -c \
    'ctr --namespace k8s.io images list -q | grep -c "^import-" || true'
  docker exec "$node" du -sh /var/lib/containerd
done

df -h /
```

Each counter must be left in `0`. The necessary images are reconstructed or reloaded in the next Skaffold display. This procedure does not remove the cluster or its PVC. Do not manually delete `/var/lib/containerd` or Docker volumes associated with Kind nodes.

The removal of PVC belongs only to a deliberate local reconstruction. Always inspect before:

```bash
kubectl get pvc -n infra
kubectl get pvc -n blockchain
```

---

## 11. Next steps

### v0.0.13

- Create the reproducible set of synthetic data.
- Run the complete regression of GUI and API.
- Add negative tests for `aud`, `azp` or `client_id`, issuer, expiration and
  firma.
- Demonstrate isolation between organizations.
- Repeat three consecutive internal demos with the same initialization and
  cleaning.

### Subsequent versions

- Keep local without Cloudflare, customer certificates or `prod-domain`.
- Use local as an isolated destination for restoration tests when
`v0.0.16` defines the procedure.
- Do not incorporate Cloudflare Tunnel into the local profile.

The detail and output criteria are maintained in [`next_releases.md`](../next_releases.md).

<a id="mensajería-kafka"></a>
### Kafka messaging

The overlay development and prod no longer declare the PVC message delivery. Recovery depends on Kafka and functional transitions. The PVC of evaluation and infrastructure remain. Before deploying this candidate, reconcile the S03 audiences with the existing Keycloak procedure. For already provided customers, run `python3 scripts/security/reconcile_s03_keycloak.py --kind-local --audiences-only --service-client assermetry-generate --service-client assermetry-validator`. Generate Assertions and Validator need the News Handler audience to consult the execution eligibility of an order; it is not a Gateway route. See [the contract of courier](../architecture/kafka-messaging-and-use-cases.md#entrega-at-least-once-y-reintentos).
