<a id="s03-en-los-perfiles-skaffold"></a>
# S03 in the Skaffold profiles

`infra-basic` / `infra` and `apis-frontend` kind and `infra-prod` / `apis-frontend-prod` Hetzner / K3s profiles apply the same S03: TLS sidecar execution configuration in 9443, internal CA, client identity, internal HTTPS URLs, service policy and transport HTTPS from Traefik to Gateway. The `-prod` profiles name the current preproduction.

The [s03-local-services.json](s03-local-services.json) inventory retains names of Service, Deployment, HTTP port and identity. `python3 scripts/security/render_s03_runtime.py` generates from it the non-sensitive patches of `k8s/s03/runtime/patches`; `--check` detects mismatches. Local and productive overlay consume the same patches. `k8s/s03/runtime/overlays/{local,prod}` only changes the public issue. The sidecar uses the existing `common.security.tls_proxy` module of the Gateway image; that's why the infrastructure profiles also build that image.

<a id="contrato-de-secrets"></a>
## contract of Secrets

| Secret | Namespace | Claves | kind preparation | Hetzner preparation |
| --- | --- | --- | --- | --- |
| `s03-client-<client>` | `apis` | `S03_CLIENT_ID`, `S03_CLIENT_SECRET` | `s03-client.env` ignored in the local overlay of each API; a shared Secret for the three validators | A Customer Secret from the external private `.env` |
| `s03-internal-ca` | `infra`, `apis` | `ca.crt` | `secretGenerator` from the local external PKI | Manual secret from the private CA |
| `s03-tls-<service>` | Namespace of the Service | `tls.crt`, `tls.key` | `secretGenerator` from the local external PKI | Secret TLS manual by Service |

The mounted routs are `/etc/s03-ca/ca.crt` and `/etc/s03-tls/tls.crt` / `tls.key` in both environments. Private keys and `.env` are not versioned. `keycloak-tls-secret`, used by another Keycloak configuration, does not replace `s03-tls-keycloak`.

<a id="primer-despliegue-y-redespliegues-en-kind"></a>
## First deployment and redeployments in kind

From the root of the repository, with `kind-*` context:

```bash
python3 scripts/security/s03_local_pki.py --output-dir /tmp/s03-kind-pki
./skaffold run -p infra-basic
kubectl rollout status deployment/keycloak -n infra
python3 scripts/security/reconcile_s03_keycloak.py --kind-local --local-overlays
./skaffold run -p apis-frontend
python3 scripts/security/render_s03_runtime.py --check
```

The PKI generator reuses existing certificates, creates missing ones outside the repository and prepares ignored `pki` links for the two TLS local overlay. Skaffold generates the TLS Secrets. The client conciliator needs Keycloak already available and writes the local `s03-client.env` with `0600` permissions. If these files already exist and the identities and their declared audiences remain the same, an ordinary redeployment only needs the corresponding Skaffold profile. When the internal call contract changes, reconcile the audiences before the deployment. To update only the audiences of existing generation and validation customers, without exporting their credentials, use:

```bash
python3 scripts/security/reconcile_s03_keycloak.py --kind-local --audiences-only --service-client assermetry-generate --service-client assermetry-validator
```

The internal News Handler eligibility consultation requires your audience in both customers. A 401 response causes a renewal of the service token and a second attempt; if it persists, the authorisation error is recorded. `infra` displays the same S03 configuration as `infra-basic`.

<a id="provisión-manual-en-hetznerk3s"></a>
## Manual provision in Hetzner / K3s

Check the context first K3s and to prepare the certificates and the `.env` in `secrets/`, private directory of the host Hetzner. Each service certificate must verify the internal CA, including `<service>.<namespace>.svc.cluster.local` in SAN, have use `serverAuth` and sufficient validity. For names and ports, use inventory S03. Parametrized example without printing the values:

```bash
set -o pipefail
PRIVATE_S03_DIR=/ruta/privada/s03
kubectl config current-context
for namespace in infra apis; do
  kubectl -n "$namespace" create secret generic s03-internal-ca \
    --from-file=ca.crt="$PRIVATE_S03_DIR/ca.crt" \
    --dry-run=client -o yaml | kubectl apply -f -
done
while IFS=$'\t' read -r namespace service; do
  kubectl -n "$namespace" create secret tls "s03-tls-$service" \
    --cert="$PRIVATE_S03_DIR/$namespace-$service.crt" \
    --key="$PRIVATE_S03_DIR/$namespace-$service.key" \
    --dry-run=client -o yaml | kubectl apply -f -
done < <(python3 - <<'PY'
import json
for row in json.load(open('docs/security/s03-local-services.json', encoding='utf-8')):
    print(f"{row['namespace']}\t{row['service']}")
PY
)
```

Before `infra-prod`, run `bash scripts/check_configured_secrets.sh --phase infra`. Then deploy `infra-prod` to start Keycloak by internal HTTPS. Reconciling the realm customers with the [skaffold-server.md](../deploy/skaffold-server.md#33-identidad-tls-y-credenciales-s03) procedure, manually creating their `s03-client-*` Secrets from private `.env` and running `bash scripts/check_configured_secrets.sh --phase apis` before `apis-frontend-prod`. The engine delegates to the existing S03 verifier and brings together the customer, CA, valid, SAN, key and TLS chain with Kafka S07a and the application secrets, without showing values. The CI automatically runs the appropriate phase in preflight and repeats it just before deployment. Hetzner overlay uses existing Secrets; they do not generate local credentials or certificates. The actual activation and acceptance of Hetzner are still pending.

<a id="comprobaciones-y-rotación"></a>
## Checks and rotation

<a id="preflight-común-para-kind-y-hetznerk3s"></a>
### Common Preflight for kind and Hetzner / K3s

`scripts/check_configured_secrets.sh` validates the Secret objects of the cluster indicated by the active context of `kubectl`; it does not depend on the creation of `secretGenerator` of the local overlay or by hand in K3s. Both roads must keep the names and keys of this document's Secret contract and [S07a](s07a-kafka-tls.md)'s. The `infra` phase checks the Secret Kafka of the broker; `apis` also checks the copy of the CA created by the APIs overlay and that both CA match. Active identity needs `get` permission on the inspected Secrets. The engine shows the context that consults and difference Secret absent, insufficient permission and error of connection, so as not to confuse those states.

To validate kind, first check that the context is the expected one and run both phases when infrastructure and APIs are already deployed:

```bash
kubectl config current-context
bash scripts/check_configured_secrets.sh --phase infra
bash scripts/check_configured_secrets.sh --phase apis
```

The same sequence is used from a checkout with access to the Hetzner K3s. In GitLab, the CI prepares its tunnel and ephemeral kubeconfig, and passes the appropriate phase before deployment. If the E2E passes but the preflight reports missing secrets, compare the printed context to the tested environment before changing Secrets.

Before deploying, check `render_s03_runtime.py --check`, the presence and keys of all Secrets and that the public issue corresponds to the environment. After checking that Keycloak and APIs are Ready, that JWKS responds for HTTPS with CA and hostname verified, that Traefik reaches Gateway for HTTPS and that the authenticated and denied routs retain their expected codes. Register kind and Hetzner separately.

Secret's names are stable. The TLS proxy reads certified and key when starting: after rooting CA or certificates, the reboot of Keycloak, APIs and Traefik is coordinated according to the changed material. Rotate with confidence overlap and check SAN, validity and chain before cutting.
