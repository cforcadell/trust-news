<a id="auditoría-contrastada-de-seguridad--codex"></a>
# Contrast security audit - Codex

Date: **3 November of 2026**. Rama examined: `postTFM`. Base: `3f1b154187cf9c10d3511227c014f43f2f94d901`, with previous local documentary changes. Target environment: Hetzner / K3s, profile LIGHT / SMART.**Static review and local tests; non-certification of production.**

<a id="alcance-fuentes-y-criterio-de-disputa"></a>
## scope, sources and dispute criterion

The two audits have the same initial value. No one prevails by authorship: each statement is accepted, nuanced or rejected according to the evidence of the checkout and `docs/`.

- **A - Audit provided:** [full copy of the text received](security_review_provided.md), with `EXT-*`, `INT-*` and `OPS-*` references.
- **B - Copilot Review:** [security_review_copilot.md](security_review_copilot.md), moved from `SECURITY-REVIEW.md` without changing its content.
- **Additional evidence:** [analysis of existing Hetzner](hetzner-security-analysis.md), [external tests of 02-11](../deploy/assermetry-external-pentest-2026-11-02.md), [runbook productivo](../deploy/skaffold-server.md), [deployment de v0.0.13](../deprecated/deploy/main-posttfm-hetzner-smart-light.md), [v0.0.12 historical closure](../releases/v0.0.12.md), [incidents](../issues.md) and [roadmap](../next_releases.md).
- **Revised code:** Gateway and middleware, Admin, News Handler, generation, client / model of quotas and download of Evidence Search; CI, Skaffold, entry / Traefik, Kafka / MongoDB / Geth / services manifests, Dockerfiles, copies / restoration and related security tests.

The active configuration of Cloudflare, Hetzner, K3s, RBAC, Secrets and the images of the pods have not been consulted. Nor have attacks, migration, restoration or modification been carried out against production. The 02-11 evidence is documentary evidence from another session, not new evidence from this audit. No complete VCE scan or comprehensive review of solidarity, front or all Kafka consumers has been performed.

**States:**confirmed in code / configuration; locally reproduced with doubles; historically observed; operational verification pending; conditioned to enable a function. An absence in the repository does not show an absence in the server.**Gravity and priority are different.** High describes impact and operating conditions; P0 blocks the following unsafe automated deployment or requires immediate containment if exposure is confirmed; P1 blocks the beta open; P2 is posterior or conditioned hardening. CVSS is not assigned without sufficient data. An SSRF → Admin / Kafka chain can have critical impact; that chain has not been demonstrated from the Internet.

<a id="resultado-de-la-confrontación"></a>
## The outcome of the confrontation

| Point in dispute | Audit A | Audit B | Independent resolution |
| --- | --- | --- | --- |
| Identity of deployment | OPS-01/02: high | 1 finding: critical | They both identify real code. **Alta / P0**, with potential impact on the cluster; "exploitable criticism" is not accredited. SSH and TLS are two different controls. |
| SSH + API K3s | Proposes to set host and CA / name | Same correction | Accepted. A properly authenticated SSH tunnel mitiges external interception of the internal TLS, but today the SSH bootstrap does not set identity either. Cloudflare does not protect this route. |
| Admin and red interna | INT-01/02: high | High, potential exposure | Accepted as side risk. Admin is `ClusterIP`; no public Congress has been identified. `ClusterIP` does not authenticate the caller or prevent access between pods. |
| SSRF | EXT-01: High potential | It doesn't develop it. | A provides relevant coverage. There is validation of IP and readdresses; there is a lack of binding that resolution to the connection. It's not "SSRF trivial to private IP," nor is the reclining closed. |
| Quotas and cost | EXT-03/04: stockings | It doesn't develop them. | **They are raised to high / P1** due to additional local LIGHT defects. Admin does have `$inc`; that does not turn all routs into atomic or budget reserve before spending. |
| Kafka | INT-03: high; late remediation | It doesn't develop it. | Confirmed PLAINTEXT without SASL / ACL in the revised manifesto. **Isolation and authentication before beta**: to differ entirely to production leaves the integrity of the LIGHT flow open. |
| MongoDB 4.4 | INT-04: high | It doesn't develop it. | confirmed EOL, no proven exploitable CVE. Tripped migration before beta with data to be stored; never direct image replacement on PVC. |
| Recovery | OPS-03: media | 3: average | Both of them are right about incomplete coverage. There are checksum, restrictive permissions and restoration with explicit confirmation; they do not test external encryption, consistency or integral recovery. |
| Geth | LIGHT low; ON high | Media | **Condition, high when enabling.** YAML declares RPC and News Chain to zero replicas; check also the rest of Geth and the effective state. A "medium" universal label loses this context. |
| Bord and mTLS | Favorite architecture; validate status | Favorite base without operational closure | Both partially correct. There is historical evidence and recent external sampling, not just plans; uncertified `403` do not attribute rule or validate JWT / roles or firewall from origin. |
| `PUT` LLM methods | Incompatibility detected | It doesn't develop it. | Documentary conflict confirmed and also described in the 02-11 report. Blocking production conditioned to action / status / exceptions; not demonstrated by authenticated `PUT`. |
| browser headers | EXT-05 pending | It doesn't develop them. | Nginx doesn't declare them. The 02-11 was missing HSTS in the sampled 302/403 responses; framing / reference were observed in 403. A GUI 200 is not to be inspected; it does not claim a global absence. |
| Capacities without JWT | EXT-06: low | It doesn't develop it. | `/capabilities` returns only the Blockchain flag. It is classified as low impact start information, without proven secret; it does not by itself force to add authentication or block beta. The edge mTLS can continue to apply. |
| Historical keys | INT-07, not accredited | No specific conclusion | Two private TLS keys are versioned; Ethereum keystore encrypted also. Active use and unknown scope. Do not infer leakage from Origin CA or print secrets. |
| State of v0.0.13 | "Deploying continues; no complete validation" | Rama not yet ready for production | The guide combines Deploying with reported deployment. Current releases / issues indicate **deployed, acceptance pendente**. Do not confuse acceptance pending with undeployed. |
| "0 confirmed reviews from the Internet" | Extent conclusion | CI Critics | They are not comparable measures: a proven external operating account and the other configuration impact. No "zero vulnerabilities" are certified and no remote criticism is accepted without proof. |

The most important planning discrepancy: it is not consistent to open v0.0.14 leaving CI, SSRF, administrative trust and quotas for v0.0.16. The new **v0.0.13b** is making this closure progress; the [then implementation plan](../releases/v0.0.13b.md) retains the historical reference of priorities. The original audits are retained as sources, not as existing plans.

<a id="registro-de-hallazgos"></a>
## Record of findings

<a id="sec-01--confianza-de-ci-en-ssh-y-k3s-alta-p0"></a>
### SEC-01 - CI Trust in SSH and K3s: high, P0

**Evidence:** [CI, 43–53 lines](../../.gitlab-ci.yml), with `ssh-keyscan`, without explicit `StrictHostKeyChecking=yes` and `kubectl config set-cluster ... --insecure-skip-tls-verify=true`. It corresponds to ISSUE-003/004, OPS-01/02 and B-1.

The acquisition of a key by the same network does not verify its identity. An opponent with the ability to supplant the host or intervene that route could take advantage of the bootstrap. Disable TLS removes another destination authentication. No interception or exfiltration has been demonstrated; the actual permits of kubeconfig were not inspected.

**Close:**environment-parametered deployment access engine: key host obtained by independent channel, strict mode and failure if missing / changing; CA real and TLS name valid for the endpoint of the tunnel, without unsafe jumps. Documented rotation. CA / name / host key incorrect should stop the**x pipeline before reading Secrets, apply or migrate**. Repeat in all the jobs that inherit `.kube_access`, including rollback; use deployment credentials with minimum privileges.

<a id="sec-02--resolución-ssrf-separada-de-conexión-alta-p1"></a>
### SEC-02 - SSRF separate connection resolution: high, P1

**Evidence:** [`_validate_import_url` and `fetch_public_url_text`](../../api/news-handler/main.py), 2290–2404 lines; [`_validate_fetch_url`, readdresses and `_bounded_get`](../../api/evidence-search/app/document_fetcher.py), 308–438 lines. The first resolves with `socket.getaddrinfo` and then `requests` uses the hostname; the second valid DNS and then `httpx` opens the URL. The validated set is not delivered to transport.

Both block initially resolved private destinations and revalidate redirections. There are limits of bytes, retries and timeouts: they should not be taken for granted. News Handler allows non-standard ports; Evidence Search restricts them. News Handler disables `trust_env`; the `httpx` client shown does not disable it expressly, so environmental proxy policy must also be invented.

**Scenario:**a controlled domain changes the response between validation and connection. A malicious response could reach an internal network if the output allows; no reclining against Hetzner has been tested. The subsequent validation of `resp.url` does not reverse a request already sent. The incoming WAF does not control that outgoing destination.**Close:** a common download engine with configurable destination / port policy, linked resolution and connection, preserved TLS and Host / SNI verification, each jump / retry subject to the same policy and total budget. Locking of loopback, local-link, metadata, cluster networks and API K8s from these discards, respecting their legitimate internal dependencies. Test IPv4 / IPv6, mixed DNS, reclining and redirection using controlled infrastructure; do not use real internal services as target.

<a id="sec-03--servicios-sensibles-confían-en-identidad-declarada-alta-p1"></a>
### SEC-03 - Sensitive services rely on declared identity: high, P1

**Evidence:** [Admin](../../api/admin/main.py), 1280–1365 and PUT LLM 1112–1157 client routs, without local authentication; `updated_by` comes from `x-assermetry-admin-user`. [News Handler](../../api/news-handler/main.py), `/orders`, `/news`, events and consistency use `admin=True` by default in several queries. [Gateway](../../api/gateway/main.py) does value role and derives identity / permissions for such public consultations.

A caller with internal access can try to modify quotas / configuration, attribute actions to another operator and consult orders with administrative privileges. There is no evidence of public direct access to Admin or that the external client can impose the `admin` that Gateway builds.

**Close:** engine shared identity and authorization by service, audience, action and resource; verifiable authentication of the caller, user delegation / protected organization and default denial. The OIDC → user / client association should be immutable for the applicant and be resolved on server; the current `sub`-based owner key does not implement that association alone. Remove implicit elevation, refuse identity leaders without authentication and separate permissions from worker, Gateway and operator. A valid service token should not give all tenants global access. Prove negative direct calls, insufficient role, altered identity and retry / reply according to the chosen mechanism.

<a id="sec-04--segmentación-no-declarada-alta-p1"></a>
### SEC-04 - Undeclared Segmentation: High, P1

**Evidence:**search for `NetworkPolicy` in `k8s/` without found resources; internal services such as [Admin](../../k8s/apis/admin/service.yaml), MongoDB and Kafka. No lack of manually installed policies or a ServicAccount has a permit on Secrets.**Close:** will invent the real flows of the profiles and generate policies from a declarative matrix. `default-deny` progressive input / output, DNS and explicit dependencies; isolate Admin, bases, Kafka, Keycloak / PostgreSQL, IPFS, RPC and panels. Include tests, observability and operation. The download system needs public internet and specific internal traffic: blocking all RFC1918 indiscriminately would break the application.

The network controller must apply the policies; Kubernetes requires a compatible plugin. The standard NetworkPolicies do not constitute a user-approval policy or an FQDN allowlist. The resulting policy needs positive and negative evidence within the cluster. [Official documentation of NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

<a id="sec-05--admisión-y-contabilidad-de-cuotas-inconsistentes-alta-p1"></a>
### SEC-05 - Admission and accounting of inconsistent quotas: high, P1

**Evidence:** [News Handler](../../api/news-handler/main.py), 1933–2049 and 936–968; [shared customer](../../api/common/utils/quotas_client.py), 7–20; [Admin](../../api/admin/main.py), 235–251, 757–821 and 1319–1351; [HTTP generation](../../api/generate-asertions/main.py), 650–692.

- `publishNew` checks and collars without atomic reserve. The Kafka generator worker calls the LLM without a customer reserve in that function; the later check of News Handler for Blockchain occurs after generating and LIGHT returns before that check.
- `publishWithAssertions` only compares `blockchain_validation` if the mode is Blockchain. In LIGHT, it does not check that limit or `news_generation` before publishing the validations.
- That endpoint takes `cons_news` once, writes `cons_news + 1` and then **`cons_news - 1`**. From scratch, we observe `1` and `-1` scriptures; it does not restore the initial value. The quotas model supports negative integers.
- Admin uses `$inc` in `record_consumption`, but does not condition that increase to the balance or deduplicate the event there. Another route applies `$set` with figures read before. Concurrent and recoverable operations may lose or double charges. The subsequent billing does not prevent the cost from already occurring.

**Local test:**real `publish_with_assertions` function and functions in ways extracted by AST, with real request / message models and repository documentary builder; only DB / Kafka E / S were simulated. `Suspended` client, both limits and consumption to zero, LIGHT mode and an assertion: returned `ASSERTIONS_REQUESTED`, sent the simulated producer and requested `1` and `-1` scriptures. This shows the decision of the function,**no the final balance with competing consumers or a production holding**.

**Close:** engine transactional admission / booking / consumption / release by organization and operation, with budget per tokens / cost / concurrence plus number of orders. The key to the HTTP, events and redeals; cost reserved before providers and validators, tractable compensation, non-negative counters. Define what each mode consumes without mixing generation and validation. Prove concurrence, fall between phases, relivery and quotas exhausted in LIGHT and Blockchain.

<a id="sec-06--estado-administrativo-del-cliente-no-aplicado-al-admitir-trabajo-alta-p1"></a>
### SEC-06 - The administrative status of the client not applied when admitting work: high, P1

**Evidence:** the [model](../../api/common/models/quota_models.py) distinguishes `Active`, `Deactivated`, `Suspended` and dates. [`fetch_client_quotas`](../../api/common/utils/quotas_client.py) returns the document without validating status; the checks cited in SEC-05 read only limits / consumables. The isolated test accepted a suspended client.

Disable the quota register does not guarantee a work-out with a still valid JWT. It is not stated that disable a user in Keycloak is the same operation or that all the tokens issued are revoked immediately.

**Close:** incorporate state / validity into the same admission policy and the appropriate resource authorisation. Define if a low cancels pending work or only new applications; measure the maximum latency of revocation, cache and tokens. Test low / suspension of organization, user and client OIDC without confusing your life cycles.

<a id="sec-07--kafka-sin-identidad-de-productoresconsumidores-alta-p1"></a>
### SEC-07 - Kafka without producer / consumer identity: high, P1

**Evidence:** [StatefulSet Kafka](../../k8s/infra/kafka/statefulset.yaml), listeners and `PLAINTEXT` map, automatic creation of topics, without revised SASL / ACL configuration. [News Handler](../../api/news-handler/main.py) and [Admin](../../api/admin/main.py) accept typed events: Pydantic validation of form does not amount to authenticated provenance.

There is already a [Kafka shared helper configuration](../../api/common/utils/kafka_contracts.py), `kafka_security_kwargs`, but if SASL is requested without user / password, return `{}` and notice from fallback to PLAINTEXT. The local call with no credentials `SASL_SSL` reproduced that result. A broker that requires SASL will continue to reject the client; it has not been shown that this fallback allows to circumvent it. If you contradict a policy that must fail when you lack secure configuration and you can pass unnoticed as long as the open list is available.

With connectivity to the broker, an unauthorized pod could try to read / publish events that affect results and consumption. There are validation of scheme, order and correlation; no JSON is claimed to allow any modification. The use of a service also does not protect against the same committed service: the ACL must limit topics / actions.

**Close:** first segmentation; then authenticated and encrypted transport, minimum service and ACL identities, declarative inventory of topics, controlled administrative creation. Extend existing helper to reject incomplete credentials / configuration in safe profiles, without silent degradation. Engine of acceptance of events by provenance, expected operation, correlation and idemptency. Prove foreign producer / consumer, absent credentials, prohibited topic, duplicate event and valid event of improper origin. Include Kafdrop connectivity and observability according to permission.

<a id="sec-08--mongodb-44-fuera-de-ciclo-de-soporte-alta-de-mantenimiento-p1"></a>
### SEC-08 - MongoDB 4.4 off-cycle support: maintenance high, P1

**Evidence:**[StatefulSet](../../k8s/infra/mongodb/statefulset.yaml) declares `mongo:4.4`; [overlay productivo](../../k8s/infra/mongodb/overlays/prod/kustomization.yaml) includes that base without replacing image. MongoDB places the 4.4 EOL in**29-02-2024**. This is a proof of obsolescence, not a specific exploitable CVE or the effective image of the pod. [Official MongoDB cycle](https://www.mongodb.com/legal/support-policy/lifecycles).**Close:** destination with current support and fixed patch, driver compatibility and supported migration routing and tools. Before, SEC-09: protected copy and isolated restoration. Test migration, FCV, where appropriate, indices, queries, counts and back by compatible restoration; do not assume that an old version can open up an updated volume. The scripts use the `mongo` client, which also requires revision when changing image. Record duration and space before the window.

<a id="sec-09--recuperación-incompleta-y-no-demostrada-alta-para-datos-a-conservar-p1"></a>
### SEC-09 - Incomplete and unproven recovery: high for data to be stored, P1

**Evidence:** [backup](../../scripts/k8s/backup-mongodb.sh) uses `umask 077`, temporary file, `gzip -t` and SHA-256; [restore](../../scripts/k8s/restore-mongodb.sh) compares checksum and DB destination and requires `--apply --replace-database`. [Rollback CI](../../.gitlab-ci.yml), 360–383, attempts `rollout undo` in `apis`; it does not restart all settings or states.

No complete flow of external encryption and restoration of MongoDB + PostgreSQL / Keycloak + configuration / credentials and other states is seen. A checksum detects changes to its manifesto, but does not authenticate a copy if both are altered. A dump during scriptures alone does not demonstrate consistency between collections and services.

**Close:**build up / restoration by inventory, defined consistency, encryption and external key custody, verifiable integrity, retention and restoration in isolated destination. Login, counts, indexes and order / configuration coherence should be verified. Measuring RPO / RTO; recording which caches / events are reconstructed. Test device rollback / configuration / compatible data.**Never test a destructive restoration on PVC activos.**

<a id="sec-10--jwks-por-petición-y-dependencia-sin-presupuesto-específico-media-p1"></a>
### SEC-10 - JWKS on request and dependence without specific budget: average, P1

**Evidence:**[Gateway](../../api/gateway/main.py), 124–163, creates session and gets JWKS before decoding each token, even malformed. There is no explicit authentication cache or timeout in that function; this does not imply the absence of the default iohttp timeout.**Close:** test engine with cache, accompanied by emier / `kid`, TTL, single concurrent refresh, rotation and limit of recharges by unknown keys; specific timeout and concurrence. Signature / issue / audience / presenter remain mandatory, and a download failure never authorizes. Test massive invalid tokens and rotation without converting a random `kid` into a new download on request.

<a id="sec-11--endurecimiento-de-pods-desigual-media-p2"></a>
### SEC-11 - Unequitable pic tightness: mean, P2

**Evidence:**[Source Router](../../k8s/apis/source-router/base/deployment.yaml) declares `runAsNonRoot` and `allowPrivilegeEscalation: false`; many other revised manifests do not. [Admin Dockerfiles](../../api/admin/Dockerfile) and [Gateway](../../api/gateway/Dockerfile) do use `USER appuser`: it would be wrong to claim that all containers are root. No general statements of `automountServiceAccountToken: false`, seccomp or capacity drop appear in the revised tree.**Close:** declarative policy by type of workload for no-root, minimum capacities, non-climbing, seccomp, ServicAccount token only when needed, minimum RBAC and read-only filesystem where compatible. Valid render and effective processes; do not break storage, initContainers or operational tasks. If the check finds unnecessary privileges or access to Secrets in an exposed component, raise that case to P1.

<a id="sec-12--cadena-de-suministro-sin-fijación-y-escaneo-completos-media-p2"></a>
### SEC-12 - Full-time, unfastened supply chain and scanning: mean, P2

**Evidence:**[Gateway requirements](../../api/gateway/requirements.txt) leaves `aiohttp` / `python-jose` without version; [Admin](../../api/admin/requirements.txt) also several units. CI download `kubectl` from `stable.txt`, use `docker:cli` and download Skaffold without checksum; Helm does have SHA-256 checked. Manifesto include floating tags; own images are solved when building with Skaffold, so you have to inspect the render / artifacts and not equate each base name to a `latest` image displayed.**Close:** engine reproducible inventory / lock / SBOM and device / digest and profile scanning; check out binary downloaded and make applicable Gates mandatory. Choose supported versions, without inventing CVE from old. Applicable critical / high vulnerability discovered in the candidate passes to P0 / P1 and blocks closure; complete image by image in production preparation.

<a id="sec-13--material-privado-versionado-y-exposición-local-media-condicionada-p2-p0-si-activo-expuesto"></a>
### SEC-13 - Private, versioned material and local exposure: Conditional mean, P2; P0 if exposed asset

**Evidence:**`git grep -l` finds private keys in `k8s/infra/keycloak/overlays/local/tls.key` and `web_classic/certs/privkey.pem`. `git ls-files` includes `k8s/blockchain/ethereum-keystores.yaml`, encryption; its existence does not prove that it can be decipher or that it is active. ISSUE-024 documents a credential in the local pitcher; its value is not reproduced here.**Close:** inventory of credentials / certificates by environment and owner; check use and permissions by secure channel. Revocate / rotate if still active and exposed, remove material from the construction flow and avoid reintroduction with automatic detection. Deleting a file does not remove its history or invalidate a credential. Do not rewrite history as a first measure or demand rotation production of a demonstrably only local key. Save evidence without secrets.

<a id="sec-14--borde-conflicto-de-métodos-y-estado-efectivo-pendiente-media-funcional--verificación-p0p1"></a>
### SEC-14 - Bold: conflict of methods and effective state pending: functional mean + P0 / P1 verification

**Evidence:**[runbook](../deploy/skaffold-server.md), § 5.3, allows GET / HEAD / POST / OPTIONS under `/backend`; [Gateway](../../api/gateway/main.py), 273–291, declares Put LLM. The [02-11 external report](../deploy/assermetry-external-pentest-2026-11-02.md) retains the expression communicated and a curved draft. Their action, qualification and exceptions were not inspected here.**Close:** engine / matrix of route contracts and methods that contrast API, front and rules by environment. Except only necessary PUT, preserving administrative mTLS, JWT and role. Check active rules / events, IPv4 / IPv6, direct origin, 80/6443 and operational access. Check positive responses as well as negative. Keep mTLS general in v0.0.13b; the window-free transition to the routing gate corresponds to v0.0.14 after exceeding this version. The administrative revocation provided for in v0.0.14 must remain an end to that opening.

Origin CA authenticates the server to Cloudflare; it does not demonstrate proxy authentication to the source. AOP adds customer certificate; even its global mode does not alone identify an area. Assess specific source authentication as additional defence, without declaring a confirmed bypass for its absence. [Official documentation of global AOP](https://developers.cloudflare.com/ssl/origin-configuration/authenticated-origin-pull/set-up/global/).

<a id="sec-15--cabeceras-web-sin-política-reproducible-media-pendiente-p2"></a>
### SEC-15 - web headers without reproducible policy: average pending, P2

**Evidence:**[Nginx](../../web_classic/nginx_k8s.conf) does not configure CSP / HSTS / framing. The external report recorded the absence of HSTS in 302/403, but framing / referencing in 403 of Cloudflare. The GUI's authenticated 200 response is missing and the edge's effective policy is effective.**Close:** policy per application / origin, verify final headers in success / error, CSP compatible with OIDC and GUI and `frame-ancestors` resources as needed. Enter CSP in report mode if you need adjustment; decide HSTS / subdomains after inventory. Do not activate preload or `includeSubDomains` without validation. Evaluate the front as unreliable news content / LLM; this review does not show the absence of XSS.

<a id="sec-16--http-interno-y-distribución-de-confianza-media-p1-en-canales-de-identidad-p2-general"></a>
### SEC-16 - internal HTTP and confidence distribution: mean, P1 in identity channels; General P2

**Evidence:**[ConfigMap Gateway](../../k8s/apis/gateway/configmap.yaml) uses HTTP for JWKS and internal services. mTLS user → Cloudflare does not figure these jumps. An ordinary pod does not automatically acquire the ability to intercept all flows: the risk requires observing or manipulating that network / route.**Close:** transport identity, verification keys and administrative operations through authenticated and protected channels, with server validation and rotation. Protect also Kafka when running SEC-07. To progressively extend to other flows by sensitivity; to choose direct TLS or other justified solution, without imposing service mesh. Networking Policy limits connectivity and does not amount to traffic.

<a id="sec-17--contrato-de-claims-obligatorios-incompleto-media-condicionada-p1"></a>
### SEC-17 - contract of mandatory incomplete claims: Conditional mean, P1

**Evidence:** [Gateway](../../api/gateway/main.py), 144–163, RS256 / issue / audience and `aud` required; no `exp` or `sub` presence is expressly required. `get_computed_client_id`, 195–203, uses `unknown_sub` if `sub` is missing; the validation route per owner does reject `sub` empty, others do not perform that local check.

The identity function test returned `user_unknown_sub` for claims without `sub`. This does not prove that Keycloak emits that token or that a signature can be forged. The behavior of the production version of python- jose to absent claims was not dynamically verified: the local environment does not have that dependence.

**Close:** unique identity contract with mandatory claims, types, validity and non-empty `sub`, before deriving owner. Check `exp`, `nbf` when present and curved skew; keep audience / presenter and reject invalid tokens uniformly. Real cryptographic tests with ephemeral keys and the same locks of candidate dependencies, including expired, non-expired / subject, incorrect algorithm and change of issue / audience / presenter. Do not change the historical owner key without controlled migration.

<a id="sec-18--rpc-geth-permisivo-alta-condicionada-p2-en-light-bloquea-on"></a>
### SEC-18 - Permissive Geth RPC: high-conditioned, P2 in LIGHT; ON blocks

**Evidence:**[RPC](../../k8s/blockchain/rpc/statefulset.yaml), 77–89, `admin,personal` enabled, unsafe unlocking and wildcards; `ethereum/client-go:v1.10.1` image. RPC and [News Chain](../../k8s/apis/news-chain/deployment.yaml) base declare zero replicas. The mode script must verify all effective workloads, not just two YAML.**Close:** profile activation gate that prevents ON until there is an inventory of methods consumed, identity / segmentation, minimum modules, secure key signature / management and tested supported client. Keep no public exposure and check that LIGHT works with Geth off. Backlog is not presented as an active remote risk of LIGHT, but it is not allowed to light without closing controls.

<a id="sec-19--evidencia-de-tests-de-seguridad-insuficiente-media-p1-transversal"></a>
### SEC-19 - evidence of insufficient safety tests: mean, transverse P1

**Evidence:**[Evidence Search tests](../../tests/api/test_evidence_search_units.py), 207–245: fixture `autouse` replaces `_validate_fetch_url` with an unconditional permit; the test that aims to verify the actual validator does not restore it and fails. Three other redirection tests fail because their `Client.get` doubles do not accept the `follow_redirects` argument that `_bounded_get` uses. The run selection gave**4 failures and 5 exitos**. These are test defects; they do not show that production directly accepts a private IP. In addition, the JWT test collection of this session fails by missing `jose` dependence.**Close:** distinguish real policy tests, simulated transport and redirections; simulate DNS / transport without disabling the function under test. Reproducible environment and mandatory profile checks, with negative evidence that fails when the control is removed. A test using a false validator only demonstrates the flow in response to that response, not real SSRF protection. Do not enter credentials or production unit in local tests.

<a id="validación-realizada-y-límites-de-la-evidencia"></a>
## Validation performed and limits of evidence

| Verification | Outcome of this meeting | Scope |
| --- | --- | --- |
| Code reading, profiles and network / hardening declarative search | Previous findings referred to by file and function | Local check-out; not applied |
| `PYTHONPATH=api .venv/bin/python -m pytest -q tests/api/test_gateway_security.py` | **8 passed** | Body size, request-id and login; not valid JWT, net or edge |
| Same command with `tests/api/test_gateway_jwt_claims.py` added | **Collection error: `ModuleNotFoundError: jose`** | No change in the environment to hide the failure; no dynamic signature / claims result |
| `PYTHONPATH=api .venv/bin/python -m pytest -q tests/api/test_evidence_search_units.py -k 'fetch_url_validation or redirect_rejects or redirect_follows or streaming_fetch'` | **4 failed, 5 passed, 74 deselected** | Fixture overrides the real validator and three redirection doubles do not support `follow_redirects`; selected streaming passes. Not equivalent to SSRF holding |
| `publish_with_assertions` isolated sound using your AST, real and double models of E / S without network / DB | Customer suspended, zero quotas, LIGHT: return `ASSERTIONS_REQUESTED`, simulated publication and scriptures `1`, `-1` | Input / local accounting test; unexecuted consumers |
| `QuotaDetail(news_generation=-1)` sound and owner function without `sub` | Model accepts `-1`; owner `user_unknown_sub` | It does not involve signed token accepted in production |
| `kafka_security_kwargs(security_protocol='SASL_SSL')` sound without credentials | Return `{}`, default client settings | Fallback of the helper; does not show bypass of a broker that requires authentication |
| Inspection of versioned private material | Two key names TLS and encrypted keystore; no values were printed | Current use pending |
| Consultation of official external sources | EOL MongoDB, NetworkPolicy scope and AOP / Origin CA difference contrasted | Do not replace the inspection of the deployment |

To repeat the coupon probe, remove `publish_with_assertions`, `normalize_validation_mode` and `require_available_validation_mode` without decorators, import `PublishWithAssertionsRequest`, `AssertionsGeneratedResponse`, `ValidationMode` and `build_assertions_document_v2` real and replace only E / S: fixed coupes with `status=Suspended`, zero meters / limits; LIGHT request with valid assertion and canonical context; record `update_client_consumed` and `send_and_wait`. Use `BLOCKCHAIN_ENABLED=False` and readings / scriptures of simulated orders. Compare the scriptures with the initial value without running consumers. The other probes call directly the model / helper and the function of owner extracted. They were run from a temporary file outside the product. The closure then requires integrated tests with real persistence and messaging.

<a id="aceptación-operativa-requerida"></a>
## Operational acceptance required

| Frontera | evidence required before the relevant closure |
| --- | --- |
| CI → SSH/K3s | Discard for wrong host / CA / name, before any privileged operation; valid execution of deploy and rollback |
| Internet → Cloudflare → Hetzner | Rules / events and version exported without secrets, direct closed origin IPv4 / IPv6, internal non-public 80/6443; SSH only according to operational policy |
| mTLS → OIDC → rol | No administrative certificate: border block; with certificate without JWT: Gateway rejection; JWT without role: 403; authorized: valid PUT. Maintain consistent 401/403 semantics |
| User / organization → resource | Two identities / organizations, negative cross-access in orders, events, validations, links, searches and exports; document `trust-admin`'s explicit global privilege |
| → documents application | Real policy blocks prohibited destinations and reclining; readdresses / retracts do not elude control; bytes / time / concurrence attached |
| Pod → services / broker | Pod rejected alien; valid identity only for permitted routs / topics; complete positive regression LIGHT |
| Identity → cost | Prior reserve, attendance / delivery of idempowers, exhausted limits and suspended customers rejected, no negative figures or no expense without attribution |
| → data copy → recovery | MongoDB / Keycloak isolated restoration checked and timed, available external keys, consistency and tested migration roll back |

Each evidence should associate SHA, image digest, profile / render, instant UTC, executor, test, expected / obtained and location without secrets. Record pending and responsible findings; do not confuse running a command with exceeding its acceptance.

<a id="dictamen-y-relación-con-v0013b"></a>
## Opinion and relationship with v0.0.13b

The review identifies confirmed weaknesses and high impact roads, especially CI and the combination external download / internal confidence / messaging. The edge design and historical tests reduce surface, but do not justify postponing the closure of those routs to v0.0.16. The problems of quotas and customer loss add an authenticated abuse route that neither of the two reviews had detailed in this way.

**There is not enough evidence to declare a remote critical vulnerability exploited, or to certify that there is no**. The recommendation is**NO-GO to open the beta while P0 / P1 [the historical v0.0.13b sheet reference](../releases/v0.0.13b.md)**'s Gates are missing. v0.0.13b was still planned when writing this audit; this delivery provided audit and planning, without implementing the remediations or changing production. P2 are left with explicit scope and triggers, especially Blockchain OFF and urgent rotation if an exposed active credential is found.
