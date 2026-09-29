#!/usr/bin/env python3
"""_append_laboral_reglamentos.py — APPEND reglamentos reales de la LFT a LABORAL.

Handoff _32 §3.3 corregido: el "RLFT" general NO EXISTE (premisa falsa del _32,
verificado leyendo el PDF completo del DOF 30-11-2012 matutino+vespertino: cero hits
para "REGLAMENTO DE LA LEY FEDERAL DEL TRABAJO"). Los reglamentos REALES vigentes:

  1. RGITS  — Reglamento General de Inspección del Trabajo y Aplicación de Sanciones
              DOF 17-06-2014, última reforma 23-08-2022 (PDF ordenjuridico wo96284.pdf,
              encabezado verificado con pipeline._extraer_pdf).
  2. RFSST  — Reglamento Federal de Seguridad y Salud en el Trabajo
              DOF 13-11-2014 (texto nativo extraído de dof.gob.mx nota 5368114,
              print=true, DivDetalleNota — más limpio que el PDF del ejemplar).
  3. RPTU   — Reglamento de los Artículos 121 y 122 de la LFT (PTU)
              DOF 05-06-2014 (texto nativo nota 5347391).

NUNCA rebuild. Dry-run por defecto; --commit aplica.
Gates: ntotal==len(metadata) antes/después; articulo_vacio=0; backup .bak_regl_<ts>.
"""
from __future__ import annotations
import os, sys, re, json, uuid, shutil, unicodedata, datetime, argparse
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import pipeline as P
import faiss
from sentence_transformers import SentenceTransformer

RAMA = "LABORAL"
RAW = os.path.join(ROOT, "corpus", "LABORAL", "raw_pdfs")
IDX = os.path.join(ROOT, "07-index", "LABORAL")

# (filename, doc_id, tipo_documento, camino, formato)
DOCS_NUEVOS = [
    ("RGITS.pdf",                       "RGITS",  "reglamento", "ley_mx", "pdf"),
    ("RFSST_2014.txt",                  "RFSST",  "reglamento", "ley_mx", "txt"),
    ("Reglamento_PTU_121_122.txt",      "RPTU",   "reglamento", "ley_mx", "txt"),
]


def limpiar_como_fase4(texto: str) -> str:
    texto = unicodedata.normalize("NFC", texto)
    texto = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", texto)
    texto = P._limpiar_ruido_estructural(texto)
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return "\n".join(l.rstrip() for l in texto.splitlines()).strip()


def extraer_texto(path: str, fmt: str) -> str:
    if fmt == "txt":
        with open(path, encoding="utf-8") as f:
            return f.read()
    data = P._extraer_pdf(P.Path(path))
    if not data:
        raise RuntimeError(f"extraccion fallo: {path}")
    return "\n".join(p["texto"] for p in data["paginas"])


def chunk_doc(path, doc_id, tipo_doc, camino, fmt):
    texto_raw = extraer_texto(path, fmt)
    texto = limpiar_como_fase4(texto_raw)
    if hasattr(P, "TERMINOLOGIA_UNIFICADA"):
        for viejo, nuevo in P.TERMINOLOGIA_UNIFICADA.items():
            texto = texto.replace(viejo, nuevo)
    chunks_raw = P.chunking_legal_semantico_v2(texto)
    registros = []
    for i, ch in enumerate(chunks_raw):
        j = ch.get("jerarquia", {})
        art = (j.get("articulo") or "").strip()
        fraccion = (j.get("fraccion") or "").strip()
        capitulo = (j.get("capitulo") or "").strip()
        contexto_global = ch.get("contexto_global", "")
        if not art:
            art = f"{doc_id}-{i}"  # fallback — el gate abajo lo dispara
        ts = datetime.datetime.utcnow().isoformat()
        reg = {
            "id":                str(uuid.uuid4()),
            "documento":         doc_id,
            "tipo_documento":    tipo_doc,
            "source_path":       str(path),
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit", action="store_true")
    args = parser.parse_args()

    faiss_path = os.path.join(IDX, "faiss_index.bin")
    meta_path = os.path.join(IDX, "metadata.json")
    info_path = os.path.join(IDX, "index_info.json")
    index = faiss.read_index(faiss_path)
    with open(meta_path) as f:
        metadata = json.load(f)
    with open(info_path) as f:
        info = json.load(f)

    print(f"ESTADO PREVIO: faiss ntotal={index.ntotal} | metadata regs={len(metadata)}")
    docs_previos = sorted({r.get("documento") for r in metadata})
    print(f"  docs previos ({len(docs_previos)}): {docs_previos}")
    assert index.ntotal == len(metadata), "INTEGRIDAD FALLA antes de empezar"

    todos_nuevos = []
    for fn, doc_id, tipo_doc, camino, fmt in DOCS_NUEVOS:
        path = os.path.join(RAW, fn)
        if not os.path.exists(path):
            print(f"  [SKIP] {fn} — no encontrado en raw_pdfs")
            continue
        if doc_id in docs_previos:
            print(f"  [SKIP] {doc_id} — ya indexado")
            continue
        regs = chunk_doc(path, doc_id, tipo_doc, camino, fmt)
        art_vacios = sum(1 for r in regs if not r["articulo"].strip() or r["articulo"].startswith(doc_id + "-"))
        print(f"  [{camino}] {doc_id:<10} chunks={len(regs):>4} | articulo_vacio/fallback={art_vacios}")
        if art_vacios > 0:
            raise ValueError(f"GATE: {art_vacios} chunks con articulo vacio/fallback en {doc_id}")
        todos_nuevos.extend(regs)

    print(f"\nTOTAL chunks nuevos: {len(todos_nuevos)}")

    if not args.commit:
        print("\nDRY-RUN — pasa --commit para aplicar el APPEND.")
        return

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    for ext in ("faiss_index.bin", "metadata.json", "index_info.json"):
        src = os.path.join(IDX, ext)
        shutil.copy(src, src + f".bak_regl_{ts}")
    print(f"\nbackup creado: *.bak_regl_{ts}")

    model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
    textos_emb = [
        P._normalizar_texto_corpus(r["contexto_global"] + "\n\n" + r["texto"])
        for r in todos_nuevos
    ]
    vecs = model.encode(textos_emb, normalize_embeddings=True,
                        batch_size=64, show_progress_bar=True).astype("float32")
    print(f"vectores nuevos: {vecs.shape}")
    index.add(vecs)
    metadata.extend(todos_nuevos)

    assert index.ntotal == len(metadata), \
        f"INTEGRIDAD FALLA post-APPEND: faiss={index.ntotal} != meta={len(metadata)}"
    print(f"OK APPEND: faiss ntotal={index.ntotal} | metadata regs={len(metadata)}")

    docs_final = sorted({r.get("documento") for r in metadata})
    print(f"  docs={len(docs_final)}: {docs_final}")

    faiss.write_index(index, faiss_path)
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    info["total_vectores"] = index.ntotal
    info["total_documentos"] = len(docs_final)
    info["fecha_indexacion"] = datetime.datetime.utcnow().isoformat()
    with open(info_path, "w") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)

    print(f"\nINTEGRIDAD FINAL OK. Backup: 07-index/LABORAL/*.bak_regl_{ts}")


if __name__ == "__main__":
    main()
