<a id="s03--identidad-y-autorización-entre-servicios"></a>
# S03 - Identity and authorisation between services

**Architecture decision:**Keycloak is the only tokens emitter. Gateway authenticates the user and gets his own service token, but does not sign JWT or delegated credentials. Each API destination verifies both Keycloak tokens when the operation represents a person and decides the permission on the appeal.**Status:**local implementation active in kind and above technical tests; authenticated E2E acceptance and pending preproduction.**Scope:** SEC-03 and the sensitive part of SEC-16. S02 is locally validated; its acceptance of preproduction will be grouped with later phases.

<a id="problema-y-frontera"></a>
## Problem and border

Gateway checks JWT and user role, but several services then rely on parameters or headers that an internal caller can build. News Handler accepts `admin=True` by default in `/orders/{id}`, `/news`, events and consistency; it also receives `client_id` in the publication and query URL. Admin exposes customer / coupon management and LLM configuration without locally authenticating the caller; the LLM change audit takes `x-assermetry-admin-user`. Gateway derives the historical owner of `sub`, but that key does not in itself represent an organization. The configuration routes of Generate Assertions, Validate Assertions and Source Router, as well as the search that consumes providers, extend the internal surface.

The design covers the internal HTTP calls of the `apis-frontend` profile and the obtaining of identity keys. Kafka remains for S07; atomic quotas for S05; state and revocation of organizations for S06. S03 must already provide verifiable identity, attribution and isolation for your HTTP routs. S04 will add network segmentation, without replacing authorisation. S10 shall consolidate and tighten the general JWT / JWKS verification; S03 cannot differ the cryptographic check necessary to authenticate services.

<a id="contrato-del-motor"></a>
## contract of the gene

Create a shared `api/common/security/` package with four reusable interfaces:

1. `authenticate_service(request, audience) -> ServicePrincipal`: Verifies signature, emitter, allowed algorithm, `aud`, `exp`, `nbf` if available, `iat`, `azp` / host client and non-empty subject. The main is obtained from a service token issued with *client credentials* for the audience of the recipient; the table of emitters, customers and audiences allowed is validated configuration. Never inferred is the caller of a name leader, IP or Service DNS.
2. `authenticate_user(request, audience) -> UserPrincipal | None`: independently verifies the **access token** user issued by Keycloak, received in a separate internal header of `Authorization` (e.g. `X-Assermetry-User-Token`). It requires signature, emitter, algorithm, recipient `aud`, `exp`, `nbf` if available, `iat`, `azp` allowed and `sub`. The contract distinguishes routs with mandatory user of autonomous service calls; it never accepts `org_id`, user or role from query, body or headers loose. Only the token is sent by declared routs that need it, after removing any copy provided from outside Gateway.
3. `authorize(service_principal, user_principal, action, resource) -> Decision`: default decision **deniar**, with versioned rules of calling service, audience, action, type of resource, user need and human role. The FastAPI route declares a stable action; the engine resolves the user and owner of the resource membership from reliable storage and compares them. Root coverage is verified at the start: an explicit public rule-free routing or assigned action prevents the start of the route. Authentication errors return 401; authorization errors, 403; the unavailability of keys or owner resolution fails closed.
4. `service_client.call(target, action, resource, user_token?)`: acquires and renews service tokens for a specific audience. It only spreads the user's token to declared destinations and actions, and eliminates identity leaders provided by the external customer. Use TLS with CA and server name verified, curled Deadline and no tokens diagnoses. There is no way to back HTTP for protected operations.

The policy matrix is **data**, not code branches per client, news, URL or model. One rule has `caller`, `audience`, `action`, `resource_type`, `user_required`, `roles` and `scope` (`own`, `any` or system resource). Validation of scheme, references and duplicates when starting. The exceptions for `/health` and `/ready` are explicit and do not return sensitive data. Internal documentation / OpenAPI requires policy or is disabled in the secure profile.

<a id="flujos-propuestos"></a>
## Proposed flows

| Call | Main and action | Decision of appeal |
| --- | --- | --- |
| Gateway → News Handler: publish, read / list orders, events, consistency and import | User `gateway` + token service Toen, both of Keycloak; `orders:create`, `orders:read`, `events:read`, `news:import` | Resolve organization from user membership; filter readings by `org_id` and persisting owner. `view_all` requires explicit `orders:read:any` concession to an administrator user. |
| Gateway → Admin: LLM configuration and customers | `gateway` + token service Token of the operator, both of Keycloak | Admin directly verifies action and remedy; `updated_by` leaves the subject verified. No audit head decides identity. |
| News Handler → Admin: Quotas consultation / consumption | `news-handler` service Token; `quotas:read` / `quotas:write`. In a user-initiated publication, it also spreads its token only if politics demands human identity. | For an existing order, Admin resolves your organization from the order. In the publication, check the user's membership and organization. The service does not obtain global permission just because it has a token. |
| Admin → Generate / Validate / Source Router: running configuration | `admin` + user token service kit for `runtime:write`; `runtime:read` according to policy | Configuration resource; no arbitrary reshipment capacity to other routes. |
| → Source Router / Evidence Search; Gateway → Generate / IPFS | Service and action principal of the read / generation; user token when the action on a resource of its requires | The addressee checks the audience, action and, if there is a data of a order, owner obtained from the order. Proof is separated. |

Human identity travels as access token of Keycloak **only through the declared jumps** that need to act on their behalf. Gateway checks it first; each recipient rechecks it and also requires a service token of the caller. Set up the necessary user audiences in Keycloak using client scopes / mappers; do not use a universal audience token. The destination service is looking for an `issuer + subject -> org_id + roles` membership of the server side. If a user belongs to several organizations, the selection of organization is only a request that the recipient contrasts with that membership. A global administrator needs an explicit and audited `*:any` action; the `trust-admin` role alone does not turn every reading into global. The cache validations that are now limited to the owner retain that scope until there is a specific rule.

<a id="un-mismo-mapa-hoy-y-s03"></a>
### The same map: today and S03

The **gray discontinues**arrows show the relevant current steps; the**green continues**, new controls and communications. The red arrow indicates the rejection to be observed from a pod without an authorized identity. Keycloak remains the only issuer; Gateway and the other APIs only check tokens and apply politics.

```mermaid
flowchart LR
    U["User"] -->|login| K["Keycloak<br/>single JWT emitter"]
    K -.->|"JWT user"| G["Gateway"]
    G -.->|"HTTP + JWT sent + client_id / admin"| N["News Handler"]
    G -.->|"HTTP + head audit"| A["Admin"]
    P["Pod ajeno"] -.->|"HTTP directo"| A
    K ==>|"JWT user + JWT gateway service"| G
    G ==>|"TLS + token service + token user"| CN{"News: signature, audiences, <br/>service, user and policy"}
    CN ==>|"authorised"| N
    G ==>|"TLS + token service + token user"| CA{"Admin: signature, audiences, <br/>role, action and resource"}
    CA ==>|"authorised"| A
    N ==>|"TLS + take service news-handler<br/> + user if policy requires it"| A
    A ==>|"TLS + take service admin<br/> + user for change"| R["Configuration APIs"]
    N ==>|"membership + owner persistently"| D[(Information from organisations and orders)]
    A ==>|"membership + resource"| D
    P ==>|"without valid tokens"| X["401/403"]
    linkStyle 0,1,2,3,4 stroke:#94a3b8,stroke-width:2px
    linkStyle 5,6,7,8,9,10,11,12,13 stroke:#10b981,stroke-width:3px
    linkStyle 14 stroke:#ef4444,stroke-width:3px
```

The authorisation is in **News Handler / Admin and in each API destination**, not just in Gateway. The service token credits the caller; the user's token credits the person. The policy requires both when appropriate and checks the owner on persisting data. An autonomous call has only a service identity and can only execute actions expressly provided for that service.

<a id="opciones-valoradas"></a>
### Valued options

| Option | Emisors | Ventaja | Cost and decision |
| --- | --- | --- | --- |
| **Two tokens of Keycloak by human call**| Solo Keycloak | Compatible with Keycloak 24; each destination checks person and service without accepting an identity leader as authority. | The human token reaches several authorized services and is reusable until its expiry.**Elected for S03** with specific audiences, TLS and policy per action / resource. |
| Gateway signs a short delegation | Keycloak + Gateway | Delegation by destination, action and resource, with possible control of single use. | Gateway becomes another issuer and signature key custodian; each service must trust its tokens and maintain state against replay. Discharged to preserve a single issuer. |
| Keycloak exchange token for each destination | Solo Keycloak | Human Token more curled for the next jump. | In Keycloak 24, a preliminary function is required. It will be reassessed after updating Keycloak; it is not S03-dependent. |

<a id="propietarios-históricos-y-migración"></a>
## Historical owners and migration

The current `client_id` proprietary and cougar mixture, and is usually derived from `sub`. Enter stable `org_id` and a collection of memberships with unique index per `issuer + subject + org_id`; keep a versioned `legacy_client_id -> org_id` table for previous orders and quotas. The migrator produces inventory, ambiguities and a realizable plan; it only incorporates verified associations, without inferring an organization from a user parameter. Order without unambiguous association is invisible for regular consultations until it is resolved. During transition, the consultations use `org_id` or an `legacy_client_id` explicitly associated with the verified organization; the new writing saves `org_id` and retains the old key only where the compatibility needs it. No order ID is rewritten or a quotas of different organizations are mixed.

The reusable operating engine for inventing and applying these associations is described in [Migration of legal owners](../../security/s03-owner-migration.md). The application requires an explicit Kubernetes context and hash of the revised plan; it does not enable ambiguous keys or reactivates suspended membranes.

The active / suspended, valid and low status of members or customers will be connected in S06. S03 validates the association and current authorization of each request; it does not present this verification as an immediate revocation of the work Kafka already initiated.

<a id="credenciales-transporte-y-replay"></a>
## Credentials, transport and replay

- Create a service client identity with outside Git credentials, specific audience and minimum permissions. Check in kind that the issuer delivers the required claims before activating the policy. The tokens are obtained by the authenticated identity channel, stored only in memory and renewed before expiry. The verifier applies size / algorithm limits and an authenticated key source; the cache, rotation and JWKS concurrence engine will be completed in S10.
- Protect with TLS verified all sections that carry tokens, including Keycloak / JWKS and HTTP calls between APIs. Certificates and private keys are mounted as Secrets, never in ConfigMaps or in the repository. Define internal CA, Service DNS SAN, overlap rotation and closed failure if TLS identity does not match. The service also verifies the tokens: TLS server does not grant actions by itself. A *service mesh* is not introduced as a requirement.
- Keep the access tokens short, limit audiences and authorized customers, avoid unnecessary spread and not register them. The user JWT are reusable during its validity: **S03 does not promise to reject the replay by `jti`**. In administrative changes, use operation identifier and version / comparison / and-set control where necessary; the complete publication / consumption idency corresponds to S05. Never record the token, the secret or a head of authorization.
- In the unfolded version of this repository, Keycloak 24, [tokens exchange is in *Technology Preview* and default disabled](https://www.keycloak.org/docs/24.0.5/securing_apps/). That's why S03 doesn't depend on token exchange. Keycloak 24 allows [set up audiences by mappers / client scopes](https://www.keycloak.org/docs/24.0.5/server_admin/index.html). A future exchange of more closely-linked user tokens will require an evaluation of an update of Keycloak and its permissions, not to activate a preliminary function as an implicit requirement.
- The authentication / authorization errors are recorded with `request_id`, service actor, action, resource type and decision code, without text of the news or complete personal data. They must be able to correlate Gateway and the recipient.

<a id="secuencia-de-implementación-local"></a>
## Local implementation sequence

1. Inventory HTTP routs and local profile calls; build versioned permissions matrix and check full routing coverage. Prepare kind identities, audiences and certificates without embossed credentials.
2. Configure client scopes / Keycloak audiences for each service and human token access only where it spreads. Implement / verify the common goal of the two main, political and client TLS. Add tests with ephemeral signature, expiry, audience, `azp`, missing service token, absent user where required and CA / name failure.
3. First to be introduced in Admin and News Handler with local observation mode limited in time to detect legitimate calls; then to activate mandatory denial. Remove `admin=True`, `client_id` and `x-assermetry-admin-user` as sources of authority. Gateway eliminates incoming identity headers, gets your service token and spreads human token access only according to policy. Extend the rest of internal APIs according to matrix.
4. Migrate owners' associations with ambiguous report and closed compatibility consultations. Prove two organizations, old and new orders, insufficient role, direct access from foreign pod, altered identity / header, expiry, user token with incorrect audience, policy-free routs and repetition of mutant operations with operating identifier.
5. Repeat LIGHT / SMART and kind administrative routs; collect SHA, image, policy, public certificates, 401/403 results and latences. Prepare subsequent joint deployment in preproduction with configuration / credentials rollback, without running it when closing this design.

**Local acceptance gate:**no sensitive route accepts a direct call without valid main; human routs require valid**ambos**tokens; one token of one service or audience is not for another; one organization does not read or alter resources from another; Admin attributes changes to the verified user; legitimate LIGHT / SMART routs and authorized administration continue to work.**State: over kind**; acceptance of preproduction remains pending.

<a id="implementación-y-evidencia-local-08-11-2026"></a>
## Implementation and local evidence, 08-11-2026

The common policy and tokens technology is in `api/common/security/engine.py`; Admin and News Handler also check membership and owner. Keycloak remains the only issuer. `reconcile_s03_keycloak.py` creates identities and audiences; with `--local-overlays` it keeps an `s03-client.env` by identity within the local overlay of its API, with `0600` permissions and excluded by `*.env` in Git. The `secretGenerator` of each Kustomization convert those files into Secrets during Skaffold. For preproduction the conciliator retains `--output-dir`, which accepts a private directory outside the work directory or `secrets/clients/` of host Hetzner; never print secrets. The operator applies those files with the Secret engine. In this acceptance of 08-11, `s03_local_pki.py` created the Secrets TLS and `activate_s03_kind.py` set up TLS and policies in the context `kind-*`. This imperative sequence was later replaced by the declarative manifests described in [S03 with Skaffold](../../security/s03-skaffold.md).

kind was activated by Keycloak and nine API Deployments with TLS in 9443 port; all the rollouts were ready. Traefik arrives in Gateway by HTTPS with an internal CA and a verified name. Real Smoke: Ingress `/backend/capabilities` 200; News Handler with 200 service token and without 401 token; Admin without 401 user token; Evidence Search and Validator without token 401; wrong caller or audience 401. The focused suite ended with correct 72 tests; `compileall` and `git diff --check` clean. Local migration associated four verified identities and left two historical keys without association, invisible by default, until its revision.

The operator confirmed correct authenticated E2E in DIRECT and SMART modes. In a later check, the active Deployments S03 were Ready and `check_s03_configured_secrets.sh` passed without showing values. The inventory of MongoDB / Keycloak-only reading owners reported 4 users mapped with 4 aliases, 2 unmapped legacy keys, 1 key present in orders and 2 in quotas; no change was applied. `tests/api/test_s03_security.py` passed (5 tests), including a denial of foreign owner simulated in memory. With operator's permission `regression-alpha-user` was prepared for test login using the indicated local password and eliminating the mandatory `UPDATE_PASSWORD` action.

With that session, before creating data, the list returned 200 and the account had no own orders (`org_id` or legacy). The E2E LIGHT `synthetic-light-01` created the `def3eefc-bb4b-478c-b071-fa1179665925` order, which reached `VALIDATED`. MongoDB confirmed that its `org_id` corresponds to the authenticated subject; the user list includes the order and the detail returns 200 with the same ID and status. The generation quota went from 3 to 4 consumables, leaving 96 of 100 available. The reading of an order from another organization was denied with 403. The only historical order without a mapped owner also returned 403 and remained hidden; it was not reassigned. An administrative update no-op of `generate-asertions` returned 200, its `updated_by` coincides with the verified subject of the token and advanced the version; the values of provider, model and temperature sent were maintained, although the audit / versioned did change.

S03's local acceptance is closed with a new order reading and a denial of the historical record without a verifiable owner. The E2E execution saved its report in `/tmp/s03-regression-alpha-order-20261108-retry/report.json`. The activation and acceptance of preproduction, plus the future manual review of the order-owner, are pending and do not block the local closure. The CA and local certificates are in `/tmp/s03-kind-pki`; credentials are kept in the ignored local overlay of each API.

**Update 2026-11-13 - declarative path:** the operator confirms that all local tests in kind are OK and the acceptance of the declarative Skaffold path is also closed. In the current check, `S03_PREFLIGHT_PHASE=apis bash scripts/security/check_s03_configured_secrets.sh` finished correctly for nine services, without showing values; the runtime inspection confirmed the non-sensitive variables of S03, SMART and Blockchain OFF where they apply. Acceptance and integration in Hetzner / K3s are still pending; local confirmation does not replace them.

From the subsequent declarative integration, prepare the materials and deploy in this order:

```bash
python3 scripts/security/s03_local_pki.py --output-dir /tmp/s03-kind-pki
./skaffold run -p infra-basic
kubectl rollout status deployment/keycloak -n infra
python3 scripts/security/reconcile_s03_keycloak.py --kind-local --local-overlays
./skaffold run -p apis-frontend
```

<a id="qué-ganamos-y-qué-cuesta"></a>
## What we win and what it costs

**Ganamos**effective authorization in the service that has the data, isolation between organizations, attributable audit and a reportable common policy. A pod with `ClusterIP` connectivity stops being able to exercise `admin=true` or a header permissions. The S04 segmentation will then have a second independent barrier.**Costs and losses:** has more credentials, certificates, audience settings and rotation; each call adds validation and, in renewal, a request to the issuer. To spread the user token to specific recipients extends the places where it exists during its operation; it does not have the limitation on request that would be given by a signed delegation or an exchanged token. Membership and owner consultations increase latency and may prevent access if the historical association is ambiguous. The closed failure can cut existing flows to complete the matrix. The double time support of `client_id` / `org_id` requires careful migration. Kafka continues without this control until S07 and the revocation of work already in progress is closed in S06 / S07.
