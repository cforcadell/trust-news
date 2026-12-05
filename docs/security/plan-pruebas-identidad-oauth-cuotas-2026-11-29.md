# Plan de pruebas aisladas — identidad, OAuth y organizaciones

**Fecha:** 29-11-2026
**Entornos:** plan objetivo Hetzner/K3s (`default`) y ejecución previa local en `kind-trust-news`.
**Estado:** ejecución parcial completada en kind el 29-11-2026; Hetzner/K3s sigue pendiente. Los clientes OAuth de prueba se retiraron y sus credenciales locales se eliminaron. Permanecen dos usuarios humanos de prueba `TrustNewsWeb`, activos, sin rol administrativo y con cuotas 0/0; sus contraseñas temporales están únicamente en archivos privados 0600.

**Campaña pública propuesta (03-12-2026):** usar un segundo certificado cliente mTLS exclusivo para las pruebas a través de `assermetry.com`, tres usuarios GUI y tres integraciones OAuth desechables. No reutilizar las identidades históricas de kind. La campaña no se considera terminada hasta borrar las identidades y configuraciones de prueba y verificar su ausencia; la retirada lógica por sí sola no cumple este criterio.

**Revisión de diseño (05-12-2026; pendiente de implementación):** esta campaña se ejecutará mediante un motor parametrizado y auditable desde la VM del portátil. Las secciones 1–10 definen el contrato objetivo; las secciones 11–12 conservan resultados históricos y no son evidencia de la nueva ejecución. El único paso manual propio de la campaña será generar el certificado cliente de Cloudflare y depositar su certificado y clave privada en el ejecutor. El motor deberá realizar las demás operaciones que tengan una interfaz automatizable, incluidas la limpieza y su segunda verificación. Si falta un permiso, una API, un despliegue aprobado o un prerrequisito, registrará `BLOCKED`, sin fingir `PASS` ni dejar la limpieza sin intentar.

### Contrato del ejecutor de campaña

- Entrada: `--environment kind|hetzner`, contexto Kubernetes explícito, identificador único de campaña, manifiesto privado con alias/UUID/límites/acciones, límite de solicitudes y directorio privado de estado. Sin nombres, rutas de negocio, UUID ni reglas específicos de esta campaña codificados en el motor. Rechazar contexto y entorno incompatibles. `--plan` muestra operaciones, alcance, límites y hash sin escribir; `--apply --confirm-plan` ejecuta exactamente el plan revisado. `--resume` lee el diario persistente y jamás repite una escritura cuyo resultado sea incierto.
- Secuencia común: preflight; alta mediante los motores S03 existentes; inventario exacto; autenticación de las seis identidades; pruebas E2E y matriz de denegaciones; cuotas; ciclo de vida; retirada y borrado exactos; segunda lectura independiente; informe final. Un fallo detiene nuevas escrituras de prueba, pero no omite la contención ni la limpieza. Si una reserva o trabajo sigue pendiente, se cierra el acceso de las identidades de prueba y se reanuda el borrado tras reconciliación verificable.
- `kind`: ejecuta controles de aplicación y fallos/concurrencia con proveedores simulados, sin Cloudflare ni pruebas perimetrales. `hetzner`: añade pruebas por la ruta pública, pruebas públicas mTLS con certificado cliente y verificación de configuración/digests K3s. No sustituir la prueba pública con un túnel interno. Ambos modos comparten motor y catálogo de casos; el perfil determina los controles aplicables. El runner de Chrome existente requiere una adaptación reutilizable para presentar el certificado cliente en un perfil aislado al recorrer GUI/OIDC por Cloudflare; el ejecutor debe comprobarlo en el preflight y destruir el perfil al cerrar.
- Límite **duro de 15 solicitudes E2E de creación/generación con proveedor real** para la campaña Hetzner completa, sumando reintentos, concurrencia, rechazos y ejecuciones reanudadas. Se reserva una plaza antes de cada envío y se registra aunque la respuesta sea ambigua. Las lecturas de aislamiento no consumen plaza, pero tienen una matriz finita. Seis plazas se destinan al recorrido propio de las seis identidades; las nueve restantes cubren, según presupuesto, agotamiento, idempotencia y autorización. Las solicitudes a proveedores simulados en kind tienen un límite independiente explícito en el manifiesto y no consumen presupuesto real. No se repite una escritura tras `202` o timeout sin reconciliar su `Idempotency-Key`/estado. El límite de 15 solicitudes es el único límite de consumo externo de la campaña; no se exige verificar importes monetarios.
- Estado privado: IDs exactos Keycloak/Mongo, órdenes, reservas, contador de solicitudes, hashes de planes, rutas de credenciales, rutas locales de certificado/clave y estado de cada fase. Modo `0700` para directorios y `0600` para archivos; fuera de Git y de los artefactos publicados. Escrituras atómicas y bitácora recuperable. No guardar JWT, contraseñas ni claves en el informe. El informe y el estado privado son objetos distintos.
- Distribución: el checkout de la VM que alberga kind ejecuta ambos modos. Incorporar el motor y sus ficheros versionados necesarios a la allowlist explícita de `scripts/ci/sync-operations-scripts.sh` para poder distribuir el mismo SHA a Hetzner mediante `sync-scripts`; esa copia no ejecuta la campaña ni transporta certificados, credenciales o estado privado. La ejecución efectiva y las conexiones a K3s/Cloudflare se originan en la VM del portátil.
- Informe final `report.json` y `report.md`: cada control lleva ID, entorno, UTC, alias, ruta/acción, esperado, observado, `PASS`/`FAILED`/`BLOCKED`, evidencia redactada y motivo. `SKIPPED` exige una razón de no aplicabilidad: controles perimetrales en kind o fallos inducidos con proveedores reales en Hetzner, cuya cobertura se exige en kind. Separar pruebas de seguridad de comprobaciones funcionales auxiliares; un login o una orden terminada por sí solos no son aprobación de seguridad. Publicar también contador de solicitudes E2E, estado de limpieza, flag y certificado. Solo emitir `PASS` global si pasan aislamiento, cuotas, revocación, borde aplicable, rollback y borrado verificado en sus entornos previstos; cualquier `FAILED`/`BLOCKED` relevante deja `NO-GO`.

### Comandos del ejecutor

La guía [run-s03-campaign.md](run-s03-campaign.md) detalla prerrequisitos, parámetros privados, informe y recuperación. Los comandos se lanzan **desde la VM del portátil** y usan un nombre nuevo por campaña. Primero ejecutar sin `--apply`, revisar `CAMPAIGN_PLAN sha256`, y repetir con `--apply --confirm-plan`:

```bash
./.venv/bin/python -m scripts.security.run_s03_campaign \
  --environment kind --context kind-trust-news --campaign s03-kind-aaaammdd-01 \
  --state-dir secrets/campaigns/s03-kind-aaaammdd-01 \
  --report-dir tests/data/frontend-e2e/artifacts/s03-kind-aaaammdd-01 \
  --provider-mode real --max-real-attempts 9 --max-cost-usd 0.50
```

El ejemplo `kind` refleja la autorización concreta de 0,50 USD para la validación del 05-12-2026; no se convierte en presupuesto por defecto de campañas futuras. Para un proveedor simulado usar `--provider-mode mock --max-mock-attempts 30`. El programa comprueba el proveedor efectivo y no ejecuta `EDGE-*` en kind.

```bash
./.venv/bin/python -m scripts.security.run_s03_campaign \
  --environment hetzner --context default --campaign s03-hetzner-aaaammdd-01 \
  --state-dir secrets/campaigns/s03-hetzner-aaaammdd-01 \
  --report-dir tests/data/frontend-e2e/artifacts/s03-hetzner-aaaammdd-01 \
  --provider-mode real --max-real-attempts 15 --max-cost-usd '<LIMITE_APROBADO>' \
  --cert-file 'secrets/pkis/<certificado>.pem' --key-file 'secrets/pkis/<clave>.pem' \
  --activate-command-file 'secrets/campaigns/<oauth-on>.json' \
  --rollback-command-file 'secrets/campaigns/<oauth-off>.json'
```

Los dos archivos de comandos contienen listas JSON de argumentos para los despliegues versionados ya aprobados; no contienen claves privadas ni ejecutan un shell. `--cleanup-only` con los mismos argumentos reanuda el borrado y la segunda verificación sin repetir pruebas E2E. La distribución versionada se hace con `scripts/ci/sync-operations-scripts.sh`, que incluye ejecutor, puente mTLS, runner Chrome y caso LIGHT, sin copiar `secrets/`.

## 1. Objetivo y límites

Validar el alta y el ciclo de vida de identidades humanas GUI y clientes API OAuth, el aislamiento entre organizaciones, la autorización por acción, las cuotas concurrentes/idempotentes y el contabilización tardía de cuotas. La campaña usa únicamente cuentas/organizaciones desechables y límites explícitos. No reutiliza identidades ni datos de clientes actuales.

Las pruebas se hacen primero en `kind` con proveedores simulados y después en Hetzner/K3s con la ruta pública y los controles efectivos. No se habilita blockchain, no se retira mTLS ni se desactiva el maintenance lock durante el tráfico normal. El certificado cliente debe estar previamente habilitado en Cloudflare; el motor emula clientes que lo presentan y no consulta ni modifica la configuración de Cloudflare. Un túnel interno puede aportar diagnóstico adicional, pero no sustituye las pruebas perimetrales exigidas en `hetzner`.

## 2. Motores y procedimientos existentes

Reutilizar, sin crear rutas de alta paralelas:

- `scripts/security/manage_s03.py`: TUI común para usuarios GUI `TrustNewsWeb`, organizaciones API, integraciones OAuth, límites, rotación, suspensión, reactivación y retirada.
- `scripts/security/provision_s03_gui_user.py`: alta GUI con `TrustNewsWeb`, usuario deshabilitado hasta completar membresía/cuota; dry-run y hash antes de apply.
- `scripts/security/provision_s03_organization.py`: crea organización API y límites iniciales en `s03_organizations`; dry-run/hash/apply.
- `scripts/security/provision_s03_integration.py`: cliente Keycloak `client_credentials`, asociación org/acción/audiencia y cuota propia + de organización; dry-run/hash/apply; secreto en archivo `0600` fuera de Git.
- Los motores actuales permiten `retire` para integraciones, pero no ofrecen borrado completo. Ampliar el módulo de ciclo de vida S03 reutilizando sus clientes Keycloak/Mongo y su patrón plan/hash para deshabilitar, retirar y borrar por ID exacto usuarios, clientes y registros asociados. El mismo motor de limpieza debe servir para otras campañas desechables; no introducir una segunda ruta de alta ni un borrado por prefijo, organización compartida o filtro amplio.
- Contrato de acciones: `api/common/security/integration-routes.json`. Pruebas locales relacionadas: `tests/api/test_s03_integrations.py`, `tests/api/test_s03_security.py`, `tests/api/test_gateway_jwt_claims.py`, `tests/api/test_order_validation_deadline.py`.

La TUI conserva su utilidad para operaciones individuales. En la campaña, el ejecutor invoca las funciones de plan y aplicación de los motores existentes, compara el hash y registra cada resultado; no exige seis altas interactivas. Si esos motores solo exponen CLI, adaptar su lógica compartida a una API interna reutilizable antes de orquestarlos. No mostrar ni copiar secretos OAuth, contraseñas, tokens, UUID internos de Keycloak ni credenciales de operadores a la evidencia pública.

## 3. Diseño de identidades y límites

### 3.1 Inventario cerrado de identidades de la campaña pública

El ejecutor genera UUID de organización nuevos y nombres de identidad desechables derivados del ID de campaña; comprueba colisiones y guarda los IDs exactos creados en su inventario privado. Los alias siguientes describen relaciones, no cadenas obligatorias de código. No reutilizar identidades históricas ni compartir organizaciones con identidades reales.

| Alias | Identidad a crear | Organización | Límite `news_generation` | Propósito |
| --- | --- | --- | ---: | --- |
| `GUI-A1` | Usuario nuevo de `TrustNewsWeb` | `ORG-A` | 1 | Orden propia y acceso cruzado A/B. |
| `GUI-A2` | Usuario nuevo de `TrustNewsWeb` | `ORG-A` | 1 | Orden propia y propiedad entre usuarios de A. |
| `GUI-B1` | Usuario nuevo de `TrustNewsWeb` | `ORG-B` | 1 | Orden propia y acceso cruzado B/A. |
| `INT-A1` | Cliente OAuth nuevo `tnapi-*` | `ORG-A` | 1 | Orden propia, reintento y revocación. |
| `INT-A2` | Cliente OAuth nuevo `tnapi-*` | `ORG-A` | 1 | Orden propia, aislamiento en A y cuota conjunta. |
| `INT-B1` | Cliente OAuth nuevo `tnapi-*` | `ORG-B` | 1 | Orden propia y aislamiento entre organizaciones. |

Los tres usuarios GUI usan `provision_s03_gui_user.py`, límites explícitos de `blockchain_validation=0` y ningún rol administrativo. `GUI-A2` recibe el mismo `org_id` que `GUI-A1`; `GUI-B1` recibe otro. Las organizaciones API `ORG-A` y `ORG-B` tienen topes iniciales de generación 2 y 1, respectivamente, y validación blockchain 0. Se usan los mismos UUID A/B para membresías humanas y asociaciones API, verificando que el alta API no altera las membresías. Cada identidad crea una orden propia dentro de su cuota; las lecturas cruzadas se hacen después. Las integraciones obtienen solo `orders:create`, `orders:read`, `orders:list` y las acciones adicionales de lectura que se prueben. No seleccionar `all`.

El ejecutor verifica `client=TrustNewsWeb`, `state=NEW`, org, límites, `plan_sha256` y ausencia de roles administrativos antes de aplicar cada alta. Lee las contraseñas temporales solo desde archivos privados del motor de provisión, automatiza el cambio obligatorio y el perfil sintético `.invalid` mediante el runner de navegador, y elimina esas credenciales al cerrar. Si el 2FA se declara obligatorio, una cuenta sin segundo factor configurado debe ser rechazada; el ejecutor registra la comprobación y detiene el flujo si no puede completar el requisito sin intervención. No se presenta un login sin 2FA como prueba de seguridad suficiente.

### 3.2 Organizaciones e integraciones API OAuth

Crear dos organizaciones API desechables (`ORG-A`, `ORG-B`) con los límites del inventario y validación blockchain en cero. Crear las tres integraciones nuevas del inventario:

- `INT-A1` y `INT-A2` asociadas a `ORG-A`, con acciones aprobadas de lectura/listado y generación solo si el proveedor está simulado o el gasto unitario está explícitamente aceptado.
- `INT-B1` asociada a `ORG-B`, con el mismo catálogo para contraste cruzado.

Usar un límite de integración de una generación por cliente y los límites de organización A=2, B=1. La validación blockchain queda en cero. Definir expiración corta pero suficiente para la ventana (p. ej. 24 h) y registrar hora UTC. No usar los defaults amplios `9999` de la TUI. Cada `integration_id` del inventario produce el cliente Keycloak `tnapi-<integration_id>`; comprobar el nombre propuesto y la asociación antes de aplicar.

El ejecutor llama al motor de organizaciones y luego al de integraciones con los mismos datos del manifiesto, obtiene cada plan `READY`, verifica estado/hash/límites y aplica con el contexto y hash confirmados. Usa límites de integración `news_generation=1`, `blockchain_validation=0`, topes organizativos acordados y expiración corta suficiente para la ventana. Comprueba asociación y cuotas antes de emitir tokens; el cliente permanece deshabilitado hasta completar la persistencia. Los secretos se leen del archivo privado `0600` que crea el motor, sin copiarlos a Hetzner ni al informe.

## 4. Certificado mTLS exclusivo para la prueba pública

1. **Única intervención manual de campaña:** generar un par de claves nuevo y un certificado cliente Cloudflare exclusivo para `assermetry.com`, distinto del administrativo, y depositar ambos en `secrets/pkis/` de la VM ejecutora. Directorio `0700`, clave `0600`. Una clave privada sola no es credencial mTLS. No entregar contenido de clave por prompt, chat, CI, ConfigMap ni commit: el ejecutor pide solamente las rutas locales y valida que certificado y clave correspondan.
2. El ejecutor no usa API ni token de Cloudflare. El certificado debe estar habilitado previamente para el hostname y las reglas vigentes; el motor no las lee ni las modifica.
3. Antes de crear órdenes, el ejecutor hace peticiones HTTPS de solo lectura a `/gui/`, `/backend/orders/list`, rutas administrativas y recursos no públicos: sin certificado deben quedar bloqueadas por la regla prevista; con certificado deben superar mTLS y llegar a la autenticación de aplicación, sin obtener permisos extra. Registra estado HTTP y cabeceras públicas disponibles; no atribuye un rechazo a una regla concreta de Cloudflare. También verifica métodos inesperados, redirecciones y TLS servido según el contrato del borde.
4. En `finally` y al reanudar, elimina identidades y recursos de aplicación de la campaña y revierte OAuth. No revoca ni altera el certificado: su ciclo de vida y la configuración de Cloudflare son responsabilidad del operador.

## 5. Activación temporal de OAuth API en Hetzner

El overlay `k8s/s03/runtime/overlays/prod/kustomization.yaml` documenta `S03_INTEGRATIONS_ENABLED=false`; el valor vivo se relee al comenzar. El flag permanece apagado durante la preparación y solo se enciende para la ventana OAuth, con `BLOCKCHAIN_ENABLED=false`.

El ejecutor automatizará la operación de ventana con credenciales operativas ya autorizadas para esa ejecución:

1. Verifica backups actuales de MongoDB y PostgreSQL (checksum, integridad, destino y ensayo de restauración disponible), SHA, imágenes/digests, réplicas, flags y rollback. La evidencia histórica del 29-11 no sustituye este preflight.
2. Exige dos candidatos versionados, revisados y aprobados antes de `--apply`: uno con OAuth `true` y otro con `false`, mismos controles de seguridad y `BLOCKCHAIN_ENABLED=false`. Comprueba los SHA, las diferencias previstas y que las imágenes incluyen el motor OAuth. El script no crea commits, no hace push, no ejecuta `kubectl edit` ni aplica parches manuales.
3. Crea identidades y organizaciones con cuotas acotadas mientras el flag sigue apagado. Lanza mediante la API/CLI del pipeline el despliegue del candidato `true` con `PIPELINE_ACTION=deploy`, `PROFILE=apis-frontend-prod`, `BLOCKCHAIN_ENABLED=OFF`; no despliega blockchain. Si no existe un candidato aprobado o acceso autorizado al pipeline, termina `BLOCKED` antes del tráfico OAuth.
4. Comprueba ConfigMap y entorno efectivo de Gateway/destinatarios, readiness y `imageID`/digest contra el SHA esperado. Solo entonces abre la fase E2E pública por el certificado de prueba. Cualquier divergencia detiene escrituras nuevas e inicia rollback.
5. Al terminar o fallar, lanza el candidato versionado `false`, comprueba `S03_INTEGRATIONS_ENABLED=false` en ConfigMap/pods y la denegación de nuevas llamadas API de integración; verifica que GUI y `BLOCKCHAIN_ENABLED=false` siguen correctos. Registra `ROLLBACK-01=FAILED` si el retorno no queda demostrado.

La activación no convierte el servicio en GO para clientes. No cambiar `KEYCLOAK_ALLOWED_CLIENT_IDS`, `TrustNewsWeb` ni las reglas Cloudflare ajenas a la autorización del certificado de prueba; no retirar mTLS. La disponibilidad de candidatos y permisos es una puerta automática verificable, no un paso manual que el informe pueda omitir.

## 6. Matriz de pruebas y evidencias

| ID | Prueba | Ejecución aislada | Esperado | Evidencia mínima |
| --- | --- | --- | --- | --- |
| SETUP-01 | Contexto/candidato | Registrar contexto, versión K3s, SHA aprobado, imageID/digests, flags y readiness. | Contexto `default`, candidato uniforme, Blockchain OFF. | Extracto redacted de `kubectl`, UTC y SHA/digests. |
| SETUP-02 | Backup y plan | Comprobar checksum/gzip, dry-run restauración, estado de lock y rollback. | Backups válidos; destinos correctos; rollback documentado. | Manifiestos/checksums redactados, salida dry-run, operador/ventana. |
| EDGE-01 | Certificado mTLS de prueba (solo Hetzner) | Probar rutas públicas sin y con el certificado exclusivo; correlacionar regla Cloudflare por API. | Sin certificado bloqueado por la regla prevista; con certificado llega a autenticación de aplicación; admin conserva su puerta propia. | Estados HTTP, hora, regla y huella redactada. |
| EDGE-02 | Borde público (solo Hetzner) | Probar rutas no públicas, métodos inesperados, redirecciones y TLS desde la VM externa; comprobar reglas antes/después. | Denegaciones atribuibles al control esperado, sin bypass ni cambio de reglas ajenas. | Códigos, `cf-ray`, evento/regla, instantáneas sanitizadas. |
| ID-01 | Alta GUI A1/A2/B1 | Crear tres usuarios mediante el motor existente con límites del inventario. | `TrustNewsWeb`, membresía/cuota activa, A1/A2 misma org, B1 otra, sin rol admin. | Estado y límites con alias; no username/email/secret. |
| ID-02 | GUI propio | A1, A2 y B1 autentican, crean una orden propia, listan y abren solo las suyas. | Cada usuario accede a sus datos, sin rol admin ni `trust-read-all`; cuotas propias coherentes. | Método, ruta, status, alias y orden pseudónima. |
| ISO-01 | GUI entre organizaciones | A consulta/lista/referencia conocida de B; repetir B→A. | 403 o respuesta sin dato ajeno según contrato S03. | Request ID/UTC, status y cuerpo redactado. |
| ISO-02 | GUI misma organización | A1 consulta orden de A2 y A2 consulta orden de A1, incluidos detalle/eventos y listados. | Denegación y ausencia de metadatos ajenos conforme a propiedad S03; sin reasignar propietario legacy. | Alias, recurso desechable, status/contrato. |
| ORG-01 | Organización API | Crear ORG-A/B con límites bajos; verificar consumed/reserved en cero. | Estado activo, IDs distintos, reservas/consumo cero. | Alias, hash de plan, límites/contadores no secretos. |
| OAUTH-01 | Emisión y recorrido propio | Solicitar token por cada cliente; cada uno crea una orden LIGHT y lee su detalle/eventos. | Token con issuer/audience/azp/sub esperados; solo acceso propio y cuota correcta. | Verificación local de claims permitidos, estados y alias; sin JWT completo. |
| OAUTH-02 | Token/acción inválidos | Token ausente, secreto incorrecto, token vencido/firmado inválido, audiencia o `azp` incorrectos; acción no concedida. | 401/403, sin crear orden ni reservar cuota. | Caso, status, correlation ID, contadores antes/después. |
| OAUTH-03 | TrustNewsApi heredado | Intentar token de `TrustNewsApi` como integración. | Denegado como actor integration. | Status y contador sin cambio; nunca almacenar token. |
| OAUTH-04 | Administración | Integración intenta ruta/acción administrativa o rol humano. | Denegado. | Ruta/acción, status, sin claims sensibles. |
| OAUTH-05 | Suplantación y bypass | Alterar `org_id`, propietario, cliente y cabeceras internas; llamar directamente al servicio si es alcanzable; intercambiar secretos A1/A2. | Toda suplantación denegada antes de trabajo/coste, sin fuga de metadatos. | Matriz de vectores, estados y contadores antes/después. |
| ISO-03 | OAuth propio/cruzado | A1 lee su orden; A2 lee orden de A1; B1 lee órdenes A/B; probar eventos/validaciones/listado/estadísticas disponibles. | Solo propietario/organización autorizados; sin metadatos cruzados. | Matriz alias×recurso×status y resultado redactado. |
| ISO-04 | Cruce humano/OAuth | Cada usuario intenta leer órdenes de integraciones de su org y viceversa; repetir entre A/B. | Solo accesos explícitamente autorizados por política, sin convertir la pertenencia a org en propiedad de otra identidad. | Actor, propietario, acción, status y cuerpo redactado. |
| QUOTA-01 | Agotamiento por integración | A1 consume su única generación; segunda generación. | Primera según política; segunda rechazada antes de trabajo/coste. | consumed/reserved antes/después y contador de llamadas provider mock. |
| QUOTA-02 | Agotamiento organizativo | A1/A2 consumen conjuntamente el límite ORG-A. | No se supera tope organizativo aunque cada integración tenga capacidad propia. | Snapshots de organización e integraciones antes/después. |
| QUOTA-03 | Idempotencia | Repetir mismo body y `Idempotency-Key`; luego mismo key con body distinto. | Reintento idéntico no duplica cobro/trabajo; body distinto devuelve 409. | Hash del body, alias de key (no valor si se considera sensible), operation ledger, cobros/llamadas. |
| QUOTA-04 | Concurrencia | En kind/mock, lanzar N solicitudes simultáneas justo bajo/sobre límite, dentro del límite simulado; en Hetzner solo si el proveedor no puede iniciar gasto externo y contando cada envío en las 15 plazas reales. | Reservas atómicas; total no supera límites; sin doble consumo. | N, resultados por request, contadores/reservas y eventos Kafka. |
| COST-01 | Fallo después de reservar | Provocar timeout/error controlado tras reserva, reintentar/reconciliar. | Reserva liberada o consumida una sola vez; sin fuga/doble cargo. | Estado de operación, reserved/consumed y llamadas provider. |
| COST-02 | Respuesta tardía/cierre | Simular proveedor lento y deadline de orden; medir si cancela o termina tarea externa. | Resultado final no cambia tras deadline; coste remanente medido y acotado. | Timeline UTC, provider mock calls/cost units, status y cuota. |
| LIFE-01 | Rotación | Rotar secreto de INT-A1 y probar credencial nueva/anterior. | Nueva credencial funciona; anterior rechazada tras ventana de rotación. | Estados de operación y status HTTP; no secreto/token. |
| LIFE-02 | Suspensión/revocación | Suspender INT-A1; probar token ya emitido y token nuevo durante vigencia JWT. | Asociación suspensa rechazada por Gateway/destinatario inmediatamente conforme al mecanismo de consulta/caché; cliente Keycloak deshabilitado. | Tiempos, status, estado sin PII y prueba token antiguo redacted. |
| LIFE-03 | Reactivar/retirar/expirar | Reactivar solo estado elegible; retirar; probar después de `expires_at`. | Reactivación requiere configuración coherente; retirado/expirado permanece denegado. | Plan hashes, estados y status por operación. |
| GUI-REG-01 | Seguridad de sesión GUI | Con OAuth temporalmente enabled, ejecutar login, refresh, logout, cierre de sesión, sesión antigua y acceso de otro usuario; verificar 2FA si es obligatorio. | Sesiones inválidas rechazadas, sin roles elevados ni acceso cruzado. | Estados y tiempos de sesión redactados; sin cookies. |
| CLEAN-01 | Borrado de identidades | El ejecutor reconcilia reservas, deshabilita/retira y elimina por ID exacto los tres usuarios GUI y tres clientes OAuth; borra sus membresías, cuotas y asociaciones. | Cero identidades y registros de prueba; sesiones/JWT previos denegados; sin alterar identidades reales. | Inventario previo, segunda lectura de ausencia por ID y contadores redactados. |
| CLEAN-02 | Borrado del entorno | El ejecutor elimina las dos organizaciones vacías, credenciales privadas y recursos temporales; en Hetzner restaura reglas, revoca certificado y prueba rechazo. | Cero orgs/configuración temporal/credenciales activas; reglas generales intactas. | Ausencia verificada y comparación de reglas/estado de certificado. |
| ROLLBACK-01 | Flag OFF | Volver a desplegar flag `false`; verificar en ConfigMap/Gateway/destinatarios. | Nuevas llamadas OAuth denegadas; GUI no afectada; Blockchain OFF. | SHA/digests, env efectivo, readiness, pruebas smoke y hora. |

### Reglas de gasto y parada

- La fase Hetzner no inicia escrituras hasta verificar el tope de 15 solicitudes E2E y un método para reconciliar cada solicitud. El preflight inicial usa cero generación; el recorrido posterior puede usar hasta seis órdenes propias con coste potencial, más los intentos de seguridad que quepan en el límite y presupuesto.
- Si una solicitud denegada incrementa cuota, lanza trabajo externo o escribe un recurso cruzado, parar de inmediato y preservar logs/estado antes de seguir.
- Si aparecen reservas pendientes, no suspender/retirar hasta reconciliarlas; el motor ya falla cerrado en esas operaciones.
- No ejecutar cargas concurrentes contra proveedores reales. Concurrencia y fallos inducidos se prueban con mocks en kind y se marcan `SKIPPED` con razón en Hetzner si no existe un simulador seguro; su `PASS` de kind se exige para la cobertura global.
- No adjuntar tokens, secretos, contraseñas, client UUID de Keycloak, emails ni datos personales a la evidencia.

## 7. Borrado obligatorio antes del cierre

El inventario privado relaciona cada alias con UUID de usuario/cliente Keycloak, `org_id`, claves de membresía/cuota, asociación, `order_id`, IDs de eventos/validaciones, operaciones de cuota, rutas privadas y, en Hetzner, ID exacto del certificado y regla Cloudflare. Antes de crear la primera identidad, `--plan` debe mostrar el grafo de recursos que podrá borrar y demostrar que existen las operaciones de eliminación y verificación. Si no puede demostrarlo, la fase de alta termina `BLOCKED`.

1. El ejecutor detiene nuevos envíos y comprueba por los IDs de campaña que no quedan trabajos ni reservas pendientes. Reconciliación usa el ledger existente y no repite ninguna petición de generación cuyo resultado sea incierto. Conserva solo evidencia redactada.
2. Deshabilita los tres usuarios GUI y retira las tres integraciones con el motor S03, usando plan/hash. Verifica rechazo de sesiones y JWT previamente emitidos, además de nuevos tokens. Si una baja falla, mantiene cerrada la exposición pública de la campaña y prosigue con las operaciones seguras de contención.
3. Borra por IDs exactos los seis principales Keycloak, sus tres membresías y cuotas humanas, tres asociaciones OAuth y sus cuotas dentro de `s03_organizations`. Borra las órdenes sintéticas de la campaña y sus documentos de eventos/validaciones en MongoDB, después de comprobar que terminaron y que no hay trabajadores que puedan recrearlas. Elimina las dos organizaciones desechables solo cuando están vacías. Nunca toca `TrustNewsWeb`, `TrustNewsApi`, cuentas reales, organizaciones compartidas ni documentos que no aparezcan en el inventario de la campaña.
4. Una segunda lectura independiente verifica ausencia por cada ID en Keycloak y MongoDB, cero reservas y cero recursos sintéticos asociados. Borra archivos privados de credenciales y tokens temporales. En Hetzner restaura la regla Cloudflare, revoca por ID exacto el certificado de prueba, comprueba su rechazo y devuelve el flag OAuth a `false` mediante el candidato versionado. Las claves privadas se eliminan del ejecutor después de confirmar la revocación.
5. El ejecutor registra expresamente cualquier rastro no borrable por ID en sistemas compartidos, incluidos mensajes Kafka ya publicados, logs, backups o facturación externa, con política de retención y fecha esperada de expiración. No borra topics compartidos ni altera backups por una campaña. Si el requisito de cierre exige ausencia física inmediata también en esos sistemas, `CLEAN-02=BLOCKED` hasta disponer de una infraestructura aislada con eliminación completa demostrable.

Si cualquier borrado o verificación falla, el informe marca `FAILED`, la campaña queda **incompleta**, los accesos permanecen deshabilitados y `--resume` retoma la limpieza desde el diario privado sin crear identidades nuevas ni repetir órdenes.

## 8. Paquete de evidencias

Por cada caso, el motor guarda ID de prueba, timestamp UTC, entorno/contexto, SHA/digests, flags efectivos, alias de organización/identidad, acción/ruta, código HTTP, correlation ID, esperado/observado, contadores de reserva/consumo antes/después y número de solicitudes al proveedor. El resultado individual es `PASS`, `FAILED` o `BLOCKED`; `SKIPPED` requiere una razón de no aplicabilidad y una cobertura equivalente en el entorno previsto cuando corresponda. Los fallos conservan logs y eventos Kafka sanitizados. Los datos Cloudflare registran regla/estado/evento y ventana, sin cookies, tokens, clave privada, IP ni datos de cuenta. El informe separa controles de seguridad de pasos funcionales auxiliares y explica cada `FAILED`/`BLOCKED` sin sustituirlo por una media de checks aprobados.

Resumen por organización: límites, consumido, reservado, número de integraciones y estados. Resumen por integración: acciones, expiración, límites, consumido/reservado y estado. Los alias deben ser `ORG-A`, `ORG-B`, `INT-A1`, etc.; no incluir IDs técnicos ni credenciales en el informe final.

## 9. Resumen de situación basado en evidencias compartidas

| Área | Evidencia comunicada por el operador | Estado para el plan |
| --- | --- | --- |
| Runtime K3s | Nodo `trust-news-prod`, K3s `v1.34.5+k3s1`; cargas principales con tag `3390edb`; 27 Pods Ready reportados. | Usar como baseline observado; capturar SHA/digests al abrir ventana. |
| Flags actuales | `BLOCKCHAIN_ENABLED=false`, `S03_INTEGRATIONS_ENABLED=false`, Gateway docs false, deadline 30; News Handler Kafka SSL. | OAuth API inicia apagado; preparar identidades antes de ventana. |
| OAuth | Overlay productivo fija `S03_INTEGRATIONS_ENABLED=false`; implementación exige clientes nuevos `tnapi-*` y `client_credentials`. | No se ha aceptado E2E OAuth en Hetzner. La activación temporal requiere rollout versionado. |
| Identidad y aislamiento | No se compartieron ejecuciones de nuevas cuentas/organizaciones ni matriz OAuth cross-org de esta campaña. | Pendiente; comenzar con altas de prueba y dry-runs revisados. |
| Kafka/red | `KAFKA_SSL_CLIENT_AUTH=none`; no hay NetworkPolicies declaradas. | TLS no basta para acreditar identidad/segmentación; ACL/topic y política de red son gate/hallazgo de la campaña. |
| Cuotas | No se han compartido resultados de concurrencia/idempotencia para OAuth; Blockchain se mantiene OFF. | Pendiente; mocks primero, límites pequeños y blockchain validation cero. |
| Backup | Backups MongoDB `newsdb` y PostgreSQL `keycloak` del 29-11 pasan SHA-256, gzip y dry-run de destino. El operador marcó la copia externa OK. | Salvaguarda declarada; no equivale a restauración real probada. |
| Cloudflare/ingress | Maintenance lock Disabled según captura; gate mTLS temporal y bloqueos de rutas/métodos activos; endpoints anónimos probados devuelven 403. | Conservar el gate; las pruebas HTTP deben usar cliente de test autorizado o canal interno acordado. |
| Script diagnóstico | Script de solo lectura instalado y ejecutado; ConfigMaps/RBAC/CronJobs corregidos en informe final. | Inventario base disponible para adjuntar a la campaña. |

## 10. Criterio de cierre

No emitir GO solo por pruebas unitarias, login correcto, orden terminada o activación del flag. Cierre exige todos los controles de seguridad P0/P1 acordados en `PASS`, cero acceso cruzado, límites de cuotas coherentes, revocación verificada con JWT ya emitido, sesiones GUI seguras, rollback de flag demostrado, **borrado por ID y segunda verificación de las seis identidades, dos organizaciones y recursos de aplicación asociados**, revocación del certificado de prueba y evidencias ligadas a SHA/digests concretos. El límite de 15 intentos reales es también un gate. Cualquier `FAILED` o `BLOCKED` relevante produce `NO-GO`; residuos de Kafka/logs/backups se declaran de forma explícita conforme al apartado 7.

## 11. Resultados de la campaña aislada en kind

**Ejecución:** 29-11-2026, entorno local `kind-trust-news`, Kubernetes `v1.29.2`. No se ejecutaron cambios en Hetzner/K3s. `S03_ENABLED=true`, `S03_INTEGRATIONS_ENABLED=true` y `BLOCKCHAIN_ENABLED=false`; los deployments de APIs estaban Ready antes de la prueba.

### Entidades temporales creadas

| Alias | ID de aplicación | Organización | Cuota de generación | Resultado final |
| --- | --- | --- | ---: | --- |
| ORG-A | `7fde92d4-b75f-4bdb-baa5-36fbd1bc49c7` | — | 1 | Activa; 1 consumida, 0 reservadas |
| ORG-B | `d723d795-fbb7-49ac-a8cf-d4eba7cbcf48` | — | 0 | Activa; 0 consumidas, 0 reservadas |
| GUI-A | `kind-pentest-gui-a` | ORG-A | 0 | Activa; membresía/cuota activa; sin roles administrativos |
| GUI-B | `kind-pentest-gui-b` | ORG-B | 0 | Activa; membresía/cuota activa; sin roles administrativos |
| INT-A1 | `kind-pentest-a1` | ORG-A | 1 | Retirada; 1 consumida |
| INT-A2 | `kind-pentest-a2` | ORG-A | 1 | Retirada; 0 consumidas |
| INT-B1 | `kind-pentest-b1` | ORG-B | 0 | Retirada; 0 consumidas |

Las dos cuentas GUI se crearon con `provision_s03_gui_user.py`, plan/hash revisado, `TrustNewsWeb`, membresía activa, cuota 0/0 y contraseña temporal de cambio obligatorio. Los archivos `secrets/clients/gui-kind-pentest-gui-a.json` y `secrets/clients/gui-kind-pentest-gui-b.json` tienen modo 0600 y están ignorados por Git; no se copiaron a la evidencia. No se probó login de navegador. Las tres integraciones se crearon con el motor `provision_s03_integration.py`, plan/hash revisado, expiración de seis horas, acciones `orders:create`, `orders:list`, `orders:read` y `events:read`, y cuota blockchain cero. Las organizaciones se crearon con `provision_s03_organization.py`, límites iniciales registrados a cero de consumo/reserva. Las dos organizaciones preexistentes no se modificaron. Los tres clientes se retiraron con el mismo motor; Keycloak rechazó emitir nuevos tokens después de la retirada. Se borraron los tres archivos locales de secreto OAuth. Las organizaciones permanecen como registros activos sin clientes OAuth activos asociados; no existe limpieza automática de organizaciones en el motor usado.

### Matriz observada

| Caso | Resultado | Evidencia redacted |
| --- | --- | --- |
| Suites enfocadas S03/GUI/órdenes | PASS | 37 pruebas, 2 avisos deprecados; 3,19 s |
| OAuth `client_credentials` INT-A1/A2/B1 | PASS | Token emitido; claims `azp`, `sub` y audience aceptados por Gateway; tokens no guardados en evidencia |
| Alta humana GUI-A/GUI-B | PASS parcial | Motor existente; usuarios enabled, membresías y cuotas activas 0/0, `TrustNewsWeb`; archivos privados modo 0600 |
| Secreto incorrecto | PASS | Keycloak rechazó la emisión |
| Listado y ruta administrativa | PASS | Tres listados HTTP 200; ruta administrativa denegada |
| Orden LIGHT de control | PASS | Una orden real HTTP 202; estado final `VALIDATED`; una aserción |
| Lectura de la propia orden | PASS | INT-A1 HTTP 200; eventos HTTP 200 |
| Lectura desde otra integración de la misma organización | PASS | INT-A2 HTTP 403 |
| Lectura desde otra organización | PASS | INT-B1 HTTP 403; eventos HTTP 403 |
| Cuotas después de la orden | PASS parcial | ORG-A 1/1 consumida, 0 reservada; INT-A1 1/1; INT-A2 0/1; ORG-B e INT-B1 0/0 |
| Retirada/revocación | PASS | Los tres clientes quedaron retirados y falló la emisión de tokens nuevos |
| Estado del clúster tras la prueba | PASS parcial | APIs Ready en la comprobación posterior; no se conservó un baseline de reinicios para atribuir deltas |

Se ejecutó **una orden con posibilidad de coste real**, muy por debajo del máximo autorizado de 15. No se reintentó ninguna escritura tras obtener HTTP 202; la idempotencia en HTTP, el rechazo 429 de cuota agotada y la concurrencia no se volvieron a probar en vivo para evitar llamadas adicionales. Estas propiedades cuentan aquí con las pruebas automatizadas existentes, no con una nueva comprobación E2E en esta campaña.

### Uso y coste

- Generación: OpenRouter `openai/gpt-5-nano`, 1 aserción, 3.694 tokens de entrada y 3.939 de salida.
- Validación: tres invocaciones OpenRouter `qwen/qwen3-30b-a3b-instruct-2507`, suma 14.417 tokens de entrada y 1.099 de salida.
- A las tarifas publicadas consultadas el 29-11-2026, el subtotal estimado de esos tokens es **USD 0,00267**: GPT-5 Nano a USD 0,05/M entrada y USD 0,40/M salida ([OpenRouter](https://openrouter.ai/openai/gpt-5-nano)); Qwen3 30B A3B Instruct 2507 a USD 0,04815/M entrada y USD 0,1931/M salida ([OpenRouter pricing](https://openrouter.ai/qwen/qwen3-30b-a3b-instruct-2507/pricing)). Es una estimación basada en tokens y tarifas públicas, no un importe de factura.
- También se usó el proveedor de búsqueda Exa en validación. El registro de esta orden no devolvió coste monetario observado para búsqueda; el coste total facturado de la campaña queda **desconocido** y debe cotejarse en el panel del proveedor. No sumar USD 0,00267 como si fuera el coste total.

### Límites de esta evidencia y siguientes pasos

Esta campaña demuestra aislamiento OAuth E2E entre dos organizaciones y entre dos integraciones de una misma organización en kind, emisión/revocación de credenciales nuevas, denegación de administración, altas humanas vía motor existente y consumo dentro de los límites observados. No demuestra autenticación humana GUI/login/refresh en navegador, denegación HTTP de una petición una vez agotada la cuota, replay/idempotencia E2E, concurrencia, caída después de reserva, coste de búsqueda facturado, revocación de un JWT previamente emitido, reconciliación Kafka en Hetzner, ni aceptación de producción. El antecedente local 27/27 con claims sintéticos sigue siendo evidencia histórica separada.

**Conclusión:** PASS parcial para el subconjunto OAuth/aislamiento/cuota consumida y creación de usuarios en kind, con una orden real y coste LLM estimado de USD 0,00267 más búsqueda de coste no observado. Campaña global y Hetzner siguen abiertos; no emitir GO para clientes ni cambiar el estado del overlay productivo.

## 12. Prueba de usuario humano en navegador (kind)

**Ejecución:** 29-11-2026, Chrome real mediante el motor CDP ya existente `tests/frontend/e2e/ui-smoke-test.js`, sobre el Ingress local de `kind-trust-news` (port-forward a `127.0.0.1:7443`). Sin cambios de código ni despliegues en Hetzner. Se creó una cuenta humana temporal de escritura en ORG-A y se reutilizó GUI-B como usuario lector de ORG-B. Se completó el cambio de contraseña obligatorio y el formulario de perfil Keycloak con datos sintéticos `.invalid`; no se guardaron datos de acceso en este informe.

| Caso | Observado | Resultado |
| --- | --- | --- |
| Login humano GUI-A en Chrome | Login interactivo, redirección a `/gui/`, sesión autenticada; `IS_ADMIN=false`, `CAN_VIEW_ALL_ORDERS=false` | PASS |
| Flujo de primer acceso | Keycloak pidió cambio de contraseña y completar perfil antes de volver a la GUI | PASS tras completar el flujo; registrar como requisito operativo del alta |
| GUI-A crea orden LIGHT | Una orden; estado final `VALIDATED`; 1 aserción, 3 validaciones, 0 validadores pendientes | PASS |
| E2E visual/responsive | Caso `synthetic-light-01`; 26 checks en el informe: 25 `PASS`, 1 marca de estado terminal `VALIDATED`, 0 `FAIL`; viewport móvil 390×844 sin overflow; cero errores HTTP inesperados, de red o consola | PASS |
| Login humano GUI-B en Chrome | Sesión autenticada, `IS_ADMIN=false`, `CAN_VIEW_ALL_ORDERS=false`; listado propio vacío | PASS |
| GUI-B lee la orden de GUI-A | Detalle y eventos de la orden ajena respondieron HTTP 403, sin mostrar el cuerpo | PASS, aislamiento entre organizaciones |

El informe automatizado y capturas están en `tests/data/frontend-e2e/artifacts/kind-browser-writer-20261129/` (informe `report.json`, run `kind-browser-writer-20261129`). Contiene el ID técnico de la orden y debe tratarse como evidencia interna; este documento lo omite. El informe registra commit `e79a982f51200483dd77f725f1471575e074d034` con árbol de trabajo dirty, por lo que la evidencia describe este checkout y no una release limpia. La advertencia de Alpine observada no fue un error de consola ni hizo fallar el escenario.

### Hallazgo: cuota humana no consumida por orden LIGHT

La cuenta GUI-A de esta prueba tenía límite `news_generation=1`. El inventario posterior mostró el contador consumido en cero pese a que la orden llegó a `VALIDATED`. El usuario de GUI-B permaneció en 0/0. La inspección del flujo actual de `api/news-handler/main.py` explica el resultado: `publish_new` solo comprueba la cuota para actores humanos; el incremento de `news_generation` se hace en `assertions_generated` dentro del flujo BLOCKCHAIN, mientras que el modo LIGHT retorna antes de esa sección. Por tanto, una cuenta humana con cuota positiva puede completar órdenes LIGHT sin reflejar consumo y potencialmente repetirlas más allá del límite. Es un hallazgo reproducido en kind y respaldado por el flujo de código; **no** se envió una segunda orden para medir el abuso.

**Severidad provisional: alta para control de gasto/cuotas**. Requiere corregir el motor de ejecución compartido y probar atomicidad/idempotencia en todos los modos antes de habilitar uso con cuotas humanas reales. No se ha modificado código en esta campaña.

### Consumo y límites de la campaña browser

- Esta parte añadió **una sola orden con coste externo potencial**; total acumulado observado entre la prueba OAuth previa y navegador: dos órdenes, por debajo del máximo autorizado de 10 para la campaña solicitada.
- Tokens registrados para la orden de navegador: generación OpenRouter `openai/gpt-5-nano`, 3.694 de entrada y 5.014 de salida; validación `qwen/qwen3-30b-a3b-instruct-2507`, 12.182 de entrada y 800 de salida. Con las tarifas públicas citadas en §9, subtotal LLM estimado **USD 0,00293** para esta orden. No equivale a factura y excluye la búsqueda; el coste facturado total sigue desconocido.
- Las cuentas GUI-A, GUI-B y el usuario escritor adicional de prueba permanecen habilitados en kind. No se muestran ni se copian contraseñas al informe. Los archivos locales de credenciales están fuera de Git, con permisos privados; la limpieza/revocación de las cuentas humanas queda pendiente.
- El port-forward de Ingress usado por Chrome se cerró al finalizar. No se probó cuota agotada vía HTTP, refresh/logout, concurrencia, coste real facturado de búsqueda, ni Hetzner.

**Conclusión actualizada:** PASS para login de usuario humano, flujo de creación LIGHT en browser, visualización propia y denegación cross-org en kind. **NO-GO para cuotas humanas LIGHT** hasta resolver el consumo no contabilizado y verificar con una prueba acotada. La aceptación global, la limpieza de identidades y Hetzner siguen pendientes.
