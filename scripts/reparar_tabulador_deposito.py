#!/usr/bin/env python3
"""reparar_tabulador_deposito.py — Arregla Q11 (tarifa de deposito 0.65 UMA Automoviles).

PROBLEMA DIAGNOSTICADO ($0, harness de produccion + inspeccion de chunks):
  El chunk 3/3 del TABULADOR-CORRALON contiene la tabla de tarifas de DEPOSITO:
      | Automoviles | 0.65 |  ... | Autobuses | 1.35 | ...
  pero quedo HUERFANO: el encabezado "IV. La base tarifaria para la prestacion del
  servicio de DEPOSITO de vehiculos (por dia o fraccion, en UMA)" se perdio en el
  corte de chunking (quedo al final del chunk 2, que termino en la tabla de
  salvamento). Sin ese encabezado, el chunk 3 es una tabla de numeros sueltos: el
  reranker no la prioriza para 'tarifa de deposito' y Sonnet, al recibirla, dice
  honestamente "no tengo la tarifa de deposito" (comportamiento seguro, pero falla
  la consulta). Es un fallo de CHUNKING nacido en la extraccion del PDF, NO de
  generacion ni enrutamiento.

FIX (quirurgico, append-only, $0 Anthropic — embedding local cacheado):
  1. Localiza el chunk 3 (el que tiene '| Automoviles | 0.65 |') en CARRETERAS-FEDERAL.
  2. Le antepone un ENCABEZADO de contexto auto-contenido que nombra explicitamente
     que es la tarifa de DEPOSITO/guarda y custodia por dia o fraccion en UMA.
  3. Tambien arregla el contexto_global (decia ciudad AEROPUERTO y Articulo vacio).
  4. Re-embebe SOLO ese 1 chunk (los otros 671 vectores quedan byte-identicos:
     IndexFlatIP guarda vectores crudos; read+reconstruct+overwrite no los toca).
  5. Reescribe faiss_index.bin y metadata.json alineados (672 == 672).

Idempotente: si el chunk ya tiene el encabezado nuevo, aborta sin tocar nada.

Correr en TU terminal (NO gasta Anthropic):
    cd /home/leoncio13_/code/paso-cero
    ./venv/bin/python scripts/reparar_tabulador_deposito.py
    ./venv/bin/python scripts/verificar_tabulador_federal.py   # debe seguir TODO VERDE
"""
import json
import sys
from pathlib import Path

BASE = Path("/home/leoncio13_/code/paso-cero")
FED = BASE / "07-index/CARRETERAS-FEDERAL"
sys.path.insert(0, str(BASE))
import pipeline as P  # EMBEDDING_MODEL, EMBEDDING_DIM, INDEX_BATCH, _normalizar_texto_corpus

from sentence_transformers import SentenceTransformer
import faiss
import numpy as np

ENCABEZADO_DEPOSITO = (
    "## IV. Tarifa del servicio de DEPOSITO de vehiculos (guarda y custodia), "
    "por dia o fraccion, expresada en UMA. Esta es la cuota diaria de almacenaje/resguardo "
    "que cobra el deposito vehicular (corralon) federal segun el tipo de vehiculo:\n"
)
MARCADOR = "Tarifa del servicio de DEPOSITO de vehiculos"  # para idempotencia


def _texto_embedding(r: dict) -> str:
    """Replica EXACTA de fase_7_indexar._texto_embedding (igual que reingestar_tabulador_federal.py)."""
    tags = r.get("tags_contextuales", [])
    base = r.get("contexto_global", "").strip()
    texto_base = f"{base}\n\n{r['texto']}".strip() if base else r["texto"]
    if tags:
        texto_base = texto_base + "\n\n[Conceptos relacionados: " + ", ".join(tags) + "]"
    return P._normalizar_texto_corpus(texto_base)


def main() -> int:
    meta = json.loads((FED / "metadata.json").read_text(encoding="utf-8"))

    # localizar el chunk del deposito (tiene la tabla con '| Automoviles | 0.65 |')
    objetivo_idx = None
    for i, r in enumerate(meta):
        if str(r.get("articulo", "")).strip() == "TABULADOR-CORRALON":
            t = str(r.get("texto", ""))
            if "Automóviles" in t and "0.65" in t:
                objetivo_idx = i
                break
    if objetivo_idx is None:
        print("ERROR: no encontre el chunk del tabulador con 'Automoviles 0.65'. Aborto.")
        return 1

    r = meta[objetivo_idx]
    if MARCADOR in str(r.get("texto", "")):
        print("Ya reparado (el chunk ya tiene el encabezado de deposito). Nada que hacer.")
        return 0

    # --- 1) reparar el TEXTO: anteponer el encabezado de deposito ---
    nuevo_texto = ENCABEZADO_DEPOSITO + str(r["texto"]).lstrip()

    # --- 2) reparar el contexto_global (decia AEROPUERTO y Articulo vacio) ---
    nuevo_ctx = (
        "Documento: tabulador_servicios_auxiliares\n"
        "Tipo: reglamento\n"
        "Ciudad: CARRETERAS-FEDERAL\n"
        "Tema: tarifa de deposito vehicular (guarda y custodia) por dia en UMA\n"
        "Articulo: TABULADOR-CORRALON\nFraccion: IV"
    )

    r2 = dict(r)
    r2["texto"] = nuevo_texto
    r2["contexto_global"] = nuevo_ctx
    # enriquecer tags para mejorar recall lexico/semantico
    tags = list(r2.get("tags_contextuales", []))
    for extra in ["deposito vehicular", "guarda y custodia", "tarifa diaria", "corralon", "automoviles"]:
        if extra not in tags:
            tags.append(extra)
    r2["tags_contextuales"] = tags
    meta[objetivo_idx] = r2

    # --- 3) re-embeber SOLO ese chunk; sobrescribir su vector en el indice ---
    fa_path = FED / "faiss_index.bin"
    idx = faiss.read_index(str(fa_path))
    assert idx.ntotal == len(meta), f"DESALINEADO: faiss={idx.ntotal} meta={len(meta)}. Aborto."
    assert idx.d == P.EMBEDDING_DIM, f"dim {idx.d} != {P.EMBEDDING_DIM}"

    print(f"Cargando modelo '{P.EMBEDDING_MODEL}' (cacheado, $0)...")
    modelo = SentenceTransformer(P.EMBEDDING_MODEL)
    vec = modelo.encode(
        [_texto_embedding(r2)],
        batch_size=P.INDEX_BATCH,
        show_progress_bar=False,
        convert_to_numpy=True,
        normalize_embeddings=True,
    ).astype("float32")
    assert vec.shape == (1, P.EMBEDDING_DIM)

    # IndexFlatIP soporta reconstruct_n + sobrescritura solo via rebuild del vector i:
    # reconstruimos TODOS, reemplazamos la fila objetivo, reconstruimos el indice.
    # (672 vectores, en memoria, instantaneo; los demas quedan byte-identicos.)
    todos = idx.reconstruct_n(0, idx.ntotal)  # (672, 384) float32, ya normalizados
    todos[objetivo_idx] = vec[0]
    nuevo_idx = faiss.IndexFlatIP(P.EMBEDDING_DIM)
    nuevo_idx.add(todos)
    assert nuevo_idx.ntotal == len(meta)

    faiss.write_index(nuevo_idx, str(fa_path))
    (FED / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    print("-" * 60)
    print(f"OK. Chunk de deposito reparado (pos {objetivo_idx}).")
    print(f"    faiss={nuevo_idx.ntotal} == metadata={len(meta)} -> ALINEADO")
    print(f"    encabezado inyectado: '{ENCABEZADO_DEPOSITO.strip()[:70]}...'")
    print("    Ahora corre:  ./venv/bin/python scripts/verificar_tabulador_federal.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
