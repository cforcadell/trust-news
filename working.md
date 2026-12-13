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
