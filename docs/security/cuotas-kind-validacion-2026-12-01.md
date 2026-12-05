# Validación local de cuotas de generación — 01-12-2026

**Entorno:** `kind-trust-news`, árbol de trabajo sobre `2eab4fb`, cambios sin commit. Esta evidencia no acredita Hetzner/K3s. Blockchain permaneció deshabilitada. Cuenta GUI desechable ya existente, identificada aquí solo como `GUI-TEST`; sus credenciales y los identificadores de órdenes no se incorporan a este informe.

## Cambio aplicado

El motor Admin reserva, consume o libera atómicamente la cuota humana de `news_generation` mediante una operación identificada y un ledger en el documento de cuota. `publishNew`, `publishWithAssertions` y `/extraer` usan este contrato. El consumidor Kafka de Admin omite el cargo de generación cuando la orden ya tiene una operación de cuota. El flujo anterior cargaba dos veces una orden nueva: una vez al consumir la reserva y otra al recibir `assertions_generated`.

El consumo se confirma cuando se envía el trabajo de generación a Kafka o cuando `/extraer` devuelve el trabajo generado; el timeout posterior de validadores no revierte ese consumo. La liberación cubre fallos antes de ese punto.

## Resultado observado en kind

| Caso | Resultado |
| --- | --- |
| Orden LIGHT normal desde navegador | `VALIDATED`; contador +1, reservas 0. |
| Orden LIGHT con aserción precargada | HTTP 202, estado final `VALIDATED`; contador +1, reservas 0. |
| Extracción directa `/extraer` | HTTP 200; contador +1, reservas 0. |
| Cuota agotada | HTTP 429 en `publishNew`, `publishWithAssertions` y `/extraer`, sin crear nuevas órdenes. |
| Repetición y conflicto HTTP | Mismo cuerpo y clave: HTTP 202 con la misma orden. Misma clave con cuerpo distinto: HTTP 409. |
| Concurrencia contra MongoDB real | Límite 1: una reserva aceptada y otra HTTP 429; consumo repetido no suma dos veces. El registro temporal se eliminó. |
| Fallo simulado tras reserva | `release` repetido es idempotente; capacidad reutilizable, consumo 0 y reserva final 0. El registro temporal se eliminó. |
| Validadores sin réplicas antes de crear la orden | Estado `NO_VALIDATORS_AVAILABLE`; esto no representa un timeout de una solicitud ya asignada. |
| Deadline forzado con 12 respuestas pendientes | Orden real en `VALIDATION_PENDING` pasó a `VALIDATED_AUTOMATICALLY`, causa `VALIDATION_DEADLINE_EXCEEDED`; el consumo no se duplicó ni cambió tras restaurar validadores. |

Se crearon **cinco órdenes reales** en esta campaña, más una extracción directa; los intentos HTTP 429 no crearon órdenes. La cuenta de prueba empezó en 1/1 consumida. Durante la primera orden se descubrió un doble cargo del consumidor Kafka; se corrigió el motor y se descontó exactamente esa unidad duplicada solo en la cuenta desechable. El estado final es límite 7, consumidas 7, reservadas 0 y seis operaciones nuevas consumidas. La cuenta queda agotada. El coste externo facturado no se ha contrastado.

Las pruebas enfocadas de S03, cuotas y deadlines terminaron con **39 aprobadas** y dos avisos deprecados. `git diff --check` pasó. Admin, News Handler, Generate Assertions, Gateway y los tres validadores quedaron Ready. El deadline de Gateway se restauró a 30 minutos y las tres réplicas de validadores a una por deployment. El túnel local al Ingress se cerró.

La simulación de timeout modificó el deadline de una orden desechable ya pendiente; no demuestra la caída real de un proveedor ni una restauración de infraestructura. BLOCKCHAIN, clientes OAuth nuevos en vivo, costes facturados y Hetzner permanecen fuera de esta validación.

Artefactos internos del navegador: `/tmp/quota-kind-success-20261201/`, `/tmp/quota-kind-fixed-success-20261201/`, `/tmp/quota-kind-validator-timeout-20261201/` y `/tmp/quota-kind-forced-timeout-20261201/`. Contienen identificadores técnicos y deben tratarse como evidencia interna.

## Comprobación adicional del motor compartido — 03-12-2026

El checkout local `postTFM` sobre `2eab4fb`, con cambios sin commit, incorpora una regla común para comprobar identidad, estado y reintentos de operaciones de cuota humana y de integración. Las consultas atómicas siguen separadas porque una escribe la cuota del cliente y la otra los contadores de organización e integración en un documento. La prueba local de S03, seguridad y cierre terminó con **40 aprobadas**, dos avisos deprecados; compilación Python y `git diff --check` pasaron.

Se desplegó el perfil `apis-frontend` en `kind-trust-news` con `./skaffold run -p apis-frontend --status-check=true`; sus 11 deployments se estabilizaron. Dentro del nuevo pod Admin se probaron ambas rutas contra MongoDB real usando dos documentos desechables: reserva, consumo y consumo repetido dejaron una unidad consumida y cero reservadas en cada contador aplicable; seis reintentos con campo, coste o hash distinto y dos transiciones de consumo a liberación devolvieron 409. Los documentos se eliminaron al finalizar. La salida resumida fue `KIND_QUOTA_REPLAY_OK human=1 integration=1 conflicts=8 orders=0`.

Esta comprobación creó **cero órdenes**, no llamó a LLM ni a Exa y no consumió el máximo autorizado de diez órdenes. Verifica el motor de Admin con MongoDB real en kind; no repite los flujos HTTP de publicación, no contrasta facturación externa y no acredita Hetzner/K3s.

## Dos órdenes E2E y limpieza de identidades — 03-12-2026

Se desplegó el árbol local con `./skaffold run -p apis-frontend --status-check=true` en `kind-trust-news`; los 11 deployments del perfil estabilizaron. Se crearon por los motores S03 existentes una cuenta humana nueva con `TrustNewsWeb`, una organización temporal y un cliente OAuth nuevo con `client_credentials`. Los planes de alta se revisaron en modo lectura y se aplicaron con su hash; Blockchain permaneció fuera de las dos órdenes LIGHT. Antes de publicar, la cuota humana, la cuota OAuth y la de organización estaban en 0/1 consumida y cero reservadas; el cliente OAuth emitió token válido. No se reutilizaron identidades previas.

| Orden | Resultado | Cuota tras finalizar |
| --- | --- | --- |
| Humana, navegador real | Una publicación; `VALIDATED_WITH_ERRORS`. De doce resultados de validación, once terminaron `COMPLETED` y uno `ERROR`; el caso visual esperaba `VALIDATED` y marcó fallo. | Humana 1/1 consumida, 0 reservadas; una operación `consumed`. |
| OAuth, `Idempotency-Key` nuevo | Un POST HTTP 202; estado final `VALIDATED`; nueve validaciones `COMPLETED`. | Integración y organización 1/1 consumidas cada una, 0 reservadas; una operación `consumed`. |

Las dos órdenes poseen `quota_operation_id`, pertenecen a los propietarios previstos y siguen en la colección de órdenes como evidencia desechable. Se enviaron **exactamente dos órdenes**, sin repetir ningún POST; la autorización de hasta diez no se agotó. Ambas pudieron producir llamadas a LLM y Exa; el importe externo facturado no se ha contrastado. El resultado parcial humano requiere diagnóstico del validador que devolvió `ERROR`, pero no produjo reserva colgada ni un segundo cargo de generación.

Al terminar se verificó la procedencia exacta de las dos identidades. Se deshabilitaron y eliminaron el usuario y el cliente OAuth temporales de Keycloak; se eliminaron la membresía, la cuota humana, la asociación de integración, la organización temporal y los dos archivos privados de credenciales. Una segunda lectura confirmó cero identidades en Keycloak y cero registros asociados en MongoDB, con las dos órdenes conservadas. Se cerró el port-forward local al Ingress. Esta campaña valida el consumo de generación E2E en kind; no acredita el coste facturado ni la aceptación de Hetzner/K3s.
