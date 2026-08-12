#!/usr/bin/env python3
"""Probe COMEX-only: captura guardrail_razon para diagnosticar el veto $0.
No toca search.py. Reusa QUERIES del eval. Costo ~6 Sonnet = ~$0.09."""
import sys, os, json, importlib.util
sys.path.insert(0, "/home/leoncio13_/code/paso-cero")
from dotenv import load_dotenv
load_dotenv("/home/leoncio13_/code/paso-cero/.env")
api_key = os.environ.get("ANTHROPIC_API_KEY","")
assert api_key, "no ANTHROPIC_API_KEY"

from search import buscar_con_evaluacion, generar_respuesta
# importar QUERIES del script de eval sin re-ejecutar su main (usa importlib parcial)
spec = importlib.util.spec_from_file_location("_evalmod", "/home/leoncio13_/code/paso-cero/scripts/_eval_fiscal_comex_2aug.py")
# El eval corre main al importar; en vez de eso, parseamos QUERIES por exec controlado.
src = open("/home/leoncio13_/code/paso-cero/scripts/_eval_fiscal_comex_2aug.py").read()
# extraer solo la asignacion QUERIES = [...]
import ast
tree = ast.parse(src)
QUERIES = None
for node in tree.body:
    if isinstance(node, ast.Assign) and any(getattr(t,"id",None)=="QUERIES" for t in node.targets):
        QUERIES = ast.literal_eval(node.value)
assert QUERIES, "no QUERIES"

comex = [q for q in QUERIES if q["rama"]=="COMEX"]
print(f"COMEX queries: {[q['id'] for q in comex]}\n")
for q in comex:
    chunks, meta = buscar_con_evaluacion(q["texto"], top_k=12, filtro_ciudad=q["rama"], api_key=api_key)
    docs = sorted({c["chunk"].get("documento","") for c in chunks})
    arts_ctx = sorted({str(c["chunk"].get("articulo","")).strip() for c in chunks if c["chunk"].get("articulo")})
    texto, uso = generar_respuesta(q["texto"], chunks, api_key=api_key, meta_loop=meta)
    interceptado = uso.get("guardrail_interceptado", False)
    print(f"=== {q['id']} ===")
    print(f"  docs: {docs}")
    print(f"  arts_ctx(metadata): {arts_ctx[:25]}")
    print(f"  guardrail_interceptado: {interceptado}")
    print(f"  guardrail_razon: {uso.get('guardrail_razon','')}")
    print(f"  metodo: {uso.get('metodo','')}")
    print(f"  resp[:200]: {texto[:200]}")
    print()
