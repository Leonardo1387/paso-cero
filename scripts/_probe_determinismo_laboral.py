#!/usr/bin/env python3
"""PROBE DETERMINISMO $0 FASE 3 LABORAL. Camino determinista (api_key="", SIN
Haiku/Sonnet): corre cada query N veces y compara el SET y ORDEN de chunk-ids
al generador. En el camino $0 no hay LLM -> debe ser 100% reproducible.
Adaptado de scripts/_probe_determinismo_comex.py con filtro_ciudad='LABORAL'."""
import os, sys
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.environ["ANTHROPIC_API_KEY"] = ""  # fuerza $0
import search
from search import buscar_con_evaluacion, MAX_CHUNKS_LLM

QUERIES = [
    ("despido injustificado indemnizacion tres meses de salario", "LFT_despido"),
    ("pension por jubilacion del issste seguro de retiro", "LISSSTE_pension"),
    ("factores de riesgo psicosocial en el trabajo obligaciones del patron", "NOM035"),
    ("igualdad de remuneracion trabajo igual valor", "OIT100_igualdad"),
    ("proteccion de datos personales tratamiento", "LFPDPPP_datos"),
]
N = int(os.environ.get("PROBE_N", "3"))

def chunk_id(c):
    ch = c.get("chunk", {}) if isinstance(c, dict) and "chunk" in c else c
    return ch.get("id") or f"{ch.get('documento','')}::{ch.get('num_chunk','')}"

print(f"MAX_CHUNKS_LLM={MAX_CHUNKS_LLM}  N={N}  (camino $0, sin LLM)\n")
resumen = {}
for texto, qid in QUERIES:
    corridas = []
    for _ in range(N):
        chunks, _ = buscar_con_evaluacion(texto, top_k=MAX_CHUNKS_LLM, filtro_ciudad="LABORAL", api_key="")
        corridas.append([chunk_id(c) for c in chunks[:MAX_CHUNKS_LLM]])
    sets = [frozenset(c) for c in corridas]
    ordenes = [tuple(c) for c in corridas]
    estable_set = len(set(sets)) == 1
    estable_orden = len(set(ordenes)) == 1
    resumen[qid] = estable_set and estable_orden
    print(f"=== {qid} ===  set_estable={estable_set}  orden_estable={estable_orden}")

print("\n=== RESUMEN DETERMINISMO LABORAL (camino $0) ===")
for qid, est in resumen.items():
    print(f"  {qid}: {'ESTABLE' if est else 'FLAKY <-- cambia entre corridas'}")
n_flaky = sum(1 for v in resumen.values() if not v)
print(f"\n{n_flaky}/{len(resumen)} queries LABORAL con retrieval NO-determinista.")
