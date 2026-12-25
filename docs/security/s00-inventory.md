<a id="s00--inventario-de-entornos-y-confianza"></a>
# S00 - Inventory of environments and trust

**Status:** S00 inventory completed the 07-11-2026, with documented findings and limits; S01 / G0 closed later for preproduction. Repository, kind and K3s reading of preproduction, with evidence of GitLab, Hetzner and Cloudflare provided by the operator; no changes in cluster. The closure of the inventory does not credit backup, rotation of secrets, minimum RBAC, or independent trust of host key / CA.

<a id="revisión-del-checkout-local-para-candidato-2026-11-13"></a>
## Review of the local candidate checkout (2026-11-13)

In the review prior to preparing v0.0.13b, `git ls-files -s` confirmed that the
repository continues to version `web_classic/certs/privkey.pem` with Git mode
`100644`; local reference `origin/postTFM` contains the same blob and the
last commitment observed for the route is `78638d9` (2026-01-24). Not consulted
the live remote, so its current status and visibility are not
confirmed. In the local checkout the file has `0600` mode. It was not read or read.
its content was recorded. The current `fullchain.pem` is a self-signed certificate with CN and SAN
`localhost`; the local overlay generates the Secret TLS using both files. The
overlay `prod` does not declare that SecretGenerator and `web_classic/Dockerfile` alone
`./app` copy to the image. This keeps the declared use on the local road,
But it doesn't show that the key never came out of the repository. Treat her like
at least to readers of the available local history; remove from
follow-up and rotate before distributing another candidate. Never use it as
TLS certificate of Hetzner.

The same review found 19 modified or deleted versioned routs,
plus untracked `docs/deploy/candidate-v0.0.13b-k3s.md`. SHA does not include
those changes. It is a photograph of the local tree, not evidence of GitLab or of
deployment.

**2026-11-13 Update:** before the changes to this session, the checkout
It was clean in `1573ec7c6c0519d3b5874424fe295b046401f9ab`. The local key is
regenerated; its removal from the index is prepared and the route is excluded with
`.gitignore`. `privkey.pem` only feeds
the local overlay for `localhost`; it is not used in Hetzner. The above object
remains in the local Git history and the live remote was not verified. I don't know.
requires to rotate TLS certificate from Hetzner for this material. The snapshot of
VM Hetzner is a future action of the operator; no evidence of
its execution or a proven restoration.

<a id="alcance-y-procedencia"></a>
## scope and provenance

| Environment | Actual function | Source available | State of verification |
| --- | --- | --- | --- |
| VM `kind-trust-news` | Local development and testing | `kubectl`, `kind get clusters`, checkout | Inventory from 04-11-2026 with the scope described below |
| Hetzner/K3s | preproduction | `kubectl`, listeners and local firewall, CI, manifests and runbooks | Inventory up to 07-11-2026; confidence limits and point tests are shown below |
| Production | No | Operator statement | No deployment or acceptance production |

`traefik-prod`, `infra-prod` and `apis-frontend-prod` profiles and `prod` overlay are technical names for Hetzner; they do not turn that environment into production. The working branch is `postTFM`; the observed pre-production deployment corresponds to the `5a1e011597431c50e0a3aeba93dbbafe5feb4380` commitment of the `#3039935585` pipeline. The subsequent change of TLS preflight was published in `8d4731d8c3c786c34e51889f4de61a6de044ad3b` and has no evidence of execution in CI. The previous local render, of the commit `15fc0d511329c38d7ff8efae09fb0d149d01fa17`, is pre-deployment and is not used as evidence of the effective render.

The full local render of `apis-frontend-prod` of the 04-11-2026 has SHA256 `abb976cfa542edb41de0667ea3e106e129c43361571076c650ef55c195687275` (4.046 lines) and corresponds to the previous check out `15fc0d511329c38d7ff8efae09fb0d149d01fa17`; is a historical reference, not evidence of the manifest deployed the 07-11.

<a id="kind-observación-local"></a>
## Kind: local observation

Read-only consultations conducted the 04-11-2026, approximately to the 19:19–19:21 CET. `kind-trust-news`, API local `127.0.0.1:38521`, `trust-news` cluster with flat control and two workers, all with v1.29.2 kubelet. `kind-config.yaml` declares port mapping 80 and 443 of the control node plane to the VM; this does not show exposure from other networks.

| Component or control | State observed |
| --- | --- |
| Evidence Search | `EVIDENCE_EXTRACTION_MODE=SMART`; Deployment 2/2 |
| Blockchain | `apis/blockchain-mode`: `BLOCKCHAIN_ENABLED=false`; `news-chain` and the three StatefulSet Geth with desired replicas 0 |
| APIs and frontend principales | Admin, Gateway, Generate Assertions, News Handler, Source Router, three validators and front with replicas ready according to `kubectl get deployments` |
| Data and messaging | MongoDB, Keycloak, Kafka and IPFS PostgreSQL with 1/1; the Services consulted are `ClusterIP` |
| Entry | Ingress de Gateway, frontend and Keycloak with host `localhost`; Traefik `LoadBalancer` in 80/443 |
| Segmentation | `kubectl get networkpolicy -A` did not return objects; it does not in itself demonstrate the actual isolation of the CNI |

**kind** image identifiers, useful for comparing a later test: Evidence Search `sha256:87616d54482d2e3f644ce3f1bf7efb382a2d1c8191eae2e3d9da1c41ecf5c02c` (both replicas), Gateway `sha256:f388464e1435e7e081d690d411a870cad57d0ed3485127d2e8616faf9b77001f`, News Handler `sha256:127ba2c61bc02b541b9de583a43b125e715eb3b80db04031e82982eecfe4f169`, MongoDB `sha256:4be76f674fc4b27859816811b8baa3c51830eb1dbf4ca81a51e26b79edd662ef` and Kafka `sha256:620734d9fc0bb1f9886932e5baf33806074469f40e3fe246a3fdbb59309535fa`. The identifiers do not prove that Git's SHA built those images.

<a id="preproducción-línea-base-inicial-del-checkout-y-comprobaciones-planteadas"></a>
## preproduction: initial base line of the check-out and tests submitted

| Area | Declared in the initial check-out | The target is identified at the beginning; later documented result below |
| --- | --- | --- |
| Pipeline | `.gitlab-ci.yml` uses `HETZNER_IP`, `HETZNER_USER`, `HETZNER_SSH_KEY_B64` and `KUBECONFIG_DATA`; SSH tunnel to API K3s | Available and protected variables, fields, runner permissions and K3s credential, unpublished |
| Disdeployment trust | CI gets host key with `ssh-keyscan` and uses `--insecure-skip-tls-verify=true`; roll back kubeconfig load by a separate route | Host key verified by independent channel, CA and TLS name K3s, effective RBAC; S01 must close the routs |
| profile and mode | Default value `PROFILE=apis-frontend-prod`, `BLOCKCHAIN_ENABLED=OFF`; guides describe SMART | SHA / diesters deployed, render, ConfigMaps, variables of each pod and effective replica |
| Bars and ports | Runbooks describe Cloudflare, mTLS, SSH 2222 and API K3s by tunnel | Cloudflare rules / events, firewall Hetzner IPv4 / IPv6, real listeners and direct source test from outside |
| Data and secrets | Manifestos declare MongoDB, Keycloak / PostgreSQL, Kafka and IPFS | Inventory of names, owners, location and rotation of secrets, without reading or recording their values; actual data and copies |
| Network flows | Services and manifests show components, without `NetworkPolicy` versioned | Origen→destination / port per profile; legitimate external management, DNS, tests, observability and operations; CNI enforcement |

Historical documentation calls Hetzner "production." This inventory is interpreted as preproduction; historical observations are not rewritten as new results.

The GitLab console observed in 04-11-2026 confirms that the four variables required by CI exist: `HETZNER_IP`, `HETZNER_SSH_KEY_B64`, `HETZNER_USER` and `KUBECONFIG_DATA`. All are marked as **Protected**,**Masked**and**Hidden**. The `HETZNER_IP` edition confirms variable type, `All (default)` environment area, deactivated variable reference and activated protection. No content was consulted. This prevents delivery to unprotected branches or labels, but does not separate them by environment between protected pipelines. It remains to identify who can run those pipelines and review the Kubeconfig RBAC without revealing its material.

The `main` and `postTFM` branches are protected and, following the 04-11-2026 change, both allow push and melt only to Maintainers; force push is still off. This eliminates the initial lock by Developers with the ability to modify `postTFM`. The variables retain `All (default)` scope, so there is still no association of the preproduction credentials to a protected environment and limit who can run their jobs.

<a id="hetzner-observación-de-preproducción"></a>
## Hetzner: preproduction observation

Read-only consultations conducted by the 04-11-2026 operator from the open session of the `trust-news-prod` host. K3s `default` context. The single control node is `Ready`, runs `v1.34.5+k3s1` over Ubuntu 24.04.5 LTS. No information or information has been inspected to reveal credentials.

| Component or control | State observed |
| --- | --- |
| functional profile | `BLOCKCHAIN_ENABLED=false`; `EVIDENCE_EXTRACTION_MODE=SMART` |
| Cargas | Evidence Search 2/2; APIs, front, MongoDB, Keycloak / PostgreSQL, Kafka and IPFS ready; Grafana, Loki, Kafdrop and Mongo Express are also deployed and ready |
| Blockchain | `news-chain` and the three Geth StatefulSet with desired replicas 0 |
| Kubernetes input | Ingress de Gateway, frontend and Keycloak for `assermetry.com`, class Traefik |
| Services | All application, data, observability and administration services are `ClusterIP`; Traefik is the only `LoadBalancer`, with NodePorts for HTTP / HTTPS |
| Segmentation | No `NetworkPolicy` resources declared |
| Listeners of the host | SSH listens in 2222 for IPv4 / IPv6; K3s listens to 6443, 10250 and 32694 on interfaces not limited to loopback. Local control and resolution listeners also exist. |
| Firewall local | UFW is active: default input denied and explicit rule allowing 2222 / TCP from any IPv4 / IPv6 origin. The effective nftable chains show the same model and DNAT of 80/443 towards Traefik |
| Permissions of the meeting under review | `kubectl auth can-i '*' '*' --all-namespaces` returns `yes`; it is a global administrative credential of the host, not the CI credential |
| SSH identity | Host keys RSA, ECDSA and ED25519 declared by `sshd`; ED25519 SHA256 `jIPqAJXD3jrK0JYE0UR75ATTMpwLFHve9cQs93UzsYY` footprint observed from the host and repeated by the operator within a SSH session. The operator agrees to continue with the TOFU provenance; it remains as residual risk and not as independent contrast |
| Firewall de provider | Firewall Hetzner applied to a resource: TCP / 2222 from any IPv4 / IPv6, ICMP from any IPv4 / IPV6 and TCP / 443 from Cloudflare ranges shown on the console; output without declared restrictions |
| Cloudflare | Console displays five custom rules: maintenance lock, mTLS Keycloak administrative, mTLS temporary with routing gate, non-public resource block and unexpected backend methods block |
| Effective SSH policy | 2222, `PermitRootLogin no` port, mandatory public key authentication, password and interactive keyboard disabled |
| API K3s certificate | `kube-apiserver` subject, valid from 28-03-2026 to 28-03-2027; SAN includes `localhost`, `trust-news-prod`, `127.0.0.1`, host addresses and internal Kubernetes names |
| CA API K3s | `k3s-server-ca@1774687052` self-certified CA valid from 28-03-2026 to 25-03-2036 |

The local firewall configuration is a filter evidence planned for 6443/10250/32694, but does not credit the Hetzner Cloud firewall or effective Internet connectivity. SSH continues to be exposed to any origin permitted by the provider; limiting its origins will be treated as a decision to harden S01 / S04 after confirming the required operational access. The absence of `NetworkPolicy` is an entry for S04, not a demonstration of communication allowed or denied between pods.

Hetzner capture provides that 2222 is allowed by the provider's firewall from any direction and that 443 is limited to visible Cloudflare ranges. No rule is observed for 80, 6443, 10250 or 32694. This interface does not replace a test from the Internet or ensure that the Cloudflare range list is updated. Cloudflare's catches show names and rules summaries, with parts of the truncated expressions: you have to review their complete expressions, action, order and events before you can credit the edge. The administrative credential of the session cannot be used as a test of the CI's minimum privilege; S01 shall create or verify a separate and limited main.

The full expressions provided for 2–5 rules show: mTLS Keycloak administration for `/auth/admin` and the `master` realm; mTLS temporary and an allowlist of `/gui/`, `/backend` and `/auth` routing; documentation, OpenAPI and `.git` routing; and denial of backend methods outside `GET`, `HEAD`, `POST`, `OPTIONS` and `PUT`. The maintenance lock rule matches the entire `assermetry.com` host. The action, state, phase and events are not recorded for each rule: the content of the expression does not prove that the engine is applying it.

The effective SSH policy was consulted for the current `sysadmin` connection by `sshd -T -C`: `permitrootlogin no`, `pubkeyauthentication yes`, `passwordauthentication no`, `kbdinteractiveauthentication no` and `authenticationmethods publickey`; `authorizedkeysfile` uses `.ssh/authorized_keys` and `.ssh/authorized_keys2`. The operator also confirmed from its SSH session that `sshd -T` declares RSA, ECDSA and ED25519 keys and obtained the ED25519 public key; its footprint is `SHA256:jIPqAJXD3jrK0JYE0UR75ATTMpwLFHve9cQs93UzsYY`, equal to the previously recorded. This coincidence is not independent contrast. The 07-11-2026 operator decides to accept this TOFU risk to continue; therefore, the footprint will be explicitly set at CI, but its provenance does not rise to an off-band check.

The operator reports that it generated a separate SSH key for GitLab CI and altered its presence in `~/.ssh/authorized_keys` with `toggle_deploy_key.sh` before and after deployment. The shared script identifies the entry by the `cforc@Home` comment, adds the public key to the file or eliminates the lines with that comment and changes mode as you find it. It is descriptive evidence provided by the operator, not verification of the current status of the file or of the GitLab variables. Logic is a manual alternation based on comment: a repeated execution inverts the state, can affect lines with the same comment and does not guarantee withdrawal if the deployment route fails before the second step. The script is also not integrated into the `.gitlab-ci.yml` of the revised checkout; it is necessary to verify which key contains the CI variable without revealing its value and how the rating / withdrawal is orchestrated. No full or private public keys were recorded.

In a later check, the operator performed the only reading check per comment and obtained `CI_KEY_ABSENT` for `~/.ssh/authorized_keys`. This indicates that there is no line with the `cforc@Home` comment in that file at the time of the query; it does not verify the presence / absence of the same key with another comment, `authorized_keys2` or the value of GitLab CI.

The operator compared the print of the public key embedded in `toggle_deploy_key.sh` to `id_rsa_hetzner_deploy.pub` in Windows; both gave `SHA256:RchgGDL94h8uWJuWwQTPdZrh8hwVwusU+NQ2YH9pdnY` (RSA 4096). This confirms that these two public copies are in line. This check still had to be carried out from the relevant private file; the subsequent verification is recorded below. It is still not verified which private value is stored in GitLab CI.

The operator then derived the public key from `id_rsa_hetzner_deploy` with `ssh-keygen -y` and obtained the same `SHA256:RchgGDL94h8uWJuWwQTPdZrh8hwVwusU+NQ2YH9pdnY` footprint; it removed the temporary public file. The private / public pair and its correspondence with the public script key are confirmed locally. It is still not verified that the hidden variable of GitLab contains that private.

The operator confirms that the `HETZNER_SSH_KEY_B64` variable in GitLab is marked **Protected**,**Masked**and**Hidden**, with `All (default)` range. This is in line with the 04-11-2026 observation: the secret is available in all environments that satisfy the Protected condition, not isolated to preproduction. It remains unverified that it contains the private pair whose public has `SHA256:RchgGDL94h8uWJuWwQTPdZrh8hwVwusU+NQ2YH9pdnY` footprint, without revealing its value.

The capture of the table confirms that there are four **Project variables**: `HETZNER_IP`, `HETZNER_SSH_KEY_B64`, `HETZNER_USER` and `KUBECONFIG_DATA`. All show**Protected**,**Masked**,**Hidden** and `All (default)`. It is confirmed that they are project variables and can use environment scope in the Free plan; the global scope continues to expose each variable to all eligible jobs of protected branches.

To prepare for this control, `.gitlab-ci.yml` received a `DEPLOY_ENVIRONMENT` parametered configuration (default `prod` value) in `check_phase6_origin_tls`, `deploy`, `bootstrap_mongodb` and `rollback`, the jobs that use SSH / Kubernetes credentials. It is a local change without validation against the GitLab linter or activate CI. After reviewing the pipeline, the four project secrets may be attached to this area; do not change the scope until the configuration is incorporated and validated.

The modification was recorded in `49c270b`'s local `postTFM` commission, with only `.gitlab-ci.yml`; the tree retains previous changes outside of this commitment. It was not published: the push would shoot `check_phase6_origin_tls`, which in the remote version still gets SSH confidence using `ssh-keyscan`, omits TLS validation and reads the private key to the original Secret TLS. Integrate and review S01 first to avoid this unsafe execution.

The provided capture of Settings > CI / CD shows General pipelines, Auto DevOps, Runners, Artifacts, Variables, Pipeline trigger tokens, Deploy freezes, Job take permissions and Secure files; it does not show a protected environment section. This leaves the location / function unconfirmed, does not prove that there are no protected environments. The inspection is continued in Deploy > Environments.

The subsequent capture of the Deploy menu shows Releases, Feature Flags, Package registry, Container record, Model record and Pages, without the option Environments. The navigation is still unfinished and does not prove the absence of environments; the Opera menu will be inspected.

The capture of Opera > Environments confirms an active environment called `prod`, with a marked deployment Success / Last Deployed. In the current process, `prod` is the historical label the operator uses for the Hetzner deployment of preproduction; `prod` and `preprod` will be treated as name aliases for the same environment, without hinting that there is separate production. The screen does not show whether the environment is protected or who can deploy; these permits are still pending.

`prod`'s Edit Environment form shows non-editable name, empty external description and URL, and GitLab agent selector; it does not contain protection controls. Settings > CI / CD did not show protected environments section either. The operator confirms that the project plan is **Free**. According to the [GitLab documentation](https://docs.gitlab.com/ci/environments/protected_environments/), protected environments require Premium or Ultimate and are managed from Settings > CI / CD. This function is therefore not available in the current plan. No changes were made to the environment.

From Windows, the operator tried a new connection to `135.181.80.57:2222` with `PubkeyAuthentication=no` and `PreferredAuthentications=publickey`; the server responded `Permission denied (publickey)`. This confirms the rejection of this attempt without key authentication and is in line with `sshd`'s effective policy; it does not alone value the identity of the host or test other authentication routes.

In Windows, `ssh-keygen -F "[135.181.80.57]:2222" -f "%USERPROFILE%\.ssh\known_hosts"` found ED25519 (8 line), RSA (9 line) and ECDSA (10 line) inputs. The operator indicated that he verified the connection by accepting the key that SSH showed when connecting. The entry therefore comes from Tofu confidence and not from a comparison by independent channel; the current footprint coincidence does not close the identity control. `known_hosts` was not altered.

The API K3s serving certificate has SHA256 `0F:B3:2A:FF:C5:02:E4:35:51:AE:16:BE:E6:CC:76:2D:35:33:87:0F:03:43:41:0E:BE:66:B0:88:08:B9:81:3F` print. The CA has SHA256 `FC:5F:8B:66:9F:79:E7:55:5B:6F:C8:77:EB:D7:BE:7D:4C:0C:2F:8E:83:6F:00:05:36:D5:C7:E5:73:27:E7:79` footprint. The SAN contains `127.0.0.1`, so the endpoint of the `https://127.0.0.1:6443` tunnel can preserve name validation if the kubeconfig uses the real CA. Both tracks need to be checked by an independent channel and the CI kubeconfig is not revealed.

The 07-11-2026 operator recalculated from its SSH session the `/var/lib/rancher/k3s/server/tls/server-ca.crt` print; OpenSSL returned `FC:5F:8B:66:9F:79:E7:55:5B:6F:C8:77:EB:D7:BE:7D:4C:0C:2F:8E:83:6F:00:05:36:D5:C7:E5:73:27:E7:79`, `CN = k3s-server-ca@1774687052` subject. It matches the previous observation. This repetition confirms consistency of the file seen by SSH, but is not an independent channel; your confidence is based on independently verifying the SSH identity of the server.

The operator provided the Base64 value of ED25519 input for `known_hosts` for `[135.181.80.57]:2222`. When decoded and calculated its `ssh-keygen` footprint, it was `SHA256:jIPqAJXD3jrK0JYE0UR75ATTMpwLFHve9cQs93UzsYY`, which was in line with the previously accepted TOFU key. This is valid for the format, host / port and print of the material provided; it does not independently verify the source or confirm that it has been stored in GitLab. The value is not replicated in this documentation.

The local `openssl verify -CAfile server-ca.crt serving-kube-apiserver.crt` chain verification ended in `OK`. This shows that these two files present in the host are consistent with each other; it does not amount to a second source check or test a TLS connection through the tunnel. The operator agrees to continue this provenance as a residual risk.

Connectivity tests from the real network of the development VM the 04-11-2026: TCP / 2222 responded; TCP / 443, TCP / 6443, TCP / 10250 and TCP / 32694 were closed or filtered. This is in line with the local and provider firewall observed, and it attests to a timely check from that source, not a universal guarantee. An HTTPS `HEAD` application without a client certificate to `https://assermetry.com/gui/` received `HTTP/2 403` with `server: cloudflare`. The answer shows that the domain passes through Cloudflare and that the uncertified access is blocked; it does not attribute the lock to a specific rule or GUI / OIDC test with valid mTLS.

The following application diplants were observed in the 04-11-2026: Admin `65554b59de6b`, Evidence Search `58c9f3b37b44` (two replicas), Gateway `bd25ff6e8c98`, Generate Assertions `7ffd6a4368d3`, IPFS API `07d3cb226a29`, News Handler `03629156e269`, Source Router `7a8791b275d2`, Validate Assertions `2de774f52480` (three replicas), front `10befa16e5b0` and Keycloak `f6c829b0d7dc`. They are execution image identifiers, not a test of the SHA source that built them. MongoDB runs the dibe `4be76f674fc4`, Kafka `620734d9fc0b`, Traefik `21a3d8369637`, and the observability components are also set by direst in the terminal report provided by the operator.

The operator recovered `build.json` from the `build` job from the GitLab `#3039935585` pipeline, associated with the `5a1e0115` `postTFM` commit interface and the `apis-frontend-prod` profile. The artefact labels the `v0.0.13-4-g5a1e011` images, consistent with the short SHA, and records these built digests:

| Imagen | Digest of the `build.json` artifact |
| --- | --- |
| `generate-asertions` | `cc10e7cb951504d261e751478184823c4fbedb9a3c5f2a3fc393b3586eefbd7d` |
| `validate-asertions` | `f00bcaa175dc96734a09dd52267eee10ef4ed76f7c100c1529293358fefdb1dc` |
| `news-handler` | `4267ee68ce024ef32e8cfb7033e9f4bfc3009e34282a065cd5560f75b44bd323` |
| `news-chain` | `1b36b678b5272a7a49b497daa0ef8dca309fb8cb35e9e05caf1133605660b3b0` |
| `ipfs-api` | `41dfd3134625939a8081a97f7c199e4a0e3a7db4ddedfd8ca72c26294aaf4de4` |
| `evidence-search` | `15b16e937da4506af14c94844d60a0e9668d09d02b5afe39465f4652c530e2e9` |
| `source-router` | `6dbd7503718bf9e2fe2e3586fce50641a13e29bcbb9afab421d687ad88cab596` |
| `gateway` | `0065ca39a046ac6400e6f8e3df9381245bc67e6b45288fc69eaee59e3433abcf` |
| `admin` | `3bca953e02f0b953ee52adee4c6ba0d24c9815a6e924ecde65434d84ca52cb0d` |
| `web-classic` | `10befa16e5b0b5fcb0ab6535cadc9c6ae5dfef81a0831722aefe3edb4e009f8f` |

The operator's `kubectl get pods -A` output confirms that the Admin `imageID` troops, Evidence Search (two pods), Gateway, Generate Assertions, IPFS API, News Handler, Source Router, Validate Assertions (three pods) and front tend exactly match the `build.json` diversions. This is how the `5a1e011597431c50e0a3aeba93dbbafe5feb4380` commit building job is linked to the nine implementation components observed in implementation. `news-chain` appears in the artifact although the pipeline selected Blockchain OFF and was not observed in execution, a result consistent with that mode. Keycloak, MongoDB, Kafka and Traefik were not built in this job and keep the separate dibests recorded above.

The host K3s no repository checkout Git or Skaffold installed; the route found within the cache volume of the runner was a directory, not a usable executable. `5a1e011597431c50e0a3aeba93dbbafe5feb4380`, the manifests of the profile were reconstructed in reading only `skaffold.yaml`:: the 12 Kustomize plus the YAML raw with `kubectl kustomize` v5.7.1, generating 43 objects. The image references were mapped with the `build.json`: the nine active images of the profile were referenced (Validate Assertions in three workers), while `news-chain` It doesn't appear on the profile's render. Those nine dibests match all the `imageID` of the K3s. This closes the checkout / profile link → building device → renderized references → images executed; is a reconstruction with Kustomize v5.7.1 and the device provided, not an output byte-a-byte of Skaffold v2.17.3. It does not show complete equality of each field of the renderized manifesto with the living state of the API Kubernetes.

The inventory of Secrets of preproduction was consulted by name, type and date of creation, without reading values or internal keys. `apis` (APIGateway, MongoDB, News Handler, search, Source Router and validators), data and identity in `infra` (Keycloak, PostgreSQL, MongoDB and Mongo Express), the credentials of the GitLab by namespace, TLS of frontKeycloak/ origin and material Ethereum/K3s. The application references consulted were recreated 02-11-2026; TLS, pull secrets, keystors and Helm releases have different antiques. This evidence does not allow infer if each secret remains in force, who is responsible, where the external copy is kept or when it was last rotated.

The repository contains `scripts/k8s/backup-mongodb.sh`, which can generate a compressed `mongodump` file from the application base with manifesto and SHA256 sum on the operator machine. The existence of the script does not prove that it has been executed, that the file is encrypted or outside the host, or that there is a tested restoration. An equivalent copy mechanism of Keycloak / PostgreSQL was not found in this review; its actual status depends on the operator's operational information.

The 07-11-2026 operator stated that he himself keeps the application secrets, GitLab CI, TLS and Keycloak; he has no external copy or defined rotation criterion. He also stated that there are no copies of MongoDB or Keycloak / PostgreSQL yet and stated that there is no production environment. These data describe the situation of **preproduction**: no non-existing deployment is attributed to production, and no restable copy of preproduction is inferred. No last copy date or restoration test to register. The inventory is closed with documented deficiency; the protection, external encryption and restoration test belong to S08 and are a prerequisite for S09 migration. The rotation and custody of secrets require a subsequent operational plan; the risk is not declared to be resolved by the closure of the inventory.

<a id="perfil-apis-frontend-prod-matriz-declarada-de-entrada"></a>
### `apis-frontend-prod` profile: declared input matrix

The reconstruction of the profile generates 43 objects: 11 Services, 3 Ingress and 0 NetworkPolicy. The three rules of the declared Ingress use `assermetry.com` and `pathType: Prefix`:

| Reported entry | Backend Kubernetes | Port of Service | evidence / scope |
| --- | --- | --- | --- |
| → Cloudflare → Traefik (`443`) → `/gui` client | `frontend/frontend-service` | `80` | Ingress `frontend-ingress`; operator confirms smoke test with client certificate |
| → Cloudflare → Traefik (`443`) → `/backend` client | `apis/gateway` | `8500` | Ingress `gateway-ingress`; route declared, without inferring all API calls |
| → Cloudflare → Traefik (`443`) → `/auth` client | `infra/keycloak` | `8080` | Ingress `keycloak-ingress`; includes the OIDC return observed in the smoke test |

The other Services in the profile are `apis/admin-service:8400`, `evidence-search:8074`, `generate-asertions:8071`, `ipfs-fastapi:8060`, `news-handler:8072`, `source-router:8075` and `validate-service-{1,2,3}:8070`; all are `ClusterIP` and do not appear as backends Ingress in this render. This does not mean they do not receive internal traffic. NetworkPolicy was not generated and the previous inventory did not observe such objects in the cluster; therefore, there is no evidence of isolation Kubernetes default-deny. The internal flows between APIs, MongoDB, Kafka, IPFS and external services are derived below the configuration / code; no connections have been measured or all the roads in operation confirmed.

The living consultation of 07-11-2026 confirms the presence of the 11 Profile services as `ClusterIP`, the three Ingress with Traefik class, host `assermetry.com` and address `135.181.80.57`and no remedy `NetworkPolicy` In the cluster. The summary outcome of Ingress does not show the routes, so the routs of the table remain backed by the reconstructed manifests. Traefik is the only one `LoadBalancer` observed, with ports 80/443 and NodePorts 31344/32699The column. `PORTS 80` of `kubectl get ingress -o wide` does not demonstrate the absence of HTTPS: direct connection to Traefik 443 has already submitted the certificate of origin of `assermetry.com` and their chain / hostname were validated separately.

Outside the API / front-line, `apis/news-chain:8073` and `blockchain/geth-bootnode:30303/TCP,UDP`, `geth-miner:30305/TCP,UDP y 8557/TCP` and `geth-rpc-endpoint:8555/TCP, 8556/TCP y 30304/TCP,UDP` Services persist; all are `ClusterIP` (the bootnode is headless). The previous reading of pods showed no `news-chain` or Geth containers, in line with Blockchain OFF. The 07-11-2026, the old API `Endpoints` returned `ENDPOINTS <none>` for `apis/news-chain` (213 day service); K3s warned that API is obsolete from v1.33. The current API `EndpointSlice` showed `news-chain-zn7ss` (IPv4), with `PORTS <unset>` and `ENDPOINTS <unset>`. In `blockchain`, the EndpointSlices `geth-bootnode-q76jl`, `geth-miner-9r5kc` and `geth-rpc-endpoint-gblvt` also show `PORTS <unset>` and `ENDPOINTS <unset>`. The four persistent Services lack the recorded backends in the observed EndpointSlices, consistent with Blockchain OFF; this does not remove those objects or prevent them from receiving backends if the mode is changed. The other infrastructure services include Kafka, MongoDB, IPFS, Keycloak, PostgreSQL, Grafana, Loki, Kafdrop and Mongo Express; their presence does not test specific connections.

The 07-11-2026's EndpointSlices group consultation shows backend addresses and the expected port for the ten active `apis` Services (Admin, Evidence Search with two addresses, Gateway, Generate Assertions, IPFS API, News Handler, Source Router and three validators), `frontend/frontend-service:80` and the nine `infra` Services (Grafana, IPFS, Kafdrop, Kafka, Keycloak DB, Keycloak, Loki, Mongo Express and MongoDB). `apis/news-chain` continues with port and endpoints `<unset>`. This is confirmed by the 11 Services' backend record of the API / front and nine infrastructure; the `-o wide` view does not show `ready` conditions or measure network traffic. The prior reading of the pods status and the smoke test provide separate evidence of availability for main loads.

<a id="flujos-internos-y-salidas-previstos-por-configuración"></a>
### Internal flows and outputs planned by configuration

The following matrix comes from the ConfigMaps, Deployments and Checkout code associated with deployment. It emulates configured destinations and Service ports; it does not measure connections or prove that each function has been executed. The alternative or Blockchain OFF destinations remain conditional.

| Origin | Destination and port planned | Status or function |
| --- | --- | --- |
| `gateway` | `news-handler:8072`, `ipfs-fastapi:8060`, `generate-asertions:8071`, `admin-service:8400`, `keycloak.infra:8080` | Keycloak Proxy / API and JWKS according to `gateway-config`; `news-chain:8073` is configured but does not have backend with Blockchain OFF |
| `admin` | `generate-asertions:8071`, `source-router:8075`, `news-handler:8072`, `kafka.infra:9092`, `mongodb.infra:27017` | APIs, Kafka responses and MongoDB persistence according to shared Mongo configuration and client |
| `news-handler` | `kafka.infra:9092`, `mongodb.infra:27017`, `ipfs-fastapi:8060`, `admin-service:8400` | Orchestra, persistence and responses; `news-chain:8073` is set but without backend |
| `generate-asertions`, `validate-worker-{1,2,3}`, `ipfs-fastapi` | `kafka.infra:9092`; `ipfs-fastapi:8060` from generation / validation; `ipfs.infra:5001` from `ipfs-fastapi` | IPFS messaging and storage; each validator also configures `evidence-search:8074`, `source-router:8075` and `admin-service:8400` |
| `source-router`, `evidence-search` | `mongodb.infra:27017`; `admin-service:8400` from Source Router | Routes, profiles and evidence cache in MongoDB |
| `keycloak`, `kafdrop`, `mongo-express`, `fluent-bit` | `keycloak-db.infra:5432`, `kafka.infra:9092`, `mongodb.infra:27017`, `loki.infra:3100` respectivamente | Identity, Kafka console, MongoDB console and sending of logs; Fluent Bit also consults `kubernetes.default.svc:443` |
| APIs for search / evidence and LLM providers | External HTTPS `443` and DNS of the `53` cluster | Exa / Tavily, OpenRouter and other configurable providers; Evidence Search can download URLs documents obtained in search. Effective destinations depend on configuration and requests |

The MongoDB helper supports `MONGO_URI` explicit or host / port from environment variables, with default value `mongodb:27017`; the matrix uses the observed Service, without reading Secrets or affirming the effective value of those variables in the pods. The services of Blockchain OFF still keep RPC URLs configured (`geth-rpc-endpoint.blockchain:8555`), but have no active endpoints. The 07-11-2026 operator confirmed that he himself assumes the review and maintenance of this matrix and that he knows no additional legitimate external or operational flows. That confirmation is a scope statement, not a comprehensive measurement of connections. The absence of NetworkPolicy alone does not demonstrate which connections are allowed or used.

<a id="contrato-de-salida-de-s00-para-s01"></a>
## S00 output contract for S01

S01 receives environment-validated configuration using [`prepare-kube-access.sh`](../../scripts/ci/prepare-kube-access.sh): SSH destination, port and user; key host set for host / port; CI SSH identity; CA and TLS expected name of K3s; tunnel endpoint; kubeconfig with revised privileges. If any of these contracts are missing, if the host key does not correspond to host / port, if CA is not a certificate or if the kubeconfig retains the TLS omission. The current source of host key and CA is the SSH session accepted by the operator under TOFU; the fixing prevents silent changes, but does not eliminate the risk of accepted origin. The same interface should serve preflight, deploy, bootstrap, rollback and remote synchronization. No secret value is versioned or printed in evidence.

S01 was activated in preproduction with the `5a1e0115` commit; the `#3039935585` web pipeline completed build, preflight and deploy of the `apis-frontend-prod` profile. The 10 variables are protected with `prod/*` scope; the four credentials also Masked / Hidden. The operator maintains the shared credential clustering-admin as accepted risk and not as minimum RBAC. GitLab Free does not offer Protected Environments. The engine uses fixed key host and CA / TLS K3s, with accepted TOFU provenance; do not use `ssh-keyscan` or `insecure-skip-tls-verify`. The public certificate of origin was validated manually against the official RSA root and then by means of the CI `#3040405655` preflight.

The 07-11-2026 was published in `8d4731d` `scripts/ci/verify-served-tls.sh`, a machine parametered by namespace, Service, port, TLS name, CA file and SHA256 print expected from that CA. Open a portal-forward limited to `127.0.0.1`, check the public root print and require OpenSSL to value the chain, validity and hostname of the certificate served; clean the process and the temporary files. The `check_phase6_origin_tls` Job retains the TLSStore check and gets the public root by HTTPS from the configured URL, with a print set before relying on it. No request for the Secret or `tls.key`. The specific Service, name and root configuration is in YAML variables of the job, outside the engine. The new preflight was passed on `#3040394139` and `#3040405655`; the result `#3039935585` corresponds to the previous control.

**Status to resume:**the kind inventory and preproduction, firewall, edge, certificates, digests, Secrets references and CI variables is documented. S01 is deployed in preproduction and the functional speed test of GUI / login / orders / detail passed. `postTFM` limits push / merge to Maintainers; GitLab Free does not offer Protected Environments. The CI key is separate from the interactive one; the operator accepts TOFU for host key / CA and cluster-admin in CI. The GitLab's Hidden variable was not contrasted byte to byte. The automatic verification of the certificate served passed on CI without reading `tls.key`; the automatic rollback routing in actual failure was not tested on K3s.**Next step when you resume:**start S02. S08 must provide external encrypted copies and tested restoration before S09. Keep the risks of cluster-admin and TOFU as accepted; test the automatic activation of the rollback before production. Do not use `ssh-keyscan` or omit TLS validation.**S00 result and limits:** secret holder and identified matrix; absence of external copy / rotation and registered MongoDB / Keycloak backups. The operator confirmed the 07-11-2026 that the `https://assermetry.com/gui` Smoke Test (GUI, login, query and detail) used the Cloudflare client certificate in the browser. The 3 rule was Active / Block and combines the mTLS gate with public routs; valid mTLS access operational evidence is documented, without telemetry independent of the status of the client certificate. The operator accepts the cluster-admin shared credential of CI as residual risk; it is not presented as minimum RBAC. SHA → build → render-built → effective `apis-frontend-prod` images is documented; the local render used Kustomize independently and did not compare all fields against living objects. The action, status and sample of Cloudflare events are documented below; the revised samples did not show false positives, with scope limited to those events. The safe automatic check of the TLS certificate of origin was then passed on `#3040405655` without reading the Secret's private key. If an active exposed secret or a direct-administration route appears, apply P0 containment and record the result before following.

<a id="recogida-repetible-de-metadatos-kubernetes"></a>
## Repeated collection of Kubernetes metadata

[`collect_k8s_inventory.py`](../../scripts/security/collect_k8s_inventory.py) is a unique reading engine parametered by context and environment label. Select only names, status, images and identifiers, Service types, Ingress hosts and NetworkPolicy names / types. Do not consult Secrets, ConfigMaps values, environment variables, logs or complete manifests. Your JSON output includes UTC time and `complete`; if any query fails, leave `complete=false` and end with 3 code. It does not determine by itself SHA of deployment, Cloudflare rules, firewall, CI RBAC or external exposure.

04-11-2026 Local Test: `--context kind-trust-news --environment local-kind` ended with `complete=true`, 3 nodes, 20 Deploments, 7 StatefulSets, 3 DaemonSets, 34 pods, 27 Services, 3 Ingresses and 0 NetworkPolicies. The temporary output was stored in `/tmp/s00-kind-inventory.json`; it was not incorporated into the repository. A non-existent context returned `complete=false` and 3 code.

<a id="1-obtener-la-clave-pública-por-un-canal-independiente"></a>
### 1. Get the public key through an independent channel

Enter the **server console into Hetzner Console**, not through the SSH connection being prepared. Identify the host keys that `sshd` uses and show the public and its footprint; never copy the private key:

```bash
sudo sshd -T | awk '$1 == "hostkey" { print $2 }'
sudo cat /etc/ssh/ssh_host_ed25519_key.pub
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub -E sha256
```

If `sshd` does not use that route or does not exist, take the public route corresponding to an active `hostkey`. Keep the full line starting with `ssh-ed25519` (or active algorithm) and the SHA256 footprint to compare it to the VM. The print alone is not enough to build `known_hosts`.

<a id="2-preparar-la-vm"></a>
### 2. Prepare VM

From the root of the checkout, define **localmente**, without gluing its values in Git or in the chat, `HETZNER_HOST`, `HETZNER_USER` and `HETZNER_KEY` for this operation; the access pattern is in the [guide K3s](../deploy/skaffold-server.md#2-accesses-and-variables). Check that the private key already exists; if `test` fails, stop. Create a new trust file for this operation and paste the public line obtained from the console when `read` requests it:

```bash
test -r "$HETZNER_KEY" && echo 'Clave privada accesible'
install -d -m 700 "$HOME/.ssh"
export VERIFIED_KNOWN_HOSTS="$(mktemp "$HOME/.ssh/s00-known-hosts.XXXXXX")"
read -r -p 'Clave pública de host de Hetzner: ' HOST_PUBLIC_KEY
printf '[%s]:2222 %s\n' "$HETZNER_HOST" "$HOST_PUBLIC_KEY" > "$VERIFIED_KNOWN_HOSTS"
chmod 600 "$VERIFIED_KNOWN_HOSTS"
ssh-keygen -lf "$VERIFIED_KNOWN_HOSTS" -E sha256
```

Compare the print print on the VM with the Hetzner Console print. They must match exactly. The entry uses the exact `HETZNER_HOST` host or IP and the SSH 2222 port; if any is changed, a corresponding entry must be prepared. Do not use `ssh-keyscan` as a source of confidence.

<a id="3-verificar-la-conexión-y-el-contexto-k3s"></a>
### 3. Check the connection and context K3s

```bash
ssh -T -o BatchMode=yes -o IdentitiesOnly=yes \
  -o StrictHostKeyChecking=yes -o UpdateHostKeys=no \
  -o UserKnownHostsFile="$VERIFIED_KNOWN_HOSTS" \
  -i "$HETZNER_KEY" -p 2222 "$HETZNER_USER@$HETZNER_HOST" \
  'command -v python3 && command -v kubectl && kubectl config current-context'
```

This reading should show the Python and `kubectl` routs and the host K3s context. If SSH reports missing / changed key or the context does not correspond to Hetzner, stop. This SSH check does not replace the future validation of S01 CA / TLS name.

<a id="4-extraer-y-revisar-el-informe"></a>
### 4. Extract and review the report

The script travels through `stdin`; it is not installed in Hetzner or using the kind context of the VM. The context is taken from the `kubectl` of the remote host. Save the output in `/tmp`, outside the repository:

```bash
umask 077
ssh -T -o BatchMode=yes -o IdentitiesOnly=yes \
  -o StrictHostKeyChecking=yes -o UpdateHostKeys=no \
  -o UserKnownHostsFile="$VERIFIED_KNOWN_HOSTS" \
  -i "$HETZNER_KEY" -p 2222 "$HETZNER_USER@$HETZNER_HOST" \
  'ctx=$(kubectl config current-context) && python3 - --context "$ctx" --environment hetzner-preprod' \
  < scripts/security/collect_k8s_inventory.py \
  > /tmp/s00-hetzner-inventory.json
python3 -m json.tool /tmp/s00-hetzner-inventory.json >/dev/null
python3 - <<'PY'
import json
with open('/tmp/s00-hetzner-inventory.json') as source:
    report = json.load(source)
print('context:', report['context'])
print('complete:', report['complete'])
print('counts:', {kind: len(items) for kind, items in report['resources'].items()})
print('errors:', report['errors'])
PY
```

`complete=true` and `errors=[]` indicate that all the readings requested were completed; they do not alone demonstrate the safety of preproduction. The JSON contains infrastructure metadata, although not Secrets: share it only through the authorized working channel and do not upload it to Git. If you fail any step, report the **without** error message to paste private keys, kubeconfig or secret variables. This collection does not change the cluster.

<a id="reanudación-s01--estado-local-al-07-11-2026"></a>
## S01 Resumption - local status to 07-11-2026

The `scripts/ci/prepare-kube-access.sh` parametered engine is connected locally to the `.kube_access` common block, used by `check_phase6_origin_tls`, `deploy` and `bootstrap_mongodb`; `rollback` also refers to that block. The connection creates the access files in a private work directory, sets the SSH identity using `known_hosts`, sets the Kubernetes tunnel and configurates CA / TLS name; they were removed from the `ssh-keyscan` and `--insecure-skip-tls-verify=true` pipeline. `sync-remote-files.sh` now requires `known_hosts` and restricts SSH / SCP to code authentication with strict check. The preflight stopped reading the Secret `trustnews-origin-tls` and its `tls.key` on the run; it retains the TLSStore reference check. The certified / key partner verification is no longer CI and remains as an outstanding operational control.

The change of GitLab `prod` environment was left in the local `49c270b` commission; the subsequent S01 integration remains uncommitted. Both are local changes, not published, and no pipeline has been executed. The alias `prod` corresponds to the only Hetzner of preproduction; there is no separate production.

<a id="contrato-pendiente-de-variables-del-motor"></a>
### pending contract of engine variables

The following values should be available in each job using `.kube_access`. The common variables and the only shared `KUBECONFIG_DATA` variable must be **of** project.protected and with `prod/*` field. The secrets must remain Masked / Hidden when GitLab accepts the format. Do not enter server particular values into the engine.

| Variable GitLab | Type | Uso |
| --- | --- | --- |
| `HETZNER_IP` | Existente; protegida | Host SSH (mapped to `DEPLOY_ACCESS_SSH_HOST`); target scope `prod/*` |
| `HETZNER_USER` | Existente; protegida | SSH user; target area `prod/*` |
| `HETZNER_SSH_KEY_B64` | Existente; secreto | SSH private key encoded in Base64; target area `prod/*` |
| `HETZNER_SSH_KNOWN_HOSTS_B64` | New; trust | `known_hosts` set; existing with `prod`, Protected and Visible field. Expand to `prod/*`. Footprint matches accepted TOFU, not independently verified |
| `DEPLOY_ACCESS_SSH_PORT` | New; configuration | `2222`; existing with `prod`, Protected and Visible field. Expand to `prod/*` |
| `KUBECONFIG_DATA` | Existing; secret; **cluster-admin accepted for CI** | The operator decides to retain the current credential. He thinks he generated it from the same server, but he doesn't remember the exact user / origin. `sysadmin@trust-news-prod` kubeconfig responded `yes` to `kubectl auth can-i '*' '*' --all-namespaces`; the GitLab Hidden value cannot be compared. The operator accepts that the jobs that receive it will have these global privileges |
| `K3S_CA_B64` | New; trust | CA K3s; existing with `prod`, Protected and Visible range. Extend to `prod/*`; SGH / TofU provenance accepted as residual risk |
| `DEPLOY_ACCESS_KUBE_CONTEXT` | New; configuration | `default`; existing with `prod`, Protected and Visible field. Expand to `prod/*` |
| `DEPLOY_ACCESS_KUBE_CLUSTER` | New; configuration | `default`; existing with `prod`, Protected and Visible field. Expand to `prod/*` |
| `DEPLOY_ACCESS_KUBE_TLS_SERVER_NAME` | New; configuration | `127.0.0.1`; existing with `prod`, Protected and Visible field. Expand to `prod/*` |

The code does not set the port, context, cluster name or TLS name: they are supplied in the time of execution. The operator confirms that it created the six new variables of the engine as project variables with `prod`, Protected and Visible scope; they must be extended to `prod/*` to match the `prod/<perfil>` names. The operator decides to keep the current `KUBECONFIG_DATA` as a unique credential for all profiles and accepts for CI the global permissions associated with `sysadmin` administrative kubeconfig; the Hidden byte value cannot be compared to byte. The GitLab environment is formed locally as `prod/$PROFILE`.

07-11-2026's capture of Settings > CI / CD confirms 10 project variables with Environment scope `prod/*` and Protected. `HETZNER_IP`, `HETZNER_SSH_KEY_B64`, `HETZNER_USER` and `KUBECONFIG_DATA` also appear Masked and Hidden. The values are not visible. The scope matches the planned dynamic `prod/<perfil>` environments.

Cloudflare Security rules capture from 07-11-2026 shows five custom rules in this order: (1) `Maintenance lock - assermetry.com`, Block action, Disable, 0 events; (2) `Permanent mTLS - Keycloak administration`, Block, Active, 0; (3) `Temporary mTLS and public path gate - assermetry.com`, Block, Active, 241; (4) `Permanent block - non-public resources`, Block, Active, 0; (5) `Permanent block - unexpected backend methods`, Block, Active, 0. This confirms the order, state shown, action and visible counters at the time of capture; the IU does not show in that view the time interval of events, the detail of the requests and the stage of the rouleset. The maintenance rule is disabled and currently does not protect the hostel according to its visible status. To interpret the 241 events of the third rule, you need to open your events and review period, result and pattern, without changing the rule.

The Security Events capture filtered by the 3 and `Last 24 hours` rule ID shows a sample of records dated the 07-11-2026 between 11:59 and 13:27 CET. The visible rows have `Block` action and geographical origins shown as the United States, the Russian Federation, the Netherlands, Singapore, the United Kingdom and France; the IP are written. The rows are contracted, so no URI is observed, coincident fields, agent or motive per event. This credits blockages recorded by that rule in the selected window, but geolocation alone does not allow to qualify traffic as malicious or to demonstrate failed mTLS attempts. You need to expand one or more representative events and review your application / match fields with hidden identification data.

3-rule expanded event: 07-11-2026 to 11:59:42 CET Cloudflare recorded `GET https://assermetry.com/gui/2019/wp-includes/wlwmanifest.xml`, without reference or query string, and applied `Block`. The agent declares Chrome 78 in Windows 10; they are omitted from the IP and Ray ID inventory. The route corresponds to the `wlwmanifest.xml` manifest under `wp-includes`, a regular WordPress discovery check; this is consistent with automated survey towards a route not specific to the GUI, but an isolated event does not demonstrate intention or allow to conclude that all blocked requests are of the same pattern. Review a few additional samples to distinguish generic scanning from legitimate routs affected, without exposing IP / Ray ID.

In the subsequent capture there are two additional expanded events of the same rule and minute: direct `GET` requests to routes with the same `/wp-includes/wlwmanifest.xml` suffix under `/gui/...` prefixes (the capture appears to show `shop` and `2018` segments). Both were blocked. The pattern's repetition reinforces the interpretation of non-existing WordPress routing in the GUI, although the second path level and small text reading in the capture are not completely clear; IP or Ray ID are not used for correlation. Up to these samples there is no evidence that functional routes of the application have been blocked.

Checkout inspection shows that `apis-frontend-prod` manages namespated resources of `apis`, `frontend` and `infra`; `blockchain-prod` namespated resources of `blockchain`; `infra-prod` also applies ClusterRoleBinding / ClusterRoleBindingfor Fluent Bit; and `traefik-prod` installs Helm in `kube-system`, with resources that may include permits and cluster-scoped objects. The current CI credential covers these operations by explicit decision of the operator and conserves cluster-admin. For future privilege reduction, separate the cluster-scoped installation / configuration from the routine namespated updates and list verbs / resources / namespaces / names from each render; do not grant general RBAC administration permission to the main CI routine.

<a id="puerta-aplicada-antes-de-publicar-y-ejecutar"></a>
### applied gate before publishing and running

1. **Accepted as risk:** the key host and CA were obtained by SSH with TofU origin, without independent verification.
2. **Accepted as risk:** `KUBECONFIG_DATA` contains administrative credential and the deployment jobs have clustering-admin permissions; it does not extend to build / test jobs.
3. **Recorded by capture:** the 10 variables show `prod/*` and Protected; the four secret credentials also Masked / Hidden. No values or global scope are observed.
4. The privileged jobs assign `environment.name: "$DEPLOY_ENVIRONMENT/$PROFILE"`, with `prod` as prefix, and the UI list is limited to the four agreed profiles.
5. The CI cut-off change was revised and published in `postTFM`; the `#3039935585` web pipeline completed build, preflight and deploy of the API / front profile. No bootstrap or rollback was run.

The local static review of 07-11-2026 confirms that `PROFILE` offers only the four profiles requested; access jobs use `environment.name: "$DEPLOY_ENVIRONMENT/$PROFILE"` with `prod` prefix, consistent with `prod/*` variables; the valid engine inputs, fixed key host, CA and endpoint TLS; `sync-remote-files.sh` requires strict SSH. The validation in Pipeline Editor shows correct syntax; the workflow does not create pumpkin per push and the deployment was started manually. `deploy` requires the `build` device; the MongoDB postdeploy is non-mutant verification. The `#3039935585` web pipeline passed for `PROFILE=apis-frontend-prod`, `DEPLOY_ENVIRONMENT=prod`, `BLOCKCHAIN_ENABLED=OFF`: build, preflight and deploy successful; rollback omitted. The operator confirms GUI, login, order recovery and detail opening; it also confirms that this session used the Cloudflare client certificate. This is operational evidence of mTLS access valid under the active rule, without telemetry independent of the state of the client certificate. In that initial pipeline the TLS certificate of origin was only validated manually and the CI preflight verified the TLSStore reference; the new preflight did validate the certificate served in `#3040405655`. Keep the TOFU and cluster-admin risks; do not repeat pipeline without change required.

<a id="diseño-por-perfiles-solicitado-el-07-11-2026"></a>
### Profile design requested the 07-11-2026

The operator needs the `apis-frontend-prod`, `infra-prod`, `traefik-prod` and `blockchain-prod` profiles, and decides to use the current Kubernetes administrative credential for all; accepts the cluster-admin privilege in CI and will be the only one to launch deployments. The four privileged jobs locally assign `environment.name: prod/$PROFILE`; the UI list of `PROFILE` is limited to these four names. Variables plan: host / SSH / known_hosts / CA / common and unique `KUBECONFIG_DATA` parameters with `prod/*` scope; relevant variables 10 should be left with that scope and Protected, keeping Masked / Hidden in secrets.

A shared credential must cover the binding of the operations of the four profiles; the operator being the only one to launch jobs limits who starts deployments, but not the token permissions or the impact of an altered pipeline. In addition to the application of namespated manifests, the API / front file runs scripts that make `pods/exec` in `infra` (initialization and index changes of MongoDB) and `apis` (reading / writing of orders and scaling / reboot of deploys and StatefulSets), and modifies a Blockchain ConfigMap. `infra-prod` includes ClusterRole / ClusterRoleBinding from Fluent Bit; Traefik uses Helm in `kube-system` with potentially clustering resources. The authorisation does not therefore amount to just updating Deploments. Next step: complete the verb / resource matrix from manifests and commands, identify which cluster-scoped permissions can be presupplied outside the pipeline and then define the common identity. GitLab has not been changed or the cluster.

<a id="inspección-de-certificado-servido-sin-leer-el-secret"></a>
### Certificate inspection served without reading the Secret

The repository declares `TLSStore/default` in `kube-system` pointing to `trustnews-origin-tls`, and the profile Traefik exposes `websecure` with local traffic policy. To recover evidence of the active certificate without requesting the Secret object (which would also contain `tls.key`), a temporary port--forward to the Service Traefik can be opened and a local handshake TLS with SNI `assermetry.com`. The Service and the port-forward do not change Kubernetes resources; do not run `kubectl get secret`.

In the K3s host management session, check first that the Service publishes 443 and that `openssl` is available:

```bash
kubectl get service traefik -n kube-system -o jsonpath='{range .spec.ports[*]}{.port}{"\n"}{end}'
command -v openssl
```

If the 443 port appears, in a terminal keep the port-forward:

```bash
kubectl port-forward -n kube-system service/traefik 18443:443
```

In another terminal of the same host, only the public certificate submitted for the requested SNI and show subject, issuer, validity, SAN and print:

```bash
openssl s_client -connect 127.0.0.1:18443 -servername assermetry.com -showcerts </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName -fingerprint -sha256
```

Stop the port--forward with Ctrl-C. This procedure does not consult the Secret or transmit its private key; it does not alter public traffic. Record the result (without kubeconfig, Secrets, IP / Ray ID or other identification data). The output allows you to check which certificate you deliver Traefik and observe SAN / dates / emitter, but `openssl x509` alone does not value the chain of trust. If the issuer confirms an Cloudflare Origin CA, the chain cryptographic validation should use the relevant official public root and check hostname; do not download or trust a root without verifying its origin.

The 07-11-2026, the `service/traefik` port--forward responded `Forwarding from 127.0.0.1:18443 -> 8443`. The local handshake with SNI `assermetry.com` presented a certificate with `O = "CloudFlare, Inc.", OU = CloudFlare Origin CA, CN = CloudFlare Origin Certificate` subject, `C = US, O = "CloudFlare, Inc.", OU = CloudFlare Origin SSL Certificate Authority, L = San Francisco, ST = California` emitter, 11-08-2026 15:34:00 GMT to 10-08-2028 15:34:00 GMT, SAN `DNS:assermetry.com` and SHA256 `0A:82:C8:13:C6:BC:CA:ED:EE:C2:83:7B:14:68:1E:20:D5:6A:E5:27:A8:A0:9E:42:D3:5A:90:BF:44:06:1B:7F` footprint. The issue is in line with Cloudflare Origin CA; this does not yet demonstrate a valid chain or that the certificate remains valid in front of the node clock. The official documentation of Cloudflare offers the Origin CA RSA and ECC roots and warns that these certificates are encrypted the Cloudflare-origin section, not the direct access of the browser ([Cloudflare Origin CA](https://developers.cloudflare.com/ssl/origin-configuration/origin-ca/)). The operator downloaded the RSA root linked from that documentation by HTTPS (`developers.cloudflare.com/ssl/static/origin_ca_rsa_root.pem`); subject and issuer match (`C = US, O = "CloudFlare, Inc.", OU = CloudFlare Origin SSL Certificate Authority, L = San Francisco, ST = California`), 23-08-2019–15-08-2029 GMT validity, SHA256 `D3:C7:E8:5C:91:70:7F:C0:A1:2A:BC:5D:88:26:67:47:AA:4F:A8:E7:B1:62:F6:33:FF:B3:C9:D9:89:94:76:20` footprint. The operator kept the public certificate presented in `/tmp/assermetry-origin-leaf.pem` and executed `openssl verify -verbose -show_chain -CAfile /tmp/cloudflare-origin-ca-rsa-root.pem -verify_hostname assermetry.com`; the result was `OK`, with the 0 depth chain (Origin CA certificate served) and the 1 depth (RSA root configured as a broad trust). This confirms signature / chain to the specified root and matching of the hostel, using the K3s host clock; it does not check that the browser's direct access should rely on Origin CA or validate other names / endpoints. The Secret `trustnews-origin-tls` and its private key were not consulted. The check ended with the stopped-forward portal and both temporary files removed.
