# HANDOFF_FIX_GLOBAL_2026-08-08_24 — EJECUTAR: cerrar el 2º cuello ($0, EN MEMORIA) y decidir reindex

> Para retomar: sesión NUEVA y di **"lee HANDOFF_FIX_GLOBAL_2026-08-08_24"**.
> Autocontenido. Sucede a HANDOFF_FIX_GLOBAL_2026-08-08_23 (Nivel 1 PoC: herencia jerárquica
> PROBADA a $0, recall FISCAL 0→2/7, 0 regresiones, pero RESICO no cierra por un 2º cuello).
> Este handoff es de EJECUCIÓN: pasos concretos con archivos, líneas y comandos.
> NUMERACIÓN: contador temático (…FIX_GLOBAL 22 → 23 → **este 24**). NO la serie plana vieja (llegó a 97).

---

## 0. REGLAS DE LA CASA (leer sí o sí)
- **$0 primero (AGENTS.md §3):** retrieval con `api_key=""` = camino determinista, NO Sonnet/Haiku.
  Embeddings LOCALES (paraphrase-multilingual-MiniLM) NO gastan API. Editar archivos NO gasta.
  Reindex de fase 7 GASTA cómputo local → PIDE OK antes. Sonnet intocable.
- **Prod INTACTO:** `07-index/FISCAL-SAT/faiss_index.bin` byte-idéntico (mtime 2026-07-29 11:51).
  Los `M` en `git status` (search.py/pipeline.py/FISCAL-SAT/metadata.json) son DATA + edits
  PRE-EXISTENTES de semanas (skill "commit minefield"). NO son de las sesiones 23/24. **NUNCA
  `git add -A`.** No guardar en memoria (99% llena).
- **Rutas ABSOLUTAS** para file tools (bug conocido: relativas duplican la ruta). Nada de heredoc/`;`
  /paréntesis en shell (blocklist) → escribir `.py` y correr `venv/bin/python ruta.py`.

---

## 1. DÓNDE ESTAMOS (estado verificado, no de fe)
El instrumento (banco+harness, `tests/harness_slang_recall.py`, baseline **0/14**) y el fix Nivel 1
(herencia jerárquica por posición) YA están probados A $0 en la sesión 23. Hechos duros:
- **Herencia por posición FUNCIONA:** 113-E..113-J heredan "SECCIÓN IV — DEL RÉGIMEN SIMPLIFICADO DE
  CONFIANZA" (offset del header 534548 < 113-E 534631). Determinista.
- **Aplicada al índice de PRUEBA `07-index/FISCAL-SAT-POC/`** (reusa vectores prod, re-embed solo
  Ley_ISR): recall FISCAL **PROD 0/7 → POC 2/7, CERO regresiones**. BM25 del gold RESICO 113-G
  sube #7990 → #210.
- **PERO RESICO no llega al top-12** por un 2º cuello AGUAS ABAJO (independiente del embedding):
  el reranker determinista de rama escudo + el cap de pool (MAX_CHUNKS_LLM=8) matan el chunk aunque
  el linaje lo suba. Es la MISMA clase del bug de tesis ya resuelto con "cuota reservada".

Artefactos $0 de la sesión 23 (reusar, NO reinventar):
`scripts/_poc_jerarquia_isr.py`, `_poc_build_isr_index.py`, `_poc_build_isr_v2.py`,
`_poc_diag_{resico,bm25,saturador}.py`, `_poc_rank_final.py`, `_poc_pool_resico.py`;
`tests/_poc_harness_isr.py`; índice PRUEBA `07-index/FISCAL-SAT-POC/` (desechable).
El PDF fuente es `01-ocr/_input_bak_fiscal/Ley_ISR.pdf` (el `03-clean-normalize/.../txt` de prod fue
sobrescrito por un build COMEX posterior → el PoC extrae del PDF directo).

---

## 2. TAREA 1 (HAZ ESTO PRIMERO, $0) — cerrar el 2º cuello EN MEMORIA
**Objetivo:** demostrar, sin gastar, si reservando cuota de pool para el artículo cuyo LINAJE
matchea la query, RESICO entra al top-12. Si SÍ → el reindex tiene ROI para el caso insignia. Si NO
→ el reindex igual sirve (sube 2/7 global) pero RESICO es otro bug y se documenta como tal.

**Punto de inyección exacto (ya localizado):** `search.py` ~**L3876-3899**, dentro de
`buscar_con_evaluacion`, bloque que arma `pool_para_reranker`. Ahí ya existe el patrón a copiar:
`tesis_reservadas` (L3880) + `inyectados_keyword` (L3886) se apartan ANTES del reranker y se
reinsertan garantizados DESPUÉS (L3929+). Constante `CUOTA_TESIS = 2` en L2476. `MAX_CHUNKS_LLM = 8`
(L133). Reranker escudo corre `_set_determinista=_es_escudo` (L3923) → ordena por SCORE, no por
Haiku; por eso un chunk con score en otra escala se pierde.

**Cómo probarlo SIN tocar prod (opción A, la más limpia):** NO edites search.py todavía. Escribe un
probe `scripts/_poc_cuota_linaje.py` que:
1. Cargue el índice `FISCAL-SAT-POC` vía `buscar_con_evaluacion(q, top_k=12,
   filtro_ciudad="FISCAL-SAT-POC", api_key="", verbose=True)` para las 2 queries RESICO del banco.
2. Reproduzca la lógica de pool en memoria (o parsee el `verbose`) y APLIQUE una "cuota_linaje":
   apartar el mejor chunk cuyo `contexto_global` contenga el término de la query (matching de
   linaje: la query "régimen simplificado de confianza" ⊂ `contexto_global` del chunk) y forzarlo
   al pool final, replicando `tesis_reservadas`. Verifica si con eso el gold-huella entra a top-12.
3. Reporta HIT/MISS RESICO con y sin cuota_linaje. Es la prueba de ROI del reindex.

**Si la opción-probe es difícil de aislar**, la alternativa es una edición GATED de search.py que NO
toca vial: añadir `CUOTA_LINAJE` análoga a `CUOTA_TESIS`, apartando en L3880-ss el chunk cuyo
`contexto_global`/`texto` matchea el concepto de la query, gated a rama escudo (`_es_escudo`) — pero
antes de editar search.py (código COMPARTIDO), prueba $0 que NO alcanza el carril vial (grep del
gate; ver skill paso-cero-platform "Proving a search.py change is VIAL-SAFE"). Si editas search.py,
la no-regresión es POR ALCANCE (AGENTS.md §1): probe $0 de la rama, NO el harness vial de $0.48
salvo que toques el carril vial.

**Criterio de éxito TAREA 1:** re-correr `tests/_poc_harness_isr.py` y que RESICO pase 0→HIT sin
romper las 2 CFF que ya pasan (2/7 → idealmente 4/7). Guarda evidencia verbatim (comando+salida).

---

## 3. TAREA 2 (SOLO con OK explícito del usuario — GASTA cómputo local) — reindex real FISCAL-SAT
Solo si TAREA 1 confirma ROI. Integrar el enriquecedor jerárquico a `pipeline.py` **fase 5**
(`fase_5_chunk_enrich`, ~L1440; el chunker es `chunking_legal_semantico_v2` ~L835; el
`contexto_global` se arma ~L1503-1510). Receta probada por el PoC:
1. En fase 5, ANTES de trocear por artículo, hacer un barrido lineal del `texto_completo` con una
   PILA de encabezados estructurales. Regex verificado en el PoC:
   `(?im)^\s*(SECCI[OÓ]N|CAP[IÍ]TULO|T[IÍ]TULO)\s+([IVXLCDM]+|\d+)\b[ \t]*\n+([A-ZÁÉÍÓÚÑ][^\n]{3,120})`
   (recorta el título si arranca "adicionada/reformada/derogada DOF").
2. Para cada chunk, por su `offset_inicio`, calcular el nivel-HOJA vigente (Sección, o Capítulo si
   no hay Sección) y antepponerlo a `contexto_global` (canal embedding) y a `texto` (canal BM25).
   El PoC v2 (`_poc_build_isr_v2.py`) usó SOLO la hoja repetida 2x — más discriminativo que la
   cadena completa (que es ruido común a miles de chunks).
3. Aplicar a TODOS los docs de la rama, no solo Ley_ISR (el parser de encabezados es genérico; los
   docs sin secciones simplemente no heredan nada → inocuo).
4. **OJO reindex borra+reconstruye la rama** (memoria: riesgo perder docs). Hacer sobre COPIA del
   input, validar `articulo poblado == len(chunks)` y `strategy==structure_aware`, y correr el
   harness COMPLETO (`tests/harness_slang_recall.py`, 14 queries 4 ramas) ANTES de promover.
   **Regla de oro (#22): un fix es "global" solo si sube el recall del BANCO COMPLETO.** No aceptar
   el reindex si baja alguna rama.
5. Script de referencia del build: `scripts/_build_fiscal_sat.sh` (fases 1→3→4→5→7). Modelo
   `paraphrase-multilingual-MiniLM-L12-v2`, dim 384, `EMBEDDING_MODEL` en pipeline.py L72.

---

## 4. TAREA 3 (opcional, tras 1-2) — extender el banco y limpiar
- Extender `tests/banco_slang.json` a 30-50 queries/rama (hoy 14) para un número más defendible
  ante inversionista. Misma forma; preferir huellas con ≤6 chunks totales en la rama (específicas).
- Limpiar el índice PRUEBA cuando ya no sirva: `rm -rf 07-index/FISCAL-SAT-POC`.
- Los `scripts/_poc_*` y `tests/_poc_*` son andamiaje; conservarlos hasta cerrar el reindex, luego
  archivar en `tests/_archivo/`.

---

## 5. EVIDENCIA DE PROBES DE LA SESIÓN 23 (verbatim, reproducible; `cd /home/leoncio13_/code/paso-cero`)
1. Baseline: `ANTHROPIC_API_KEY="" venv/bin/python tests/harness_slang_recall.py --tag x`
   → `GLOBAL recall@12 = 0/14 (0.0%)`.
2. Linaje: `ANTHROPIC_API_KEY="" venv/bin/python scripts/_poc_jerarquia_isr.py`
   → 113-E..J hereda_RESICO=True; 113-A..D False.
3. Build POC v2: `ANTHROPIC_API_KEY="" venv/bin/python scripts/_poc_build_isr_v2.py`
   → "articulos con hoja: 238 | 113-G -> DEL RÉGIMEN SIMPLIFICADO DE CONFIANZA | ISR con hoja: 2065".
4. Recall prod vs POC: `ANTHROPIC_API_KEY="" venv/bin/python tests/_poc_harness_isr.py`
   → `PROD recall = 0/7   POC recall = 2/7   (mejoras 0->HIT: 2, regresiones: 0)`
     (caducidad 67 HIT#5, devolucion 22 HIT#7; RESICO y deducciones siguen MISS).
5. BM25 gold: `scripts/_poc_diag_bm25.py` → RESICO 113-G #7990 (prod) → #210 (POC).
6. Pool final: `scripts/_poc_pool_resico.py` → ningún artículo RESICO al pool ni prod ni POC
   (confirma el 2º cuello = membresía/cap, no solo embedding).

## 6. SÍNTESIS EN UNA FRASE
Herencia jerárquica por posición PROBADA a $0 (recall FISCAL 0→2/7, 0 regresiones, BM25 RESICO
#7990→#210) — es la capa 1 correcta y medible. Falta cerrar el 2º cuello (reranker-determinista +
cap-de-pool, misma familia que CUOTA_TESIS): hacerlo EN MEMORIA a $0 (TAREA 1) decide si el reindex
real de la rama (TAREA 2, PIDE OK, GASTA) vale la pena para RESICO. Punto de código: search.py
~L3876-3899.
