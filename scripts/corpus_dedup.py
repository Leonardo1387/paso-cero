#!/usr/bin/env python3
"""corpus_dedup.py — Inventario $0 de lo YA indexado por rama (FUENTE: 07-index/<RAMA>/metadata.json).

Uso:
    venv/bin/python scripts/corpus_dedup.py                # todas las ramas con metadata
    venv/bin/python scripts/corpus_dedup.py COMEX FISCAL-SAT
    venv/bin/python scripts/corpus_dedup.py --manifest     # cruza contra corpus/manifest.yaml y dice faltantes reales

Regla del handoff CORPUS §3: antes de descargar/indexar NADA, correr esto para no duplicar.
La verdad del corpus vive en el campo `documento` de metadata.json. $0, sin API.
"""
from __future__ import annotations
import json, sys
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
INDEX_ROOT = BASE / "07-index"
MANIFEST = BASE / "corpus" / "manifest.yaml"


def _cargar_chunks(meta_path: Path):
    meta = json.load(open(meta_path, encoding="utf-8"))
    if isinstance(meta, dict):
        return meta.get("chunks") or meta.get("metadata") or list(meta.values())
    return meta


def docs_indexados(rama: str) -> Counter:
    p = INDEX_ROOT / rama / "metadata.json"
    if not p.exists():
        return Counter()
    docs = Counter()
    for c in _cargar_chunks(p):
        if isinstance(c, dict):
            docs[c.get("documento", "?")] += 1
    return docs


def ramas_con_metadata():
    out = []
    for sub in sorted(INDEX_ROOT.iterdir()):
        if sub.is_dir() and not sub.name.startswith("_") and (sub / "metadata.json").exists():
            out.append(sub.name)
    return out


def main(argv):
    cruzar = "--manifest" in argv
    ramas = [a for a in argv if not a.startswith("--")] or ramas_con_metadata()

    manifiesto = {}
    if cruzar and MANIFEST.exists():
        import yaml
        data = yaml.safe_load(open(MANIFEST, encoding="utf-8")) or {}
        for reg in data.get("documentos", []):
            for r in reg.get("ramas", []):
                manifiesto.setdefault(r, []).append(reg)

    for rama in ramas:
        docs = docs_indexados(rama)
        total_chunks = sum(docs.values())
        print(f"\n=== {rama}: {total_chunks} chunks, {len(docs)} docs indexados ===")
        for d, n in sorted(docs.items()):
            print(f"  {n:6d}  {d}")

        if cruzar and rama in manifiesto:
            objetivo = {reg["documento"] for reg in manifiesto[rama]}
            ya = set(docs.keys())
            faltantes = sorted(objetivo - ya)
            sobrantes = sorted(ya - objetivo)  # indexado pero no en manifiesto
            print(f"  --- CRUCE vs manifest.yaml ---")
            print(f"  objetivo={len(objetivo)}  indexado={len(ya)}  FALTAN={len(faltantes)}")
            for d in faltantes:
                reg = next(r for r in manifiesto[rama] if r["documento"] == d)
                print(f"    FALTA  [{reg.get('estado','?'):10s}] {d}  <- {reg.get('url','(sin url)')}")
            if sobrantes:
                print(f"  indexados NO listados en manifest ({len(sobrantes)}): {', '.join(sobrantes[:20])}")


if __name__ == "__main__":
    main(sys.argv[1:])
