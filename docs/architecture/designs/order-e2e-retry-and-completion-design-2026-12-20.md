# Diseño propuesto — Reintentos, errores y cierre integral de una orden E2E

Fecha: 2026-12-20. Objetivo: v0.0.14. Estado: propuesta para revisión del propietario.

**Decisión de alcance posterior:** el propietario descarta implementar el plazo individual por validador (punto 3 de la lista de pendientes; auditoría P0-04) en v0.0.14. La aceptación adicional de Kafka (punto 1; P0-01/P0-02) y la retención de diarios (punto 2; P0-03) pasan a mejoras no obligatorias. Los apartados de esta propuesta que dependen de esos plazos o pruebas ampliadas quedan como antecedentes, sin constituir criterios de promoción prod. El checkout no acredita un timeout global de 180 s para todas las validaciones; véase la [ficha de versión vigente](../../version.md).

## 1. Objetivo y alcance

Una orden aceptada debe llegar a un estado terminal observable, incluso si falla Generate Assertions, una API interna, un proveedor, una publicación Kafka, IPFS, blockchain o una validación. Cada fallo debe quedar correlacionado con la orden y la operación afectada. Cuando existan resultados válidos, se conserva su utilidad y se muestra qué parte falló. El cierre debe ser recuperable tras reinicios, con independencia de que la GUI, un cliente OAuth o una campaña estén consultando la orden.

Esta propuesta integra las prioridades 1, 2 y 4 de [v0.0.14](../../version.md). Utiliza el motor Kafka compartido, los contratos de error existentes, el reconciliador de News Handler, los modelos de orden y el consenso actual. Aplica a LIGHT y BLOCKCHAIN cuando esté habilitado, a publicación automática y con aserciones proporcionadas y a todos los consumidores de la API. Las herramientas de evaluación, benchmarks y exportación FULL siguen su aceptación propia en desa.

La aceptación de un POST, el cierre de una orden y la calidad de su resultado son tres hechos distintos. HTTP 202 significa que existe una orden aceptada con un compromiso persistente de ejecución. Una orden terminal puede contener fallos, resultados parciales o carecer de aserciones. Una campaña E2E evalúa si ese resultado coincide con el escenario esperado.

## 2. Estado actual verificado en el código

Se revisó el checkout de `feature/assermetry-ux-v2` basado en `82ef4ff`, incluyendo los cambios locales de reintentos. La inspección es estática; la batería previa de 124 pruebas correctas corresponde a la implementación local de reintentos, sin evidencia nueva de ejecución real.

| Componente | Comportamiento actual | Brecha para el cierre integral |
| --- | --- | --- |
| Gateway | Propaga estados HTTP del servicio y traduce excepciones de comunicación a 502. | El fallo de lectura/timeout y la causa original quedan condensados; después de un POST ambiguo puede existir una orden aunque el cliente no reciba su ID. |
| Publicación y cuota | News Handler reserva cuota, guarda la orden y envía a Kafka en pasos separados. | Un fallo entre esos pasos deja `CREATED` o `ASSERTIONS_REQUESTED`; el reconciliador ordinario carece de cobertura para esos estados. Un envío aceptado en el outbox puede seguir pendiente de broker. |
| Generate Assertions | Publica `assertions_not_generated` si falla extracción o queda vacía; el cambio local conserva resultados de éxito y error para replay sin repetir inferencia. | El error de generación es texto y número configurado de reintentos, con diagnóstico insuficiente de fase, estado HTTP y número efectivo de llamadas. Excepciones al construir la respuesta o agotar el inbox quedan en el diario local. |
| Kafka compartido | `KAFKA_MAX_RETRIES=3` reintentos adicionales, espera exponencial, errores permanentes y fallo terminal persistido en SQLite. El productor mantiene outbox y replay. | El fallo terminal del inbox no se traslada automáticamente a la orden. El productor registra aceptación duradera aun sin ACK del broker; varios llamadores registran una publicación como confirmada. El replay tiene un primer mensaje bloqueante y no gestiona vencimiento por operación. |
| News Handler | Valida mensajes y registra algunos inválidos; controla carreras en `persist_validation_result()` mediante revisión y plazo. | Algunos errores de esquema, discrepancia de política, postId no resoluble o comprobación de cuota terminan en `return`; el evento puede quedar auditado sin producir un resultado terminal. Un fallo tras pasar a `DOCUMENT_CREATED` puede hacer que el replay de generación sea descartado como antiguo antes de completar la asignación. |
| IPFS | Consume con un bucle propio y registra excepciones. | Carece de respuesta de fallo de subida equivalente a las otras etapas; una orden puede permanecer en `IPFS_PENDING`. |
| News Chain | Emite `blockchain_registration_failed` con etapa y posible hash de transacción. | El registro utiliza su consumidor propio; tras una confirmación ambigua se debe reconciliar la transacción antes de volver a enviar. Las respuestas antiguas pueden actualizar estados posteriores si no se condiciona la transición. |
| Validadores | LIGHT y BLOCKCHAIN tienen respuestas `ERROR` y `ValidationErrorDetails`; Evidence Search ya dispone de presupuesto de petición y circuit breaker. | Un bloqueo del proveedor o del hilo puede agotar plazas sin excepción; los wrappers de Router y Evidence Search pierden parte de la clasificación de timeout. Los fallos de entrega del resultado no llegan necesariamente al orquestador. |
| Source Router / Evidence Search | Reutilizan perfiles, aplican fallback y conservan diagnósticos de adquisición. Evidence Search devuelve 502 si todas sus búsquedas fallan. | Algunas excepciones de fallback o clasificación quedan sólo en logs o trazas opcionales. Hay que distinguir éxito recuperado, degradación con evidencia útil, ausencia genuina de resultados y fallo de proveedor. |
| Cierre | `expire_validation_order()` vence únicamente `VALIDATION_PENDING`; las respuestas reales de error cuentan como completadas; las ausencias se auditan. | Las fases anteriores a la validación carecen de plazo persistido; el cierre actual no cancela ni limita cada validación individual. |
| GUI y E2E | Cada consumidor tiene su propia lista de estados terminales y plazo. | GUI y smoke E2E omiten `BLOCKCHAIN_ERROR` como terminal. El benchmark histórico omite también `VALIDATED_AUTOMATICALLY`. OAuth/S03 espera hasta 600 s por fase y acepta estados con errores en determinados escenarios. La GUI usa el plazo de validación devuelto; el smoke usa un límite propio, por defecto cinco minutos. |

Referencias de implementación: [Gateway](../../../api/gateway/main.py), [News Handler](../../../api/news-handler/main.py), [Generate Assertions](../../../api/generate-asertions/main.py), [IPFS](../../../api/ipfs/main.py), [News Chain](../../../api/news-chain/main.py), [validador](../../../api/validate-asertions/main.py), [Kafka](../../../api/common/utils/kafka_delivery.py), [contratos Kafka](../../../api/common/utils/kafka_contracts.py), [ciclo de vida](../../../api/common/utils/order_lifecycle.py), [GUI](../../../web_classic/app/js/app.js), [smoke E2E](../../../tests/frontend/e2e/ui-smoke-test.js), [campaña OAuth](../../../scripts/security/s03_campaign_public.py), [benchmark](../../../tests/llm-benchmark/llm-benchmark.py).

## 3. Propuesta de arquitectura

```mermaid
flowchart TD
  C[GUI / OAuth] --> G[Gateway]
  G --> N[News Handler: orden y operaciones persistidas]
  N --> K[Kafka: solicitudes y respuestas]
  K --> A[Generate Assertions]
  K --> I[IPFS / News Chain si BLOCKCHAIN]
  K --> V[Validadores]
  V --> R[Source Router / Evidence Search]
  A --> K
  I --> K
  V --> K
  K --> N
  N --> M[(MongoDB: estado, resultados y auditoría)]
  M --> W[Reconciliador de plazos y operaciones]
  W --> N
  M --> G
  G --> C
```

News Handler es propietario de las transiciones de la orden y su cierre. Los servicios ejecutores son propietarios de sus operaciones, resultados y evidencia de error. Gateway conserva las reglas de autenticación, permisos y cuota. Las herramientas E2E observan estados y errores mediante las APIs existentes. Se preservan las cuatro reglas BLOCK de Cloudflare, OIDC `TrustNewsWeb`, OAuth y las políticas de propietario y organización.

### 3.1. Una operación lógica por etapa o asignación

Ampliar `OperationalMessage` y los contratos comunes con metadatos operativos opcionales, versionados y ajenos a la captura de evaluación. Cada operación lleva un identificador estable derivado de `order_id`, etapa y, cuando se trate de una validación, aserción y validador. Las instrucciones y respuestas correlacionan esa identidad; los mensajes históricos mantienen su correlación actual por orderId o postId. El `message_id` de cada solicitud o resultado es estable en sus reentregas. La identidad técnica Kafka topic/partition/offset sigue siendo útil para el inbox, junto a la identidad lógica que evita duplicar sus efectos.

En MongoDB, persistir dentro de la transición de la orden las intenciones de etapa o de cada asignación, incluyendo su estado, identificador y plazo. La propia transición atómica debe dejar suficiente información para recuperar una publicación interrumpida. El motor `DeliveryJournal` sigue gestionando los bytes enviados y sus ACK; el reconciliador usa la intención registrada para recuperar pasos pendientes, con identidad y contenido estables. Evitar transacciones distribuidas entre SQLite, Kafka y MongoDB y documentar explícitamente las ventanas de replay.

Estados internos de una operación: `PENDING`, `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `EXPIRED`. Un fallo con envío o efecto ambiguo permanece reconciliable hasta su plazo; el historial conserva la incertidumbre aunque se cierre la orden. La proyección pública puede resumir estos estados mediante las fases del Proceso, manteniendo el campo `status` de orden y las validaciones existentes.

### 3.2. Un motor de transición y recuperación

Extender `order_lifecycle.py` y reutilizar el patrón condicional de `persist_validation_result()` y `expire_validation_order()`. La persistencia de transiciones de News Handler debe comprobar fase esperada, identificador de operación y revisión de orden. Una transición terminal y su intención de auditoría se guardan juntas; un evento idempotente se materializa posteriormente si el proceso cae entre ambos pasos.

El reconciliador actual de 30 segundos se amplía de `VALIDATION_PENDING` a todas las fases de las órdenes nuevas. Debe recuperar una etapa interrumpida cuando aún hay presupuesto y cerrar expresamente los vencimientos. En particular, una orden en `DOCUMENT_CREATED` con asignación incompleta o en `IPFS_UPLOADED` con registro aún no despachado se reanuda desde su intención persistida. Un error en la reconciliación de una orden se registra y permite procesar las restantes del lote. La ausencia de consumidores, un broker totalmente caído o la pérdida de un PVC tampoco dejan la orden pendiente indefinidamente: el plazo persistido en MongoDB permite su cierre tras recuperar News Handler y su base de datos. Una indisponibilidad total de ambos impide actualizar el estado hasta restaurar el servicio; el vencimiento efectivo debe procesarse al recuperar el acceso.

Las respuestas duplicadas o tardías de generación, registro y validación se reconcilian para auditoría y posibles efectos externos pendientes. Un estado terminal se conserva de manera estable. Los datos del resultado válido recibido antes del cierre permanecen disponibles.

## 4. Política común de reintentos

Mantener `KAFKA_MAX_RETRIES=3` con su semántica actual de tres reintentos adicionales al intento inicial. Internamente utilizar un presupuesto de intentos totales por operación junto con un deadline absoluto. Los nombres existentes de LLM y búsqueda `LLM_MAX_RETRIES` y `SEARCH_MAX_RETRIES` actualmente significan intentos totales; conservar su comportamiento efectivo durante la migración y documentar sus unidades. Reutilizar la lógica de las factorías compartidas y los circuit breakers existentes.

| Situación | Política propuesta | Responsable |
| --- | --- | --- |
| HTTP 400, 401, 403, 404, 422, esquema inválido, error de configuración permanente | Terminar la operación con causa tipada. Un 404 de contenido individual permite continuar otras fuentes. | Servicio que llama / adaptador común |
| HTTP 408, conexión, timeout de lectura, 500/502/503/504 | Reintento limitado de una operación segura, espera exponencial, dispersión aleatoria y deadline residual. | Propietario de la llamada |
| HTTP 429 del proveedor | Respetar `Retry-After` cuando esté disponible y quepa en presupuesto. Cancelar la operación vencida; limitar a diez minutos desde la asignación de la validación. | Factorías/adaptadores |
| HTTP 429 de cuota de la plataforma, permisos o identidad | Resultado de rechazo de la API. El cliente no reinicia automáticamente una publicación. | Gateway/News Handler |
| HTTP 200 incompleto, JSON inválido o esquema de IA incorrecto | Considerar completa la llamada sólo tras leer y validar la respuesta. Una reparación guiada del LLM comparte el presupuesto de llamadas y tiempo del generador. | LLM y servicio consumidor |
| Excepción inesperada | Clasificar en común, registrar el tipo y conservar los fallos de ejecución. Reintento acotado sólo cuando la operación sea reproducible con seguridad. | Motor de ejecución |
| Kafka sin ACK, timeout de envío o desconexión | Mantener el outbox durable, distinguir envío confirmado de pendiente/ambiguo; reanudar por mensaje y con espera. | Motor Kafka |
| Kafka registro corrupto, contrato no válido, tamaño excesivo | Fallo terminal de transporte o entrada; si se puede verificar la correlación, notificar la etapa afectada. | Motor Kafka / receptor |
| Fallo al procesar un inbox | Reintentos persistidos; al agotarse, emitir y conservar una notificación terminal correlacionada. | Motor Kafka |
| Blockchain con efecto externo ambiguo | Consultar intención, hash y recibo de transacción; reenviar únicamente la misma transacción cuando proceda y dentro del plazo. | News Chain / validador |
| Fallback exitoso o fuente individual inaccesible | Conservar incidencia y recuperación. Si la evidencia funcional restante permite completar el trabajo, continuar con resultado válido y cobertura real. | Router / Evidence Search / validador |

El motor de Kafka recupera la entrega y los resultados guardados. Las factorías controlan reintentos de las llamadas reales del proveedor, incluidos reparaciones y recursos de fallback. El presupuesto de una operación ya empezada persiste o se recupera mediante su identidad; reentregar un mensaje no concede un presupuesto nuevo a las llamadas externas que ya constan como realizadas. Ante una caída durante una llamada cuyo proveedor no ofrece idempotencia, registrar el intento ambiguo y reconciliar antes de repetir. La semántica de Kafka sigue siendo entrega al menos una vez con efectos idempotentes a nivel de aplicación.

En el outbox, sustituir el bloqueo por el primer pendiente por selección de operaciones cuyo próximo intento sea elegible. El envío debe estar temporalmente acotado; la cancelación de la espera del ACK puede dejar el efecto ambiguo y el mensaje durable. Los receptores deben comprobar el plazo antes de iniciar trabajo vencido. Conservar resultados, y emitir auditoría tardía para respuestas de trabajo previamente ejecutado. Los errores al almacenar o recuperar el diario se propagan a supervisión del consumidor, con estado pendiente recuperable.

## 5. Plazos globales y por operación

Propuesta inicial de configuración, pendiente de validación con los tiempos reales. No se debe aumentar un timeout de forma aislada para resolver un bloqueo.

| Propiedad propuesta o vigente | Valor inicial | Aplicación |
| --- | ---: | --- |
| `ORDER_EXECUTION_DEADLINE_MINUTES` (nueva) | 45 min | Techo absoluto desde la aceptación persistida de la orden |
| `GENERATION_DEADLINE_SECONDS` (nueva) | 300 s | Desde el despacho de generación, incluida cola Kafka, LLM, reparación y publicación |
| `IPFS_DEADLINE_SECONDS` (nueva) | 120 s | Subida y respuesta |
| `BLOCKCHAIN_REGISTRATION_DEADLINE_SECONDS` (nueva) | 300 s | Registro y reconciliación de confirmación |
| `VALIDATION_EXECUTION_DEADLINE_SECONDS` (nueva) | 600 s | Desde la asignación persistida de cada par, incluida cola y dependencias; los 429 quedan dentro del mismo plazo |
| `ORDER_VALIDATION_DEADLINE_MINUTES` (vigente) | 30 min | Plazo agregado desde el inicio de validación, limitado por el deadline global |
| `KAFKA_MAX_RETRIES` (vigente) | 3 | Reintentos de procesamiento dentro del tiempo disponible |

Los valores son una propuesta de partida y se pueden ajustar después de una aceptación representativa de carga y latencia. El límite global se fija una vez en la creación de la orden; los plazos de etapas y asignaciones se limitan a ese instante. El ajuste de configuración afecta a órdenes nuevas. Cada asignación vencida sin información concluyente se marca como ausencia individual auditada. Si todas las asignaciones han terminado o vencido, la orden se puede cerrar antes del límite agregado; si queda alguna ausencia se conserva `VALIDATED_AUTOMATICALLY` y `VALIDATION_DEADLINE_EXCEEDED`, con los plazos de cada par registrados. Si el valor vigente de plazo de validación es `0`, se mantiene la ausencia de límite específico de esa fase, mientras el nuevo techo global aprobado gobierna la orden nueva. Esta semántica ampliada requiere aceptación explícita en el diseño.

News Handler calcula, guarda y propaga fechas absolutas UTC mediante metadatos internos autenticados. Las llamadas siguientes usan el mínimo de su timeout configurado y el tiempo restante. La cola, el tiempo de respuesta completo, parseo, reintentos, publicación y almacenamiento consumen el mismo presupuesto. Las dependencias deben recibir el plazo y aplicarlo también a lecturas bloqueantes; `asyncio.wait_for()` alrededor de `asyncio.to_thread()` sólo limita la espera del llamador y no detiene el hilo. Se requiere cancelación cooperativa y timeouts de red efectivos, con ejecución acotada de tareas síncronas; si una dependencia no admite interrupción segura, se aísla su ejecución antes de liberar capacidad para nuevos trabajos. Una tarea tardía se registra y no altera un resultado terminal.

El plazo global es un máximo, no un tiempo de espera sistemático. Un fallo definitivo conocido cierra inmediatamente su operación y puede cerrar inmediatamente la orden si no quedan operaciones útiles. Un error real comunicado por un validador es respuesta terminal y no consume más plazo esperando esa respuesta.

## 6. Contrato común de errores y propagación

Reutilizar `ValidationErrorDetails` como base de un contrato operativo común, extendiéndolo con campos opcionales compatibles. `AssertionsNotGeneratedPayload` y `BlockchainRegistrationFailedPayload` conservan sus campos históricos y incorporan `error_details`; la ausencia de campos nuevos en datos históricos se interpreta según su esquema anterior. El formato evita volcar respuestas crudas de proveedores, textos privados, cabeceras, credenciales o URLs internas. Los diagnósticos funcionales están disponibles en OFF, SUMMARY y FULL. Las trazas ampliadas permanecen sujetas a la captura autorizada.

| Campo | Función |
| --- | --- |
| `stage`, `code`, `message`, `status_code`, `retryable` | Contrato actual; causa estructurada, mensaje seguro y estado HTTP original si existe |
| `service`, `dependency`, `operation_id` | Localización estable del fallo y del salto E2E |
| `attempts`, `max_attempts`, `retry_exhausted`, `terminal_reason` | Distinguir si el error permitiría reintento de si se agotó el presupuesto o fue definitivo |
| `occurred_at`, `deadline_at`, `error_id` | Trazabilidad e idempotencia de la incidencia |
| `response_received`, `effect_status` cuando proceda | Diferenciar respuesta real, ausencia, fallo de entrega y efecto externo ambiguo |

Ejemplo conceptual de un timeout de Source Router después del presupuesto disponible:

```json
{
  "stage": "SOURCE_ROUTER",
  "code": "SOURCE_ROUTER_TIMEOUT",
  "message": "Se agotó el plazo para resolver fuentes",
  "service": "validate-asertions",
  "dependency": "source-router",
  "operation_id": "<orden>:validation:<asercion>:<validador>",
  "retryable": true,
  "attempts": 1,
  "retry_exhausted": true,
  "terminal_reason": "DEADLINE_EXCEEDED"
}
```

Diferenciar el estado HTTP observado de una clasificación local de timeout. Si no hubo respuesta HTTP, `status_code` queda ausente; Gateway puede mapear un timeout propio a 504 sin atribuirlo al proveedor. Los clientes conservan el código HTTP y el campo `detail` existentes; se añade el detalle estructurado de forma compatible. Las peticiones directas a Generate Assertions retornan el fallo HTTP correspondiente y su correlación; en publicación asíncrona, el mismo tipo de fallo se expresa mediante el estado y resultado de la orden. Un 401/403 de un proveedor externo se identifica como fallo de credenciales de la dependencia, conservando su código original en `error_details` y usando un código de error de dependencia ante el cliente. Los 401/403 del Gateway siguen indicando autenticación y autorización del usuario.

### 6.1. Transporte de errores Kafka

Reutilizar `assertions_not_generated`, `validation_completed`/`light_validation_completed` con `execution_status=ERROR` y `blockchain_registration_failed` para los fallos funcionales de dichas etapas. Incorporar una única acción interna genérica, propuesta `operation_failed`, en `kafka_contracts.py` para fallos de infraestructura, despacho, procesamiento y etapas sin modelo de resultado de error (por ejemplo IPFS). La acción lleva identidad de operación, fase, contexto de evaluación y `error_details`. Usa el topic de respuestas existente con autorización interna y validación de pertenencia a la asignación. No requiere nuevos endpoints públicos.

El diario del consumidor conserva el fallo terminal y la intención de notificarlo en una operación SQLite atómica, y se reintenta su entrega mediante el motor común de outbox. El resultado previamente persistido debe reutilizarse cuando exista. Si el fallo ocurre procesando una respuesta en News Handler, se registra contra su operación o se mantiene reconciliable; no se genera una cadena recursiva de mensajes de fallo de una notificación de fallo. Ante un registro que no permite correlacionar fehacientemente una orden, el diario conserva la incidencia operativa y la orden afectada puede vencer con ausencia auditada por su plazo. Ante un broker inaccesible, el reconciliador independiente de Kafka produce el cierre por plazo; la evidencia terminal puede llegar posteriormente como auditoría.

Revisar el mecanismo `terminal_message()` existente para que el exceso de tamaño identifique la etapa e identidad correctas. Un fallo al entregar una respuesta válida se registra como fallo de entrega, distinguiéndolo de una ejecución fallida real. El documento funcional, cuando se haya generado y guardado, se conserva y se intenta recuperar mediante la identidad de la operación. Mantener el límite vigente de 3,5 MiB y la exclusión de trazas voluminosas.

### 6.2. Admisión, cuota y publicación ambigua

Una petición rechazada antes de persistir la orden (autorización, cuota, formato) devuelve el error HTTP correspondiente. Para una petición aceptada, persistir junto con la orden la intención inicial y la identidad de cuota. Si Kafka está temporalmente indisponible y la intención es durable, devolver 202 con `order_id` y estado de despacho pendiente. Si la cuota reservada no se pudo conciliar aún, el estado debe reflejarlo y el reconciliador decide con la misma identidad de operación antes de duplicar efectos o liberar una cuota que podría consumirse posteriormente.

Reutilizar `Idempotency-Key` y la reserva/consumo/liberación existentes. Proponer una clave estable por acción de publicación GUI en memoria y conservarla durante la recuperación de una respuesta ambigua, igual que en OAuth. La recuperación de la operación debe localizar una orden existente aunque el POST original no hubiera retornado 202 y la reserva estuviera pendiente. El aislamiento de propietario, organización, integración y huella de la petición sigue siendo obligatorio. El mismo identificador nunca debe crear otra orden ni otro cargo; una petición con contenido diferente reutilizando la clave se rechaza. Los reintentos de GET son seguros dentro de su plazo de observación.

## 7. Política de cierre y continuación con fallos

Conservar los estados actuales y añadir fase de fallo, causa, hora de cierre y resumen de incidencias. Un resultado terminal describe el recorrido realmente ejecutado. La verificación parcial conserva todas las evidencias y votos válidos disponibles. Los efectos blockchain que no estén confirmados permanecen visibles como inciertos; no se cambia a LIGHT automáticamente, pues son contratos y garantías distintos.

| Caso | Estado terminal propuesto | Resultado |
| --- | --- | --- |
| Generación agotada, error de proveedor, esquema inválido o plazo vencido sin aserciones | `ASSERTIONS_NOT_AVAILABLE` | Texto original, fallo estructurado y métricas de generación; sin iniciar validaciones |
| Fallo previo que impide admitir la orden | Error HTTP original | Sin orden nueva; reconciliar reserva si llegó a existir |
| Fallo de preparación/asignación o persistencia del documento tras admisión | `FAILED` con fase y código | Conservar aserciones disponibles y causa |
| Cuota definitiva excedida durante ejecución | `QUOTA_EXCEEDED` | Conservar aserciones y causa |
| IPFS o registro blockchain fallido o expirado | `BLOCKCHAIN_ERROR` | Conservar documento/aserciones, CID o hash cuando existan y estado de integridad; sin afirmar registro confirmado |
| Asignación completada legítimamente sin validadores | `NO_VALIDATORS_AVAILABLE` | Aserciones disponibles, sin votos |
| Todas las validaciones esperadas terminan y tienen éxito | `VALIDATED` | Consenso conforme a política vigente |
| Todas las asignaciones tienen desenlace conocido y alguna falla | `VALIDATED_WITH_ERRORS` | Resultados válidos parciales, errores reales y fallos de despacho identificados; incluso cuando todas fallan |
| Una o más asignaciones siguen sin resultado verificable al vencer el plazo | `VALIDATED_AUTOMATICALLY` | «Completada automáticamente», resultados disponibles, ausencias auditadas y causa de plazo |

Distinguir por aserción/validador los resultados válidos, respuestas reales de error, fallos terminales de despacho/entrega y ausencias. El fallo de infraestructura de una asignación se registra con su origen en la operación correspondiente, sin crear un voto ni atribuir al validador una respuesta que no emitió. `missing_pairs()` y `completed_status()` deben evolucionar en común para contabilizar los desenlaces conocidos; `validations` conserva los resultados reales del validador. Una falta de respuesta se conserva como ausencia auditada. El consenso, los pesos y las citas se calculan sobre votos válidos conforme a `scoring.py`; si no hay ninguno, se mantiene `NO_VALID_RESPONSES`/`ALL_VALIDATIONS_FAILED` cuando corresponda. `UNKNOWN` por ausencia de evidencia legítima se diferencia de un fallo técnico.

La suma de resultados válidos, errores de respuesta, fallos terminales de infraestructura, ausencias y pendientes debe coincidir con las asignaciones efectivas. Al terminar, pendientes es cero. Las aserciones sin asignación se contabilizan aparte. La orden incorpora `closed_at`, `closure_reason`, plazo efectivo y un resumen de errores/degradación, incluyendo fase e incidencias recuperadas. Los datos funcionales deben ser iguales para OFF, SUMMARY y FULL con las mismas respuestas y condiciones.

## 8. Contrato único de observación E2E

Publicar la semántica de estados mediante los contratos compartidos existentes y exponer en `/orders/{order_id}` información aditiva como `is_terminal`, `closure_reason`, `closed_at`, plazo global, resumen de operaciones y errores. La respuesta 202 incluye el plazo efectivo. Los resúmenes de error deben ser compactos, con causa raíz, contadores y referencias de auditoría. El endpoint de eventos vigente limita la respuesta a 100 registros y carece de orden garantizado. Proponer orden estable e identificador de evento, con paginación opcional en la misma ruta y compatibilidad del formato de lista; el resumen de orden debe incluir los errores terminales relevantes aunque los eventos excedan el límite. Un 404 de eventos vacíos o una indisponibilidad de esa consulta se registra como incidencia de observación, diferenciada del resultado funcional conocido por el detalle de orden. La lista de estados de `order_lifecycle.py` es la referencia del servidor; la GUI, las campañas y los runners consultan esa información, con compatibilidad explícita para versiones antiguas. No usar `startsWith("VALIDATED")` como sustituto de la evaluación del resultado.

| Dimensión de prueba | Criterio |
| --- | --- |
| Admisión | HTTP esperado, identidad de operación, `order_id` si fue aceptada, cuota correcta |
| Cierre E2E | Estado terminal reconocido dentro del plazo de negocio, con `closed_at` y `closure_reason` |
| Resultado funcional | Estado esperado del caso, aserciones, documentos, evidencias, consenso y cobertura real |
| Fiabilidad | Error tipado y fase correctos, adjudicación de intentos, ausencia de bloqueos, reconciliación de efectos y respuesta tardía |
| Seguridad | Identidad, propietario, permisos y cuota correctos; ninguna fuga de errores entre organizaciones |
| Observabilidad | Historial de estados, errores recuperados o terminales y evidencias disponibles aunque el escenario falle |

Un caso de fallo inyectado es PASS si obtiene exactamente el cierre previsto y la auditoría correspondiente. El caso normal exige `VALIDATED` y los criterios funcionales esperados. `VALIDATED_WITH_ERRORS` o `VALIDATED_AUTOMATICALLY` en un caso normal reflejan una ejecución terminal con degradación y un resultado E2E fallido si esa degradación no fue admitida de forma explícita por el caso. Una prueba de seguridad puede aceptar el desenlace esperado mientras el resultado de calidad se registra por separado.

Adaptar `tests/evaluation/core/order_execution.py` y el `wait_for_order()` reutilizado por evaluación/benchmark para conservar siempre el último snapshot de la orden y sus eventos, incluidos los estados terminales de error. Registrar inmediatamente el `order_id` tras el POST, antes de comprobar condiciones adicionales de evaluación. Las campañas OAuth de `scripts/security/s03_campaign_public.py` deben usar la misma semántica de terminalidad y conservar causas detalladas, incluso si no aparecen aserciones.

En la GUI, el seguimiento usa la fecha del servidor y reconoce `BLOCKCHAIN_ERROR` y los demás terminales. Las incidencias de proveedor, generación, transporte, ausencia y validación aparecen en Resumen, Proceso y Auditoría con códigos y mensajes seguros en ES/EN. La UI distingue error de conexión al consultar la orden de error de ejecución de la orden. Un fallo temporal de GET puede reintentarse o reanudar seguimiento sin publicar otra noticia. Los E2E de navegador deben observar el mismo estado terminal del servidor y verificar su representación exacta. La ventana de observación utiliza el deadline persistido más un margen configurable de reconciliación y consulta, respetando un límite externo explícito de campaña; si se alcanza ese límite sin observar el cierre, el diagnóstico es timeout de observación y se conserva la orden para consulta posterior. No se declara cerrado el producto por haber terminado el polling.

## 9. Matriz de aceptación propuesta

Los casos se parametrizan por etapa, modo, tipo de fallo y momento de inyección usando fixtures y adaptadores reutilizables. Los casos de resiliencia deben verificar las transiciones y efectos reales, no limitarse al código HTTP devuelto.

| Caso | Inyección | Resultado exigido |
| --- | --- | --- |
| A1 | Publicación normal LIGHT y BLOCKCHAIN habilitado | Estado terminal, resultado funcional y auditoría esperados |
| A2 | Error de entrada, permiso o cuota | HTTP correcto, sin orden duplicada ni efectos no autorizados |
| A3 | POST 502/504 después de guardar intención | Recuperar el mismo ID con la misma clave, cuota única |
| G1 | Generate Assertions: 401/403/429/502, excepción Python, JSON incompleto o esquema inválido | Error tipado, número real de intentos, `ASSERTIONS_NOT_AVAILABLE` al agotar presupuesto, conservación del texto |
| G2 | Generación correcta y caída antes de publicar | Replay del resultado persistido, sin repetir inferencia acreditada |
| K1 | Broker caído antes de envío/ACK o reinicio entre inbox y procesamiento | Estado de despacho correcto, recuperación o vencimiento auditable, sin doble efecto |
| K2 | Mensaje permanente, tamaño excesivo, contrato inválido o agotamiento de handler | Liberar plaza; notificar fallo correlacionado o ausencia al plazo; siguiente mensaje progresa |
| K3 | Notificación terminal no publicable, PVC lleno o perdido | Recuperar intención si es posible, cierre mediante reconciliación, incidencia de almacenamiento/entrega documentada |
| N1 | Caída entre `DOCUMENT_CREATED` y asignación o entre etapa y despacho | Recuperar etapa exacta sin descartar trabajo por deduplicación prematura |
| I1 | IPFS inaccesible o respuesta inválida | `BLOCKCHAIN_ERROR`, fase IPFS, documento disponible |
| B1 | Envío blockchain ambiguo, transacción revertida o confirmación tardía | Reconciliar mismo hash sin nueva transacción lógica; cierre/error y auditoría coherentes |
| V1 | Un validador devuelve error HTTP o excepción mientras otros responden | `VALIDATED_WITH_ERRORS`, resultados válidos conservados, error real sin voto |
| V2 | HTTP 429 persistente, 200 sin body completo, proceso detenido | Fin individual dentro del presupuesto; error conocido o ausencia auditada; continuidad de otras asignaciones |
| V3 | Todos los validadores fallan o no se asigna ninguno | Cierre correcto según error real o falta de asignación, ausencia de consenso válido |
| V4 | Respuesta tardía o duplicada con cierre concurrente | Estado final estable, cuota y consenso sin duplicación |
| R1 | Fuente individual falla y fallback aporta evidencia admisible | Resultado funcional válido con incidencia recuperada visible |
| R2 | Todos los proveedores o clasificación esencial fallan | Fallo de etapa visible; evitar convertirlo en abstención genuina |
| E1 | Error temporal al consultar GET, recuperación de conexión | Runner conserva ID, reintenta observación sin publicar otra vez, obtiene snapshot terminal |
| E2 | Comparar OFF/SUMMARY/FULL con respuestas deterministas en desa; comprobar sólo OFF/WARM en prod y rechazo de los demás niveles | Mismos desenlaces funcionales, errores y cuotas; FULL añade sólo diagnóstico autorizado en desa |

Orden de ejecución de pruebas:

1. Unitarias y de contrato, sin llamadas a IA, con relojes controlados y errores simulados. Reutilizar `tests/api/test_order_validation_deadline.py`, `test_evaluation_policy.py`, `test_generate_assertions_units.py` y tests de orquestación de validadores.
2. Integración de resiliencia local con Kafka, MongoDB, reinicios, pérdida simulada de almacenamiento e inyección controlada de errores HTTP. Probar LIGHT y BLOCKCHAIN con sus capacidades habilitadas; reconciliar estados y cuota.
3. E2E en kind con perfiles reproducibles y fallos controlados. La ejecución con proveedores reales requiere presupuesto autorizado, incluido el conteo de publicaciones ambiguas.
4. Aceptación del mismo candidato en el perfil prod/Hetzner, con los modos realmente habilitados, OIDC/OAuth, cuotas, aislamiento, errores visibles y recuperación. Las comprobaciones específicas de FULL, benchmarks y visor se aceptan en desa y carecen de efecto bloqueante sobre prod mientras se preserven contratos activos.

## 10. Secuencia de implementación para revisión

| Fase | Entregable | Prioridad |
| --- | --- | --- |
| 1 | Contrato operativo de error y correlación; normalización HTTP y clasificación común; estados terminales compartidos | P0, prod y desa |
| 2 | Intenciones persistidas, reconciliador de todas las fases e idempotencia de transiciones; recuperación de admisión y cuota | P0, prod y desa |
| 3 | Notificación durable de fallos Kafka, semántica de ACK, retry de outbox, adaptación IPFS y registro blockchain con reconciliación segura de efectos | P0, prod y desa |
| 4 | Deadline absoluto por operación, propagación a providers y HTTP, cancelación efectiva, límites de concurrencia y cierre parcial | P0, prod y desa |
| 5 | Proyección de errores y estados en GUI, OAuth, campañas y runners E2E; aceptación de la matriz | P0, prod y desa |
| 6 | Exportación FULL ampliada, campañas de calidad/benchmark del detalle y visor | Desa; cierre independiente |

Las fases 1–5 forman un cambio integrado de la cadena; los contratos opcionales permiten migrar servicios sin romper consumidores históricos, pero la aceptación del producto exige demostrar el recorrido conjunto. Las órdenes existentes conservan sus plazos y comportamiento de cierre ya persistidos. Las nuevas operaciones reciben automáticamente los campos y límites del diseño. Cualquier migración de órdenes históricas pendientes requiere una decisión y revisión propias; se reutilizaría la estrategia de vista previa del [diseño de cierre por plazo anterior](order-validation-deadline-design-2026-11-21.md).

Decisiones propuestas al propietario: aceptar el techo global desde admisión y los límites iniciales de la sección 5, mantener el cierre automático y los estados terminales existentes, y utilizar el identificador de operación y la notificación de fallo durable como contrato común para las etapas. La aprobación del diseño precede a la implementación y a las pruebas reales.
