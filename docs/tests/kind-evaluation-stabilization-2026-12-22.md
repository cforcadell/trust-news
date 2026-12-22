# Estabilización E2E FULL/COLD en KIND — 22/12/2026

## Estado de la aceptación

**GO — estabilización superada.** Cuatro intentos computados de un máximo de cinco, de los que tres crearon órdenes y consumieron cuota. Las tres órdenes creadas terminaron `VALIDATED`. El cuarto intento es la aceptación integral del runner, FULL/COLD y viewer. Ninguna orden de la campaña independiente de veinte documentos ha sido publicada.

## Repositorio y entorno

- Rama `feature/assermetry-ux-v2`, commit `774f672f64144bdc1a2b46b0d8eca44db8dbfa87`. Working tree inicialmente limpio. La comparación `git diff --stat postTFM...HEAD` abarca 149 archivos, 10.294 inserciones y 2.816 eliminaciones. El último commit comprende entrega Kafka al menos una vez, concurrencia de validadores, autenticación S03 y consenso v3. Working tree final con cambios locales de estabilización y este informe, sin commit ni push. Se revisaron generación parcial, clasificación, errores, cierre, runner y viewer desde sus contratos vigentes.
- Contexto exclusivo `kind-trust-news`, tres nodos Ready Kubernetes 1.29.2. Traefik y Keycloak responden en `https://localhost:7443`, ruta OIDC `/auth`, API `/backend`. Perfil `apis-frontend` actualizado mediante Skaffold. `BLOCKCHAIN_ENABLED=false`, News Chain a cero réplicas. PVC `evaluation-artifacts` Bound 5 Gi, conservado. S03 y S07a conservados mediante los overlays existentes. Al final, `scripts/check_configured_secrets.sh --phase infra` y `--phase apis` pasaron S03 (1 y 9 servicios respectivamente), presencia de Secrets y verificación de CA Kafka, PKCS12, vigencia, SAN y cadena. Todos los deployments del perfil local estaban Ready después de reanudar Skaffold, con el PVC conservando el UID original.
- Autenticación mediante cliente OAuth `tnapi-e2e-evaluation-kind`, integración `e2e-evaluation-kind`, organización `76aa5651-f1a2-4516-b2f4-4a43c2727ec3`. Alta verificada con los motores `provision_s03_organization` y `provision_s03_integration`, acciones `orders:create`, `orders:read`, `orders:list`, límites de organización e integración de 25 `news_generation` y 0 `blockchain_validation`. Expiración 22/12/2027. El cargo LIGHT es una generación por publicación aceptada, sin unidades de blockchain. La identidad tiene autorización específica de captura. Fichero privado ignorado por Git `secrets/clients/api-e2e-evaluation-kind.json`, modo 0600. No se ha asignado rol humano administrador.
- El despliegue inicial estaba listo. Se verificaron los hashes de las imágenes con una reconstrucción Skaffold. El reinicio de los servicios provocó un HTTP 502 transitorio en el preflight y reinicios durante las sondas iniciales. Después de estabilizar todos los pods, `/capabilities` devolvió FULL, LIGHT y `/orders/list` devolvió cero órdenes de la integración.

## Intento 1 (contabilizado)

- Caso `gold-v0-es-population-final-true-v1`, `--validate-only` confirmó un documento y una aserción. El caso GOLD es atómico y exige cifra oficial, fecha, contextualización geográfica y fuentes INE. Los 11 GOLD disponibles son casos atómicos.
- Publicación el 22/12/2026, HTTP 500 tras un ACK de Kafka y reserva/consumo de cuota correctos. La identidad confirmó que la orden `d258efcb-836f-4e15-b7dd-6e3d71e88e6b` existía. Se recuperó su snapshot autorizado cuando alcanzó `VALIDATED` con una aserción y tres validaciones completadas y consenso TRUE unánime, pesos 1/1/2 y cobertura decisiva 1.0. El modelo efectivo de los tres validadores fue `qwen/qwen3-30b-a3b-instruct-2507`, proveedor OpenRouter, estrategias `EXT_ONLY_OFFICIAL`, `EXT_OFFICIAL_FIRST` y `LOCAL`; se conservan las configuraciones efectivas. Generación `openai/gpt-oss-120b` mediante OpenRouter, 5.317 tokens de entrada, 338 de salida, un intento; clasificación DEMOGRAPHY/STATISTICAL_DATA y jurisdicción ES. Router usa Exa y OpenRouter (`google/gemini-2.5-flash-lite` según ConfigMap), Evidence Search usa Exa.
- Artefactos originales `tests/data/evaluation/artifacts/kind-stabilization-20261222-attempt-01/`; snapshot recuperado `recovered-order.json` dentro de esa carpeta. Importación offline independiente `tests/data/evaluation/artifacts/kind-stabilization-20261222-attempt-01-recovered/`.
- La publicación falló al serializar un UUID nativo de la política de evaluación en MongoDB durante `log_event`, tras el ACK. Además, el generador carecía de PVC FULL, la hidratación autorizada no recuperaba el artefacto de generación, y la proyección posterior de `validator_input` reemplazaba las referencias de artefactos de búsqueda ya registradas; los validadores conservaron citas y veredictos pero las trazas de consulta y chunks se perdían del snapshot. La cifra con espacio estrecho no separable produjo un falso conflicto numérico del evaluador aun siendo equivalente al GOLD con puntos de millares.

## Intentos 2, 3 y 4

| Intento | Resultado de publicación y seguimiento | Orden | Estado recuperado |
|---|---|---|---|
| 2 | HTTP 502 `Server disconnected`; consulta propia confirmó que no se creó otra orden. Contabilizado conservadoramente. | Sin ID | Sin orden |
| 3 | Publicación aceptada, polling/export inicial HTTP 502 durante un nuevo rollout iniciado por un `skaffold dev -p apis-frontend` preexistente. | `eb1e8273-7a37-4755-a345-0a4623f7da33` | `VALIDATED`, tres validaciones completadas y consenso TRUE |
| 4 | Publicación aceptada, seguimiento terminal, export FULL y runner `COMPLETED`, código 0. | `fc27684d-ee65-4165-ad02-2d0adb5ec4bc` | `VALIDATED`, tres validaciones completadas |

- Intento 2: `tests/data/evaluation/artifacts/kind-stabilization-20261222-attempt-02/`, manifest `COMPLETED_WITH_ERRORS`. Tras esperar readiness, la consulta `/orders/list` confirmó sólo la orden del intento 1.
- Intento 3: `tests/data/evaluation/artifacts/kind-stabilization-20261222-attempt-03/`, manifest `COMPLETED_WITH_ERRORS`, snapshots recuperados `recovered-order.json` y `recovered-terminal-order.json`. Importación offline independiente `tests/data/evaluation/artifacts/kind-stabilization-20261222-attempt-03-recovered/`. El rollout de Skaffold interrumpió el seguimiento y aplazó el consumo Kafka aproximadamente 116 segundos. Las tres respuestas fueron recuperadas por los consumidores después del despliegue. Generación FULL `COMPLETE/AVAILABLE`; trazas de proveedor y recuperación presentes, 656, 656 y 652 chunks de los tres validadores respectivamente, dos referencias de recuperación por validador.
- Intento 4: `tests/data/evaluation/artifacts/kind-stabilization-20261222-attempt-04/`, snapshot `815a8d4c-23fe-49b1-b43a-1fdeee5bb8c0-order.json`, viewer `815a8d4c-23fe-49b1-b43a-1fdeee5bb8c0-viewer.json`. El runner produjo tres resultados, cero errores y final `COMPLETED`. Creación 18:49:51.845 UTC y cierre 18:50:24.408 UTC (32,56 s). El seguimiento por estado funciona con la identidad exclusiva: `last_event=unavailable:ApiError` es la denegación 403 esperada del endpoint opcional `events:read`, fuera de los permisos mínimos elegidos. El snapshot FULL autorizado contiene las observaciones necesarias. El retry GET inicial también reintentaba ese 403 debido a la herencia de HTTPError; se ajustó el filtro para que sólo reintente HTTP 502/503/504 y errores de red, y se verificó con tests. No se repitió la E2E tras el éxito.
- Durante la cuarta orden se pausó reversiblemente la vigilancia Skaffold (PID 2051881 en ese momento) con SIGSTOP, sin borrar recursos. Se reanudó con SIGCONT una vez completadas las órdenes. Para evitar rollouts durante la campaña manual, procurar que la vigilancia esté inactiva temporalmente y que todos los deployments estén Ready antes de lanzar el runner. No modificar código ni configuración hasta que termine.

## Evidencia de aceptación del intento 4

- Política `evaluation-context-v1`, FULL/COLD y `run_id` igual al order_id. Aserción de población correctamente generada y clasificada `DEMOGRAPHY`, `STATISTICAL_DATA`, contexto ES y fecha 2025-01-01. Generación OpenRouter `openai/gpt-oss-120b`; un intento sin reparación. Los tres validadores conservan su modelo efectivo OpenRouter `qwen/qwen3-30b-a3b-instruct-2507`, versiones de configuración 22/14/15 según estrategias EXT_ONLY_OFFICIAL/EXT_OFFICIAL_FIRST/LOCAL; no se modificaron las configuraciones activas de modelos ni política. Router usa Exa y el clasificador OpenRouter `google/gemini-2.5-flash-lite`.
- Consenso persistido `consensus-v3`, `TRUE`, `ALL_DECISIVE_AGREE_TRUE`, peso bruto 4, cobertura decisiva 1.0, tres votos decisivos y cero errores. Los pesos 1, 1, 2 de las estrategias EXT_ONLY_OFFICIAL, EXT_OFFICIAL_FIRST y LOCAL aparecen en el detalle del viewer y no se recalculan con pesos históricos. No apareció baja cobertura decisiva.
- Todos los ocho manifiestos de captura `COMPLETE/AVAILABLE`; once referencias únicas de 7.471.253 bytes. Se leyó cada referencia en el pod News Handler mediante `load_artifact`, que verificó alcance de la orden, tamaño y SHA256 reales. Resultado `artifact_hash_and_size_verification=PASS count=11`.
- PVC UID `99f9ad17-4b1d-4365-9bc8-ce4426e9ffab` continuo, Bound 5 Gi, todos los siete tipos de escritor/lector comprobados `uid=1000`, `cold=true`, `storage=rw`. Evidencias y artefactos conservados. El espacio libre observado después de los builds fue aproximadamente 4,5 Gi en el filesystem compartido (uso alto, 96%); el presupuesto por orden es 128 MiB, 20 órdenes tienen un techo teórico de 2,5 GiB. La captura del control usó 7,13 MiB de referencias únicas, y la extrapolación lineal de 40 aserciones es del orden de 285 MiB más metadatos/artefactos no referenciados. Verificar disco y PVC antes y durante el lote; no limpiar cachés ni datos globales.
- Evidencia real obtenida del INE: 2 URLs por validador, 42/40/559 chunks capturados, 4 seleccionados por cada validador, consultas y descartes accesibles. Router sólo se ejecuta en LOCAL, `SKIPPED` para las estrategias externas. Handoff y citas PASS para los tres. En la generación existe un aviso de benchmark `CONTEXT_ENTITIES_MISSING` porque España figura como ubicación en lugar de entidad; el contexto geográfico es correcto. El analizador offline indica `LOW_LEXICAL_COVERAGE` en recuperación, una métrica léxica parcial, pese a veredictos y citas PASS. Sin incidencias técnicas relevantes.
- Contrato `order-diagnostic-v1` validado con `validate_order_diagnostic`. Servidor real `127.0.0.1:8765`: HTML, JavaScript, índice de campañas, índice de orden, diagnóstico y los tres artefactos de resultados y snapshot bruto accesibles mediante HTTP. Verificados además los índices de las importaciones de intentos 1 y 3. `node --check` de la interfaz PASS. Analizador offline ejecutado, `analysis/analysis.json` y `analysis/analysis.md` disponibles dentro de la carpeta del cuarto intento. No se verificó la sesión gráfica Windows desde esta VM; se ofrece el túnel SSH operativo para el operador. `NOT_RECORDED` indica falta de observación, `NOT_EVALUATED` ausencia de juicio de benchmark, `SKIPPED` etapa legítimamente omitida, `ERROR` fallo técnico y `UNKNOWN` abstención funcional. En el caso aceptado las etapas ejecutadas tienen captura completa, Router externo omitido y tres votos TRUE.
- Quota leída con `inspect_s03`: organización e integración activas, cliente Keycloak habilitado, `news_generation` 3 consumidas, 0 reservadas, 22 disponibles de 25; `blockchain_validation` 0/0. Suficiente para las veinte publicaciones siguientes. Credenciales permanecen privadas.
- Código efectivo verificado con SHA256 en los contenedores: `api/common/utils/evaluation_projection.py` `9be42baafa5a8bd4e33afc9c7dbb5ae2bc5c462e2e68d56f04c1d53b01218901` coincide en generador, News Handler, Router, Evidence Search y los tres workers. `api/news-handler/main.py` `4efe126f1899b3c7e035669c1c37bf6d1cc229e5e455a21bd09199684d302551` coincide en News Handler. El perfil Skaffold concurrente recompiló imágenes al detectar los cambios compartidos; las correcciones y el UID efectivo fueron corroborados en los contenedores utilizados por la orden aceptada.

## Consumo y estimación de la campaña

La cuarta orden registró 82.330 tokens de entrada, 1.913 de salida, cinco llamadas LLM con uso disponible (una generación, tres validadores, una clasificación del router), cuatro llamadas de Evidence Search y una de descubrimiento Router. Tiempo backend 32,56 s. Precios del archivo histórico `tests/evaluation/rates/local-2026-10-25.json`: coste conocido de 0,02735747 USD, incluido 0,02000000 USD de búsqueda y 0,00735747 USD de LLM de validación y clasificación. Falta la tarifa de `openai/gpt-oss-120b`, por ello el total del viewer es desconocido (`RATE_MISSING`).

- Si las 20 órdenes fueran similares al caso atómico: aproximadamente 1,65 millones de tokens de entrada, 38.260 de salida, 100 llamadas de búsqueda/descubrimiento y 0,547 USD de coste conocido, más las 20 generaciones sin tarifa.
- Para los 40 enunciados anotados y suponiendo el consumo de validación por aserción del control, con 20 generaciones similares: unos 3,19 millones de tokens de entrada, 62.980 de salida, 200 llamadas de búsqueda/descubrimiento y 1,094 USD de coste conocido, más coste de generación. La estimación no es una cotización ni un máximo. El número real generado, tamaño de evidencias, clasificación, latencia, reparaciones, reintentos y tarifas vigentes pueden variar. Los tres intentos creados consumieron una generación cada uno; la contabilización funcional de cuota no mide tokens ni llamadas de búsqueda.

## Correcciones

- `tests/llm-benchmark/llm-benchmark.py` añade `Idempotency-Key` por petición de publicación al cliente HTTP compartido y retries acotados de lecturas GET ante errores transitorios. No reintenta POST ni 403. `tests/evaluation/core/order_execution.py` registra el order_id tan pronto como se recibe y valida nivel y caché confirmados.
- `k8s/s03/runtime/overlays/local/kustomization.yaml` habilita COLD y autorización FULL para la integración exacta. `k8s/apis/generate-asertions/overlays/local/` monta el mismo PVC RWO, con el nodeSelector, fsGroup y UID 1000 de los demás escritores.
- `api/news-handler/main.py` serializa los modelos de eventos en modo JSON para evitar UUID nativos en BSON y recupera las observaciones de generación en el export autorizado.
- `api/common/utils/evaluation_projection.py` preserva las referencias anteriores al añadir nuevas observaciones, deduplicando por artifact_id y reflejando cualquier fallo de hidratación.
- `tests/evaluation/core/common_metrics.py` reconoce separadores de miles Unicode al comparar anclas y cifras.
- Pruebas actualizadas o añadidas en `tests/evaluation/test_reporting.py`, `test_core.py`, `test_costs.py` y `tests/api/test_validator_source_orchestration.py`, `test_source_router.py`, `test_evidence_search_units.py`, `test_evaluation_policy.py`, `test_news_handler_document_shape.py`. Se mantienen las anotaciones originales.
- Última suite previa a la revalidación real: **432 passed**, 3 advertencias de deprecación. La prueba HTTP del viewer necesita socket loopback y se ejecutó junto con el conjunto completo de contratos. En fases anteriores se corrigieron fixtures obsoletas de FULL explícito, Kafka `getmany`, política de publicación y coste. Los primeros intentos de tests en sandbox quedaron bloqueados por sockets/hilos locales y se interrumpieron antes de la ejecución final. Tras la corrección del retry GET se ejecutaron además `tests/evaluation/test_reporting.py tests/llm-benchmark/test_llm_benchmark.py`: 40 passed.

## Selección independiente de veinte documentos

El directorio GOLD contiene 11 documentos. Para llegar a 20 sin editar ground truth se añaden los seis casos históricos con veredicto, dos recursos de compatibilidad v1 y el sintético v2 con UNKNOWN. Los dos recursos de compatibilidad comparten textos con sus versiones v2 y representan controles de compatibilidad, por lo que la diversidad de noticias únicas es menor que veinte. El caso histórico largo es una fixture exclusiva de generación sin veredictos y se excluye. `--validate-only` verificó **20 datasets / 40 aserciones anotadas**; `--repetitions 1` recorre exactamente 20 publicaciones secuenciales. Las aserciones realmente generadas pueden variar.

## Comandos de la campaña manual

Ejecutar desde la raíz del repositorio en la VM. Usar estos comandos cuando el resultado global del informe sea GO. Comprobar el contexto y el despliegue:

```bash
cd /home/adminu/blockchain/tfm
[ "$(kubectl config current-context)" = kind-trust-news ] || { echo 'Contexto incorrecto'; exit 1; }
kubectl --context kind-trust-news -n apis get deploy,pods,pvc
curl -kfsS https://localhost:7443/auth/realms/TrustNews/.well-known/openid-configuration >/dev/null
.venv/bin/python -m scripts.security.inspect_s03 --context kind-trust-news --family api --search e2e-evaluation-kind --limit 5
pgrep -af 'skaffold dev -p apis-frontend' || true
df -h .
```

Si existe una sesión `skaffold dev -p apis-frontend`, esperar su estabilización antes del lote. Para evitar los rollouts concurrentes observados, pausar esa sesión con `kill -STOP <PID>` (usar el PID real que muestra `pgrep`) y verificar readiness; una vez terminado el lote reanudarla con `kill -CONT <PID>`. La pausa es reversible y no elimina los recursos. Se recomienda una terminal independiente para la campaña.

Si el acceso anterior falla por ausencia de port-forward, abrir otra terminal en la VM y mantenerla activa:

```bash
kubectl --context kind-trust-news -n kube-system port-forward --address 127.0.0.1 svc/traefik 7443:443
```

Cargar las credenciales privadas en la terminal de ejecución, desactivando el trazado de shell:

```bash
set +x
mapfile -t credentials < <(.venv/bin/python -c 'import json; d=json.load(open("secrets/clients/api-e2e-evaluation-kind.json")); print(d["client_id"]); print(d["client_secret"])')
unset ASSERMETRY_ACCESS_TOKEN ASSERMETRY_USERNAME ASSERMETRY_PASSWORD
export ASSERMETRY_KEYCLOAK_CLIENT_ID="${credentials[0]}" ASSERMETRY_KEYCLOAK_CLIENT_SECRET="${credentials[1]}"
unset credentials
export PYTHONPATH=tests:api
```

Verificar la autenticación efectiva y las capacidades sin consumir cuota:

```bash
.venv/bin/python - <<'PY_PREFLIGHT'
from evaluation.core.order_execution import legacy_client
client, _ = legacy_client('https://localhost:7443/backend', False, 30)
cap = client.get('/capabilities')
assert cap['blockchain_enabled'] is False
assert 'FULL' in cap['evaluation']['levels']
orders = client.get('/orders/list')
print('FULL habilitado; órdenes propias:', len(orders))
PY_PREFLIGHT
```

Preparar la selección y revalidar el total:

```bash
args=(--dataset tests/data/benchmark/resources/cases/official-gold-v0)
for f in tests/data/benchmark/resources/cases/historical/pre-gold-v0/*.json; do
  [[ $f == *long-europe-2025-synthetic-v1.json ]] || args+=(--dataset "$f")
done
args+=(--dataset tests/data/benchmark/resources/cases/v_comptability --dataset tests/data/evaluation/resources/datasets/synthetic-population-v2.json)
.venv/bin/python -m evaluation.pipeline "${args[@]}" --mode full --publish --trace-level FULL --cache COLD --repetitions 1 --validate-only
```

Esperar `{"datasets": 20, "assertions": 40}`. Para la ejecución independiente, reservar un directorio nuevo y conservar la salida en un fichero hermano, ya que el runner exige que el directorio de salida todavía no exista:

```bash
campaign="tests/data/evaluation/artifacts/kind-manual-20-$(date -u +%Y%m%dT%H%M%SZ)"
set -o pipefail
.venv/bin/python -m evaluation.pipeline "${args[@]}" --mode full --publish --trace-level FULL --cache COLD --repetitions 1 --result-timeout 600 --base-url https://localhost:7443/backend --cost-rates tests/evaluation/rates/local-2026-10-25.json --output "$campaign" 2>&1 | tee "$campaign.log"
runner_rc=$?
printf 'runner_exit=%s\ncampaign=%s\n' "$runner_rc" "$campaign"
```

En otra terminal, `tail -f <directorio-de-campaña>.log` permite consultar las fases `order.publish.complete`, `order.poll`, `order.terminal`, `run.persisted` y `campaign.complete`. El `manifest.json` enumera runs de aserción/validador, no órdenes. El resultado correcto requiere código de salida 0, `manifest.status=COMPLETED`, veinte snapshots `*-order.json` con veinte order_id distintos y ausencia de errores técnicos en las validaciones. Revisar los estados terminales, pues algunos estados parciales también son aceptados por el runner. Para verificar los resultados y ejecutar el analizador:

```bash
.venv/bin/python - "$campaign" <<'PY'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
m = json.loads((p / 'manifest.json').read_text())
orders = [json.loads(f.read_text()) for f in p.glob('*-order.json')]
print('manifest:', m['status'], 'fallos:', len(m['failures']))
print('órdenes:', len(orders), 'ids distintos:', len({o['order_id'] for o in orders}))
for o in orders:
    print(o['order_id'], o.get('status'), o.get('evaluation', {}).get('level'), o.get('evaluation', {}).get('cache_mode'))
PY
.venv/bin/python -m evaluation.pipeline --analyze "$campaign"
```

Después iniciar el viewer (terminal separada en la VM):

```bash
PYTHONPATH=tests:api .venv/bin/python -m evaluation.viewer.server --artifacts-root tests/data/evaluation/artifacts --host 127.0.0.1 --port 8765
```

Desde Windows abrir un túnel SSH a la VM (sustituir `VM_PRIVADA` por el nombre o dirección de la VM que usa habitualmente el operador):

```powershell
ssh -N -L 8765:127.0.0.1:8765 adminu@VM_PRIVADA
```

Abrir `http://127.0.0.1:8765/` en el navegador Windows y seleccionar la campaña por nombre. Si ya hay un viewer activo en ese puerto, reutilizarlo.

El runner actual no permite reanudar una campaña con un output ya existente. Si se interrumpe, conservar el log, manifest y todos los snapshots. Una publicación puede haber creado una orden aun si no devolvió ID; autenticar y consultar `/orders/list` con el cliente reutilizado para reconciliarla antes de publicar cualquier caso restante. Para importar una orden ya descargada de `/orders/{order_id}?include_evaluation=true`, ejecutar `evaluation.pipeline --dataset <fichero-original> --mode full --order <snapshot.json> --output <directorio-nuevo>` sin `--publish`. No lanzar de nuevo la selección completa si se desconoce cuántas órdenes creó. El balance restante de cuota debe ser al menos veinte al comenzar una campaña nueva. Para recuperar un snapshot terminal concreto, con las variables de autenticación ya cargadas, sustituir el ID y el archivo de salida por los reales:

```bash
order_id='UUID-DE-LA-ORDEN-EXISTENTE'
snapshot="${campaign}/recovered-${order_id}.json"
.venv/bin/python - "$order_id" "$snapshot" <<'PY_RECOVER'
import sys
from pathlib import Path
from evaluation.core.order_execution import legacy_client
from evaluation.core.artifacts import write_json
client, _ = legacy_client('https://localhost:7443/backend', False, 30)
order = client.get(f'/orders/{sys.argv[1]}?include_evaluation=true')
write_json(Path(sys.argv[2]), order)
print('orden:', order['order_id'], 'estado:', order['status'])
PY_RECOVER
```

Sólo después de confirmar el estado terminal, importar con `--order`. Si la campaña quedó interrumpida, crear una nueva campaña que incluya únicamente ficheros de los casos aún no publicados, a partir de los IDs de dataset y order_id que constan en el log. La selección de los veinte original debe quedar archivada. 
