# ARQUITECTURA RAG MULTIFUENTE — Paso Cero
## Documento tecnico para el ingeniero de software responsable

> Fecha: 2026-08-02
> Autor: Product / Arquitectura
> Estado: DISENO — no construir sin leer completo
> Prerequisito: `tests/harness_produccion.py --si` verde ANTES de cualquier cambio

---

## 1. CONTEXTO: LO QUE EXISTE HOY

El sistema actual tiene un pipeline RAG agentico que opera por RAMA DE DERECHO.
Cada rama tiene su propio indice FAISS + BM25 construido desde el corpus de
jurisprudencias cargado manualmente.

El entry point de busqueda es `buscar_con_evaluacion()` en `search.py`.
El retriever por defecto en produccion es el ROUTER (`router/retriever_router.py`).
El pipeline hibrido (FAISS + BM25 + RRF + Reranker + Loop agentico) es el fallback
y tambien el corazon del sistema.

Ramas actuales:
- COMEX
- FISCAL
- LABORAL
- VIAL
- CORP

---

## 2. LA VISION: RAG MULTIFUENTE POR RAMA

La intencion es que cada rama de derecho tenga 3 fuentes de informacion
separadas pero consultadas en paralelo por cada query:

```
RAMA: COMEX
├── FAISS_comex_ley        ← texto consolidado de leyes vigentes (DOF)
├── FAISS_comex_juris      ← jurisprudencias SCJN (ya existe, ampliar)
└── FAISS_comex_gaceta     ← acuerdos y circulares (Gaceta del SJF)

RAMA: FISCAL
├── FAISS_fiscal_ley
├── FAISS_fiscal_juris
└── FAISS_fiscal_gaceta

... (mismo patron para LABORAL, VIAL, CORP)
```

Cuando el usuario hace una consulta en COMEX, el sistema busca en los 3 indices
de COMEX en paralelo, fusiona los resultados con RRF ponderado y genera una
respuesta que puede contrastar:
- Lo que dice la norma vigente (ley del DOF)
- Lo que dice el criterio obligatorio (jurisprudencia SCJN)
- Lo que dice el acuerdo de aplicacion (Gaceta)

---

## 3. FUENTES, PROFUNDIDAD HISTORICA Y ACTUALIZACION

### 3.1 DOF — Diario Oficial de la Federacion

**Fuente:** dof.gob.mx
**Que indexar:**
- Texto CONSOLIDADO vigente de cada ley por rama (no el DOF historico completo).
  El DOF ya publica textos consolidados con todas las reformas aplicadas.
  Esto es la BASE INICIAL (una descarga por ley).
- Desde hoy en adelante: actualizacion DIARIA de lo nuevo publicado.

**Profundidad historica recomendada:**
No se necesita el DOF desde 1917. Se necesita la ley vigente HOY.
Los textos consolidados ya incorporan todas las reformas hasta la fecha.

**Actualizacion:**
- Scheduler diario (lunes a viernes, DOF no publica sabado/domingo)
- Scraper a dof.gob.mx — el PDF del dia
- Clasificador de rama (Haiku) decide a que FAISS_X_ley va el documento nuevo
- Si el documento modifica un articulo ya indexado: REEMPLAZAR el chunk viejo,
  no agregar encima (ver Falla #5 mas abajo)

### 3.2 JURISPRUDENCIAS — Semanario Judicial de la Federacion

**Fuente:** sjf2.scjn.gob.mx (API REST publica, no requiere credenciales basicas)
**Que indexar:**
- Jurisprudencias obligatorias: desde 2015 a hoy (~10 anos)
- Tesis aisladas relevantes: desde 2018 a hoy (~7 anos)
- Criterios del Pleno y Salas: desde la reforma judicial 2021 a hoy
- Volumen estimado por materia: 2,000 a 8,000 tesis — manejable

**Actualizacion:**
- Scheduler semanal durante periodos ordinarios de sesion de la SCJN
- API SJF2: parametros de fecha y materia (ejemplo: materia=ADMINISTRATIVA, desde=2026-07-26)
- Solo descargar tesis nuevas desde la ultima fecha indexada (incremental)
- Clasificar por rama con Haiku antes de indexar

### 3.3 GACETA DEL SEMANARIO JUDICIAL

**Fuente:** sjf2.scjn.gob.mx/semanario/gaceta (mismo ecosistema que juris)
**Que indexar:**
- Acuerdos del Pleno vigentes: desde 2020 a hoy
- Criterios de Tribunales Colegiados: desde 2018 a hoy
- Acuerdos SAT, IMSS, INFONAVIT relevantes por materia: desde 2020

**Actualizacion:**
- Scheduler quincenal o mensual (la Gaceta publica con menos frecuencia)
- Mismo mecanismo: API SJF2 con filtro de tipo=ACUERDO y fecha

---

## 4. NORMATIVA DE NUMERACION EN LEYES MEXICANAS — LECTURA OBLIGATORIA

Este punto es critico para el chunker (`pipeline.py`) y para el retriever.
Las leyes mexicanas NO tienen un formato uniforme de numeracion de articulos.
Ignorar esto ya esta causando bugs en produccion (chunks rotos, articulos
recuperados a la mitad, referencias cruzadas que no resuelven).

Los formatos existentes en el corpus actual son:

### Formato A — Numeral simple
```
Artículo 1.
Artículo 76.
Artículo 151.
```
Usado en: Ley Aduanera, CFF, LFT, Ley de Caminos.

### Formato B — Numero con letra (Bis, Ter, etc. o sufijo letra)
```
Artículo 1A.
Artículo 76 Bis.
Artículo 76 Bis 1.
Artículo 32-A.
Artículo 32-D.
```
Usado en: CFF, SAT, muchos reglamentos federales.
El guion y la letra son PARTE del identificador. "Art. 32" != "Art. 32-A".
Un regex que no capture el sufijo va a partir el chunk en el lugar equivocado
o va a recuperar el articulo equivocado cuando el usuario cita "32-A".

### Formato C — Numeracion jerarquica con puntos
```
1.4.5.6  Disposicion general
1.4.5.7  Excepcion
Articulo 2.1.3
```
Usado en: Normas Oficiales Mexicanas (NOMs), circulares de COFEPRIS,
algunos acuerdos de la Gaceta y reglamentos tecnicos.
El chunker tiene que tratar "1.4.5.6" como UN identificador, no como
4 numeros separados ni como una fecha ni como una lista.

### Formato D — Fracciones y literales dentro de un articulo
```
Artículo 151.
  I. Primera fraccion
  II. Segunda fraccion
     a) Primer inciso
     b) Segundo inciso
```
Usado en: casi todas las leyes. El chunk de "Art. 151, fraccion II, inciso b)"
es una unidad legal independiente. Si el chunker rompe en el articulo sin
respetar las fracciones, el LLM recibe contexto incompleto.

### Implicaciones tecnicas para el equipo:

1. El regex de deteccion de inicio de articulo en `pipeline.py` debe cubrir
   todos los patrones anteriores. Un solo regex no alcanza — usar lista de
   patrones con prioridad.

2. El metadata de cada chunk DEBE incluir:
   `{"articulo": "32-A", "fraccion": "II", "inciso": "b", "ley": "CFF", "version_fecha": "2023-12-15"}`
   Sin ese metadata, el retriever no puede hacer busqueda exacta por referencia
   cuando el usuario cita directamente "articulo 32-A fraccion II del CFF".

3. En el reranker y el evaluador de grounding, cuando la query menciona un
   identificador especifico (ej. "Art. 32-A"), el sistema debe hacer MATCH EXACTO
   de ese identificador antes de hacer match semantico. Un chunk del Art. 32
   sin sufijo NO es respuesta valida para una query sobre Art. 32-A.

4. Normalizar el identificador al indexar y al buscar:
   - "Artículo 32-A" = "Art. 32-A" = "articulo 32-a" — todo al mismo key
   - "1.4.5.6" tratarlo como string opaco, no parsearlo como float

---

## 5. FALLAS PREDECIBLES — LISTA PARA MONITOREAR EN PRODUCCION

Estas son las fallas que el sistema VA A TENER si no se previenen desde el diseno.
No son hipoteticas. Son consecuencias directas de la arquitectura.

### Falla #1 — COLISION SEMANTICA (la mas probable, la mas grave)

**Que pasa:** Al agregar 3 fuentes al mismo espacio vectorial por rama, los
embeddings de documentos semanticamente cercanos pero juridicamente distintos
compiten. Un query sobre "multas por no declarar mercancias" puede traer:
- Art. 151 Ley Aduanera (CORRECTO)
- Art. 76 CFF sobre multas fiscales generales (CONFUNDE)
- Tesis de materia FISCAL sobre sanciones (EQUIVOCADO para COMEX)

**Señal de alerta:** Las respuestas citan articulos correctos en su texto
pero de leyes que no aplican al caso especifico del usuario.

**Prevencion:**
- Indices SEPARADOS por fuente (FAISS_comex_ley vs FAISS_comex_juris) — NO mezclar
  en un solo FAISS todo el corpus de COMEX
- Filtro de metadato `fuente` obligatorio en el retriever antes de pasar al reranker
- El reranker debe penalizar chunks cuyo metadato `rama` no coincida con la rama
  detectada del query

### Falla #2 — RETRIEVER AHOGADO (lost in the middle a escala)

**Que pasa:** Con corpus 3x o 4x mas grande, Top-25 candidatos no es suficiente
para encontrar el chunk correcto. El chunk bueno queda fuera del pool del reranker.
El sistema contesta pero no con el fragmento mas relevante.

**Señal de alerta:** El harness muestra que el chunk correcto aparece en posicion
26-35 cuando se audita manualmente pero Top-25 lo excluye.

**Prevencion:**
- Aumentar pool del retriever a Top-40 o Top-50 para indices multifuente
- Medir precision@K antes y despues de agregar cada nueva fuente
- NO aumentar Top-K del generador (mantener Top-12 para Sonnet) — solo ampliar
  el pool intermedio que entra al reranker

### Falla #3 — CONTRADICCION ENTRE FUENTES SIN JERARQUIA (la mas peligrosa para el usuario)

**Que pasa:** La ley del DOF dice X. Una jurisprudencia de 2019 interpretaba X
de otra forma antes de que la ley cambiara. El RAG trae ambas sin saber cual
prevalece. Sonnet genera una respuesta que mezcla criterios y puede citar la
jurisprudencia antigua como si fuera el criterio vigente.

El usuario recibe una respuesta con citas reales pero juridicamente incorrecta.
Es el escenario mas peligroso porque suena autoritativa.

**Jerarquia legal que el sistema debe respetar:**
```
1. Ley vigente (DOF texto consolidado)      ← maxima autoridad
2. Reglamento vigente
3. Jurisprudencia obligatoria (SCJN, reciente)
4. Tesis aislada
5. Acuerdo de Gaceta
```
Y dentro de jurisprudencias: la mas reciente que no haya sido superada por
criterio posterior es la que manda.

**Prevencion:**
- Metadata obligatorio: `{"jerarquia": 1, "version_fecha": "2026-05-01"}` en cada chunk
- El prompt del generador (Sonnet) debe incluir instruccion explicita:
  "Si hay contradiccion entre fuentes, la ley vigente del DOF prevalece sobre
   criterios jurisprudenciales; la jurisprudencia mas reciente supera a la antigua.
   Indica explicitamente cuando existe criterio contradictorio entre fuentes."
- El evaluador de suficiencia debe detectar cuando hay chunks contradictorios
  en el contexto y agregar un flag al metadata de la respuesta

### Falla #4 — CLASIFICADOR DE RAMA FALLA EN DOCUMENTOS MULTI-MATERIA

**Que pasa:** Muchos articulos son multi-rama. El Art. 76 CFF aplica a COMEX
y a FISCAL. Un acuerdo laboral sobre transporte aplica a LABORAL y VIAL.
Si Haiku clasifica a una sola rama, el usuario de la otra nunca lo ve.
Si se duplica en ambas, aumenta ruido en ambos indices.

**Señal de alerta:** Un usuario de FISCAL pregunta sobre algo que existe en
el corpus pero fue indexado solo en COMEX y el sistema dice que no tiene informacion.

**Prevencion:**
- El clasificador debe devolver una lista de ramas con score de confianza,
  no un solo label: `[{"rama": "COMEX", "score": 0.85}, {"rama": "FISCAL", "score": 0.72}]`
- Indexar en todas las ramas cuyo score supere umbral (ej. > 0.65)
- Marcar el chunk con `multi_rama: true` para que el generador pueda mencionarlo
- Auditar manualmente al menos 50 documentos del DOF con este clasificador antes
  de ponerlo en produccion

### Falla #5 — INDICE INCONSISTENTE POR ACTUALIZACION PARCIAL

**Que pasa:** El DOF publica hoy una reforma al Art. 151 Ley Aduanera.
El scheduler agrega el chunk nuevo al FAISS con `add()`. Ahora el indice tiene:
- Art. 151 version 2021 (chunk viejo — DEROGADO PARCIALMENTE)
- Art. 151 version 2026 (chunk nuevo — VIGENTE)

El retriever puede traer cualquiera de los dos dependiendo del embedding.
A veces trae el viejo. Sonnet cita texto derogado como vigente.

**Prevencion:**
- Nunca hacer `add()` puro en FAISS para actualizaciones de articulos existentes
- Mantener un registro de version por chunk: `{"articulo": "151", "ley": "LA", "version_fecha": "2021-05-10"}`
- Al indexar un articulo nuevo: primero ELIMINAR todos los chunks del mismo
  articulo de la misma ley con fecha anterior, luego agregar el nuevo
- Alternativa mas segura para el volumen actual: REBUILD semanal del indice
  completo desde el corpus acumulado (mas lento pero sin riesgo de drift)
- Para produccion con usuarios activos: rebuild en horario de baja carga (madrugada)
  con swap atomico de indices (el indice nuevo reemplaza al viejo en un solo paso)

### Falla #6 — LATENCIA Y COSTO SE DISPARAN

**Que pasa:** El sistema actual ya roza el techo de 30 segundos con 1 FAISS por rama.
Con 3 indices por rama consultados en paralelo:
- 3 busquedas vectoriales + 3 BM25 + merge de RRF = mas trabajo por query
- El pool del reranker crece (de 25 a 50+ candidatos)
- El evaluador de suficiencia tiene mas contexto que evaluar
- El loop agentico puede hacer mas retries si el contexto mezclado confunde
  al evaluador

Estimado: +40% a +80% de latencia por consulta. Costo Haiku puede duplicarse.

**Prevencion:**
- Agregar una fuente a la vez y medir latencia P50/P95 antes de agregar la siguiente
- Las 3 busquedas de FAISS deben correr en paralelo (asyncio o ThreadPoolExecutor),
  NO secuencialmente
- Implementar cache semantico agresivo: si la misma query (o similar) ya fue
  respondida, servir desde cache antes de tocar los indices
- Definir presupuesto maximo de tokens Haiku por consulta y no superarlo aunque
  haya mas candidatos disponibles

### Falla #7 — CHUNKS ROTOS POR NUMERACION NO RECONOCIDA

Esta falla ya puede estar ocurriendo hoy. Ver seccion 4 completa.

**Que pasa:** El chunker no reconoce "Artículo 32-A" como inicio de articulo
porque su regex espera "Artículo N" con N numerico puro. El articulo 32-A
queda fusionado con el 32 o cortado a la mitad. El retriever recupera un chunk
que tiene parte del 32 y parte del 32-A mezclados. El generador produce una
respuesta hibrida incorrecta.

Mismo problema con numeracion jerarquica (1.4.5.6) que el parser puede
confundir con una lista, una fecha, o un decimal.

**Señal de alerta:** El harness falla en queries que citan articulos con
sufijo letra (32-A, 76 Bis, etc.) o numeracion de NOM.

**Prevencion:**
- Auditar el chunker actual contra los 4 formatos de numeracion descritos en
  seccion 4 antes de agregar nuevas fuentes
- El regex de deteccion de inicio de articulo debe ser una lista de patrones:
  ```python
  PATRONES_ARTICULO = [
      r'Art[íi]culo\s+\d+[-\s]?[A-Za-z]*[\.\s]',  # 32, 32-A, 32 Bis
      r'Art[íi]culo\s+\d+\s+Bis(\s+\d+)?',          # 76 Bis, 76 Bis 1
      r'^\d+(\.\d+){2,}\s',                          # 1.4.5.6 (NOM)
      r'^[IVX]+\.\s',                                 # fracciones romanas
      r'^[a-z]\)\s',                                  # incisos a) b) c)
  ]
  ```
- El metadata del chunk debe registrar cual patron lo detecto para poder
  auditarlo facilmente

---

## 6. PLAN DE INTEGRACION (ORDEN CORRECTO)

La regla es: arreglar antes de agregar. El orden importa.

```
FASE 0 (ANTES DE TODO)
  Correr harness_produccion.py --si y dejarlo verde.
  Auditar chunker contra los 4 formatos de numeracion (seccion 4).
  Fix de chunks rotos si se detectan. Harness verde de nuevo.

FASE 1 — DOF (primera fuente nueva)
  Base inicial: descargar textos consolidados vigentes de leyes por rama.
  Construir FAISS_X_ley para cada rama con esos textos.
  Integrar al retriever como tercera fuente paralela.
  Harness verde. Medir latencia. Si latencia supera techo: optimizar antes de fase 2.

FASE 2 — JURISPRUDENCIAS (ampliar lo que existe)
  El FAISS de jurisprudencias ya existe. Ampliarlo con ingesta de SJF2 API.
  Cobertura: 2015 a hoy por materia.
  Agregar scheduler semanal.
  Harness verde.

FASE 3 — GACETA
  Construir FAISS_X_gaceta para cada rama desde SJF2 API tipo=ACUERDO.
  Cobertura: 2020 a hoy.
  Agregar scheduler quincenal.
  Harness verde.

FASE 4 — JERARQUIA Y CONTRADICCION
  Implementar logica de jerarquia en el prompt del generador.
  Agregar flag de contradiccion al evaluador.
  Harness verde.
```

---

## 7. METADATA MINIMO OBLIGATORIO POR CHUNK

Cada chunk indexado en cualquier FAISS debe tener este metadata:

```json
{
  "fuente": "DOF|JURIS|GACETA",
  "rama": "COMEX|FISCAL|LABORAL|VIAL|CORP",
  "multi_rama": false,
  "ley": "Ley Aduanera",
  "articulo": "151",
  "fraccion": "II",
  "inciso": "b",
  "jerarquia": 1,
  "version_fecha": "2026-05-01",
  "patron_numeracion": "simple|sufijo_letra|jerarquico|fraccion",
  "id_scjn": null
}
```

Sin este metadata el sistema no puede hacer busqueda exacta por referencia,
no puede resolver contradicciones entre fuentes y no puede hacer actualizaciones
incrementales sin riesgo de dejar chunks viejos en el indice.

---

## 8. LO QUE NO TOCAR

- El generador Sonnet: no modificar su prompt base hasta tener harness verde
  con las nuevas fuentes integradas.
- La estrategia de pesos RRF actual (BM25 x2): no cambiar sin baseline medido.
- El loop agentico (numero de retries, criterio de suficiencia): estable, no tocar.
- `buscar_con_evaluacion()` como entry point: cualquier nueva fuente se integra
  DENTRO de este flujo, no como un entry point paralelo.

---

## 9. COMO SABER QUE EL SISTEMA ESTA FUNCIONANDO

El sistema multifuente esta funcionando correctamente cuando:

1. El harness_produccion.py pasa verde con queries de cada rama y cada fuente
2. Una query que cita un articulo especifico (ej. "Art. 32-A del CFF") recupera
   ESE articulo, no el 32 sin sufijo
3. Una query sobre un tema donde hay jurisprudencia reciente que supera a una
   antigua, el generador cita la reciente y menciona que la antigua fue superada
4. La latencia P95 no supera el techo de 30 segundos
5. Al publicar una reforma en el DOF y correr el scheduler, el articulo reformado
   se actualiza en el indice y la respuesta refleja la version nueva, no la vieja

---

> Este documento debe actualizarse cada vez que se complete una fase
> o se descubra una nueva falla no listada aqui.
> Agregar la falla nueva a la seccion 5 con su señal de alerta y prevencion.
