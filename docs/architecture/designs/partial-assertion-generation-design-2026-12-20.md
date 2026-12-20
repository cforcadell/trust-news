# Propuesta — Generación de aserciones con aceptación parcial

Fecha: 2026-12-20. Objetivo: v0.0.14. Aprobada e implementada localmente; aceptación real pendiente. Complementa el [diseño de reintentos, errores y cierre E2E](order-e2e-retry-and-completion-design-2026-12-20.md).

## Motivación y evidencia

En kind, la orden `dab5975e-b9ca-4cb9-b279-17e5acc15c89` recibió HTTP 200 del proveedor a las 17:17:13 UTC. La tercera aserción llevaba el tema `TAXATION_PUBLIC_FINANCE` y la categoría 10, incompatible con la taxonomía (categorías admitidas 1 y 3). La validación en `EnrichedAssertion` falló al construir el documento. El diario SQLite del generador conservó `KAFKA_PERMANENT_HANDLER_ERROR`, sin resultado de generación ni mensaje de salida. A las 17:19:48 UTC la orden permanecía en `ASSERTIONS_REQUESTED`, con un único evento de solicitud y sin plazo de validación iniciado. Las restantes candidatas no quedaron persistidas; se desconoce cuántas eran válidas.

La respuesta del LLM usa `AssertionBatch` con elementos `Assertion`. `parse_model_list()` valida toda la lista, y `Assertion.to_enriched()` aplica posteriormente el contrato de `EnrichedAssertion`. La primera excepción aborta el lote. El mecanismo de reparación actual de `acomplete_structured_with_repair()` actúa antes de construir ese documento canónico. El clasificador de Source Router ya conserva las clasificaciones aceptadas cuando otras filas son rechazadas.

Referencias: [generador](../../../api/generate-asertions/main.py), [modelos asíncronos](../../../api/common/models/async_models.py), [documento canónico](../../../api/common/models/protocol_models.py), [taxonomía](../../../api/common/routing_taxonomy.py), [parser común](../../../api/common/utils/llm_json.py), [reparación LLM](../../../api/common/llm/factory.py), [clasificador de Source Router](../../../api/source-router/app/classifier.py).

## Comportamiento propuesto

La unidad de aceptación es cada candidata generada por el LLM. Una candidata inválida se descarta, se registra el motivo y se continúa con las demás. El documento final conserva el texto de la noticia y sólo contiene aserciones válidas.

| Escenario | Comportamiento |
| --- | --- |
| Todas las candidatas válidas | Publicar el documento completo con `assertions_generated`. |
| Una o más candidatas inválidas y al menos una válida | Publicar inmediatamente las válidas, con diagnóstico de generación parcial. |
| Lote interpretable con cero candidatas válidas | Aplicar como máximo la reparación global ya existente si queda presupuesto; si continúa vacío, emitir `assertions_not_generated`. |
| Respuesta completa ilegible, estructura de lote inválida o fallo de proveedor | Aplicar la política común de reintentos/una reparación guiada cuando proceda; si falla, emitir `assertions_not_generated`. |
| Más candidatas que el máximo configurado | Aceptar como máximo `MAX_ASSERTIONS` válidas en orden de aparición y auditar los descartes por límite. |
| Error inesperado al construir el documento final | Emitir fallo de generación estructurado; la orden debe cerrar como `ASSERTIONS_NOT_AVAILABLE`. |

Con al menos una aserción válida, el error de una candidata no provoca una nueva inferencia ni un reintento Kafka de la noticia. Las reparaciones de candidatas individuales quedarían como mejora de calidad opcional y evaluable en desa. Un error de infraestructura, de publicación o de persistencia sigue el contrato transversal de reintentos duraderos, con resultado guardado para su entrega posterior.

## Motor de aceptación por elementos

1. Conservar el JSON Schema estricto enviado a los proveedores. Separar en la factoría LLM el esquema solicitado del criterio de aceptación de las filas recibidas. Reutilizar la lógica de aceptación parcial para respuestas tabulares y listas, siguiendo el patrón existente de Source Router.
2. Validar primero la envoltura JSON del lote y obtener la lista de candidatas. Adaptar el parser común `parse_model_list()` para permitir una política explícita de aceptación parcial con diagnóstico por índice; los consumidores estrictos conservan su política actual.
3. Validar cada elemento con `Assertion` y el contrato definitivo `EnrichedAssertion`, utilizando `to_enriched()` y `validate_topic_category()` existentes. Aplicar los mismos contratos de contexto, jurisdicción, taxonomía y categorías en todos los puntos de entrada del generador. El motor recoge las excepciones de validación causadas por la candidata; las excepciones inesperadas de ejecución se propagan al tratamiento de fallo general.
4. Registrar la posición original y los errores estructurados de cada candidata descartada. Las válidas conservan el orden y contenido factual original. Un elemento no JSON, un tipo incorrecto o un contexto inválido afecta exclusivamente a ese elemento si la envoltura del lote es válida.
5. Construir el documento con `build_assertions_document_v2()`, que ya renumera de forma contigua las aserciones aceptadas (`assertion_id` desde 1, `assertion_index` desde 0). Mantener `MAX_ASSERTIONS=7` como límite vigente de salida. La renumeración sólo ocurre antes de publicar y asignar validadores. Los identificadores originales se conservan únicamente en los metadatos de diagnóstico.
6. Persistir y publicar el resultado definitivo mediante `publish_generation_result()`, reutilizando el resultado guardado en un replay Kafka. La misma función de extracción y aceptación se emplea en generación automática y revisión previa `/extraer`. Las aserciones proporcionadas expresamente por un usuario mantienen validación estricta; un error de entrada debe ser visible para que pueda corregirlo.

Ejemplo hipotético con cinco candidatas:

| Posición original | Resultado | ID definitivo |
| --- | --- | ---: |
| 1 | Válida | 1 |
| 2 | Válida | 2 |
| 3 | Tema/categoría incompatible, descartada | — |
| 4 | Válida | 3 |
| 5 | Válida | 4 |

En LIGHT se asignan validadores y calculan resultados exclusivamente sobre las cuatro aserciones válidas. En BLOCKCHAIN, el documento IPFS y la lista on-chain usan exactamente los mismos IDs contiguos. El detalle del descarte es operativo y queda fuera de `AssertionsDocumentV2` y del documento que se registra en IPFS/blockchain.

## Propagación del diagnóstico

Ampliar los metadatos existentes `execution_metrics` de `AssertionGeneratedPayload` y `AssertionsNotGeneratedPayload`. News Handler ya guarda esos datos en `generation_execution_metrics`. Reutilizar `GenerationValidationIssue` para describir los errores de candidatos con códigos tipados, índice original y ruta del campo; introducir un código `TOPIC_CATEGORY_MISMATCH` para la incoherencia observada, además de los códigos de esquema, contexto y límite. Excluir el texto crudo de la candidata, la respuesta completa del proveedor, credenciales y detalles internos. El detalle adicional de evaluación continúa sujeto a OFF/SUMMARY/FULL, pero los recuentos y motivos compactos del descarte forman parte del contrato funcional de cualquier orden.

Ejemplo de `execution_metrics` para el lote hipotético anterior:

```json
{
  "status": "COMPLETED",
  "generation_outcome": "PARTIAL",
  "candidate_count": 5,
  "assertion_count": 4,
  "discarded_assertion_count": 1,
  "discarded_assertions": [
    {
      "assertion_index": 2,
      "assertion_id": "3",
      "code": "TOPIC_CATEGORY_MISMATCH",
      "location": "categoryId",
      "message": "El tema y la categoría son incompatibles"
    }
  ]
}
```

El índice de diagnóstico empieza en cero y corresponde a la posición del lote original. Los recuentos satisfacen `candidate_count = assertion_count + discarded_assertion_count` para el lote final seleccionado. Para la reparación global se registra separadamente `structured_attempts` (intentos lógicos de prompt, distintos de los reintentos HTTP de transporte) y el diagnóstico de los intentos previos. La GUI y OAuth reciben los mismos datos operativos; la GUI presenta una advertencia en la revisión de aserciones y en Proceso/Resumen de la orden, por ejemplo «4 aserciones generadas; 1 descartada por incoherencia de clasificación».

## Estado de la orden y cuota

News Handler procesa `assertions_generated` normalmente con las candidatas aceptadas. El cierre propuesto para una generación parcial, cuando las validaciones terminan todas, es `VALIDATED_WITH_ERRORS` con motivo de generación parcial, aunque todos los validadores hayan respondido correctamente. Si además faltan respuestas al vencimiento, se conserva `VALIDATED_AUTOMATICALLY` y ambos motivos quedan visibles. Una aserción descartada carece de asignaciones, contador de validaciones pendientes, voto de consenso y cargo de validación. Si una fase posterior impide continuar, se conserva su estado terminal y junto a él la incidencia de generación parcial.

Cuando no se conserva ninguna aserción tras el presupuesto de reparación, publicar `assertions_not_generated` con `error_details`, diagnóstico y número de intentos; News Handler transita a `ASSERTIONS_NOT_AVAILABLE`. En `/extraer`, devolver las aserciones válidas y el diagnóstico en la respuesta existente; si no hay ninguna, devolver un error de generación estructurado en vez de un documento vacío aparentemente exitoso. Completar la construcción del resultado antes de finalizar la operación de cuota de extracción, conservando la política vigente de reserva, consumo o liberación por operación. Una generación parcial sigue siendo una operación aceptada, con una única contabilización. La corrección de órdenes históricas ya bloqueadas queda fuera de la activación automática de esta política.

## Aceptación propuesta

| Caso | Resultado esperado |
| --- | --- |
| Lote íntegramente válido | Mismas aserciones y documento que actualmente. |
| Una candidata con el caso `TAXATION_PUBLIC_FINANCE`/10 | Descarte exclusivo de esa candidata, continuación sin llamada adicional al LLM y motivo visible. |
| Candidatas inválidas al inicio, en medio y al final; tipo o contexto inválido | Aceptación de las restantes y IDs canónicos contiguos. |
| Lote con más de siete candidatas | Salida de hasta siete aserciones válidas y diagnóstico de las excluidas. |
| Todas inválidas o envoltura JSON inválida | Reparación acotada si procede y fallo terminal si continúa vacío, sin noticia pendiente. |
| Fallo inesperado de construcción/publicación y replay | Error operativo visible, resultado durable cuando existe y ausencia de duplicados. |
| LIGHT y BLOCKCHAIN habilitado | Asignaciones, IDs, consenso y cuotas correspondientes exclusivamente a las válidas. |
| GUI/OAuth y `/extraer`, OFF en prod; OFF/SUMMARY/FULL en desa | Recuentos y motivos siempre visibles, contenido funcional equivalente. |
| Benchmark aislado | Reutilizar la misma aceptación por elementos en el motor versionado y registrar descartes; no publicar órdenes. |

La prueba de regresión reproduce la combinación inválida observada rodeada de candidatas válidas, con proveedor simulado. Los casos con generación parcial y validadores correctos deben finalizar en el estado esperado y diferenciarse del caso normal. La aceptación del candidato prod cubre la continuidad funcional y la propagación del descarte; las campañas adicionales de calidad del modelo y trazas FULL pertenecen a desa.

## Verificación local de la implementación

- 94 pruebas de API y contratos correctas, incluyendo el caso de categoría/tema incompatible, descarte de filas inválidas, numeración, cierre de generación fallida, cuota de revisión previa y cierre parcial LIGHT/BLOCKCHAIN.
- 28 pruebas de los motores de benchmark aislado y 14 archivos de pruebas unitarias frontend correctos.
- Pendiente de aceptación integrada en kind/Hetzner. No se han creado ni relanzado órdenes reales.
