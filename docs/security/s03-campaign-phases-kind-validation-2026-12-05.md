# Validación de fases S03 en kind — 05-12-2026

**Checkout:** `97e1816`, árbol de trabajo modificado. **Entorno:** `kind-trust-news`. **Hetzner:** ninguna campaña ejecutada. Los JSON privados, contraseñas y capturas no se incorporan a Git. El resumen siguiente omite IDs técnicos y datos de acceso.

## Presupuesto global de esta refactorización

El usuario autorizó un presupuesto **nuevo** de como máximo 15 solicitudes E2E reales para todo este ciclo, separado de campañas anteriores. En esta validación se reservaron **9/15**: cero en la campaña distribuida sin órdenes, cero en `all`, y nueve en la campaña distribuida real. Quedan seis plazas sin usar. Cada solicitud real enviada o de resultado incierto conserva su reserva. No se verificó la facturación de LLM o búsqueda; el límite de solicitudes no es un límite monetario.

## Resultados reproducibles

| ID | Escenario y proceso | Entrada/salida privada | Esperado | Observado | Estado | E2E |
| --- | --- | --- | --- | --- | --- | ---: |
| PHASE-01 | PREPARE separado, `s03-refactor-zero-20261205` | `admin-state.json`, `manifest.json`, `accounts.json` | Tres GUI, tres OAuth, dos organizaciones | Alta verificada; flags kind `S03_INTEGRATIONS_ENABLED=true`, Blockchain OFF | PASS | 0 |
| PHASE-02 | Copia mínima a otro directorio y TEST independiente | `manifest.json` + `accounts.json` → `test-results.json` | Ejecutar sin contexto Kubernetes y sin órdenes | 25 controles: 6 PASS, 12 SKIPPED, 7 BLOCKED; cero órdenes. No se pasó `--context` | PASS para separación; NO-GO para seguridad | 0 |
| PHASE-03 | CLEANUP separado y repetido | `admin-state.json` + `test-results.json` → `cleanup-results.json` | Borrar y verificar ausencia por ID | `CLEAN-EXACT PASS` dos veces; estado `clean` | PASS | 0 |
| ALL-01 | `--phase all`, `s03-refactor-all0-20261205` | Mismos contratos en un directorio | Ejecutar tres fases y limpiar | PREPARE y CLEANUP PASS; TEST NO-GO por presupuesto 0 y controles pendientes; 15 PASS, 15 SKIPPED, 4 BLOCKED | PASS para orquestación y limpieza | 0 |
| E2E-01 | PREPARE/TEST/CLEANUP separados, `s03-refactor-real-20261205` | Copia mínima a TEST y devolución de resultados | Seis órdenes propias y pruebas de cuota dentro de nueve envíos | 3 OAuth HTTP 202; 2 GUI con orden identificada; un GUI sin ID tras timeout; replay, conflicto y agotamiento HTTP 401. TEST: 15 PASS, 27 FAIL, 4 BLOCKED | NO-GO | 9 |
| CLEAN-REAL | CLEANUP y segunda ejecución de la campaña real | Inventario incremental y resultados | Eliminar solo identidades y órdenes de campaña | 3 usuarios, 3 clientes OAuth y 2 organizaciones presentes en el inventario; `CLEAN-EXACT PASS` en dos ejecuciones; estado `clean` | PASS | 0 |
| LIMIT-01 | `--max-e2e-tests 30` y `all` en Hetzner | CLI | Rechazo antes de acceder al clúster | Ambos comandos terminaron con error de validación | PASS | 0 |
| UNIT-01 | Presupuesto, contratos JSON, provisión GUI/OAuth y compilación | Tests locales | Límites, recuperación y motores existentes | 19 pruebas PASS; `py_compile`, `bash -n` y `git diff --check` PASS | PASS | 0 |

**Comandos usados, sin datos de acceso:** `python -m scripts.security.run_s03_campaign --phase prepare|test|cleanup|all --environment kind --campaign-id <id> --work-dir <privado> --max-e2e-tests 0|9`; TEST incluyó `--ca-file` con el certificado público servido por el ingress local. El ingreso a kind se abrió fuera del proceso TEST mediante un port-forward temporal y se cerró al terminar. Las rutas privadas estaban bajo `/tmp/s03-refactor-*/` y no se publican como artefactos versionados.

## Incidencias y cobertura pendiente

- El runner de navegador pudo autenticar GUI-A1/A2 y crear sus órdenes, pero su comprobación responsive falló. GUI-B1 terminó por timeout sin ID de orden. Los controles de aislamiento GUI recibieron 401 en vez de la denegación esperada; no se consideran PASS.
- Las tres solicitudes de replay, conflicto y agotamiento recibieron 401. Cada una consumió una plaza. No se reintentaron.
- Rotación, suspensión de JWT ya emitido y comprobación administrativa de cuotas quedan `BLOCKED`: requieren una transición administrativa entre observaciones públicas o una comprobación interna en CLEANUP. No se trasladó acceso administrativo a TEST ni se marcó como superada esa cobertura.
- Esta versión aún no demuestra todos los preflights de backups, digest/despliegue, ni la revocación del certificado Cloudflare. Hetzner sigue pendiente. Los restos de Kafka, logs, backups o facturación se rigen por retención y no se borraron de sistemas compartidos.
- La validación de TEST sin `kubectl` se basó en ejecutar el proceso sin `--context` y en verificar que sus módulos no importan acceso administrativo. Falta repetir con un aislamiento de sistema que imposibilite cualquier acceso a Kubernetes.

### Análisis de los 401 de aislamiento (lectura posterior, sin nuevos E2E)

- La campaña kind anterior `s03-kind-20261205g` obtuvo 403 para las lecturas cruzadas GUI con el mismo runner. En la nueva campaña, las tres sesiones GUI completaron el login, pero las 26 lecturas directas de detalle/eventos devolvieron 401. El `KeycloakVerifier` responde 401 antes de comprobar propiedad cuando falla la autenticación; la comprobación de propiedad responde 403. Por tanto, estos 401 **no demuestran aislamiento** ni una fuga de datos.
- El caso GUI-B1 de escritura empezó a las 20:18:22 UTC y terminó a las 21:18:00 UTC, aunque el error del navegador fue un timeout de 30 s. El diario del host registró `Clock change detected` a las 21:17:59 UTC. Entre dos eventos del mismo arranque cercanos al salto transcurrieron 3.567,7 s de reloj real y 14,1 s de reloj monotónico. Los replays dieron 401 a las 21:18:00 UTC y las lecturas GUI inmediatamente después.
- El realm kind declara 300 s de vida para access tokens y `TrustNewsWeb` no tiene override; cada sesión GUI de lectura duró 31–32 s. La expiración normal de esos tokens nuevos no basta para explicar los 401. Una causa probable es la caché compartida de tokens internos en `api/common/security/engine.py`: conserva un JWT hasta un límite calculado con `time.monotonic()`, mientras que el verificador usa la expiración real del JWT. Si el host suspendió o adelantó el reloj, Gateway pudo seguir enviando un token interno caducado al destinatario, que respondería 401. Los logs de Gateway/News Handler de esa ventana no estaban disponibles para confirmar el punto exacto del rechazo.
- El runner de navegador consulta órdenes ajenas con `keycloak.token` directamente, sin llamar a `keycloak.updateToken(30)`, a diferencia de `fetchWithAuth` de la GUI. Conviene corregirlo y verificar primero una lectura propia HTTP 200 en la misma sesión: así un 401 no puede confundirse con una denegación de propiedad. No se repitió ninguna creación ni se consumió presupuesto E2E adicional para este análisis.

**Cierre:** el intercambio de ficheros, el presupuesto persistente y el borrado en kind tienen evidencia positiva. La seguridad E2E y la cobertura completa permanecen en **NO-GO**. No usar la campaña en Hetzner hasta resolver los fallos y volver a revisar el alcance pendiente sin superar el presupuesto global.
