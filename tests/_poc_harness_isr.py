#!/usr/bin/env python3
"""_poc_harness_isr.py — compara recall@12 FISCAL prod vs FISCAL-SAT-POC ($0).
Corre las consultas FISCAL del banco de slang contra AMBAS ramas y reporta
HIT/MISS lado a lado. La rama gold_doc == Ley_ISR es la que el fix ataca (RESICO
+ deducciones). Las demas FISCAL (CFF) no cambian -> control de no-regresion.
"""
import os, sys, json, unicodedata
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.environ["ANTHROPIC_API_KEY"] = ""
TOP_K = 12

def norm(s):
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()

def chunk_reg(item):
    return item["chunk"] if isinstance(item, dict) and "chunk" in item else item

import search
banco = json.load(open(os.path.join(ROOT, "tests", "banco_slang.json")))
items = banco["FISCAL-SAT"]

def evaluar(rama):
    res = []
    for it in items:
        q = it["slang"]; gold = norm(it["gold_doc"])
        huellas = [norm(h) for h in it["huellas"]]
        chunks, meta = search.buscar_con_evaluacion(q, top_k=TOP_K, filtro_ciudad=rama, api_key="")
        hit = False; pos = None
        for rank, item in enumerate(chunks[:TOP_K], 1):
            reg = chunk_reg(item)
            if gold in norm(reg.get("documento","")) and any(h in norm(reg.get("texto","")) for h in huellas):
                hit = True; pos = rank; break
        res.append((it["concepto"], it["gold_doc"], hit, pos))
    return res

print("evaluando FISCAL-SAT (prod)...")
prod = evaluar("FISCAL-SAT")
print("evaluando FISCAL-SAT-POC (con linaje)...")
poc = evaluar("FISCAL-SAT-POC")

print("\n" + "="*90)
print(f"{'concepto':40s} {'gold':22s} {'PROD':>8s} {'POC':>8s}")
print("-"*90)
mejora = 0
for (c, g, hp, pp), (_, _, hq, pq) in zip(prod, poc):
    mp = f"HIT#{pp}" if hp else "MISS"
    mq = f"HIT#{pq}" if hq else "MISS"
    flag = ""
    if not hp and hq: flag = "  <-- 0->HIT"; mejora += 1
    if hp and not hq: flag = "  <-- REGRESION!"
    print(f"{c:40s} {g:22s} {mp:>8s} {mq:>8s}{flag}")
print("-"*90)
print(f"PROD recall = {sum(1 for r in prod if r[2])}/{len(prod)}   "
      f"POC recall = {sum(1 for r in poc if r[2])}/{len(poc)}   (mejoras 0->HIT: {mejora})")
print("="*90)
