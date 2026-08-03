#!/usr/bin/env python3
"""PROBE DETERMINISMO $bajo (solo Haiku reranker, SIN Sonnet).

Objetivo: confirmar que la NO-determinacion de COMEX (C3 flaky) proviene del
2do reranker_haiku dentro de buscar_con_evaluacion. Corre cada query COMEX
N veces y compara el SET de chunk-ids que llegarian al generador (top MAX_CHUNKS_LLM).

Si el set cambia entre corridas -> flakiness confirmada en el reranker.
NO llama a generar_respuesta (Sonnet). Costo = solo rerankers Haiku.
"""
import sys, os, ast
sys.path.insert(0, "/home/leoncio13_/code/paso-cero")
from dotenv import load_dotenv
load_dotenv("/home/leoncio13_/code/paso-cero/.env")
api_key = os.environ.get("ANTHROPIC_API_KEY", "")
assert api_key, "no ANTHROPIC_API_KEY"

import search
from search import buscar_con_evaluacion, MAX_CHUNKS_LLM

src = open("/home/leoncio13_/code/paso-cero/scripts/_eval_fiscal_comex_2aug.py").read()
tree = ast.parse(src)
QUERIES = None
for node in tree.body:
    if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "QUERIES" for t in node.targets):
        QUERIES = ast.literal_eval(node.value)
assert QUERIES

comex = [q for q in QUERIES if q["rama"] == "COMEX"]
N = int(os.environ.get("PROBE_N", "3"))

def chunk_id(c):
    ch = c.get("chunk", {})
    return ch.get("id") or f"{ch.get('documento','')}::{ch.get('num_chunk','')}"

print(f"MAX_CHUNKS_LLM={MAX_CHUNKS_LLM}  N={N}  queries={[q['id'] for q in comex]}\n")

resumen = {}
for q in comex:
    corridas = []
    for run in range(N):
        chunks, meta = buscar_con_evaluacion(
            q["texto"], top_k=MAX_CHUNKS_LLM, filtro_ciudad=q["rama"], api_key=api_key
        )
        ids = [chunk_id(c) for c in chunks[:MAX_CHUNKS_LLM]]
        corridas.append(ids)
    sets = [frozenset(c) for c in corridas]
    estable_set = len(set(sets)) == 1
    ordenes = [tuple(c) for c in corridas]
    estable_orden = len(set(ordenes)) == 1
    union = set().union(*sets)
    interseccion = set(sets[0]).intersection(*sets)
    volatiles = union - interseccion
    resumen[q["id"]] = estable_set
    print(f"=== {q['id']} ===")
    print(f"  set_estable={estable_set}  orden_estable={estable_orden}")
    print(f"  union={len(union)} chunks | interseccion(en TODAS las corridas)={len(interseccion)}")
    print(f"  VOLATILES (entran/salen entre corridas): {len(volatiles)}")
    for i, ids in enumerate(corridas):
        print(f"    run{i}: {sorted(ids)}")
    print()

print("=== RESUMEN DETERMINISMO (set de chunks al generador) ===")
for qid, est in resumen.items():
    print(f"  {qid}: {'ESTABLE' if est else 'FLAKY <-- cambia entre corridas'}")
n_flaky = sum(1 for v in resumen.values() if not v)
print(f"\n{n_flaky}/{len(resumen)} queries COMEX tienen retrieval NO-determinista.")
