<a id="contratos-json-de-la-campaña-s03"></a>
# JSON contracts of the S03 campaign

**sanitizados** of the 1 scheme. Values between `<...>` represent private data and should not be copied to reports. Private exchange JSON include `schema`, `campaign_id` and `environment`; the executor rejects incompatible combinations. These JSON are private (`0600`) within a `0700` directory. The PREPARE's versioned profile is a non-secret catalogue and has its own contract.

<a id="perfil-versionado-de-prepare"></a>
## PREPARE-versioned profile

The [example profile](s03-campaign-example.json) is the catalogue of disposable resources, without secrets. Use `schema=1`, `organizations` with unique alias and `news_generation_limit`, and `identities` with unique alias, `kind=gui|oauth`, organization and individual limit. Each OAuth integration adds `expires_in_hours` and `actions`; the engine requires the creation and reading actions used by TEST and the collates with the routing catalogue. The profile supports one or two organizations and requires at least one GUI identity and one OAuth. The aliases are not code conventions: they determine the disposable IDs and the inventory names. The blockchain limit is zero in the engine because the campaign demands Blockchain OFF.

## `manifest.json` — PREPARE → TEST

```json
{
  "schema": 1,
  "campaign_id": "s03-ejemplo-01",
  "environment": "hetzner",
  "created_at": "<UTC>",
  "executor_sha256": "<hash-del-ejecutor>",
  "accounts_sha256": "<hash-de-accounts.json>",
  "issuer_url": "https://<dominio>/auth/realms/<realm>",
  "frontend_url": "https://<dominio>/gui/",
  "gateway_url": "https://<dominio>/backend",
  "max_e2e_tests": 15,
  "active_deployment": {
    "candidate_sha": "<SHA aprobado>",
    "deployment_id": "<pipeline o despliegue local>",
    "images": {"gateway": "sha256:<digest>", "admin": "sha256:<digest>", "news-handler": "sha256:<digest>", "generate-asertions": "sha256:<digest>"},
    "verified_at": "<UTC>",
    "oauth_flag": "true"
  }
}
```

## `accounts.json` — PREPARE → TEST

```json
{
  "schema": 1,
  "campaign_id": "s03-ejemplo-01",
  "environment": "hetzner",
  "gui": {
    "GUI-A1": {"username": "<usuario-desechable>", "password": "<privada>", "org_id": "<id>", "news_generation_limit": 1}
  },
  "oauth": {
    "INT-A1": {"client_id": "<cliente-desechable>", "client_secret": "<privado>", "org_id": "<id>", "news_generation_limit": 1}
  }
}
```

It does not contain kubeconfig, Keycloak Admin passwords, MongoDB credentials, or mTLS key. The example profile covers three GUI and three OAuth; other profiles determine the specific aliases. The file is only transferred to the TEST host via the authorized channel.

<a id="admin-statejson--permanece-en-el-host-administrativo"></a>
## `admin-state.json` - remains in the administrative host

```json
{
  "schema": 1,
  "campaign": "s03-ejemplo-01",
  "environment": "hetzner",
  "context": "default",
  "created_at": "<UTC>",
  "phase": "prepared",
  "campaign_spec": {"schema": 1, "organizations": [{"alias": "A", "news_generation_limit": 2}], "identities": ["<filas del perfil versionado>"]},
  "original_flags": {"S03_ENABLED": "true", "S03_INTEGRATIONS_ENABLED": "true", "BLOCKCHAIN_ENABLED": "false"},
  "orgs": {"A": "<id>", "B": "<id>"},
  "users": {"GUI-A1": {"username": "<usuario>", "subject": "<id-keycloak>", "org_id": "<id>", "confirmed": true}},
  "integrations": {"INT-A1": {"integration_id": "<id>", "org_id": "<id>", "confirmed": true}},
  "orders": {}, "extra_orders": [], "attempts": []
}
```

It is updated after each discharge; a partial creation retains known IDs. TEST does not read this file.

<a id="e2e-budgetjson-y-test-resultsjson--test"></a>
## `e2e-budget.json` and `test-results.json` — TEST

```json
{
  "schema": 1,
  "campaign_id": "s03-ejemplo-01",
  "limit": 15,
  "reservations": [{"case_id": "OAUTH-OWN-INT-A1", "request_id": "<id-opaco>", "reserved_at": "<UTC>", "result": "unknown"}]
}
```

The previous reservation counts even if the result is uncertain. TEST exports the sanitized result apart:

```json
{
  "schema": 1,
  "campaign_id": "s03-ejemplo-01",
  "environment": "hetzner",
  "accounts_sha256": "<hash>",
  "max_e2e_tests": 15,
  "budget_reserved": 1,
  "orders": {"INT-A1": "<id-orden>"},
  "extra_orders": [],
  "checks": [{"id": "OAUTH-OWN-INT-A1", "status": "PASS", "utc": "<UTC>", "detail": "create status=202"}],
  "outcome": "NO-GO"
}
```

`test-results.json` does not contain passwords, OAuth secrets or JWT secrets. CLEANUP verifies each order ID against the main and organization of the administrative inventory before deleting it. The results may be incomplete after a break; CLEANUP also reconciles orders for the exact identities of the campaign.

<a id="intercambio-de-acciones-administrativas-durante-test"></a>
## Exchange of administrative actions during TEST

When TEST stops with `WAITING_ADMIN`, it writes `admin-request.json` with `schema`, `campaign_id`, `environment`, `alias`, `sequence` and `action` (`rotate`, `suspend` or `reactivate`). The host validates that the alias belongs to a disposable integration of the inventory, runs the S03 with plan / hash and returns `admin-response.json` with the same fields, `request_sha256` and `status=APPLIED`. The rotation response contains the new disposable credential and is transferred exclusively through the private channel to TEST. None of these files contain administrative credentials. `lifecycle-private.json`, with the pre-suspension JWT, remains only in TEST and is eliminated when the cycle is completed. An administrative diary in `started` state stops automatic retracts of an uncertain operation.

JSON `deployment-on.json` and `deployment-off.json` are private evidence of external deployment. Its scheme is defined in [run-s03-campaign.md](run-s03-campaign.md#contrato-de-evidencia-de-despliegue); they do not contain credentials or are orders of deployment.
