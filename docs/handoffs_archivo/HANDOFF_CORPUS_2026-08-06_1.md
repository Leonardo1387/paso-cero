# HANDOFF_CORPUS_2026-08-06_1 — Ingesta jurisprudencia + UI DOF/Jurisprudencias

Fecha: 6 agosto 2026
Track: CORPUS + UI (ejecutar en la misma sesion, orden importa)
Modelo requerido: Sonnet (codigo + ingesta + verificacion — NO requiere Opus)
Handoff anterior: HANDOFF_CORPUS_2026-08-05_2.md (scraping completado, ver §0)
Skill de apoyo: `paso-cero-corpus-pipeline` (cargar antes de empezar)

---

## 0. QUE YA ESTA HECHO (NO rehacer)

### Scraping completado — 3,658 tesis descargadas ($0)

| Archivo | Tesis | Fuente | Épocas | Rama |
|---------|-------|--------|--------|------|
| `corpus/COMEX_JURIS/raw/tesis_scjn_comex.jsonl` | 194 | SCJN | 11a+12a | COMEX |
| `corpus/COMEX_JURIS/raw/tesis_tfja_comex.jsonl` | 393 | TFJA | VIII+IX | COMEX |
| `corpus/FISCAL_JURIS/raw/tesis_scjn_fiscal.jsonl` | **2,106** | SCJN | **10a+11a+12a** | FISCAL-SAT |
| `corpus/FISCAL_JURIS/raw/tesis_tfja_fiscal.jsonl` | **965** | TFJA | **VII+VIII+IX** | FISCAL-SAT |

FISCAL-SAT: la 10a Época SCJN aportó +1,582 tesis (de 524 a 2,106) y la VII
TFJA aportó +476 (de 489 a 965). Esto confirma que la decisión fue correcta —
la doctrina fiscal estable del CFF/LISR/LIVA desde 2011 tiene volumen significativo.

**Regla de epocas por area (documentada en los scrapers):**
- COMEX / VIAL: solo epocas recientes (RGCE cambia anual, riesgo de criterio derogado)
- FISCAL-SAT / CORPORATIVO: incluir 10a/VII (principios estables del nucleo)
- LABORAL (futuro): solo post-reforma-2019 (reforma procesal rompe criterios previos)

---

## 1. PLAN DE EJECUCION (esta sesion)

### TAREA A: Ingesta NOMs COMEX al FAISS existente
Las 6 NOMs van al índice COMEX (se suman a los 122 docs ya indexados).
Son estructura NUMERAL (5.2.4.1), no artículos — usar `_preprocess_noms.py`.

```bash
# Copiar NOMs al directorio de input del pipeline COMEX
cp corpus/COMEX/raw_pdfs/NOM_*.pdf 01-ocr/input/
# Fases 1->3->4 (OCR, consolidar, limpiar)
venv/bin/python pipeline.py --fase 1 --ciudad COMEX
venv/bin/python pipeline.py --fase 3 --ciudad COMEX
venv/bin/python pipeline.py --fase 4 --ciudad COMEX
# Fase 5 NUMERAL-AWARE (reemplaza --fase 5 normal para NOMs)
venv/bin/python scripts/_preprocess_noms.py --ciudad COMEX
# Fase 7: embeddings + reindex FAISS (añade NOMs a los 122 docs existentes)
venv/bin/python pipeline.py --fase 7 --ciudad COMEX
```

Verificacion post-ingesta ($0):
```bash
venv/bin/python scripts/corpus_dedup.py COMEX --manifest
# Debe mostrar NOM_0XX como indexado, FALTAN debe bajar de 10 a 4
```

### TAREA B: Ingesta jurisprudencia — 4 indices NUEVOS

Patron igual a `_build_fiscal_sat.sh`. Para cada rama-juris:
1. Convertir JSONL a texto por tesis (un archivo .txt por registro)
2. Correr pipeline fases 1->3->4->5->7 sobre `COMEX-JURISPRUDENCIA`
3. Metadata obligatoria por chunk: `tipo=tesis`, `organo`, `registro/id_tesis`,
   `claveTesis/clave`, `epocaAbr`, `sala/sala_pleno`, `fechaPublicacion`

**Directorio de input esperado por el pipeline:**
`01-ocr/input/` (o el que `router/ciudades.py::paths_ciudad("COMEX-JURISPRUDENCIA")` devuelva)

Ver §2 para el convertidor JSONL->TXT y el script de build.

### TAREA C: Integrar jurisprudencia en search.py (gated)
Ver §3 — ~30 lineas, completamente gated (no rompe vial ni CDMX).

### TAREA D: UI Streamlit — DOF y Jurisprudencias (ver §4)
El dueño del producto tiene requerimientos claros de UX. Ver §4 ANTES de tocar app.py.

### TAREA E: Verificacion funcional ($0 retrieval + Sonnet bateria)
Ver §5 — probe de retrieval mixto + 6 queries de validacion.

---

## 2. CONVERTIDOR JSONL->TXT + SCRIPT DE BUILD JURIS

### 2.1 Crear `scripts/jsonl_to_pipeline_input.py`

```python
"""
Convierte corpus/<RAMA>_JURIS/raw/*.jsonl a archivos .txt individuales
listos para que el pipeline los procese como documentos.
Un archivo por tesis. Nombre: <documento>_<registro>.txt
Metadata inyectada en el encabezado para que el chunker la capture.
"""
import json, re, sys
from pathlib import Path

def jsonl_to_txt(jsonl_path: Path, out_dir: Path, documento: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    with open(jsonl_path, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            # Identificador unico
            reg = d.get("registro") or d.get("id_tesis") or d.get("clave", "")
            clave = d.get("claveTesis") or d.get("clave", "")
            rubro = d.get("rubro", "")
            texto = d.get("texto", "")
            if not rubro and not texto:
                continue
            # Encabezado con metadata (el chunker v2 la lee como "Articulo")
            header = (
                f"TESIS: {clave or reg}\n"
                f"REGISTRO: {reg}\n"
                f"ORGANO: {d.get('instanciaAbr') or d.get('organo','SCJN/TFJA')}\n"
                f"EPOCA: {d.get('epocaAbr') or d.get('epoca','')}\n"
                f"SALA: {d.get('sala') or d.get('sala_pleno','')}\n"
                f"FECHA: {d.get('fechaPublicacion','')}\n"
                f"MATERIA: {d.get('materias') or d.get('materia','')}\n"
                f"\nRUBRO:\n{rubro}\n\nTEXTO:\n{texto}\n"
            )
            safe_reg = re.sub(r"[^\w\-]", "_", str(reg))
            out_path = out_dir / f"{documento}_{safe_reg}.txt"
            out_path.write_text(header, encoding="utf-8")
            count += 1
    print(f"  {jsonl_path.name}: {count} archivos -> {out_dir}")
    return count
```

### 2.2 Script de build completo `scripts/_build_juris.sh`

```bash
#!/bin/bash
# _build_juris.sh — Ingesta completa para indices JURISPRUDENCIA
# Uso: bash scripts/_build_juris.sh COMEX
#      bash scripts/_build_juris.sh FISCAL-SAT
set -e
RAMA=$1
ROOT=$(dirname $(dirname $(realpath $0)))
VENV=$ROOT/venv/bin/python3

# 1. Convertir JSONL a TXT
$VENV scripts/jsonl_to_pipeline_input.py --rama $RAMA

# 2. Fases del pipeline sobre <RAMA>-JURISPRUDENCIA
CIUDAD="${RAMA}-JURISPRUDENCIA"
$VENV pipeline.py --fase 1 --ciudad $CIUDAD
$VENV pipeline.py --fase 3 --ciudad $CIUDAD
$VENV pipeline.py --fase 4 --ciudad $CIUDAD
$VENV pipeline.py --fase 5 --ciudad $CIUDAD   # chunker v2 normal (texto lineal, no numerales)
$VENV pipeline.py --fase 7 --ciudad $CIUDAD   # embeddings locales + FAISS

echo "[$CIUDAD] BUILD DONE"
```

### 2.3 Configurar router/ciudades.py para las nuevas ramas

En `paths_ciudad()` añadir los dos nuevos casos gated:
```python
elif ciudad in ("COMEX-JURISPRUDENCIA", "FISCAL-SAT-JURISPRUDENCIA"):
    # Indices separados; input en subdirectorio dedicado
    base = ROOT / "01-ocr" / "input" / ciudad.lower().replace("-", "_")
    return {"input": base, "index": ROOT / "07-index" / ciudad, ...}
```

---

## 3. INTEGRACION EN search.py (GATED, ~30 lineas)

En `buscar_con_evaluacion()`, justo despues de construir el retriever principal:

```python
# --- JURISPRUDENCIA GATED (solo si existe el indice) ---
_JURIS_SUFFIX = "-JURISPRUDENCIA"
_juris_index = ROOT / "07-index" / f"{rama_activa}{_JURIS_SUFFIX}"
if _juris_index.exists():
    faiss_juris = cargar_faiss(_juris_index)        # mismo patron que el principal
    bm25_juris  = cargar_bm25(_juris_index)
    # Añadir al mismo _rrf_fusion_multi con peso menor (tesis < ley)
    listas_rrf.append((faiss_juris.query(qe, k=25), PESO_TESIS))
    listas_rrf.append((bm25_juris.query(qe, k=25),  PESO_TESIS * 0.8))
# --- FIN JURISPRUDENCIA GATED ---
```

Gate garantia: ramas vial, CDMX, GUADALAJARA no tienen el indice
`07-index/VIAL-JURISPRUDENCIA/` → el bloque nunca ejecuta para ellas.

Ponderaciones iniciales (afinar con harness):
- `PESO_TESIS = 0.6`  (vs PESO_LEY = 1.0 para el retriever principal)

SYSTEM_PROMPT del generador cuando hay tesis en contexto:
```
Cuando el contexto incluya TESIS o JURISPRUDENCIA (marcadas con tipo=tesis),
citalas como CRITERIO INTERPRETATIVO indicando: rubro, clave, organo y epoca.
NO las trates como ley vigente — son criterios que interpretan la norma.
La ley (CFF, Ley Aduanera, etc.) es el FUNDAMENTO; la tesis es el CRITERIO.
```

---

## 4. UI STREAMLIT — REQUERIMIENTOS DEL PRODUCTO

### Estado actual del MVP (NO tocar lo que funciona)
- Seccion 1: Sistema de consultas por area juridica — FUNCIONA, al dueño le gusta
- Seccion 2a: Publicaciones DOF — existe en UI, falta contenido
- Seccion 2b: Jurisprudencias — dashboard con recuadros por area YA existe, le gusta

### Requerimiento nuevo: Seccion 2a (DOF) debe tener el MISMO patron de UX que 2b

La seccion 2a de DOF debe tener:
1. **Dashboard inicial con recuadros por area juridica** (igual que 2b de Jurisprudencias):
   - COMEX | FISCAL-SAT | LABORAL | CORPORATIVO | VIAL | etc.
2. **Al hacer click en un area**: vista de publicaciones recientes del DOF
   para esa materia (las que ya descarga el pipeline DOF existente)
3. **Acciones por publicacion**:
   - Descargar TXT
   - Resumir en bullet points (llama a Haiku, ~$0.001 por resumen)

### Lo que YA existe y no romper
- `dof-pipeline` en `~/code/dof-pipeline/` tiene E1-E3 funcionando (COMEX)
- El pipeline ya clasifica publicaciones por rama
- app.py actual tiene la estructura de secciones

### Implementacion sugerida (minima, no sobredisenar)
```python
# En app.py — seccion DOF
def render_dof_dashboard():
    areas = ["COMEX", "FISCAL-SAT", "LABORAL", "VIAL"]  # expandir segun disponibilidad
    cols = st.columns(len(areas))
    for i, area in enumerate(areas):
        with cols[i]:
            if st.button(area, key=f"dof_{area}"):
                st.session_state["dof_area_activa"] = area

    if area_activa := st.session_state.get("dof_area_activa"):
        publicaciones = cargar_publicaciones_dof(area_activa)  # lee JSONs del pipeline
        for pub in publicaciones:
            with st.expander(pub["titulo"]):
                col1, col2 = st.columns(2)
                col1.download_button("Descargar TXT", pub["texto"], f"{pub['id']}.txt")
                if col2.button("Resumir", key=pub["id"]):
                    resumen = resumir_con_haiku(pub["texto"])
                    st.markdown(resumen)
```

**IMPORTANTE**: No integrar el DOF pipeline en app.py directamente —
leer los JSONs ya generados por el pipeline como fuente de datos.
El pipeline corre en `~/code/dof-pipeline/` separado (no en paso-cero).

---

## 5. VERIFICACION FUNCIONAL ($0 retrieval + Sonnet acotado)

### 5.1 Probe de retrieval mixto ($0)
```python
# tests/probe_juris_retrieval.py
# Verificar que query mixta trae chunks de AMBOS indices (ley + tesis)
from search import buscar_con_evaluacion

queries = [
    ("COMEX", "con base en la Ley Aduanera y jurisprudencia reciente, "
              "¿cuál es el criterio para rectificacion de pedimentos?"),
    ("FISCAL-SAT", "¿qué dice el CFF y la jurisprudencia del SCJN sobre "
                   "caducidad de facultades de comprobacion?"),
]
for rama, q in queries:
    resultado = buscar_con_evaluacion(q, rama=rama)
    tipos = [c.get("tipo") for c in resultado["chunks"]]
    tiene_ley   = any(t != "tesis" for t in tipos)
    tiene_tesis = any(t == "tesis" for t in tipos)
    status = "OK" if (tiene_ley and tiene_tesis) else "FAIL"
    print(f"[{status}] {rama}: ley={tiene_ley}, tesis={tiene_tesis}")
```

### 5.2 Bateria funcional con Sonnet (pedir OK antes — ~$0.50)
6 queries mixtas (3 COMEX, 3 FISCAL), verificar que la respuesta:
- Cita ley como FUNDAMENTO (con articulo)
- Cita tesis como CRITERIO INTERPRETATIVO (con clave y epoca)
- NO alucina rubros
Registrar en `docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md`.

---

## 6. ARCHIVOS CLAVE (referencias rapidas)

```
SCRAPERS (ya existentes, verificados):
  scripts/scrape_scjn_tesis.py       API JSON SCJN (idempotente)
  scripts/scrape_tfja_tesis.py       HTML scraping TFJA (idempotente)

A CREAR en esta sesion:
  scripts/jsonl_to_pipeline_input.py  Convertidor JSONL->TXT para pipeline
  scripts/_build_juris.sh             Build completo por rama juris
  tests/probe_juris_retrieval.py      Probe retrieval mixto ($0)

A MODIFICAR (gated, no romper):
  router/ciudades.py                  Añadir COMEX-JURISPRUDENCIA + FISCAL-SAT-JURISPRUDENCIA
  search.py                           Integrar retriever juris gated (~30 lineas)
  app.py                              Seccion 2a DOF con dashboard por area

CORPUS RAW (listo):
  corpus/COMEX_JURIS/raw/             194 SCJN + 393 TFJA = 587 tesis
  corpus/FISCAL_JURIS/raw/            524 SCJN + 489 TFJA = 1013 tesis
  corpus/COMEX/raw_pdfs/NOM_*.pdf     6 NOMs SCFI listas para ingesta
```

---

## 7. ORDEN DE EJECUCION RECOMENDADO

```
1. Cargar skill paso-cero-corpus-pipeline
2. TAREA A: Ingestar NOMs al FAISS COMEX (fases 1->3->4 + _preprocess_noms + fase 7)
3. TAREA B: Crear jsonl_to_pipeline_input.py + _build_juris.sh
4. TAREA B: Correr build para COMEX-JURISPRUDENCIA y FISCAL-SAT-JURISPRUDENCIA
5. TAREA C: Integrar en search.py (gated) — pedir OK antes (toca codigo compartido)
6. TAREA D: UI DOF dashboard — solo app.py, no tocar pipeline DOF
7. TAREA E: Probe retrieval $0 → si pasa, bateria Sonnet (pedir OK)
8. Actualizar INVENTARIO_CORPUS_POR_FAISS.md y PLAYBOOK_RETRIEVAL_POR_RAMA.md
```

---

## 8. PRESUPUESTO ESTIMADO ESTA SESION

| Tarea | Costo |
|-------|-------|
| Tareas A-D (codigo + ingesta + UI) | $0 (embeddings locales) |
| Tarea E probe retrieval | $0 |
| Bateria funcional Sonnet (~20K tokens) | ~$0.50 |
| **TOTAL** | **~$0.50** |

Nota: La sesion anterior estimó $3-5 por Opus — con Sonnet el codigo de ingesta
es igual de manejable dado que el patron ya existe en `_build_fiscal_sat.sh`
y `_preprocess_noms.py`. No hay razonamiento nuevo que requiera Opus.
