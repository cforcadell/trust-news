# Assermetry UX 2.0 — bitácora de ejecución

Fecha de inicio: 2026-12-13 (Europe/Paris).

## Encargo y límites

Rediseño completo de la GUI Vanilla JS bajo `/gui/`, sin cambios de backend, Cloudflare, Keycloak, Kubernetes ni contratos API. Mantener funciones, modos, permisos, ES/EN y semántica. Sin commit, push ni despliegue. El encargo completo está en el adjunto del turno (SHA-256 `1c7c571186eb26f453b2b675e35e734c60c227153be563fce34c73c0e8dc7032`).

## Baseline

- Rama de partida: `postTFM`; HEAD: `31d94dbb9623932a37e3da32a410b07ec13613db`.
- Árbol limpio al inicio. Rama de trabajo: `feature/assermetry-ux-v2`.
- `working.md` anterior respaldado localmente en `/tmp/assermetry-working-before-ux2-20261213.md` antes de reiniciarlo por petición explícita.
- Instrucciones del usuario: implementaciones generales, coherencia con patrones existentes, sin duplicados ni spaghetti; no commit/push.
- Frontend: `web_classic/app/index.html`, `js/app.js` (4819 líneas), `js/i18n.js` (826), `css/style.css`; Dockerfile y Nginx en `web_classic/`.
- Suite frontend: `tests/frontend/unit/` y `tests/frontend/e2e/`. E2E real puede consumir servicios externos; limitar a pruebas sin coste salvo entorno autorizado.

## Plan y estado

1. [en curso] Inventario de funciones, APIs, seguridad, distribución y pruebas baseline.
2. [pendiente] Design system claro/oscuro y navegación global.
3. [pendiente] Nueva verificación e historial sin pérdida de borradores/capacidades.
4. [pendiente] Detalle de cuatro pestañas, Workbench maestro-detalle, proceso y auditoría.
5. [pendiente] Validadores/administración, i18n, responsive y accesibilidad.
6. [pendiente] Skill de proyecto, documentación Cloudflare, inventarios, pruebas y resultados.

## Evidencia y decisiones

- Los adjuntos inicial y reenviado tienen el mismo SHA-256.
- El menú actual tiene accesos duplicados a Nueva verificación y una entrada separada de buscar orden; el detalle usa pestañas dinámicas.
- La autenticación se ejecuta en `app.js` con Keycloak `/auth`, cliente `TrustNewsWeb`; la pantalla se oculta antes de `app-ready`.
- La API pública del script usa `/backend`. La navegación actual usa fragmentos y `history.pushState`.
- `loadCapabilities()` oculta controles blockchain y la administración está condicionada por `IS_ADMIN`; preservar.

## Pruebas

Pendientes de ejecutar.

## Próximo paso exacto

Completar inventario baseline con lecturas acotadas de `app.js`, `i18n.js`, Dockerfile/Nginx y tests; registrar pruebas baseline. Implementar sobre las funciones existentes, sin cambiar endpoints ni métodos. Actualizar esta bitácora al terminar cada bloque.

## Avance 1 — 2026-12-13

- Rama creada: `feature/assermetry-ux-v2` desde el HEAD indicado; no commit/push.
- Baseline unitario: `node --test tests/frontend/unit/*.test.js` = 8/8 PASS. E2E real no ejecutada (publica órdenes y puede consumir LLM/blockchain).
- Se añadió `css/ux2.css` como capa de tokens y layout claro/oscuro, sin framework ni recursos externos nuevos. Se quitó la referencia a Google Fonts; Inter queda como preferencia tipográfica con fallback local del sistema (pendiente decidir distribución local de la fuente si se exige Inter estricto).
- Navegación HTML: Nueva verificación, Verificaciones, Validadores, Auditoría desplegable (integridad, IPFS, transacciones, bloques, contrato), Administración condicional. Menú móvil y contraíble. Se mantuvieron IDs y handlers de las secciones existentes.
- `showSection('news')` no limpia el borrador al navegar. La acción Limpiar conserva su función explícita.
- Detalle: cuatro pestañas `summary/workbench/process/audit`. La función `activateOrderTab` traduce claves antiguas para enlaces internos. Workbench maestro-detalle inicial con filtro, pestañas Evidencias/Validadores/Consenso, texto original y vista global. Auditoría integra datos técnicos, IPFS para blockchain y eventos; enlace a integridad existente.
- ES/EN actualizado para etiquetas introducidas. Tema y estado del menú son las únicas preferencias nuevas persistidas.
- Comprobación tras este bloque: sintaxis JS PASS; 8/8 suites unitarias PASS; `git diff --check` PASS.

## Riesgos y trabajo pendiente tras avance 1

- El Workbench es una primera integración: comprobar datos reales/fixtures para evidencias, consenso, filtros y conservación de foco/scroll durante polling. Reorganizar resumen para trasladar voto ponderado al Workbench, y completar Auditoría con enlaces cruzados contextuales.
- El CSS anterior contiene estilos de color literales; auditar y ajustar todas las superficies en claro/oscuro. Probar navegador real escritorio/móvil y axe.
- La suite E2E existente espera 7 pestañas e IPFS separada: actualizarla para 4 pestañas y Auditoría antes de ejecutar una regresión autorizada.
- Falta protección frente a doble publicación, mejora de borradores al fallar, búsqueda en listado, documentación/skill, matriz Cloudflare y artefacto.
- Hay duplicaciones preexistentes en `app.js`, en particular `renderValidationsTree` y `renderTableData`; identificar implementación efectiva y retirar la inactiva sólo tras comprobar equivalencia.
- La capa visual aún no es candidato completo ni tiene aceptación visual o de perímetro real. No declarar GO.

## Próximo paso exacto actualizado

1. Inspeccionar publicación, listado y estilos efectivos; corregir doble envío sin cambiar contratos ni reintentar publicaciones ambiguas.
2. Completar inventario y reglas Cloudflare canónicas; crear skill/AGENTS.
3. Verificar con navegador local/fixtures y ajustar pruebas.

## Avance 2 — 2026-12-13

- Skills oficiales descargadas sólo a `/tmp/assermetry-ux2-skills/`: OpenAI `frontend-app-builder`, `frontend-testing-debugging`, `playwright`, `playwright-interactive`; Anthropic `frontend-design`. Se leyeron las instrucciones. Browser plugin no disponible, Playwright npm no está instalado; Chrome/CDP local existe. Se creó un concepto visual con imagegen (sólo referencia, no se distribuye), guardado por la herramienta en `/home/adminu/.codex/generated_images/01a26ebe-7dc8-7491-9063-627b4baccf5d/exec-4b6dca0b-61ee-4fd7-b4e3-bdddcbdcb95e.png`.
- Captura local con Chrome 1440x900 y respuestas sintéticas: `/tmp/assermetry-ux2-news.png` (antes del ajuste) y `/tmp/assermetry-ux2-news-after.png` (después). Se inspeccionaron visualmente. Hallazgo corregido: campo URL heredaba fondo oscuro. No son pruebas de login/mTLS/perímetro real; el servidor de preview sólo respondió en localhost con un Keycloak simulado. No se generaron órdenes.
- Nueva verificación: etiquetas visibles para URL y contenido, explicación persistente de blockchain, acciones renombradas ES/EN. Publicaciones automáticas y con aserciones usan un único `submitPublication`, con guardia contra dobles clics, preservación de borrador, navegación sólo tras respuesta con Order ID, y sin reintento automático de una respuesta ambigua.
- Historial: búsqueda rápida por Order ID integrada en Verificaciones, reutilizando `findOrder`.
- Router: fragmentos `#order/{id}/{summary|workbench|process|audit}` y restauración en recarga; `popstate` evita nueva petición al cambiar pestaña de la misma orden.
- Polling: sólo navega automáticamente a Resumen cuando el usuario sigue Proceso de esa misma orden; preserva DOM de Workbench/Auditoría durante refrescos de fondo. Workbench ofrece refresco explícito de los datos ya cargados.
- E2E sintético actualizado para cuatro pestañas y disponibilidad de IPFS dentro de Auditoría por modo; no ejecutado aún. Unitario tras cambios previos 8/8 PASS; volver a ejecutar tras el último bloque.
- `AGENTS.md` añadido; expresiones exactas del propietario copiadas a `docs/security/cloudflare-ux2-constraints.md`, marcadas como no cotejadas con el borde vivo. Skill del proyecto creada en `.agents/skills/assermetry-frontend/` con referencias a esa única fuente canónica. No hay commit/push.

## Riesgos y siguiente paso tras avance 2

- El concepto visual incluía una barra de editor enriquecido que no pertenece al contrato actual; no se incorporó. La captura implementada es más sobria que el concepto y necesita más refinamiento de detalle, tablas y móvil.
- La fuente Inter no está instalada localmente y el CSS usa fallback de sistema; conseguir y verificar una distribución local con licencia compatible o registrar la limitación.
- Comprobar `submitPublication` con pruebas unitarias de doble envío, respuesta ambigua, 429 y éxito; no usar operaciones reales para ello.
- Corregir resultados del resumen para quitar voto ponderado del nivel principal sin perderlo del Workbench. Completar auditoría, filtros y teclado. Ejecutar screenshots de detalle, dark y móvil.
- Actualizar tests e inventarios de rutas/métodos y validar contenido efectivo del artefacto. Preparar instrucciones de rollback, matriz funcional y matriz de las cuatro reglas.

## Avance 3 — 2026-12-13

- Distribución: `web_classic/Dockerfile` ahora copia sólo index, JS de ejecución, CSS activo, favicon y fuentes Inter. Excluye CSS obsoleto e imágenes fake_news no usadas del artefacto Nginx sin borrar los archivos fuente. El Ingress existente usa `/gui` con middleware strip; no se modificó Kubernetes.
- Inter local: `@fontsource/inter@5.3.0` descargado como tarball, SHA-256 `02034af8d41dcc67ac8eab88f642e129bb8a2e8922abf30229c32725f54d8fd6`, licencia OFL-1.1 en `docs/ux2/inter-OFL-1.1.txt`; cuatro WOFF2 latinos 400/500/600/700 en `web_classic/app/fonts/`. Sin scripts npm ni dependencia de ejecución Node. CDP confirmó `document.fonts.check('16px Inter') = true`.
- Suite `tests/frontend/unit/cloudflare-compat.test.js`: assets HTML/CSS bajo `/gui` o Keycloak `/auth`, base API, métodos explícitos, cuatro expresiones documentadas y allowlist Docker. Resultado 4/4 PASS local. Estas pruebas estáticas no prueban reglas vivas.
- Prueba `publication-ui.test.js`: un POST para dobles clics, éxito navega tras Order ID, fallo ambiguo sin reintento, 429 diferenciado. 3/3 PASS.
- Prueba `audit-ui.test.js`: identificadores peligrosos escapados en atributos, enlaces y copia sin `onclick` para los enlaces técnicos. 1/1 PASS.
- Se retiraron las definiciones inactivas duplicadas de `renderTableData` y `renderValidationsTree`, el wrapper duplicado de `initializeApp`, y renderizadores inactivos `renderDetails`, `renderAssertions` y `renderOrderAssertions`. La lógica efectiva de evidencias/consenso se preservó. Unitario completo tras este bloque: 11 suites PASS (subtests adicionales dentro de algunas suites); sintaxis JS PASS.
- Historial: columnas básicas disponibles por `/orders/list` y columnas técnicas tras toggle sin petición adicional. Lectura del backend confirmó que `/orders/list` sólo devuelve `order_id`, `status`, `hash_text`, `client_id`, `created_by_username` y fecha derivada del ObjectId. No proporciona texto, título, número de aserciones, modo ni resultado; no se inventan ni se consultan detalles masivos.
- Auditoría: identificadores largos con copia, navegación cruzada y escape de atributos; 403 HTML se presenta como bloqueo del perímetro y no como respuesta JSON del backend. Los 403 JSON se etiquetan como permiso insuficiente.
- Workbench móvil: lista y detalle sucesivos, botón Volver, posición de scroll del listado, selección y filtro en memoria.
- Chrome/CDP local con datos sintéticos, 1440x900 y 390x844: cuatro pestañas, consola sin errores, tema oscuro, Inter cargada, cero overflow horizontal. Capturas `/tmp/assermetry-ux2-{desktop,dark,orders,summary,workbench,process,audit,mobile}.png`, resultado `/tmp/assermetry-ux2-visual-result.json`. La segunda pasada visual aún mostró estilo de Proceso y resumen demasiado recargado; se simplificaron después y falta repetir captura final.

## Pendientes críticos tras avance 3

- Repetir capturas finales tras la simplificación y revisar especialmente resumen, proceso, Auditoría, Workbench móvil y menú móvil abierto. Añadir comprobación de accesibilidad automatizada (axe-core) si se puede instalar sin afectar runtime.
- Completar inventarios y matrices de funciones/rutas, plan de pruebas Cloudflare y despliegue/rollback. Verificar de forma más profunda capacidad de administración, validadores, i18n y estado de publicación.
- No se ejecutó prueba real de Keycloak, mTLS, Cloudflare ni E2E con órdenes. NO-GO de despliegue hasta aceptación en entorno autorizado.

## Avance 4 — 2026-12-13

- Pase Chrome/CDP local actualizado: `news`, tema oscuro, historial, cuatro pestañas, móvil, menú móvil y Workbench móvil; `axe-core 4.14.1` devolvió cero violaciones en todas las vistas comprobadas, sin errores de consola, Inter cargada y sin desbordamiento horizontal. Resultado `/tmp/assermetry-ux2-visual-result.json`; capturas `/tmp/assermetry-ux2-*.png`. A11y corregida: contraste de badges y avisos, h1 y jerarquía de encabezados. Se trata de fixture local, no aceptación de backend/Keycloak/perímetro.
- Workbench: filtro adicional por categoría, evidencia insuficiente, ausencia de consenso y citas con incidencias comprobables en el `evidence_validation`; selección se ajusta al resultado filtrado, e incluye conteos disponibles de validadores/evidencias. Evidencias utilizadas, declaradas y recuperadas aparecen en grupos semánticos separados; se muestra la lista completa, sin tope de seis. Se actualizó una prueba unitaria de la semántica de evidencias.
- Auditoría: subsecciones explícitas de Identificación, Detalles técnicos, Integridad, Documento IPFS, Blockchain y Eventos; links a exploradores existentes según valores reales, y aviso de que la integridad no determina veracidad. LIGHT no muestra secciones IPFS/Blockchain.
- Prueba unitaria completa tras estos cambios: 11/11 suites PASS. Sintaxis JS PASS.

## Próximo paso exacto tras avance 4

1. Ejecutar otra pasada Chrome/CDP sobre Workbench y Auditoría para detectar errores de render/accessibilidad después de los filtros y subsecciones.
2. Revisar visibilidad y acciones de Validadores/Administración, i18n y deep links con roles; corregir fallos concretos.
3. Completar en `docs/ux2/` el inventario funcional, rutas/métodos, pruebas y matriz Cloudflare, capturas, despliegue/rollback e informe de candidato. Mantener NO-GO de despliegue hasta aceptación en entorno real autorizado.

## Avance 5 — 2026-12-13

- Revisión funcional del propietario: en Verificaciones, el hash de la noticia no ayuda a reconocer una orden. Se sustituyó en las columnas básicas por los primeros 100 caracteres del texto; `hash_text` quedó en Columnas avanzadas. La tabla escapa el fragmento antes de insertarlo en HTML y permite filtrarlo como las demás columnas.
- El backend `/news`, expuesto por el mismo `/orders/list` y su control de acceso existente, proyecta `text` desde Mongo y devuelve sólo `text_preview` limitado a 100 caracteres. El texto completo no se incluye en el listado ni se piden detalles masivos. El cambio requiere desplegar la imagen de news-handler junto con la GUI para mostrar el fragmento en el entorno real; no se ha desplegado.
- Pruebas locales: 18/18 de `tests/api/test_news_handler_document_shape.py` con `.venv/bin/python`, 12/12 suites unitarias frontend, sintaxis JS PASS, configuración E2E `REGRESSION_CONFIG_VALID cases=2` y `git diff --check` PASS. El primer intento con Python de sistema no tenía `httpx`; se repitió con el entorno virtual del repositorio. La prueba E2E con órdenes sigue sin ejecutarse.
- Sigue pendiente la revisión visual final del listado con una respuesta real compatible y la aceptación en entorno con Keycloak, mTLS y Cloudflare. No hay commit, push ni despliegue.

## Próximo paso exacto tras avance 5

1. Repetir el pase Chrome/CDP local sobre Verificaciones (texto largo, caracteres HTML, toggle avanzado), Workbench y Auditoría.
2. Revisar roles, i18n y deep links; completar inventarios y matriz Cloudflare en `docs/ux2/`.
3. Preparar candidato y plan de despliegue/rollback que incluyan GUI y news-handler. Mantener NO-GO hasta aceptación real autorizada.

## Avance 6 — 2026-12-13

- Revisión del propietario sobre Resumen y Workbench: el bloque «Aserciones con problemas» pasó a «Aserciones» y ahora presenta todas, sin omitir confirmadas ni limitar a tres. Se conserva el enlace de cada una al detalle del Workbench.
- Workbench: las aserciones se muestran en tarjetas horizontales de ancho adaptable debajo de la franja de ID de orden. Los filtros y «Refrescar listado» comparten una barra compacta; el selector ya no ocupa una fila alta. Al elegir una aserción, se oculta la lista y el detalle ocupa el ancho disponible. La aspa cierra el detalle, vuelve a la lista y restaura el foco en la tarjeta elegida. Misma interacción en escritorio y móvil.
- Evidencias: cada bloque identifica «Validador N (ID)». Los grupos de evidencia utilizada y recuperada aparecen como controles desplegables de aspecto botón, alineados horizontalmente cuando hay espacio. Se conservan las fuentes aunque exista una opinión del modelo excluida de la decisión; su auditoría aparece adicionalmente. El rótulo global se precisa como «Validaciones y evidencias de toda la orden»: ese desplegable usa el árbol de todas las aserciones/validadores, mientras la pestaña Evidencias muestra sólo los validadores de la aserción seleccionada.
- Consenso: el panel actual conserva una explicación y los pesos existentes, pero también muestra JSON técnico. Propuesta pendiente de validación del propietario: decisión legible y motivo arriba, distribución de pesos y conteos de validadores en tarjetas o barra, votos por validador debajo, y JSON completo sólo en un desplegable técnico. No cambiar el cálculo ni presentar pesos como probabilidades.
- Pruebas: suite frontend 13/13 tras el ajuste ES/EN, sintaxis JS PASS, configuración E2E `REGRESSION_CONFIG_VALID cases=2` y `git diff --check` PASS. Chrome/CDP local con tres aserciones sintéticas confirmó tres tarjetas en horizontal, Resumen con las tres, cierre móvil funcional, cero errores de consola, cero violaciones axe en las vistas comprobadas y sin overflow móvil. Capturas `/tmp/assermetry-ux2-{summary,workbench,mobile-workbench-detail}.png`; resultado `/tmp/assermetry-ux2-visual-result.json`. No se crearon órdenes ni se probó el perímetro real.

## Próximo paso exacto tras avance 6

1. Revisar la propuesta de Consenso con el propietario; si se acepta, aplicar el mismo patrón visual a decisiones equivalentes sin tocar el scoring.
2. Continuar inventarios y aceptación pendientes del avance 5. No hacer commit, push ni despliegue.

## Avance 7 — 2026-12-13

- Corrección del propietario a la disposición del Workbench: cada aserción ocupa ahora una fila completa. Al elegir una, la fila queda marcada y el panel de detalle aparece debajo sin ocultar el listado; la aspa cierra sólo el panel. «Texto original» es una sección independiente posterior al panel y está disponible también sin selección.
- Se eliminó «Validaciones y evidencias de toda la orden». La subpestaña se llama ahora «Validaciones» y se verificó que invoca `renderValidationsTree` con un objeto que contiene sólo el ID y los validadores de la aserción seleccionada; conserva el árbol de validaciones y sus evidencias.
- Consenso ya no presenta JSON. Muestra la decisión y motivo existentes, el conteo, tres barras de peso para Verdadero/Falso/No concluyente y, si el resultado los contiene, los votos y pesos individuales por validador. El texto explica que el peso no es una probabilidad. El cálculo del backend no se modificó.
- El primer pase visual detectó que el CSS global ocultaba las barras y los votos dentro de elementos `section`; se cambiaron a contenedores visibles y se repitió la captura. Chrome/CDP local con tres aserciones y tres votos sintéticos confirmó `rows=3`, lista y detalle visibles simultáneamente, Texto original después del panel, sin JSON en Consenso, sin errores de consola, sin overflow móvil y cero violaciones axe en Consenso. Captura `/tmp/assermetry-ux2-workbench-consensus.png`; resultado `/tmp/assermetry-ux2-visual-result.json`.
- Tras la corrección: 13/13 suites unitarias frontend PASS, sintaxis JS PASS, configuración E2E `REGRESSION_CONFIG_VALID cases=2` y `git diff --check` PASS. Sin E2E real, commit, push ni despliegue.

## Próximo paso exacto tras avance 7

1. Continuar inventarios, roles/i18n/deep links y preparación de candidato descritos en el avance 5.
2. Ejecutar aceptación real sólo bajo campaña autorizada; mantener NO-GO de despliegue hasta entonces.

## Avance 8 — 2026-12-13

- Nueva corrección del propietario: el panel de detalle del Workbench ya no repite texto ni categoría de la aserción seleccionada. La fila marcada conserva la identificación y la aspa; el panel comienza con Evidencias, Validaciones y Consenso.
- En la subpestaña Validaciones, `renderValidationsTree` se reutiliza con una opción para omitir el encabezado duplicado de la aserción sólo en este contexto. Las tarjetas de validadores ocupan el ancho del panel; resultado, descripción, metadatos y evidencias se distribuyen en filas sin la barra lateral derecha. Las fuentes permanecen visibles junto a la auditoría de una opinión excluida.
- «Comprobar integridad» se retiró del menú global y de Auditoría de órdenes LIGHT. Permanece en Auditoría de órdenes BLOCKCHAIN. El endpoint de news-handler comprueba el modo tras la autorización de lectura y devuelve 409 para LIGHT antes de consultar IPFS/blockchain; los fragmentos históricos de navegación siguen resolviendo a la herramienta, pero no pueden ejecutar la comprobación para LIGHT.
- Chrome/CDP local con orden LIGHT sintética: aserción no repetida, panel plano y tarjeta de validador visible, botón de integridad ausente, sin errores de consola ni overflow móvil. Axe detectó inicialmente contraste insuficiente del voto `True` sobre tema claro; se ajustó el color y el segundo pase devolvió cero violaciones en Validaciones, Consenso y Auditoría. Resultado `/tmp/assermetry-ux2-visual-result.json`; captura `/tmp/assermetry-ux2-workbench-validations.png`.
- Validación local: 13/13 suites unitarias frontend, 19/19 pruebas del módulo API, sintaxis JS, configuración E2E `REGRESSION_CONFIG_VALID cases=2` y `git diff --check` PASS. Tras el último ajuste equivalente de fuentes en Validaciones, pasaron además las suites focalizadas de evidencias y opinión del modelo. No se ejecutó E2E real ni hubo commit, push o despliegue.

## Próximo paso exacto tras avance 8

1. Continuar el inventario funcional, roles/i18n/deep links y la preparación del candidato descritos en el avance 5.
2. Verificar el comportamiento en un entorno real autorizado antes de decidir despliegue; mantener NO-GO.

## Avance 9 — 2026-12-13

- Por petición del propietario, las subpestañas del detalle de aserción aparecen en el orden Validaciones, Evidencias, Consenso. Validaciones queda seleccionada al abrir una orden y al seleccionar cualquier aserción, incluido el enlace desde Resumen. El cambio manual posterior de subpestaña se conserva mientras se permanece en la misma aserción.
- Comprobación local focalizada: tres pruebas de Workbench PASS, sintaxis JS y `git diff --check` PASS. Sin commit, push ni despliegue.

## Avance 10 — 2026-12-13

- El resultado por aserción de Resumen se presenta también en cada fila del Workbench mediante el mismo `outcomeMeta` y la misma clase visual `outcome-badge`. Las etiquetas individuales pasan a singular en ES/EN: Confirmada, Desmentida, No concluyente y Pendiente. El resultado se retiró del texto secundario de la fila para evitar repetición; categoría y conteos de validadores/evidencias permanecen.
- Pruebas focalizadas de Workbench y Consenso, sintaxis JS y `git diff --check` PASS. Chrome/CDP local con tres aserciones sintéticas mostró los tres distintivos alineados a la derecha (Confirmada, Desmentida, No concluyente), sin errores de consola; Validaciones, Consenso y Auditoría mantuvieron cero violaciones axe en este pase. Captura `/tmp/assermetry-ux2-workbench.png`. Sin commit, push ni despliegue.

## Avance 11 — 2026-12-13

- El propietario indicó que el distintivo a la derecha del Workbench era demasiado pequeño. Cada fila usa ahora dos columnas explícitas: texto y metadatos a la izquierda; resultado centrado en una columna derecha más ancha, con la misma clase y colores que Resumen y tipografía mayor. En móvil se reducen las medidas para conservar el ancho disponible.
- Prueba focalizada de Workbench, sintaxis JS y `git diff --check` PASS. Chrome/CDP local confirmó distintivos más visibles a la derecha para Confirmada, Desmentida y No concluyente, sin errores de consola ni overflow móvil. Captura actualizada `/tmp/assermetry-ux2-workbench.png`. No se ha desplegado; las capturas del entorno real reflejarán la versión anterior hasta el despliegue autorizado.

## Avance 12 — 2026-12-13

- «Texto original» es una sección compartida del detalle de orden: aparece abierta por defecto justo después de la franja del ID y antes de Resumen, Workbench, Proceso y Auditoría. Se quitó de los contenidos de Resumen y Workbench. Conserva el estado abierto/cerrado al cambiar de pestaña, idioma o durante el refresco de la misma orden; al cambiar de orden vuelve a abrirse. Se limpia al reiniciar el detalle o ante un fallo de carga, para no mostrar texto de otra orden.
- En Workbench se eliminó el contador del encabezado de la tabla y los filtros empiezan a la izquierda. En Auditoría, Eventos precede a Detalles técnicos.
- Verificación local: 13/13 suites unitarias frontend, sintaxis JS, validación de configuración E2E (`cases=2`) y `git diff --check` PASS. Chrome/CDP con una orden sintética comprobó posición y apertura por defecto, persistencia al cambiar de pestaña, ausencia de texto duplicado, tres filas y filtros a la izquierda en Workbench, Eventos antes de Detalles técnicos, cero errores de consola, cero violaciones axe en Validaciones/Consenso/Auditoría y ningún desbordamiento móvil. Capturas `/tmp/assermetry-ux2-{summary,workbench,audit,mobile-workbench-list}.png` y resultado `/tmp/assermetry-ux2-visual-result.json`. No se ejecutó una orden real ni se hizo commit, push o despliegue.

## Avance 13 — Revisión del 13 de diciembre de 2026

- Inicio en feature/assermetry-ux-v2, 8026ae9, árbol limpio. Los dos adjuntos locales del día coinciden con la huella del primer encargo. Solicitada la especificación de la revisión. Se avanza con las instrucciones visibles y decisiones de los avances 6 a 12.
- Las capturas previas muestran cabecera móvil de 204 px, Auditoría cortada, detalle fuera del área visible, etiquetas de filtros separadas y porcentajes desiguales para tres grupos iguales. Revisar también el enlace de Resumen con filtros activos.
- Alcance local en web_classic/app y pruebas frontend, sin órdenes reales ni cambios en servicios.

## Avance 14 — UX 2.1, línea base y elección

Recibido el encargo completo en el turno. HEAD 8026ae9271dbbe7545e868155c32554af3077fe2. Revisados bitácora, skill y referencias, Cloudflare, HTML, cascada, JS, I18N, suites y utilidades. Chrome/CDP local en /tmp/ux-review, servidor sintético preview.py, base + prefix + flow + proto + end para visual.js, lanzador run-visual.sh. Capturas before{1440,390}{summary,sources}.png y proto{A,B}{1440,390}.png. ES claro, 1440×900 y 390×844, artículo de 22 párrafos, 30 aserciones, ID 18 sin consenso. Pantallas previas de tres filas reproducidas, insuficientes para medir la navegación.

Prioridad según exposición estimada, gravedad y coste. Mediciones locales, sin telemetría de usuarios.

1. Cada apertura, alta, medio. renderOrderWorkbench pierde foco y deja el detalle a y=1838/1115. Debe quedar visible y enfocado sin búsqueda manual.
2. Cada retorno móvil filtrado, alta, bajo. La fila pasa de y=351 a 49 bajo la cabecera. Recuperar posición y foco. Poll de fondo ya conserva el enlace a y=430.
3. Artículos largos, alta, medio. Resumen empieza a y=696/1003, primera fila a 962/1673. Mostrar distribución antes de desplazarse. A permite leer más párrafos pero empieza a 613/689 y sólo muestra una categoría móvil. B empieza a 408/484, enseña las tres y libera 205 px. Igual recorrido a fuentes y cierre en ambos prototipos CSS. Elegida B con expansión y controles completos.
4. Filtro previo incompatible, alta, bajo. Por inspección, visible excluye el destino del enlace. Probar y garantizar apertura.
5. Cada revisión de evidencia, alta, bajo. evidenceSupportsLabel convierte false en contradicción. Usar sólo la relación explícita.
Siguiente paso: implementar B y repetir flow tras los cinco bloques.

## Avance 15 — Resumen y lectura

app.js, i18n.js, style.css y ux2.css. Lectura compartida acotada a tres líneas, ancho 76ch y expansión nativa con botón accesible. Se mantiene el nodo al actualizar la misma orden y se limpia antes de pedir otra. Resumen con cobertura, recuentos, motivos y pendientes. El ancho usa cantidades directas para eliminar el redondeo asimétrico. Se retiran el peón y la columna vacía de validaciones. Pendiente comprobar capturas integradas. Siguiente paso: navegación y retorno de Workbench.

## Avance 16 — Workbench

En app.js, ux2.css e i18n.js, entrada desde Resumen sin filtros heredados, foco al abrir, número de aserción junto al cierre y retorno por botón o Escape. Los filtros conservan el foco y descartan selecciones que dejan de estar visibles. Primer pase Chrome en /tmp/ux-review/after*.png. Detalle a y=397/272. En móvil la fila vuelve a y=386 desde y=386, y el enlace mantiene foco y posición a y=499 durante la recarga de fondo. Siguiente paso: corregir metadatos solapados bajo el distintivo móvil.

## Avance 17 — Decisión y fuentes

Mismos archivos y style.css. Voto traducido, dominio del enlace seguro, fecha publicada si existe, fragmento y motivo completos, URL desplegable y procedencia por validador. Ausencia de apoyo separada de contradicción. Sin offsets fiables para navegar al original. Pendiente corregir contraste de URL anidada y comprobar estados vacíos y errores.

## Avance 18 — Inicio e historial

index.html, app.js, i18n.js y CSS. Explicación de envío y revisión, importación editable, limpieza al cerrar sesión, búsqueda secundaria desplegable y conservación de foco al filtrar. 13 suites PASS y configuración E2E cases=2. Siguiente paso: comprobar filtros, paginación y retorno con 31 órdenes.

## Avance 19 — Vistas secundarias

Cabecera con Mi cuenta y cierre del menú móvil. Se conserva la estructura de Proceso y Auditoría. Siguiente paso: revisar superficies de Administración y Validadores con permisos sintéticos y repetir controles de teclado, zoom, lectura y contraste.

## Avance 20 — Segunda revisión y cierre local de UX 2.1

- En web_classic/app se corrigieron metadatos solapados, contraste de URL y errores, traducciones de Proceso y del menú, el corte de Workbench y del selector de categoría a 320 px, y la lectura de tablas de Verificaciones, Validadores y Auditoría. El panel reserva altura para evitar saltos al cambiar de subpestaña. El ID de la aserción permite identificarla sin repetir texto ni categoría. Se distingue cierre automático, errores y respuestas ausentes. Se preserva la vista al finalizar el polling y se ignoran respuestas de órdenes anteriores. Los envíos ambiguos, incluidos 408 y 504, no se reintentan.
- Comparativa autónoma en /tmp/ux-review/comparativa.html. Capturas originales y finales before/after{1440,390}{summary,sources}.png y after{1440,390}return.png. El prototipo temporal se retiró. Para repetir el último pase desde el repositorio, ejecutar bash /tmp/ux-review/run-visual.sh con Chrome, Node 22 y axe en /tmp/assermetry-axe.min.js. El lanzador inicia preview.py exclusivamente en loopback, ejecuta visual.js y detiene el servidor. Para la matriz amplia, desde /tmp/ux-review componer visual.js con cat base prefix flow matrix end > visual.js y lanzar run-visual.sh. La variante final usa base prefix flow check audit end. Los ficheros de /tmp son temporales y están fuera de la imagen.
- Chrome con 30 aserciones, ES claro. En escritorio el inicio de Resumen pasa de 696 a 441 px y la primera fila de 962 a 637. En móvil de 1003 a 454 y de 1673 a 771. La selección lleva el detalle de 1838 a 80 y de 1115 a 87 px. El foco pasaba al cuerpo y ahora va a Validaciones. Cinco acciones desde la fila en ambos pases (seleccionar, Evidencias, desplegar grupo, Consenso y cerrar). En móvil se suman abrir Workbench y filtrar. Se elimina una búsqueda manual del panel por recorrido. Se midió con CDP centrando la fila como punto de partida, sin cronometrar una persona ni abrir sitios externos. Tras el refresco de fondo el enlace conserva foco e idéntica posición vertical, 272 y 285 px respectivamente. En móvil se restaura scrollY=993, filtro y fila 18 a y=386 antes y después, frente a y=351 → 49 inicialmente. En escritorio se centra la misma aserción dentro del Workbench, y=453, tras entrar desde Resumen.
- Matriz de Chrome en local con 0, 1 y 30 aserciones, identificadores extensos, 16 eventos, dos modos, permisos ordinarios y administrativos simulados, capacidad blockchain apagada, 403 simulado, contraste y movimiento reducido. 1440×900, 1366×768, 768×1024, 390×844 y 320×720 con ES/EN y claro/oscuro alternados. Zoom CDP al 200 % (visualViewport.scale=2) y reflujo equivalente 720×450 a DPR 2. Archivos 320list, 320validation, 320consensus, source320, actions320, menu320, account320, orders320, validators320, admin320, process320, audit320, hash320, eventsPage2, 768overview, 1366overview y zoom200 en PNG. Sin desbordamiento de página ni errores inesperados de red o consola en los pases finales. Axe sin violaciones en las vistas muestreadas tras los ajustes. Verificado retorno por Escape, flechas de subpestañas, cambio de filtro incompatible, expansión y cierre al cambiar idioma, persistencia de borrador, filtro Balance con cursor en 7 y página 2 tras volver desde una orden. Logout dejó vacíos texto, orden y caché del listado.
- Regresiones en tests/frontend/unit para Resumen ES/EN, filtros, retorno, refresco terminal, respuestas tardías, evidencias, timeout y envío ambiguo. node --check sobre scripts y tests PASS. node --test tests/frontend/unit/*.test.js 13/13 archivos PASS, ejecución individual 66/66 pruebas PASS. node tests/frontend/e2e/run-regression.js --validate REGRESSION_CONFIG_VALID cases=2. git diff --check PASS. Rutas, métodos y allowlist Docker comprobados estáticamente. Sin cambios de backend, scoring, infraestructura, autenticación ni reglas del borde.
- Límites y siguiente paso. Revisar la comparativa con el propietario. Antes de promover, queda una campaña autorizada con identidad, mTLS, Cloudflare, permisos y datos reales, incluyendo lector de pantalla, móvil físico y flujos completos de administración. No se validó importación contra una web externa, generación, publicación ni integridad real. Sin órdenes, consumo de LLM o blockchain, commit, push ni despliegue.

### Avance 21 · UX 2.2 · Línea base del 14 de diciembre de 2026

Árbol limpio en feature/assermetry-ux-v2, HEAD 317f008, avance 20. Revisados AGENTS, skill y referencias, aplicación y pruebas. Copia aislada del entorno sintético de /tmp/ux-review en /tmp/ux22-20261214 con servidor local, Chrome y CDP. Capturas antes/{1440,390,1366}-{news,orders,summary,list,evidence}.png, ES claro y EN oscuro. Con 30 aserciones se reproducen los 637 y 771 px hasta la primera fila. Tres fricciones visibles y medidas en Chrome

- .page-head h2 a 36 px y URL de 47 px junto a botón de 42 px restan equilibrio al editor.
- .workbench-detail encierra otro recuadro de fuente en un panel casi vacío. .evidence-title solicita peso 900 sin fuente local.
- .order-id-link en 900 y turquesa pesa más que .order-news-preview en 400.

Siguiente paso, ensayar escala, navegación y superficies en editor y Evidencias con los mismos datos.

### Avance 22 · Editor y Workbench

En web_classic/app, index.html, js/app.js y js/i18n.js incorporan símbolos SVG locales, textos traducibles independientes, contador en memoria y acción principal primero. css/style.css y css/ux2.css concentran escala, color, selección, estados, resultados y espaciado. Pruebas unitarias sin fallos. Revisadas a tamaño real las capturas prueba/{1440,390}-{news,evidence}.png y prueba/1366-list.png. Título 24 px, lectura del editor 16 px y pareja URL/botón 40 px en escritorio, 44 px en móvil. El móvil deja asomar el final de la fila anterior sobre la aserción. La navegación del detalle pierde indicación de sección. Siguiente paso, corregir ambos y extender las reglas a tablas, Resumen y secundarias.

### Avance 23 · Extensión y crítica visual

En los cinco archivos de la GUI, resultado antes del ID, tablas con ejes comunes, estado de orden neutro, filtros activos, copia y enlace de fuente con SVG, jerarquía editorial en Proceso y Auditoría. El detalle conserva la selección de Verificaciones. Comparación de las dos versiones en /tmp/ux22-20261214/pairs, primera iteración en revision.log y matriz en matrix.log. Primera fila a 576 y 733 px. En la matriz sintética, Escape devolvió el foco a 18, se conservó Evidencias al reabrir, el filtro incompatible se retiró y se recuperó la página 2 con Balance. Zoom visual 2 y equivalente de reflujo 720 × 450. Sin infracciones en las llamadas a axe. La primera ejecución conjunta se interrumpió tras las pruebas de teclado y se repitió la matriz por separado hasta el cierre de sesión.

La inspección reveló categoría recortada a 320 px, columna de noticia escasa, etiqueta de ID en inglés, duplicidad de bordes en Mi cuenta y Administración y exceso de monoespaciada en Validaciones. Corregidos en las hojas y renderizadores originales. Siguiente paso, repetir capturas, controles, refresco y pruebas automatizadas.

### Avance 24 · Seguimiento de órdenes · 18/12/2026

En `web_classic/app`, banner y Proceso comparten fases, eventos y tiempos. El contador local se actualiza cada segundo sin peticiones adicionales. La recepción se mide en memoria y la carga histórica muestra la hora de registro. La cronología LIGHT y BLOCKCHAIN conserva los errores, el cierre automático y las respuestas ausentes. Se mantiene la última lista de eventos ante fallos parciales. La consulta de una orden pendiente reactiva el seguimiento. `BLOCKCHAIN_ERROR` muestra una incidencia y conserva la consulta periódica según el criterio terminal existente.

Verificación local con 77 pruebas de 14 archivos de `tests/frontend/unit` sin fallos, sintaxis JS y `git diff --check` correctos. Configuración de dos casos E2E validada. En Chrome con datos sintéticos, contador de 1:15 a 1:16 sin resaltado, una animación por lote y ninguna en la consulta idéntica, historial abierto conservado, movimiento reducido, fallo parcial de eventos, interrupción tras tres fallos, reanudación y cierre automático con retorno a Resumen. Capturas locales temporales en `/tmp/progress-review/` para 1366, 1280, 390 y 320 px. Tras ajustar el centrado al cambiar de tamaño, la fase activa queda visible en móvil. Comprobados ES oscuro y EN claro.

Pendiente de aceptación con servicios reales. Sin publicación de órdenes, despliegue ni cambios de backend. El contrato de eventos sigue limitado a 100 registros sin identificador único ni orden garantizado. No se estiman duraciones futuras.

### Avance 25 · Dominios preseleccionados en validaciones LOCAL · 18/12/2026

El componente de evidencias de Workbench (Validaciones y Evidencias) y del historial del validador muestra la selección por aserción, con vista previa y desplegable de tipo de fuente, nivel de autoridad y motivo cuando constan. La GUI prioriza `evidence_search_response.domain_resolution.selected_domains` y la política histórica de ejecución. Si falta la lista, aprovecha las fuentes preferentes o del router registradas con el límite disponible. Se distingue búsqueda omitida por falta de dominios elegibles de registros sin detalle. Los dominios no se incorporan al recuento de evidencias. Gateway y news-handler ya transportan estos datos para LIGHT y BLOCKCHAIN. Sin cambios de rutas, permisos ni consultas adicionales.

Validación local de sintaxis, 81 pruebas unitarias correctas, configuración de dos casos E2E y `git diff --check`. En Chrome sintético, apertura con Enter, foco conservado, detalle en ambas subpestañas y en historial, ES oscuro y EN claro, 320 y 390 px sin desbordamiento de página. Capturas temporales en `/tmp/domains-review/`. Sin órdenes reales ni despliegue. Queda pendiente la aceptación en un entorno real con datos históricos.

### Concurrencia LIGHT · 19/12/2026

Los tres workers configurados por el repositorio pueden atender hasta **5 validaciones LIGHT simultáneas** cada uno. El límite se controla con `LIGHT_VALIDATION_MAX_IN_FLIGHT` y ya no depende del valor heredado `1` del ConfigMap base.

Configuración aplicada:

- En local/kind, workers 1, 2 y 3 usan `LIGHT_VALIDATION_MAX_IN_FLIGHT=5`.
- En producción, workers 1, 2 y 3 usan `LIGHT_VALIDATION_MAX_IN_FLIGHT=5`.
- El ConfigMap común establece ahora `LIGHT_VALIDATION_MAX_IN_FLIGHT=5` como valor predeterminado.
- El worker 3 LOCAL ya no sobrescribe el límite a `3`; mantiene el límite uniforme de `5`.
- Cada réplica individual puede lanzar hasta 5 tareas concurrentes. Como actualmente existe una réplica por worker, la capacidad configurada es de 15 validaciones LIGHT simultáneas en total: 5 × 3 workers.

La implementación sigue usando `asyncio.Semaphore(5)` y `asyncio.to_thread(validate_payload_v2, ...)`; no cambia el número de fases internas ni convierte una aserción en varias tareas paralelas. La concurrencia es entre aserciones completas. BLOCKCHAIN no queda afectado por esta variable y mantiene su flujo secuencial actual.

Antes de subir estos límites a un entorno real, se deben comprobar cuotas del proveedor LLM, CPU, memoria, tiempo de espera, tamaño de mensajes Kafka y `max_poll_interval_ms`. No se ha realizado despliegue ni prueba con carga real; los cambios sólo configuran el límite disponible.

### Source Router · réplicas · 19/12/2026

El despliegue base de `source-router` pasa de una a **2 réplicas**, configuración compartida por los overlays de Kind/local y producción. El Service Kubernetes distribuye las solicitudes HTTP entre las réplicas. El total pasa de 1 a 2 procesos Uvicorn y event loops independientes.

Esta capacidad aumenta el paralelismo a nivel de servicio, pero no cambia internamente el orden secuencial de búsqueda y clasificación dentro de cada resolución. Tampoco añade single-flight por ruta ni límites de concurrencia por replica. Es necesario observar MongoDB, Exa/Tavily, OpenRouter, cuotas, CPU y memoria antes de considerar estable el incremento, especialmente si las rutas siguen siendo MISSING/STALE y varias réplicas pueden recalcular la misma ruta simultáneamente.

### Captura de evaluación por orden · continuación · 19/12/2026

- El árbol de trabajo contiene una implementación aún no integrada de `evaluation-context-v1` con niveles `OFF`, `SUMMARY` y `FULL`, proyección común, artefactos privados, publicación Kafka acotada y recuperación local. No se ha hecho commit, push ni despliegue.
- Se repitieron 70 pruebas focalizadas del contrato, documento y orquestación, todas correctas. La ampliación detectó diez pruebas antiguas que seguían esperando trazas crudas en respuestas sin nivel explícito. Se adaptaron para solicitar `FULL`, hidratar el artefacto privado y comprobar que la caché compartida no guarda `provider_trace` ni chunks. Las diez pasaron.
- Se añadió una guarda en `news-handler` para que una respuesta duplicada de generación BLOCKCHAIN no borre validaciones de una orden que ya haya salido de `CREATED`/`ASSERTIONS_REQUESTED`; su prueba de regresión pasó. La batería posterior de API, caché, plazos y visor sin servidor HTTP terminó con 200 pruebas correctas.
- `docs/tests/benchmark-viewer-contract.md` describe ahora el nivel por orden, los campos funcionales, el manifiesto, los límites y la condición operativa de almacenamiento para `FULL`.
- Siete pruebas directas adicionales de Source Router pasaron. Las dos pruebas HTTP de esa ruta siguieron bloqueadas incluso con la dependencia de autenticación simulada; la prueba del servidor del visor no pudo abrir socket en este sandbox. Quedan pendientes el acceso compartido real al volumen de artefactos, el cierre de recuperación end-to-end con Kafka y la aceptación LIGHT/BLOCKCHAIN con identidades y datos reales. `FULL` se rechaza al crear la orden si `EVALUATION_ARTIFACT_ROOT` no está disponible. Mantener el candidato sin promoción hasta cerrar esas comprobaciones.
