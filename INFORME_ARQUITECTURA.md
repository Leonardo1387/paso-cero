# Informe de Arquitectura — Abogado Vial RAG (Paso Cero)
*Generado internamente sin llamadas a API. Fecha: Jun 2026.*

---

## 1. Para que sirve la aplicacion

Un ciudadano en CDMX es detenido por un agente de transito. Tiene panico. Escribe (o dicta por voz) su situacion en lenguaje coloquial: "no traigo licencia, mis placas son del estado". En menos de 30 segundos el sistema le dice exactamente que va a pasarle, cuanto le cuesta, si se llevan su carro y cual es el articulo exacto del Reglamento de Transito CDMX que lo respalda.

El sistema NO inventa nada. Cada afirmacion esta anclada a un fragmento del reglamento real indexado localmente.

---

## 2. Stack tecnologico

| Capa | Componente |
|---|---|
| Frontend | Streamlit (app.py), puerto 8501 |
| Embedding | paraphrase-multilingual-MiniLM-L12-v2 (local, ~/.cache/huggingface) |
| Indice vectorial | FAISS (faiss_index.bin) — 876 chunks del Reglamento CDMX |
| Busqueda lexica | BM25 (rank-bm25) |
| LLM rapido (orquestacion) | claude-haiku-4-5 via anthropic SDK |
| LLM generador (respuesta) | claude-sonnet-4-6 via anthropic SDK |
| Transcripcion de voz | Whisper (si el usuario manda audio) |
| Secretos | ANTHROPIC_API_KEY en .env |
| Venv | paso-cero/venv (Python 3.12) |
| Indice activo | 07-index/embeddings/ |

---

## 3. Pipeline completo — orden de ejecucion

Cuando el usuario envia un query, `buscar_con_evaluacion()` en search.py ejecuta esto:

### FASE 0 — Cache semantico
Antes de cualquier llamada, se compara el query contra `_CACHE_SEMANTICO` (hasta 100 entradas, umbral coseno 0.95). Si hay hit, se devuelve la respuesta cacheada directamente. Costo: cero tokens.

### FASE 1 — Traduccion juridica (Haiku)
`_traducir_query_a_juridico()` convierte jerga ciudadana a terminos legales exactos usando `TRADUCCION_SYSTEM_PROMPT`. Ejemplo: "no traigo licencia" → "portar licencia de conducir vigente, articulo 44 fraccion I inciso b)". Costo: ~100 tokens Haiku.

### FASE 2 — Semillas deterministas
`_extraer_articulos_de_query_original()` extrae numeros de articulo mencionados directamente en el query (ej. "Art. 44"). `_extraer_articulos_de_query()` hace lo mismo sobre el query juridico. Los articulos de accion (67, 62, 58, 33...) suben al tope de la lista via `_ARTS_PRIORITARIOS`.

### FASE 3 — Step-Back + HyDE (Haiku, paralelos)
Dos llamadas en paralelo al `_API_POOL` (6 workers):
- **Step-Back** (`SB_SYSTEM_PROMPT`): genera DIM1, DIM2, DIM3 y una query ABSTRACTA con terminos juridicos del reglamento. Si el query menciona licencia/permiso sin especificar tipo de vehiculo, agrega automaticamente "vehiculo particular motocicleta fraccion I" a DIM1.
- **HyDE** (`HYDE_SYSTEM_PROMPT`): genera un fragmento hipotetico del reglamento que responderia la pregunta. Se usa su embedding para buscar en FAISS.

### FASE 4 — Busqueda hibrida (local, sin API)
Para cada query generado (original, juridico, step-back dims, hyde):
- FAISS (similitud coseno sobre embeddings MiniLM)
- BM25 (frecuencia de terminos)
- Fusion por RRF ponderado: BM25 x2 vs FAISS x1 (favorece precision lexica)
- Top-25 al pool antes del reranker

Ademas: sub-queries paralelas por categoria de infraccion detectada (velocidad, licencia, alcohol...) via `_SEARCH_POOL` (4 workers SEPARADOS del `_API_POOL` para evitar deadlock).

### FASE 5 — Inyeccion de chunks obligatorios
Tres mecanismos antes del reranker:
1. **Semillas directas** (`_inyectar_semillas_directas`): fuerza los chunks de los articulos semilla al pool aunque FAISS no los haya recuperado.
2. **Categoria** (`_inyectar_por_categoria`): si se detecta categoria (licencia, velocidad, alcohol...), inyecta los articulos obligatorios de esa categoria.
3. **Cruzados** (`_inyectar_cruzados_obligatorios`): si Art.44 esta en el pool, inyecta Art.67 y Art.53. Si Art.67, inyecta Art.62. Etc. Mapa de 25+ arcos definido en `_ARCOS_CRUZADOS`.
4. **Vecinos** (`_inyectar_vecinos`): agrega chunks adyacentes (ventana=1) para no cortar el contexto en medio de un articulo.
5. **Patches en memoria** (`_patch_registros_en_memoria`): reescribe el header de ciertos chunks en RAM para agregar informacion critica sin reindexar. Actualmente: 7 chunks de Art.44 (todos los tipos de vehiculo con sus montos UMA), y 2 chunks de Art.67 con prefijo de retencion de placa.

### FASE 6 — Reranker (Haiku, segunda pasada)
`reranker_haiku()` toma el pool expandido (cap=35 chunks) y pide a Haiku que asigne un score 0-10 de relevancia legal para el query especifico. Solo los Top-K (default 12, max 20) pasan a la siguiente fase.

### FASE 7 — Evaluador de suficiencia (Haiku)
`evaluar_contexto_haiku()` pregunta a Haiku si los chunks recuperados son suficientes para responder la pregunta. Devuelve `suficiente: true/false` y, si false, una `segunda_busqueda` dirigida.

### FASE 8 — Bucle agéntico (maximo 3 iteraciones)
Si el evaluador dice "insuficiente", el sistema genera una segunda busqueda dirigida y repite desde FASE 4. Si en 3 intentos no logra contexto suficiente, pasa igual con lo que tiene.

### FASE 9 — Generacion de respuesta (Sonnet)
`generar_respuesta()` envia los chunks finales a Sonnet con `SYSTEM_PROMPT`. El prompt le dice:
- Formato obligatorio: veredicto en 1 oracion, 2-4 lineas de detalle, 1 linea FUENTE.
- Reglas duras: no inventar articulos, comparar siempre valores numericos antes de sancionar, identificar la fraccion exacta por el encabezado del chunk.
- Regla anti-alucinacion: si un articulo no aparece textualmente en el contexto, omitirlo.
- Regla de remision (Art.67): la remision ES OBLIGATORIA cuando aplica ("sera remitido", nunca "puede ser remitido"). Excepcion Art.68: vehiculos con sustancias peligrosas o calcomania de discapacidad no se remiten.
- Regla de tipo de vehiculo (Art.44): si el usuario no especifico tipo, asumir particular/moto (Frac.I, 10-15-20 UMA) y agregar nota de aviso al final.

### FASE 10 — Self-Check (Haiku)
`_self_check_haiku()` verifica que la respuesta de Sonnet contenga los 4 elementos obligatorios: articulo, monto de multa, sancion accesoria, puntos a la licencia. Si falta alguno, hace una busqueda dirigida y genera un parrafo complementario. NO regenera la respuesta completa, la complementa.

### FASE 11 — Guardrail (Haiku)
`_aplicar_guardrail()` evalua si la respuesta tiene coherencia interna: que no hable de deposito si el contexto solo menciona multas, etc.

---

## 4. Output esperado del backend (generar_respuesta)

El backend devuelve una tupla `(texto: str, uso: dict)`.

El `texto` tiene EXACTAMENTE este formato:

```
<veredicto en una oracion — multa, arresto, liberacion>
<linea 2: monto y condicion concreta>
<linea 3: sancion accesoria si aplica>
<linea 4 opcional: plazo o condicion adicional>
[Nota: monto para vehiculo PARTICULAR... (solo si aplica)]
FUENTE: Art. XX[, Fracc. X] — Reglamento de Transito CDMX
```

El `uso` contiene: `input_tokens`, `output_tokens`, `costo_usd`.

app.py muestra ademas un badge de confianza (verde/amarillo/rojo) basado en si el loop agentico fue suficiente o no.

---

## 5. Cambio de modelo: Sonnet 4.6 → Opus 4 (solo para Hermes)

### Lo que cambia
El cambio es en el LLM de Hermes (el agente que asiste al desarrollador), NO dentro del pipeline del abogado vial. El pipeline interno sigue usando:
- Haiku para orquestacion (step-back, reranker, evaluador, self-check, guardrail)
- Sonnet para generacion de respuesta al usuario

El modelo del agente de desarrollo no toca el codigo ni los prompts de la aplicacion.

### Riesgo de desconexion
NINGUNO en produccion. Opus 4 como cerebro de Hermes simplemente tendra mejor razonamiento para proponer cambios, detectar bugs y escribir patches. La aplicacion seguira corriendo identica.

### Lo que si hay que decirle a Opus 4 al arrancar
Para que no tenga que descubrir todo de cero, estos son los hechos no obvios que un modelo nuevo no infiere del codigo solo:

1. El indice activo esta en `07-index/embeddings/` (NO en faiss_v3/ que esta descartado).
2. El archivo central es `search.py` (3,498 lineas). `app.py` solo es la UI Streamlit.
3. `_API_POOL` (6 workers) y `_SEARCH_POOL` (4 workers) son SEPARADOS a proposito — si se fusionan hay deadlock (86s de latencia).
4. Los patches en memoria (`_patch_registros_en_memoria`) reescriben chunks en RAM en cada busqueda, sin reindexar. Son el mecanismo para corregir chunks sin tirar el pipeline.
5. El modelo generador se llama como `claude-sonnet-4-6` via `anthropic.Anthropic()`, NO via openai SDK.
6. La latencia tipica es 22-33s por query (incluye ~5 llamadas Haiku + 1 Sonnet).
7. El campo del indice es `'id'` not `'chunk_id'`.

---

## 6. PROP G — Fix pendiente: deteccion de articulos fantasma en Self-Check

### Que es
El `_self_check_haiku()` actual verifica COBERTURA (que la respuesta tenga articulo, monto, sancion, puntos). Pero no verifica LEGITIMIDAD: Sonnet puede citar Art.50 o Art.51 que conoce de su entrenamiento pero que no aparecen en los chunks recuperados.

La PROP F (SYSTEM_PROMPT con regla de verificacion) es la primera linea de defensa. La PROP G es la red de seguridad.

### Como implementarlo

Agregar al JSON que devuelve `_SELFCHECK_SYSTEM` un campo nuevo:

```
"articulos_fantasma": ["lista de numeros de articulo citados en la respuesta
que NO aparecen textualmente en ningun fragmento del contexto"]
```

En `_self_check_haiku()`, despues de parsear el JSON:

```python
fantasmas = datos.get("articulos_fantasma", [])
if fantasmas:
    # Regenerar respuesta completa con Sonnet, no solo complementar
    # Pasar al SYSTEM_PROMPT una instruccion adicional:
    # "ARTICULOS PROHIBIDOS EN ESTA RESPUESTA: {fantasmas}"
    return _regenerar_sin_fantasmas(query, respuesta, chunks, fantasmas, api_key)
```

### Riesgo real
Medio-bajo. La PROP F ya bloquea la mayoria de los casos en Sonnet. La PROP G solo activa cuando Sonnet se saltara esa regla, que con el nuevo SYSTEM_PROMPT deberia ser raro. El costo extra es 1 llamada Haiku + 1 Sonnet solo en los casos donde hay alucinacion detectada.

### Recomendacion
Implementar despues de validar que PROP F resuelve el 90% en produccion. Si en 2 semanas de uso hay casos donde Sonnet sigue citando articulos fuera de contexto, entonces activar PROP G.

---

## 7. Archivos clave

| Archivo | Rol |
|---|---|
| search.py | Todo el pipeline RAG (3,498 lineas) |
| app.py | UI Streamlit + llamadas a buscar_con_evaluacion() y generar_respuesta() |
| pipeline.py | Ingesta y chunking (Structure-Aware Chunker) |
| 07-index/embeddings/ | Indice activo FAISS + metadata.json (876 chunks) |
| 07-index/embeddings/rag_config.json | Config de categoria_articulos, arts_prioritarios, arcos_cruzados |
| .env | ANTHROPIC_API_KEY |
| venv/ | Entorno Python 3.12 con todas las dependencias |
