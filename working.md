# v0.0.14 — estado de trabajo

Actualizado: 2026-12-20 (Europe/Paris). Rama `feature/assermetry-ux-v2`, HEAD `06c66a446fa4767b39eedf12200d281243b6041d`. Esta bitácora sustituye el seguimiento detallado de la implementación UX anterior y se limita a la versión vigente. La ficha de alcance, prioridades y separación prod/desa está en [docs/version.md](docs/version.md).

## Decisiones de alcance

- Las seis primeras observaciones de la auditoría son prioritarias. Las restantes son opcionales.
- Bloquean la promoción sólo los fallos que afecten al perfil prod; los pendientes exclusivos de desa y FULL no bloquean prod.
- Todo cambio debe reutilizar motores y contratos existentes. Sin commit, push ni despliegue por este trabajo.

## Estado comprobado

- Código versionado en `06c66a4`: reintentos Kafka acotados con `KAFKA_MAX_RETRIES=3`, diario terminal y conservación de respuestas del generador; aceptación individual y descarte diagnosticado de aserciones inválidas; cierre `VALIDATED_WITH_ERRORS` si hubo descartes. Verificación local del fix de aserciones: 94 pruebas API/contrato, 28 de benchmark aislado y 14 archivos de pruebas unitarias frontend correctos. Falta aceptación integrada en kind y en el candidato prod.
- La orden kind `dab5975e-b9ca-4cb9-b279-17e5acc15c89` quedó en `ASSERTIONS_REQUESTED` por una aserción con categoría/tema incompatibles. El fix local reproduce el caso; la orden histórica no se relanzó ni modificó.
- La orden kind `fb1c4e2c-4d49-484b-a533-d39932db0109` cerró el 20-12 a las 18:00:04 UTC como `VALIDATED_WITH_ERRORS`: 18/18 respuestas, 17 completas y una en error. Worker 3, estrategia LOCAL, aserción 1: Source Router completó dos descubrimientos Exa y no registró final de clasificación; el cliente agotó 180 s. Código `SOURCE_ROUTER_FAILED`, texto `The read operation timed out`, `retryable=false` por excepción envuelta. Ruta no persistida a las 18:07 UTC; pod sin reinicios. La operación interna exacta que quedó esperando no está demostrada.
- El fix de Source Router está implementado localmente y aún no desplegado ni aceptado en kind/prod. No se han lanzado nuevas peticiones LLM ni relanzado órdenes por este trabajo.
- Verificación del fix de Router y validador: 95 pruebas focalizadas correctas; dos pruebas HTTP preexistentes no ejecutadas porque se bloquean al abrir el servidor de pruebas en este sandbox. Los overlays local y prod de Router y worker 3 contienen los nuevos límites al renderizar Kustomize.

## Corrección local de Source Router — pendiente de aceptación

1. Plazos configurables de 90 s para clasificación, 120 s para resolución completa y 135 s en el cliente. La clasificación conserva resultados válidos de intentos anteriores y admite un segundo intento tras timeout de transporte dentro del mismo presupuesto.
2. Recuperación existente de perfiles previos compatibles y resultado degradado con diagnóstico `CLASSIFICATION_TIMEOUT` si procede. Sólo se usan candidatos clasificados y elegibles.
3. Sin fuentes seguras tras un fallo técnico, la validación termina en `ERROR`; una ausencia legítima de fuentes conserva `UNKNOWN/ROUTER_NO_SOURCE`. La excepción envuelta mantiene la condición reintentable del timeout.
4. Trazas de inicio, fin y duración por ruta e intento sin prompts ni respuestas. Falta validar en kind, incluida respuesta tardía, carga simultánea y cierre E2E.

## Pendientes de v0.0.14

- **Prod:** aceptar recuperación e idempotencia Kafka, retención de diarios, plazo individual E2E, propagación de errores, topología efectiva y recorridos GUI/OIDC/LIGHT/BLOCKCHAIN aplicables. La corrección de Source Router forma parte del plazo individual y de la propagación de errores.
- **Desa:** completar FULL, artefactos, benchmarks, visor y campañas de evaluación. Estos pendientes no bloquean prod mientras sus contratos funcionales y de seguridad prod se conserven.
- El fix de Source Router no se ha desplegado. No se han relanzado órdenes ni generado inferencias, ni se ha hecho commit o push.

## Próximo paso

Verificar el fix en kind con una campaña y presupuesto autorizados, comprobar el cierre E2E y después revisar el candidato prod por separado.
