# Campaña S03 en fases separadas

El mismo ejecutor se usa en `kind` y Hetzner: `prepare`, despliegue externo ON, `verify-on`, `test`, `cleanup`, despliegue externo OFF y `verify-off`. `prepare`, `verify-on`, `cleanup` y `verify-off` se ejecutan en el host con contexto Kubernetes. `test` se ejecuta en una VM sin kubeconfig, acceso MongoDB ni Keycloak Admin. No existe la fase `all`. El motor no lanza pipelines ni aplica cambios de configuración para activar OAuth.

## Presupuesto y ficheros

`--max-e2e-tests` admite 0–15 por campaña. Cada petición que podría crear una orden reserva una plaza antes de enviarse; timeout y resultado incierto mantienen la reserva. El límite por campaña no amplía el presupuesto agregado autorizado. `--resume` conserva el presupuesto y no repite una escritura incierta.

TEST admite `--evaluation-level` repetido para comparar órdenes LIGHT con el mismo texto a través de la primera integración OAuth. Ejemplo: `--evaluation-level OFF --evaluation-level SUMMARY --evaluation-level FULL`. Cada nivel reserva una plaza y consume una unidad de cuota; los IDs de las órdenes adicionales se registran para limpieza y el snapshot administrativo cuenta todas las órdenes por identidad. Configurar la cuota de esa integración y la cuota de organización para cubrir el número de niveles. `OFF` omite el campo opcional de evaluación y usa el predeterminado del Gateway. `FULL` necesita `EVALUATION_ARTIFACT_ROOT` persistente, escribible y compartido por News Handler, Source Router, Evidence Search y los validadores.

La captura `SUMMARY`/`FULL` exige además autorización del servidor: una integración desechable debe estar incluida por ID exacto en `EVALUATION_ALLOWED_INTEGRATIONS` de News Handler. Esta excepción se mantiene solo durante la prueba y se retira al limpiar la identidad; no se añade un rol elevado ni se autoriza a todos los clientes.

Los directorios privados son `0700` y los ficheros `0600`. El host administrativo conserva `admin-state.json`, `deployment-on.json`, `deployment-off.json`, `cleanup-results.json` y `final-report.json`. A TEST se transfieren solo `manifest.json` y `accounts.json`; TEST devuelve `test-results.json` y, durante las transiciones de ciclo de vida, `admin-request.json`. El host devuelve `admin-response.json` a TEST. `e2e-budget.json` y `lifecycle-private.json` permanecen en TEST; este último contiene un JWT temporal y nunca se transfiere. Ningún JSON de campaña se sube a Git. El certificado cliente Cloudflare y su clave solo están en la VM de TEST.

PREPARE lee `--campaign-spec-file`, un perfil JSON versionado con organizaciones, identidades, cuotas y acciones. El [perfil mixto](s03-campaign-example.json) reproduce la campaña A/B y el [perfil solo OAuth](s03-campaign-oauth-only.json) permite probar integraciones sin recrear cuentas GUI. Ambos se sincronizan con los scripts operativos. El motor valida las referencias, IDs, límites, acciones permitidas y presencia de al menos una integración OAuth antes de crear recursos. El perfil queda copiado en el diario administrativo para que CLEANUP conserve el inventario exacto. No contiene secretos. Para mantener los casos de cuota de estos perfiles, la primera integración tiene límite 1; cambiar las cuotas exige revisar las expectativas del TEST.

PREPARE y CLEANUP usan las conexiones administrativas a MongoDB y Keycloak mediante `kubectl port-forward`; no necesitan el certificado cliente mTLS público. Solo TEST recibe `--cert-file` y `--key-file` desde la VM externa.

## Contrato de evidencia de despliegue

Cada verificación recibe un JSON privado `0600` con el mismo esquema en ambos entornos:

```json
{
  "schema": 1,
  "environment": "kind",
  "candidate_sha": "<SHA completo de 40 o 64 hexadecimales>",
  "deployment_id": "<identificador del despliegue externo>",
  "images": {
    "gateway": "sha256:<64 hexadecimales>",
    "admin": "sha256:<64 hexadecimales>",
    "news-handler": "sha256:<64 hexadecimales>",
    "generate-asertions": "sha256:<64 hexadecimales>"
  }
}
```

En Hetzner, el operador obtiene el SHA, identificador y digests del pipeline y `build.json` del candidato aprobado; en kind, del despliegue local versionado. El motor coteja los cuatro digests con los `imageID` de todos los pods Ready, las variables efectivas de OAuth y Blockchain de los contenedores aplicables y los ConfigMaps. El SHA es una declaración del artefacto externo: debe cotejarse además con la procedencia del pipeline o build local antes de entregar el JSON. No incluir tokens ni claves.

## Secuencia común

Sustituir `<ENTORNO>` por `kind` o `hetzner`, `<CONTEXTO>` por el contexto administrativo correspondiente y `<TRABAJO>` por un directorio privado nuevo. PREPARE acepta el valor OAuth efectivo existente (ON u OFF) y lo guarda en `admin-state.json`; no cambia la configuración. Blockchain debe permanecer OFF. `VERIFY ON` exige que OAuth esté efectivamente ON antes de TEST. En kind, PREPARE admite URLs HTTP(S) locales; para una VM TEST en otro host, las rutas deben ser alcanzables desde esa VM.

```bash
ADMIN=(--environment '<ENTORNO>' --context '<CONTEXTO>' \
  --campaign-id '<ID_CAMPAÑA>' --work-dir '<TRABAJO>' --max-e2e-tests 0 \
  --campaign-spec-file docs/security/s03-campaign-example.json)
# En kind añadir --frontend-url y --gateway-url correspondientes al Ingress.
python -m scripts.security.run_s03_campaign --phase prepare "${ADMIN[@]}"
# Revisar el plan y la capacidad de borrado antes de aplicar:
python -m scripts.security.run_s03_campaign --phase prepare "${ADMIN[@]}" --apply
```

PREPARE termina con `WAITING_FOR_DEPLOYMENT`. Si falla parcialmente, conservar `admin-state.json` y ejecutar CLEANUP; no repetir altas. Después ejecutar **fuera del motor** el despliegue versionado ON: GitLab en Hetzner o el procedimiento local en kind. Comprobar sus logs y procedencia, preparar `deployment-on.json` y ejecutar:

```bash
python -m scripts.security.run_s03_campaign --phase verify-on "${ADMIN[@]}" \
  --deployment-evidence-file '<TRABAJO>/deployment-on.json'
```

Solo `VERIFY_ON PASS` permite copiar `manifest.json` y `accounts.json` a la VM de TEST. Usar el canal autorizado, sin copiar `admin-state.json` ni los JSON de despliegue. En Hetzner el canal documentado es SCP por el puerto 2222. TEST requiere el mismo archivo ejecutor versionado que PREPARE; el manifiesto vincula su hash y las credenciales desechables.

Para cada orden aceptada con HTTP 202, TEST consulta su detalle durante un plazo acotado y exige al menos una aserción. Un estado terminal de fallo, un detalle inaccesible o el vencimiento del plazo detienen nuevas altas y dejan `NO-GO`; las reservas ya registradas no se liberan. El HTTP 202 acredita la recepción de la solicitud, no la generación ni la validación.

```bash
python -m scripts.security.run_s03_campaign --environment '<ENTORNO>' \
  --phase test --campaign-id '<ID_CAMPAÑA>' --work-dir '<TRABAJO_TEST>' \
  --max-e2e-tests 0
```

En Hetzner añadir `--cert-file` y `--key-file` apuntando a los ficheros privados del certificado cliente mTLS en la VM TEST; TLS valida con la CA indicada o el almacén del sistema. En kind, TEST permite TLS autofirmado solo en ese entorno y puede usar el Ingress local. TEST no recibe `--context`. Si se interrumpe, usar `--resume` con los mismos archivos y presupuesto; no reenviar una creación ambigua.

TEST termina primero con `TEST_RESULT WAITING_ADMIN` y escribe `admin-request.json`. Copiar ese archivo y la versión actual de `test-results.json` al host administrativo. Revisar la acción y ejecutar en ese host:

```bash
python -m scripts.security.run_s03_campaign --phase admin-action "${ADMIN[@]}" --apply
```

El motor usa el plan/hash del provisionador S03 para la integración desechable identificada en la petición, registra la acción antes de aplicarla y escribe `admin-response.json` privado. Copiar esa respuesta a la VM TEST y repetir el comando TEST con `--resume`. El mismo intercambio se repite para `rotate`, `suspend` y `reactivate`; TEST valida la credencial antigua, el JWT emitido antes de suspensión y la credencial nueva. Para que el JWT siga vigente, completar la transición de suspensión con prontitud. Si una acción queda `started` sin resultado `applied`, no repetirla automáticamente: inspeccionar Keycloak y el diario privado. Si TEST termina con `NO-GO`, continuar con CLEANUP. `admin-response.json` de rotación contiene solo la nueva credencial desechable y debe mantenerse en el canal privado, sin incluirla en informes.

Devolver `test-results.json` al host administrativo y ejecutar CLEANUP incluso si TEST falló o no empezó:

```bash
python -m scripts.security.run_s03_campaign --phase cleanup "${ADMIN[@]}" --apply
```

Si CLEANUP falla, contener el acceso con el candidato OFF y reanudar el borrado desde el diario privado cuando se resuelva la causa. Después del despliegue externo OFF, crear `deployment-off.json` con la misma estructura y ejecutar:

```bash
python -m scripts.security.run_s03_campaign --phase verify-off "${ADMIN[@]}" \
  --deployment-evidence-file '<TRABAJO>/deployment-off.json'
```

`verify-off` puede registrar la contención aunque el borrado siga pendiente; el informe final solo se emite tras CLEANUP y OFF verificados. La revocación del certificado de prueba Cloudflare y la comprobación pública de su rechazo pertenecen al operador: el motor no administra Cloudflare. Restos en Kafka, logs, backups o facturación se registran según su política de retención.

## Límites de la aceptación

El campo `outcome=PASS` del informe final se limita a las fases automatizadas. `security_decision` queda `PENDING_EXTERNAL_GATES` hasta integrar la aceptación de todos los componentes, backups, TLS, Cloudflare y revocación del certificado; cualquier fallo automatizado produce `NO-GO`. `verify-on` y `verify-off` comprueban cuatro cargas críticas. No ejecutar tráfico real en Hetzner hasta validar este intercambio distribuido en kind, revisar candidatos ON/OFF y acreditar los preflights del despliegue.
