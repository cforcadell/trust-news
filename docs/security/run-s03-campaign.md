# Campaña S03 en tres fases

El ejecutor `scripts.security.run_s03_campaign` separa `prepare`, `test` y `cleanup`. `prepare` y `cleanup` se ejecutan en el host con acceso Kubernetes; `test` usa únicamente las interfaces públicas, sin `kubectl`, MongoDB ni Keycloak Admin. `all` ejecuta las mismas fases en kind y no se admite en Hetzner.

**Estado:** la refactorización necesita validación distribuida completa en kind antes de usarla en Hetzner. No ejecutar campañas reales en Hetzner basándose solo en estos comandos.

## Presupuesto y ficheros

`--max-e2e-tests` admite **0–15** y vale 15 por defecto. Cada petición que podría crear una orden reserva una plaza antes de enviarse. Timeout, fallo y resultado incierto mantienen la reserva. `--resume` recupera el contador y no permite elevarlo. Cero ejecuta solo controles sin nuevas órdenes. El límite por campaña no amplía el tope agregado aprobado para el ciclo de validación.

El directorio `~/.s03-campaigns/<campaign-id>/` es privado (`0700`); los JSON son `0600` y se escriben de forma atómica.

| Archivo | Transferencia | Contenido |
| --- | --- | --- |
| `manifest.json` | PREPARE → TEST | Campaña, entorno, esquema, URLs, issuer, SHA y máximo E2E; sin secretos. |
| `accounts.json` | PREPARE → TEST | Credenciales desechables GUI/OAuth. Nunca contiene credenciales administrativas. |
| `admin-state.json` | Solo host administrativo | Inventario incremental de identidades y recursos, también para PREPARE parcial. |
| `e2e-budget.json` | Solo host de TEST | Reservas persistentes; conservar al reanudar. |
| `test-results.json` | TEST → CLEANUP | Controles, IDs de órdenes, resultado y contador; sin contraseñas ni tokens. |
| `cleanup-results.json`, `final-report.json` | Host administrativo | Borrado, rollback y estado final. |

En Hetzner nunca copiar `admin-state.json` a la VM local. No subir ningún JSON de campaña a Git. La copia local de `accounts.json` se elimina tras transferir resultados y resolver cualquier reanudación; CLEANUP borra la copia administrativa tras verificar el cierre.

## Hetzner: PREPARE en la sesión SSH

Preparar antes dos comandos privados `0600` para los candidatos OAuth ON/OFF versionados y aprobados. Cada archivo contiene una lista JSON no vacía de argumentos del comando; el ejecutor lo lanza localmente en la sesión Hetzner, por lo que no equivale por sí mismo a invocar el pipeline GitLab. Comprobar el candidato y su SHA por separado. `prepare` exige inicialmente `S03_INTEGRATIONS_ENABLED=false`, crea las identidades y después ejecuta OAuth ON. El comando sin `--apply` comprueba la existencia, permisos y formato de ambos archivos y realiza el preflight; no ejecuta esos comandos ni acredita su aprobación, backups o digests.

```bash
cd "$HOME/trust-news"
CAMPAIGN=s03-hetzner-aaaammdd-01
WORK="$HOME/.s03-campaigns/$CAMPAIGN"
COMMON=(--environment hetzner --phase prepare --campaign-id "$CAMPAIGN" \
  --context default --work-dir "$WORK" --max-e2e-tests 15 \
  --activate-command-file "$HOME/.s03-campaigns/oauth-on.json" \
  --rollback-command-file "$HOME/.s03-campaigns/oauth-off.json")
"$HOME/trust-news-ops-venv/bin/python" -m scripts.security.run_s03_campaign "${COMMON[@]}"
# Revisar el preflight y el candidato aprobado antes de ejecutar:
"$HOME/trust-news-ops-venv/bin/python" -m scripts.security.run_s03_campaign "${COMMON[@]}" --apply
```

Si PREPARE falla parcialmente, conservar `admin-state.json` y pasar a CLEANUP. No repetir PREPARE con el mismo inventario.

## TEST desde la VM local

Copiar solo `manifest.json` y `accounts.json` mediante el puerto SSH **2222**, sin abrir puertos adicionales. Sustituir `OPERADOR` y `HOST` localmente; no incluir sus valores en evidencias.

```bash
CAMPAIGN=s03-hetzner-aaaammdd-01
WORK="$HOME/.s03-campaigns/$CAMPAIGN"
mkdir -p -m 700 "$WORK"
scp -P 2222 "OPERADOR@HOST:.s03-campaigns/$CAMPAIGN/manifest.json" "$WORK/manifest.json"
scp -P 2222 "OPERADOR@HOST:.s03-campaigns/$CAMPAIGN/accounts.json" "$WORK/accounts.json"
chmod 600 "$WORK/manifest.json" "$WORK/accounts.json"
./.venv/bin/python -m scripts.security.run_s03_campaign \
  --environment hetzner --phase test --campaign-id "$CAMPAIGN" \
  --work-dir "$WORK" --max-e2e-tests 15 \
  --cert-file 'secrets/pkis/<certificado-cliente>.pem' \
  --key-file 'secrets/pkis/<clave-cliente>.pem'
```

Si se interrumpe TEST, repetir con `--resume` y los mismos parámetros. No borrar `e2e-budget.json`: una reserva incierta no se devuelve. TEST no recibe `--context` y no necesita SSH. Puede requerir `--ca-file` para confiar en la CA TLS de la ruta pública.

## CLEANUP en la sesión SSH

Copiar los resultados y ejecutar CLEANUP aunque TEST haya fallado o no se haya iniciado.

```bash
scp -P 2222 "$WORK/test-results.json" "OPERADOR@HOST:.s03-campaigns/$CAMPAIGN/test-results.json"
cd "$HOME/trust-news"
"$HOME/trust-news-ops-venv/bin/python" -m scripts.security.run_s03_campaign \
  --environment hetzner --phase cleanup --campaign-id "$CAMPAIGN" \
  --context default --work-dir "$WORK" \
  --rollback-command-file "$HOME/.s03-campaigns/oauth-off.json" --apply
```

Si no existe `test-results.json`, omitir `scp` y ejecutar CLEANUP igualmente. Si `cleanup-results.json` indica `FAILED`, corregir la causa y reanudar con `--resume`. La revocación del certificado de prueba Cloudflare y la verificación de rechazo público son pasos externos: el ejecutor no administra Cloudflare. Revisar `final-report.json` antes de declarar cerrada la campaña.

## KIND

Para validar la separación, ejecutar PREPARE y CLEANUP desde un directorio administrativo y TEST desde otro, copiando solo los dos ficheros de entrada y devolviendo `test-results.json`. TEST requiere una URL de ingress accesible y una CA de confianza si el certificado no está en el almacén del sistema. `--phase all` usa los mismos contratos de ficheros en kind y trata de limpiar incluso si TEST falla. Para controles sin nuevas órdenes, pasar `--max-e2e-tests 0`.
