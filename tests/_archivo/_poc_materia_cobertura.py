#!/usr/bin/env python3
"""_poc_materia_cobertura.py — $0. Verifica (a) cobertura del campo 'materia' en
los indices -JURISPRUDENCIA de COMEX y FISCAL-SAT, y (b) cuantas tesis por materia,
para confirmar que un filtro anti-'Laboral' en rama escudo es seguro (no borra
tesis legitimas). No gasta. No toca prod.
"""
import os, sys, collections
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.environ["ANTHROPIC_API_KEY"] = ""
import search

for rama in ("COMEX", "FISCAL-SAT"):
    juris = f"{rama}-JURISPRUDENCIA"
    _, registros, _ = search.cargar_indice(juris)
    total = len(registros)
    con_materia = sum(1 for r in registros if str(r.get("materia", "")).strip())
    cont = collections.Counter(str(r.get("materia", "")).strip() or "(vacio)" for r in registros)
    print(f"\n=== {juris}: {total} chunks, con materia={con_materia} ({100*con_materia//max(total,1)}%) ===")
    for mat, n in cont.most_common():
        flag = "  <-- LABORAL" if "laboral" in mat.lower() else ""
        print(f"   {n:4d}  {mat!r}{flag}")
