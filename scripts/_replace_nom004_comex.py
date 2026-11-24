#!/usr/bin/env python3
"""_replace_nom004_comex.py — R5: reemplaza NOM_004_SCFI_2006 en COMEX.

El PDF viejo era una convocatoria SCT equivocada (6 chunks, idx 19102-19107).
PDF nuevo = NOM real (DOF 21/06/2006, 8 paginas). Operación:
  1. Borrar los 6 chunks viejos del índice (reconstruct + keep, patrón dof_e4).
  2. Extraer+limpiar+chunkear el PDF nuevo con el MISMO chunker que sus hermanas
     NOM_050/NOM_141 SCFI en COMEX (camino 'rgce' via _chunk_comex_core).
  3. Embeddings locales + add. Backup previo. Dry-run por defecto; --commit aplica.
$0. Unidad atómica = documento completo (borrar + reindexar).
"""
from __future__ import annotations
import os, sys, re, json, uuid, shutil, unicodedata, datetime

ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import pipeline as P            # noqa: E402
import _chunk_comex_core as CC  # noqa: E402

IDX = os.path.join(ROOT, "07-index", "COMEX")
RAW = os.path.join(ROOT, "corpus", "COMEX", "raw_pdfs", "NOM_004_SCFI_2006.pdf")
RAMA = "COMEX"
NOMBRE = "NOM_004_SCFI_2006"
TIPO = "nom"


def limpiar_como_fase4(texto: str) -> str:
    texto = unicodedata.normalize("NFC", texto)
    texto = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", texto)
    texto = P._limpiar_ruido_estructural(texto)
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    texto = "\n".join(l.rstrip() for l in texto.splitlines()).strip()
    for variante, oficial in P.TERMINOLOGIA_UNIFICADA.items():
        texto = re.sub(r"\b" + re.escape(variante) + r"\b", oficial, texto)
    return texto


def extraer_texto(pdf_path: str) -> str:
    data = P._extraer_pdf(P.Path(pdf_path))
    if not data:
        raise RuntimeError(f"extraccion fallo: {pdf_path}")
    return "\n".join(p["texto"] for p in data["paginas"])


def build_registro(num_chunk, total_chunks, craw):
    j = craw["jerarquia"]
    contexto_global = (
        f"Documento: {NOMBRE}\n"
        f"Tipo: {TIPO}\n"
        f"Ciudad: {RAMA}\n"
        f"Capitulo: {j.get('capitulo','')}\n"
        f"Articulo: {j.get('articulo','')}\n"
        f"Fraccion: {j.get('fraccion','')}"
    ).strip()
    texto_chunk = craw["texto"]
    return {
        "id": str(uuid.uuid4()),
        "documento": NOMBRE,
        "tipo_documento": TIPO,
        "source_path": RAW,
        "ciudad": RAMA,
        "num_chunk": num_chunk,
        "total_chunks": total_chunks,
        "offset_inicio": craw.get("offset_inicio", 0),
        "offset_fin": craw.get("offset_fin", 0),
        "chars": len(texto_chunk),
        "chunking_strategy": craw.get("chunking_strategy", "structure_aware"),
        "capitulo": j.get("capitulo", ""),
        "articulo": j.get("articulo", ""),
        "fraccion": j.get("fraccion", ""),
        "contexto_global": contexto_global,
        "owner": "Equipo Paso Cero",
        "version": "2.0",
        "sensitivity": "interno",
        "tags": ["nom", "etiquetado", "textil"],
        "tags_contextuales": [],
        "language": "es",
        "fecha_creacion": P.ts(),
        "texto": texto_chunk,
    }


def texto_embedding(reg: dict) -> str:
    base = reg.get("contexto_global", "").strip()
    tb = f"{base}\n\n{reg['texto']}".strip() if base else reg["texto"]
    return P._normalizar_texto_corpus(tb)


def main():
    commit = "--commit" in sys.argv
    import faiss
    import numpy as np

    meta_path = os.path.join(IDX, "metadata.json")
    faiss_path = os.path.join(IDX, "faiss_index.bin")
    info_path = os.path.join(IDX, "index_info.json")

    meta = json.load(open(meta_path, encoding="utf-8"))
    index = faiss.read_index(faiss_path)
    print(f"PREVIO: faiss ntotal={index.ntotal} metadata={len(meta)}")
    assert index.ntotal == len(meta), "DESALINEADO antes de empezar!"

    # 1) localizar chunks viejos de NOM_004_SCFI_2006
    idx_viejos = [i for i, r in enumerate(meta) if r.get("documento") == NOMBRE]
    print(f"chunks viejos de {NOMBRE}: {len(idx_viejos)} en idx {idx_viejos}")

    # 2) extraer + chunkear PDF nuevo
    texto = limpiar_como_fase4(extraer_texto(RAW))
    print(f"PDF nuevo: {len(texto)} chars extraidos/limpios")
    craws = CC.chunk_comex(texto, "rgce", NOMBRE)
    tot = len(craws)
    print(f"chunks nuevos: {tot}")
    arts = sorted({c["jerarquia"].get("articulo", "") for c in craws})
    print(f"ej articulos: {arts[:10]}")
    if tot < 30:
        print(f"!!! ABORTAR: solo {tot} chunks (esperado 40-95). Revisar extraccion.")
        sys.exit(1)

    nuevos_regs = [build_registro(i, tot, c) for i, c in enumerate(craws, start=1)]

    if not commit:
        print("\n[DRY-RUN] nada escrito. --commit para aplicar.")
        for r in (nuevos_regs[0], nuevos_regs[tot // 2], nuevos_regs[-1]):
            print(f"  ej art={r['articulo']!r} chars={r['chars']} txt={r['texto'][:90]!r}")
        return

    # ---- COMMIT ----
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    for p in (faiss_path, meta_path, info_path):
        shutil.copy2(p, p + f".bak_nom004_{ts}")
    print(f"backup: *.bak_nom004_{ts}")

    # reconstruir FAISS sin los viejos (patrón dof_e4)
    n_ant = index.ntotal
    d = index.d
    keep = np.array([i for i in range(n_ant) if i not in set(idx_viejos)], dtype=np.int64)
    nuevo_idx = faiss.IndexFlatIP(d)
    vecs_keep = index.reconstruct_n(0, n_ant)
    nuevo_idx.add(vecs_keep[keep])
    print(f"removidos {n_ant - len(keep)} vectores viejos (ntotal {n_ant} -> {nuevo_idx.ntotal})")

    # embeddings nuevos
    print("embeddings locales ($0)...")
    from sentence_transformers import SentenceTransformer
    modelo = SentenceTransformer(P.EMBEDDING_MODEL)
    textos = [texto_embedding(r) for r in nuevos_regs]
    vecs = modelo.encode(textos, batch_size=P.INDEX_BATCH, show_progress_bar=False,
                         convert_to_numpy=True, normalize_embeddings=True).astype("float32")
    print(f"vectores nuevos: {vecs.shape}")
    nuevo_idx.add(vecs)
    faiss.write_index(nuevo_idx, faiss_path)

    meta_final = [r for r in meta if r.get("documento") != NOMBRE] + nuevos_regs
    json.dump(meta_final, open(meta_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    info = json.load(open(info_path, encoding="utf-8"))
    info["total_vectores"] = nuevo_idx.ntotal
    info["total_documentos"] = len({r["documento"] for r in meta_final})
    info["fecha_indexacion"] = P.ts()
    info["nota_nom004"] = f"Reemplazo doc equivocado (convocatoria SCT) por NOM real DOF 21/06/2006 — {ts}"
    json.dump(info, open(info_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print(f"OK: faiss ntotal={nuevo_idx.ntotal} metadata={len(meta_final)}")
    assert nuevo_idx.ntotal == len(meta_final), "DESALINEADO tras reemplazo!"
    print("INTEGRIDAD OK: ntotal == len(metadata).")


if __name__ == "__main__":
    main()
