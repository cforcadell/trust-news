# Plan de pruebas aisladas — identidad, OAuth, organizaciones y costes

**Fecha:** 29-11-2026
**Entornos:** plan objetivo Hetzner/K3s (`default`) y ejecución previa local en `kind-trust-news`.
**Estado:** ejecución parcial completada en kind el 29-11-2026; Hetzner/K3s sigue pendiente. Los clientes OAuth de prueba se retiraron y sus credenciales locales se eliminaron. Permanecen dos usuarios humanos de prueba `TrustNewsWeb`, activos, sin rol administrativo y con cuotas 0/0; sus contraseñas temporales están únicamente en archivos privados 0600.

## 1. Objetivo y límites

Validar el alta y el ciclo de vida de identidades humanas GUI y clientes API OAuth, el aislamiento entre organizaciones, la autorización por acción, las cuotas concurrentes/idempotentes y el comportamiento de costes tardíos. La campaña usa únicamente cuentas/organizaciones desechables y límites explícitos. No reutiliza identidades ni datos de clientes actuales.

Las pruebas se hacen primero en `kind` con proveedores simulados. Hetzner se usa después para el subconjunto que requiere Keycloak, MongoDB, Kafka, ingress y configuración efectiva de K3s. No se habilita blockchain, no se retira mTLS ni se desactiva el maintenance lock durante el tráfico normal. La puerta temporal mTLS está activa según la captura aportada; las llamadas HTTP externas necesitan un certificado de prueba autorizado. Alternativamente, ejecutar la prueba funcional desde un túnel interno aprobado, sin cambiar la ruta pública.

## 2. Motores y procedimientos existentes

Reutilizar, sin crear rutas de alta paralelas:

- `scripts/security/manage_s03.py`: TUI común para usuarios GUI `TrustNewsWeb`, organizaciones API, integraciones OAuth, límites, rotación, suspensión, reactivación y retirada.
- `scripts/security/provision_s03_gui_user.py`: alta GUI con `TrustNewsWeb`, usuario deshabilitado hasta completar membresía/cuota; dry-run y hash antes de apply.
- `scripts/security/provision_s03_organization.py`: crea organización API y límites iniciales en `s03_organizations`; dry-run/hash/apply.
- `scripts/security/provision_s03_integration.py`: cliente Keycloak `client_credentials`, asociación org/acción/audiencia y cuota propia + de organización; dry-run/hash/apply; secreto en archivo `0600` fuera de Git.
- Contrato de acciones: `api/common/security/integration-routes.json`. Pruebas locales relacionadas: `tests/api/test_s03_integrations.py`, `tests/api/test_s03_security.py`, `tests/api/test_gateway_jwt_claims.py`, `tests/api/test_order_validation_deadline.py`.

La TUI es el camino preferido para altas de prueba porque comparte el contexto elegido y muestra planes antes de escribir. Las altas CLI también son válidas si se ejecuta primero el dry-run y se aplica usando exactamente los campos y `plan_sha256` revisados. No mostrar ni copiar secretos OAuth, contraseñas, tokens, UUID internos de Keycloak ni credenciales de operadores a la evidencia.

## 3. Diseño de identidades y límites

### 3.1 Identidades GUI

Crear dos usuarios humanos desechables mediante `provision_s03_gui_user.py`, ambos con `TrustNewsWeb`, con límites bajos y explícitos. Si se quiere aislar también acceso entre usuarios de una misma organización, crear un tercer usuario asignado al `org_id` de GUI compartido mediante el argumento existente `--org-id`. El primer par debe representar organizaciones distintas. No asignar roles administrativos.

Alta por TUI:

```bash
cd ~/trust-news
"$HOME/trust-news-ops-venv/bin/python" -m scripts.security.manage_s03
```

Elegir **Web users — TrustNewsWeb → Create user**. Para cada alta, revisar `client=TrustNewsWeb`, `state=NEW`, org de prueba, ambos límites, `plan_sha256` y ausencia de roles administrativos. Aplicar cada alta por separado con la confirmación que solicite el motor. Entregar la contraseña temporal al operador de pruebas por canal privado; no incluirla en la bitácora.

### 3.2 Organizaciones e integraciones API OAuth

Crear dos organizaciones API desechables (`ORG-A`, `ORG-B`) con límites de generación pequeños, por ejemplo dos operaciones cada una y validación blockchain en cero. Crear tres integraciones nuevas:

- `INT-A1` y `INT-A2` asociadas a `ORG-A`, con acciones aprobadas de lectura/listado y generación solo si el proveedor está simulado o el gasto unitario está explícitamente aceptado.
- `INT-B1` asociada a `ORG-B`, con el mismo catálogo para contraste cruzado.

Usar un límite de integración de una generación por cliente y un límite de organización de dos para la campaña básica. La validación blockchain queda en cero. Definir expiración corta pero suficiente para la ventana (p. ej. 24 h) y registrar hora UTC. No usar los defaults amplios `9999` de la TUI.

Por TUI, usar **API integrations — OAuth → Create organization** para organizaciones, y luego **Create integration** para clientes. Si se usa CLI, el patrón es:

```bash
cd ~/trust-news
"$HOME/trust-news-ops-venv/bin/python" -m scripts.security.provision_s03_organization \
  --context default --org-id '<UUID-API-A>' \
  --news-generation-limit 2 --blockchain-validation-limit 0
```

Primero conservar y revisar el plan `READY` y su hash; repetir los mismos argumentos con `--apply --confirm-context default --confirm-plan '<HASH-REVISADO>'`. Repetir para `ORG-B` con UUID diferente.

Para cada integración, el motor exige organización activa, expiración y acciones del catálogo. Ejecutar la vista previa primero; usar límites de integración `news_generation=1`, `blockchain_validation=0`, y topes de organización acordados. Aplicar únicamente el mismo plan/hash revisado. El cliente queda deshabilitado hasta que se persistan y verifiquen asociación y cuotas. Confirmar listado de TUI sin secretos antes de emitir tokens.

## 4. Activación temporal de OAuth API en Hetzner

Estado actual comprobado: `k8s/s03/runtime/overlays/prod/kustomization.yaml` establece `S03_INTEGRATIONS_ENABLED=false`; `S03_ENABLED=true`, `BLOCKCHAIN_ENABLED=false`. El flag debe mantenerse apagado durante la preparación de identidades y solo encenderse para la ventana de pruebas OAuth.

Procedimiento de activación, sujeto a candidato/SHA aprobado y ventana operativa:

1. Asegurar backups verificados de MongoDB y PostgreSQL y anotar SHA, imagen/digests, configuración actual, réplicas y operador de rollback. Los backups del 29-11 pasan checksum, gzip y dry-run de destino; restauración funcional aislada todavía no demostrada.
2. Crear identidades y organizaciones con cuota acotada mientras el flag continúa `false`. Revisar en la TUI asociaciones, acciones, topes y expiración. Distribuir secreto OAuth por canal seguro al ejecutor del test.
3. Activar temporalmente el flag en el manifiesto versionado `k8s/s03/runtime/overlays/prod/kustomization.yaml`, cambiando `S03_INTEGRATIONS_ENABLED=false` a `true`. No usar `kubectl edit`, patch manual ni ConfigMap no versionado.
4. Publicar el cambio en el SHA candidato según el flujo aprobado; ejecutar pipeline GitLab web `PIPELINE_ACTION=deploy`, `PROFILE=apis-frontend-prod`, `BLOCKCHAIN_ENABLED=OFF`. El pipeline es manual y su despliegue cambia runtime en Hetzner; ejecutarlo solo en la ventana y con rollback preparado. No desplegar `blockchain-prod`.
5. Tras rollout, comprobar en ConfigMap efectivo y en los pods Gateway y destinatarios que `S03_INTEGRATIONS_ENABLED=true`; comprobar `BLOCKCHAIN_ENABLED=false`, readiness, imageID/digests y que el candidato es el esperado. Si cualquier valor difiere, parar y revertir.
6. Mantener mTLS/puerta Cloudflare vigente. Ejecutar llamadas OAuth desde un cliente de prueba autorizado con certificado válido o por el canal interno aprobado. No desactivar globalmente el gate para facilitar el test.
7. Al terminar, devolver el manifiesto a `false` en un cambio versionado y desplegar el mismo perfil con `BLOCKCHAIN_ENABLED=OFF`. Confirmar ConfigMap/pods con `false`, rechazar nuevas llamadas OAuth, mantener cuentas de prueba suspendidas/retiradas y borrar secretos locales de prueba según retención acordada.

La activación no convierte el servicio en GO para clientes. No cambiar `KEYCLOAK_ALLOWED_CLIENT_IDS`, `TrustNewsWeb`, políticas de Cloudflare ni mTLS en esta campaña. Si el código/imágenes actualmente desplegados no contienen el motor OAuth compatible con el flag, detenerse: se requiere un candidato que contenga el código y sus pruebas antes de activar.

## 5. Matriz de pruebas y evidencias

| ID | Prueba | Ejecución aislada | Esperado | Evidencia mínima |
| --- | --- | --- | --- | --- |
| SETUP-01 | Contexto/candidato | Registrar contexto, versión K3s, SHA aprobado, imageID/digests, flags y readiness. | Contexto `default`, candidato uniforme, Blockchain OFF. | Extracto redacted de `kubectl`, UTC y SHA/digests. |
| SETUP-02 | Backup y plan | Comprobar checksum/gzip, dry-run restauración, estado de lock y rollback. | Backups válidos; destinos correctos; rollback documentado. | Manifiestos/checksums redactados, salida dry-run, operador/ventana. |
| ID-01 | Alta GUI A/B | Crear dos usuarios mediante el motor existente con límites pequeños. | `TrustNewsWeb`, membresía/cuota activa, sin rol admin. | Estado y límites con alias A/B; no username/email/secret. |
| ID-02 | GUI propio | Cada usuario lista/abre su orden desechable. | Permitido solo dentro de su alcance. | Método, ruta, status, alias y order pseudónimo. |
| ISO-01 | GUI entre organizaciones | A consulta/lista/referencia conocida de B; repetir B→A. | 403 o respuesta sin dato ajeno según contrato S03. | Request ID/UTC, status y cuerpo redactado. |
| ISO-02 | GUI misma organización | Si hay usuario A2, comprobar política de propiedad `owner_matches_user_org` para recursos de A1. | Resultado conforme a política S03; sin reasignar propietario legacy. | Alias, recurso desechable, status/contrato. |
| ORG-01 | Organización API | Crear ORG-A/B con límites bajos; verificar consumed/reserved en cero. | Estado activo, IDs distintos, reservas/consumo cero. | Alias, hash de plan, límites/contadores no secretos. |
| OAUTH-01 | Emisión client_credentials | Solicitar token por cada cliente con secreto guardado privadamente; no imprimir token. | Token válido con issuer/audience/azp/sub esperados. | Resultado de verificación local de claims permitidos (sin JWT completo), cliente alias y UTC. |
| OAUTH-02 | Token/acción inválidos | Token ausente, secreto incorrecto, token vencido/firmado inválido, audiencia o `azp` incorrectos; acción no concedida. | 401/403, sin crear orden ni reservar cuota. | Caso, status, correlation ID, contadores antes/después. |
| OAUTH-03 | TrustNewsApi heredado | Intentar token de `TrustNewsApi` como integración. | Denegado como actor integration. | Status y contador sin cambio; nunca almacenar token. |
| OAUTH-04 | Administración | Integración intenta ruta/acción administrativa o rol humano. | Denegado. | Ruta/acción, status, sin claims sensibles. |
| ISO-03 | OAuth propio/cruzado | A1 lee su orden; A2 lee orden de A1; B1 lee órdenes A/B; probar eventos/validaciones/listado/estadísticas disponibles. | Solo propietario/organización autorizados; sin metadatos cruzados. | Matriz alias×recurso×status y resultado redactado. |
| QUOTA-01 | Agotamiento por integración | A1 consume su única generación; segunda generación. | Primera según política; segunda rechazada antes de trabajo/coste. | consumed/reserved antes/después y contador de llamadas provider mock. |
| QUOTA-02 | Agotamiento organizativo | A1/A2 consumen conjuntamente el límite ORG-A. | No se supera tope organizativo aunque cada integración tenga capacidad propia. | Snapshots de organización e integraciones antes/después. |
| QUOTA-03 | Idempotencia | Repetir mismo body y `Idempotency-Key`; luego mismo key con body distinto. | Reintento idéntico no duplica cobro/trabajo; body distinto devuelve 409. | Hash del body, alias de key (no valor si se considera sensible), operation ledger, cobros/llamadas. |
| QUOTA-04 | Concurrencia | En kind/mock, lanzar N solicitudes simultáneas justo bajo/sobre límite; después ensayo Hetzner acotado si no inicia gasto externo. | Reservas atómicas; total no supera límites; sin doble consumo. | N, resultados por request, contadores/reservas y eventos Kafka. |
| COST-01 | Fallo después de reservar | Provocar timeout/error controlado tras reserva, reintentar/reconciliar. | Reserva liberada o consumida una sola vez; sin fuga/doble cargo. | Estado de operación, reserved/consumed y llamadas provider. |
| COST-02 | Respuesta tardía/cierre | Simular proveedor lento y deadline de orden; medir si cancela o termina tarea externa. | Resultado final no cambia tras deadline; coste remanente medido y acotado. | Timeline UTC, provider mock calls/cost units, status y cuota. |
| LIFE-01 | Rotación | Rotar secreto de INT-A1 y probar credencial nueva/anterior. | Nueva credencial funciona; anterior rechazada tras ventana de rotación. | Estados de operación y status HTTP; no secreto/token. |
| LIFE-02 | Suspensión/revocación | Suspender INT-A1; probar token ya emitido y token nuevo durante vigencia JWT. | Asociación suspensa rechazada por Gateway/destinatario inmediatamente conforme al mecanismo de consulta/caché; cliente Keycloak deshabilitado. | Tiempos, status, estado sin PII y prueba token antiguo redacted. |
| LIFE-03 | Reactivar/retirar/expirar | Reactivar solo estado elegible; retirar; probar después de `expires_at`. | Reactivación requiere configuración coherente; retirado/expirado permanece denegado. | Plan hashes, estados y status por operación. |
| GUI-REG-01 | No regresión GUI | Con OAuth temporalmente enabled, ejecutar login, refresh, logout, rutas, cuotas y ownership `TrustNewsWeb`. | Contrato GUI intacto y sin acceso cruzado. | Suites existentes + E2E GUI redacted. |
| CLEAN-01 | Limpieza | Suspender/retirar identidades; verificar no quedan activos los clientes de prueba; conservar solo evidencia aprobada. | Sin credenciales válidas de test; no alterar identidades reales. | Inventario de clientes por alias/estado, fecha de revocación. |
| ROLLBACK-01 | Flag OFF | Volver a desplegar flag `false`; verificar en ConfigMap/Gateway/destinatarios. | Nuevas llamadas OAuth denegadas; GUI no afectada; Blockchain OFF. | SHA/digests, env efectivo, readiness, pruebas smoke y hora. |

### Reglas de gasto y parada

- La fase Hetzner no se inicia hasta definir proveedor simulado o un presupuesto/límite máximo explícito por llamada y por campaña. El primer run usa cero generación real; luego una llamada real como máximo solo si se aprueba.
- Si una solicitud denegada incrementa cuota, lanza trabajo externo o escribe un recurso cruzado, parar de inmediato y preservar logs/estado antes de seguir.
- Si aparecen reservas pendientes, no suspender/retirar hasta reconciliarlas; el motor ya falla cerrado en esas operaciones.
- No ejecutar cargas concurrentes contra proveedores reales. Concurrencia primero con mocks.
- No adjuntar tokens, secretos, contraseñas, client UUID de Keycloak, emails ni datos personales a la evidencia.

## 6. Paquete de evidencias

Por cada caso guardar: ID de prueba, timestamp UTC, operador/ventana, entorno/contexto, SHA y digests, flags efectivos, alias de organización/identidad, acción/ruta, código HTTP, correlation ID, resultado esperado/observado, contadores de reserva/consumo antes/después y llamadas/coste del proveedor. Adjuntar export redacted de registros aplicables y el hash del plan de alta. Para fallos conservar logs y eventos Kafka relevantes sanitizados. Las capturas Cloudflare deben registrar regla/estado y ventana, no cookies ni datos de cuenta.

Resumen por organización: límites, consumido, reservado, número de integraciones y estados. Resumen por integración: acciones, expiración, límites, consumido/reservado y estado. Los alias deben ser `ORG-A`, `ORG-B`, `INT-A1`, etc.; no incluir IDs técnicos ni credenciales en el informe final.

## 7. Resumen de situación basado en evidencias compartidas

| Área | Evidencia comunicada por el operador | Estado para el plan |
| --- | --- | --- |
| Runtime K3s | Nodo `trust-news-prod`, K3s `v1.34.5+k3s1`; cargas principales con tag `3390edb`; 27 Pods Ready reportados. | Usar como baseline observado; capturar SHA/digests al abrir ventana. |
| Flags actuales | `BLOCKCHAIN_ENABLED=false`, `S03_INTEGRATIONS_ENABLED=false`, Gateway docs false, deadline 30; News Handler Kafka SSL. | OAuth API inicia apagado; preparar identidades antes de ventana. |
| OAuth | Overlay productivo fija `S03_INTEGRATIONS_ENABLED=false`; implementación exige clientes nuevos `tnapi-*` y `client_credentials`. | No se ha aceptado E2E OAuth en Hetzner. La activación temporal requiere rollout versionado. |
| Identidad y aislamiento | No se compartieron ejecuciones de nuevas cuentas/organizaciones ni matriz OAuth cross-org de esta campaña. | Pendiente; comenzar con altas de prueba y dry-runs revisados. |
| Kafka/red | `KAFKA_SSL_CLIENT_AUTH=none`; no hay NetworkPolicies declaradas. | TLS no basta para acreditar identidad/segmentación; ACL/topic y política de red son gate/hallazgo de la campaña. |
| Costes/cuotas | No se han compartido resultados de concurrencia/idempotencia/coste externo para OAuth; Blockchain se mantiene OFF. | Pendiente; mocks primero, límites pequeños y blockchain validation cero. |
| Backup | Backups MongoDB `newsdb` y PostgreSQL `keycloak` del 29-11 pasan SHA-256, gzip y dry-run de destino. El operador marcó la copia externa OK. | Salvaguarda declarada; no equivale a restauración real probada. |
| Cloudflare/ingress | Maintenance lock Disabled según captura; gate mTLS temporal y bloqueos de rutas/métodos activos; endpoints anónimos probados devuelven 403. | Conservar el gate; las pruebas HTTP deben usar cliente de test autorizado o canal interno acordado. |
| Script diagnóstico | Script de solo lectura instalado y ejecutado; ConfigMaps/RBAC/CronJobs corregidos en informe final. | Inventario base disponible para adjuntar a la campaña. |

## 8. Criterio de cierre

No emitir GO solo por pruebas unitarias o por activar el flag. Cierre exige todos los casos P0/P1 acordados aprobados, cero acceso cruzado, límites/cobros coherentes, revocación verificada con JWT ya emitido, regresión GUI aprobada, rollback de flag demostrado y evidencias ligadas a una configuración/digests concretos. Los fallos y excepciones quedan como NO-GO hasta corregirse o aceptarse formalmente para el alcance de demostración.

## 9. Resultados de la campaña aislada en kind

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

## 10. Prueba de usuario humano en navegador (kind)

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
