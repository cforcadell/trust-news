# v0.0.13c — Generación y cierre de órdenes

> Archivo histórico: fotografía del 03-12-2026. Para el estado vigente consultar [releases.md](releases.md), [backlog.md](backlog.md) y [next_releases.md](next_releases.md). Las referencias de estado y configuración que siguen describen aquella fecha.

**Estado local al 03-12-2026: `postTFM` en `2eab4fb33644fb800f8c10d9e412f698903f0077`, con la corrección de cuotas aún sin commit. NO-GO para abrir a clientes.** El operador indica que v0.0.13c ya está publicada en GitLab y GitHub; la etiqueta y su SHA no están en las referencias locales y la consulta de ambos remotos falló por DNS. Por ello, esta ficha no atribuye la corrección a la release publicada ni acredita su despliegue en Hetzner/K3s. La evidencia histórica de despliegue `722c1d57` tampoco acredita este árbol.

El [registro de v0.0.13b](releases/v0.0.13b.md) conserva el alcance de demos controladas y sus puertas pendientes. Esta versión incorpora el trabajo posterior de `postTFM` y el cierre de validaciones por plazo incluido en `43ef063`. El alcance integral que entonces se asignó a v0.0.13d está ahora en [backlog.md](backlog.md); la release v0.0.13d quedó limitada a [lo implementado](releases.md#v0013d--integraciones-oauth-y-cuotas-idempotentes).

## Base de Git y contenido

La comparación de referencias locales muestra **41 commits en `postTFM` que no están en `origin/main`**. Los primeros 30 llegan hasta `d8b97af` (`release v0.013b`) y pertenecen al trabajo de v0.0.13b. Hay once commits posteriores en el checkout local. Estas referencias no verifican el contenido de GitLab o GitHub en vivo.

| Commit posterior a v0.0.13b | Contenido verificable en el diff |
| --- | --- |
| `9cb6746` | Diseños y experimentos de estrategias de Generate Assertions, corpus sintético y motor de sondeo compacto. Los resultados aislados no prueban una mejora de calidad o latencia para producción. |
| `edef6b8` | Timeout HTTP de Generate Assertions y tiempo de espera de la GUI elevados a 120 segundos; ConfigMap y contrato de API actualizados. |
| `7e021a3` | Diseños movidos a `docs/architecture/designs/`, enlaces adaptados y diseño de streaming incorporado. |
| `e9bfa5f` | Prompt versionado de Generate Assertions ajustado para separar hechos independientes. Requiere evaluación de calidad con casos representativos. |
| `d693c25` | GUI: duración visible de generación, propagación de `source_url` en la publicación y diseño de cierre por plazo. |
| `43ef063` | Implementación del cierre de órdenes por plazo, pruebas y documentación de v0.0.13c/v0.0.13d. |
| `3390edb` | Motor local S03 de integraciones API, cuotas y aislamiento; alcance planificado de v0.0.13d, sin aceptación de despliegue. |
| `1a26755`, `fb19945`, `e79a982`, `2eab4fb` | Scripts y ajustes de diagnóstico y plan de pruebas OAuth; inspeccionar el diff individual antes de asignarlos a una release publicada. |

**Incluido en `43ef063`:** `ORDER_VALIDATION_DEADLINE_MINUTES` en Gateway (30 minutos por defecto, rango `0..1440`; `0` desactiva el plazo para órdenes nuevas), plazo persistido al entrar en `VALIDATION_PENDING`, reconciliador en News Handler, transición condicional de respuestas LIGHT/BLOCKCHAIN, estado terminal `VALIDATED_AUTOMATICALLY`, auditoría de cierres y respuestas tardías, resultado parcial traducido en la GUI y seguimiento hasta el plazo de la orden. [Diseño y límites](architecture/designs/order-validation-deadline-design-2026-11-21.md). Las órdenes antiguas sin plazo no vencen automáticamente; [el backfill](../scripts/operations/backfill_validation_deadlines.py) ofrece vista previa y aplicación explícita, pero no se ha ejecutado.

No se incorporan timeouts individuales a los validadores. El cierre no cancela trabajos ya enviados; una respuesta tardía no altera el resultado final ni cobra cuota de validación. Las validaciones ausentes se cuentan aparte, sin inventar votos ni resultados `ERROR`.

El [diseño de OAuth para integraciones API](architecture/designs/oauth-api-integrations-design.md) tiene [implementación local](security/s03-api-integrations.md) en este árbol de trabajo para el alcance planificado de v0.0.13d. Solo admite altas nuevas y deja `TrustNewsApi` para retirada. El overlay local declara `S03_INTEGRATIONS_ENABLED=true` y el de Hetzner `false`; hay que verificar los valores efectivos antes de atribuir un estado a cada entorno. La activación y aceptación en Hetzner siguen pendientes. El login OpenID Connect de la GUI con `TrustNewsWeb` queda fuera de ese cambio.

**Corrección local pendiente de commit para v0.0.13c:** tras detectar un doble cargo de `news_generation` en las pruebas de kind, Admin reserva, consume o libera cuota humana de forma atómica para `publishNew`, `publishWithAssertions` y `/extraer`; las órdenes con `quota_operation_id` evitan el segundo cargo Kafka. Las cuotas humanas y de integración conservan escrituras atómicas en documentos diferentes, pero comparten la comprobación de identidad y estado de los reintentos. Es un adelanto parcial de S05 para la generación de la demo, no el cierre de las cuotas por organización e integración ni de S05 completo. [Resultado y límites de la campaña kind del 01-12](security/cuotas-kind-validacion-2026-12-01.md).

## Evidencia y límites

- Las pruebas locales del cierre y la GUI pasaron: 26 pruebas Python en `test_order_validation_deadline.py` y `test_news_handler_document_shape.py`, las suites JS `pending-navigation.test.js` y `consensus-ui.test.js`, compilación Python y `git diff --check`. Cubren órdenes antiguas sin plazo, fechas UTC devueltas por MongoDB, cierre, respuesta tardía y seguimiento de la GUI. No constituyen una prueba E2E en K3s ni una migración de datos.
- La [campaña de cuotas](security/cuotas-kind-validacion-2026-12-01.md) del 01-12 comprobó en kind cinco órdenes y una extracción, además de capacidad concurrente y reintentos. La unificación de reglas del 03-12 pasó 40 pruebas Python locales y, tras redesplegar el perfil `apis-frontend` en kind, una prueba de ambos ledgers sobre MongoDB real con ocho conflictos rechazados. Esta segunda prueba creó cero órdenes y no llamó a LLM/Exa; no sustituye un E2E HTTP ni la aceptación en Hetzner/K3s. El coste externo facturado sigue sin contrastar.
- El E2E adicional del 03-12 creó exactamente dos órdenes LIGHT en kind: la humana terminó `VALIDATED_WITH_ERRORS` por una validación con error y la OAuth terminó `VALIDATED`. Ambas dejaron una sola operación de generación consumida y cero reservas; integración y organización quedaron también en 1/1. Las identidades, cuotas y asociación temporales se eliminaron y verificaron ausentes; se conservaron las dos órdenes como evidencia. La aceptación Hetzner/K3s y el coste externo facturado siguen pendientes.
- El timeout de 120 segundos se aplica a la ruta configurada de Generate Assertions; los overrides de proveedor, `LLM_TIMEOUT` y el proxy deben verificarse en el entorno efectivo antes de atribuir una mejora de latencia. Los experimentos de prompts y estrategias siguen siendo evidencia exploratoria.
- v0.0.13b conserva el límite de demos guiadas LIGHT/SMART, Blockchain OFF, mTLS y máximo dos organizaciones, con gasto supervisado. La apertura externa sigue **NO-GO** hasta completar las puertas S02/S03/S07a, S11-D/S12-D y la decisión explícita sobre el SHA y configuración realmente desplegados. Ningún resultado local de v0.0.13c sustituye esa aceptación.

## Puerta de candidato y siguiente versión

Antes de actualizar una publicación de v0.0.13c: cotejar sus tags y SHA reales en GitLab y GitHub, revisar el diff posterior, fijar un SHA candidato, ejecutar preflights sobre él, verificar render, configuración e imágenes efectivos en Hetzner/K3s, probar cuotas y cierre por plazo con datos desechables, y registrar la decisión GO/NO-GO. Esta ficha no acredita esos pasos.

La planificación posterior está en [backlog.md](backlog.md) y [next_releases.md](next_releases.md). La v0.0.13c no habilitó retirada de mTLS, beta ni producción.
