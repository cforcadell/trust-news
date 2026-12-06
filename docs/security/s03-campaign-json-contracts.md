# Contratos JSON de la campaña S03

Ejemplos **sanitizados** del esquema 1. Los valores entre `<...>` representan datos privados y no deben copiarse a informes. Cada fichero incluye `schema`, `campaign_id` y `environment`; el ejecutor rechaza combinaciones incompatibles. Los JSON reales son privados (`0600`) dentro de un directorio `0700`.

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
  "max_e2e_tests": 15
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

No contiene kubeconfig, contraseñas de Keycloak Admin, credenciales MongoDB ni clave mTLS. Los alias reales cubren tres GUI y tres OAuth. El fichero solo se transfiere al host de TEST por el canal autorizado.

## `admin-state.json` — permanece en el host administrativo

```json
{
  "schema": 1,
  "campaign": "s03-ejemplo-01",
  "environment": "hetzner",
  "context": "default",
  "created_at": "<UTC>",
  "phase": "prepared",
  "original_flags": {"S03_ENABLED": "true", "S03_INTEGRATIONS_ENABLED": "false", "BLOCKCHAIN_ENABLED": "false"},
  "orgs": {"A": "<id>", "B": "<id>"},
  "users": {"GUI-A1": {"username": "<usuario>", "subject": "<id-keycloak>", "org_id": "<id>", "confirmed": true}},
  "integrations": {"INT-A1": {"integration_id": "<id>", "org_id": "<id>", "confirmed": true}},
  "orders": {}, "extra_orders": [], "attempts": []
}
```

Se actualiza tras cada alta; una creación parcial conserva los IDs conocidos. TEST no lee este fichero.

## `e2e-budget.json` y `test-results.json` — TEST

```json
{
  "schema": 1,
  "campaign_id": "s03-ejemplo-01",
  "limit": 15,
  "reservations": [{"case_id": "OAUTH-OWN-INT-A1", "request_id": "<id-opaco>", "reserved_at": "<UTC>", "result": "unknown"}]
}
```

La reserva anterior cuenta aunque el resultado sea incierto. TEST exporta aparte el resultado sanitizado:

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

`test-results.json` no contiene contraseñas, secretos OAuth ni JWT. CLEANUP verifica cada ID de orden contra el principal y la organización del inventario administrativo antes de borrarlo. Los resultados pueden estar incompletos tras una interrupción; CLEANUP también reconcilia órdenes por las identidades exactas de la campaña.
