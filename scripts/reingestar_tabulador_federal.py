#!/usr/bin/env python3
"""Anade los 3 chunks del tabulador de servicios auxiliares a la coleccion
CARRETERAS-FEDERAL y RECONSTRUYE el indice FAISS federal. LOCAL, $0 Anthropic
(el modelo de embedding paraphrase-multilingual-MiniLM-L12-v2 esta cacheado).

Correr en TU terminal:
    cd /home/leoncio13_/code/paso-cero
    ./venv/bin/python scripts/reingestar_tabulador_federal.py

Que hace, en orden:
  1. Lee los 3 chunks del tabulador desde la coleccion AERO (fuente; NO se borra).
  2. Re-etiqueta para federal: articulo='TABULADOR-CORRALON',
     chunking_strategy='structure_aware' (CRITICO: el router descarta lo no-SA),
     ciudad='CARRETERAS-FEDERAL', documento='tabulador_servicios_auxiliares',
     id=uuid4 nuevo, y neutraliza el encabezado "# Articulo 62." (solo chunk 1)
     para que el modelo NO cite un "Art. 62" inexistente para el tabulador.
  3. Re-embebe los 672 chunks (669 federal + 3 tabulador) con EXACTAMENTE la misma
     logica de texto_embedding que pipeline.fase_7_indexar (incluye el glosario de
     _normalizar_texto_corpus) -> los 669 existentes NO sufren drift de embedding.
  4. Escribe faiss_index.bin (IndexFlatIP, dim 384, normalize_embeddings=True),
     metadata.json (672) e index_info.json alineados.
  5. Rellena chunk_ids de la entrada 'TABULADOR-CORRALON' en catalogo_articulos.json
     con los 3 uuids nuevos (idempotente).

Idempotente: si ya existe TABULADOR-CORRALON en federal, aborta sin tocar nada.
"""
import json
import uuid
import datetime
import sys
from pathlib import Path

BASE = Path("/home/leoncio13_/code/paso-cero")
FED  = BASE / "07-index/CARRETERAS-FEDERAL"
AERO = BASE / "07-index/CARRETERAS-FEDERAL-AEROPUERTO"

# Reutilizar la LOGICA REAL del pipeline (no reinventarla -> sin drift):
sys.path.insert(0, str(BASE))
import pipeline as P  # EMBEDDING_MODEL, EMBEDDING_DIM, INDEX_BATCH, _normalizar_texto_corpus

from sentence_transformers import SentenceTransformer
import faiss

ENCABEZADO_VIEJO = "# Artículo 62. Tabuladores de los servicios auxiliares."
ENCABEZADO_NUEVO = "# Tabulador de servicios auxiliares (arrastre, grúa, salvamento y depósito vehicular)"


def _texto_embedding(r: dict) -> str:
    """Replica EXACTA del nested fase_7_indexar._texto_embedding (pipeline.py:1736-1743):
    contexto_global + texto + [Conceptos relacionados: tags] -> _normalizar_texto_corpus (glosario).
    Se reimplementa aqui porque el original es una funcion ANIDADA (no importable), pero
    delega el paso de glosario a la funcion REAL P._normalizar_texto_corpus (modulo-level)
    para garantizar cero drift en los 669 chunks existentes."""
    tags = r.get("tags_contextuales", [])
    base = r.get("contexto_global", "").strip()
    texto_base = f"{base}\n\n{r['texto']}".strip() if base else r["texto"]
    if tags:
        texto_base = texto_base + "\n\n[Conceptos relacionados: " + ", ".join(tags) + "]"
    return P._normalizar_texto_corpus(texto_base)


def main() -> int:
    meta_fed  = json.loads((FED / "metadata.json").read_text(encoding="utf-8"))
    meta_aero = json.loads((AERO / "metadata.json").read_text(encoding="utf-8"))

    # --- idempotencia ---
    if any(str(r.get("articulo", "")).strip() == "TABULADOR-CORRALON" for r in meta_fed):
        print("Ya existe TABULADOR-CORRALON en federal. Nada que hacer.")
        return 0

    # --- localizar los 3 chunks del tabulador en AERO ---
    tab = sorted(
        [r for r in meta_aero if "tabulador" in str(r.get("documento", "")).lower()],
        key=lambda r: r.get("num_chunk", 0),
    )
    assert len(tab) == 3, f"esperaba 3 chunks tabulador en AERO, hay {len(tab)}"

    nuevos_ids = []
    nuevos = []
    for r in tab:
        n = dict(r)  # copia (no mutar AERO)
        n["id"] = str(uuid.uuid4())
        nuevos_ids.append(n["id"])
        n["articulo"] = "TABULADOR-CORRALON"
        n["chunking_strategy"] = "structure_aware"   # CRITICO (handoff §1.2)
        n["ciudad"] = "CARRETERAS-FEDERAL"
        n["documento"] = "tabulador_servicios_auxiliares"
        n["fecha_creacion"] = datetime.datetime.now().isoformat()
        # neutralizar el encabezado que induce a citar "Art. 62" (solo aparece en chunk 1)
        if ENCABEZADO_VIEJO in n.get("texto", ""):
            n["texto"] = n["texto"].replace(ENCABEZADO_VIEJO, ENCABEZADO_NUEVO)
        nuevos.append(n)

    todos = meta_fed + nuevos

    # --- APPEND-ONLY: encodear SOLO los 3 nuevos y agregarlos al indice existente ---
    # Mas seguro que "rebuild all 672": los 669 vectores existentes quedan BYTE-IDENTICOS
    # (IndexFlatIP solo almacena vectores crudos; read + add + write los preserva), por lo
    # que NO hay riesgo de drift de embedding en el corpus federal ya validado. Solo los 3
    # chunks nuevos se vectorizan, en las posiciones 669/670/671, alineados con metadata.
    fa_path = FED / "faiss_index.bin"
    idx = faiss.read_index(str(fa_path))
    assert idx.ntotal == len(meta_fed), (
        f"DESALINEADO antes de empezar: faiss={idx.ntotal} != metadata={len(meta_fed)}. "
        "Aborta y revisa el indice federal antes de continuar."
    )
    assert idx.d == P.EMBEDDING_DIM, f"dim del indice {idx.d} != {P.EMBEDDING_DIM}"

    print(f"Cargando modelo '{P.EMBEDDING_MODEL}' (cacheado, $0)...")
    modelo = SentenceTransformer(P.EMBEDDING_MODEL)
    textos_nuevos = [_texto_embedding(r) for r in nuevos]  # mismo formula que fase_7
    print(f"Encodeando SOLO los {len(textos_nuevos)} chunks nuevos (los 669 existentes NO se tocan)...")
    vecs = modelo.encode(
        textos_nuevos,
        batch_size=P.INDEX_BATCH,
        show_progress_bar=False,
        convert_to_numpy=True,
        normalize_embeddings=True,
    ).astype("float32")
    assert vecs.shape == (3, P.EMBEDDING_DIM), f"shape inesperada {vecs.shape}"

    idx.add(vecs)  # append en posiciones 669,670,671

    # --- escribir indice + metadata alineados (mismo orden de append) ---
    faiss.write_index(idx, str(fa_path))
    (FED / "metadata.json").write_text(json.dumps(todos, ensure_ascii=False, indent=2), encoding="utf-8")

    # --- index_info.json ---
    info_p = FED / "index_info.json"
    info = json.loads(info_p.read_text(encoding="utf-8")) if info_p.exists() else {}
    info["total_vectores"] = int(idx.ntotal)
    info["total_documentos"] = len({r.get("documento", "") for r in todos})
    info["fecha_indexacion"] = datetime.datetime.now().isoformat()
    info_p.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")

    # --- rellenar chunk_ids del catalogo (entrada TABULADOR-CORRALON) ---
    cat_p = FED / "catalogo_articulos.json"
    cat = json.loads(cat_p.read_text(encoding="utf-8"))
    encontrado = False
    for e in cat.get("articulos", []):
        if e.get("articulo") == "TABULADOR-CORRALON":
            e["chunk_ids"] = list(nuevos_ids)
            e["total_chars"] = sum(len(str(r.get("texto", ""))) for r in nuevos)
            encontrado = True
            break
    if not encontrado:
        print("ADVERTENCIA: no existe la entrada TABULADOR-CORRALON en el catalogo. "
              "Corre primero la edicion JSON del catalogo. (chunk_ids NO rellenados)")
    else:
        cat_p.write_text(json.dumps(cat, ensure_ascii=False, indent=2), encoding="utf-8")

    # --- verificacion de alineacion ---
    n_meta = len(todos)
    n_tab  = sum(1 for r in todos if str(r.get("articulo", "")).strip() == "TABULADOR-CORRALON")
    n_sa   = sum(1 for r in todos if r.get("articulo") == "TABULADOR-CORRALON"
                 and r.get("chunking_strategy") == "structure_aware")
    print("-" * 60)
    print(f"OK. Federal: {idx.ntotal} vectores FAISS == {n_meta} registros metadata "
          f"-> {'ALINEADO' if idx.ntotal == n_meta else 'DESALINEADO!!'}")
    print(f"    TABULADOR-CORRALON: {n_tab} chunks, {n_sa} con structure_aware "
          f"(deben ser 3 y 3).")
    print(f"    chunk_ids en catalogo: {'OK' if encontrado else 'FALTAN'}")
    print(f"    ids nuevos: {nuevos_ids}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
