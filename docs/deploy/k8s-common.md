<a id="assermetry-kubernetes---procedimientos-comunes"></a>
# Assermetry Kubernetes - Common procedures

This document concentrates shared parts for local deployment and server deployment. Specific runbooks should only keep what changes by environment:

- Local: [`skaffold-local.md`](skaffold-local.md)
- Server/Hetzner: [`skaffold-server.md`](skaffold-server.md)

---

## 1. Namespaces

The names used by Assermetry are:

```text
blockchain
infra
apis
frontend
```

Verification:

```bash
kubectl get ns blockchain infra apis frontend
```

---

<a id="2-perfiles-skaffold"></a>
## 2. Profiles Skaffold

| Capa | Local | Server / production |
|---|---|---|
| Namespaces/setup | script local | `setup` |
| Infrastructure | `infra`, `infra-basic` | `infra-prod` |
| Geth resources | `blockchain` | `blockchain-prod` |
| Chain integration | `news-chain` | `news-chain-prod` |
| APIs and frontend | `apis-frontend` | `apis-frontend-prod` |

`infra` and `infra-basic` are local alternatives. `infra-basic` omits monitoring for a lightweight deployment and has no productive equivalent.

APIs profiles do not include `news-chain`. The Geth manifests have
`replicas: 0`; therefore, apply your profiles by itself does not activate the chain.

---

<a id="3-verificaciones-kubernetes"></a>
## 3. Kubernetes verifications

General status:

```bash
kubectl get pods -n blockchain
kubectl get pods -n infra
kubectl get pods -n apis
kubectl get pods -n frontend
```

Services:

```bash
kubectl get svc -n infra
kubectl get svc -n apis
kubectl get svc -n frontend
```

Main rollouts:

```bash
kubectl rollout status deployment/gateway -n apis --timeout=180s
kubectl rollout status deployment/news-handler -n apis --timeout=180s
kubectl rollout status deployment/evidence-search -n apis --timeout=180s
kubectl rollout status deployment/frontend-web -n frontend --timeout=180s
```

Common logs:

```bash
kubectl logs deployment/gateway -n apis --tail=80
kubectl logs deployment/news-handler -n apis --tail=80
kubectl logs deployment/evidence-search -n apis --tail=80
kubectl logs -n infra -f kafka-0
```

---

<a id="4-modo-blockchain-bajo-demanda"></a>
## 4. Block chain mode on demand

`BLOCKCHAIN_ENABLED=OFF` is the normal initial and operational state. It keeps
Kafka, MongoDB, IPFS, `news-handler`, Gateway and validation workers. The
LIGHT orders are still working and the validators catalogue is recovered from
MongoDB from the Kafka registration events.

The only procedure to change the mode is the script from the root of the
repository, after the infrastructure and APIs have been deployed:

```bash
# Mantener LIGHT y detener news-chain y los tres nodos Geth.
BLOCKCHAIN_ENABLED=OFF bash scripts/k8s/set-blockchain-mode.sh

# Arrancar Geth, desplegar news-chain y habilitar las APIs tras esperar los rollouts.
BLOCKCHAIN_ENABLED=ON bash scripts/k8s/set-blockchain-mode.sh
```

In local, the script uses `./skaffold` of the repository when Skaffold is not in the
installed in the `PATH`. Another binary can be forced with `SKAFFOLD_BIN=/ruta/a/skaffold`.

For production the same command is retained, with the application profile:

```bash
PROFILE=apis-frontend-prod BLOCKCHAIN_ENABLED=ON \
  bash scripts/k8s/set-blockchain-mode.sh
```

When you turn off, the script first blocks new audible orders and checks that
MongoDB has no ongoing BLOCKCHAIN orders. If you find them, you end up with
And then he's off the chain. Wait till those orders are over before
retry. Do not manually scroll Geth or `news-chain` to replace this
procedure.

Check the mode and the pods:

```bash
kubectl get configmap blockchain-mode -n apis \
  -o jsonpath='{.data.BLOCKCHAIN_ENABLED}{"\\n"}'
kubectl get deployment/news-chain -n apis
kubectl get statefulset -n blockchain
```

With OFF, `news-chain` and `geth-bootnode`, `geth-miner` and
`geth-rpc-endpoint` must have zero replicas. The routs and the GUI selector
of blockchain are disable by `/backend/capabilities`; not accepted
new BLOCKCHAIN orders.

---

<a id="5-operación-de-blockchain-habilitada"></a>
## 5. Blockchain operation enabled

### 5.1 Node State

```bash
kubectl get pods -n blockchain -o wide
kubectl exec -it geth-miner-0 -n blockchain -- geth attach --exec "net.peerCount"
kubectl exec -it geth-rpc-endpoint-0 -n blockchain -- geth attach --exec "net.peerCount"
kubectl exec -it geth-bootnode-0 -n blockchain -- geth attach --exec "net.peerCount"
kubectl exec -it geth-miner-0 -n blockchain -- geth attach --exec "eth.blockNumber"
kubectl exec -it geth-rpc-endpoint-0 -n blockchain -- geth attach --exec "eth.blockNumber"
kubectl exec -it geth-bootnode-0 -n blockchain -- geth attach --exec "eth.blockNumber"
```

RPC and miner must move to the same block. If a transaction is pending, check `txpool.status` in RPC and miner:

```bash
kubectl exec -it geth-rpc-endpoint-0 -n blockchain -- geth attach --exec 'txpool.status'
kubectl exec -it geth-miner-0 -n blockchain -- geth attach --exec 'txpool.status'
```

### 5.2 Peers and manual connection

Check real peer without arrow functions, because some geth consoles don't support them:

```bash
kubectl exec -it geth-rpc-endpoint-0 -n blockchain -- geth attach --exec 'admin.peers.map(function(p){ return p.name + " " + p.network.remoteAddress })'
kubectl exec -it geth-miner-0 -n blockchain -- geth attach --exec 'admin.peers.map(function(p){ return p.name + " " + p.network.remoteAddress })'
```

Get enodes:

```bash
kubectl exec -it geth-miner-0 -n blockchain -- geth attach --exec 'admin.nodeInfo.enode'
kubectl exec -it geth-rpc-endpoint-0 -n blockchain -- geth attach --exec 'admin.nodeInfo.enode'
```

Connect RPC and miner if they are only connected to the bootnode:

```bash
kubectl exec -it geth-rpc-endpoint-0 -n blockchain -- geth attach --exec 'admin.addPeer("ENODE_DEL_MINER")'
kubectl exec -it geth-miner-0 -n blockchain -- geth attach --exec 'admin.addPeer("ENODE_DEL_RPC")'
```

`admin.addPeer()` is temporary. If blockchain pods are restarted, you may miss it.

<a id="53-reinicio-conservando-volumenes"></a>
### 5.3 Reboot by preserving volumes

```bash
BLOCKCHAIN_ENABLED=OFF bash scripts/k8s/set-blockchain-mode.sh
BLOCKCHAIN_ENABLED=ON bash scripts/k8s/set-blockchain-mode.sh
```

---

## 6. Smart contract

If a new contract is deployed, `postId` returns to `0`. If there are previous data, delete or adjust MongoDB to avoid inconsistencies:

```javascript
db.events.deleteMany({})
db.news.deleteMany({})
db.validations.deleteMany({})
```

Check bytecode:

```bash
export CONTRACT_ADDRESS=0x<direccion-trust-news>
kubectl exec -it geth-rpc-endpoint-0 -n blockchain -- \
  geth attach --exec "eth.getCode('$CONTRACT_ADDRESS')"
```

Initialize or verify on-chain categories. It is idempotent if the contract owner is used:

```bash
cd smart-contracts
export CONTRACT_ADDRESS=0x<direccion-trust-news>
read -rsp "Contract owner private key: " DEPLOYER_PRIVATE_KEY && echo
export DEPLOYER_PRIVATE_KEY
npx hardhat run scripts/initCategories.js --network <network>
npx hardhat run scripts/initCategories.js --network <network>
unset DEPLOYER_PRIVATE_KEY
```

The second execution must show categories such as `unchanged`. If there is `mismatch`, do not continue: the contract does not correspond to the expected version or the categories do not match `smart-contracts/config/categories.json`.

---

## 7. MongoDB bootstrap

After lifting MongoDB, run the bootstrap and check the schema:

```bash
scripts/k8s/init-mongodb-server.sh
scripts/k8s/realign-source-routing-mongodb.sh --check
```

This step:

- creates or updates the application user;
- creates `news`, `clients_quotas`, `events` and `validations` indexes;
- realinea `source_routes_v2`, `domain_profiles_v1` and `evidence_search_cache_v2` when changing the schema marker;
- eliminates previous incompatible collections and retains new caches in repeated executions.

In CI, `apis-frontend-prod` runs `--apply` and `--check` immediately before the API rollout. After a first `infra-prod` deployment, the operator runs the MongoDB bootstrap separately once its StatefulSet is ready; the `infra-prod` CI job does not run it.

Verification:

```bash
scripts/k8s/realign-source-routing-mongodb.sh --check
```

---

## 8. Keycloak and assessed contributions

Minimum configuration:

- Realm: `TrustNews`.
- Cliente frontend: `TrustNewsWeb`.
  - Root URL: base frontend URL with `/gui`, without `/` final.
  - Home URL: Frontend base URL with `/gui/` final.
  - Valid redirect URIs: `<origen>/gui/*`.
  - Valid post logout redirect URIs: `<origen>/gui/*`.
  - Web Origins: only source (`scheme://host[:port]`), no path; use `*`
only in disposable tests.
  - In Hetzner / K3s preproduction do not store `localhost` inputs or use a global covert.
- Cliente backend: `TrustNewsApi`.
  - Client authentication: ON.
  - Service accounts roles: ON.
  - Save the secret client for external customers.
  - Do not modify or rotate this client when changing `TrustNewsWeb` URLs.

The Gateway protects your API with the `TrustNewsGateway` audience. Configure in
Keycloak a client scope OIDC, for example `trustnews-gateway-audience`, with a
**Audience** type mapper emits `TrustNewsGateway` in the access token.
Assign that scope as **Default** to `TrustNewsWeb` and `TrustNewsApi`. The
audience identifies the protected resource; the host customers continue
`TrustNewsWeb` and `TrustNewsApi`.

The mapper must have:

- Including Client Audience or Custom Audience: `TrustNewsGateway`.
- Add to access token: activado.
- Add to ID token: desactivado.

The Gateway accepts tokens only with `aud` containing `TrustNewsGateway` and with `azp` or `client_id` equal to one of the permitted customers. After changing Keycloak you must request new tokens; existing tokens are not updated.

In Hetzner / K3s preproduction, the `infra-prod` pipeline applies and validates these URLs with the idempotent script documented in [`skaffold-server.md`](skaffold-server.md#65-keycloak-idepotent-alignment). Use that same script for manual recovery.

To get a local token without resorting to unsafe TLS, temporarily open the
Keycloak internal port HTTP only in loopback inside the VM and run the
petition from her. This jump does not leave the VM:

```bash
kubectl port-forward --address 127.0.0.1 -n infra svc/keycloak 18080:8080

read -rsp "TrustNewsApi client secret: " TRUSTNEWS_API_SECRET
printf '\n'
curl --fail --show-error -X POST \
  http://127.0.0.1:18080/auth/realms/TrustNews/protocol/openid-connect/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "grant_type=client_credentials" \
  -d "client_id=TrustNewsApi" \
  --data-urlencode "client_secret=$TRUSTNEWS_API_SECRET"
unset TRUSTNEWS_API_SECRET
```

In production, the canonical endpoint is used with the TLS chain verified by `curl` and, while the time rule is still active, `--cert <cert.pem>` and `--key <key.pem>`. Do not use `-k` or publish the internal port of Keycloak.

### Quotas for frontend users

Business quotas/clients is created using the `admin` API; they must not be part of the fixed bootstrap or inserted directly into MongoDB. In local, the API and its Swagger interface are available at:

```text
http://localhost:8400/docs
```

For a frontend user, copy your `ID` (user UUID, not user name) from the realm `TrustNews` of Keycloak. The `client_id` that uses the Gateway is built in the format:

```text
user_<keycloak_user_id>
```

Create the client with `POST /clients`. The following example gives high 100 generation and 100 validation uses; adjust both limits as appropriate:

```bash
curl --fail --show-error -X POST \
  http://127.0.0.1:8400/clients \
  -H "Content-Type: application/json" \
  -d '{
    "name": "user-7d6c0b75-52af-4204-8288-9055d9218d02",
    "client_id": "user_7d6c0b75-52af-4204-8288-9055d9218d02",
    "limits": {
      "news_generation": 100,
      "blockchain_validation": 100
    }
  }'
```

`consumed` is initialized to zero, `status` to `Active` and `active_date` to the current UTC date when those fields are not sent. API persists document in `newsdb.clients_quotas`.

Check the discharge:

```bash
curl --fail --show-error \
  http://127.0.0.1:8400/clients/user_7d6c0b75-52af-4204-8288-9055d9218d02
```

If `POST /clients` responds `400` with `El cliente ya existe`, first consult the previous record and update its limits using `PATCH /clients/{client_id}` in Swagger, instead of creating a duplicate.

- Display name: visible application name, for example `Assermetry`.
Keycloak uses this value on the authentication screen (e.g. `Sign in to Assermetry`). Keeping `TrustNews` as the technical name of the realm prevents changing OIDC URLs, the issuer and client settings.

---

## 9. Source Router and Evidence Search

`source-router` maintains dynamic routs in `source_routes_v2` and properties
stable in `domain_profiles_v1`. In MISS / STALE uses the search provider and
the LLM configured; in FRESH only Mongo query.
Create outside the `search-secret`, `source-router-llm-secret` and repository
`mongodb-app-secret`. Evidence Search receives `preferred_sources` for `LOCAL` and
just recover / rank evidence. There are no seeds or allowlists.

```bash
kubectl create secret generic source-router-llm-secret -n apis \
  --from-env-file=source-router.env
```

The Evidence Search cache is cleaned using `DELETE /admin/cache`; routes do not use destructive TTL and are refreshed according to `refresh_after`.

Restart service:

```bash
kubectl rollout restart deployment/evidence-search -n apis
kubectl logs deployment/evidence-search -n apis
kubectl rollout restart deployment/source-router -n apis
kubectl logs deployment/source-router -n apis
```

Source Router and Evidence Search can each select Exa or Tavily independently
through `SEARCH_PROVIDER`. Each service Secret uses the same provider-neutral
key name, `API_KEY_PROVIDER`; its value must match that service's selected provider.
Do not put credentials in ConfigMaps or commit populated local secret env files.

Both services use a local per-process limiter, initially enabled at
`RATE_LIMITING_PER_SECOND=0.8` and `RATE_LIMITING_MAX_WAIT_SECONDS=30`.
`RATE_LIMITING_ENABLED=false` disables normal spacing but still honors
provider-mandated 429 cooldowns; invalid rates fail startup when enabled. With
one Uvicorn worker per pod, this is per pod, not global: multiply
the rate by the replica count and account for temporary rolling-update pods.
Restarts reset state, and replicas may make simultaneous first calls. Tune the
rate against the provider account quota and maintain a safety margin. A 429
cooldown is local to the process; logs report provider, wait, latency, retry
and cooldown without recording credentials. Rate-limit wait exhaustion is a
technical dependency error, not a no-results response. There is no automatic
cross-provider fallback.

Source Router does support [fallback and recovery within its selected
provider](../architecture/apis/source-router.md#fallback-and-recovery): a
generic query after empty contextual discovery, compatible recent profiles,
one recovery tier for missing eligible sources or low document relevance, and
compatible stored routes after a failed refresh. The Router base ConfigMap
sets Exa `EXA_PRIMARY_MODE=lite` / `EXA_FALLBACK_MODE=auto`. Tavily uses
`TAVILY_PRIMARY_DEPTH=advanced`; an alternate depth is opt-in through
`TAVILY_FALLBACK_DEPTH`. Recovery can reuse the primary mode when candidates
were discovered. `SOURCE_ROUTE_REFRESH_SECONDS=2592000` bounds profile age;
routes with classification failures refresh within at most 300 seconds.
Check `degraded`, `diagnostic_code`, `diagnostics.fallback_domains`,
`diagnostics.recovery_attempted` and `stale_route_used` to identify the path
taken. Authorized COLD requests bypass route/profile/cache reuse while keeping
fresh discovery recovery. These settings describe manifests and contracts;
verify the effective deployment separately.

For local Kustomize, add `API_KEY_PROVIDER` with the selected provider's
credential to each existing unversioned secret env file before applying. Safe
placeholder examples are adjacent to the overlay configuration.

---

## 10. MongoDB: consultations and cleaning

Enter MongoDB:

```bash
kubectl exec -it mongodb-0 -n infra -- mongo -u <root-user> -p <root-password> --authenticationDatabase admin
```

Inside MongoDB:

```javascript
use newsdb
show collections
```

Clear Runtime Data Without Erasing quotas/clients:

```javascript
db.news.deleteMany({})
db.validations.deleteMany({})
db.events.deleteMany({})
db.clients_quotas.countDocuments()
```

Main collections:

| Collection | Main Service | Uso |
|---|---|---|
| `news` | `news-handler`, `admin` | Orders / news, flow status, `postId`, hashes, CID and quota query. |
| `events` | `news-handler` | Flow events by `order_id`. |
| `validations` | `news-handler` | Validations by orden/asercion/validador. |
| `clients_quotas` | `admin` | disponibles/consumidas. Customers and Quotas |
| `source_routes_v2` | `source-router` | Dynamic references FRESH/STALE of standard routes. |
| `domain_profiles_v1` | `source-router` | Stable and standardised profile of each classified domain. |
| `evidence_search_cache_v2` | `evidence-search` | Answers cached by assertion, origin, politics and backend. |

---

<a id="11-operacion-comun"></a>
## 11. Common operation

Reset APIs:

```bash
kubectl scale deployment --all --replicas=0 -n apis
kubectl scale deployment --all --replicas=1 -n apis
```

Restart below by preserving PVCs:

```bash
kubectl scale statefulset --all --replicas=0 -n infra
kubectl scale statefulset --all --replicas=1 -n infra
```

Grafana/Loki:

```bash
kubectl port-forward service/grafana -n infra 3300:3000
```

The Python services deployed write JSON on a single line at `stdout`. Line breaks included in messages and tracebacks escape within the JSON, so that CRI, Fluent Bit and Loki retain an event per record. CLI utilities for statistics keep their tabular output for interactive use and are not part of the normal ingestion of Kubernetes.

Datasource Loki:

```text
http://loki.infra.svc.cluster.local:3100
```

Mongo Express:

```bash
kubectl port-forward --address 127.0.0.1 -n infra svc/mongo-express 8081:8081
```

This shared procedure links the listener to loopback. The exception for accessing from the host of the local VM is defined in [`skaffold-local.md`](skaffold-local.md#11-access-from-vm-host); it does not apply to production.
