---
name: assermetry-oauth-client
description: Diseñar, implementar o probar clientes de integración OAuth S03 de Assermetry con client_credentials, permisos, aislamiento, cuotas e idempotencia; redactar prompts de aceptación OAuth separados del login GUI.
---

# Cliente OAuth de integración

Consulta `docs/security/s03-api-integrations.md`, `api/common/security/integration-routes.json`, `api/common/security/engine.py` y los endpoints de Gateway, News Handler y Admin. Comprueba el estado efectivo del checkout y del entorno antes de usar afirmaciones de los documentos. `TrustNewsWeb` es el cliente OIDC humano; una prueba GUI no acredita una integración `client_credentials`. `TrustNewsApi` compartido está en retirada: las integraciones nuevas necesitan identidad propia y asociación activa.

## Contrato del consumidor

- La identidad se resuelve en servidor con firma, emisor, audiencia, `azp` y `sub`, más asociación activa a `integration_id` y `org_id`. Un cliente no obtiene roles humanos ni acceso a órdenes de otra organización. Usa sólo acciones declaradas en el catálogo de rutas y verifica también al destinatario interno.
- Para operaciones con coste, envía `Idempotency-Key` válido. Un mismo identificador con cuerpo distinto debe fallar; reserva, consumo o liberación afectan juntos al límite de organización e integración. HTTP 202 exige seguimiento por `order_id` hasta estado terminal; un timeout de creación es ambiguo y no habilita reenvío ciego.
- Preserva el rechazo actual de BLOCKCHAIN para integraciones hasta su aceptación específica. No migres automáticamente credenciales, cuotas u órdenes del cliente compartido.

Para alta/rotación/suspensión/baja, usa el motor existente `scripts/security/provision_s03_integration.py`: primero vista previa, contexto Kubernetes explícito y plan revisado; secretos sólo en archivos privados fuera de Git. Para E2E consulta `docs/security/run-s03-campaign.md` y `scripts/security/run_s03_campaign.py`; separa PREPARE, VERIFY ON, TEST, CLEANUP y VERIFY OFF, con presupuesto y limpieza exactos. Un prompt OAuth debe identificar entorno, integración, acciones, cuotas, casos propios/cruzados, idempotencia, respuesta ambigua, evidencias de despliegue y criterio GO/NO-GO. No confundas una orden aceptada con la campaña completa.
