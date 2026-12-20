# v0.0.14 — Rediseño frontend y fiabilidad de la validación

**Estado al 20-12-2026: v0.0.14 en desarrollo, rama `feature/assermetry-ux-v2`, HEAD `f73314d`.** Diez commits adicionales respecto a `postTFM`, sin commits de esa base pendientes de incorporar. GUI, F01-C experimental, concurrencia LIGHT, captura de evaluación por orden, entrega Kafka persistente, descarte parcial de aserciones y fix de Source Router están versionados. El propietario confirma pruebas E2E correctas; falta identificar su entorno, órdenes y cobertura para atribuirlas a los criterios de aceptación. Pendiente la promoción.

**Decisión de alcance actualizada:** las seis primeras observaciones de la auditoría técnica del 20-12 se conservan como referencia, pero la aceptación ampliada de Kafka y la retención pasan a mejoras no obligatorias y se descarta implementar un plazo individual por validador en v0.0.14. Sólo bloquean la release los criterios prod que permanecen indicados abajo. Los pendientes exclusivos de desa, evaluación y experimentación tienen su propio cierre y pueden continuar tras la promoción. Se mantienen los límites de acceso de [v0.0.13d](releases.md#v0013d--integraciones-oauth-y-cuotas-idempotentes) y las puertas de [backlog.md](backlog.md) para sus hitos respectivos.

La ficha sustituye a la fotografía de v0.0.13c, conservada en [releases/v0.0.13c.md](releases/v0.0.13c.md). La planificación posterior permanece en [next_releases.md](next_releases.md).

## Alcance planificado del rediseño frontend

Rediseñar de forma transversal la GUI existente: navegación, jerarquía visual, formularios, estados de orden, revisión de aserciones, evidencias y resultados. Conservar acciones, rutas, permisos, datos de auditoría y flujos OIDC; unificar componentes y patrones compartidos para escritorio y móvil. Incluir accesibilidad, teclado, foco, ES/EN y las incidencias [009, 010 y 020](issues.md). Validar los recorridos LIGHT y SMART con pruebas de navegador y sin ampliar el acceso autónomo. Las puertas técnicas y operativas pendientes siguen en [backlog.md](backlog.md).

Fuente del alcance: [v0.0.14 — Rediseño frontend](next_releases.md#v0014--rediseño-frontend).

## Base Git y commits incluidos

Referencias Git comprobadas en el checkout el 20-12. El seguimiento local `origin/feature/assermetry-ux-v2` coincide con HEAD; no se ha consultado de nuevo el remoto en esta revisión. Ambas `main` conservan la fotografía del 19-12, sin nueva consulta remota.

| Referencia | SHA |
| --- | --- |
| Rama actual `feature/assermetry-ux-v2` (HEAD local) | `f73314d34ce01bda86dfc03edf56c6a2798b67dd` |
| Seguimiento local `origin/feature/assermetry-ux-v2` | `f73314d34ce01bda86dfc03edf56c6a2798b67dd` |
| GitHub `main` (fotografía anterior, no revalidada) | `f0005abe3fadd6ffa04c3788fdfd76fa5c1b38a4` |
| GitLab `main` (fotografía anterior, no revalidada) | `ca3e754aa2633d9adec4134d671f90d93729dabb` |
| Base común con ambas `main` (v0.0.13d) | `3992841355ae0732b257597bae82c6f08e83f69a` |
| Punto de partida de la rama UX (`postTFM`) | `31d94dbb9623932a37e3da32a410b07ec13613db` |

**Once commits desde la base común indicada, diez desde `postTFM`.**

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
| `82ef4ff` — evaluation policies, durable Kafka delivery and replay | 20-12 | Captura por orden, proyección y artefactos privados, publicación acotada, diarios SQLite, PVC de runtime, diagnósticos LIGHT/BLOCKCHAIN, pruebas y skills. PVC de evaluación y overlays kind. Restablece Source Router a una réplica. |
| `06c66a4` — exception recovery algorithm | 20-12 | Reintentos Kafka acotados, respuesta terminal persistente, validación y descarte individual de aserciones, propagación del fallo de generación, métricas funcionales y cierre de orden con errores; incluye pruebas y diseños. No contiene el fix de Source Router de esta ficha. |
| `f73314d` — source router error control | 20-12 | Plazo total de Router, presupuesto de clasificación, diagnóstico tipado, propagación al validador, manifiestos y pruebas. Su aceptación operativa depende de la cobertura E2E identificada. |

El árbol estaba limpio al iniciar la revisión. El perfil actual de Source Router es de una réplica, que sustituye las dos de `d440eb6`.

## Alcance efectivo por entorno

Hetzner/K3s es preproducción y usa los overlays denominados `prod`. En esta ficha **prod** identifica el perfil del producto destinado a despliegue y **desa** el trabajo local, benchmarks y herramientas de evaluación. La configuración versionada requiere verificación efectiva en el entorno de destino.

| Funcionalidad | Prod | Desa |
| --- | --- | --- |
| GUI UX 2.x y contratos API | Incluidos | Incluidos |
| Generate Assertions | GPT-5 Nano; cambios comunes de transporte y modelos | F01-C GPT-OSS-120B y prompt extendido en kind; benchmark aislado |
| Validadores LIGHT | Cinco tareas concurrentes por worker, tres workers | Misma capacidad |
| Source Router | Una réplica | Una réplica |
| Kafka persistente | Código común y PVC privados de runtime de 2 GiB en manifiestos base | Mismo mecanismo |
| Evaluación | Sólo nivel OFF; caché WARM. SUMMARY, FULL y COLD deben rechazarse en este perfil | OFF/SUMMARY/FULL y COLD sólo en campañas autorizadas |
| Artefactos FULL | Sin montaje en overlays prod | PVC compartido RWO de 5 GiB y patches locales de News Handler, Evidence Search, Source Router y tres validadores; falta acreditar todos los escritores y lectores, incluido Generate Assertions |
| Visor y benchmarks | Herramientas de desarrollo | Exportación, hidratación y campañas |

## Estado del rediseño frontend

- Implementados los flujos de navegación y presentación, la revisión de aserciones, el historial y el detalle con Resumen, Workbench, Proceso y Auditoría, incluidas las vistas de evidencias, validaciones y consenso.
- Seguimiento de órdenes, cierre automático, estados de error y tiempos en pantalla. El seguimiento actual usa los eventos disponibles de la API. El límite de 100 registros, la ausencia de identificador único de evento y el orden no garantizado permanecen como restricciones del contrato.
- Mantenidos los contratos OIDC de `TrustNewsWeb`, rutas públicas `/gui/`, `/backend`, `/auth`, permisos, separación de organizaciones y semántica LIGHT/BLOCKCHAIN. Las [restricciones Cloudflare de UX 2.0](security/cloudflare-ux2-constraints.md) son invariantes del candidato. Se mantiene la comprobación de integridad exclusivamente para órdenes BLOCKCHAIN.
- La evidencia histórica UX incluía 81 pruebas unitarias frontend correctas y comprobaciones de navegador con datos sintéticos al cierre del avance 25. En la revisión local del 19-12 se repitieron 14/14 archivos de pruebas unitarias y se validó la configuración de dos casos E2E; esta validación no ejecuta órdenes. La evidencia visual previa incluye ES/EN, claro/oscuro, teclado, foco y anchuras de 320 y 390 píxeles. La [bitácora actual](../working.md) concentra el estado de v0.0.14. Queda aceptación integral con servicios reales y datos históricos, incluidos los flujos de revisión, evidencia, auditoría y administración.

## Optimización de Generate Assertions incorporada al trabajo de v0.0.14

**Motor y configuración F01-C incluidos en `73f3d0c`; despliegue experimental previo en kind.** El [overlay prod](../k8s/apis/generate-asertions/overlays/prod/kustomization.yaml) mantiene GPT-5 Nano. El candidato experimental F01-C utiliza `openai/gpt-oss-120b` mediante `cerebras/fp16`, sin fallback de proveedor, reasoning `low` y el prompt de producción ampliado con criterios y ejemplos de clasificación. Conserva el máximo de siete aserciones, el JSON Schema, `AssertionsDocumentV2`, las taxonomías y el transporte compartido. La selección de ruta y razonamiento se configura por modelo en `OPENROUTER_MODEL_OPTIONS` y el suplemento de prompt mediante `PROMPT_EXTENSION` en el overlay local. [Configuración kind](../k8s/apis/generate-asertions/overlays/local/patch-classification.yaml). Los cambios posteriores de captura y entrega Kafka se incluyeron en `82ef4ff`.

Evidencia de los experimentos aislados frente a OpenRouter. Los informes `campaign-01/summary.md` y `classification-01/summary.md` existen sólo en este checkout bajo `tests/llm-benchmark/results/generation-option-f/` como artefactos ignorados por Git; un clon limpio requiere recibirlos por separado. El motor y la configuración del benchmark sí están versionados.

| Campaña | Llamadas | Resultado |
| --- | ---: | --- |
| Opción F (`campaign-01`) | 40/40 | F01: 7/7 documentos V2 válidos, 1,70 s de media frente a 37,18 s de GPT-5 Nano, con debilidad inicial en categoría. |
| Clasificación F01 (`classification-01`) | 33/40 | F01-C: 8/8 documentos V2 válidos, media de 1,38 s, categoría 91,96 %, tema 88,84 %, F1 automático 95,83 %. La revisión de la discrepancia «3»/«tres» recupera los 33 hechos GOLD para F01-C. F01-D tiene mayor precisión de tema, con más razonamiento, coste y latencia. |

El benchmark reutiliza el prompt y esquema de producción, guarda versiones de los prompts por configuración, limita las llamadas incluyendo reparaciones y reintentos, recupera respuestas persistidas y regenera informes sin inferencias. El conjunto de casos es exploratorio y requiere un corpus más amplio y revisión de etiquetas GOLD y equivalencias semánticas. [Motor](../tests/llm-benchmark/generation_option_f.py) y [matriz F01](../tests/llm-benchmark/config/option_f_classification.json).

**Evidencia efectiva en kind, 19-12:** se desplegó exclusivamente Generate Assertions con la imagen local `generate-asertions:kind-f01c-20261219` y se verificó la coincidencia del hash de prompt y esquema con F01-C. La configuración administrativa efectiva se observa en las órdenes `bd030342-5f86-4b31-9fcd-cd21d2182cbb` y `68ba2aa9-04c9-469c-823a-f742551aa6ce` con GPT-OSS-120B y versión de configuración 32. Sus generaciones duraron 1,995 s y 1,892 s respectivamente. La tercera orden, `9f2c8c6e-c338-479b-9a1a-7a2d1fe56f46`, se publicó con aserciones ya suministradas y carece de traza de generación LLM atribuible. Se verificaron 36 pruebas locales del transporte, generador y benchmark antes del despliegue. Esta evidencia acredita el entorno kind, no una promoción ni una aceptación de Hetzner.

### Generación parcial de aserciones — corrección local del 20-12

- La orden kind `dab5975e-b9ca-4cb9-b279-17e5acc15c89` quedó bloqueada en `ASSERTIONS_REQUESTED` tras un HTTP 200 del proveedor y una combinación inválida de tema `TAXATION_PUBLIC_FINANCE` con categoría 10 en la tercera aserción. El fallo terminal se registró en el diario Kafka sin respuesta al orquestador.
- Implementada aceptación por candidata, validación canónica, descarte con diagnóstico y renumeración de las aserciones válidas antes de publicar, tanto en generación automática como en revisión previa. Un lote con candidatas válidas continúa sin otra llamada al LLM; si todas fallan, se utiliza la reparación acotada existente y, si no hay resultado, se publica el fallo terminal. El cierre con descartes y todas las validaciones respondidas es `VALIDATED_WITH_ERRORS`. Los diagnósticos compactos son funcionales y se conservan con OFF.
- [Diseño y aceptación](architecture/designs/partial-assertion-generation-design-2026-12-20.md). Verificación local: 94 pruebas API/contrato, 28 de benchmark aislado y 14 archivos de pruebas unitarias frontend correctos. Aceptación con servicios reales pendiente. No se relanzó ni modificó la orden histórica.

## Captura de evaluación y mensajería incorporadas

El commit `82ef4ff` incorpora `evaluation-context-v1`, niveles OFF/SUMMARY/FULL por orden, proyección de trazas para Kafka y persistencia, artefactos privados con hash, límite de aplicación de 3,5 MiB antes del envío y una respuesta terminal compacta cuando el mensaje funcional lo supera. Incluye diarios SQLite de entrega y recepción y cambios en LIGHT y BLOCKCHAIN. El contrato está en [benchmark-viewer-contract.md](tests/benchmark-viewer-contract.md). El identificador de ejecución por sí solo conserva OFF según [el código vigente](../api/common/utils/evaluation_context.py), aunque la descripción histórica de cabeceras directas del visor todavía indica FULL implícito.

FULL exige almacenamiento privado accesible por todos los escritores y lectores. Los [manifiestos locales](../k8s/apis/evaluation-artifacts-pvc.yaml) ya incluyen un PVC de 5 GiB, con afinidad a un nodo kind e imágenes fijadas en los patches de evaluación. Los límites son 8 MiB por artefacto, 32 MiB por validación y 128 MiB por orden, con expiración lógica a 30 días. Disponibilidad, hidratación y borrado físico pendientes de aceptación de desa.

La mensajería duradera es independiente de la captura. El consumidor guarda inbox antes de confirmar offset y el productor guarda outbox antes de publicar. La recuperación, los efectos idempotentes y la saturación de los diarios afectan también a órdenes OFF.

## Valoración técnica de referencia

Auditoría estática aportada por el propietario el 20-12-2026. **7,1/10 global**, arquitectura 7,8, mantenibilidad 6,8, coherencia funcional 7,0, fiabilidad y recuperación 5,5, seguridad 7,5, documentación 7,5, testing 7,0 y UX 8,0. Puntuaciones de la auditoría, sin nueva medición de cobertura ni ejecución de pruebas en esta revisión documental. El objetivo es consolidar los motores comunes y la arquitectura existente.

## Estado de las observaciones de estabilización

Los identificadores corresponden a la auditoría. La clasificación de alcance siguiente prevalece sobre su prioridad original para v0.0.14.

| Orden | Hallazgo | Decisión para v0.0.14 | ¿Bloquea prod? |
| --- | --- | --- | --- |
| 1 | P0-01 Reintentos Kafka indefinidos | Código acotado ya versionado; prueba adicional con broker pasa a mejora | No |
| 2 | P0-02 Recuperación e idempotencia Kafka | Pruebas y recuperación ampliadas pasan a mejora | No |
| 3 | P0-03 Retención y capacidad de almacenamiento | Política de purgado, capacidad y artefactos pasan a mejora | No |
| 4 | P0-04 Deadline individual | Implementación descartada para esta versión; conservar cierre por orden y límites por dependencia | No |
| 5 | P0-05 Contrato FULL | FULL en desa; imponer únicamente OFF/WARM en prod y preservar datos funcionales | Sí, sólo contrato prod |
| 6 | P1-01 Escalado horizontal y diarios SQLite | Verificar topología efectiva; expansión horizontal opcional | Sí, sólo topología desplegada |

### 1. Reintentos Kafka acotados (P0-01)

- [x] **Implementación local, prod y desa.** El motor común `consume_durable()` usa `KAFKA_MAX_RETRIES=3` (tres reintentos adicionales al intento inicial; `0` desactiva reintentos), espera exponencial de 2, 4 y 8 segundos con techo de 30 segundos, y clasificación de errores permanentes. La migración del inbox conserva registros existentes. El contador de fallos persiste en SQLite; al agotarse el presupuesto se conserva el mensaje original, estado terminal, tipo de error y fecha, y se libera la plaza. Generate Assertions reutiliza el resultado ya persistido ante fallos de publicación, también cuando el resultado es un error de generación.
- [ ] **Mejora no obligatoria, prod y desa.** La batería focalizada local de 124 pruebas correctas acredita agotamiento, error permanente, éxito tras fallo transitorio, continuación del siguiente mensaje, recuperación del presupuesto tras reinicio y migración del diario. Se comprobaron los diez overlays de Generate Assertions, News Handler y los tres validadores (local y prod) con `kubectl kustomize`; todos incorporan `KAFKA_MAX_RETRIES=3`. Falta comprobar el comportamiento con broker y servicios desplegados. El resultado terminal del inbox es operativo; la recuperación de mensajes del outbox y los efectos idempotentes se tratan en el punto 2. [Contrato de reintentos](architecture/kafka-messaging-and-use-cases.md#reintentos-del-consumidor-duradero).

### 2. Recuperación e idempotencia Kafka (P0-02)

- [ ] **Mejora no obligatoria, prod y desa.** Probar productores, broker, topics y consumidores efectivos, reinicio tras guardar inbox y confirmar offset, caída tras publicar y antes de confirmar outbox, rebalanceos, pérdida/inaccesibilidad de PVC y replay. Definir recuperación ante pérdida de almacenamiento. Verificar efectos en MongoDB, cuotas, IPFS y blockchain en los modos aplicables.
- [ ] Integrar la resolución del incidente de tamaño de mensaje de `68ba2aa9-04c9-469c-823a-f742551aa6ce`, aserción 4, worker 3 (LOCAL). El LLM respondió pero Kafka rechazó 4.379.445 bytes frente a 4.194.304. El límite de 3,5 MiB y error compacto están implementados. Falta acreditar entrega terminal, replay, duplicados y respuestas tardías sin dobles cargos, cambios de voto ni pérdida silenciosa.

### 3. Retención y límites de almacenamiento (P0-03)

- [ ] **Mejora no obligatoria, prod y desa.** [DeliveryJournal](../api/common/utils/kafka_delivery.py) conserva inbox, outbox y resultados sin purgado. Establecer retención segura compatible con replay e idempotencia, presupuesto de disco, métricas/alertas y comportamiento ante PVC lleno. Comprobar mecanismos operativos existentes antes de añadir otros.
- [ ] **Desa, no bloqueante para prod.** [evaluation_artifacts.py](../api/common/utils/evaluation_artifacts.py) impide leer artefactos expirados pero no elimina los archivos. Completar borrado e índices, límites globales, ocupación y recuperación. El antiguo modo de captura añadió 1.076 fragmentos y 1,64 MB a una evidencia de `bd030342-5f86-4b31-9fcd-cd21d2182cbb`; la proyección actual ya separa esos datos de las evidencias citables.

### 4. Deadline individual de validación (P0-04) — implementación descartada

**Decisión del propietario:** no implementar un plazo absoluto individual por validador en v0.0.14; este punto no bloquea prod ni desa. La razón indicada es un timeout de 180 s para todas las validaciones. La inspección del checkout no confirma un límite global de 180 s: Source Router tiene ahora cliente de 135 s, Evidence Search dispone de un presupuesto de petición de 120 s, el timeout LLM es por operación de transporte y el plazo de orden es de 30 minutos. Por tanto, esta decisión de alcance no constituye una garantía técnica de terminación individual en 180 s.

El incidente de `9f2c8c6e-c338-479b-9a1a-7a2d1fe56f46` (aserción 3, worker 2, sin respuesta observada tras HTTP 200) y los timeouts históricos de Source Router quedan como antecedentes para un análisis posterior, relacionado con ISSUE-025 y ISSUE-027 del [backlog](backlog.md). Se mantienen los contratos actuales de error real por validación, cierre agregado de la orden y auditoría de respuestas tardías.

**Incidente adicional en kind, 20-12:** la orden LIGHT `fb1c4e2c-4d49-484b-a533-d39932db0109` cerró a las 18:00:04 UTC como `VALIDATED_WITH_ERRORS`, con 18/18 respuestas: 17 `COMPLETED` y una `ERROR`. En la aserción 1, worker 3 (LOCAL), Source Router completó dos búsquedas Exa para la ruta `HEALTH_PUBLIC_HEALTH|RESEARCH_PUBLICATION|COUNTRY:US`, pero no registró fin de clasificación ni respuesta. El cliente agotó `SOURCE_ROUTER_TIMEOUT_SECONDS=180` y publicó `SOURCE_ROUTER_FAILED: The read operation timed out`; la ruta no estaba persistida a las 18:07 UTC. El pod no se reinició. La espera queda acotada a la clasificación, sin evidencia para atribuirla con certeza a una operación concreta de OpenRouter. `LLM_TIMEOUT=60` limita operaciones de transporte, no la resolución completa. La excepción `SourceRouterRequestError` envuelve el timeout y provoca `retryable=false` en el error de validación.

**Corrección versionada en `f73314d`, aceptación por delimitar (prod y desa; independiente del deadline individual descartado):** Router limita la resolución completa a `SOURCE_ROUTER_REQUEST_BUDGET_SECONDS=120` y la clasificación a `SOURCE_ROUTER_CLASSIFICATION_BUDGET_SECONDS=90`; el cliente espera 135 s. El clasificador conserva candidatos ya validados cuando vence su presupuesto y reintenta una vez un timeout de transporte dentro del mismo plazo. Se reutilizan perfiles previos compatibles y la respuesta se marca degradada; no se aceptan dominios sin clasificación y elegibilidad. Si no quedan fuentes seguras por fallo técnico, sólo esa validación termina en `ERROR`, distinguiendo `CLASSIFICATION_FAILED`/`CLASSIFICATION_TIMEOUT` de `NO_ELIGIBLE_SOURCES` y `NO_DISCOVERY_CANDIDATES`. El timeout envuelto se identifica como reintentable, las respuestas mal formadas se atribuyen a Router y se registran tiempo y resultado por intento sin prompts ni respuestas. El límite global devuelve HTTP 504 tipado si se agota antes de obtener una ruta. Verificación local: 95 pruebas focalizadas correctas; dos pruebas HTTP preexistentes bloqueadas por el sandbox quedaron excluidas. La confirmación E2E del propietario requiere órdenes, entorno y escenarios para determinar qué aceptación integrada cierra. No se relanzó ni alteró la orden histórica en este análisis.

### 5. Contrato FULL y equivalencia funcional (P0-05)

- [ ] **Desa, prioritario y no bloqueante para prod.** Completar exportación e hidratación de generación. News Handler persiste `generation_evaluation_capture`, pero la exportación sólo hidrata validaciones y el visor espera `generation_evaluation_trace`. Completar almacenamiento compartido, recuperación verificable de manifiestos y pruebas del visor, campañas y retención FULL. Distinguir NOT_CAPTURED, TRUNCATED y COMPLETE.
- [x] **Implementación local, prod.** El perfil `EVALUATION_POLICY_PROFILE=prod` del ConfigMap `s03-runtime` impone OFF/WARM en el motor común de autorización de órdenes y lectura de cabeceras internas; rechaza SUMMARY, FULL y COLD con HTTP 403, también para administradores e integraciones autorizadas en desa. El preflight de CI comprueba el perfil renderizado, sus consumidores y el comportamiento del motor; después del despliegue comprueba el ConfigMap aplicado. La configuración de desa conserva los modos autorizados.
- [ ] **Aceptación prod, bloqueante.** Ejecutar el preflight y verificar el mismo SHA en el candidato desplegado: rechazo efectivo de SUMMARY/FULL/COLD y conservación con OFF de aserciones, veredictos, evidencias, citas, dominios, errores y métricas funcionales, además de permisos y aislamiento. La evaluación SUMMARY/FULL y la caché COLD se prueban sólo en desa; FULL sin almacenamiento se rechaza de forma controlada allí.

| Contrato de regresión | OFF (prod y desa) | SUMMARY (sólo desa) | FULL (sólo desa) |
| --- | --- | --- | --- |
| Aserciones, veredicto, evidencias recuperadas/usadas, citas, dominios y métricas funcionales | Sí | Sí | Sí |
| Resumen de evaluación | No | Sí | Sí |
| Trazas detalladas | No | No | Sí, mediante artefactos |

### 6. Topología de ejecución y SQLite (P1-01)

- [x] **Implementación local, perfil prod.** Un comprobador común renderiza los overlays de los consumidores con diario SQLite y exige una réplica, `Recreate`, un PVC privado por consumidor, montaje escribible y capacidad solicitada. El preflight de CI lo ejecuta y guarda la identidad de los PVC existentes. Tras el rollout, CI verifica Deployments, pods listos, PVC `Bound`, capacidad y conservación del mismo PVC y volumen; News Chain entra sólo con `BLOCKCHAIN_ENABLED=ON`. Se eliminó la clave `strategy` duplicada en [news-chain](../k8s/apis/news-chain/deployment.yaml).
- [ ] **Aceptación prod.** Ejecutar el preflight y el despliegue del candidato para acreditar la topología efectiva y la continuidad del PVC durante su actualización. No se ha ejecutado un reinicio forzado ni una prueba de replay con broker real; esta última es mejora no obligatoria. Capacidad actual de cinco validaciones LIGHT por worker y Source Router con una réplica.
- [ ] **Opcional, evolución de capacidad.** Diseñar coordinación y recuperación con múltiples réplicas del mismo consumidor antes de habilitarlas. Un PVC compartido no garantiza coordinación entre procesos. El escalado puede quedar para una versión posterior mientras se valide la topología vigente.

## Mejoras opcionales

Las restantes observaciones de la auditoría también son opcionales. Los puntos 1–3 son mejoras no obligatorias y la implementación del punto 4 se descarta para esta versión; los contratos prod aún activos tienen sus propios criterios de aceptación.

| ID auditoría | Trabajo opcional | Entorno |
| --- | --- | --- |
| P1-02 | Coordinación single-flight de Source Router y caché si se confirman recálculos concurrentes | Ambos, especialmente al escalar |
| P1-03 | Portabilidad de overlays experimentales, retirar imágenes y nombres de nodo fijados | Desa |
| P1-04 | Modularización progresiva de GUI, News Handler y validadores, reutilizando motores comunes | Ambos |
| P1-05 | Actualizar documentación respecto a Git | Esta ficha actualizada; revisión restante opcional |
| P1-06 | Ampliar campañas de resiliencia Kafka más allá de las mejoras de los puntos 1–3 | Ambos |
| P1-07 | Ampliar aislamiento y autorización de exportación FULL | Desa; permisos prod en prioridad 5 |
| P1-08 | Campañas extensivas de carga, p95/p99, memoria, CPU, cuotas externas y caché | Ambos |
| P2-01 | Consolidar constantes, excepciones y configuración comunes | Ambos |
| P2-02 | Unificar componentes GUI de estados, errores, carga, evidencias y tipos de validador | Ambos |
| P2-03 | Ampliar correlación y observabilidad por fases | Ambos |
| P2-04 | Ampliar corpus GOLD, equivalencias semánticas y reproducibilidad F01-C; evaluar modelo de validación `qwen/qwen3-30b-a3b-instruct-2507` | Desa |
| P2-05 | Revisar enlaces, nomenclatura, diagramas, contratos y configuración efectiva | Ambos |

La optimización de latencia se conserva como mejora guiada por medidas. En kind se observaron unos 49 s de cola y 10 s de ejecución para la sexta aserción de worker 2; Evidence Search habitualmente tardó 0,7–3,4 s, HTTP del LLM unos 3,2 s y desde HTTP 200 hasta publicación hasta 8,76 s. Los fallos de plazo y pérdida de resultados permanecen registrados para análisis posterior; mejorar tiempos dentro de los contratos aceptados es opcional.

## Pruebas y evidencia disponible

La [bitácora actual](../working.md) distingue verificaciones locales, observación en kind y aceptación pendiente. La revisión previa registró 200 pruebas API/evaluación correctas, 71 focalizadas de política/documento/orquestación y 14/14 archivos unitarios de frontend; son ejecuciones históricas que pueden solaparse. Dos pruebas HTTP de Source Router y una del visor quedaron bloqueadas en el sandbox. La configuración E2E de dos casos se validó sin publicar órdenes.

El propietario ha confirmado en esta conversación «pruebas E2E OK». Se registra como aceptación comunicada, sin atribuirla aún a kind, Hetzner/K3s, resiliencia, GUI completa o el SHA servido porque no se aportaron identificadores de órdenes/campaña ni manifiesto de ejecución. Esto no bloquea la valoración de trabajo puramente desa.

| Tipo | Objetivo | Entorno de aceptación |
| --- | --- | --- |
| Unitarias | Modelos, contratos, errores, proyección, diario y GUI | Desa |
| Integración/resiliencia | Kafka, MongoDB, persistencia, fallos, recuperación y efectos idempotentes | Mejora no obligatoria en kind y candidato prod |
| Benchmark aislado | Calidad, coste y latencia de Generate Assertions | Desa; sólo generador |
| Evaluación FULL/visor | Trazas, hidratación, almacenamiento y calidad factual | Desa |
| E2E funcional y seguridad | GUI/OIDC, permisos, OAuth aplicable, cuotas, LIGHT/BLOCKCHAIN cuando habilitado y borde | Perfil prod con servicios reales y autorización |
| Carga | Saturación, concurrencia y latencias | Según perfil; aceptación básica de capacidad prod, ampliación opcional |

### Evidencia de las tres órdenes en kind

Observación de solo lectura el 19-12-2026 a las 11:07:06 UTC. Los tiempos pendientes son los observados a esa hora.

| Orden | Aserciones | Respuestas | Estado | Tiempo transcurrido o cierre |
| --- | ---: | ---: | --- | ---: |
| `9f2c8c6e-c338-479b-9a1a-7a2d1fe56f46` | 3 | 8/9 | `VALIDATION_PENDING` | 702,5 s, una respuesta ausente de worker 2 |
| `bd030342-5f86-4b31-9fcd-cd21d2182cbb` | 6 | 18/18 | `VALIDATED_WITH_ERRORS` | 204,1 s, un timeout de Source Router |
| `68ba2aa9-04c9-469c-823a-f742551aa6ce` | 5 | 14/15 | `VALIDATION_PENDING` | 1.223,7 s, una respuesta ausente por tamaño Kafka y un timeout de Source Router |

Los 30 minutos de plazo de orden estaban configurados en las tres. El análisis no realizó nuevas inferencias, reinicios ni modificaciones de esas órdenes. No se declara su estado posterior sin una nueva comprobación.

## Criterios de cierre de v0.0.14

### Promoción del producto (prod)

- [ ] Aceptar los contratos prod vigentes: evaluación exclusivamente OFF/WARM, datos funcionales conservados, errores conocidos propagados conforme al contrato actual y cierre agregado de órdenes. Confirmar recursos y topología desplegada; no se exige un nuevo plazo individual de 180 s ni las mejoras Kafka y de retención de los puntos 1–3.
- [ ] Aceptar GUI con servicios y órdenes reales, revisión y confirmación de aserciones, evidencias e informe, historial, Proceso y Auditoría, errores, cierre automático, ES/EN, accesibilidad y escritorio/móvil. Verificar regresiones de contratos activos, OIDC, permisos, aislamiento, cuota, LIGHT/SMART y BLOCKCHAIN cuando corresponda, artefacto bajo `/gui/` y las cuatro reglas BLOCK de Cloudflare. ISSUE-009, ISSUE-010 e ISSUE-020 permanecen abiertos según [issues.md](issues.md); las ampliaciones de calidad pueden continuar si la funcionalidad productiva está aceptada.
- [ ] Identificar SHA candidato, cotejar manifiestos e imágenes efectivas de kind y, con autorización, repetir preflight, despliegue y aceptación en Hetzner/K3s con overlays prod. Registrar GO/NO-GO y evidencias del mismo candidato.
- [ ] Mantener límites de acceso vigentes. Los compromisos de beta, retirada de mTLS y puertas de acceso autónomo del [backlog](backlog.md) corresponden a su propio hito.

### Cierre de desarrollo (desa)

- [ ] Aceptar recuperación completa de FULL, generación y validación, almacenamiento compartido y retención física.
- [ ] Completar experimentos F01-C, mejoras de modelos, visor, campañas ampliadas y escalado conforme a prioridad y disponibilidad.

El cierre de desa puede continuar tras promover v0.0.14. Los hallazgos exclusivos de desa y las mejoras opcionales carecen de efecto bloqueante sobre el GO prod. Si se propone activar en prod alguna capacidad experimental, deberá aceptarse su funcionamiento y seguridad para ese perfil antes de habilitarla.

La release v0.0.14 sigue abierta, con el código versionado y la aceptación del producto pendiente.
