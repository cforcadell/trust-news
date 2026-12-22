---
name: assermetry-apis
description: Diseñar, implementar o revisar contratos y comportamiento de las APIs Gateway, News Handler y servicios internos de Assermetry; preparar prompts de cambios API sin romper clientes GUI u OAuth.
---

# APIs de Assermetry

Empieza por `AGENTS.md`, la ruta real en `api/gateway/main.py` y el endpoint interno correspondiente. Las fichas de `docs/architecture/apis/` sirven para localizar servicios; confirma método, esquema, respuesta y seguridad en el código actual. La API pública permanece bajo `/backend`; las llamadas internas usan la política de `api/common/security/engine.py` y `runtime-policy.json`.

## Contrato de cambio

- Reutiliza modelos de `api/common/models/async_models.py`, `protocol_models.py`, `evidence_models.py` y `order_models.py` antes de crear otro. Revisa quién serializa y quién valida cada mensaje, incluidos errores, campos opcionales, mensajes antiguos y respuestas tardías.
- Preserva propietario y organización desde la identidad verificada; no aceptes `client_id`, `org_id` ni roles enviados por el cliente como autorización. `trust-admin` y `trust-read-all` cumplen funciones distintas. Revisa también `api/common/security/integration-routes.json` cuando una ruta sirva a integraciones.
- En órdenes, comprueba reserva/consumo/liberación de cuota, `Idempotency-Key` cuando aplique, HTTP 202 frente a estado terminal, plazos en `api/common/utils/order_lifecycle.py`, duplicados y cálculo en `api/common/utils/scoring.py`. Mantén los campos que leen GUI y OAuth al proyectar trazas o respuestas.
- Si cambia un límite o timeout, sigue la petición por Gateway, servicio, ConfigMap, consumidor y proxy. Evita aumentar tamaño de Kafka o persistencia ordinaria por una traza opcional.

Para un prompt API, entrega ruta y método existentes, actor autorizado, modelo de entrada/salida, compatibilidad, errores, consumidores, pruebas y evidencia por entorno. Busca primero pruebas equivalentes en `tests/api/`; ejecuta las focalizadas con el entorno `.venv` y revisa `git diff --check`. No presentes mocks como aceptación OAuth o de perímetro real.
