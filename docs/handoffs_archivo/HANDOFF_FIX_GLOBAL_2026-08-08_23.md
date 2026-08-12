# HANDOFF_FIX_GLOBAL_2026-08-08_23 — NIVEL 1 PROBADO EN MEMORIA ($0): la herencia jerárquica por posición FUNCIONA mecánicamente y sube recall 0→2/7 en FISCAL, PERO no basta sola para RESICO (2º cuello aguas abajo). Decisión de reindex PENDE de OK.

> Para retomar: sesión NUEVA y di **"lee HANDOFF_FIX_GLOBAL_2026-08-08_23"**.
> Autocontenido. Sucede a HANDOFF_FIX_GLOBAL_2026-08-08_22 (Nivel 0: banco+harness, baseline 0/14).
> NUMERACIÓN: contador temático compartido (EVAL 1-15 → AUDITORIA 16 → FIX_GLOBAL 17-20 →
> DIAGNOSTICO 21 → FIX_GLOBAL 22 → **este 23**). NO confundir con la serie plana vieja que llegó a 97.

---

## 0. LEE ESTO PRIMERO (reglas de la casa)
- **$0 (AGENTS.md §3):** TODA esta sesión fue $0. Retrieval con `api_key=""` (camino determinista,
  NO Sonnet/Haiku) + embeddings LOCALES (paraphrase-multilingual-MiniLM, sin API). CERO gasto.
- **Prod INTACTO:** `07-index/FISCAL-SAT/faiss_index.bin` byte-idéntico (mtime 2026-07-29 11:51,
  verificado). NO se tocó search.py/pipeline.py como lógica. Los `M` en git status
  (search.py/pipeline.py/FISCAL-SAT/metadata.json) son DATA + edits PRE-EXISTENTES de semanas
  (skill "commit minefield") — NO de esta sesión. NUNCA `git add -A`.
- **Todo lo nuevo vive en `scripts/_poc_*` + `tests/_poc_*` + un índice de PRUEBA
  `07-index/FISCAL-SAT-POC/` (desechable, NO es prod).**
- Sonnet intocable. **NO reindexar sin OK explícito.** No guardar en memoria (99%).

---

## 1. QUÉ SE HIZO — NIVEL 1 del plan #22 §3 (re-chunk con herencia jerárquica por POSICIÓN)
Se ejecutó el MÉTODO OBLIGATORIO barato→caro del #22 §3, pasos 1 y 2, TODO $0:

### 1.1 PoC paso 1 — el linaje ES recuperable por posición (VERIFICADO)
`scripts/_poc_jerarquia_isr.py`: parsea Ley_ISR.pdf (pdfplumber, mismo extractor que prod),
mantiene una PILA de encabezados (Título→Capítulo→Sección) por offset, y para cada header de
artículo 113-x calcula el linaje vigente. Resultado verbatim:
```
--- HERENCIA POR POSICION (linaje vigente en cada 113-x) ---
  113-A: 'TÍTULO IV ... / CAPÍTULO II ...'  hereda_RESICO=False
  113-D: 'TÍTULO IV ... / CAPÍTULO II ...'  hereda_RESICO=False
  113-E: 'TÍTULO IV ... / CAPÍTULO II ...'  hereda_RESICO=True
  113-F: ...  hereda_RESICO=True
  113-G: ...  hereda_RESICO=True
  113-H..J: hereda_RESICO=True
```
"SECCIÓN IV — DEL RÉGIMEN SIMPLIFICADO DE CONFIANZA" está en offset 534548, ANTES de 113-E
(534631). 113-A..D caen (correctamente) bajo la Sección III previa; 113-E..J (los que SON RESICO)
heredan la Sección IV. **La tesis central del #21/#22 queda confirmada mecánicamente: el linaje
se hereda por posición, la posición ya está guardada, es determinista y $0.**

### 1.2 PoC paso 2 — se aplicó al índice y se midió recall (banco de slang, $0)
`scripts/_poc_build_isr_index.py` (v1) y `_poc_build_isr_v2.py` (v2 refinada) construyen un índice
de PRUEBA `07-index/FISCAL-SAT-POC/`: reusa los vectores prod (`faiss.reconstruct_n`) para TODO lo
no-ISR y re-encoda SOLO los ~2065/2142 chunks de Ley_ISR con el linaje heredado antepuesto a
`texto` (canal BM25) y a `contexto_global` (canal embedding). Prod jamás se toca.
- v1: linaje completo Título/Capítulo/Sección antepuesto.
- v2: solo el nivel-HOJA (Sección) repetido 2x (más discriminativo, menos dilución).

Verificado que el linaje SÍ aterrizó en el chunk gold (verbatim, chunk 113-G num_chunk 900):
```
texto[:170]: '[Titulo IV ... / Seccion IV - DEL RÉGIMEN SIMPLIFICADO DE CONFIANZA]\nLos contribuyentes determinarán...'
```

---

## 2. RESULTADO — recall@12 FISCAL, prod vs POC (comando + salida verbatim)
Comando: `ANTHROPIC_API_KEY="" venv/bin/python tests/_poc_harness_isr.py`
Salida (idéntica en v1 y v2):
```
concepto                                 gold                       PROD      POC
RESICO 113-G obligaciones/pagos          Ley_ISR                    MISS     MISS
RESICO 113-G                             Ley_ISR                    MISS     MISS
prescripcion 146                         Codigo_Fiscal_Federacion   MISS     MISS
caducidad 67                             Codigo_Fiscal_Federacion   MISS    HIT#5  <-- 0->HIT
EFOS 69-B                                Codigo_Fiscal_Federacion   MISS     MISS
devolucion 22                            Codigo_Fiscal_Federacion   MISS    HIT#7  <-- 0->HIT
deducciones 25/27                        Ley_ISR                    MISS     MISS
PROD recall = 0/7   POC recall = 2/7   (mejoras 0->HIT: 2, regresiones: 0)
```
**El fix es REAL y direccional: +2 queries 0→HIT, CERO regresiones.** (Nota: caducidad/devolución
son CFF; suben porque el re-embed de ISR desatura marginalmente el pool — el efecto es global, no
solo del doc tocado.)

## 2.1 HALLAZGO CLAVE — por qué RESICO (el caso insignia) NO cierra con SOLO herencia
Hay un SEGUNDO cuello de botella independiente, aguas abajo del embedding. Evidencia $0:
- **BM25 mejora dramático** (`scripts/_poc_diag_bm25.py`): el gold 113-G para "obligaciones del
  régimen simplificado de confianza" pasa de rank **#7990 → #210** con el linaje. Funciona, pero
  no alcanza.
- **FAISS crudo sigue fuera de top-200** (`_poc_diag_resico.py`): MiniLM multilingüe es demasiado
  débil para anclar el chunk aunque contenga la frase (predicho en el reference).
- **Saturador RMF_2026** (`_poc_diag_saturador.py`): para la query RESICO, el top-40 BM25 crudo es
  24 chunks de RMF_2026 vs 16 de Ley_ISR. Con CAP=2/doc el gold-huella TODAVÍA no entra a top-12.
- **Pool final capado** (`_poc_pool_resico.py`): `buscar_con_evaluacion` devuelve solo 8-10 chunks
  (post-reranker determinista + ensamblado por artículo); NINGÚN artículo 113-x RESICO llega al
  pool ni en prod ni en POC. Es la MISMA clase de bug que el de tesis fichado en la skill
  (membresía del reranker determinista por ESCALA DE SCORE, no por relevancia): aunque el linaje
  suba el chunk en BM25, el ensamblado/cap lo mata antes del top-12.

**Interpretación honesta (2 ejes):** (a) la herencia jerárquica es NECESARIA y PROBADA (sube recall,
0 regresiones, $0, determinista); (b) NO es SUFICIENTE sola para los conceptos más saturados
(RESICO) — se compone con un 2º cuello: reranker-determinista-por-score + cap-de-pool + saturador.
No vender "el re-chunk arregla RESICO"; vender "el re-chunk es la capa 1 correcta y medible; RESICO
necesita además tocar la membresía del pool (misma familia que el fix CUOTA_TESIS de la skill)".

---

## 3. PRÓXIMO PASO — decisión que REQUIERE OK del usuario
El PoC probó ROI PARCIAL a $0. Tres caminos, en orden de costo:

**A) (recomendado, $0) Antes de reindexar nada: cerrar el 2º cuello EN MEMORIA.** Replicar el patrón
"cuota reservada" del bug de tesis (skill paso-cero-platform, sección JURISPRUDENCIA): reservar
cuota de pool para el artículo-hoja cuyo linaje matchea la query, ANTES del reranker determinista.
Probar en memoria sobre las 2 queries RESICO del POC. Si RESICO entra al pool → ENTONCES el reindex
tiene ROI para el caso insignia. Si no → el reindex sirve igual (sube 2/7 global) pero RESICO es
otro bug. Método: instrumentar `pool_para_reranker` en search.py con `filtro_ciudad=FISCAL-SAT-POC`.

**B) (GASTA cómputo local, PIDE OK) Reindex real de la rama FISCAL-SAT** con el enriquecedor
jerárquico integrado a `pipeline.py` fase 5. El PoC ya da la receta: parsear encabezados
estructurales con pila por posición y antepponer el nivel-hoja a `contexto_global`+`texto`. OJO
memoria: el reindex de fase 7 BORRA+reconstruye la rama → hacer sobre COPIA y validar harness
completo (0→≥2/7) antes de promover. NO empezar por aquí: primero (A).

**C) (descartado por ahora)** subir top-K / pool: rompe latencia (techo 30s) y calidad; no ataca la
raíz.

**Regla de oro (#22):** un fix es "global" solo si sube el recall del BANCO COMPLETO
(`tests/harness_slang_recall.py`, 14 queries 4 ramas), no de una. El POC solo tocó ISR/FISCAL; el
reindex real debe re-correr el harness de las 4 ramas.

---

## 4. ARTEFACTOS DE ESTA SESIÓN (todos $0, reproducibles, desechables)
- `scripts/_poc_jerarquia_isr.py` — PoC paso 1 (linaje por posición, 113-E..J heredan RESICO).
- `scripts/_poc_build_isr_index.py` — construye índice PRUEBA v1 (linaje completo).
- `scripts/_poc_build_isr_v2.py` — construye índice PRUEBA v2 (hoja-only x2).
- `tests/_poc_harness_isr.py` — recall@12 FISCAL prod vs POC lado a lado.
- `scripts/_poc_diag_resico.py` / `_poc_diag_bm25.py` / `_poc_diag_saturador.py` /
  `_poc_pool_resico.py` / `_poc_rank_final.py` — aislamiento por etapa (FAISS/BM25/saturador/pool).
- `07-index/FISCAL-SAT-POC/` — índice de PRUEBA (21141 vec). Desechable: `rm -rf` cuando se cierre.
- Fuente PDF usada: `01-ocr/_input_bak_fiscal/Ley_ISR.pdf` (el normalize/txt de prod fue
  sobrescrito por un build COMEX posterior; por eso el PoC extrae del PDF directo).

## 5. EVIDENCIA DE PROBES (verbatim) — reproducir con el venv desde la raíz
`cd /home/leoncio13_/code/paso-cero`
1. Baseline reconfirmado: `ANTHROPIC_API_KEY="" venv/bin/python tests/harness_slang_recall.py --tag x`
   → `GLOBAL recall@12 = 0/14 (0.0%)` (byte-idéntico a _recall_baseline.json).
2. PoC linaje: `ANTHROPIC_API_KEY="" venv/bin/python scripts/_poc_jerarquia_isr.py` → 113-E..J
   hereda_RESICO=True; 113-A..D False.
3. Build POC: `ANTHROPIC_API_KEY="" venv/bin/python scripts/_poc_build_isr_v2.py` →
   "articulos con hoja: 238 | 113-G -> DEL RÉGIMEN SIMPLIFICADO DE CONFIANZA / ISR con hoja: 2065".
4. Recall prod vs POC: `tests/_poc_harness_isr.py` → PROD 0/7, POC 2/7, 0 regresiones (§2).
5. BM25 rank gold: `scripts/_poc_diag_bm25.py` → RESICO #7990 (prod) → #210 (POC).
6. Pool final: `scripts/_poc_pool_resico.py` → ningún artículo RESICO al pool en prod NI POC.

## 6. SÍNTESIS EN UNA FRASE
La herencia jerárquica por posición está PROBADA a $0 (113-E..J heredan "Régimen Simplificado de
Confianza"; recall FISCAL 0→2/7, 0 regresiones, BM25 RESICO #7990→#210) — es la capa correcta y
medible — pero NO basta sola para RESICO por un 2º cuello aguas abajo (reranker-determinista +
cap-de-pool + saturador RMF). Próximo paso $0 recomendado: cerrar ese 2º cuello EN MEMORIA (patrón
cuota-reservada, igual que CUOTA_TESIS) antes de pedir OK para el reindex real de la rama.
