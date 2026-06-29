#!/usr/bin/env python3
"""Curador: lee metadata de CONSTITUCION-TEMP y muestra articulos candidatos."""
import json
from collections import defaultdict

meta = json.load(open("07-index/CONSTITUCION-TEMP/metadata.json"))
by_art = defaultdict(list)
for chunk in meta:
    art = chunk.get("articulo", "sin_art")
    by_art[art].append(chunk)

candidatos = ["1o","4o","5o","14","16","17","20","21","22","31","113","115","116","117","133"]
SEP = "=" * 70

for art in candidatos:
    chunks = by_art.get(art, [])
    print(SEP)
    print("ARTICULO %s  (%d chunks)" % (art, len(chunks)))
    print(SEP)
    for i, c in enumerate(chunks[:5]):
        texto = c.get("texto", "").strip()
        print("  [chunk %d] %s" % (i+1, texto[:700]))
        print()
