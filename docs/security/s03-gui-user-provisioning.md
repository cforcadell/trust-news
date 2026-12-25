<a id="s03--gestión-de-usuarios-gui-e-integraciones-api"></a>
# S03 - GUI user management and API integrations

`scripts/security/provision_s03_gui_user.py` manages the discharge of a human identity in
the realm configured in `apis/gateway-config`. **All GUI users use
`TrustNewsWeb`**: the script checks that client and his audiences, but does not create
or modify Keycloak customers. It does not grant administrative roles.

The engine creates the user disabled in Keycloak, assigns you a temporary password with
`UPDATE_PASSWORD`, create your S03 membership and your application quota with the `user_<sub>` key and only
then enable the user.
The high-level news keep a private record of origin for the low
individual can check without keeping the temporary password. The low uses the
same module with `--operation delete`, read-only plan and revised hash.

The discharge includes the initial identity and credentials,
membership / organisation and registration of a coupon; it should not be considered complete if
Any of these steps fail. The dryrun should indicate explicit limits
for `news_generation` and `blockchain_validation`; both are part of the hash
Revised. Create an active quota with zero initial consumption and do not change quotas
existing. The manager generates a random UUID for the `org_id` of each discharge
OpenID before creating the user in Keycloak; the identifier does not depend on
`sub`. High CLI that do not pass `--org-id` use an UUIDv5 of the application and
the username to keep the dry-run / apply plan stable. The membres
their `org_id` is preserved; it is not recalculated or migrated. Before I write,
rejects existing names outside the machine, inactive or conflicting membranes
and S03 / Web configuration incomplete. If interrupted with a S03 membership
valid and verifiable source, the disabled user can resume and receive a new
temporary password. If the process is cut before creating membership, alone
can be resumed with `--resume-unmarked-disabled`, after confirming that
user was created by the failed attempt. The plan also requires that it continue
disabled and required `UPDATE_PASSWORD`. An enabled account is not returned to
provide and not change your password. If you have a valid active membership
but without a quota, only the `ADD_QUOTA_ONLY` mode described is allowed
down. The engine does not depend on custom attributes of the Keycloak profile.

The password and the quotas key are saved in
`secrets/clients/gui-<username>.json`, private `0700` directory and file
`0600`, excluding Git and CI synchronization. Do not print the
password, `sub`, `org_id` or `user_<sub>` key in the log.

<a id="publicación-en-hetzner"></a>
## publication in Hetzner

After reviewing and publishing an authorized SHA, use a web pipeline with GitLab
`PIPELINE_ACTION=sync-scripts` and `PROFILE=scripts-hetzner`. Run the Job
`sync_operations_scripts` manual and check that you installed from that SHA
`manage_s03.py`, `inspect_s03.py`, `provision_s03_gui_user.py`,
`provision_s03_integration.py`, `provision_s03_organization.py`, its fogs
shared and the files of
`docs/security/` and `api/common/security/` support. The Job only copies files
versioned; does not create accounts or carry credentials. Do not start a
APIs deployment for high GUI: existing S03 runtime already accepts users
de `TrustNewsWeb`.

<a id="ejecución"></a>
## Implementation

To manage GUI users and OAuth integrations from a text menu
ASCII, run in the host:

```bash
cd ~/trust-news
"$HOME/trust-news-ops-venv/bin/python" -m scripts.security.manage_s03
```

The manager offers numbered options, number selection and `q` to return; no
It depends on arrows, Unicode frames, or colors. You can also run with
another Python that has `httpx` and `pymongo`; selects the operating environment
available for your cheats. For each operation consult
`kubectl config current-context` and proposes it as a default context;
Enter accepts it and you can write an explicit alternative.

In the high OpenID proposes the first free username `user-NNN` and creates a UUID
application random for `org_id`, before supply in Keycloak.
Suggested quotas are `9999` for generation and `9999` for validation;
can be changed before reviewing the plan.
In the high OAuth proposes the first free `integration-NNN`; the suggestion
contrasts existing IDs in Keycloak and in associations / quotas to avoid
collisions, but does not use Keycloak internal IDs. The `org_id` OAuth must be
an existing organisation with active membership: the manager does not invent one for
That association.

The GUI user menu includes high / restart and listing / query.
The web user list is available to Keycloak and crosses users with the
`s03_memberships` and `clients_quotas` quotas; username, status
account, membership status / coupon and limits / consumption, but never password,
tokens, `sub`, `org_id` or internal quotas keys. You must pay the list and
let search for username, without turning down unnecessary personal data.

The API integration menu includes high / list of integrations, high / list
of organizations, change limits, rotate secret, suspend, reactivate and
withdraw. The list of integrations crosses
`tnapi-*` Keycloak with `s03_integrations` and
`s03_organizations.integrations`; integration ID sample, client status
and association, actions, expiry and limits / consumption of integration and
organization. It shows no secrets, tokens, `sub`, Keycloak UUID or IDs
Internal. You must pay and allow ID search. The list of organizations
shows your UUID application, status, limits, consumption, reserves and number of
integration to be able to choose the `org_id` when creating API customers. The creation
of organizations is independent of Keycloak and leaves the initialized quotas
at zero.

Both listings are read only: do not change Keycloak, membres or quotas.
The TUI must obtain them from the same explicit context as the operator chooses and
fail closed if you cannot read any of the necessary sources; you must not
present a partial result as a complete inventory. The discharge and other
writing operations guide the fields, first run the existing engine
in reading mode and only apply after reviewing the plan and writing `APLICAR`.
For GUI users, Keycloak and the application use quota form a single
High logic. For API, discharge includes the confidential client, account
service, minimum audiences, association and integration / organization fees.
CLI fogs are still available for automation and operation without TUI.

Keep the maintenance lock active during discharge. Disable only during
the authorized browser test window that needs it and restore it
then the agreed operating status. From the operating host, with `kubectl`
towards the destination and Python environment that has `httpx` and `pymongo`:

```bash
cd ~/trust-news
kubectl config current-context
"$HOME/trust-news-ops-venv/bin/python" -c 'import httpx, pymongo; print("dependencias OK")'
"$HOME/trust-news-ops-venv/bin/python" -m scripts.security.provision_s03_gui_user \
  --context default --username usuario_de_prueba \
  --news-generation-limit 10 --blockchain-validation-limit 10
```

The initial mode only applies Keycloak, ConfigMaps and MongoDB. Check that the
plan indicates `client=TrustNewsWeb`, `state=NEW`, `s03_gui_provision=DRY_RUN`,
two chosen limits and a `plan_sha256`. Replace the example values with
approved account caps; do not automatically reuse the limits of
another client. For a realm that requires mail verification, add
`--email <correo>` on both commands. If the state is `BLOCKED`, do not apply.

To resume a disabled user without membership after a failed attempt
confirmed, include `--resume-unmarked-disabled` in the dry-run. Check that
status is `RESUME_UNMARKED_DISABLED` and the user is the expected; use the
same option and new hash when applying. This option is not used to adopt
pre-existing disabled users.

With the exact revised plan:

```bash
"$HOME/trust-news-ops-venv/bin/python" -m scripts.security.provision_s03_gui_user \
  --context default --username usuario_de_prueba \
  --news-generation-limit 10 --blockchain-validation-limit 10 \
  --apply --confirm-context default --confirm-plan '<SHA256 revisado>'
```

The engine rereads the fate and rejects a plan that has changed. The
correct output ends with `s03_gui_provision=APPLIED`,
`client=TrustNewsWeb`, `membership=active` and `quota=active`, showing the caps
applied. If you fail in half, check the user's status on Keycloak. Alone
resume an account without membership when the source of the failed attempt
is confirmed and the new `RESUME_UNMARKED_DISABLED` plan has been reviewed.

For an account already enabled with a valid but unquoted S03 membership, the
plan may indicate `state=ADD_QUOTA_ONLY`. Check the two limits and hash;
the application of that plan creates only the quota and does not change the account, password,
roles and membership. If the quota already exists with different limits or is inactive,
the plan is blocked; this engine does not adjust existing quotas. When implementing,
confirm `mode=quota_only quota=active`; then it can be verified in
`clients_quotas` that `status=Active`, the limits match and the initial consumption
is zero, without printing the `client_id`.

Deliver the temporary password to the holder by a private channel and remove the
host credentials file when you have changed the password. The Engine
Store `secrets/clients/gui-<username>.provenance.json` separately (mode
0600), which links issue, user, subject and organization and allows a low
back without depending on the Keycloak attribute profile. Do not remove this
I'll check until the drop is over. Although
the discharge set limits, S05 remains pending: use only approved and
maintain monitoring of testing expenditure.
For the S03 test, log in with each account and search for an ID order of
The other. Record the code and body without tokens or secrets. A response
`403 Resource denied` in both directions confirms the refusal of these
cross-consultation; does not replace other border tests and acceptance
integral. Return maintenance lock to the agreed operating status at the end
The window.

<a id="baja-individual-verificada-kind-y-hetzner"></a>
### Individual verified low (kind and Hetzner)

The **Web users → Delete managed user** menu uses the same engine as the CLI. Requests
the exact username and if your terminal orders should be deleted. The S03 campaign
reuses the elimination of identity; its diary provides the source of
accounts of previous campaigns. For a partial discharge made with the version that
depended on a Keycloak mark, the engine accepts the private file of
credentials only if the account is disabled and the username and alias of the coua
They match exactly. Before deleting that file, create the log of
sustainable origin. If both are missing, the low is blocked.

Keep the maintenance lock active during the downfall. Use `default` in
Hetzner or `kind-trust-news` in kind; in both cases the context is passed
explicitly. From `~/trust-news` in Hetzner, or the root of the checkout in kind:

```bash
"$HOME/trust-news-ops-venv/bin/python" -m scripts.security.provision_s03_gui_user \
  --context default --username usuario_de_prueba --operation delete --delete-orders
```

In kind, replace Python with local environment with `httpx` and `pymongo` and
`default` by `kind-trust-news`. To allow `--delete-orders` if the account only is
used for login and reading. The dry-run shows state `READY`, number of orders
terminals and `plan_sha256`; do not print `sub`, internal UUID or order data.
If orders appear and `--delete-orders` is missing, the plan is blocked. It also
block if any orders are still active: wait for their final state and repeat the
dry-run, without retrying to create.

```bash
"$HOME/trust-news-ops-venv/bin/python" -m scripts.security.provision_s03_gui_user \
  --context default --username usuario_de_prueba --operation delete --delete-orders \
  --apply --confirm-context default --confirm-plan '<SHA256 revisado>'
```

The engine reads of `apis/news-handler-config` the effective names of the
and validations, and includes them in the hash of the
plan. So you can see the same collection as News Handler (e.g., `news`)
in kind and Hetzner. Disable the user first and re-check the orders. Yes
`--delete-orders` was authorized, it eliminates your MongoDB records by exact ID
in the collections of orders, events and validated configured (e.g.,
`news`, `events` and `validations`); then delete membership, quota, user
Keycloak, the private password file if it still exists and the log of
origin. No proof
before reporting `s03_gui_delete=APPLIED`. An intermediate failure leaves the account
disable and requires a new dry-run to resume; the
previous hash. Kafka messages, logs and external objects follow their own
and are not part of this MongoDB identity and orders.

<a id="registro-hetznerk3s--2026-11-15"></a>
## Hetzner / K3s - 2026-11-15

The operator resumed and enabled `s03_test_02` with `TrustNewsWeb`. After detection
missing his quota, the `ADD_QUOTA_ONLY` plan was applied without touching Keycloak and the
Membership. MongoDB confirmed `status=Active`, initial consumption zero and these
limits: `news_generation=99999999999`,
`blockchain_validation=9999999999999`. The operator confirms that the E2E B already
It works on this account. The cross-test of access between the two accounts is
completed: from `cforcadellm`
He looked for an order of `s03_test_02`and from `s03_test_02` a
`cforcadellm`; both of these consultations returned HTTP 403 with `Resource denied` in the
GUI. This confirms the isolation of these two direct consultations. The operator
confirmed the reactivation of the maintenance lock and the blocking of the console in a
private window. The full acceptance of S03 in Hetzner remains pending.

<a id="pruebas-de-borde-s11-d--2026-11-15"></a>
## S11-D - 2026-11-15 border tests

In a later window, the operator temporarily deactivated the maintenance
lock. No customer certificate, cookies or session were tested by GET
`/gui/`, `/backend/orders/list`,
`/auth/realms/TrustNews/.well-known/openid-configuration` and
`/auth/admin/realms/master`; the four routes responded `403 text/html`.
For `/gui/`, the response included `server: cloudflare` and
`cf-ray=a5ae0000dd2a1ec4-MAD`, consistent with the edge gate. Not consulted
Cloudflare events are not attributed each 403 to a specific rule. I don't know.
tested positive access with certificate / session. Then the maintenance lock was reactivated and the operator showed the GUI
Cloudflare-blocked; the capture does not identify the specific rule that caused the lock.

<a id="comprobación-externa-tras-desactivar-maintenance--2026-11-15"></a>
## External check after maintenance disable - 2026-11-15

The operator confirms that it disable `custom maintenance`. From an output of
outside the cluster, without customer certificate, cookies or token, were made
only reading requests; the check ended at 17:43 UTC. I don't know.
They used credentials and no bodies were sent. Results observed:

| Verification | Result |
| --- | --- |
| TLS of the domain | Customer-verified chain and hostel; TLS 1.3; certificate observed with expiry 2026-12-31. |
| `GET /` by HTTP and HTTPS, `GET /gui` by HTTPS | `302` a `https://assermetry.com/gui/`. |
| `GET /gui/`, `/backend/orders/list`, OIDC discovery of the realm and `/auth/admin/realms/master` by HTTPS | `403`, response served by Cloudflare. |
| `GET /backend/openapi.json`, `/.git/config` and HTTPS-non-existent route | `403`, response served by Cloudflare. |
| Seven path variants with double bar, encoded characters or `..` segment under Admin / Backend | `403`, response served by Cloudflare. |
| `HEAD` and `OPTIONS` with external `/backend/orders/list` origin | `403`; `Access-Control-Allow-Origin` was not observed. |
| `TRACE /backend/orders/list` | `405`, response served by Cloudflare. |
| `GET /gui/`, `/backend/orders/list` and `/auth/admin/realms/master` by HTTP | `403`, no application content. |
| `GET /gui/` forcing IPv4 | `403`, with TLS checked. |
| `GET /gui/` forcing IPv6 | The test output could not establish connection; non-conclusive result on IPv6 of the service. |

No `Strict-Transport-Security` was observed in redirection HTTPS responses
and sampled lock; review your Cloudflare configuration. `403` test
denial from this anonymous position, but do not identify which specific rule
acted; to attribute them, you have to consult Security Events without copying IP or Ray
ID. No positive entry with certificate, authentication, permissions
by role, revocation, direct origin or routing with sessions. This check does not
S11-D is not a complete pentest of the runtime.
