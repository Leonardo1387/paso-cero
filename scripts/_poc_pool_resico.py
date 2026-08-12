#!/usr/bin/env python3
"""_poc_pool_resico.py — que articulos de Ley_ISR llegan al pool final ($0),
prod vs POC, para las queries RESICO. Distingue 'el ARTICULO 113-x llego' de
'la sub-huella exacta llego'. Clave para interpretar el ROI del linaje."""
import os, sys, json, unicodedata
ROOT="/home/leoncio13_/code/paso-cero"; sys.path.insert(0,ROOT)
os.environ["ANTHROPIC_API_KEY"]=""
def norm(s):
    s=unicodedata.normalize("NFKD",str(s)); return "".join(c for c in s if not unicodedata.combining(c)).lower()
def creg(it): return it["chunk"] if isinstance(it,dict) and "chunk" in it else it
import search
QUERIES=["cuales son las obligaciones de los resico",
         "obligaciones del regimen simplificado de confianza"]
RESICO={"113-E","113-F","113-G","113-H","113-I","113-J"}
for rama in ("FISCAL-SAT","FISCAL-SAT-POC"):
    print(f"\n=== {rama} ===")
    for q in QUERIES:
        chunks,meta=search.buscar_con_evaluacion(q,top_k=12,filtro_ciudad=rama,api_key="")
        arts_isr=[]
        for it in chunks:
            r=creg(it)
            if norm(r.get("documento",""))=="ley_isr":
                arts_isr.append(str(r.get("articulo","")))
        resico_hit=[a for a in arts_isr if a in RESICO]
        print(f"  q={q!r}")
        print(f"    n_pool={len(chunks)}  Ley_ISR_arts={arts_isr}")
        print(f"    articulos RESICO en pool: {resico_hit or 'NINGUNO'}")
