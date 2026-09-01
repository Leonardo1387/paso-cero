#!/usr/bin/env python3
"""Fase 0 CORPORATIVO — linea de vigencia VERBATIM de cada PDF ($0)."""
import fitz

BASE = "/home/leoncio13_/code/paso-cero/corpus/CORPORATIVO/raw_pdfs/"
DOCS = ["CCom","CFPC","LCM","LFCE","LFPPI","LGSC","LGSM","LGTOC","LIC","LIE","LMV"]

for clave in DOCS:
    doc = fitz.open(BASE + clave + ".pdf")
    t0 = doc[0].get_text()
    lineas = [l.strip() for l in t0.split("\n") if l.strip()]
    hits = [l for l in lineas if "REFORMA" in l.upper() or "VIGENTE" in l.upper() or "NUEVA LEY" in l.upper()]
    print(f"--- {clave} ({len(doc)}pp) ---")
    for h in hits[:3]:
        print("   ", h)
    doc.close()
