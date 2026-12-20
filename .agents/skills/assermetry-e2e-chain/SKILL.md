---
name: assermetry-e2e-chain
description: Rastrear, implementar o probar la cadena completa de una orden Assermetry desde publicación hasta cierre LIGHT o BLOCKCHAIN, incluidos Kafka, evidencias, validadores y pruebas E2E.
---

# Cadena E2E de órdenes

Usa `docs/architecture/kafka-messaging-and-use-cases.md` como mapa inicial y verifica cada salto en `api/news-handler/main.py`, `api/common/utils/kafka_contracts.py`, `api/common/models/async_models.py` y los workers. No presupongas que una secuencia histórica del documento coincide con el checkout actual.

## Recorrido que debe quedar trazable

1. Publicación por Gateway → reserva de cuota → orden y `order_id` en News Handler → solicitud/respuesta de Generate Assertions.
2. LIGHT: documento canónico, asignación de validadores, solicitudes/respuestas Kafka y evidencia obtenida por `validate-asertions` → Source Router → Evidence Search cuando la política lo requiere. No exige IPFS ni transacción blockchain.
3. BLOCKCHAIN: documento a IPFS, registro por `news-chain`, asignaciones, validación e integridad en IPFS/contrato. Comprueba los eventos y solicitudes reales del código antes de afirmar cómo se despierta cada worker.
4. En ambos modos, News Handler consolida respuestas, votos y estados. Revisa duplicados, respuestas tardías, cierres por plazo, `VALIDATED_AUTOMATICALLY`, errores y ausencia de validadores sin inventar votos. HTTP 202 sólo acredita aceptación inicial.

Para pruebas, empieza por contratos y casos de `tests/api/`, luego `tests/frontend/e2e/run-regression.js --validate` para validar configuración; esa opción no ejecuta órdenes. La E2E real de `tests/frontend/e2e/README.md` y `scripts/security/run_s03_campaign.py` puede gastar cuota, LLM e infraestructura: usa sólo campaña y presupuesto autorizados, cuenta también escrituras fallidas o ambiguas y conserva `order_id`, diario y plan de limpieza. Distingue fixture local, kind y Hetzner/K3s; verifica estado terminal y evidencia de cada salto antes de declarar PASS.

Un prompt E2E debe indicar modo, entorno, identidad, presupuesto, precondiciones, observables por salto, condición de parada, tratamiento de incertidumbre y limpieza exacta.
