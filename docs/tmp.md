# Análisis P1 — Generación de aserciones

He revisado el código del generador, el prompt realmente desplegado en kind, los contratos de datos y las órdenes almacenadas en MongoDB.

**Mi conclusión es que P1 debe tener la máxima prioridad.** El generador produce aserciones estructuralmente válidas que pueden contener errores semánticos capaces de condicionar toda la cadena de validación.

El problema más relevante es que una aserción aparentemente correcta puede llevar asociados metadatos incorrectos que dirigen la búsqueda hacia evidencias equivocadas.

## 1. Configuración actual de kind

He comprobado que el código del generador, el prompt base y su extensión desplegados coinciden con los del repositorio mediante sus hashes.

| Parámetro | Configuración |
|---|---|
| Modelo | `openai/gpt-oss-120b` |
| Proveedor | OpenRouter |
| Proveedor preferente configurado | Cerebras FP16 |
| Reasoning | Low |
| Temperatura del despliegue | 0,1 |
| Máximo de aserciones | 7 |
| Generación | Una petición estructurada con posibilidad de reparación |
| Taxonomía | `routing-taxonomy-v2` |

El prompt efectivo se construye a partir de tres componentes.

| Componente | Responsabilidad |
|---|---|
| [Prompt base](k8s/apis/generate-asertions/configmap.yaml) | Selección, redacción, contexto y formato JSON |
| [Extensión de kind](k8s/apis/generate-asertions/overlays/local/patch-classification.yaml) | Clasificación semántica y ejemplos |
| [Construcción dinámica](api/generate-asertions/main.py#L124) | Taxonomía, categorías, jurisdicciones, restricciones y texto original |

La temperatura puede modificarse dinámicamente desde Administración. Tampoco puedo garantizar que todas las órdenes históricas utilizaran exactamente la plantilla desplegada hoy.

## 2. Resultados observados en kind

He inspeccionado las 516 órdenes existentes.

| Indicador | Resultado |
|---|---:|
| Órdenes totales | 516 |
| Aserciones almacenadas | 887 |
| Órdenes con modelo de generación identificado | 74 |
| Órdenes sin métricas de generación | 442 |
| Noticias distintas con modelo identificado | 28 |
| Aserciones con modelo identificado | 250 |
| Aserciones con redacción distinta | 216 |

Para evaluar el comportamiento del generador utilizo principalmente las **250 aserciones cuya generación está identificada**. Las restantes pueden proceder de versiones anteriores o de publicaciones con aserciones previamente preparadas.

### 2.1. Calidad estructural

| Resultado registrado | Órdenes |
|---|---:|
| Generación completa | 60 |
| Generación parcial | 2 |
| Generación fallida | 1 |
| Sin clasificación histórica del resultado | 11 |
| Total | 74 |

Se registraron tres aserciones descartadas individualmente.

- Dos incompatibilidades entre categoría y tema.
- Una jurisdicción LOCAL incompleta.

El mecanismo actual de validación estructural funciona razonablemente bien. Sin embargo, aceptar un JSON válido no garantiza que represente fielmente la noticia.

### 2.2. Calidad contextual

Sobre las 250 aserciones identificadas he realizado comprobaciones de consistencia entre texto original, aserción, contexto y consultas.

| Indicador | Casos | Porcentaje |
|---|---:|---:|
| Sin entidades | 97 | 38,8 % |
| Sin contexto temporal | 31 | 12,4 % |
| Sin localizaciones | 18 | 7,2 % |
| Jurisdicción UNKNOWN | 20 | 8,0 % |
| Algún año ausente del texto original | 24 | 9,6 % |
| Año marcado como explícito pero ausente de la aserción | 18 | 7,2 % |
| Año de la aserción ausente de la consulta sugerida | 12 | 4,8 % |
| Año de la aserción ausente del contexto temporal | 7 | 2,8 % |
| Una única consulta sugerida | 232 | 92,8 % |
| Dos consultas sugeridas | 18 | 7,2 % |
| Sin consultas sugeridas | 0 | 0 % |

Estos indicadores se solapan y requieren revisión semántica. Una aserción puede legítimamente carecer de fecha o entidad. También puede contener un año deducido correctamente de una referencia relativa.

Lo preocupante es la aparición de fechas sin respaldo y las contradicciones entre campos.

## 3. Caso real especialmente representativo

### Misma noticia, cuatro generaciones diferentes

He encontrado seis órdenes con exactamente el mismo texto de la noticia hotelera que analizábamos. Cuatro tienen identificado el modelo de generación y la misma versión de configuración, la 32.

El fragmento original dice:

> El peso de este segmento sobre el total se elevó hasta en torno al 39% hasta septiembre, unos 1.140 millones.

El texto completo contiene los años 2019, 2025 y 2026. **No contiene 2024.**

Sin embargo, las generaciones produjeron lo siguiente.

| Orden abreviada | Ámbito generado | Periodo generado | Origen | Confianza | Resultado final |
|---|---|---|---|---:|---|
| `223ee8cc` | Madrid | 2026 | Explicit | 0,9 | TRUE |
| `20da1539` | España | 2025 | Explicit | 0,9 | TRUE |
| `3195c7f7` | Madrid | 2024 | Explicit | 0,9 | UNKNOWN |
| `2463ed50` | España | Septiembre 2025 | Explicit | 0,9 | TRUE |

Hay tres problemas graves.

- El mismo dato cambia de ámbito territorial entre Madrid y España.
- El periodo cambia entre tres años diferentes.
- Todas las interpretaciones reciben una confianza del 90 %.

El resultado TRUE de alguna de estas ejecuciones tampoco demuestra que la extracción sea correcta.

### Consecuencia sobre Evidence Search

Las consultas generadas incluyen:

```text
inversión hotel lujo Madrid 1.140 millones 2026

inversión hoteles lujo España 2025 CBRE

inversión hotelera lujo Madrid 2024 CBRE

inversión hotels luxury Spain 1.14 billion September 2025 CBRE
```

Estamos pidiendo al buscador que resuelva cuatro problemas diferentes partiendo del mismo texto.

**Este es un fallo de generación anterior al Source Router, Evidence Search y los validadores.**

### Segundo ejemplo: inversión total de 2.992 millones

| Orden | Periodo utilizado | Veredicto final |
|---|---|---|
| `223ee8cc` | 2026 | TRUE |
| `20da1539` | 2025 | FALSE |
| `3195c7f7` | 2024 | FALSE |
| `2463ed50` | 2025 | FALSE |

La variación es especialmente importante porque puede provocar falsos negativos además de UNKNOWN.

No se puede atribuir toda la diferencia exclusivamente a P1, dado que también cambian las evidencias recuperadas y pueden cambiar las configuraciones posteriores.

### Orden original que estamos investigando

La orden `31fbc7c5-ef83-40f7-b8f2-840b02817c00` carece de métricas de generación identificables.

Por tanto, no puedo atribuir directamente al modelo su aserción truncada o sus posibles modificaciones. Sí he confirmado que otra generación identificada, `3195c7f7`, introdujo igualmente el año 2024 en cuatro aserciones de esta misma noticia.

## 4. Otros problemas reales detectados

### 4.1. Contaminación temporal entre campos

En la orden `8115b314`, sobre un estudio internacional de bienestar, se observa lo siguiente.

| Campo | Valor |
|---|---|
| Años presentes en la noticia | 2010 y 2022 |
| Contexto temporal generado | 2024 |
| Año utilizado en varias consultas | 2023 |
| Origen declarado | Inferred |

Una aserción contiene:

> En el mismo estudio, España obtuvo una puntuación de 4 sobre 10…

Su consulta sugerida es:

```text
puntuación bienestar España 4 2023
```

Se pierde el referente del estudio y se introduce un año diferente al del contexto.

De las 23 aserciones cuyo contexto temporal contiene años ausentes del original:

- 12 los declaran explícitos.
- 11 los declaran inferidos.
- 17 asignan confianza 0,9.
- 6 asignan confianza 0,8.

La confianza declarada por el modelo tiene poca utilidad como control automático de estos casos.

### 4.2. Clasificación semántica incorrecta

La siguiente afirmación de la orden investigada:

> Los hoteles de lujo representan el 12 % del total de hoteles en Madrid…

Fue clasificada como:

```json
{
  "topic_code": "DEMOGRAPHY",
  "evidence_kind": "STATISTICAL_DATA"
}
```

Posteriormente, LOCAL recuperó un documento sobre migraciones y censos de población en Estados Unidos.

La relación entre la clasificación y la evidencia recuperada es coherente con el fallo observado.

La extensión actual del prompt ya explica que `DEMOGRAPHY` corresponde a poblaciones. Aun así, el sistema permite aceptar una clasificación semánticamente equivocada si cumple el contrato estructural.

### 4.3. Pérdida de identidad del productor

El prompt actual ordena eliminar fórmulas como «según X».

Esto es adecuado para limpiar la redacción, pero puede perjudicar la identificación de quién produjo los datos.

En esta cadena es fundamental conservar separadamente:

- La entidad que publica la noticia.
- La entidad que produce el dato.
- El nombre del informe.
- La entidad sobre la que trata la afirmación.

El contrato actual permite representar buena parte de esta información mediante las entidades y sus roles. Su utilización debe ser mucho más consistente.

### 4.4. Consultas excesivamente dependientes de una única formulación

El 92,8 % de las aserciones identificadas genera una sola consulta sugerida.

Evidence Search puede enriquecerla y relajarla posteriormente, pero parte de una propuesta semántica muy limitada.

Cuando esa propuesta contiene un año equivocado o una entidad incorrecta, puede contaminar varias búsquedas sucesivas.

## 5. Comportamiento con las siete aserciones de prueba originales

También he localizado las dos noticias sintéticas que utilizamos anteriormente.

| Noticia | Ejecuciones | Aserciones generadas | Estabilidad del número |
|---|---:|---:|---:|
| España, Alemania y Francia | 10 | 30 | 100 % |
| Suecia, Alemania, Italia y España | 5 | 20 | 100 % |

### Estabilidad de la clasificación

| Aserción | Tema observado | Coincidencia mayoritaria |
|---|---|---:|
| Población española | DEMOGRAPHY | 10/10 |
| Inflación alemana | ECONOMY_MACRO | 10/10 |
| Renovables francesas | ENERGY | 10/10 |
| Vacunación sueca | HEALTH_PUBLIC_HEALTH | 5/5 |
| Emisiones alemanas | ENERGY | 4/5 |
| Turismo italiano | CULTURE | 5/5 |
| Educación española | EDUCATION | 5/5 |

En la segunda noticia, tres de las cuatro afirmaciones perdieron simultáneamente el contexto de 2025 en una de las cinco ejecuciones.

También encontré una reformulación de la afirmación sueca que convierte «su autoridad sanitaria» en «Agencia Nacional de Salud Sueca», introduciendo una denominación que no figura en el texto aportado.

**El generador se comporta mejor con noticias cortas y explícitas.** Las dificultades aumentan con noticias extensas, referencias relativas, varias fechas y múltiples sujetos. La muestra histórica es pequeña y contiene repeticiones, por lo que todavía hay que medir esta diferencia mediante una campaña controlada.

---

## 6. Auditoría del prompt actual

| Instrucción actual | Evaluación | Mejora necesaria |
|---|---|---|
| Extraer hechos centrales | Adecuada | Mantener |
| Una proposición por aserción | Adecuada, cumplimiento irregular | Precisar cuándo dividir comparaciones |
| No inventar información | Insuficiente | Exigir respaldo identificable en el original |
| Eliminar atribuciones | Puede perder información | Conservar productor e informe en metadatos |
| Utilizar contexto explícito e inferido | Ambigua | Definir su procedencia respecto al original |
| Generar consultas autónomas | Insuficiente | Diversificar consultas por objetivo |
| Clasificación semántica | Mejorada, todavía inestable | Clasificar el indicador y su sujeto |
| Confianza entre 0 y 1 | Poco discriminante | Calibrar y contrastar con comprobaciones |
| JSON estructurado | Adecuado | Mantener |
| Máximo de siete aserciones | Razonable como límite actual | Medir pérdida de cobertura |

### El problema conceptual más importante del prompt

Actualmente se establece que un dato es explícito si aparece en la aserción generada.

Esto permite la siguiente secuencia:

```text
Noticia original
    ↓
El modelo introduce 2024
    ↓
La aserción generada contiene 2024
    ↓
El modelo considera 2024 explícito
    ↓
La consulta busca evidencias de 2024
```

La referencia para determinar la procedencia debe ser el documento original.

Una aserción generada no puede acreditar por sí misma la procedencia de los datos que contiene.

## 7. Limitaciones del código actual

El generador ya dispone de mecanismos aprovechables.

- [Construcción del prompt](api/generate-asertions/main.py#L124).
- [Validación y descarte individual](api/generate-asertions/main.py#L262).
- [Reparación estructurada](api/generate-asertions/main.py#L311).
- [Modelo Assertion](api/common/models/async_models.py#L42).
- [Contrato de contexto y búsqueda](api/common/models/protocol_models.py#L157).

Actualmente se comprueban principalmente:

- Esquema JSON.
- Tipos y enumeraciones.
- Compatibilidad entre tema y categoría.
- Estructura de jurisdicción.
- Número máximo de aserciones.

Faltan comprobaciones específicas de fidelidad semántica.

| Comprobación | Actual |
|---|---|
| Año respaldado por la noticia | No |
| Importe asociado al sujeto correcto | No |
| Porcentaje asociado al denominador correcto | No |
| Correspondencia entre fecha y consulta | No |
| Correspondencia entre productor y estudio | No |
| Aserción independiente de otras | Sin comprobación específica |
| Detección de texto incompleto | Sin comprobación específica |
| Cobertura de los hechos centrales | Sin evaluación automática en producción |

El mecanismo de reparación actual está orientado al incumplimiento del esquema. Una fecha inventada que tenga un formato válido puede atravesarlo sin problemas.

---

# 8. Estrategia de mejora P1 propuesta

Propongo subdividir P1 en seis actuaciones.

## P1.1 — Fidelidad al documento original

**Prioridad crítica.**

Modificar el prompt para exigir que cada aserción conserve la relación entre los siguientes elementos.

- Sujeto.
- Indicador.
- Valor.
- Unidad.
- Denominador.
- Ámbito territorial.
- Periodo observado.
- Productor del dato.

Evitar completar datos ausentes únicamente para conseguir una aserción más específica.

Ejemplo de regla candidata para el prompt:

> Cada cifra, fecha, entidad y ámbito territorial debe estar respaldado por el texto original. No asignes a un indicador la fecha de otro indicador. Si el periodo exacto no puede determinarse, conserva la expresión temporal disponible y omite el año desconocido.

## P1.2 — Contexto temporal y territorial

Distinguir sistemáticamente:

- Fecha de publicación de la noticia.
- Fecha de publicación del informe.
- Periodo de observación del dato.
- Periodo de comparación.
- Fecha de entrada en vigor de una medida.

Para el ejemplo hotelero, «hasta septiembre» debe mantenerse sin año cuando no exista suficiente información para resolverlo.

El mismo principio debe aplicarse a las localizaciones. Que una noticia trate sobre Madrid no implica que todas las cifras que contiene correspondan a Madrid.

## P1.3 — Identificación del productor de información

Aprovechar `context.entities` y el rol `SOURCE` existentes para preservar:

- Institución responsable.
- Empresa productora.
- Estudio o informe identificado.
- Organismo responsable del indicador.

Esto permitiría mejorar directamente la entrada de Source Router sin introducir listas específicas de empresas o dominios.

## P1.4 — Generación de consultas complementarias

Probar dos consultas por aserción con objetivos diferentes.

| Consulta | Objetivo |
|---|---|
| A | Localizar el informe, documento o productor responsable |
| B | Obtener el valor real del indicador de forma neutral |

Ejemplo ilustrativo para el incremento de precios hoteleros:

```text
CBRE European Luxury Hotels Madrid ADR 2019 2025
```

```text
Madrid luxury hotel average daily rate change 2019 2025
```

La segunda consulta evita condicionar la búsqueda al resultado del 90 %. Así aumenta la posibilidad de encontrar evidencias que contradigan la afirmación.

Esta mejora es especialmente importante para aumentar los resultados FALSE.

## P1.5 — Control de consistencia posterior a la generación

Incorporar un mecanismo reutilizable de comprobación entre el documento original y la salida estructurada.

| Control | Actuación propuesta |
|---|---|
| Año sin respaldo identificable | Marcar para revisión o reparación |
| Fecha contradictoria entre campos | Revisar el contexto afectado |
| Cifra o unidad modificada | Revisar fidelidad |
| Consulta con información inventada | Regenerar la consulta |
| Referencia ambigua | Completar únicamente si existe respaldo |
| Jurisdicción inconsistente | Aplicar los controles compartidos existentes |
| Aserción incompleta | Reparar o descartar individualmente |

Estas comprobaciones deben considerar equivalencias numéricas, expresiones relativas y cálculos legítimos. Una diferencia literal no basta para declarar incorrecta una aserción.

Mantendría inicialmente una sola llamada ordinaria al modelo y evaluaría una reparación selectiva únicamente para las inconsistencias detectadas.

## P1.6 — Trazabilidad de la generación

Para poder diagnosticar correctamente cada orden, registrar en evaluación:

- Versión y hash del prompt efectivo.
- Modelo y configuración.
- Aserción generada inicialmente.
- Aserción finalmente enviada a validación.
- Incidencias de consistencia.
- Correcciones realizadas.
- Procedencia del contexto.
- Consultas finales.

Reutilizaría la infraestructura de evaluación existente, respetando sus políticas de captura y almacenamiento.

---

# 9. Campaña de evaluación propuesta

Reaprovecharía el motor [Generation Option F](tests/llm-benchmark/generation_option_f.py), los [tests del generador](tests/api/test_generate_assertions_units.py) y el motor de evaluación E2E existente.

Mantendría el modelo actual para aislar el efecto del prompt.

### Variantes

| Variante | Cambios |
|---|---|
| A | Prompt actual de kind |
| B | Fidelidad al original y contexto temporal |
| C | B + productor, ámbito territorial y clasificación |
| D | C + consultas complementarias y comprobación de consistencia |

### Distribución inicial propuesta

| Dataset | Noticias |
|---|---:|
| Casos sintéticos originales | 2 |
| Noticias históricas extensas de kind | 6 |
| Casos con ambigüedad temporal | 4 |
| Casos con varias jurisdicciones | 3 |
| Casos con productores privados | 3 |
| Casos de control negativos | 2 |
| **Total** | **20** |

Cuatro variantes por veinte noticias representarían **80 generaciones iniciales**, dejando margen para medir reparaciones dentro de un eventual límite de 100 llamadas. Las validaciones posteriores requerirían contabilización independiente.

### Métricas que utilizaría

| Métrica | Objetivo inicial propuesto |
|---|---:|
| Fidelidad de cifras y unidades | ≥ 99 % |
| Fidelidad temporal | ≥ 98 % |
| Identificación correcta del ámbito territorial | ≥ 95 % |
| Clasificación temática correcta | ≥ 95 % |
| Identificación de productores presentes | ≥ 95 % |
| Consultas coherentes con la aserción | ≥ 98 % |
| Aserciones autocontenidas | ≥ 98 % |
| Pérdida de hechos centrales | ≤ 5 % |
| Fechas inventadas | 0 |
| Incremento del coste medio | ≤ 15 % |

Son objetivos de evaluación propuestos. La muestra inicial serviría para seleccionar candidatos y detectar regresiones, sin acreditar estadísticamente por sí sola todos esos umbrales.

# 10. Recomendación final

Mi orden de implementación sería:

| Orden | Actuación | Impacto esperado |
|---|---|---|
| 1 | Corregir la procedencia del contexto temporal | Muy alto |
| 2 | Preservar sujeto, cifra, denominador y territorio | Muy alto |
| 3 | Preservar productor y documento de referencia | Muy alto |
| 4 | Generar consultas neutrales complementarias | Muy alto |
| 5 | Incorporar controles de consistencia | Alto |
| 6 | Afinar clasificación temática | Alto |
| 7 | Evaluar modelos alternativos | Posterior |

**Mantendría `openai/gpt-oss-120b` durante esta fase.** Tenemos evidencia suficiente de problemas en la construcción del contexto como para trabajar primero sobre el prompt y los controles del generador.

La métrica definitiva de P1 debe ser cuántos hechos del documento original terminan correctamente extraídos, encuentran evidencia independiente y reciben un TRUE o FALSE correcto.

Una reducción de UNKNOWN acompañada de fechas inventadas o afirmaciones alteradas sería una regresión.

He realizado únicamente análisis de código y consultas de lectura sobre kind. No he modificado el repositorio ni ejecutado nuevas inferencias.