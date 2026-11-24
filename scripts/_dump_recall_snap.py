#!/usr/bin/env python3
"""Dump estructura snapshot recall (1 caso muestra) + global + por_rama."""
import json
import sys

ruta = sys.argv[1] if len(sys.argv) > 1 else '/home/leoncio13_/code/paso-cero/tests/_recall_postB_FISCAL-SAT.json'
s = json.load(open(ruta))
print("GLOBAL:", json.dumps(s['global'], ensure_ascii=False))
print("POR_RAMA:", json.dumps(s['por_rama'], ensure_ascii=False))
print("DETALLE[0]:", json.dumps(s['detalle'][0], ensure_ascii=False, indent=1))
