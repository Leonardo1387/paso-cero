#!/usr/bin/env python3
"""Probe FISCAL-SAT-only: captura guardrail_razon para verificar que FIX-B eliminó
los declines por cita-vetada-por-metadata. Clon de _probe_comex_veto.py (handoff EVAL #7 PASO 2).
No toca search.py. Reusa QUERIES del eval. 6 queries Sonnet ~ $0.07.
Éxito = 0 declines por guardrail-metadata; los declines que queden serán de ranking, NO regresión."""
import sys, os, ast, importlib.util
sys.path.insert(0, "/home/leoncio13_/code/paso-cero")
from dotenv import load_dotenv
load_dotenv("/home/leoncio13_/code/paso-cero/.env")
api_key = os.environ.get("ANTHROPIC_API_KEY", "")
assert api_key, "no ANTHROPIC_API_KEY"

from search import buscar_con_evaluacion, generar_respuesta

src = open("/home/leoncio13_/code/paso-cero/scripts/_eval_fiscal_comex_2aug.py").read()
tree = ast.parse(src)
QUERIES = None
for node in tree.body:
    if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "QUERIES" for t in node.targets):
        QUERIES = ast.literal_eval(node.value)
assert QUERIES, "no QUERIES"

# Acotar a 6 FISCAL-SAT article-heavy (las que más estresan el guardrail de metadata)
SEL = {"F1", "F2", "F4", "F5", "F7", "F3"}
fiscal = [q for q in QUERIES if q["rama"] == "FISCAL-SAT" and q["id"] in SEL]
print(f"FISCAL-SAT queries: {[q['id'] for q in fiscal]}\n")

n_veto = 0
for q in fiscal:
    chunks, meta = buscar_con_evaluacion(q["texto"], top_k=12, filtro_ciudad=q["rama"], api_key=api_key)
    docs = sorted({c["chunk"].get("documento", "") for c in chunks})
    arts_ctx = sorted({str(c["chunk"].get("articulo", "")).strip() for c in chunks if c["chunk"].get("articulo")})
    texto, uso = generar_respuesta(q["texto"], chunks, api_key=api_key, meta_loop=meta)
    interceptado = uso.get("guardrail_interceptado", False)
    razon = uso.get("guardrail_razon", "")
    if interceptado:
        n_veto += 1
    print(f"=== {q['id']} ===")
    print(f"  docs: {docs}")
    print(f"  arts_ctx(metadata): {arts_ctx[:25]}")
    print(f"  guardrail_interceptado: {interceptado}")
    print(f"  guardrail_razon: {razon}")
    print(f"  metodo: {uso.get('metodo','')}")
    print(f"  resp[:200]: {texto[:200]}")
    print()

print(f"\n=== RESUMEN ===")
print(f"queries: {len(fiscal)}  |  guardrail_interceptado (veto): {n_veto}")
print(f"Éxito FIX-B = 0 vetos por metadata. Vetos restantes -> revisar guardrail_razon (metadata vs ranking).")
