# HANDOFF_EVAL_2026-08-04_9 — Sprint A: subir recall (HyPE + clasificar decline + taxonomía materia)

Fecha: 4 agosto 2026
Handoff anterior: HANDOFF_EVAL_2026-08-04_8.md (cableado guardrail→router/legal_ids.py — código
  APLICADO en search.py L4912, PERO ver §7: sin commit y sin gate vial todavía).
Análisis base: docs/ANALISIS_ESTRATEGICO_RAG_2026-08-04.md + docs/VEREDICTO_HARNESS_COMEX_FISCAL_2026-08-04.md
Estado: **LISTO PARA EJECUTAR EN SESIÓN NUEVA.**

---

## 1. OBJETIVO GENERAL (no perder el hilo)

Plataforma jurídica RAG multi-rama (Paso Cero). Meta viva: un solo motor
(`buscar_con_evaluacion` + `generar_respuesta`) sirviendo COMEX/FISCAL-SAT/LABORAL/…, camino a
cruzar 2+ FAISS en un veredicto único (SPEC §4). El harness del 4-ago dejó el sistema en
**81.2% global (FISCAL 87.5%, COMEX 75%), 0 alucinaciones, 0 fallos totales** — AMARILLO-VERDE:
apto para MVP supervisado. La deuda restante NO es corpus ni metadata (FIX-B la cerró): es
**recall de ranking** (el chunk correcto está indexado pero no sube al top-K en queries
abstractas). Sprint A ataca eso SIN re-embeddear.

## 2. CONTEXTO / DE DÓNDE VENIMOS

- #8 cableó el guardrail al parser único. El harness COMEX/FISCAL (`_eval_fiscal_comex_2aug.py`)
  saltó de 53%→81% global (COMEX +37.5 pts) al cerrarse la contaminación vial.
- Diagnóstico de los 6 casos 0.5 (F3,F8,C1,C3,C4,C8): docs genéricos de alto volumen
  (RMF_2026 9,608 chunks; TMEC_07) desplazan del top-K al doc específico correcto. Patrón
  BUG-RECALL-FLAKY. Ninguno alucinó — todos declinaron/respondieron honesto. Detalle en el
  VEREDICTO §3.

## 3. SIGUIENTE ACCIÓN — Sprint A, 3 tareas (orden recomendado)

### A1 — HyPE sobre el corpus existente (mayor ROI). ¿GASTA? SÍ (~$2-4 Haiku, una vez).
Objetivo: por cada chunk (artículo/regla) generar N≈5 preguntas coloquiales que ese chunk
respondería, e indexarlas apuntando al chunk_id original. El índice de artículos actual queda
intacto como 2ª capa; el RRF recibe candidatos de AMBOS índices.
- NO existe hoy (`grep -rl "HyPE\|hypothetical\|preguntas_hipoteticas"` → vacío).
- Diseño: capa aditiva, no toca el FAISS de artículos. Empezar por FISCAL-SAT (12 docs, barato)
  como piloto medible: re-correr `_eval_fiscal_comex_2aug.py` y verificar que F3/F8 suben de 0.5→1.0.
- PEDIR OK antes de generar (gasta Haiku). Piloto FISCAL primero (~$0.5) antes de todo el corpus.
- Meta reportada por la técnica: +42% context precision, +45% claim recall.

### A2 — Clasificar razón de decline en el audit log. ¿GASTA? NO ($0).
La infra YA existe: `_escribir_audit_log` (search.py:401) escribe a `07-index/rag_audit_log.jsonl`;
el evaluador de suficiencia ya produce `razon` (texto libre) y se loguea en el `historial`
(search.py L3719). FALTA: un campo categorizado `motivo_decline` ∈ {metadata_mala | ranking_bajo |
gap_corpus} derivado en el bloque de log L3706-3728.
- Heurística $0 para clasificar (sin LLM): al construir `_log_entry`, si `not suficiente`:
  - si el doc esperado/citado aparece en los chunks recuperados pero con score bajo → `ranking_bajo`;
  - si el `articulo` de metadata diverge del texto (chequeo FIX-B) → `metadata_mala`;
  - si ningún chunk del doc autoritativo fue recuperado en absoluto → `gap_corpus`.
- Es RAMA-SCOPED y solo AÑADE un campo al log (no toca el carril vial ni el guardrail): la
  no-regresión se valida con `venv/bin/python -c "import search"` + un probe $0, NO con el
  harness vial (AGENTS.md #1). Verificar con `grep` que el path vial no cambia.

### A3 — Taxonomía cerrada de `materia` COMEX/FISCAL. ¿GASTA? NO ($0).
Cerrar el TODO de ESPEC §6. La primera versión ya está bosquejada en
ANALISIS_ESTRATEGICO §3.4 (listas por rama). Acción: fijarla en la ESPEC como taxonomía cerrada
y dejarla lista para poblar en legal_smart_v2 (Sprint B). Solo edición de docs.

## 4. ¿GASTA? (resumen)
- A1 HyPE: **SÍ** (~$2-4 total; piloto FISCAL ~$0.5). PEDIR OK.
- A2 clasificar decline: **NO** ($0, solo añade campo al log).
- A3 taxonomía materia: **NO** ($0, edición de docs).
- Re-correr harness para medir A1: **SÍ** (~$0.28). PEDIR OK.

## 5. CÓMO VERIFICAR SIN GASTAR
- `venv/bin/python -c "import search"` → sin ImportError.
- `venv/bin/python router/legal_ids.py` → "AUTOTEST legal_ids: OK".
- Mapa de docs indexados ($0): leer `07-index/{COMEX,FISCAL-SAT}/metadata.json` → confirmar que
  el doc esperado de cada query SÍ está indexado ANTES de calificar (todos lo están al 4-ago).
- A2: tras el cambio, correr 1 query local y `tail 07-index/rag_audit_log.jsonl` → ver el nuevo
  campo `motivo_decline`.

## 6. DEUDA HEREDADA DEL #8 — CERRAR ANTES O EN PARALELO (no olvidar)
El cableado del guardrail (#8) está en el working tree SIN COMMIT y **el gate vial
`tests/harness_produccion.py --si` (12/12, ~$0.48) NO se ha corrido.** Como `validar_groundedness`
es código COMPARTIDO, ese gate es OBLIGATORIO antes de commitear (AGENTS.md #1/#4). El harness
COMEX/FISCAL del 4-ago NO lo sustituye. Verificación $0 previa (import + probe R1d) ya verde.
→ Acción: PEDIR OK → correr harness vial → si 12/12, commit "refactor(guardrail): parser único
  router/legal_ids.py + FASE 0 audit (SPEC §6)" (NO mezclar los metadata.json de FIX-B).

## 7. ESTADO GIT
HEAD: `5180368 fix(retrieval): determinismo escudo — memoiza traduccion + reranker set-determinista`
Working tree SUCIO (sin commitear):
- M `search.py` (+7/-50: cableado guardrail #8 — bloque inline reemplazado por `_expandir_ids`)
- M `07-index/COMEX/metadata.json`, `07-index/FISCAL-SAT/metadata.json` (FIX-B #6/#7)
- ?? `router/legal_ids.py`, `scripts/_audit_fase0.py` (nuevos #8)
- ?? nuevos de esta sesión: `docs/VEREDICTO_HARNESS_COMEX_FISCAL_2026-08-04.md`, este handoff
- ?? varios `_bak_*` / `_parqueo` (backups, NO commitear)

## 8. ARCHIVOS CLAVE
```
scripts/_eval_fiscal_comex_2aug.py        harness 16q COMEX+FISCAL (editar array QUERIES para ampliar).
docs/VEREDICTO_HARNESS_COMEX_FISCAL_2026-08-04.md   veredicto + diagnóstico de esta corrida.
docs/ANALISIS_ESTRATEGICO_RAG_2026-08-04.md  §3 formatos raw (TIPOS A-H) + §3.4 taxonomía materia.
docs/ESPEC_MAESTRA_CHUNKING_LEGAL_MX.md   contrato de metadata; §6 TODO taxonomía (A3).
search.py:401 _escribir_audit_log / L3706-3728 bloque de log   objetivo de A2.
search.py L4884-4915 validar_groundedness    guardrail (deuda de commit #8, ver §6).
tests/harness_produccion.py --si          gate vial ($0.48, OBLIGATORIO para el commit #8).
07-index/rag_audit_log.jsonl              audit log donde cae motivo_decline (A2).
```
