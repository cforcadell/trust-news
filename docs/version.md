# v0.0.14 — Rediseño frontend y fiabilidad de la validación

**Estado al 19-12-2026: en desarrollo en `feature/assermetry-ux-v2`. Pendiente de cierre y promoción.** El rediseño está versionado y hay mejoras de Generate Assertions implementadas y comprobadas en kind que aún no tienen commit. Las pruebas de navegador y la aceptación del candidato en Hetzner siguen pendientes. Se mantienen los límites de acceso de [v0.0.13d](releases.md#v0013d--integraciones-oauth-y-cuotas-idempotentes) y las puertas de [backlog.md](backlog.md).

La ficha sustituye a la fotografía de v0.0.13c, conservada en [releases/v0.0.13c.md](releases/v0.0.13c.md). La planificación posterior permanece en [next_releases.md](next_releases.md).

## Alcance planificado del rediseño frontend

Rediseñar de forma transversal la GUI existente: navegación, jerarquía visual, formularios, estados de orden, revisión de aserciones, evidencias y resultados. Conservar acciones, rutas, permisos, datos de auditoría y flujos OIDC; unificar componentes y patrones compartidos para escritorio y móvil. Incluir accesibilidad, teclado, foco, ES/EN y las incidencias [009, 010 y 020](issues.md). Validar los recorridos LIGHT y SMART con pruebas de navegador y sin ampliar el acceso autónomo. Las puertas técnicas y operativas pendientes siguen en [backlog.md](backlog.md).

Fuente del alcance: [v0.0.14 — Rediseño frontend](next_releases.md#v0014--rediseño-frontend).

## Base Git y commits incluidos

Comparación del 19-12-2026 con ambas ramas `main` remotas, consultadas en un repositorio temporal. Las referencias de seguimiento locales están desactualizadas.

| Referencia | SHA |
| --- | --- |
| Rama actual `feature/assermetry-ux-v2` (HEAD) | `7232ff1490b132ad8b097d173dc596cf9aad43f4` |
| GitHub `main` | `f0005abe3fadd6ffa04c3788fdfd76fa5c1b38a4` |
| GitLab `main` | `ca3e754aa2633d9adec4134d671f90d93729dabb` |
| Base común con ambas `main` (v0.0.13d) | `3992841355ae0732b257597bae82c6f08e83f69a` |
| Punto de partida de la rama UX (`postTFM`) | `31d94dbb9623932a37e3da32a410b07ec13613db` |

**Seis commits de la rama actual aún ausentes de ambas `main`:**

| Commit | Fecha | Contenido verificado |
| --- | --- | --- |
| `31d94db` — doc updated | 13-12 | Actualización de documentación y referencias posterior a v0.0.13d. Base documental de la rama UX. |
| `8026ae9` — nueva version FE | 13-12 | UX 2.0, diseño claro/oscuro con Inter local, navegación, nueva verificación, historial, cuatro pestañas de orden, Workbench, auditoría, validaciones y consenso. News Handler incorpora `text_preview` de 100 caracteres y restringe la comprobación de integridad a BLOCKCHAIN. Artefacto frontend con lista explícita de archivos. Skill, reglas Cloudflare y pruebas. |
| `317f008` — improved GUI | 13-12 | UX 2.1: lectura del texto original, accesibilidad y foco, navegación y retorno de Workbench, estados, evidencias, selección y filtros, historial y publicación. Ampliación de pruebas de regresión frontend. |
| `3e2b689` — IMproved GUI | 14-12 | UX 2.2: jerarquía visual, densidad y alineación de tablas, iconos, filtros, cabeceras, Proceso y Auditoría, adaptación móvil y refinamiento ES/EN. |
| `7da80ae` — gui process updated | 18-12 | Seguimiento de órdenes con fases, cronología, tiempos y eventos compartidos entre banner y Proceso. Contador local, recuperación ante fallos parciales de polling, avisos de error y cierre automático. Pruebas de progreso y navegación. |
| `7232ff1` — preselected domains gui update | 18-12 | Dominios preseleccionados en las validaciones LOCAL, en Workbench y el historial de validador. Presentación de la selección histórica, motivo y autoridad si constan, diferenciación de ausencia de dominios y ausencia de evidencia, sin nuevas consultas. |

La rama `postTFM` contiene `31d94db`; los cinco commits siguientes corresponden al rediseño UX. Los seis se encuentran fuera de ambas `main` remotas. El `main` local (`736cf67`) precede a esta línea de releases y no es una base adecuada para delimitar v0.0.14.

## Estado del rediseño frontend

- Implementados los flujos de navegación y presentación, la revisión de aserciones, el historial y el detalle con Resumen, Workbench, Proceso y Auditoría, incluidas las vistas de evidencias, validaciones y consenso.
- Seguimiento de órdenes, cierre automático, estados de error y tiempos en pantalla. El seguimiento actual usa los eventos disponibles de la API. El límite de 100 registros, la ausencia de identificador único de evento y el orden no garantizado permanecen como restricciones del contrato.
- Mantenidos los contratos OIDC de `TrustNewsWeb`, rutas públicas `/gui/`, `/backend`, `/auth`, permisos, separación de organizaciones y semántica LIGHT/BLOCKCHAIN. Las [restricciones Cloudflare de UX 2.0](security/cloudflare-ux2-constraints.md) son invariantes del candidato. Se mantiene la comprobación de integridad exclusivamente para órdenes BLOCKCHAIN.
- La [bitácora UX](../working.md) registra 81 pruebas unitarias frontend correctas, validación de la configuración de dos casos E2E y comprobaciones de navegador con datos sintéticos al cierre del avance 25. La evidencia incluye ES/EN, claro/oscuro, teclado, foco y anchuras de 320 y 390 píxeles. Queda aceptación integral con servicios reales y datos históricos, incluidos los flujos de revisión, evidencia, auditoría y administración.

## Optimización de Generate Assertions incorporada al trabajo de v0.0.14

**Implementación local sin commit y desplegada experimentalmente en kind.** El candidato F01-C utiliza `openai/gpt-oss-120b` mediante `cerebras/fp16`, sin fallback de proveedor, reasoning `low` y el prompt de producción ampliado con criterios y ejemplos de clasificación. Conserva el máximo de siete aserciones, el JSON Schema, `AssertionsDocumentV2`, las taxonomías y el transporte compartido. La selección de ruta y razonamiento se configura por modelo en `OPENROUTER_MODEL_OPTIONS` y el suplemento de prompt mediante `PROMPT_EXTENSION` en el overlay local. [Configuración kind](../k8s/apis/generate-asertions/overlays/local/patch-classification.yaml).

Evidencia de los experimentos aislados frente a OpenRouter. Los informes enlazados son artefactos locales del benchmark pendientes de incorporación al repositorio.

| Campaña | Llamadas | Resultado |
| --- | ---: | --- |
| Opción F ([campaign-01](../tests/llm-benchmark/results/generation-option-f/campaign-01/summary.md)) | 40/40 | F01: 7/7 documentos V2 válidos, 1,70 s de media frente a 37,18 s de GPT-5 Nano, con debilidad inicial en categoría. |
| Clasificación F01 ([classification-01](../tests/llm-benchmark/results/generation-option-f/classification-01/summary.md)) | 33/40 | F01-C: 8/8 documentos V2 válidos, media de 1,38 s, categoría 91,96 %, tema 88,84 %, F1 automático 95,83 %. La revisión de la discrepancia «3»/«tres» recupera los 33 hechos GOLD para F01-C. F01-D tiene mayor precisión de tema, con más razonamiento, coste y latencia. |

El benchmark reutiliza el prompt y esquema de producción, guarda versiones de los prompts por configuración, limita las llamadas incluyendo reparaciones y reintentos, recupera respuestas persistidas y regenera informes sin inferencias. El conjunto de casos es exploratorio y requiere un corpus más amplio y revisión de etiquetas GOLD y equivalencias semánticas. [Motor](../tests/llm-benchmark/generation_option_f.py) y [matriz F01](../tests/llm-benchmark/config/option_f_classification.json).

**Evidencia efectiva en kind, 19-12:** se desplegó exclusivamente Generate Assertions con la imagen local `generate-asertions:kind-f01c-20261219` y se verificó la coincidencia del hash de prompt y esquema con F01-C. La configuración administrativa efectiva se observa en las órdenes `bd030342-5f86-4b31-9fcd-cd21d2182cbb` y `68ba2aa9-04c9-469c-823a-f742551aa6ce` con GPT-OSS-120B y versión de configuración 32. Sus generaciones duraron 1,995 s y 1,892 s respectivamente. La tercera orden, `9f2c8c6e-c338-479b-9a1a-7a2d1fe56f46`, se publicó con aserciones ya suministradas y carece de traza de generación LLM atribuible. Se verificaron 36 pruebas locales del transporte, generador y benchmark antes del despliegue. Esta evidencia acredita el entorno kind, no una promoción ni una aceptación de Hetzner.

## Puntos pendientes de v0.0.14

### P0 — Evitar pérdida de validaciones y bloqueos

- [ ] **Tamaño de mensajes Kafka.** En `68ba2aa9-04c9-469c-823a-f742551aa6ce`, aserción 4, worker 3 (LOCAL), el LLM respondió y la publicación falló con `MessageSizeTooLargeError`. El mensaje de 4.379.445 bytes excedió el límite de 4.194.304 bytes. Separar las trazas extensas de evaluación del contrato de transporte o acotar su tamaño sin perder las evidencias citables. Conservar la trazabilidad mediante referencias verificables cuando corresponda. Aplicar una comprobación general del tamaño antes de publicar y garantizar una respuesta de error compacta cuando falle la publicación. Probar los límites de productores, broker y consumidores, recuperación y ausencia de duplicados.
- [ ] **Validación bloqueada con HTTP 200.** En `9f2c8c6e-c338-479b-9a1a-7a2d1fe56f46`, aserción 3, worker 2 (EXT_OFFICIAL_FIRST), la búsqueda tardó 1,48 s y el proveedor LLM devolvió HTTP 200 tras unos 7,48 s. No se registró una respuesta de validación. A los 300 s el consumidor abandonó su grupo Kafka. El proceso tenía escaso consumo de CPU y una conexión HTTPS establecida. Determinar si el bloqueo corresponde a la lectura completa de la respuesta, al procesamiento local o a la publicación. Incorporar un plazo absoluto por validación, incluyendo reintentos y esperas, y garantizar una salida terminal trazable ante fallos. El HTTP 200 por sí solo no acredita una respuesta completa del modelo.
- [ ] **Límite de trazas de evaluación.** `EVALUATION_CAPTURE_PIPELINE=true` incorpora `evaluation_chunks` y `chunks_metadata` al payload. En una validación de `bd030342-5f86-4b31-9fcd-cd21d2182cbb`, una sola evidencia llevaba 1.076 fragmentos y 1,64 MB en `evaluation_chunks`. Revisar la distribución de las trazas, controlar su tamaño y mantener las citas, la auditoría y la evaluación reproducible. Completar medición de búsqueda, LLM hasta lectura completa, análisis y validación local, tamaño, publicación Kafka y recepción por News Handler.
- [ ] **Nivel de trazas coherente en toda la cadena.** Diseñar un parámetro configurable por orden (`OFF`, `SUMMARY`, `FULL`), fijado al iniciarla y propagado de forma consistente por Gateway, News Handler, solicitudes Kafka, validadores, Source Router y Evidence Search hasta las respuestas y la persistencia, incluidos los documentos BLOCKCHAIN cuando corresponda. `OFF` debe conservar íntegros los resultados, estados, errores, citas, evidencias y datos de auditoría que necesitan la GUI y la API para clientes OAuth; solo debe omitir los datos adicionales propios de los visores de evaluación. Estos visores y las campañas que necesiten trazas deben exigir un nivel suficiente antes de iniciar la orden e indicar explícitamente cuando una traza no se capturó, sin reconstruirla ni calificar como completa una evaluación parcial. `SUMMARY` debe conservar diagnósticos acotados sin textos masivos y `FULL` habilitar el detalle de evaluación con límite de tamaño, proyección coherente para Kafka y almacenamiento, y salida de error compacta si se excede el límite. Probar equivalencia funcional y de permisos entre niveles para LIGHT y BLOCKCHAIN, GUI y API OAuth, además de tamaños y continuidad de órdenes.
- [ ] **Cierre y recuperación de validaciones individuales.** Probar de forma controlada los casos de mensaje excesivo, timeout, respuesta tardía, fallos de dependencia y reintentos sin perder el cómputo de validaciones ni generar votos artificiales. Conservar los estados de error y el cierre por plazo de orden. Revisar la política de plazo individual y la recuperación de respuestas ausentes antes de aceptar el candidato.


### P1 — Reducir duración de las validaciones

- [ ] **Source Router.** En `bd030342-5f86-4b31-9fcd-cd21d2182cbb` (aserción 6) y `68ba2aa9-04c9-469c-823a-f742551aa6ce` (aserción 5), worker 3 (LOCAL), se confirmó `ReadTimeout` de 180 s al resolver fuentes, con tiempos totales de validación de 200,7 s y 196,0 s. Acotar el presupuesto completo de descubrimiento y clasificación, sus reintentos y cancelación, y evaluar reutilización de rutas y degradación controlada. Corregir la identificación de timeout y su indicador de reintento para conservar el significado del error `SOURCE_ROUTER_FAILED`.
- [ ] **Concurrencia LIGHT.** Los tres workers tienen configurado `LIGHT_VALIDATION_MAX_IN_FLIGHT=5` tanto en Kind como en producción; falta validar carga real. La sexta aserción del worker 2 en `bd030342…` tardó 59,6 s desde la solicitud, de los que unos 49 s fueron cola y 10 s ejecución. Evaluar incremento de concurrencia de forma configurable después de resolver los bloqueos P0. Medir uso de recursos, cuotas, estabilidad, latencia total y consumo de proveedores. Verificar efectos de `max_poll_interval_ms` de Kafka.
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
