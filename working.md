# v0.0.14 — estado de trabajo

Actualizado: 2026-12-20 (Europe/Paris). Rama `feature/assermetry-ux-v2`, HEAD de partida para este cambio `3f25487`. Esta bitácora sustituye el seguimiento detallado de la implementación UX anterior y se limita a la versión vigente. La ficha de alcance, prioridades y separación prod/desa está en [docs/version.md](docs/version.md).

## Decisiones de alcance

- El punto 1 de la lista de pendientes (acreditación Kafka: auditoría P0-01/P0-02) y el punto 2 (retención de diarios: P0-03) pasan a mejoras no obligatorias. Se descarta implementar el punto 3 de esa lista (plazo individual por validador: P0-04) en v0.0.14. Los hallazgos P0-05 y P1-01 conservan sólo sus criterios prod aplicables.
- La razón comunicada para descartar el plazo individual es un timeout de 180 s para todas las validaciones. El checkout no muestra ese límite global: Source Router tiene 135 s en el cliente, Evidence Search 120 s de presupuesto de petición, el timeout LLM es por operación y el cierre de orden vence a los 30 minutos. La decisión no acredita terminación individual en 180 s.
- Bloquean la promoción sólo los fallos que afecten al perfil prod; los pendientes exclusivos de desa y FULL no bloquean prod.
- En prod el nivel de evaluación permitido es exclusivamente OFF, con caché WARM; SUMMARY, FULL y COLD quedan en desa. El motor común ya rechaza SUMMARY, FULL y COLD en el perfil prod, incluso para administradores e integraciones; CI verifica el perfil renderizado y el código, y tras desplegar comprueba el ConfigMap aplicado. Falta aceptación en el candidato desplegado.
- Todo cambio debe reutilizar motores y contratos existentes. Sin commit, push ni despliegue por este trabajo.

## Estado comprobado

- Código versionado en `06c66a4`: reintentos Kafka acotados con `KAFKA_MAX_RETRIES=3`, diario terminal y conservación de respuestas del generador; aceptación individual y descarte diagnosticado de aserciones inválidas; cierre `VALIDATED_WITH_ERRORS` si hubo descartes. Verificación local del fix de aserciones: 94 pruebas API/contrato, 28 de benchmark aislado y 14 archivos de pruebas unitarias frontend correctos. Falta aceptación integrada en kind y en el candidato prod.
- La orden kind `dab5975e-b9ca-4cb9-b279-17e5acc15c89` quedó en `ASSERTIONS_REQUESTED` por una aserción con categoría/tema incompatibles. El fix local reproduce el caso; la orden histórica no se relanzó ni modificó.
- La orden kind `fb1c4e2c-4d49-484b-a533-d39932db0109` cerró el 20-12 a las 18:00:04 UTC como `VALIDATED_WITH_ERRORS`: 18/18 respuestas, 17 completas y una en error. Worker 3, estrategia LOCAL, aserción 1: Source Router completó dos descubrimientos Exa y no registró final de clasificación; el cliente agotó 180 s. Código `SOURCE_ROUTER_FAILED`, texto `The read operation timed out`, `retryable=false` por excepción envuelta. Ruta no persistida a las 18:07 UTC; pod sin reinicios. La operación interna exacta que quedó esperando no está demostrada.
- El fix de Source Router está versionado en `f73314d`. El despliegue efectivo y la cobertura de aceptación por entorno no se han verificado en este análisis.
- El propietario confirma «pruebas E2E OK» en esta conversación. Faltan entorno, órdenes/campaña, escenarios y SHA servido para asociarlas a los criterios prod concretos; su confirmación se conserva separada de la verificación independiente.
- Verificación del fix de Router y validador: 95 pruebas focalizadas correctas; dos pruebas HTTP preexistentes no ejecutadas porque se bloquean al abrir el servidor de pruebas en este sandbox. Los overlays local y prod de Router y worker 3 contienen los nuevos límites al renderizar Kustomize.
- Topología de diarios: `check-runtime-topology.py` comprueba overlays y recursos efectivos con un solo motor. CI valida el render, captura identidad de PVC antes del despliegue y verifica réplica, estrategia, pod listo, PVC privado `Bound`, capacidad y continuidad del PVC/volumen después. Con Blockchain OFF se comprueban cinco consumidores; con ON se añade News Chain. La clave `strategy` duplicada se corrigió. Verificación local: dos pruebas del comprobador y renders de ambos modos correctos; falta ejecutar CI y verificar el candidato real.

## Corrección local de Source Router — pendiente de aceptación

1. Plazos configurables de 90 s para clasificación, 120 s para resolución completa y 135 s en el cliente. La clasificación conserva resultados válidos de intentos anteriores y admite un segundo intento tras timeout de transporte dentro del mismo presupuesto.
2. Recuperación existente de perfiles previos compatibles y resultado degradado con diagnóstico `CLASSIFICATION_TIMEOUT` si procede. Sólo se usan candidatos clasificados y elegibles.
3. Sin fuentes seguras tras un fallo técnico, la validación termina en `ERROR`; una ausencia legítima de fuentes conserva `UNKNOWN/ROUTER_NO_SOURCE`. La excepción envuelta mantiene la condición reintentable del timeout.
4. Trazas de inicio, fin y duración por ruta e intento sin prompts ni respuestas. Falta validar en kind, incluida respuesta tardía, carga simultánea y cierre E2E.

## Pendientes de v0.0.14

- **Prod:** aceptar propagación de errores conforme al contrato actual, verificar el rechazo efectivo de evaluación distinta de OFF/WARM en el candidato, topología efectiva, cierre agregado de órdenes y recorridos GUI/OIDC/LIGHT/BLOCKCHAIN aplicables. Cotejar el candidato Hetzner/K3s y registrar GO/NO-GO. La corrección de Source Router conserva su aceptación integrada propia.
- **Mejoras no obligatorias:** pruebas con broker real de reintentos, replay e idempotencia Kafka; política de retención y capacidad de los diarios persistentes. No bloquean la promoción.
- **Desa:** completar FULL, artefactos, benchmarks, visor y campañas de evaluación. Estos pendientes no bloquean prod mientras sus contratos funcionales y de seguridad prod se conserven.
- No se ha relanzado ninguna orden ni generado inferencias en este análisis. El commit `f73314d` ya existía al iniciar esta actualización documental.

## Próximo paso

Relacionar las pruebas E2E confirmadas por el propietario con su entorno, órdenes, escenarios y SHA servido. Cerrar sólo los criterios prod que esas evidencias cubran; ejecutar el preflight CI, comprobar OFF/WARM y la topología efectiva en el candidato, y revisarlo por separado.
