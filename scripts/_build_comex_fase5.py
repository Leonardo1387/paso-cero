#!/usr/bin/env python3
"""
_build_comex_fase5.py — DRIVER de Fase 5 COMEX-aware (#77). Reemplaza
`pipeline.py --fase 5` en el build COMEX (analogo a _preprocess_noms.py).

Monkeypatch de pipeline.chunking_legal_semantico_v2:
  - extrae el nombre del doc del header "DOCUMENTO: <n>.pdf" que antepone la fase 3,
  - clasifica el camino (ley_mx / rgce / tmec_cap / prosa) con _chunk_comex_core,
  - trocea con el chunker COMEX correspondiente.
Todos los chunks salen structure_aware/prosa_seccion con `articulo` poblado
(nunca vacio -> el guardrail de groundedness no falso-veta).

Correr ENTRE fase 4 y fase 7:
  venv/bin/python scripts/_build_comex_fase5.py --ciudad COMEX
"""
from __future__ import annotations
import argparse, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import pipeline as P            # noqa: E402
import _chunk_comex_core as CC  # noqa: E402

_ORIG_V2 = P.chunking_legal_semantico_v2
_DOC_HDR = re.compile(r"(?im)^DOCUMENTO:\s*(.+?)\.pdf\s*$")


def _nombre_de(texto: str) -> str:
    m = _DOC_HDR.search(texto[:600])
    return m.group(1).strip() if m else ""


def _chunker_comex(texto: str):
    nombre = _nombre_de(texto)
    camino = CC.clasificar(nombre, texto)
    chunks = CC.chunk_comex(texto, camino, nombre)
    print(f"    [comex:{camino}] {nombre}: {len(chunks)} chunks")
    return chunks


def main():
    ap = argparse.ArgumentParser(description="Fase 5 COMEX-aware (4 caminos).")
    ap.add_argument("--ciudad", required=True)
    args = ap.parse_args()

    print(">>> Monkeypatch chunker: COMEX 4-caminos (ley_mx/rgce/tmec_cap/prosa)")
    P.chunking_legal_semantico_v2 = _chunker_comex
    try:
        P.fase_5_chunk_enrich(ciudad=args.ciudad)
    finally:
        P.chunking_legal_semantico_v2 = _ORIG_V2
    print(">>> Fase 5 COMEX-aware COMPLETA")


if __name__ == "__main__":
    main()
