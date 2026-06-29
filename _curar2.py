#!/usr/bin/env python3
"""Curar articulos adicionales."""
import json
from collections import defaultdict

meta = json.load(open("07-index/CONSTITUCION-TEMP/metadata.json"))
by_art = defaultdict(list)
for chunk in meta:
    art = chunk.get("articulo", "sin_art")
    by_art[art].append(chunk)

for art in ["11", "8o", "9o"]:
    chunks = by_art.get(art, [])
    print("ARTICULO %s  (%d chunks)" % (art, len(chunks)))
    for c in chunks[:2]:
        print("  %s" % c.get("texto","")[:500])
    print()
