# Uso del ejecutor de campaña S03

El motor `scripts/security/run_s03_campaign.py` se lanza desde el checkout de la VM del portátil. Crea tres usuarios `TrustNewsWeb`, tres integraciones OAuth y dos organizaciones desechables; comprueba autenticación, propiedad, cuotas y ciclo de vida OAuth; y borra por identificadores exactos los registros de Keycloak y MongoDB que creó. El diario privado permite reanudar únicamente la limpieza. El informe de seguridad está en `report.md` y `report.json`.

## Requisitos y límites

- Python del entorno operativo con `httpx` y `pymongo`, Node.js 22+, Chrome, `kubectl` con el contexto elegido y los motores S03 del mismo SHA. Ejecutar desde la raíz del checkout. No usar identidades históricas ni organizaciones compartidas.
- Directorio de estado bajo `secrets/campaigns/<campaña>/`, propiedad del operador y modo `0700`. Contiene IDs técnicos y puede contener artefactos de navegador: no publicarlo. El informe puede ir a `tests/data/frontend-e2e/artifacts/<campaña>/`; ambos árboles están ignorados por Git. No reutilizar un nombre de campaña tras `--apply`.
- `--plan` consulta el runtime y calcula un hash sin crear identidades ni órdenes. `--apply --confirm-plan <hash>` crea y prueba; el hash debe coincidir con el plan revisado. `--cleanup-only` reanuda el borrado exacto sin repetir órdenes. La limpieza se intenta también cuando falla una prueba. Un estado ambiguo deja `NO-GO` y conserva el diario para reconciliación.
- En `kind`, `--provider-mode mock` exige que el ConfigMap efectivo declare un proveedor simulado. Si declara uno real, se requiere `--provider-mode real`, un límite monetario autorizado y un máximo explícito de intentos. El contador registra cada POST antes de enviarlo, incluidos rechazos, replays y timeouts; el valor total no puede superar 15. El valor USD declarado es una **puerta de autorización**, no una lectura de factura: cotejar el coste del proveedor antes de afirmar que se respetó el presupuesto. El informe no inventa costes ausentes.
- En Hetzner, el operador genera únicamente el certificado cliente de Cloudflare y deja certificado y clave privada en la VM bajo `secrets/pkis/`. El programa recibe **rutas**, nunca el contenido de la clave. No se necesita token ni API de Cloudflare: el motor no consulta ni modifica certificados o reglas. Se requieren dos comandos versionados/aprobados para activar y revertir OAuth mediante el pipeline; los ejecuta como listas JSON de argumentos, sin shell.
- `sync-scripts` instala desde el SHA del pipeline el ejecutor, su puente mTLS, el runner Chrome, los casos LIGHT y esta guía en el host Hetzner. No copia `secrets/`, credenciales, certificados ni estado. La campaña sigue ejecutándose desde la VM; la copia remota es un artefacto operativo versionado, no una ejecución remota.

## Lanzamiento en kind

Elegir un nombre nuevo. Este ejemplo autoriza como máximo nueve POST de generación para esa campaña. El límite monetario de 0,50 USD es el presupuesto **total de la validación kind** acordado para esta sesión: antes de reintentar, descontar todos los intentos y el gasto de campañas anteriores. El script limita los POST de cada campaña, pero no puede leer por sí solo el gasto agregado del proveedor. El artículo sintético es el caso LIGHT versionado.

```bash
cd /home/adminu/blockchain/tfm
CAMPAIGN=s03-kind-aaaammdd-01
COMMON=(--environment kind --context kind-trust-news --campaign "$CAMPAIGN" \
  --state-dir "secrets/campaigns/$CAMPAIGN" \
  --report-dir "tests/data/frontend-e2e/artifacts/$CAMPAIGN" \
  --provider-mode real --max-real-attempts 9 --max-cost-usd 0.50)

./.venv/bin/python -m scripts.security.run_s03_campaign "${COMMON[@]}"
# Revisar CAMPAIGN_PLAN sha256=... y el estado de los preflights.
./.venv/bin/python -m scripts.security.run_s03_campaign "${COMMON[@]}" \
  --apply --confirm-plan '<SHA256_DEL_PLAN>'
```

Si kind dispone de un proveedor realmente simulado, sustituir el modo por `--provider-mode mock --max-mock-attempts 30` y dejar `--max-real-attempts 0 --max-cost-usd 0`. El script excluye completamente los controles `EDGE-*` en `kind`.

## Lanzamiento en Hetzner desde la VM

Preparar previamente los dos candidatos/SHA aprobados y dos archivos privados `0600` que contengan **listas JSON de argumentos**, uno para el pipeline OAuth ON y otro para OAuth OFF. Cada comando debe desplegar el perfil `apis-frontend-prod` con Blockchain OFF y fallar si el SHA o el rollout no coincide con lo aprobado. El script comprueba los flags efectivos, pero no crea commits ni hace push. Las rutas de certificado/clave se solicitan como argumentos; no copiar la clave al host Hetzner.

```bash
cd /home/adminu/blockchain/tfm
CAMPAIGN=s03-hetzner-aaaammdd-01
COMMON=(--environment hetzner --context default --campaign "$CAMPAIGN" \
  --state-dir "secrets/campaigns/$CAMPAIGN" \
  --report-dir "tests/data/frontend-e2e/artifacts/$CAMPAIGN" \
  --provider-mode real --max-real-attempts 15 --max-cost-usd '<PRESUPUESTO_APROBADO>' \
  --cert-file 'secrets/pkis/<certificado-cliente>.pem' \
  --key-file 'secrets/pkis/<clave-cliente>.pem' \
  --activate-command-file 'secrets/campaigns/<comando-oauth-on>.json' \
  --rollback-command-file 'secrets/campaigns/<comando-oauth-off>.json')

./.venv/bin/python -m scripts.security.run_s03_campaign "${COMMON[@]}"
./.venv/bin/python -m scripts.security.run_s03_campaign "${COMMON[@]}" \
  --apply --confirm-plan '<SHA256_DEL_PLAN>'
```

La prueba pública emula clientes normales: las peticiones HTTP y Chrome presentan el certificado y la clave al hostname público mediante el puente local de un solo hostname. El script no consulta ni modifica Cloudflare; el certificado y su configuración deben estar previamente habilitados. La clave permanece local y nunca llega al servidor.

## Reanudar limpieza y leer el resultado

Usar los mismos argumentos de entorno, contexto, campaña, estado y credenciales operativas, añadiendo `--cleanup-only`. Este modo no crea cuentas ni órdenes. En Hetzner ejecuta también el comando de rollback OAuth. El certificado queda intacto para su gestión independiente.

```bash
./.venv/bin/python -m scripts.security.run_s03_campaign "${COMMON[@]}" --cleanup-only
cat "tests/data/frontend-e2e/artifacts/$CAMPAIGN/report.md"
```

`PLAN_RESULT READY` solo acredita el preflight de lectura. `CAMPAIGN_RESULT PASS` exige que el borrado por ID termine y que los controles ejecutados pasen; `NO-GO` incluye controles `FAILED` o `BLOCKED`, limpieza incompleta o dudas sobre recursos persistentes. `--cleanup-only` escribe `cleanup-report.md` y muestra `CLEANUP_RESULT PASS` sin sustituir el informe E2E anterior. Si el proveedor es real y el script no puede leer la factura, `COST-BILLING=BLOCKED`: el máximo monetario declarado no se presenta como gasto observado. Los mensajes Kafka ya publicados, logs, backups y facturación del proveedor no se pueden borrar selectivamente mediante este script; deben figurar como residuos sujetos a retención y cotejo.
