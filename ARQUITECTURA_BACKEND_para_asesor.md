# ARQUITECTURA DEL BACKEND — Paso Cero (abogado vial RAG agéntico)

> Documento de referencia para el asesor externo. Describe el sistema REAL tal
> como está en el código (search.py + router/ + app.py/api.py), no una versión
> idealizada. Fecha de corte: 12-Jun-2026. Todas las afirmaciones son
> verificables abriendo los archivos y líneas citadas.
>
> Propósito: que cualquier recomendación externa se evalúe contra lo que YA
> existe, para no proponer piezas ya implementadas ni diagnosticar un sistema
> distinto al nuestro.

---

## 0. Resumen en una frase

No es un RAG de "un solo disparo". Es un pipeline híbrido (FAISS + BM25) con
expansión de consulta (Step-Back + HyDE), fusión RRF ponderada, **reranker
(Claude Haiku) que puntúa y reordena antes de cualquier corte**, evaluador de
suficiencia, capa de verificación determinista post-generación ($0) y un
guardrail final de groundedness. El generador es Claude Sonnet.

---

## 1. Stack y modelos por etapa

| Pieza | Tecnología | Costo/query |
|---|---|---|
| Embeddings | `paraphrase-multilingual-MiniLM-L12-v2` (local, SentenceTransformers) | $0 (local) |
| Índice vectorial | FAISS sobre `07-index/embeddings/` (876 chunks) | $0 |
| Índice léxico | BM25Okapi (`rank-bm25`), cacheado en memoria | $0 |
| Step-Back QE | Claude **Haiku** | bajo |
| HyDE | Claude **Haiku** | bajo |
| Traducción jurídica de la consulta | Claude **Haiku** | bajo |
| Reranker | Claude **Haiku** (LLM-as-reranker, puntúa 0–10) | medio |
| Evaluador de suficiencia | Claude **Haiku** | bajo |
| Generador final | Claude **Sonnet** (`claude-sonnet-4-6`) | alto (el caro) |
| Self-check de cobertura | Claude **Haiku** (+ a veces 1 Sonnet) | condicional |
| Verificación determinista (Capa A + Grounding) | Python puro, sin API | **$0** |
| Guardrail de groundedness | local + Haiku según caso | bajo |

Constantes reales (search.py, líneas ~127–156):
```
EMBEDDING_MODEL        = "paraphrase-multilingual-MiniLM-L12-v2"
RERANKER_POOL          = 25      # red amplia que entra al reranker
TOP_K_DEFAULT          = 12
MAX_CHUNKS_LLM         = 8       # tope de fragmentos al generador
MIN_RERANK_SCORE       = 4.0     # umbral de "evidencia fuerte" del reranker
MAX_AGENTIC_ITERATIONS = 1       # ver nota en §4 (single-pass hoy)
POOL_RERANKER_CAP      = 35      # cap del pool antes del reranker (search.py:2660)
```

---

## 2. Flujo de una consulta (de punta a punta)

Punto de entrada que llama la app: `search.buscar_con_evaluacion()`
(search.py:2467). La UI/wrapper es `app.py::_recuperar()` (app.py:75) → llama a
`buscar_con_evaluacion`, y luego `search.generar_respuesta()`.

```
Usuario
  │
  ▼
[Paso 0] Caché semántico  (search.cache_buscar, threshold 0.95 coseno, local $0)
  │   hit → respuesta instantánea, NO descuenta queries del usuario
  │   miss ↓
  ▼
[Paso 1] Transformación de consulta (Fase 8)
  │   - Traducción a lenguaje jurídico   (_traducir_query_a_juridico, Haiku)
  │   - Step-Back: query específica + query abstracta  (generar_queries_step_back, Haiku)
  │   - HyDE: documento hipotético ideal              (_generar_documento_hyde, Haiku)
  ▼
[Paso 2] Recuperación híbrida (Fase 9.1) — función buscar()
  │   - FAISS sobre varias queries (específica/abstracta/HyDE)  (_faiss_search)
  │   - BM25 sobre las mismas queries                           (_bm25_search)
  │   - Fusión RRF PONDERADA: peso FAISS ×1, peso BM25 ×2        (_rrf_fusion_multi, k=60)
  │   - Enriquecimiento: vecinos (_inyectar_vecinos) + relacionados (_expandir_con_relacionados)
  │   - Inyección de "semillas directas" / keyword (fuerza artículos clave al pool)
  ▼
[Paso 2.5] RERANKER  ← EL PASO QUE EL ASESOR CREÍA AUSENTE
  │   - pool_para_reranker = (semillas + resto)[:POOL_RERANKER_CAP=35]   (search.py:2696)
  │   - reranker_haiku(query, pool, MAX_CHUNKS_LLM=8)                    (search.py:2717)
  │       · Haiku puntúa CADA candidato 0–10 leyendo la consulta
  │       · ordena por rerank_score DESC y recién ahí toma top-8         (search.py:1606–1610)
  │   - filtra rerank_score==0 (irrelevante confirmado), preserva inyectados
  ▼
[Paso 3] Evaluador de suficiencia (Fase 10.1) — evaluar_contexto_haiku (Haiku)
  │   - ve Top-5 para eficiencia de tokens; juzga si el contexto basta
  │   - si insuficiente y el loop está activo → retry dirigido (Fase 10.2)
  ▼
[Paso 4] Generación (Fase 10.3) — generar_respuesta() con Claude Sonnet
  │   - _seleccionar_chunks_para_generador: breadth por artículo + fracciones decisivas
  │   - reordenamiento anti-"Lost in the Middle": alta relevancia primero,
  │     chunks de sanción al final (posición de énfasis)                 (search.py:3090+)
  │   - corte texto por chunk SIN decapitar la sanción (_recortar_preservando_sancion)
  ▼
[Paso 4.5] Verificación determinista post-generación ($0, sin API)  (search.py:3156+)
  │   - Capa A: router/verificador_caso.py  → razonamiento legal de CRUCE
  │       (reglas_caso.json; ej. "menor conduce VEMEPE ⇒ Art.44 ⇒ Art.67-IV ⇒ corralón")
  │   - Capa G: router/verificador_grounding.py → cada cita Art.X/Frac.Y contra
  │       el mapa estructural del corpus (caza fracciones inexistentes/derogadas
  │       y remisión no fundada en la lista taxativa del Art.67)
  │   - si hay violación → UNA regeneración dirigida con las correcciones; se
  │       acepta solo si ya no viola ninguna capa (si no, conserva el borrador)
  ▼
[Paso 4.6] Format-enforcer de viñetas (Fase D, NUEVO 12-Jun) — _normalizar_a_vinetas
  │   - cosmético, $0: veredicto sin viñeta, detalle con "- ", FUENTE sin viñeta
  │   - garantía anti-pérdida: si cambiaría el contenido, revierte al original
  ▼
[Paso 4.7] Self-check de cobertura (opcional) — _self_check_haiku (Haiku, a veces Sonnet)
  │   - Haiku revisa si faltan los 4 elementos (artículo/monto/sanción/puntos)
  │   - si faltan y el dato está en los chunks → complementa SIN búsqueda extra
  │   - el complemento se ANEXA al final ("Informacion adicional:")
  ▼
[Paso 5] Guardrail de groundedness (Fase 11.2) — validar_groundedness (search.py:3625)
  │   - dos capas; intercepta respuestas no fundamentadas en los chunks
  │   - respeta arts_garantizados: artículos que vienen de una corrección
  │     determinista verificada contra la fuente (no se vetan)
  ▼
Respuesta final  →  (si válida) se cachea + se genera audio TTS  →  Usuario
```

---

## 3. Por qué el "8/121" NO es un corte ciego

El log de la UI dice: `Enviando 8/121 fragmentos (límite duro: 8)` (app.py:903).
Interpretación correcta:

- **121** = `len(resultados)` total recuperado por la búsqueda híbrida +
  enriquecimiento (recall amplio, deliberado).
- **8** = `MAX_CHUNKS_LLM`. Son los **8 mejor puntuados por el reranker Haiku**,
  no los primeros 8 del RRF.
- Entre la recuperación amplia y el corte hay: cap a 35 candidatos
  (`POOL_RERANKER_CAP`) → `reranker_haiku` puntúa y **ordena** → `reranked[:8]`.

O sea: el patrón "recall amplio → precisión por reranker → top-k pequeño para
evitar Lost-in-the-Middle" ya está implementado. La pieza que un asesor podría
echar en falta (el reranker/cross-encoder entre recuperación y generación)
**existe** desde varias sesiones atrás.

Matiz honesto (lo único cierto de esa observación): si una pieza correcta cae en
posición 36–121 del RRF, queda fuera del cap de 35 antes del reranker. Ese riesgo
se mitiga con la **inyección de semillas directas** (`_semilla_directa`,
search.py:2694), que fuerza los artículos clave dentro del cap aunque el RRF los
hunda. No es infalible, pero no es un corte ciego.

---

## 4. Nota sobre el "bucle agéntico"

La maquinaria del loop agéntico (recuperar → evaluar → reintentar) está en
`buscar_con_evaluacion` (el `while` con `historial`, retry dirigido, etc.). Hoy
está configurada en **single-pass**: `MAX_AGENTIC_ITERATIONS = 1`
(search.py:142, comentario "Acción A"). Es decir, el evaluador de suficiencia
corre y registra su veredicto, pero no se relanza una segunda búsqueda por
defecto. El código del retry está presente y probado; subir esa constante
reactiva el multi-intento. Se dejó en 1 por costo/latencia y porque las capas
deterministas posteriores ($0) capturan la mayoría de los huecos sin pagar otra
ronda de búsqueda.

---

## 5. Las dos "perillas" deterministas (lo que de verdad mueve la precisión)

El corazón de la calidad jurídica NO está en el ranking, sino en dos módulos
deterministas de costo $0 que corrigen al modelo después de generar:

1. **router/verificador_caso.py** (Capa A) — MOTOR global y determinista.
   Conocimiento editable en **router/reglas_caso.json** (hechos + reglas de
   cruce). Detecta hechos del caso (ej. "menor de edad", "conduce moto/VEMEPE")
   con `patrones` literales + `patrones_regex` (cualquier edad 0–17 acotada
   numéricamente, parentescos, etc.) y garantiza la cadena de artículos correcta.
   Entradas: `detectar_hechos()`, `articulos_garantizados_por_hechos()`.

2. **router/verificador_grounding.py** (Capa G) — valida cada cita Art.X/Frac.Y
   contra el mapa estructural derivado del texto fuente. Caza artículos y
   fracciones inexistentes y remisiones no fundadas en la lista taxativa del
   Art.67.

Filosofía de mantenimiento (importante para el asesor): los fixes se hacen
**globales** (regla compuesta / regex en el JSON), nunca "frase por frase". Cada
escenario se prueba primero en un banco $0 determinista antes de tocar el motor.

---

## 6. Bancos de verificación $0 (cómo se prueba sin gastar)

- `tests/banco_verificacion_cero.py` — corre el detector REAL
  (router.verificador_caso) sobre varias redacciones por escenario. Verde/rojo
  determinista, exit 0/1, sin API. Estado actual: **11/11 verde**.
- `tests/banco_format_enforcer_cero.py` — (NUEVO, Fase D) prueba el
  format-enforcer de viñetas: formato correcto + garantía anti-pérdida. **6/6
  verde**.

Regla de oro del proyecto: ningún cambio se declara "listo" ni se paga una eval
con API hasta que los bancos $0 estén 100% verde.

---

## 7. Caché y economía

- Caché semántico (`_CACHE_SEMANTICO`, threshold coseno 0.95, FIFO 100 entradas):
  un hit devuelve la respuesta sin tocar ningún LLM. Los hits **no descuentan
  queries** del plan del usuario.
- Embeddings locales = $0/query. El único costo grande por consulta es la
  generación con Sonnet; las etapas Haiku (step-back, HyDE, reranker, evaluador,
  self-check) son baratas pero suman.

---

## 8. Mapa de archivos clave

| Archivo | Rol |
|---|---|
| `search.py` | Todo el pipeline de recuperación + generación + guardrail (~4050 líneas) |
| `app.py` | UI Streamlit; `_recuperar()` y orquestación visual de los pasos |
| `api.py` | Capa FastAPI de producción (auth, caché, TTS) |
| `router/verificador_caso.py` | Capa A — motor determinista de cruce legal |
| `router/reglas_caso.json` | Conocimiento editable de la Capa A (hechos + reglas) |
| `router/verificador_grounding.py` | Capa G — validación de citas contra el corpus |
| `07-index/embeddings/` | Índice FAISS + metadata.json (876 chunks; campo id = 'id') |
| `tests/banco_verificacion_cero.py` | Banco $0 del detector (11/11) |
| `tests/banco_format_enforcer_cero.py` | Banco $0 del enforcer de viñetas (6/6) |

---

## 9. Qué SÍ sería un upgrade real (ideas abiertas, no implementadas)

Anotadas para evaluación futura; ninguna es un arreglo urgente:

- **Reranker cross-encoder local** (ej. `BAAI/bge-reranker`) en lugar del
  LLM-as-reranker con Haiku. Correría en el venv como ya corre el embedding
  local → bajaría costo y latencia a ~$0/query y podría subir precisión. Es
  optimización, no corrección de un bug.
- **Subir el cap del pool** (35) o reforzar las semillas directas si aparecen
  casos donde la pieza correcta cae fuera del cap antes del reranker.
- **Reactivar el multi-intento agéntico** (`MAX_AGENTIC_ITERATIONS > 1`) en
  escenarios específicos donde las capas deterministas no cubran el hueco.

Cualquiera de estas se mediría primero contra los bancos $0 y solo se aplicaría
si demuestra mejora sin regresión.
