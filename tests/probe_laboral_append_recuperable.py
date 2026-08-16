#!/usr/bin/env python3
"""$0 probe: los 3 docs LABORAL recien indexados (LFTSE, LISSSTE, NOM-035) son
recuperables en top-12 con queries tipicas. Camino determinista (sin API)."""
import os, sys, unicodedata
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.environ["ANTHROPIC_API_KEY"] = ""  # fuerza $0

def norm(s):
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()

import search  # noqa

# (query, doc_gold esperado en top-12)
CASOS = [
    ("derechos de los trabajadores al servicio del estado apartado B", "LFTSE"),
    ("nombramiento de los trabajadores del estado", "LFTSE"),
    ("pension por jubilacion del ISSSTE", "LISSSTE"),
    ("seguro de retiro cesantia en edad avanzada y vejez issste", "LISSSTE"),
    ("obligaciones del patron sobre riesgo psicosocial", "NOM_035_STPS_2018"),
    ("identificacion de factores de riesgo psicosocial en el trabajo", "NOM_035_STPS_2018"),
]

def chunk_reg(item):
    return item["chunk"] if isinstance(item, dict) and "chunk" in item else item

print("=" * 74)
print("PROBE $0 — recuperabilidad de los 3 docs LABORAL nuevos (top-12)")
print("=" * 74)
ok = 0
for q, gold in CASOS:
    chunks, _ = search.buscar_con_evaluacion(q, top_k=12, filtro_ciudad="LABORAL", api_key="")
    docs_top = [chunk_reg(it).get("documento", "") for it in chunks[:12]]
    pos = next((i + 1 for i, d in enumerate(docs_top) if norm(gold) in norm(d)), None)
    hit = pos is not None
    ok += hit
    print(f"  [{'HIT @#'+str(pos) if hit else 'MISS':8s}] gold={gold:20s} q={q[:44]!r}")
    if not hit:
        print(f"       top: {docs_top[:6]}")
print("-" * 74)
print(f"  RECUPERABILIDAD: {ok}/{len(CASOS)}")
print("=" * 74)
