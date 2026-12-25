<a id="revisión-de-seguridad---assermetry--trust-news"></a>
# Security review - Assermetry / trust-news

Date: 2026-11-03

<a id="resumen-ejecutivo"></a>
## Executive summary

The attached roadmap (`docs/next_releases.md`) is consistent with the real status of the repository: it explicitly admits that several critical controls are not yet closed and that the transition to production requires identity tightening, network segmentation, and verifiable recovery. However, the current repository still contains evidence of specific risk in CI and in the deployment manifests.

The most relevant risks are not theoretical: the deployment pipeline continues to use `ssh-keyscan` without verifiable host key and disables TLS validation of API from K3s. Network policy and service isolation are also not tested or implemented in a manner consistent with the route sheet.

<a id="hallazgos-principales"></a>
## Main findings

<a id="1-ci-con-confianza-ssh-y-tls-desactivada-para-k3s"></a>
### 1) CI with SSH and TLS confidence disabled for K3s

**evidence**
- `.gitlab-ci.yml`:
  - `ssh-keyscan -p 2222 -H "$HETZNER_IP" >> ~/.ssh/known_hosts`
  - `kubectl config set-cluster default --server=https://127.0.0.1:6443 --insecure-skip-tls-verify=true`

**Risk**
- An attacker with the ability to intercept the preparation route or a false endpoint could make the CI trust an unlegitimate host or an incorrect API k8s.
- The result could allow software deployment or exfiltration of the runner credentials.

**Comparison with the route** sheet
- `docs/next_releases.md` and `docs/issues.md` already document this problem as ISSUE-003 and ISSUE-004, and place it in the v0.0.16 version.
- That is, the threat is recognized, but not corrected in the current branch.

<a id="2-exposición-potencial-de-servicios-administrativos-y-falta-de-aislamiento-neto"></a>
### 2) Potential exposure of administrative services and lack of net isolation

**evidence**
- `api/admin/main.py` exposes endpoints of administration without local validation of JWT / role in service.
- `k8s/apis/gateway/configmap.yaml` uses internal JWKS via HTTP and there is no clear `NetworkPolicy` evidence in the revised structure.
- `k8s/blockchain/rpc/statefulset.yaml` continues to show unsafe options (`--allow-insecure-unlock`, `--http.api=...admin,personal`, CORS wildcards and virtual hosts).

**Risk**
- A committed pod or an unauthorized internal flow could reach administrative services or change critical configuration.
- In the Blockchain enabled route, the exposed administrative PRC would increase the attack surface.

**Comparison with the route** sheet
- `docs/next_releases.md` explicitly requires to remove `admin`, `personal`, remote unlock and CORS wildcards, as well as implement default-deny and network policies.
- This hardening is not yet implemented.

<a id="3-recuperación-y-respaldos-no-suficientemente-demostrados-para-producción"></a>
### 3) Recovery and backups not sufficiently demonstrated for production

**evidence**
- `scripts/k8s/backup-mongodb.sh` generates compressed copies with Checksum check, but no external encryption or demonstrated isolated restoration is observed.
- The route sheet requires external encrypted backups, isolated MongoDB / Keycloak restoration and hash validation, size, legibility and recovery.

**Risk**
- Data loss, state corruption or inability to restore after incident.

<a id="4-validación-de-identidad-y-control-de-borde-mejorado-pero-sin-evidencia-de-cierre-de-la-ventana-de-riesgo"></a>
### 4) Identity Validation and border control: improved, but no evidence of risk window closure

**evidence**
- `api/gateway/main.py` valida RS256, issue, audience and `azp` / `client_id` with `KEYCLOAK_ALLOWED_CLIENT_IDS`.
- `k8s/traefik/values-prod.yaml` limits the `forwardedHeaders` header to Cloudflare ranges.

**Risk**
- This is a solid basis, but does not replace the need to verify the effective Cloudflare rule, Hetzner firewall, maintenance lock and the admin revocation / certificate test.
- The transition of mTLS rules described in `docs/next_releases.md` requires functional validation and rejection test, not just declared configuration.

<a id="síntesis-de-control"></a>
## Control synthesis

<a id="lo-que-está-bien"></a>
### What's right

- The Gateway makes JWT validation reasonable: signature, issue, audience and host customer.
- The documentation is explicit about the risks and establishes a hrending route per version.
- The deployment guide documents maintenance controls and mTLS, although they are not yet evident in the effective operation.

<a id="lo-que-falta-para-una-operación-segura"></a>
### What's missing for a safe operation

- Key host set and externally verified.
- CA validation and API K3s name.
- Default cluster network denied.
- NetworkPolicy verified for services and administrations.
- Encryption backups and proven isolated restoration.
- Formal check of the mTLS / locks window before opening external access.

<a id="tabla-de-hallazgos"></a>
## Table of findings

| # | Severity | File | Lines | Vulnerability | Confidence |
|---|----------|------|-------|---------------|------------|
| 1 | 🔴 CRITICAL | .gitlab-ci.yml | 43-52 | CI trusts the SSH host key via `ssh-keyscan` and disables K3s TLS verification with `--insecure-skip-tls-verify=true` | 9/10 |
| 2 | 🟠 HIGH | api/admin/main.py | 1087-1354 | Admin API routes lack local authentication/authorization enforcement and can be reached from compromised internal workloads | 8/10 |
| 3 | - MEDIUM | k8s/blockchain/rpc/statefulset.yaml | 8, 77-89 | Geth RPC exposes admin/personal APIs, wildcard CORS and insecure unlock options that are explicitly scheduled for removal in v0.0.16 | 8/10 |
| 4 | - MEDIUM | scripts/k8s/backup-mongodb.sh | 35, 58-61 | Backup process lacks proven encrypted external backup and isolated restore verification | 7/10 |

<a id="conclusión"></a>
## Conclusion

The repository is not in ready state for production without further hardening. The route sheet has a reasonable mitigation sequence, but the current branch still retains well-recognized authentication and deployment risks for the project's own documentation.

It is not a complete penetration audit or a comprehensive unit analysis, but it does confirm that there is a material security gap in the current CI configuration and in the segregation of services that must be resolved before accepting external access or actual production.
