# Contratos JSON de la campaña S03

Ejemplos **sanitizados** del esquema 1. Los valores entre `<...>` representan datos privados y no deben copiarse a informes. Los JSON privados de intercambio incluyen `schema`, `campaign_id` y `environment`; el ejecutor rechaza combinaciones incompatibles. Esos JSON son privados (`0600`) dentro de un directorio `0700`. El perfil versionado de PREPARE es un catálogo sin secretos y tiene un contrato propio.

## Perfil versionado de PREPARE

El [perfil de ejemplo](s03-campaign-example.json) es el catálogo de recursos desechables, sin secretos. Usa `schema=1`, `organizations` con alias único y `news_generation_limit`, e `identities` con alias único, `kind=gui|oauth`, organización y límite individual. Cada integración OAuth añade `expires_in_hours` y `actions`; el motor exige las acciones de creación y lectura utilizadas por TEST y las coteja con el catálogo de rutas. El perfil admite una o dos organizaciones y exige al menos una identidad GUI y una OAuth. Los alias no son convenciones de código: determinan los IDs desechables y los nombres del inventario. El límite blockchain es cero en el motor porque la campaña exige Blockchain OFF.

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

No contiene kubeconfig, contraseñas de Keycloak Admin, credenciales MongoDB ni clave mTLS. El perfil de ejemplo cubre tres GUI y tres OAuth; otros perfiles determinan los alias concretos. El fichero solo se transfiere al host de TEST por el canal autorizado.

## `admin-state.json` — permanece en el host administrativo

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

## Intercambio de acciones administrativas durante TEST

Cuando TEST se detiene con `WAITING_ADMIN`, escribe `admin-request.json` con `schema`, `campaign_id`, `environment`, `alias`, `sequence` y `action` (`rotate`, `suspend` o `reactivate`). El host valida que el alias pertenezca a una integración desechable del inventario, ejecuta el provisionador S03 con plan/hash y devuelve `admin-response.json` con los mismos campos, `request_sha256` y `status=APPLIED`. La respuesta de rotación contiene la nueva credencial desechable y se transfiere exclusivamente por el canal privado a TEST. Ninguno de estos archivos contiene credenciales administrativas. `lifecycle-private.json`, con el JWT previo a la suspensión, permanece solo en TEST y se elimina al completar el ciclo. Un diario administrativo en estado `started` detiene reintentos automáticos de una operación incierta.

Los JSON `deployment-on.json` y `deployment-off.json` son evidencias privadas del despliegue externo. Su esquema se define en [run-s03-campaign.md](run-s03-campaign.md#contrato-de-evidencia-de-despliegue); no contienen credenciales ni son órdenes de despliegue.
