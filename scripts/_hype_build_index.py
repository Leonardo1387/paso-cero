#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""_hype_build_index.py — construye el side-index FAISS de preguntas HyPE.

Lee 07-index/<RAMA>/hype_questions.jsonl (generado por _hype_generar_fiscal.py),
embebe TODAS las preguntas con el MISMO modelo del indice principal
(paraphrase-multilingual-MiniLM-L12-v2, normalizado, IndexFlatIP=coseno) y guarda:
  - hype_index.bin    IndexFlatIP con una fila por pregunta.
  - hype_rowmap.json   [chunk_id, ...] fila i del index -> chunk_id destino.

ADITIVO y REVERSIBLE: NO toca faiss_index.bin ni metadata.json. Borrar los dos
archivos hype_* desactiva HyPE por completo (el loader en search.py lo detecta).
Costo API = $0 (embedding local). Idempotente: re-correr regenera desde el .jsonl.

Uso:  venv/bin/python scripts/_hype_build_index.py --rama FISCAL-SAT
"""
import sys, json, argparse
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
EMBEDDING_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rama", default="FISCAL-SAT", help="subdir bajo 07-index/")
    args = ap.parse_args()

    idx_dir = BASE / "07-index" / args.rama
    jsonl = idx_dir / "hype_questions.jsonl"
    if not jsonl.exists():
        print(f"[ERROR] no existe {jsonl}. Corre primero _hype_generar_fiscal.py --generar.")
        sys.exit(1)

    import faiss
    from sentence_transformers import SentenceTransformer

    # Aplanar: una fila por pregunta, guardando su chunk_id destino.
    preguntas, rowmap = [], []
    n_chunks = 0
    for ln in open(jsonl, encoding="utf-8"):
        try:
            rec = json.loads(ln)
        except Exception:
            continue
        cid = rec.get("chunk_id", "")
        if not cid:
            continue
        n_chunks += 1
        for p in rec.get("preguntas", []):
            p = (p or "").strip()
            if p:
                preguntas.append(p)
                rowmap.append(cid)
    if not preguntas:
        print("[ERROR] 0 preguntas utiles en el jsonl.")
        sys.exit(1)

    print(f"chunks={n_chunks}  preguntas={len(preguntas)}  embediendo con {EMBEDDING_MODEL}...")
    modelo = SentenceTransformer(EMBEDDING_MODEL)
    vecs = modelo.encode(preguntas, convert_to_numpy=True, normalize_embeddings=True,
                         show_progress_bar=False).astype("float32")
    dim = vecs.shape[1]
    index = faiss.IndexFlatIP(dim)
    index.add(vecs)

    faiss.write_index(index, str(idx_dir / "hype_index.bin"))
    json.dump(rowmap, open(idx_dir / "hype_rowmap.json", "w", encoding="utf-8"))
    print(f"LISTO: hype_index.bin ({index.ntotal} vec, dim={dim}) + hype_rowmap.json")
    print(f"  -> {idx_dir}")


if __name__ == "__main__":
    main()
