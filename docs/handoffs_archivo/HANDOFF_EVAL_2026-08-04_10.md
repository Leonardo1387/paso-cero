# HANDOFF_EVAL_2026-08-04_10 — Sprint A cerrado ($0) + A1 HyPE calibrado (decisión de scope pendiente)

Fecha: 4 agosto 2026
Handoff anterior: HANDOFF_EVAL_2026-08-04_9.md (Sprint A: A1 HyPE, A2 decline, A3 taxonomía).
Análisis base: docs/ANALISIS_ESTRATEGICO_RAG_2026-08-04.md + docs/VEREDICTO_HARNESS_COMEX_FISCAL_2026-08-04.md
Estado: **A2 y A3 HECHOS Y VERIFICADOS ($0). A1 HyPE CALIBRADO con costo real medido —
falta SOLO decidir scope y lanzar el lote (gasta). Deuda #8 (gate vial + commit) SIGUE ABIERTA.**

---

## 0. TL;DR — LEE ESTO PRIMERO

- **A2 (motivo_decline) y A3 (taxonomía materia): COMPLETOS, verificados $0, NO commiteados.**
- **A1 (HyPE): la infra de generación está LISTA y CALIBRADA. El costo real NO es ~$0.5 del
  handoff #9 — es $4.15 para el foco F3+F8 completo, o $0.80 para el piloto mínimo F3.**
  Falta la decisión del dev sobre scope + lanzar `--generar --si`, y LUEGO cablear al RRF.
- **Economía HyPE (calibrada $0.00118/chunk): FISCAL 100%=$24.95, COMEX 100%=$22.42.**
  Pero HyPE NO se hace al 100%: va SOLO sobre leyes base desplazadas, NO sobre saturadores
  (RMF, anexos, Ley_Fed_Derechos). FISCAL selectivo (leyes base) ≈ $8.8. Ver §4.

---

## 1. OBJETIVO GENERAL (no perder el hilo)

Plataforma jurídica RAG multi-rama (Paso Cero). Motor único (`buscar_con_evaluacion` +
`generar_respuesta`) sirviendo COMEX/FISCAL-SAT/LABORAL/…, camino a cruzar 2+ FAISS en un
veredicto único. Harness 4-ago: 81.2% global (FISCAL 87.5%, COMEX 75%), 0 alucinaciones,
0 fallos totales. La deuda NO es corpus ni metadata (FIX-B la cerró): es **recall de ranking**
(el chunk correcto está indexado pero no sube al top-K en queries abstractas). Sprint A ataca
eso SIN re-embeddear.

## 2. LO QUE SE HIZO EN ESTA SESIÓN (Sprint A, parte $0)

### A2 — Campo `motivo_decline` en el audit log. HECHO, $0, verificado.
- NUEVO helper `_clasificar_motivo_decline(chunks_finales, corpus_gap)` en **search.py ~L430**
  (justo debajo de `_escribir_audit_log`). Heurística PURA sin LLM, sin red.
- Se invoca UNA sola vez en el bloque de audit log (**search.py ~L3780**), solo cuando la
  respuesta NO fue suficiente. Si fue suficiente → campo `None`.
- Taxonomía derivada de señales YA existentes en runtime:
  - `gap_corpus`   = flag `_corpus_gap` (metodo_eval="heuristica_corpus_gap") o cero chunks.
  - `metadata_mala`= campo `articulo` diverge de los encabezados ARTICULO del texto (residuo FIX-B).
  - `ranking_bajo` = hubo chunks pero max(rerank_score) < MIN_RERANK_SCORE (=4.0), o fallback.
- VERIFICACIÓN $0: `venv/bin/python scripts/_probe_a2_motivo_decline.py` → TODO VERDE
  (4 casos frontera + robustez + import + invocación única). `router/legal_ids.py` autotest verde.
- CARRIL VIAL INTACTO: helper post-loop, read-only. Por AGENTS.md #1 NO requiere harness vial
  (rama-scoped, no toca retrieval/generación/guardrail/vial).

### A3 — Taxonomía cerrada de `materia`. HECHO, $0.
- CONGELADA en **docs/ESPEC_MAESTRA_CHUNKING_LEGAL_MX.md §6.1** (nueva sección).
  taxonomia_version:1. COMEX 14 valores, FISCAL-SAT 16, LABORAL 12 (reservada, sin indexar),
  VIAL 7 (no re-etiquetar), TRANSVERSAL 7. snake_case ASCII, valor único + 2ª transversal
  opcional en sub_materia. Cierra el TODO de ESPEC §6. Se puebla en Sprint B (legal_smart_v2).

### Bitácora
- Ambos fixes registrados en **docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md §6** (AGENTS.md #5).

## 3. A1 HyPE — ESTADO: infra lista + calibrada. FALTA lanzar lote + cablear RRF.

### Qué es HyPE aquí
Por cada chunk (artículo/fracción), generar N≈5 preguntas coloquiales que ese chunk
respondería, e indexarlas apuntando al `chunk_id` original. El índice de artículos actual
queda intacto como 2ª capa; el RRF recibe candidatos de AMBOS índices. Ataca F3/F8/C1/C3:
query abstracta/coloquial no alinea con el texto legal formal → doc correcto fuera del top-K.

### Infra construida (LISTA, en el working tree)
- **scripts/_hype_generar_fiscal.py** — generador. Modos:
  - `--calibrar` → 5 chunks, imprime costo real proyectado. NO escribe salida. YA EJECUTADO.
  - `--generar --si` → lote completo (sin --si es dry-run). Reanudable (checkpoint por chunk_id
    en el .jsonl; re-lanzar salta lo ya hecho). `--limit N` para cap gradual.
  - Salida: `07-index/FISCAL-SAT/hype_questions.jsonl` (una línea por chunk:
    {chunk_id, documento, articulo, preguntas:[...]}).
  - Modelo claude-haiku-4-5 (idéntico a search.py). Scope actual del script = DOCS_FOCO =
    {Ley_IVA, Reglamento_LIVA, Ley_ISR, Reglamento_LISR} (los desplazados por RMF en F3/F8).
    RMF se EXCLUYE a propósito (es el saturador, no el desplazado).

### Calibración REAL ejecutada (5 chunks, gasto real ~$0.006)
- Calidad EXCELENTE. Ej. Ley_IVA → "¿Si le doy en renta un departamento a alguien, tengo que
  pagar IVA?" — exactamente la query coloquial que hoy no alinea.
- **Costo por chunk = $0.00118** (in=344 tok/chunk, out=167 tok/chunk aprox).
- Proyección foco F3+F8 (3,518 chunks) = **$4.15**, ~132 min serial (paralelizable con
  _API_POOL a ~20-30 min).

### Lo que FALTA de A1 (en orden)
1. **Decidir scope** (ver §4) y correr `_hype_generar_fiscal.py --generar --si` (ajustando
   DOCS_FOCO o --limit según scope). GASTA.
2. **Cablear al retrieval** (NO hecho aún): construir un 2º índice FAISS ligero sobre las
   preguntas HyPE (mismo modelo paraphrase-multilingual-MiniLM-L12-v2, 384-dim), o embeber las
   preguntas y en `_faiss_search` añadir sus hits (mapeados a chunk_id) al pool ANTES del RRF.
   Diseño aditivo: el FAISS de artículos (07-index/FISCAL-SAT/faiss_index.bin) NO se toca.
   Punto de inyección natural: donde se ensambla `pool_para_reranker` (search.py ~L3595) o en
   `_faiss_search` (~L2281). El RRF ya fusiona multi-lista (`_rrf_fusion_multi`).
3. **Medir**: re-correr `scripts/_eval_fiscal_comex_2aug.py` (~$0.28, PEDIR OK) y verificar
   F3/F8 suben de 0.5→1.0 sin regresar F1-F7.

## 4. ECONOMÍA HyPE — números reales (responde "¿$50 por FAISS?")

Costo calibrado: **$0.00118/chunk**. Totales medidos:
- FISCAL-SAT 100% (21,141) = **$24.95**  |  COMEX 100% (19,003) = **$22.42**  →  2 FAISS = ~$47.

**Pero HyPE al 100% es un ERROR.** Regla: HyPE va sobre los docs DESPLAZADOS (leyes base
específicas), NO sobre los SATURADORES de alto volumen. En FISCAL los saturadores son
RMF_2026 (9,608 ch, $11.34) y Ley_Federal_de_Derechos (4,058, $4.79); ponerles HyPE empeora
la saturación del top-K. Excluyéndolos:
- **FISCAL leyes-base selectivo** (ISR+IVA+IEPS+CFF+reglamentos+SAT+Antilavado, 7,475 ch) ≈ **$8.8**
  → cubre F3, F8 y casi toda query fiscal real.
- **Piloto prueba-concepto F3** (Ley_IVA 577 + Reglamento_LIVA 100 = 677 ch) = **$0.80**
  → prueba si HyPE mueve la aguja ANTES de escalar.
- **Piloto F3+F8** (añade Ley_ISR + Reglamento_LISR, 3,518 ch) = **$4.15**.

Palancas para bajar más (si se decide escalar):
- Batching (N chunks/llamada) amortiza el system prompt → ~-25/30% en input.
- 3 preguntas en vez de 5 → menos output.
- Selectividad por doc (la de mayor impacto): saltar RMF/anexos/LFD siempre.

Conclusión para el dev: **rollout por FAISS ≈ $5-10 selectivo, NO $25 ciego.** Y solo se
escala DESPUÉS de que el piloto $0.80 demuestre el lift.

## 5. DECISIÓN PENDIENTE (lo que el agente debe preguntar/ejecutar)
Opciones de scope para el primer lote HyPE (todas GASTAN):
  (a) Piloto F3 mínimo (677 ch) ~$0.80 — recomendado para probar concepto.
  (b) F3+F8 (3,518 ch) ~$4.15 — piloto completo del handoff #9.
  (c) FISCAL leyes-base (7,475 ch) ~$8.8 — cubre casi todo FISCAL.
Tras generar: cablear al RRF (§3.2, $0) y medir con harness (~$0.28, PEDIR OK).

## 6. DEUDA HEREDADA DEL #8 — SIGUE ABIERTA (no olvidar)
El cableado del guardrail (#8) está APLICADO en search.py L4912 (`from router.legal_ids import
expandir_conjunto`) pero SIN COMMIT, y el gate vial `tests/harness_produccion.py --si`
(12/12, ~$0.48) NO se ha corrido. Como `validar_groundedness` es código COMPARTIDO, ese gate
es OBLIGATORIO antes de commitear (AGENTS.md #1/#4). Verificación $0 previa (import + probe R1d)
ya verde. → Acción: PEDIR OK → correr harness vial → si 12/12, commit "refactor(guardrail):
parser único router/legal_ids.py + FASE 0 audit" (NO mezclar los metadata.json de FIX-B).

## 7. VERIFICAR SIN GASTAR ($0)
- `venv/bin/python -c "import search"` → sin ImportError.
- `venv/bin/python router/legal_ids.py` → "AUTOTEST legal_ids: OK".
- `venv/bin/python scripts/_probe_a2_motivo_decline.py` → "PROBE A2: TODO VERDE".
- `venv/bin/python scripts/_hype_generar_fiscal.py --calibrar` → costo real (gasta ~$0.006).

## 8. ESTADO GIT
HEAD: `5180368 fix(retrieval): determinismo escudo — memoiza traduccion + reranker set-determinista`
Working tree SUCIO. Cambios NUEVOS de esta sesión (sin commitear):
- M `search.py` (A2: helper _clasificar_motivo_decline + campo motivo_decline en log;
  ADEMÁS ya traía el cableado guardrail #8 sin commitear de la sesión previa).
- M `docs/ESPEC_MAESTRA_CHUNKING_LEGAL_MX.md` (A3: §6.1 taxonomía cerrada).
- M `docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md` (§6 bitácora A2/A3).
- ?? `scripts/_hype_generar_fiscal.py`, `scripts/_probe_a2_motivo_decline.py` (nuevos).
- ?? `07-index/FISCAL-SAT/hype_questions.jsonl` (aún NO existe; se crea al correr --generar).
- (+ working tree previo: metadata.json FIX-B, router/legal_ids.py, docs varios — ver #9 §7).

## 9. ARCHIVOS CLAVE
```
search.py ~L430    _clasificar_motivo_decline (A2, helper $0).
search.py ~L3780   invocacion motivo_decline en audit log (A2).
search.py ~L4912   guardrail cableado a router/legal_ids (deuda commit #8, §6).
search.py ~L2281   _faiss_search / ~L3595 ensamblado pool_para_reranker (punto de cableado HyPE).
scripts/_hype_generar_fiscal.py       generador HyPE (--calibrar / --generar --si). LISTO.
scripts/_probe_a2_motivo_decline.py   probe $0 de A2. VERDE.
scripts/_eval_fiscal_comex_2aug.py    harness 16q (medir A1; ~$0.28, PEDIR OK).
docs/ESPEC_MAESTRA_CHUNKING_LEGAL_MX.md §6.1   taxonomía materia CONGELADA (A3).
docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md §6          bitácora de fixes.
07-index/FISCAL-SAT/{faiss_index.bin,metadata.json,index_info.json}   FAISS FISCAL (21,141 ch).
tests/harness_produccion.py --si       gate vial ($0.48, OBLIGATORIO para commit #8).
```
