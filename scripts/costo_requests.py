#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Costo $0: totaliza los requests pegados de la consola Anthropic.
Separa APP (Paso Cero RAG = haiku+sonnet) de DEV (mi agente = opus)."""
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TSV = os.path.join(RAIZ, "scripts/_console_requests.tsv")

# Precios SUPUESTOS por millon de tokens (tier estandar). AJUSTAR si difieren.
PRECIO = {
    "claude-haiku-4-5-20251001": (1.00, 5.00),
    "claude-sonnet-4-6":         (3.00, 15.00),
    "claude-opus-4-8":           (15.00, 75.00),
}
APP = {"claude-haiku-4-5-20251001", "claude-sonnet-4-6"}
DEV = {"claude-opus-4-8"}

agg = {}
for ln in open(TSV, encoding="utf-8"):
    ln = ln.strip()
    if not ln:
        continue
    m, ti, to = ln.split("\t")
    ti, to = int(ti), int(to)
    a = agg.setdefault(m, {"n": 0, "in": 0, "out": 0})
    a["n"] += 1
    a["in"] += ti
    a["out"] += to

def costo(m, a):
    pin, pout = PRECIO[m]
    return a["in"]/1e6*pin + a["out"]/1e6*pout

print("=" * 64)
print("COSTO DE LOS REQUESTS PEGADOS (consola Anthropic)")
print("=" * 64)
print(f"{'modelo':<28}{'reqs':>5}{'in_tok':>10}{'out_tok':>9}{'USD':>9}")
print("-" * 64)
tot_app = tot_dev = 0.0
nreq = nin = nout = 0
for m in sorted(agg, key=lambda x: -costo(x, agg[x])):
    a = agg[m]
    c = costo(m, a)
    nreq += a["n"]; nin += a["in"]; nout += a["out"]
    if m in APP: tot_app += c
    else: tot_dev += c
    etiqueta = "APP" if m in APP else "DEV(yo)"
    print(f"{m:<28}{a['n']:>5}{a['in']:>10}{a['out']:>9}{c:>9.4f}  {etiqueta}")
print("-" * 64)
print(f"{'TOTAL':<28}{nreq:>5}{nin:>10}{nout:>9}{tot_app+tot_dev:>9.4f}")
print()
print(f">> APP (Paso Cero RAG, haiku+sonnet): ${tot_app:.4f}")
print(f">> DEV (mi agente, opus 4.8)        : ${tot_dev:.4f}")
print(f"   Opus = {100*tot_dev/(tot_app+tot_dev):.0f}% del gasto de este lote")
print()

# Escenario Opus CON prompt caching (prefijo repetido leido a ~10% del precio in).
op = agg.get("claude-opus-4-8")
if op:
    pin, pout = PRECIO["claude-opus-4-8"]
    # supone 90% del input es cache-read (0.1x) y 10% input fresco
    cached = (op["in"]*0.9/1e6*pin*0.1) + (op["in"]*0.1/1e6*pin) + (op["out"]/1e6*pout)
    print(f"   [Opus si hubo prompt-caching ~90%: ~${cached:.4f} en vez de ${tot_dev:.4f}]")
print("=" * 64)
