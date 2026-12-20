# v0.0.14 — Rediseño frontend y fiabilidad de la validación

**Estado del checkout al 19-12-2026: en desarrollo en `feature/assermetry-ux-v2`, HEAD `d440eb6`. Pendiente de cierre y promoción.** El rediseño, la configuración experimental F01-C de Generate Assertions, el límite de cinco validaciones LIGHT por worker y las dos réplicas de Source Router están en commits locales. La captura de evaluación por orden y la entrega Kafka acotada siguen como cambios del árbol de trabajo, sin commit ni aceptación de integración. Las pruebas de navegador con servicios reales y la aceptación del candidato en Hetzner siguen pendientes. Se mantienen los límites de acceso de [v0.0.13d](releases.md#v0013d--integraciones-oauth-y-cuotas-idempotentes) y las puertas de [backlog.md](backlog.md).

La ficha sustituye a la fotografía de v0.0.13c, conservada en [releases/v0.0.13c.md](releases/v0.0.13c.md). La planificación posterior permanece en [next_releases.md](next_releases.md).

## Alcance planificado del rediseño frontend

Rediseñar de forma transversal la GUI existente: navegación, jerarquía visual, formularios, estados de orden, revisión de aserciones, evidencias y resultados. Conservar acciones, rutas, permisos, datos de auditoría y flujos OIDC; unificar componentes y patrones compartidos para escritorio y móvil. Incluir accesibilidad, teclado, foco, ES/EN y las incidencias [009, 010 y 020](issues.md). Validar los recorridos LIGHT y SMART con pruebas de navegador y sin ampliar el acceso autónomo. Las puertas técnicas y operativas pendientes siguen en [backlog.md](backlog.md).

Fuente del alcance: [v0.0.14 — Rediseño frontend](next_releases.md#v0014--rediseño-frontend).

## Base Git y commits incluidos

El HEAD y los commits de la rama se comprobaron en este checkout el 19-12-2026. Los SHA de ambas `main` son la **fotografía remota anterior** obtenida ese día en un repositorio temporal; no se consultaron de nuevo después de los dos últimos commits. No se debe inferir de esa fotografía el estado remoto actual ni una promoción.

| Referencia | SHA |
| --- | --- |
| Rama actual `feature/assermetry-ux-v2` (HEAD local) | `d440eb6291bdbcda0c2ed0d07726ec1ea9103ed8` |
| GitHub `main` (fotografía anterior, no revalidada) | `f0005abe3fadd6ffa04c3788fdfd76fa5c1b38a4` |
| GitLab `main` (fotografía anterior, no revalidada) | `ca3e754aa2633d9adec4134d671f90d93729dabb` |
| Base común con ambas `main` (v0.0.13d) | `3992841355ae0732b257597bae82c6f08e83f69a` |
| Punto de partida de la rama UX (`postTFM`) | `31d94dbb9623932a37e3da32a410b07ec13613db` |

**Ocho commits locales desde la base común indicada.** Su presencia actual en las ramas remotas requiere una comparación nueva:

| Commit | Fecha | Contenido verificado |
| --- | --- | --- |
| `31d94db` — doc updated | 13-12 | Actualización de documentación y referencias posterior a v0.0.13d. Base documental de la rama UX. |
| `8026ae9` — nueva version FE | 13-12 | UX 2.0, diseño claro/oscuro con Inter local, navegación, nueva verificación, historial, cuatro pestañas de orden, Workbench, auditoría, validaciones y consenso. News Handler incorpora `text_preview` de 100 caracteres y restringe la comprobación de integridad a BLOCKCHAIN. Artefacto frontend con lista explícita de archivos. Skill, reglas Cloudflare y pruebas. |
| `317f008` — improved GUI | 13-12 | UX 2.1: lectura del texto original, accesibilidad y foco, navegación y retorno de Workbench, estados, evidencias, selección y filtros, historial y publicación. Ampliación de pruebas de regresión frontend. |
| `3e2b689` — IMproved GUI | 14-12 | UX 2.2: jerarquía visual, densidad y alineación de tablas, iconos, filtros, cabeceras, Proceso y Auditoría, adaptación móvil y refinamiento ES/EN. |
| `7da80ae` — gui process updated | 18-12 | Seguimiento de órdenes con fases, cronología, tiempos y eventos compartidos entre banner y Proceso. Contador local, recuperación ante fallos parciales de polling, avisos de error y cierre automático. Pruebas de progreso y navegación. |
| `7232ff1` — preselected domains gui update | 18-12 | Dominios preseleccionados en las validaciones LOCAL, en Workbench y el historial de validador. Presentación de la selección histórica, motivo y autoridad si constan, diferenciación de ausencia de dominios y ausencia de evidencia, sin nuevas consultas. |
| `73f3d0c` — verison reshaped, changed paralelism to validators to 5 and changed generation assertion model to MoE | 19-12 | Ficha v0.0.14, motor y configuración experimental F01-C, benchmark versionado, y límite LIGHT de cinco tareas por worker en los overlays local y productivo. |
| `d440eb6` — two source router concurrent pods | 19-12 | Despliegue base de Source Router con dos réplicas; no incorpora coordinación single-flight ni limita el trabajo interno por réplica. |

La rama `postTFM` contiene `31d94db`; los cinco commits siguientes corresponden al rediseño UX. Los dos últimos amplían el alcance con generación, concurrencia y Source Router. El `main` local (`736cf67`) precede a esta línea de releases y no es una base adecuada para delimitar v0.0.14. El árbol de trabajo añade cambios de API, Kafka, validación, documentación, pruebas y skills aún no incorporados a un SHA candidato.

## Estado del rediseño frontend

- Implementados los flujos de navegación y presentación, la revisión de aserciones, el historial y el detalle con Resumen, Workbench, Proceso y Auditoría, incluidas las vistas de evidencias, validaciones y consenso.
- Seguimiento de órdenes, cierre automático, estados de error y tiempos en pantalla. El seguimiento actual usa los eventos disponibles de la API. El límite de 100 registros, la ausencia de identificador único de evento y el orden no garantizado permanecen como restricciones del contrato.
- Mantenidos los contratos OIDC de `TrustNewsWeb`, rutas públicas `/gui/`, `/backend`, `/auth`, permisos, separación de organizaciones y semántica LIGHT/BLOCKCHAIN. Las [restricciones Cloudflare de UX 2.0](security/cloudflare-ux2-constraints.md) son invariantes del candidato. Se mantiene la comprobación de integridad exclusivamente para órdenes BLOCKCHAIN.
- La [bitácora UX](../working.md) registra 81 pruebas unitarias frontend correctas y comprobaciones de navegador con datos sintéticos al cierre del avance 25. En la revisión local del 19-12 se repitieron 14/14 archivos de pruebas unitarias y se validó la configuración de dos casos E2E; esta validación no ejecuta órdenes. La evidencia visual previa incluye ES/EN, claro/oscuro, teclado, foco y anchuras de 320 y 390 píxeles. Queda aceptación integral con servicios reales y datos históricos, incluidos los flujos de revisión, evidencia, auditoría y administración.

## Optimización de Generate Assertions incorporada al trabajo de v0.0.14

**Motor y configuración F01-C incluidos en el commit local `73f3d0c`; despliegue experimental previo en kind, sin promoción.** El candidato utiliza `openai/gpt-oss-120b` mediante `cerebras/fp16`, sin fallback de proveedor, reasoning `low` y el prompt de producción ampliado con criterios y ejemplos de clasificación. Conserva el máximo de siete aserciones, el JSON Schema, `AssertionsDocumentV2`, las taxonomías y el transporte compartido. La selección de ruta y razonamiento se configura por modelo en `OPENROUTER_MODEL_OPTIONS` y el suplemento de prompt mediante `PROMPT_EXTENSION` en el overlay local. [Configuración kind](../k8s/apis/generate-asertions/overlays/local/patch-classification.yaml). Los cambios posteriores sin commit en este servicio pertenecen a la captura de evaluación y entrega Kafka, no a la incorporación inicial de F01-C.

Evidencia de los experimentos aislados frente a OpenRouter. Los informes `campaign-01/summary.md` y `classification-01/summary.md` existen sólo en este checkout bajo `tests/llm-benchmark/results/generation-option-f/` como artefactos ignorados por Git; un clon limpio requiere recibirlos por separado. El motor y la configuración del benchmark sí están versionados.

| Campaña | Llamadas | Resultado |
| --- | ---: | --- |
| Opción F (`campaign-01`) | 40/40 | F01: 7/7 documentos V2 válidos, 1,70 s de media frente a 37,18 s de GPT-5 Nano, con debilidad inicial en categoría. |
| Clasificación F01 (`classification-01`) | 33/40 | F01-C: 8/8 documentos V2 válidos, media de 1,38 s, categoría 91,96 %, tema 88,84 %, F1 automático 95,83 %. La revisión de la discrepancia «3»/«tres» recupera los 33 hechos GOLD para F01-C. F01-D tiene mayor precisión de tema, con más razonamiento, coste y latencia. |

El benchmark reutiliza el prompt y esquema de producción, guarda versiones de los prompts por configuración, limita las llamadas incluyendo reparaciones y reintentos, recupera respuestas persistidas y regenera informes sin inferencias. El conjunto de casos es exploratorio y requiere un corpus más amplio y revisión de etiquetas GOLD y equivalencias semánticas. [Motor](../tests/llm-benchmark/generation_option_f.py) y [matriz F01](../tests/llm-benchmark/config/option_f_classification.json).

**Evidencia efectiva en kind, 19-12:** se desplegó exclusivamente Generate Assertions con la imagen local `generate-asertions:kind-f01c-20261219` y se verificó la coincidencia del hash de prompt y esquema con F01-C. La configuración administrativa efectiva se observa en las órdenes `bd030342-5f86-4b31-9fcd-cd21d2182cbb` y `68ba2aa9-04c9-469c-823a-f742551aa6ce` con GPT-OSS-120B y versión de configuración 32. Sus generaciones duraron 1,995 s y 1,892 s respectivamente. La tercera orden, `9f2c8c6e-c338-479b-9a1a-7a2d1fe56f46`, se publicó con aserciones ya suministradas y carece de traza de generación LLM atribuible. Se verificaron 36 pruebas locales del transporte, generador y benchmark antes del despliegue. Esta evidencia acredita el entorno kind, no una promoción ni una aceptación de Hetzner.

## Cambios locales posteriores al HEAD

El árbol de trabajo incluye un candidato **sin commit ni despliegue** para `evaluation-context-v1`: niveles `OFF`, `SUMMARY` y `FULL` fijados por orden, proyección de trazas para Kafka y persistencia, artefactos privados con hash, límite de aplicación de 3,5 MiB antes del envío y una respuesta compacta de error cuando el mensaje funcional lo supera. Añade diarios SQLite de entrega y recepción y cambios en LIGHT y BLOCKCHAIN. `EVALUATION_CAPTURE_PIPELINE` y `EVALUATION_CAPTURE_COLD` ya no aparecen en el código/configuración actual; la captura pasa a ser una decisión por orden. Las credenciales y permisos OAuth, la equivalencia funcional entre niveles y la recuperación tras reinicios todavía requieren aceptación de integración.

En la revisión local del 19-12 pasaron 71 pruebas focalizadas de política, documento y orquestación, además de 14/14 archivos unitarios de frontend; la [bitácora](../working.md) registra una batería más amplia de 200 pruebas API/evaluación correctas. `git diff --check` pasó. Dos pruebas HTTP de Source Router quedaron sin resultado en el sandbox y una prueba HTTP del visor no pudo abrir un socket. Estas pruebas no acreditan broker, MongoDB, Keycloak, Cloudflare ni servicios desplegados.

`FULL` exige `EVALUATION_ARTIFACT_ROOT` privado, persistente y accesible por todos los escritores y lectores de los artefactos. No hay variable ni volumen compartido para ese fin en los manifiestos K8s actuales; News Handler rechaza el alta `FULL` cuando no encuentra el almacenamiento. El endpoint de exportación hidrata validaciones, pero el visor todavía espera `generation_evaluation_trace` y no se ha demostrado una recuperación completa de la traza de generación desde el manifiesto nuevo. No declarar `FULL` operativo hasta cerrar ambos puntos.

## Puntos pendientes de v0.0.14

### P0 — Evitar pérdida de validaciones y bloqueos

- [ ] **Tamaño de mensajes Kafka.** En `68ba2aa9-04c9-469c-823a-f742551aa6ce`, aserción 4, worker 3 (LOCAL), el LLM respondió y la publicación falló con `MessageSizeTooLargeError`: 4.379.445 bytes frente al límite de 4.194.304. El árbol local ya proyecta trazas y mide el mensaje serializado antes del envío, con margen bajo 4 MiB y respuesta terminal compacta para el exceso funcional. Falta integrar y probar productores, broker, topics y consumidores efectivos, entrega/replay tras fallo, respuesta tardía y ausencia de duplicados o votos artificiales en LIGHT y BLOCKCHAIN.
- [ ] **Validación bloqueada con HTTP 200.** En `9f2c8c6e-c338-479b-9a1a-7a2d1fe56f46`, aserción 3, worker 2 (EXT_OFFICIAL_FIRST), la búsqueda tardó 1,48 s y el proveedor LLM devolvió HTTP 200 tras unos 7,48 s. No se registró una respuesta de validación. A los 300 s el consumidor abandonó su grupo Kafka. El proceso tenía escaso consumo de CPU y una conexión HTTPS establecida. Determinar si el bloqueo corresponde a la lectura completa de la respuesta, al procesamiento local o a la publicación. Incorporar un plazo absoluto por validación, incluyendo reintentos y esperas, y garantizar una salida terminal trazable ante fallos. El HTTP 200 por sí solo no acredita una respuesta completa del modelo.
- [ ] **Límite de trazas de evaluación.** En la observación histórica de `bd030342-5f86-4b31-9fcd-cd21d2182cbb`, el antiguo `EVALUATION_CAPTURE_PIPELINE=true` añadió 1.076 fragmentos y 1,64 MB de `evaluation_chunks` a una sola evidencia. El candidato local separa campos de evaluación de evidencias citables y genera manifiestos `NOT_CAPTURED`, `TRUNCATED` o `COMPLETE`; faltan almacenamiento compartido y prueba de recuperación/retención de artefactos `FULL`, incluida la generación. Completar medición de búsqueda, LLM hasta lectura completa, análisis local, serialización, envío Kafka y recepción por News Handler.
- [ ] **Nivel de trazas coherente en toda la cadena.** Los modelos y la propagación `OFF`/`SUMMARY`/`FULL` están implementados localmente para Gateway, News Handler, Kafka, validadores, Source Router y Evidence Search, con `OFF` predeterminado; no están integrados ni desplegados como candidato único. Probar equivalencia de veredicto, evidencias recuperadas/usadas, citas, dominios, errores, tiempos, permisos y aislamiento para LIGHT y BLOCKCHAIN, GUI y OAuth. Las campañas y el visor deben exigir el nivel suficiente antes de publicar y distinguir traza ausente de truncada, sin reconstruir datos no capturados. Cerrar la exportación de generación y la política de artefactos antes de aceptar `FULL`.
- [ ] **Cierre y recuperación de validaciones individuales.** Los diarios locales y una guarda contra un duplicado BLOCKCHAIN son avances sin aceptación end-to-end. Probar mensaje excesivo, bloqueo del proveedor, timeout, respuesta tardía, fallo de dependencia, reinicio y reintento sin perder el cómputo ni generar votos artificiales. Definir y verificar un plazo absoluto individual, además del cierre por plazo de orden y la auditoría de respuestas ausentes.


### P1 — Reducir duración de las validaciones

- [ ] **Source Router.** En `bd030342-5f86-4b31-9fcd-cd21d2182cbb` (aserción 6) y `68ba2aa9-04c9-469c-823a-f742551aa6ce` (aserción 5), worker 3 (LOCAL), se confirmó `ReadTimeout` de 180 s al resolver fuentes, con tiempos totales de validación de 200,7 s y 196,0 s. Acotar el presupuesto completo de descubrimiento y clasificación, sus reintentos y cancelación, y evaluar reutilización de rutas y degradación controlada. Corregir la identificación de timeout y su indicador de reintento para conservar el significado del error `SOURCE_ROUTER_FAILED`.
- [ ] **Concurrencia LIGHT y Source Router.** `73f3d0c` configuró `LIGHT_VALIDATION_MAX_IN_FLIGHT=5` en los tres workers de Kind y producción; `d440eb6` configuró dos réplicas de Source Router. No hay evidencia de carga real para esta combinación. La sexta aserción del worker 2 en `bd030342…` tardó 59,6 s desde la solicitud, de los que unos 49 s fueron cola y 10 s ejecución. Resolver primero los P0 y luego medir recursos, cuotas, estabilidad, latencia, caché y consumo de proveedores, además de `max_poll_interval_ms` de Kafka y recálculos concurrentes de rutas.
- [ ] **Completar instrumentación por fase.** Separar cola, Source Router, Evidence Search, LLM, validación de citas, serialización, envío Kafka y recepción. En las validaciones secuenciales observadas, Evidence Search tardó habitualmente 0,7–3,4 s, la respuesta HTTP del LLM unos 3,2 s y desde HTTP 200 hasta publicación se observaron hasta 8,76 s. Priorizar las fases por datos, sin atribuir los tiempos posteriores únicamente al LLM.

### P2 — Calidad del modelo y aceptación completa

- [ ] Ampliar el corpus y las repeticiones de F01-C con GOLD adjudicado para tema, categoría, tipo de evidencia, jurisdicción, cifras, negaciones, ausencia de atribuciones inventadas y utilidad de búsquedas. Corregir equivalencias conocidas del evaluador sin afectar a los evaluadores E2E existentes. Verificar que se conserva la ventaja de latencia y coste.
- [ ] Optimizar el modelo de validación `qwen/qwen3-30b-a3b-instruct-2507` mediante una comparación controlada con datos de calidad y coste, una vez acotadas las fases anteriores. Mantener el contrato de validación y la verificación documental de citas.
- [ ] Completar la aceptación GUI de ISSUE-009, ISSUE-010 e ISSUE-020 con revisión y confirmación de aserciones, evidencia visible por afirmación, informe reutilizable, accesibilidad y ES/EN, teclado, móvil físico, lector de pantalla y flujos OIDC/roles. Probar LIGHT y SMART, estados parciales y errores, cierre automático, respuestas tardías, integridad BLOCKCHAIN cuando corresponda y restricciones Cloudflare con el candidato exacto.

### Evidencia de las tres órdenes en kind

Observación de solo lectura el 19-12-2026 a las 11:07:06 UTC. Los tiempos pendientes son los observados a esa hora.

| Orden | Aserciones | Respuestas | Estado | Tiempo transcurrido o cierre |
| --- | ---: | ---: | --- | ---: |
| `9f2c8c6e-c338-479b-9a1a-7a2d1fe56f46` | 3 | 8/9 | `VALIDATION_PENDING` | 702,5 s, una respuesta ausente de worker 2 |
| `bd030342-5f86-4b31-9fcd-cd21d2182cbb` | 6 | 18/18 | `VALIDATED_WITH_ERRORS` | 204,1 s, un timeout de Source Router |
| `68ba2aa9-04c9-469c-823a-f742551aa6ce` | 5 | 14/15 | `VALIDATION_PENDING` | 1.223,7 s, una respuesta ausente por tamaño Kafka y un timeout de Source Router |

Los 30 minutos de plazo de orden estaban configurados en las tres. El análisis no realizó nuevas inferencias, reinicios ni modificaciones de esas órdenes. No se declara su estado posterior sin una nueva comprobación.

## Criterios de cierre de v0.0.14

- [ ] Cerrar los P0 anteriores y demostrar que toda validación asignada conserva un resultado terminal o una ausencia explícitamente auditada al alcanzar su plazo, sin pérdidas silenciosas ni duplicados.
- [ ] Obtener evidencia de tiempos por fase y de la mejora de latencia end-to-end con el candidato incluido en un único SHA, preservando la calidad y los contratos existentes.
- [ ] Completar la revisión frontend de escritorio/móvil y las regresiones de API, seguridad, permisos, cuota y modos aplicables. Verificar el artefacto servido bajo `/gui/` y las cuatro reglas BLOCK de Cloudflare.
- [ ] Incorporar al candidato los cambios locales aprobados que hoy no tienen commit. Cotejar el contenido y las imágenes efectivas de kind y, con autorización, repetir preflight, despliegue y aceptación en Hetzner/K3s.
- [ ] Documentar evidencias y decidir GO/NO-GO del candidato. Los compromisos de beta, retirada de mTLS y otras puertas del [backlog](backlog.md) siguen su planificación propia.

La actualización de esta ficha registra el trabajo y sus pendientes. La release v0.0.14 sigue abierta.
