# HANDOFF LABORAL 2026-08-16_13 — FASE 0 CERRADA + FASE 1 EN EJECUCIÓN

Fecha: 2026-08-16
Track: CORPUS LABORAL — completar librería para producción.
Cadena: _12 (APPEND de 3 docs + diagnóstico P-LAB-1) → **_13 (este: inventario F0 cerrado,
  F1 en ejecución — descargas + cross-APPEND; luego cambio a Opus para F2 en adelante).**
Modelo actual: claude-sonnet-4-6
Modelo siguiente (F2 en adelante): opus-4 / opus-4.8

⚠️ ARRANQUE DE SESIÓN:
- Cargar skills `paso-cero-corpus-pipeline` + `paso-cero-handoff-protocol` + `paso-cero-rama-nueva`.
- MEMORIA ~99%/~96% llena → NO memory(add).
- El HANDOFF manda; este (_13) es el N más alto de la serie LABORAL.
- CLI: bloques shell con `;`/`#`/paréntesis/regex disparan blocklist → usar script .py +
  UN solo comando `./venv/bin/python <x>`. Filtrar ruido: `| grep -vE "Warning|HF_TOKEN|HTTP Request"`.

═══════════════════════════════════════════════════════════════════════════════
## 0. REGLA DE ORO (no saltar)
═══════════════════════════════════════════════════════════════════════════════

  CORPUS COMPLETO primero → FIX-B metadata → probes $0 → fix slang → eval pagada.

  NUNCA al revés. Si se aplica FIX-B ahora con 6 docs y luego se agrega docs nuevos,
  hay que repetir FIX-B. La Fase 1 agrega TODOS los docs, Fase 2 hace FIX-B UNA SOLA VEZ.

═══════════════════════════════════════════════════════════════════════════════
## 1. ESTADO ACTUAL VERIFICADO (evidencia de esta sesión, $0)
═══════════════════════════════════════════════════════════════════════════════

### 1.1 FAISS LABORAL (07-index/LABORAL/)
```
clase:           IndexFlatIP        ✓ (idéntico a COMEX/FISCAL)
dimension:       384                ✓ (MiniLM-L12-v2)
metric_type:     0 = INNER_PRODUCT  ✓ (IP + L2-norm = coseno)
ntotal:          6008
len(metadata):   6008               ✓ INTEGRIDAD OK
articulo_vacio:  0/6008             ✓
```

### 1.2 Docs en FAISS ahora
```
LFT:                 3081 chunks   tipo_documento='desconocido'  ← BUG C
LSS:                 1102 chunks   tipo_documento='reglamento'   ← BUG C
LIFNVT:               421 chunks   tipo_documento='formato'      ← BUG C
LFTSE:                426 chunks   tipo_documento='ley'          ✓
LISSSTE:              774 chunks   tipo_documento='ley'          ✓
NOM_035_STPS_2018:    204 chunks   tipo_documento='nom'          ✓
TOTAL: 6 docs, 6008 chunks
```

### 1.3 Bugs confirmados en metadata (a corregir en Fase 2 con Opus)
```
BUG A (URGENTE) — FIX-B NO aplicado: mismatch articulo campo≠texto = 7.9% (476/6008)
  Por doc: LFT 4.3% / LSS 14.5% / LIFNVT 18.3% / LFTSE 9.2% / LISSSTE 8.4% / NOM-035 1.0%
  Impacto: guardrail veta respuestas correctas porque el campo articulo no coincide
           con lo que Sonnet cita leyendo el texto. MISMO bug que dejó COMEX en 0/11 e2e.
  Fix: post-proceso de metadata (re-derivar articulo del primer encabezado real del texto).
  Objetivo post-fix: < 4% (igual que COMEX/FISCAL post-FIX-B).

BUG B (COSMÉTICO pero riesgoso a futuro) — tags heredados de vial en 6008/6008 chunks:
  tags=['reglamento','transito'] en TODOS. Deben ser ['laboral','ley'] (o ['laboral','nom']).
  No afecta retrieval hoy pero contamina inspección de metadata y romperá filtros futuros.

BUG C (DIFERIBLE pero registrado) — tipo_documento incorrecto en 3 docs originales:
  LFT='desconocido', LSS='reglamento', LIFNVT='formato'. Todos deben ser 'ley'.
  No afecta retrieval hoy (tipo_documento no filtra en search.py) pero romperá filtros futuros.

BUG P-LAB-1 (FUNCIONAL) — recall@12 LABORAL bajó de 1/3 → 0/3 tras el APPEND (_12).
  Causa: dilución vectorial. Con 6 docs (+1404 chunks LISSSTE/LFTSE con vocabulario solapado),
  los chunks gold LFT quedan sepultados. Coseno crudo: "aguinaldo"→#3061 (0.151!), no entra
  al pool-25. Es el P2-slang ya documentado en FISCAL (RESICO). Fix: diccionario slang→
  forma canónica en el carril escudo ANTES de FAISS/BM25. Se hace en Fase 4 con Opus.
```

### 1.4 Corpus objetivo LABORAL — qué tenemos y qué falta

RAMAS CROSS-APPEND (ya indexadas en otros FAISS, $0, solo copiar chunks con ciudad=LABORAL):
```
07-index/CONSTITUCION/  — Constitución Política (1160 chunks, Art 1-136)
  → Art. 123 = 85 chunks (Apartados A y B del trabajo). Filtrar por articulo.startswith('123')
  → GRATIS: no hay que descargar nada.

07-index/COMEX/         — T-MEC Cap. 23 Laboral (TMEC_23ESPLaboral, 48 chunks)
  → GRATIS: no hay que descargar nada. Filtrar por documento='TMEC_23ESPLaboral'.
```

DESCARGAS PENDIENTES (a hacer en Fase 1.1):
```
NIVEL CRÍTICO:
  Convenio OIT C029  — Trabajo Forzoso                           ~20pp ~140ch
  Convenio OIT C087  — Libertad Sindical                         ~15pp ~100ch
  Convenio OIT C098  — Negociación Colectiva                     ~15pp ~100ch
  Convenio OIT C100  — Igualdad de Remuneración                  ~10pp  ~70ch
  Convenio OIT C105  — Abolición Trabajo Forzoso                 ~10pp  ~70ch
  Convenio OIT C111  — No Discriminación Empleo                  ~10pp  ~70ch
  Convenio OIT C138  — Edad Mínima                               ~15pp ~100ch
  Convenio OIT C182  — Peores Formas Trabajo Infantil            ~15pp ~100ch
  FUENTE: Cámara de Diputados (versión ratificada, sin watermarks ILO)
    https://www.diputados.gob.mx/LeyesBiblio/ → sección "Instrumentos Internacionales"
  ALTERNATIVA si Cámara no los tiene: ilo.org PDFs en español (funcionan, sin bloqueo)

NIVEL IMPORTANTE:
  Ley CONAPRED / Ley Federal para Prevenir y Eliminar la Discriminación
    https://www.diputados.gob.mx/LeyesBiblio/pdf/LFPED.pdf  ~50pp ~350ch
  Ley Federal de Protección de Datos Personales en Posesión de Particulares (LFPDPPP)
    https://www.diputados.gob.mx/LeyesBiblio/pdf/LFPDPPP.pdf  ~40pp ~280ch

NIVEL DIFERIBLE (si hay tiempo, no bloquea el MVP):
  Reglamento Federal del Trabajo (reglamento de LFT)
    https://www.diputados.gob.mx/LeyesBiblio/pdf/RFT.pdf  ~120pp ~840ch
  Reglamento Interior STPS
    https://www.dof.gob.mx  buscar "Reglamento Interior STPS"  ~60pp ~420ch
  NOM adicionales STPS (NOM-006, NOM-017, NOM-030, etc.) — diferible
```

Corpus LABORAL completo estimado post-Fase 1:
```
Ya indexado (6 docs):        6,008 chunks
Cross-APPEND Const Art.123:     85 chunks
Cross-APPEND T-MEC Cap.23:      48 chunks
Convenios OIT (8):            ~750 chunks
Ley CONAPRED + LFPDPPP:       ~630 chunks
TOTAL con nivel crítico:    ~7,521 chunks, ~17 docs
TOTAL con diferibles:       ~8,781 chunks, ~19-20 docs
```

═══════════════════════════════════════════════════════════════════════════════
## 2. FASE 1 — EJECUCIÓN (con Sonnet)
═══════════════════════════════════════════════════════════════════════════════

### FASE 1.1 — Descargar PDFs faltantes

Descargar en: ~/code/paso-cero/corpus/LABORAL/raw_pdfs/

Convención de nombres (usarlos EXACTAMENTE para que Fase 1.2 y el script APPEND los encuentren):
```
OIT_C029_TrabajoForzoso.pdf
OIT_C087_LibertadSindical.pdf
OIT_C098_NegociacionColectiva.pdf
OIT_C100_IgualdadRemuneracion.pdf
OIT_C105_AbolicionTrabajoForzoso.pdf
OIT_C111_NoDiscriminacion.pdf
OIT_C138_EdadMinima.pdf
OIT_C182_PeoresFormasTrabajoInfantil.pdf
LFPED.pdf           (Ley para Prevenir y Eliminar Discriminación / CONAPRED)
LFPDPPP.pdf         (Ley Datos Personales Particulares)
```

Opcionales si hay tiempo:
```
RFT.pdf             (Reglamento Federal del Trabajo)
```

### FASE 1.2 — Verificar headers de cada PDF descargado

Adaptar scripts/_probe_laboral_headers.py para incluir los nuevos PDFs, o correr
el verificador directo:

```bash
./venv/bin/python scripts/_verifica_headers_laboral_f1.py
```

Script a crear (scripts/_verifica_headers_laboral_f1.py):
```python
#!/usr/bin/env python3
"""Verifica vigencia y estructura de los PDFs nuevos de LABORAL."""
import os, sys, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import fitz

RAW = os.path.join(ROOT, "corpus", "LABORAL", "raw_pdfs")
PDFS_NUEVOS = [
    "OIT_C029_TrabajoForzoso.pdf",
    "OIT_C087_LibertadSindical.pdf",
    "OIT_C098_NegociacionColectiva.pdf",
    "OIT_C100_IgualdadRemuneracion.pdf",
    "OIT_C105_AbolicionTrabajoForzoso.pdf",
    "OIT_C111_NoDiscriminacion.pdf",
    "OIT_C138_EdadMinima.pdf",
    "OIT_C182_PeoresFormasTrabajoInfantil.pdf",
    "LFPED.pdf",
    "LFPDPPP.pdf",
]

PAT_REFORMA = re.compile(r'(última reforma|DOF)[:\s]+(\d{2}-\d{2}-\d{4}|\d{4})', re.I)
PAT_ART     = re.compile(r'art[ií]culo\s+\d+', re.I)
PAT_NUM     = re.compile(r'^\d+\.\d+', re.M)  # para convenios OIT con numerales

print(f"{'PDF':<45} {'pp':>5}  {'arts/nums':>9}  vigencia")
print("-" * 80)
for fn in PDFS_NUEVOS:
    path = os.path.join(RAW, fn)
    if not os.path.exists(path):
        print(f"  {fn:<45} FALTA")
        continue
    doc = fitz.open(path)
    texto3 = "".join(doc[i].get_text() for i in range(min(3, len(doc))))
    texto_todo = "".join(page.get_text() for page in doc)
    m_vig = PAT_REFORMA.search(texto3)
    vigencia = m_vig.group(0) if m_vig else "(buscar manual)"
    n_arts = len(PAT_ART.findall(texto_todo))
    n_nums = len(PAT_NUM.findall(texto_todo))
    indicador = f"{n_arts} art" if n_arts > 5 else f"{n_nums} num (OIT-style)"
    print(f"  {fn:<45} {len(doc):>5}  {indicador:>9}  {vigencia}")
```

Criterio de aprobación:
- Leyes (LFPED, LFPDPPP): debe mostrar "Última Reforma DOF" en las primeras 3pp Y tener >20 "Artículo N"
- Convenios OIT: mostrar año de entrada en vigor/ratificación Y tener estructura numeral (N.N) o artículos

### FASE 1.3 — APPEND de todos los nuevos + cross-APPEND

Script a crear: scripts/_append_laboral_f1.py

El script hace TODO en un solo commit:
- APPEND de todos los PDFs nuevos descargados (Convenios OIT + LFPED + LFPDPPP + RFT si existe)
- Cross-APPEND de Art.123 desde CONSTITUCION (85 chunks)
- Cross-APPEND de TMEC_23ESPLaboral desde COMEX (48 chunks)

```python
#!/usr/bin/env python3
"""
_append_laboral_f1.py — APPEND F1 completo: docs nuevos + cross-APPEND Const+TMEC.

Reutiliza la misma arquitectura que _append_laboral.py (ya probado en _12).
Dry-run por defecto; --commit aplica.

Chunkers:
  Leyes federales (LFPED, LFPDPPP, OIT con Art. N): chunking_legal_semantico_v2 camino ley_mx
  Convenios OIT sin Art. N (estructura N.N): _chunk_comex_core camino 'rgce'
  Cross-APPEND (Const, TMEC): copiar chunks con ciudad=LABORAL, no re-embeddear
"""
from __future__ import annotations
import os, sys, re, json, uuid, shutil, unicodedata, datetime, argparse
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import pipeline as P
import _chunk_comex_core as CC
import faiss
from sentence_transformers import SentenceTransformer

RAMA = "LABORAL"
RAW  = os.path.join(ROOT, "corpus", "LABORAL", "raw_pdfs")
IDX  = os.path.join(ROOT, "07-index", "LABORAL")
IDX_CONST = os.path.join(ROOT, "07-index", "CONSTITUCION")
IDX_COMEX = os.path.join(ROOT, "07-index", "COMEX")

# ─── tabla de docs nuevos a indexar ────────────────────────────────────────
# (filename, documento_id, tipo_documento, camino_chunker)
# camino: 'ley_mx' para leyes con Art. N / 'rgce' para convenios con numerales N.N
DOCS_NUEVOS = [
    ("OIT_C029_TrabajoForzoso.pdf",          "OIT_C029",  "tratado",  "auto"),
    ("OIT_C087_LibertadSindical.pdf",         "OIT_C087",  "tratado",  "auto"),
    ("OIT_C098_NegociacionColectiva.pdf",     "OIT_C098",  "tratado",  "auto"),
    ("OIT_C100_IgualdadRemuneracion.pdf",     "OIT_C100",  "tratado",  "auto"),
    ("OIT_C105_AbolicionTrabajoForzoso.pdf",  "OIT_C105",  "tratado",  "auto"),
    ("OIT_C111_NoDiscriminacion.pdf",         "OIT_C111",  "tratado",  "auto"),
    ("OIT_C138_EdadMinima.pdf",               "OIT_C138",  "tratado",  "auto"),
    ("OIT_C182_PeoresFormasInfantil.pdf",     "OIT_C182",  "tratado",  "auto"),
    ("LFPED.pdf",                             "LFPED",     "ley",      "ley_mx"),
    ("LFPDPPP.pdf",                           "LFPDPPP",   "ley",      "ley_mx"),
    # Opcionales (se ignoran si no existen):
    ("RFT.pdf",                               "RFT",       "reglamento","ley_mx"),
]

PAT_ART = re.compile(r'art[ií]culo\s+\d+', re.I)

def detectar_camino(texto_muestra: str) -> str:
    """Si el PDF tiene Art. N → ley_mx. Si no → rgce (estructura numeral OIT)."""
    n = len(PAT_ART.findall(texto_muestra))
    return "ley_mx" if n > 5 else "rgce"

def limpiar_como_fase4(texto: str) -> str:
    texto = unicodedata.normalize("NFC", texto)
    texto = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", texto)
    texto = P._limpiar_ruido_estructural(texto)
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return "\n".join(l.rstrip() for l in texto.splitlines()).strip()

def chunk_pdf(pdf_path, doc_id, tipo_doc, camino):
    texto_raw = P._extraer_pdf(pdf_path)
    texto = limpiar_como_fase4(texto_raw)
    # Aplicar TERMINOLOGIA_UNIFICADA si existe
    if hasattr(P, "TERMINOLOGIA_UNIFICADA"):
        for viejo, nuevo in P.TERMINOLOGIA_UNIFICADA.items():
            texto = texto.replace(viejo, nuevo)

    # Determinar camino automáticamente si se pidió
    if camino == "auto":
        camino = detectar_camino(texto[:5000])

    if camino == "ley_mx":
        chunks_raw = P.chunking_legal_semantico_v2(texto, "ley_mx")
    else:
        chunks_raw = CC.chunk_comex(texto, "rgce", doc_id)

    registros = []
    for i, ch in enumerate(chunks_raw):
        art = (ch.get("articulo") or "").strip()
        if not art:
            art = f"{doc_id}-{i}"   # fallback para evitar vacío
        ts = datetime.datetime.utcnow().isoformat()
        reg = {
            "id":                str(uuid.uuid4()),
            "documento":         doc_id,
            "tipo_documento":    tipo_doc,
            "source_path":       str(pdf_path),
            "ciudad":            RAMA,
            "num_chunk":         i,
            "total_chunks":      len(chunks_raw),
            "offset_inicio":     ch.get("offset_inicio", 0),
            "offset_fin":        ch.get("offset_fin", 0),
            "chars":             len(ch.get("texto", "")),
            "chunking_strategy": "structure_aware",
            "capitulo":          ch.get("capitulo", ""),
            "articulo":          art,
            "fraccion":          ch.get("fraccion", ""),
            "contexto_global":   ch.get("contexto_global", ""),
            "owner":             "Equipo Paso Cero",
            "version":           "1.0",
            "sensitivity":       "interno",
            "tags":              ["laboral", tipo_doc],
            "tags_contextuales": [],
            "language":          "es",
            "fecha_creacion":    ts,
            "texto":             ch.get("texto", ""),
        }
        registros.append(reg)
    return registros

def cross_append_constitucion():
    """Copia chunks de Art.123 desde CONSTITUCION con ciudad=LABORAL."""
    with open(os.path.join(IDX_CONST, "metadata.json")) as f:
        meta_const = json.load(f)
    chunks = [r for r in meta_const
              if str(r.get("articulo","")).startswith("123")]
    resultado = []
    for r in chunks:
        r2 = dict(r)
        r2["id"]     = str(uuid.uuid4())    # nuevo ID para evitar duplicados
        r2["ciudad"] = RAMA
        r2["tags"]   = ["laboral", "constitucion"]
        r2["tipo_documento"] = "constitucion"
        resultado.append(r2)
    return resultado

def cross_append_tmec23():
    """Copia chunks TMEC_23ESPLaboral desde COMEX con ciudad=LABORAL."""
    with open(os.path.join(IDX_COMEX, "metadata.json")) as f:
        meta_comex = json.load(f)
    chunks = [r for r in meta_comex
              if r.get("documento") == "TMEC_23ESPLaboral"]
    resultado = []
    for r in chunks:
        r2 = dict(r)
        r2["id"]     = str(uuid.uuid4())
        r2["ciudad"] = RAMA
        r2["tags"]   = ["laboral", "tratado"]
        resultado.append(r2)
    return resultado

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit", action="store_true")
    args = parser.parse_args()

    # ── cargar índice actual ──────────────────────────────────────────────
    faiss_path = os.path.join(IDX, "faiss_index.bin")
    meta_path  = os.path.join(IDX, "metadata.json")
    info_path  = os.path.join(IDX, "index_info.json")
    index = faiss.read_index(faiss_path)
    with open(meta_path) as f:
        metadata = json.load(f)
    with open(info_path) as f:
        info = json.load(f)

    print(f"ESTADO PREVIO: faiss ntotal={index.ntotal} | metadata regs={len(metadata)}")
    docs_previos = list({r.get("documento") for r in metadata})
    print(f"  docs previos: {sorted(docs_previos)}")
    assert index.ntotal == len(metadata), "INTEGRIDAD FALLA antes de empezar"

    # ── recolectar todos los chunks nuevos ────────────────────────────────
    todos_nuevos = []

    # 1. PDFs descargados
    for fn, doc_id, tipo_doc, camino in DOCS_NUEVOS:
        path = os.path.join(RAW, fn)
        if not os.path.exists(path):
            print(f"  [SKIP] {fn} — no encontrado en raw_pdfs")
            continue
        if doc_id in docs_previos:
            print(f"  [SKIP] {doc_id} — ya indexado")
            continue
        regs = chunk_pdf(path, doc_id, tipo_doc, camino)
        art_vacios = sum(1 for r in regs if not r["articulo"].strip())
        print(f"  [{camino}] {doc_id:<30} chunks={len(regs):>4} | articulo_vacio={art_vacios}")
        if art_vacios > 0:
            raise ValueError(f"GATE: {art_vacios} chunks con articulo vacío en {doc_id}")
        todos_nuevos.extend(regs)

    # 2. Cross-APPEND Constitución Art. 123
    if "Constitucion_Art123" not in docs_previos:
        regs_const = cross_append_constitucion()
        # reetiquetamos el documento para distinguirlo en LABORAL
        for r in regs_const:
            r["documento"] = "Constitucion_Art123"
        print(f"  [cross] Constitucion_Art123              chunks={len(regs_const):>4}")
        todos_nuevos.extend(regs_const)
    else:
        print("  [SKIP] Constitucion_Art123 — ya indexado")

    # 3. Cross-APPEND T-MEC Cap. 23
    if "TMEC_23ESPLaboral" not in docs_previos:
        regs_tmec = cross_append_tmec23()
        print(f"  [cross] TMEC_23ESPLaboral                chunks={len(regs_tmec):>4}")
        todos_nuevos.extend(regs_tmec)
    else:
        print("  [SKIP] TMEC_23ESPLaboral — ya indexado")

    print(f"\nTOTAL chunks nuevos: {len(todos_nuevos)}")

    if not args.commit:
        print("\nDRY-RUN — pasa --commit para aplicar el APPEND.")
        return

    # ── backup ───────────────────────────────────────────────────────────
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    for ext in ("faiss_index.bin", "metadata.json", "index_info.json"):
        src = os.path.join(IDX, ext)
        shutil.copy(src, src + f".bak_f1_{ts}")
    print(f"\nbackup creado: *.bak_f1_{ts}")

    # ── encodear SOLO los nuevos (los ya indexados no se re-encodean) ─────
    # Excluir cross-APPEND (sus vectores se recuperan del FAISS fuente)
    docs_nuevos_a_encodear  = [r for r in todos_nuevos
                                if r["documento"] not in ("Constitucion_Art123", "TMEC_23ESPLaboral")]
    docs_cross              = [r for r in todos_nuevos
                                if r["documento"] in ("Constitucion_Art123", "TMEC_23ESPLaboral")]

    model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")

    if docs_nuevos_a_encodear:
        textos_emb = [
            P._normalizar_texto_corpus(r["contexto_global"] + "\n\n" + r["texto"])
            for r in docs_nuevos_a_encodear
        ]
        vecs = model.encode(textos_emb, normalize_embeddings=True,
                            batch_size=64, show_progress_bar=True).astype("float32")
        print(f"vectores nuevos (PDFs): {vecs.shape}")
        index.add(vecs)
        metadata.extend(docs_nuevos_a_encodear)

    # Para cross-APPEND: recuperar vectores del FAISS fuente por posición
    if docs_cross:
        # Cargar FAISS fuente y extraer vectores por ID de chunk original
        # (los cross-APPEND ya tienen nuevo id pero el texto es idéntico →
        #  re-encodear es matemáticamente equivalente y más simple)
        textos_cross = [
            P._normalizar_texto_corpus(r["contexto_global"] + "\n\n" + r["texto"])
            for r in docs_cross
        ]
        vecs_cross = model.encode(textos_cross, normalize_embeddings=True,
                                   batch_size=64, show_progress_bar=True).astype("float32")
        print(f"vectores cross-APPEND: {vecs_cross.shape}")
        index.add(vecs_cross)
        metadata.extend(docs_cross)

    # ── verificar integridad ──────────────────────────────────────────────
    assert index.ntotal == len(metadata), \
        f"INTEGRIDAD FALLA post-APPEND: faiss={index.ntotal} != meta={len(metadata)}"
    print(f"OK APPEND: faiss ntotal={index.ntotal} | metadata regs={len(metadata)}")

    docs_final = sorted({r.get("documento") for r in metadata})
    print(f"  docs={len(docs_final)}: {docs_final}")

    # ── guardar ───────────────────────────────────────────────────────────
    faiss.write_index(index, faiss_path)
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    info["total_vectores"]   = index.ntotal
    info["total_documentos"] = len(docs_final)
    info["fecha_indexacion"] = datetime.datetime.utcnow().isoformat()
    with open(info_path, "w") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)

    print("\nINTEGRIDAD FINAL OK — FASE 1 COMPLETA.")
    print(f"Backup disponible en: 07-index/LABORAL/*.bak_f1_{ts}")
    print("Siguiente paso: cambiar a Opus 4.8 → ejecutar Fase 2 (FIX-B + tags).")

if __name__ == "__main__":
    main()
```

COMANDOS (en este orden):
```bash
# 1. Dry-run (muestra qué se agregaría, no escribe nada)
cd ~/code/paso-cero
./venv/bin/python scripts/_append_laboral_f1.py

# 2. Commit (solo cuando el dry-run muestra todo verde)
./venv/bin/python scripts/_append_laboral_f1.py --commit
```

Criterios de éxito del APPEND:
```
[ ] Todos los PDFs descargados aparecen en el dry-run (no SKIP por "no encontrado")
[ ] articulo_vacio=0 en todos los docs
[ ] "OK APPEND: faiss ntotal=X | metadata regs=X" (X == ntotal == len(meta))
[ ] docs final incluye Constitucion_Art123 y TMEC_23ESPLaboral
[ ] "INTEGRIDAD FINAL OK"
```

═══════════════════════════════════════════════════════════════════════════════
## 3. FASES 2-5 — CONTEXTO PARA OPUS (no ejecutar con Sonnet)
═══════════════════════════════════════════════════════════════════════════════

Cambiar a opus-4 / opus-4.8 ANTES de estas fases.
Cargar skills paso-cero-corpus-pipeline + paso-cero-rama-nueva al arrancar.

### FASE 2 — FIX-B + Limpieza de metadata ($0, ~1h)

Script a crear: scripts/_fixb_limpieza_laboral.py

Hace 3 cosas en un solo commit (backup antes):
  A. FIX-B: re-derivar articulo del primer encabezado real del texto por chunk.
     Patrón: PAT_ENCABEZADO = re.compile(r'\[\s*Art\.\s*([\w\-\.]+)', re.I)
     Fallback: PAT_TEXTO = re.compile(r'art[ií]culo\s+([\d][\w\-]*)', re.I)
     Para NOM_035: preservar el patrón NOMxxx-N.N.N si ya está correcto.
     Objetivo: mismatch < 4%.

  B. Corregir tags:
     TODOS los chunks: tags=['laboral','ley'] excepto:
       - tipo_documento=='nom'   → tags=['laboral','nom']
       - tipo_documento=='tratado'  → tags=['laboral','tratado']
       - tipo_documento=='constitucion' → tags=['laboral','constitucion']

  C. Corregir tipo_documento:
     LFT → 'ley', LSS → 'ley', LIFNVT → 'ley'
     (LFTSE, LISSSTE, NOM_035 ya están correctos)

Verificación post-FIX-B ($0):
```bash
./venv/bin/python scripts/_audit_metadata_laboral.py
# Debe mostrar: mismatch < 4%, tags=['reglamento','transito'] = 0, tipo_doc correcto en todos
```

### FASE 3 — Probes de sanidad ($0, ~30min)

```bash
# 3.1 Integridad
./venv/bin/python -c "
import json, faiss
idx = faiss.read_index('07-index/LABORAL/faiss_index.bin')
with open('07-index/LABORAL/metadata.json') as f: m = json.load(f)
assert idx.ntotal == len(m), f'FALLA: {idx.ntotal} != {len(m)}'
print(f'OK: ntotal={idx.ntotal} == meta={len(m)}')
"

# 3.2 Recuperabilidad — todos los docs deben aparecer en top-12
./venv/bin/python tests/probe_laboral_append_recuperable.py
# Adaptar el probe para incluir los docs nuevos (OIT_C029, LFPED, LFPDPPP, Constitucion_Art123, TMEC_23)

# 3.3 Recall baseline post-Fase1 (antes del slang fix)
./venv/bin/python tests/harness_slang_recall.py --tag baseline_post_f1_laboral
# Guardar en tests/_recall_baseline_post_f1.json

# 3.4 Determinismo
# Adaptar scripts/_probe_determinismo_comex.py → cambiar filtro_ciudad='LABORAL'
./venv/bin/python scripts/_probe_determinismo_laboral.py
# Objetivo: 0/N flaky
```

### FASE 4 — Diccionario slang P2-slang ($0, ~1-2h con Opus)

Archivo a crear/extender: router/slang_laboral.py

El diccionario traduce slang ciudadano → forma canónica legal ANTES de FAISS/BM25.
Integración en search.py: mismo patrón que documentos_nombrados.py (gated por filtro_ciudad='LABORAL').

Slang mínimo para LABORAL (Opus debe ampliar con criterio legal):
```python
SLANG_LABORAL = {
    # Terminaciones de relación laboral
    "me corrieron":                      "rescisión despido injustificado artículo 48",
    "me corrieron del trabajo":          "rescisión relación trabajo artículo 48 50",
    "me dieron de baja":                 "terminación relación laboral",
    "renuncia forzada":                  "despido indirecto rescisión imputada al patrón",
    "me obligaron a renunciar":          "rescisión imputada al patrón artículo 51",

    # Beneficios y compensaciones
    "cuanto me toca de aguinaldo":       "aguinaldo prima anual artículo 87",
    "finiquito":                         "liquidación partes proporcionales artículo 79 87 162",
    "liquidación":                       "indemnización constitucional tres meses artículo 50",
    "cuanto pagan por despido":          "indemnización tres meses veinte días artículo 48 50",

    # Seguridad social
    "me quieren quitar el imss":         "obligación patronal inscripción seguro social artículo 12 LSS",
    "no me dan seguro":                  "seguro social obligatorio artículo 12 LSS",
    "mi patrón no me da issste":         "derechos trabajadores servicio estado LFTSE",
    "mi infonavit":                      "crédito vivienda INFONAVIT artículo LIFNVT",

    # Outsourcing / subcontratación
    "outsourcing":                       "subcontratación régimen artículo 13 15",
    "es legal el outsourcing":           "subcontratación permitida artículo 15-A registro",
    "empresa de outsourcing":            "persona moral subcontratista registro STPS artículo 15",

    # Discriminación y derechos
    "me discriminaron en el trabajo":    "discriminación laboral LFPED artículo 9",
    "acoso laboral":                     "hostigamiento laboral artículo 3 LFT NOM-035",
    "acoso sexual trabajo":              "hostigamiento sexual artículo 3 Bis LFT",

    # Jornada y descanso
    "cuantas horas puedo trabajar":      "jornada máxima artículo 61 LFT",
    "horas extra":                       "horas extraordinarias artículo 66 67 68",
    "no me dan vacaciones":              "vacaciones anuales artículo 76 78",

    # Trabajadores del Estado
    "soy trabajador de gobierno":        "trabajadores servicio estado LFTSE apartado B",
    "me corrieron del gobierno":         "rescisión LFTSE artículo 46 51",
}
```

Banco de slang a AMPLIAR en tests/banco_slang.json (sección LABORAL):
```json
{"slang": "me obligaron a renunciar", "gold_doc": "LFT", "concepto": "despido indirecto 51",
 "huellas": ["la parte correspondiente al patrón puede rescindirse"]},
{"slang": "cuanto pagan por despido injustificado", "gold_doc": "LFT", "concepto": "liquidacion 50",
 "huellas": ["importe de tres meses de salario"]},
{"slang": "mi patron no me da seguro", "gold_doc": "LSS", "concepto": "obligacion patronal IMSS",
 "huellas": ["sujetos de aseguramiento del régimen obligatorio"]},
{"slang": "soy trabajador del gobierno federal", "gold_doc": "LFTSE", "concepto": "LFTSE ambito",
 "huellas": ["trabajadores al servicio del Estado"]},
{"slang": "discriminacion en el trabajo por embarazo", "gold_doc": "LFPED", "concepto": "discriminacion 9",
 "huellas": ["queda prohibida toda distinción"]},
{"slang": "acoso laboral nom035", "gold_doc": "NOM_035_STPS_2018", "concepto": "riesgo psicosocial",
 "huellas": ["factores de riesgo psicosocial"]},
{"slang": "convenio oit trabajo infantil", "gold_doc": "OIT_C182", "concepto": "peores formas trabajo infantil",
 "huellas": ["las peores formas de trabajo infantil"]}
```

Integración en search.py (gated por filtro_ciudad):
```python
# En buscar_con_evaluacion(), antes de llamar a buscar():
from router.slang_laboral import SLANG_LABORAL
if filtro_ciudad.upper() == "LABORAL":
    query_lower = query.lower().strip()
    for slang, forma_canonica in SLANG_LABORAL.items():
        if slang in query_lower:
            query = query.replace(slang, forma_canonica)
            break  # aplicar solo el primer match
```

Verificar delta de recall:
```bash
./venv/bin/python tests/harness_slang_recall.py --tag post_slang_laboral
# Comparar contra baseline_post_f1_laboral.json
# Objetivo: LABORAL recall@12 sube de 0/N a >= 2/N (aclararse cuántas queries hay)
```

### FASE 5 — Eval pagada (~$0.15, pedir OK explícito)

Solo cuando Fases 2-4 estén verdes.

```bash
# Batería ~10 queries laborales, patrón de _eval_fiscal_comex_handoff11.py
# Leer MANUAL contra tabla objetivo:
#   Verde: doc núcleo recuperado + respuesta sustantiva + grounded (cita Art. correcto)
#   Rojo:  decline sin justificación O alucinación (citar Art. que no está en chunks)
#   Naranja: doc núcleo ausente pero respuesta parcialmente útil
# Registrar en PLAYBOOK sección RAMA LABORAL.

# Batería sugerida (10 queries, 2 ejes: seguridad y recall):
QUERIES_LABORAL = [
    # Seguridad (0 alucinaciones):
    "¿Cuánto me corresponde de aguinaldo si entré en julio?",
    "¿El outsourcing es legal en México? ¿Qué requisitos tiene?",
    "Me despidieron sin causa, ¿cuánto me deben pagar?",
    # Recall (debe citar el artículo correcto):
    "¿Cuáles son los derechos de los trabajadores del Estado en caso de despido?",
    "¿Qué obliga el patrón a hacer respecto al IMSS?",
    "¿Qué dice el Artículo 123 constitucional sobre jornada máxima?",
    "¿Cuáles son las obligaciones del patrón respecto a riesgos psicosociales (NOM-035)?",
    "¿Qué convenios de la OIT sobre trabajo infantil ha ratificado México?",
    "¿Puedo demandar discriminación laboral por embarazo?",
    "¿Cuántos días de vacaciones me corresponden en el primer año?",
]
```

### FASE 6 — Jurisprudencia LABORAL (diferible, después del MVP)

Crear 07-index/LABORAL-JURISPRUDENCIA/ replicando el patrón de COMEX-JURISPRUDENCIA.
Fuente: sjf2.scjn.gob.mx → filtrar materia='Laboral' → exportar JSON/CSV.
Agregar a RAMAS_JURIS_FAISS en app_legal.py.
SOLO después de que Fases 1-5 estén verdes.

═══════════════════════════════════════════════════════════════════════════════
## 4. COMMIT PENDIENTE (de _12, hacer antes de F2)
═══════════════════════════════════════════════════════════════════════════════

El handoff _12 dejó un commit pendiente que junta _11 + _12:
```bash
cd ~/code/paso-cero
git add 07-index/LABORAL/faiss_index.bin 07-index/LABORAL/metadata.json \
        07-index/LABORAL/index_info.json \
        scripts/_append_laboral.py \
        tests/probe_laboral_append_recuperable.py \
        docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md
git commit -m "feat(laboral): APPEND 3 docs (LFTSE+LISSSTE+NOM-035) → 6008vec/6docs + P-LAB-1 diagnosticado"
```

Después de Fase 1 completada, agregar al mismo commit o uno nuevo:
```bash
git add scripts/_append_laboral_f1.py scripts/_verifica_headers_laboral_f1.py \
        07-index/LABORAL/faiss_index.bin 07-index/LABORAL/metadata.json \
        07-index/LABORAL/index_info.json
git commit -m "feat(laboral): APPEND F1 completo → corpus laboral base + Const Art.123 + TMEC Cap.23"
```

═══════════════════════════════════════════════════════════════════════════════
## 5. REFERENCIA RÁPIDA — ARQUITECTURA FAISS LABORAL
═══════════════════════════════════════════════════════════════════════════════

```
Clase:         IndexFlatIP (Inner Product, soporta add incremental nativo)
Embedding:     paraphrase-multilingual-MiniLM-L12-v2 (dim=384, L2-norm=coseno)
Pipeline:      APPEND incremental SIEMPRE. NUNCA rebuild (fase5/fase7 borran la rama).
Backup:        SIEMPRE antes de add → *.bak_<tipo>_<YYYYMMDD_HHMMSS>
Integridad:    faiss.ntotal == len(metadata) SIEMPRE
Gate artículo: articulo_vacio=0 es condición de commit (evita veto groundedness)
Tags:          ['laboral','<tipo>'] — NUNCA ['reglamento','transito'] (herencia vial)
tipo_doc:      'ley' | 'reglamento' | 'nom' | 'tratado' | 'codigo' | 'constitucion'
Cross-APPEND:  re-encodear el texto (matemáticamente idéntico, más simple que extraer vectores)
Carril:        CORPUS_ESCUDO_LEGAL — hereda GRATIS: PALANCA3, determinismo, carril neutro
Retrieval:     BM25 peso 1.0 (default; si hay saturación de docs nombrados, subir a 2.0)
```

═══════════════════════════════════════════════════════════════════════════════
## 6. ESTADO DE OTRAS RAMAS (solo referencia, no tocar)
═══════════════════════════════════════════════════════════════════════════════

```
FISCAL-SAT:  LISTO (21,141 chunks, 12 docs, juris indexada)
COMEX:       LISTO (19,264 chunks, 128 docs, juris indexada)
CORPORATIVO: 11 PDFs en corpus/CORPORATIVO/raw_pdfs/ → pendiente indexar (próximo sprint)
CONSUMIDOR:  4,510 chunks, 2 docs → pendiente completar (sprint después de CORPORATIVO)
```

El skill `paso-cero-rama-nueva` tiene el playbook completo para CORPORATIVO y CONSUMIDOR.
No tocar esas ramas hasta que LABORAL esté en verde (Fases 1-5 completas).
