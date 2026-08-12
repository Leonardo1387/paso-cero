# HANDOFF_EVAL_2026-08-06_14 — Fix "tesis=0" aplicado y verificado ($0); correr batería de 10 queries de jurisprudencia

> Para retomar en sesión nueva desde cero: abre sesión y di
> **"lee HANDOFF_EVAL_2026-08-06_14 y continúa"**. Este documento es autocontenido:
> trae objetivo, diagnóstico, fix, verificación y el comando exacto a correr.

## 1. OBJETIVO GENERAL (no perder el hilo)
MVP legal Paso Cero — Módulo A = RAG COMEX + FISCAL-SAT (`app_legal.py` :8503, unified shell).
Visión de esta rama de trabajo: que el abogado reciba respuestas fundadas en LEY **y respaldadas
por CRITERIO jurisprudencial** (tesis/jurisprudencia SCJN/TFJA/TCC) SIN inventar claves. Los
índices `07-index/COMEX-JURISPRUDENCIA/` (587 regs) y `07-index/FISCAL-SAT-JURISPRUDENCIA/`
(3071 regs, todos con `tipo=='tesis'`) ya existen y se inyectan al pool vía
`_recuperar_tesis_juris` (gate: SÓLO ramas con ese índice; vial/CDMX/GUADALAJARA nunca entran).
Milestone inmediato: validar de punta a punta que las tesis llegan al generador y que Sonnet las
cita como criterio, corriendo la batería de 10 consultas de jurisprudencia que el abogado
formuló (5 FISCAL-SAT defensa fiscal + 5 COMEX estrés con NOMs/tesis).

## 2. CONTEXTO / DE DÓNDE VENIMOS
Viene de la sesión "Batería E5.2" (Opus, 2026-08-06), que detectó 2 bugs:
- **Bug 1** (respuesta vacía): el script leía la respuesta de `meta["respuesta"]`, pero
  `buscar_con_evaluacion()` NO genera texto — hay que llamar `generar_respuesta()` aparte.
  → RESUELTO por patrón (el script nuevo ya lo hace bien).
- **Bug 2** (`n_chunks_tesis == 0` en TODOS los casos): diagnóstico pendiente.
  → **RESUELTO esta sesión** (root cause + fix + verificación $0; ver §3).

Handoff EVAL previo más alto = #13 (2026-08-05). Track general va en #97. Este es EVAL #14.

## 3. LO QUE SE HIZO EN ESTA SESIÓN (hechos verificados, TODO $0)

### Root cause de Bug 2 (cadena completa, cada eslabón probado a $0)
1. `_recuperar_tesis_juris` FUNCIONA: recupera 6 tesis correctas y relevantes por rama
   (FISCAL: 69-B / operaciones inexistentes; COMEX: contribución omitida / PAMA).
2. Índices JURISPRUDENCIA tienen contenido real; los 3071/587 regs traen `tipo=='tesis'`.
3. Las tesis SÍ sobreviven al cap `[:35]` pre-reranker: llegan 6/6 (posiciones 9-14).
4. **CULPABLE**: como COMEX/FISCAL son escudo, `reranker_haiku` corre en modo
   `_set_determinista=True`. La MEMBRESÍA de los 8 chunks finales (`MAX_CHUNKS_LLM=8`) la fija
   el **score RRF** (search.py ~L2632-2633), NO Haiku. Escalas INCOMPARABLES:
   chunks-ley `score≈0.9000` (sentinela tras ensamblado) vs tesis `score≈0.02`
   (RRF aislado × `PESO_TESIS=0.6`). Con 8 slots ordenados por score → **0 tesis, siempre**.
   No era Haiku ni el cap; era el desempate determinista por score aniquilando las tesis.

### Fix aplicado (search.py, edición $0, cuota reservada estilo `inyectados_keyword`)
- Nueva constante `CUOTA_TESIS = 2` junto a `PESO_TESIS` (~L2464).
- Antes de armar `pool_para_reranker` (~L3858): se apartan las mejores `CUOTA_TESIS` tesis
  (`tesis_reservadas`, ordenadas por score) y se excluyen de `pool_sin_inyectados` por id.
- Tras el reranker (~L3921, junto a la reinserción de `inyectados_keyword`): las tesis
  reservadas se **append** al FINAL de `chunks_finales` (son CRITERIO → no desplazan a la ley
  del frente). No traen `rerank_score` → sobreviven al filtro `rerank_score>0` por la rama `== ""`.

### Verificación $0 (sin Haiku/Sonnet, `ANTHROPIC_API_KEY=""`, membresía determinista real)
Script ad-hoc `/tmp/hermes-verify-tesis-fix.py` corrido con **exit 0**, TODO VERDE (ya eliminado):
```
[1] import OK | CUOTA_TESIS=2 | MAX_CHUNKS_LLM=8
[2] FISCAL-SAT pool_final=10 TESIS=2 -> OK      (antes 0)
[2] COMEX      pool_final=10 TESIS=2 -> OK      (antes 0)
[3] gate vial CDMX/CUERNAVACA/MONTERREY/CARRETERAS-FEDERAL: tesis=0 -> OK
[4] _spotcheck_tesis_10.py: 10 queries -> OK
```
- FISCAL-SAT → pool_final=10, TESIS=2 (T.C.C. sobre 69-B). COMEX → pool_final=10, TESIS=2
  (TFJA sobre PAMA). Antes del fix: 0 en ambas.
- NO-REGRESIÓN VIAL por alcance (AGENTS.md #1): gate confirmado — sólo COMEX/FISCAL tienen
  índice `-JURISPRUDENCIA`; `_recuperar_tesis_juris` devuelve `[]` para CDMX/CUERNAVACA/
  MONTERREY/CARRETERAS-FEDERAL → `tesis_reservadas=[]` → bloques nuevos = no-ops → pipeline
  byte-idéntico para vial. **Harness vial NO requerido** (cambio provablemente fuera del carril
  vial). `import search` OK.

### Script de la batería creado
`scripts/_spotcheck_tesis_10.py` — las 10 queries del abogado (5 FISCAL-SAT + 5 COMEX, TODAS de
jurisprudencia). Usa el patrón correcto de Bug 1 (`buscar_con_evaluacion` → `generar_respuesta`).
Registra por query `n_chunks_tesis` y `claves_tesis`. Parseo verificado ($0). Escribe
`scripts/_diag_tesis_10_out.json`. Tags: F1-EFOS-materialidad, F2-congelamiento-cuentas,
F3-CSD-sellos, F4-IVA-buenafe, F5-resp-solidaria, C1-PAMA-caducidad, C2-IMMEX-certificacion,
C3-origen-TMEC, C4-clasif-NOMs, C5-regularizacion-maquinaria.

## 4. SIGUIENTE ACCIÓN (exacta)
Correr la batería de 10 queries de jurisprudencia:
```
cd ~/code/paso-cero && venv/bin/python scripts/_spotcheck_tesis_10.py
```
Criterios de éxito (revisar en stdout / en `scripts/_diag_tesis_10_out.json`):
- `queries_con_tesis` ≈ 10/10 y `n_chunks_tesis >= 1` (idealmente 2) por query.
- **Prueba de fuego**: Sonnet CITA la(s) tesis como CRITERIO (clave/órgano/época) SIN inventar
  claves. Cruzar cada clave citada en el texto contra `claves_tesis` del pool. Una clave en la
  respuesta que NO esté en `claves_tesis` = ALUCINACIÓN (bug, reportar).
- Un decline honesto ("no tengo tesis para X") es ACEPTABLE si la rama no cubre el tema; NO es
  MAL. Sólo es MAL inventar una tesis.
- Rúbrica de conteo BIEN/MAL: `references/rag-eval-rubric-and-retrieval-gaps.md` (skill
  paso-cero-platform). Reportar en 2 EJES: seguridad (0 alucinaciones = VERDE) y recall
  (AMARILLO si faltan tesis por ranking), nunca sólo % global.

## 5. ¿GASTA?
**SÍ.** La SIGUIENTE ACCIÓN gasta Haiku (QE/reranker/evaluador) + Sonnet (generación) ×10
queries. Estimado ~$0.30-0.60 según latencia/iteraciones. **Pedir OK explícito antes de correr.**
Todo lo de §3 (fix + verificación) ya está hecho a $0.

## 6. CÓMO VERIFICAR SIN GASTAR
- Re-confirmar el fix a $0 (membresía determinista real, sin API): correr
  `buscar_con_evaluacion(q, filtro_ciudad="FISCAL-SAT", api_key="")` con `ANTHROPIC_API_KEY=""`
  y contar chunks con `tipo=='tesis'` → debe dar 2 (era 0).
- Gate vial a $0: `_recuperar_tesis_juris("CDMX", "...")` → `[]`.
- `import search` (compila; sin arrancar Streamlit).
- NOTA CLI (memoria): los bloques shell con `;`/heredoc/paréntesis/`-c`/regex disparan la
  blocklist. Usar `execute_code` (Python directo) o UN comando simple sin metacaracteres.

## 7. ESTADO GIT
- `git status --short` → ` M search.py` (fix sin commitear) + untracked
  `scripts/_spotcheck_tesis_10.py` y este handoff.
- NO commitear aún: primero validar la batería (§4). El árbol de trabajo es un CAMPO MINADO de
  DATA — NUNCA `git add -A` (metadata.json ~560k-615k líneas, corpus/, backups ~460M). Al
  commitear, sólo `git add search.py scripts/_spotcheck_tesis_10.py`, confirmar con
  `git diff --cached --name-only` que no se coló data/metadata/backups, luego commit. Sanity:
  `venv/bin/python -c "import search"`.
- Streamlit: `app.py` VIAL corre en :8501 (prod, INTOCABLE). `app_legal.py` va en :8503 (otro
  puerto) → NO hace falta matar el vial para levantarlo:
  `streamlit run app_legal.py --server.port 8503`.

## 8. ARCHIVOS TOCADOS ESTA SESIÓN
- `search.py` — `CUOTA_TESIS=2`, apartado de `tesis_reservadas` pre-reranker, reinserción
  post-reranker al final de `chunks_finales`.
- `scripts/_spotcheck_tesis_10.py` — NUEVO, batería de 10 queries de jurisprudencia.
- `/tmp/hermes-verify-tesis-fix.py` — verificación ad-hoc $0 (corrida exit 0, luego eliminada).
