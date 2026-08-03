# PLAYBOOK — Ingeniería de Retrieval por Rama (memoria acumulativa)

Propósito: que montar el FAISS de una rama NUEVA del derecho (laboral, corporativo,
mercantil, penal, migratorio, etc.) NO se sienta como empezar de cero. Aquí se acumulan
los bugs ya resueltos, su causa raíz, el fix exacto y —lo más importante— **si el fix es
transferible** a otras ramas o fue específico de una.

Regla de oro (aprendida caro): en este sistema, **el 90% de los "el FAISS no responde"
NO es el índice FAISS** — es (a) no-determinismo del pipeline, (b) gaps de corpus, o
(c) el guardrail vetando correctamente citas fuera de contexto. Diagnostica SIEMPRE en
ese orden antes de tocar embeddings o reindexar.

Última actualización: 2026-08-03

---

## 0. MAPA DEL PIPELINE (qué corre y en qué orden)

Entrada única: `buscar_con_evaluacion()` en search.py (la llama app.py / api.py).

```
query usuario
  -> traducción jurídica (Haiku)         [vial: _traducir_query_a_juridico | escudo: _..._escudo]
  -> buscar():
       Step-Back QE (Haiku) + HyDE (Haiku)   [SOLO vial; escudo va directo, sin QE]
       FAISS (q_esp,q_abs,hyde) + BM25 (q_esp,q_abs)
       RRF ponderado (_rrf_fusion_multi)       [BM25 peso POR-RAMA: vial 1.0, COMEX/FISCAL 2.0]
       -> top-25 RRF (RERANKER_POOL)
  -> expansiones $0 (vecinos, cruzados, relacionados_v2, semillas)
  -> reranker Haiku 2ª pasada -> recorta a MAX_CHUNKS_LLM=8
  -> evaluador (vial: Haiku/local con retry | escudo: bypass, sin retry)
  -> generar_respuesta(): Sonnet (temp=0) -> validar_groundedness (guardrail) -> respuesta
```

Constantes clave (search.py): `RERANKER_POOL=25`, `MAX_CHUNKS_LLM=8`,
`CORPUS_ESCUDO_LEGAL={CONSUMIDOR, LABORAL, FISCAL-SAT, COMEX}`.

"Escudo" = carril legal-neutro (sin jerga vial). Toda rama nueva del derecho entra como
escudo. El carril vial (CDMX/CARRETERAS-FEDERAL/CUERNAVACA/MONTERREY) es aparte y NO se
debe tocar.

---

## 1. DÓNDE VIVE EL NO-DETERMINISMO (y cómo matarlo) — TRANSFERIBLE A TODAS LAS RAMAS

Síntoma clásico ("el FAISS no queda"): la MISMA pregunta a veces responde bien y a veces
declina. Frustración histórica #1. NO es el índice: es que el pipeline recupera un
conjunto DISTINTO de chunks en cada corrida.

Fuentes de no-determinismo — TODAS son llamadas Haiku (los LLM NO son deterministas ni a
temperature=0; el routing/batching del lado servidor varía la salida):

| Etapa | ¿No-determinista? | Fix aplicado |
|---|---|---|
| FAISS | No (vector fijo, encode memoizado) | — |
| BM25 | No (corpus cacheado, sorted estable) | — |
| RRF (`_rrf_fusion_multi`) | No (dict + sorted por score) | — |
| **Traducción jurídica (Haiku)** | **SÍ** — alimenta TODO el retrieval | **Memoización por query** |
| Step-Back / HyDE (Haiku) | SÍ (solo vial) | pendiente si se vuelve problema en vial |
| **Reranker Haiku 2ª pasada** | **SÍ** — elegía QUÉ 8 chunks ve Sonnet | **Set determinista (RRF fija membresía)** |
| Evaluador Haiku (retry) | SÍ (solo vial) | escudo lo bypassa (sin retry) |

### FIX aplicado 2026-08-03 (handoff EVAL #4 -> #5) — escudo-scoped

**Bug:** 7/8 queries COMEX no-deterministas (probe `_probe_determinismo_comex.py`, N=3).
El set de 8 chunks que llega a Sonnet cambiaba entre corridas (C2: 0/18 chunks estables).
El guardrail luego vetaba "según el sorteo".

**Causa raíz (dos, encadenadas):**
1. `_traducir_query_a_juridico_escudo` (Haiku) daba query traducida distinta cada vez ->
   embeddings/FAISS/BM25/RRF distintos -> pool distinto.
2. `reranker_haiku` decidía la MEMBRESÍA del top-8 con su score ruidoso -> con empates
   enteros 0-10 masivos en el borde del corte, el conjunto bailaba.

**Fix (search.py, todo gated a escudo — vial intacto):**
1. `_TRAD_ESCUDO_CACHE` (dict módulo): memoiza la traducción por texto de query. Misma
   pregunta -> misma traducción -> mismo retrieval. Bonus: −1 Haiku de latencia/costo.
2. `reranker_haiku(..., _set_determinista=True)` (activado con `_es_escudo`): el CONJUNTO
   que sobrevive lo fija el score RRF (100% determinista); Haiku solo REORDENA dentro de
   ese set fijo (para lost-in-the-middle), ya no decide quién entra. Desempates
   deterministas: `(-rrf_score, chunk_id)`. Rutas de fallo (sin api_key / excepción)
   también ordenan por RRF+id.

**Verificación ($0 + barato):** `_probe_determinismo_comex.py` pasó de 7/8 flaky a **0/8**
(8/8 estable). No requirió las 12 de vial (el fix es escudo-scoped; `grep` confirmó que
vial pasa `_set_determinista=False` por default). Harness vial corrido igual esta vez por
precaución: 12/12 PASS.

**TRANSFERIBLE:** SÍ, a TODA rama escudo (laboral, corporativo, etc.). El fix ya aplica
a cualquier rama en `CORPUS_ESCUDO_LEGAL` automáticamente. Al montar una rama nueva NO
hay que reimplementar esto — ya está gated por `_es_escudo`. Solo verifica que la rama
nueva esté en `CORPUS_ESCUDO_LEGAL`.

**Lección para ramas nuevas:** ANTES de tocar embeddings/corpus, corre el probe de
determinismo. Si el retrieval no es reproducible, cualquier eval que corras miente
(mide azar, no calidad). Determinismo primero, SIEMPRE.

---

## 2. GAPS DE CORPUS vs FALLO DE RETRIEVAL vs GUARDRAIL (cómo distinguirlos $0)

Tras el determinismo, los declines que quedan tienen 3 causas distintas. Distinguirlas
es $0 (leer `guardrail_razon` + `arts_ctx` del probe) y decide qué fix aplicar:

| Señal en el probe | Causa | Fix correcto |
|---|---|---|
| `interceptado=False` + Sonnet dice "los fragmentos no contienen..." | **Gap de corpus real** (el texto NO está indexado o está como tabla) | FIX-C: agregar/reindexar el PDF. NO toques ranking. |
| `metodo=heuristica_local` + "articulos citados [X] no encontrados en contexto" | **Retrieval**: el art. correcto existe pero no llegó al top-8 | FIX-B: subir ese art. (poblar campo `articulo`, sub-queries dirigidas, o peso BM25) |
| `metodo=haiku_guardrail` + "afirma hechos ... el contexto solo tiene parcial" | **Retrieval parcial**: llegó el vecino/tabla, no el detalle | FIX-B/FIX-C según si el texto existe |

**NUNCA relajar `validar_groundedness`.** Cuando vetea, es porque Sonnet citó algo fuera
del contexto recuperado = alucinación potencial. Relajarlo muestra citas no verificadas
al usuario (peor que declinar). El guardrail es correcto; el trabajo es DARLE el chunk
correcto, no callarlo.

---

## 3. AJUSTES DE RETRIEVAL YA VALIDADOS (por rama)

- **Peso BM25 por rama** (`_RRF_PESO_BM25_POR_RAMA`): vial 1.0 (global, handoff #48),
  COMEX/FISCAL-SAT 2.0 (handoff #91 — en estas ramas BM25 es el héroe: docs nombrados
  T-MEC, Anexo 20, Código Fiscal; FAISS/MiniLM falla). CONSUMIDOR/LABORAL siguen en 1.0
  por falta de evidencia $0 aún. **Para rama nueva:** si el corpus tiene documentos muy
  "nombrados" (leyes/tratados con nombre propio citados literalmente), probar subir BM25
  a 2.0 con una sonda $0 antes de asumir.
- **QE viales (Step-Back/HyDE/categoría/keywords/celular) están DESACTIVADOS en escudo**
  (`_es_escudo`). Los mapas keyword->artículo son de CDMX y colisionan por número con
  otras leyes. NO los actives para una rama nueva sin construir sus propios mapas.
- **Reranker escudo** usa `RR_SYSTEM_PROMPT_ESCUDO` (neutro, sin encuadre vial).

---

## 4. CHECKLIST PARA MONTAR FAISS DE UNA RAMA NUEVA (laboral, corporativo, ...)

1. Ingesta/chunking con el pipeline de la skill `rag-pipeline-local` (Fases 3-7 de
   AGENTS.md). Poblar bien el campo `articulo` en metadata (crítico para el guardrail).
2. Añadir la rama a `CORPUS_ESCUDO_LEGAL` en search.py -> hereda GRATIS el determinismo
   (sección 1) y el carril neutro.
3. Correr `_probe_determinismo_comex.py` adaptado (cambiar filtro_ciudad y queries) ->
   confirmar 0/N flaky ANTES de evaluar calidad.
4. Probe con Sonnet (barato, acotado a la rama) leyendo `guardrail_razon` -> clasificar
   cada decline con la tabla de la sección 2.
5. Gaps de corpus -> agregar PDFs (pedir OK, gasta reindex). Retrieval -> FIX-B. NO
   tocar guardrail, NO tocar vial.
6. Registrar aquí lo aprendido de la rama (bug -> fix -> transferible?).

---

## 5. LO QUE NO SE DEBE HACER (cementerio de errores caros)

1. NO asumir que "el FAISS no responde" = problema del índice. Diagnostica determinismo
   -> corpus -> guardrail en ese orden, $0, con probe antes de gastar.
2. NO relajar `validar_groundedness` para "arreglar" declines. Eso rompe la garantía
   anti-alucinación (el valor del producto legal).
3. NO correr las 12 de vial por cada fix escudo (regla AGENTS.md #1 act. 2026-08-03).
   Vial casi nunca se toca; validá la rama que tocas.
4. NO agregar normalizadores de formato de artículo (familia R1x) creyendo que es bug de
   formato: el handoff EVAL #4 probó que los declines COMEX eran retrieval/corpus, NO
   formato. Los R1x ya funcionan.
5. NO correr evals caros sobre un pipeline no-determinista: medís azar.
