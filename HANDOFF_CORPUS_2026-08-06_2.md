# HANDOFF_CORPUS_2026-08-06_2 — TAREA A CERRADA · siguen B (juris), C (search), D (UI DOF), E (verif)

Fecha: 6 agosto 2026
Track: CORPUS + UI
Modelo requerido: Sonnet (código + ingesta + verificación — NO requiere Opus)
Handoff anterior: HANDOFF_CORPUS_2026-08-06_1.md (plan original; su TAREA A ya no aplica, ver §0)
Skill de apoyo: `paso-cero-corpus-pipeline` (CARGAR antes de empezar)
Proyecto: ~/code/paso-cero · venv en ./venv · salida en español

═══════════════════════════════════════════════════════════════════════════════
## 0. TAREA A (NOMs COMEX) — YA COMPLETADA Y VERIFICADA ($0). NO REHACER.
═══════════════════════════════════════════════════════════════════════════════

Las 6 NOMs SCFI YA ESTÁN indexadas en el FAISS COMEX. Estado real verificado
(FAISS ntotal == metadata.json regs == chunks_index total, todo consistente):

  07-index/COMEX/  →  19,264 vectores · 128 documentos · IndexFlatIP · dim 384
                      modelo = paraphrase-multilingual-MiniLM-L12-v2

  NOMs indexadas (chunks / chars, con `articulo` POBLADO → sin veto groundedness):
    NOM_004_SCFI_2006:       6 chunks    (prosa_seccion, articulo=NOM004...-sN)
    NOM_015_SCFI_2007:       4 chunks    (prosa_seccion)
    NOM_024_SCFI_2013:       5 chunks    (prosa_seccion)
    NOM_050_SCFI_2004:      95 chunks    (structure_aware, articulo=NOM050SCFI2004-5.2.1 …)
    NOM_051_SCFI_SSA1_2010: 19 chunks    (prosa_seccion, articulo=NOM051SCFISSA1-sN)
    NOM_141_SSA1_SCFI_2012: 132 chunks   (structure_aware, articulo=NOM141SSA1SCFI-5.1.10.2.1 …)

  Verificación retrieval $0 (embeddings locales, sin API): las 4 queries de prueba
  recuperan las NOMs correctas en top-5 con score 0.65–0.75. Recuperables y limpias.

### ⚠️ POR QUÉ EL PLAN DE TAREA A DEL HANDOFF ANTERIOR ERA PELIGROSO (lección aprendida)

NO seguir las instrucciones de TAREA A del handoff _1. Investigación de esta sesión:

1. **`pipeline.py --fase 5` y `--fase 7` hacen REBUILD TOTAL de la rama, NO incremental.**
   - fase_5 (línea ~1469): `for old_chunk in chunks_out.glob("*.json"): old_chunk.unlink()`
     → BORRA todos los chunks y re-chunkea SOLO lo que haya en 03-normalize/…/txt/*_norm.txt.
   - fase_7 (línea ~1776): elimina de metadata.json todos los registros de la MISMA ciudad
     y re-encodea los 19K chunks desde cero ("re-encodear todo para consistencia").
   - fase_2 usa `glob("*.pdf")` NO recursivo → el subdir 01-ocr/input/comex/ se ignora.
   RIESGO: si el input/staging no tiene el corpus COMEX COMPLETO, el rebuild BORRA docs
   que ya funcionan. NO vale la pena arriesgar 122 docs por meter 6 NOMs.

2. **`scripts/_preprocess_noms.py --ciudad COMEX` HABRÍA CONTAMINADO COMEX.**
   Ese script es del build federal-B2B VIAL, no de COMEX:
   - `_chunk_numeral_core._NOM_IDS = ["012","014","015","068","087"]` → NOMs de SCT/vial,
     NO las SCFI (004/024/050/051/141). Para SCFI `detectar_prefijo()` devuelve "" → las
     numerales caerían al chunker v2 → articulo="" → VETO de groundedness (pitfall ZAPOPAN).
   - Inyecta `CHUNKS_CURADOS` de NOM-068 y NOM-012 (tablas de corralón/pesos VIALES) →
     habrían entrado como chunks al índice COMEX. Contaminación cruzada de rama.

3. **La ingesta que SÍ se aplicó** (sesión previa) usó un chunker distinto y correcto:
   `prosa_seccion` para NOMs cortas + `structure_aware` para las numerales, con prefijo
   por NOM en `articulo`. Ese es el resultado bueno que ya está en el FAISS. No tocar.

### Forma correcta de añadir NOMs/docs a una rama existente (para el futuro)
Si hay que meter N docs nuevos a una rama que YA funciona: NO rebuild. Hacer APPEND
incremental: cargar faiss_index.bin, encodear SOLO los chunks nuevos (normalize_embeddings=
True, dim 384), `index.add()`, append a metadata.json, reescribir. IndexFlatIP lo soporta
nativo. Siempre backup `metadata.json.bak_*` + `faiss_index.bin.bak_*` antes (ya existe
metadata.json.bak_fixb_20260803 como referencia del estado 19,003/122 previo a NOMs).

═══════════════════════════════════════════════════════════════════════════════
## 1. LO QUE FALTA (ejecutar en este orden)
═══════════════════════════════════════════════════════════════════════════════

- TAREA B: Ingesta jurisprudencia — 2 índices NUEVOS (COMEX-JURISPRUDENCIA, FISCAL-SAT-JURISPRUDENCIA)
- TAREA C: Integrar jurisprudencia en search.py (gated, ~30 líneas) — PEDIR OK (toca código compartido)
- TAREA D: UI Streamlit — sección DOF con dashboard por área (solo app.py)
- TAREA E: Verificación (probe retrieval $0 → batería Sonnet, PEDIR OK ~$0.50)

Presupuesto restante estimado: ~$0.50 (solo la batería Sonnet de TAREA E; B/C/D son $0,
embeddings locales). Las NOMs (TAREA A) ya no cuestan nada.

═══════════════════════════════════════════════════════════════════════════════
## 2. TAREA B — INGESTA JURISPRUDENCIA (corpus RAW ya descargado, $0)
═══════════════════════════════════════════════════════════════════════════════

Corpus RAW listo (verificar rutas exactas antes de correr):
  corpus/COMEX_JURIS/raw/tesis_scjn_comex.jsonl    194 tesis (SCJN 11a+12a)
  corpus/COMEX_JURIS/raw/tesis_tfja_comex.jsonl    393 tesis (TFJA VIII+IX)
  corpus/FISCAL_JURIS/raw/tesis_scjn_fiscal.jsonl  2,106 tesis (SCJN 10a+11a+12a)
  corpus/FISCAL_JURIS/raw/tesis_tfja_fiscal.jsonl  965 tesis (TFJA VII+VIII+IX)

### ⚠️ DECISIÓN DE DISEÑO PENDIENTE ANTES DE CODEAR (impacta groundedness)
La metadata DEBE marcar `tipo=tesis` para NO contaminar el guardrail de groundedness
(una tesis NO es ley vigente; es criterio interpretativo). Índices JURISPRUDENCIA
SEPARADOS por rama (COMEX-JURISPRUDENCIA, FISCAL-SAT-JURISPRUDENCIA) — decisión ya
tomada en handoff _1 §2/§3. Mantenerla.

### Pasos (patrón del handoff _1 §2, PERO revisar el pitfall de rebuild §0.1 de este doc)
1. Crear `scripts/jsonl_to_pipeline_input.py` — convierte cada tesis JSONL → un .txt con
   encabezado de metadata (TESIS/REGISTRO/ORGANO/EPOCA/SALA/FECHA/MATERIA + RUBRO + TEXTO).
   Código base completo en HANDOFF_CORPUS_2026-08-06_1.md §2.1 (copiar de ahí).
2. Configurar `router/ciudades.py::paths_ciudad()` para las 2 ramas nuevas (handoff _1 §2.3).
   Cada rama nueva = carpeta 07-index/<RAMA>-JURISPRUDENCIA/ propia (aislada de COMEX real).
   VERIFICAR la firma real de paths_ciudad() en el archivo — el handoff _1 §2.3 trae un
   ejemplo con `...` que hay que completar con las claves reales (index_dir, metadata,
   rag_config, catalogo, lexico, mapa, reglas — ver las que devuelve para COMEX).
3. Como es rama NUEVA (índice vacío), aquí SÍ es seguro usar el pipeline completo por fases
   1→3→4→5→7 sobre la ciudad "<RAMA>-JURISPRUDENCIA" (no hay nada que borrar). Las tesis son
   PROSA (rubro+texto), NO numerales → usar `--fase 5` normal (chunker v2), NO _preprocess_noms.
   El script `scripts/_build_juris.sh` del handoff _1 §2.2 sirve, pero antes de correrlo
   confirmar que el input de esa rama apunta a un dir dedicado y VACÍO (no a 01-ocr/input/
   general, que tiene los 128 PDFs COMEX — si apuntara ahí, fase 2 los mezclaría).

### Metadata obligatoria por chunk de tesis
`tipo=tesis`, `organo`, `registro/id_tesis`, `claveTesis/clave`, `epocaAbr`,
`sala/sala_pleno`, `fechaPublicacion`. Sin `tipo=tesis` el guardrail las trata como ley.

### Regla de épocas por área (ya aplicada en el scraping, documentar en playbook):
- COMEX/VIAL: solo épocas recientes (criterios cambian anual, riesgo de derogado).
- FISCAL-SAT/CORPORATIVO: incluir 10a/VII (principios estables CFF/LISR/LIVA).
- LABORAL (futuro): solo post-reforma-2019.

═══════════════════════════════════════════════════════════════════════════════
## 3. TAREA C — search.py GATED (~30 líneas) · PEDIR OK ANTES (código compartido)
═══════════════════════════════════════════════════════════════════════════════

Entry point real: `buscar_con_evaluacion()` en search.py (lo llama app.py).
Justo tras construir el retriever principal, añadir bloque GATED que solo actúa si existe
07-index/<RAMA>-JURISPRUDENCIA/. Código base en handoff _1 §3. Ponderación inicial
PESO_TESIS=0.6 vs PESO_LEY=1.0 (afinar con harness). Gate: ramas vial/CDMX/GUADALAJARA no
tienen el índice → el bloque NUNCA ejecuta para ellas (no rompe lo que funciona).

SYSTEM_PROMPT del generador cuando hay tesis en contexto (handoff _1 §3):
"Cuando el contexto incluya TESIS/JURISPRUDENCIA (tipo=tesis), cítalas como CRITERIO
INTERPRETATIVO (rubro, clave, órgano, época). NO las trates como ley vigente. La ley
(CFF, Ley Aduanera…) es el FUNDAMENTO; la tesis es el CRITERIO."

VERIFICAR la firma real de buscar_con_evaluacion() y los helpers de carga FAISS/BM25
antes de pegar el bloque (el handoff _1 asume `cargar_faiss`/`cargar_bm25`/`_rrf_fusion_multi`
— confirmar nombres reales en search.py).

═══════════════════════════════════════════════════════════════════════════════
## 4. TAREA D — UI DOF (solo app.py, NO tocar el pipeline DOF)
═══════════════════════════════════════════════════════════════════════════════

Requerimiento del dueño: la sección 2a (DOF) debe replicar el UX de 2b (Jurisprudencias):
dashboard con recuadros por área → click → publicaciones DOF de esa materia → por publicación:
[Descargar TXT] + [Resumir en bullets con Haiku ~$0.001].

Fuente de datos: LEER los JSONs que ya genera el pipeline DOF en ~/code/dof-pipeline/
(E1–E3 funcionando, COMEX). NO integrar el pipeline DOF dentro de app.py; solo consumir
sus salidas. Código sugerido (render_dof_dashboard) en handoff _1 §4. No sobre-diseñar.
No romper: sección 1 (consultas por área) y sección 2b (dashboard jurisprudencias) ya gustan.

═══════════════════════════════════════════════════════════════════════════════
## 5. TAREA E — VERIFICACIÓN
═══════════════════════════════════════════════════════════════════════════════

5.1 Probe retrieval mixto $0 (tests/probe_juris_retrieval.py, código en handoff _1 §5.1):
    query mixta debe traer chunks de AMBOS índices (ley + tesis). Verificar tiene_ley &&
    tiene_tesis. $0 (solo embeddings locales).
5.2 Si 5.1 pasa: batería Sonnet 6 queries (3 COMEX, 3 FISCAL) — PEDIR OK (~$0.50). Verificar
    que cita ley como FUNDAMENTO (con artículo) + tesis como CRITERIO (clave+época) + no
    alucina rubros. Registrar en docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md.

═══════════════════════════════════════════════════════════════════════════════
## 6. ARCHIVOS CLAVE
═══════════════════════════════════════════════════════════════════════════════

YA EXISTEN (no recrear):
  pipeline.py                         fases 1-7 (OJO §0.1: fase 5/7 = rebuild por rama)
  router/ciudades.py                  paths_ciudad(rama) → resuelve dirs por rama
  search.py                           buscar_con_evaluacion() = entry point
  app.py                              UI Streamlit (:8501)
  scripts/scrape_scjn_tesis.py        scraper SCJN (idempotente)
  scripts/scrape_tfja_tesis.py        scraper TFJA (idempotente)
  scripts/corpus_dedup.py [RAMA] --manifest   inventario $0 de lo indexado

A CREAR (TAREA B):
  scripts/jsonl_to_pipeline_input.py  convertidor JSONL→TXT (código en handoff _1 §2.1)
  scripts/_build_juris.sh             build por rama juris (código en handoff _1 §2.2)
  tests/probe_juris_retrieval.py      probe retrieval mixto $0 (código en handoff _1 §5.1)

A MODIFICAR (gated, no romper):
  router/ciudades.py   + COMEX-JURISPRUDENCIA + FISCAL-SAT-JURISPRUDENCIA
  search.py            retriever juris gated (~30 líneas) — PEDIR OK
  app.py               sección DOF dashboard por área

NO USAR para COMEX/juris (son del build VIAL federal-B2B):
  scripts/_preprocess_noms.py         NOM_IDS viales + curados SCT (contamina si se corre en COMEX)
  scripts/_chunk_numeral_core.py      _NOM_IDS = 012/014/015/068/087 (SCT, no SCFI)

═══════════════════════════════════════════════════════════════════════════════
## 7. ORDEN DE EJECUCIÓN RECOMENDADO (sesión nueva)
═══════════════════════════════════════════════════════════════════════════════

1. Cargar skill `paso-cero-corpus-pipeline`.
2. Leer §0 de ESTE handoff (TAREA A cerrada) + tener a mano HANDOFF_CORPUS_2026-08-06_1.md
   para los bloques de código (§2.1, §2.2, §3, §4, §5.1).
3. TAREA B: crear convertidor + configurar router (2 ramas) + build COMEX-JURISPRUDENCIA
   y FISCAL-SAT-JURISPRUDENCIA. Confirmar input dir DEDICADO y vacío por rama (no mezclar
   con los 128 PDFs COMEX de 01-ocr/input/).
4. TAREA C: search.py gated — PEDIR OK antes (toca código compartido).
5. TAREA D: UI DOF — solo app.py, consumir JSONs de ~/code/dof-pipeline/.
6. TAREA E: probe $0 → si pasa, batería Sonnet (PEDIR OK).
7. Actualizar INVENTARIO_CORPUS_POR_FAISS.md y docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md.

FIN DEL HANDOFF _2. Al leer esto en sesión nueva: TAREA A NO se toca. Arrancar en TAREA B.
