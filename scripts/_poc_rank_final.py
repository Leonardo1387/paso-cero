#!/usr/bin/env python3
"""_poc_rank_final.py — rank FINAL del gold RESICO en el pipeline completo ($0),
prod vs POC. Reporta la posicion del primer chunk Ley_ISR-con-huella en la lista
ordenada que devuelve buscar_con_evaluacion (no solo top-12)."""
import os, sys, json, unicodedata
ROOT="/home/leoncio13_/code/paso-cero"; sys.path.insert(0,ROOT)
os.environ["ANTHROPIC_API_KEY"]=""
def norm(s):
    s=unicodedata.normalize("NFKD",str(s)); return "".join(c for c in s if not unicodedata.combining(c)).lower()
def creg(it): return it["chunk"] if isinstance(it,dict) and "chunk" in it else it
import search
H="determinaran los pagos mensuales considerando el total de los ingresos"
QUERIES=["cuales son las obligaciones de los resico",
         "obligaciones del regimen simplificado de confianza"]
for rama in ("FISCAL-SAT","FISCAL-SAT-POC"):
    print(f"\n=== {rama} (pipeline completo, top_k=40) ===")
    for q in QUERIES:
        chunks,meta=search.buscar_con_evaluacion(q,top_k=40,filtro_ciudad=rama,api_key="")
        pos=None
        for i,it in enumerate(chunks,1):
            r=creg(it)
            if norm(r.get("documento",""))=="ley_isr" and H in norm(r.get("texto","")):
                pos=i; break
        # tambien: rank del primer Ley_ISR cualquiera
        isrpos=next((i for i,it in enumerate(chunks,1) if norm(creg(it).get("documento",""))=="ley_isr"),None)
        print(f"  gold_huella_rank={'#'+str(pos) if pos else '>40':>4s}  primer_Ley_ISR=#{isrpos}  n={len(chunks)}  q={q!r}")
