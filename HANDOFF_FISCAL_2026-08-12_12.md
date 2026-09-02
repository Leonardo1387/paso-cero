# HANDOFF FISCAL 2026-08-12_12 — LABORAL: APPEND de 3 docs EJECUTADO ($0) + regresión de recall diagnosticada (P-LAB-1)

Fecha: 2026-08-12
Track: CORPUS/RETRIEVAL escudo — RAMA LABORAL. Continúa _11 (P1 cerrado).
Cadena: _8 (auditoría e2e → 3 patrones + roadmap LABORAL) → _9 (probe $0 corrige P1) →
  _10 (3 vías + corpus objetivo LABORAL) → _11 (FIX P1 poda FUENTE huérfana, cerrado) →
  **_12 (este: ejecuta vía 4.C = ABRIR LABORAL. APPEND de LFTSE+LISSSTE+NOM-035 hecho $0;
  destapa regresión de recall por dilución = P-LAB-1, el mismo P2-slang de FISCAL).**
Modelo: Sonnet basta. Regla AGENTS.md #6: toda afirmación verde/roja lleva comando + salida verbatim.

⚠️ ARRANQUE DE SESIÓN:
- Cargar skills `paso-cero-corpus-pipeline` + `paso-cero-handoff-protocol`.
- MEMORIA ~99%/~96% llena → NO memory(add) (dispara loop de ~6 intentos). Hechos nuevos van AQUÍ.
- El HANDOFF manda; este (_12) es el N más alto de la serie FISCAL, dated hoy → arranca por aquí.
- CLI: bloques shell con `;`/`#`/paréntesis/regex disparan blocklist o los deniega el usuario →
  usar tools nativas (search_files/read_file/patch/write_file) y para scripts UN `.py` con UN solo
  comando `./venv/bin/python <x>`. Para filtrar ruido HF/PDF: `| grep -vE "Warning|HF_TOKEN|HTTP Request|Loading weights|CropBox|MediaBox"`. Modelos Anthropic (sonnet-4-6, haiku-4-5) OK.

═══════════════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════════════
MVP escudo legal (FISCAL-SAT/COMEX/LABORAL/CONSUMIDOR) apto para demo/piloto Citibanamex
(meta 2 meses): retrieval grounded, 0 alucinaciones, citas de fuente CORRECTAS. Esta sesión
abre la rama LABORAL ampliando su corpus para que "funcione bien" (orden del usuario: indexar
derecho laboral + probar en Streamlit; los acrónimos quedan después).

═══════════════════════════════════════════════════════════════════════════════
## 1. LA LIBRERÍA / EL "QUÉ VA" (la preocupación recurrente del usuario, resuelta)
═══════════════════════════════════════════════════════════════════════════════
- EMBEDDING: `paraphrase-multilingual-MiniLM-L12-v2` (cacheado local, dim 384). $0, sin API.
- FAISS: `IndexFlatIP` (coseno con vectores L2-normalizados). Soporta `index.add()` incremental nativo.
- Librerías verificadas presentes en venv: faiss 1.13.2, sentence_transformers 5.5.1, fitz(PyMuPDF)
  1.28.0, pdfplumber 0.11.9. (Comando: `./venv/bin/python -c "import faiss,sentence_transformers,fitz,pdfplumber"` OK).
- APPEND vs REBUILD (REGLA DE ORO, PLAYBOOK): añadir docs a rama viva = cargar faiss + encodear SOLO
  lo nuevo + `index.add()` + append metadata + backup. NUNCA `pipeline.py --fase 5/7` (BORRAN y
  reconstruyen la rama entera: fase_5 L1469 `unlink()` de chunks; fase_7 L1776-1781 elimina de
  metadata los regs de la misma ciudad y re-encodea todo). Correr el pipeline habría requerido tener
  el corpus LABORAL completo en 01-ocr/input/ — y ese dir tiene los 128 PDFs COMEX, no LABORAL.
- LLM_TAGS_HABILITADO está OFF por defecto → `tags_contextuales=[]` (igual que 4504/4604 chunks vivos).
  El APPEND NO llama a ninguna API. 100% $0.

═══════════════════════════════════════════════════════════════════════════════
## 2. LO QUE SE HIZO EN ESTA SESIÓN (vía 4.C del _10 = ABRIR LABORAL)
═══════════════════════════════════════════════════════════════════════════════

### 2.1 Verificación de headers de los 3 PDFs RAW (regla PLAYBOOK: no confiar en filename)
scripts/_probe_laboral_headers.py ($0). raw_pdfs en corpus/LABORAL/raw_pdfs/:
- LFTSE.pdf              — 60 pp, 253 "Artículo N" → camino ley_mx. **Última Reforma DOF 15-01-2026**, Cámara Diputados. VIGENTE.
- LISSSTE.pdf           — 128 pp, 263 "Artículo N" → camino ley_mx. **Última Reforma DOF 15-01-2026**. VIGENTE.
- NOM-035-STPS-2018.pdf — 41 pp, 0 "Artículo N", estructura numeral "3.1/4.2/5.1…" (DOF 23/10/2018).

### 2.2 Elección de chunker (scripts/_diag_nom035.py, $0)
- LFTSE/LISSSTE → `pipeline.chunking_legal_semantico_v2` camino ley_mx (idéntico a como se indexó LFT).
- NOM-035 → `_chunk_comex_core.chunk_comex(..., "rgce", ...)`: clasificador COMEX-core lo cataloga
  como "rgce" (numeral-aware, 99 headers N.N). articulo=`NOM035STPS2018-N.N` POBLADO. Es el MISMO
  patrón que las NOMs SCFI (050/141) de COMEX. ⚠️ NUNCA `_preprocess_noms.py` / `_chunk_numeral_core`
  (esos son VIALES: NOM_IDS 012/014/015/068/087 SCT + curados; contaminarían LABORAL — pitfall
  documentado en HANDOFF_CORPUS §0.2).

### 2.3 Script APPEND creado: scripts/_append_laboral.py (dry-run por defecto, --commit aplica)
Reutiliza las MISMAS funciones del pipeline para fidelidad byte con los 3 docs vivos:
`P._extraer_pdf` (pdfplumber) → limpieza reproduciendo fase_4.limpiar_texto+unificar_terminos
(`_limpiar_ruido_estructural`, NFC, colapso espacios, TERMINOLOGIA_UNIFICADA) → chunker por camino →
build de registro con esquema IDÉNTICO a fase_5/fase_7 (id uuid4, contexto_global, owner="Equipo
Paso Cero", version 1.0, sensitivity interno, tags=["reglamento","transito"], tags_contextuales=[],
language es) → texto_embedding = `P._normalizar_texto_corpus(contexto_global+"\n\n"+texto)` (idéntico
a fase_7._texto_embedding) → encode(normalize_embeddings=True) → index.add → append metadata → info.
GATE de seguridad: aborta si algún chunk queda con articulo VACÍO (evita veto groundedness).

### 2.4 APPEND EJECUTADO con --commit. Backup previo creado.
LABORAL: 4604 vec/3 docs (LFT 3081, LSS 1102, LIFNVT 421) → **6008 vec/6 docs** (+LFTSE 426,
+LISSSTE 774, +NOM_035_STPS_2018 204 = 1404 chunks nuevos). Backups:
07-index/LABORAL/{faiss_index.bin,metadata.json,index_info.json}.bak_laboral_20260812_140541
Índices de OTRAS ramas (FISCAL/COMEX/vial) INTOCADOS. Vectores LFT/LSS/LIFNVT viejos INTOCADOS
(el APPEND solo hace add, no re-encodea).

═══════════════════════════════════════════════════════════════════════════════
## 3. EVIDENCIA DE PROBES (VERBATIM) — AGENTS.md #6
═══════════════════════════════════════════════════════════════════════════════

### 3.1 [$0] DRY-RUN del APPEND — chunking correcto, 0 articulo vacío
COMANDO: ./venv/bin/python scripts/_append_laboral.py
SALIDA (esencial):
  ESTADO PREVIO: faiss ntotal=4604 | metadata regs=4604 | docs=['LFT','LIFNVT','LSS']
  [ley_mx ] LFTSE             chunks= 426 | articulo_vacio=0 | ej_art=['10 Bis','10.','100.','101.','102.']
  [ley_mx ] LISSSTE           chunks= 774 | articulo_vacio=0 | ej_art=['1.','10.','100.','101.','102 Bis']
  [rgce   ] NOM_035_STPS_2018 chunks= 204 | articulo_vacio=0 | ej_art=['NOM035STPS2018-10.1',...]
  TOTAL chunks nuevos: 1404

### 3.2 [$0] COMMIT del APPEND — integridad ntotal==metadata
COMANDO: ./venv/bin/python scripts/_append_laboral.py --commit
SALIDA (esencial):
  backup creado: *.bak_laboral_20260812_140541
  vectores nuevos: (1404, 384)
  OK APPEND: faiss ntotal=6008 | metadata regs=6008 | docs=6
  INTEGRIDAD OK: ntotal == len(metadata).

### 3.3 [$0] Recuperabilidad de los 3 docs NUEVOS — tests/probe_laboral_append_recuperable.py
COMANDO: ./venv/bin/python tests/probe_laboral_append_recuperable.py
SALIDA:
  [HIT @#1] LFTSE   'derechos de los trabajadores al servicio del...'
  [HIT @#1] LFTSE   'nombramiento de los trabajadores del estado'
  [HIT @#1] LISSSTE 'pension por jubilacion del ISSSTE'
  [HIT @#2] LISSSTE 'seguro de retiro cesantia en edad avanzada...'
  [HIT @#1] NOM_035 'obligaciones del patron sobre riesgo psicosocial'
  [HIT @#1] NOM_035 'identificacion de factores de riesgo psicosocial...'
  RECUPERABILIDAD: 6/6
=> Los 3 docs nuevos FUNCIONAN (se recuperan y son citables).

### 3.4 [$0] Baseline recall PRE-append — tests/_recall_baseline_pre_laboral.json
COMANDO: ANTHROPIC_API_KEY="" ./venv/bin/python tests/harness_slang_recall.py --tag baseline_pre_laboral
SALIDA (esencial): LABORAL recall@12 = 1/3 (subcontratacion HIT@#7, aguinaldo MISS, despido MISS).
  GLOBAL 4/14. FISCAL 1/7, COMEX 0/2, CONSUMIDOR 2/2.

### 3.5 [$0] Recall POST-append — REGRESIÓN detectada
COMANDO: ANTHROPIC_API_KEY="" ./venv/bin/python tests/harness_slang_recall.py
SALIDA (esencial): LABORAL recall@12 = **0/3** (subcontratacion MISS top:LFT,LFT,LFT,LSS,LSS,LFTSE;
  aguinaldo MISS top:LFT,LISSSTE,LFT...; despido MISS top:LFT×6). GLOBAL 3/14.
  FISCAL 1/7 / COMEX 0/2 / CONSUMIDOR 2/2 IDÉNTICOS al baseline (el APPEND no tocó esas ramas). ✓

### 3.6 [$0] Diagnóstico de la regresión — NO es pérdida de datos
COMANDO: ./venv/bin/python tests/_diag_laboral_perdida.py
SALIDA: los 3 chunks gold LFT SIGUEN en metadata: subcontratacion→1 chunk (art 15),
  aguinaldo→1 chunk (art 87), despido→5 chunks (art 48/50/157). TOTAL 6008 regs, 6 docs.

### 3.7 [$0] Diagnóstico causa-raíz — es RECALL VECTORIAL (embedding), no pipeline
COMANDO: ./venv/bin/python tests/_diag_laboral_coseno.py
SALIDA (rank del chunk gold LFT por COSENO CRUDO puro entre los 6008, sin BM25/RRF/pipeline):
  'es legal el outsourcing'                       → rank #377  score=0.404
  'cuanto me toca de aguinaldo'                   → rank #3061 score=0.151
  'cuanto debe pagar de indemnizacion por despido'→ rank #16   score=0.673
=> El MiniLM no acerca el slang ciudadano al texto legal formal. Con 3 docs colaba por
   BM25/ventana; con 6 docs (+1404 chunks de LFTSE/LISSSTE con vocabulario solapado:
   "aguinaldo","indemnización","trabajador") los gold LFT quedan sepultados fuera del pool=25.

═══════════════════════════════════════════════════════════════════════════════
## 4. INTERPRETACIÓN (importante — no malinterpretar la regresión)
═══════════════════════════════════════════════════════════════════════════════
- El APPEND es CORRECTO y se QUEDA. NO revertir. Los 3 docs nuevos se recuperan bien (3.3), la
  integridad es exacta (3.2), no hubo pérdida (3.6), y las otras ramas no se movieron (3.5).
- La caída LABORAL 1/3→0/3 del harness es el patrón **P2 (recall-por-slang)** ya conocido en FISCAL
  (RESICO), ahora AGRAVADO por dilución al ampliar el corpus. El harness $0 no usa reranker Haiku,
  pero como el coseno pone el gold en #377/#3061, tampoco entraría al pool=25 → el reranker NO lo
  salvaría en prod. => El fix P2-slang es ahora NECESARIO para que las consultas LFT en lenguaje
  ciudadano sigan funcionando con el corpus ampliado.
- Registrado en docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md sección "RAMA LABORAL" como P-LAB-1.

═══════════════════════════════════════════════════════════════════════════════
## 5. SIGUIENTE ACCIÓN (elegir; pedir OK donde GASTA — AGENTS.md #3)
═══════════════════════════════════════════════════════════════════════════════
El usuario pidió "indexar laboral + probar en Streamlit". El indexado está HECHO. Probar en
Streamlit AHORA mostraría el gap P-LAB-1 en slang LFT → lo sensato es aplicar el fix P2-slang
ANTES de la demo. Orden sugerido:

### 5.A — FIX P2-SLANG (recall por slang/acrónimo). $0 hasta la batería. PRIORIDAD ALTA.
Diccionario slang/acrónimo→forma-canónica aplicado en carril escudo (gated `_es_escudo`) ANTES de
FAISS/BM25. Cubre FISCAL (resico→régimen simplificado de confianza; EFOS/EDOS→69-B; DIOT) Y LABORAL
("cuanto me toca de aguinaldo"→"aguinaldo prestación anual artículo 87"; "outsourcing"→
"subcontratación registro"; "me corrieron/despido injustificado"→"indemnización tres meses
salario"). NO tocar traducción vial. Medir con tests/harness_slang_recall.py (extender banco_slang.json
con variantes; gold ya anclado a HUELLA DE TEXTO). Diccionario+harness = $0; sólo la batería e2e GASTA.
Entry: search.py, carril escudo, antes de construir el retriever. Ver HANDOFF _10 §4.B para el diseño.

### 5.B — PROBAR EN STREAMLIT (lo que pidió el usuario). GASTA (Sonnet por consulta).
`./venv/bin/streamlit run app.py` → :8501. Probar consultas LABORAL de las 3 nuevas leyes
(ISSSTE pensión, LFTSE apartado B, NOM-035 riesgo psicosocial) + LFT en slang. Identificar bugs de
UI/citas/latencia. PEDIR OK (cada consulta llama Sonnet). Idealmente DESPUÉS de 5.A para no chocar
con P-LAB-1 en la demo.

### 5.C — Batería pagada e2e LABORAL (~8 queries, patrón scripts/_bateria_palanca2_fiscal.py).
GASTA (~$0.30). Lectura MANUAL contra tabla objetivo, 2 ejes (seguridad/recall). PEDIR OK.

### 5.D — (fase 2, después) LABORAL-JURISPRUDENCIA: crear 07-index/LABORAL-JURISPRUDENCIA/,
agregar rama a RAMAS_JURIS_FAISS en app_legal.py. Hereda la poda P1 (_11) por el gate clave-aware.
Corpus objetivo completo (Constitución 123 A/B, 8 Convenios OIT, T-MEC Cap.23, LISSSTE ya hecho,
etc.) en HANDOFF_FISCAL_2026-08-12_10.md §3.

═══════════════════════════════════════════════════════════════════════════════
## 6. ¿GASTA la siguiente acción?
═══════════════════════════════════════════════════════════════════════════════
5.A diccionario+harness = $0. GASTAN: 5.B Streamlit (Sonnet/consulta), 5.C batería (~$0.30) → PEDIR
OK antes. Editar archivos/PLAYBOOK/handoff = $0.

═══════════════════════════════════════════════════════════════════════════════
## 7. CÓMO VERIFICAR SIN GASTAR (re-ejecutable $0)
═══════════════════════════════════════════════════════════════════════════════
- Integridad índice:        ./venv/bin/python tests/_diag_laboral_perdida.py  (6008 regs, 6 docs)
- Recuperabilidad nuevos:   ./venv/bin/python tests/probe_laboral_append_recuperable.py  (6/6)
- Recall harness:           ANTHROPIC_API_KEY="" ./venv/bin/python tests/harness_slang_recall.py
- Causa-raíz P-LAB-1:       ./venv/bin/python tests/_diag_laboral_coseno.py

═══════════════════════════════════════════════════════════════════════════════
## 8. ESTADO GIT (sin commit — pendiente)
═══════════════════════════════════════════════════════════════════════════════
Rama: master.
Modificados (M):  07-index/LABORAL/{faiss_index.bin,index_info.json,metadata.json} (APPEND) ·
  docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md · search.py+scripts/_bateria_palanca2_fiscal.py+
  tests/reporte_palanca2_fiscal.txt (todo esto ÚLTIMO de _11, SIN commit aún).
Untracked (nuevos de esta sesión):
  scripts/_append_laboral.py · scripts/_probe_laboral_headers.py · scripts/_diag_nom035.py ·
  tests/probe_laboral_append_recuperable.py · tests/_diag_laboral_rank.py ·
  tests/_diag_laboral_perdida.py · tests/_diag_laboral_coseno.py · tests/_recall_baseline_pre_laboral.json ·
  HANDOFF_FISCAL_2026-08-12_{8,9,10,11,12}.md · tests/probe_p1_{fix_poda_fuente,replay_consulta5}.py
Backups del índice LABORAL (rollback disponible): 07-index/LABORAL/*.bak_laboral_20260812_140541
Sugerencia de commit (cuando el usuario dé OK) — junta _11 (P1) + _12 (LABORAL):
  git add search.py docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md scripts/_bateria_palanca2_fiscal.py \
    scripts/_append_laboral.py scripts/_probe_laboral_headers.py scripts/_diag_nom035.py \
    07-index/LABORAL/faiss_index.bin 07-index/LABORAL/metadata.json 07-index/LABORAL/index_info.json \
    tests/probe_laboral_append_recuperable.py tests/_diag_laboral_*.py tests/_recall_baseline_pre_laboral.json \
    tests/probe_p1_fix_poda_fuente.py tests/probe_p1_replay_consulta5.py tests/reporte_palanca2_fiscal.txt \
    HANDOFF_FISCAL_2026-08-12_*.md
  git commit -m "LABORAL: APPEND incremental LFTSE+LISSSTE+NOM-035 (4604->6008 vec, 6 docs, integridad OK) + diag P-LAB-1 recall-slang; P1 poda FUENTE huerfana"
NOTA: los .bak_laboral_* NO se commitean (son backups locales de rollback).

FIN _12. Sesión nueva: leer §0-§4, luego 5.A (fix P2-slang, $0) → 5.B Streamlit (pedir OK) →
5.C batería (pedir OK). El APPEND LABORAL ya está aplicado y verificado; NO re-indexar, NO revertir.
