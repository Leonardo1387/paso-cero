#!/usr/bin/env python3
"""
_append_laboral.py  — APPEND incremental de 3 docs a la rama viva 07-index/LABORAL/.

REGLA DE ORO (HANDOFF_CORPUS §0.4 / PLAYBOOK RAMA LABORAL): NO rebuild (fase5/7 borran
la rama). Este script:
  1. Extrae+limpia+chunkea SOLO los 3 PDFs nuevos reutilizando las MISMAS funciones del
     pipeline (fidelidad byte con los 3 docs ya vivos):
       - LFTSE, LISSSTE  -> chunking_legal_semantico_v2 (camino ley_mx, igual que LFT)
       - NOM-035-STPS     -> _chunk_comex_core (camino 'rgce' numeral-aware, igual que
                             NOM_050/141 SCFI en COMEX; NUNCA _preprocess_noms viales)
  2. Encodea SOLO los chunks nuevos (paraphrase-multilingual-MiniLM-L12-v2, normalize=True,
     dim 384) y hace faiss.add sobre el indice cargado (IndexFlatIP soporta add nativo;
     matematicamente identico a re-encodear todo porque cada vector es independiente).
  3. Backup previo (_bak_laboral_<ts>) de faiss+metadata+info, append metadata, reescribe info.

$0 (embeddings locales, sin API). Dry-run por defecto; escribe solo con --commit.
Uso:  ./venv/bin/python scripts/_append_laboral.py            # dry-run (chunk+report)
      ./venv/bin/python scripts/_append_laboral.py --commit   # aplica el APPEND
"""
from __future__ import annotations
import os, sys, re, json, uuid, shutil, unicodedata, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import pipeline as P            # noqa: E402
import _chunk_comex_core as CC  # noqa: E402

RAW = os.path.join(ROOT, "corpus", "LABORAL", "raw_pdfs")
IDX = os.path.join(ROOT, "07-index", "LABORAL")
RAMA = "LABORAL"

# (archivo_pdf, nombre_documento, tipo_documento, camino_chunker)
DOCS = [
    ("LFTSE.pdf",              "LFTSE",              "ley", "ley_mx"),
    ("LISSSTE.pdf",            "LISSSTE",            "ley", "ley_mx"),
    ("NOM-035-STPS-2018.pdf",  "NOM_035_STPS_2018",  "nom", "rgce"),
]


def limpiar_como_fase4(texto: str) -> str:
    """Reproduce EXACTO fase_4.limpiar_texto + unificar_terminos del pipeline."""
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


def chunkear(nombre: str, camino: str, texto: str):
    """Devuelve lista de chunks_raw {texto, offset_inicio, offset_fin,
    chunking_strategy, jerarquia{articulo,fraccion,capitulo}, tipo}."""
    if camino == "ley_mx":
        raw = P.chunking_legal_semantico_v2(texto)   # identico a como se indexo LFT
        out = []
        for c in raw:
            j = c.get("jerarquia", {})
            out.append({
                "texto": c["texto"],
                "offset_inicio": c["offset_inicio"],
                "offset_fin": c["offset_fin"],
                "chunking_strategy": c.get("chunking_strategy", "structure_aware"),
                "jerarquia": {"articulo": j.get("articulo", ""),
                              "fraccion": j.get("fraccion", ""),
                              "capitulo": j.get("capitulo", "")},
                "tipo": c.get("tipo", "articulo"),
            })
        return out
    # camino numeral NOM (rgce) via _chunk_comex_core (prefijo por NOM en articulo)
    raw = CC.chunk_comex(texto, "rgce", nombre)
    return raw


def build_registro(nombre_doc, tipo_documento, source_path, num_chunk, total_chunks, craw):
    j = craw["jerarquia"]
    contexto_global = (
        f"Documento: {nombre_doc}\n"
        f"Tipo: {tipo_documento}\n"
        f"Ciudad: {RAMA}\n"
        f"Capitulo: {j.get('capitulo','')}\n"
        f"Articulo: {j.get('articulo','')}\n"
        f"Fraccion: {j.get('fraccion','')}"
    ).strip()
    texto_chunk = craw["texto"]
    return {
        "id": str(uuid.uuid4()),
        "documento": nombre_doc,
        "tipo_documento": tipo_documento,
        "source_path": source_path,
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
        "version": "1.0",
        "sensitivity": "interno",
        "tags": ["reglamento", "transito"],
        "tags_contextuales": [],
        "language": "es",
        "fecha_creacion": P.ts(),
        "texto": texto_chunk,
    }


def texto_embedding(reg: dict) -> str:
    """Igual que fase_7._texto_embedding: contexto_global + texto, normalizado."""
    base = reg.get("contexto_global", "").strip()
    tb = f"{base}\n\n{reg['texto']}".strip() if base else reg["texto"]
    return P._normalizar_texto_corpus(tb)


def main():
    commit = "--commit" in sys.argv
    import faiss  # noqa

    meta_path = os.path.join(IDX, "metadata.json")
    faiss_path = os.path.join(IDX, "faiss_index.bin")
    info_path = os.path.join(IDX, "index_info.json")

    meta_existente = json.load(open(meta_path, encoding="utf-8"))
    docs_ya = {r["documento"] for r in meta_existente}
    index = faiss.read_index(faiss_path)
    print(f"ESTADO PREVIO: faiss ntotal={index.ntotal} | metadata regs={len(meta_existente)} "
          f"| docs={sorted(docs_ya)}")
    assert index.ntotal == len(meta_existente), "DESALINEADO antes de empezar!"

    nuevos_regs = []
    for pdf, nombre, tipo, camino in DOCS:
        if nombre in docs_ya:
            print(f"  [SKIP] {nombre} YA indexado.")
            continue
        pdf_path = os.path.join(RAW, pdf)
        texto = limpiar_como_fase4(extraer_texto(pdf_path))
        craws = chunkear(nombre, camino, texto)
        vac = sum(1 for c in craws if not c["jerarquia"].get("articulo", "").strip())
        arts = sorted({c["jerarquia"].get("articulo", "") for c in craws})
        print(f"  [{camino:7s}] {nombre:20s} chunks={len(craws):4d} | articulo_vacio={vac} "
              f"| ej_art={arts[:5]}")
        if vac:
            print(f"     !!! ABORTAR: {vac} chunks con articulo VACIO (veto groundedness).")
            sys.exit(1)
        tot = len(craws)
        for i, craw in enumerate(craws, start=1):
            nuevos_regs.append(build_registro(nombre, tipo, pdf_path, i, tot, craw))

    print(f"\nTOTAL chunks nuevos: {len(nuevos_regs)}")
    if not nuevos_regs:
        print("Nada que agregar."); return

    if not commit:
        print("\n[DRY-RUN] no se escribio nada. Re-correr con --commit para aplicar.")
        # muestra 2 ejemplos
        for r in (nuevos_regs[0], nuevos_regs[-1]):
            print(f"  ej {r['documento']} art={r['articulo']!r} chars={r['chars']} "
                  f"strat={r['chunking_strategy']} txt={r['texto'][:80]!r}")
        return

    # ---- COMMIT ----
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    for p in (faiss_path, meta_path, info_path):
        shutil.copy2(p, p + f".bak_laboral_{ts}")
    print(f"backup creado: *.bak_laboral_{ts}")

    print("cargando modelo de embeddings (local, $0)...")
    from sentence_transformers import SentenceTransformer
    modelo = SentenceTransformer(P.EMBEDDING_MODEL)
    textos = [texto_embedding(r) for r in nuevos_regs]
    import numpy as np  # noqa
    vecs = modelo.encode(textos, batch_size=P.INDEX_BATCH, show_progress_bar=False,
                         convert_to_numpy=True, normalize_embeddings=True).astype("float32")
    print(f"vectores nuevos: {vecs.shape}")
    index.add(vecs)
    faiss.write_index(index, faiss_path)

    meta_final = meta_existente + nuevos_regs
    json.dump(meta_final, open(meta_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    info = json.load(open(info_path, encoding="utf-8"))
    info["total_vectores"] = index.ntotal
    info["total_documentos"] = len({r["documento"] for r in meta_final})
    info["fecha_indexacion"] = P.ts()
    json.dump(info, open(info_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print(f"OK APPEND: faiss ntotal={index.ntotal} | metadata regs={len(meta_final)} "
          f"| docs={info['total_documentos']}")
    assert index.ntotal == len(meta_final), "DESALINEADO tras APPEND!"
    print("INTEGRIDAD OK: ntotal == len(metadata).")


if __name__ == "__main__":
    main()
