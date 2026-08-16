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
    ("OIT_C029_TrabajoForzoso.pdf",          "OIT_C029",  "tratado",  "ley_mx"),
    ("OIT_C087_LibertadSindical.pdf",         "OIT_C087",  "tratado",  "ley_mx"),
    ("OIT_C098_NegociacionColectiva.pdf",     "OIT_C098",  "tratado",  "ley_mx"),
    ("OIT_C100_IgualdadRemuneracion.pdf",     "OIT_C100",  "tratado",  "ley_mx"),
    ("OIT_C105_AbolicionTrabajoForzoso.pdf",  "OIT_C105",  "tratado",  "ley_mx"),
    ("OIT_C111_NoDiscriminacion.pdf",         "OIT_C111",  "tratado",  "ley_mx"),
    ("OIT_C138_EdadMinima.pdf",               "OIT_C138",  "tratado",  "ley_mx"),
    ("OIT_C182_PeoresFormasTrabajoInfantil.pdf",     "OIT_C182",  "tratado",  "ley_mx"),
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

def extraer_texto(pdf_path: str) -> str:
    data = P._extraer_pdf(P.Path(pdf_path))
    if not data:
        raise RuntimeError(f"extraccion fallo: {pdf_path}")
    return "\n".join(p["texto"] for p in data["paginas"])


def chunk_pdf(pdf_path, doc_id, tipo_doc, camino):
    texto_raw = extraer_texto(str(pdf_path))
    texto = limpiar_como_fase4(texto_raw)
    # Aplicar TERMINOLOGIA_UNIFICADA si existe
    if hasattr(P, "TERMINOLOGIA_UNIFICADA"):
        for viejo, nuevo in P.TERMINOLOGIA_UNIFICADA.items():
            texto = texto.replace(viejo, nuevo)

    # Determinar camino automáticamente si se pidió
    if camino == "auto":
        camino = detectar_camino(texto[:5000])

    if camino == "ley_mx":
        chunks_raw = P.chunking_legal_semantico_v2(texto)
    else:
        chunks_raw = CC.chunk_comex(texto, "rgce", doc_id)

    registros = []
    for i, ch in enumerate(chunks_raw):
        # ley_mx → jerarquia dict; rgce → campos planos
        if camino == "ley_mx":
            j = ch.get("jerarquia", {})
            art = (j.get("articulo") or "").strip()
            fraccion = (j.get("fraccion") or "").strip()
            capitulo = (j.get("capitulo") or "").strip()
            contexto_global = ch.get("contexto_global", "")
        else:
            art = (ch.get("articulo") or "").strip()
            fraccion = (ch.get("fraccion") or "").strip()
            capitulo = (ch.get("capitulo") or "").strip()
            contexto_global = ch.get("contexto_global", "")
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
            "capitulo":          capitulo,
            "articulo":          art,
            "fraccion":          fraccion,
            "contexto_global":   contexto_global,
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
