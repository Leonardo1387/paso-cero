#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Volcado limpio $0 de cada consulta del log diario, en orden cronologico."""
import json, sys, os

path = sys.argv[1] if len(sys.argv) > 1 else "data/logs_consultas/consultas_2026-06-20.jsonl"
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if not os.path.isabs(path):
    path = os.path.join(RAIZ, path)

filas = []
for ln in open(path, encoding="utf-8"):
    ln = ln.strip()
    if ln:
        filas.append(json.loads(ln))

print(f"TOTAL: {len(filas)} consultas en {os.path.basename(path)}\n")
print(f"{'#':>2} {'hora':<9} {'via':<5} {'ciudad':<18} {'guard':<6} {'veredicto':<11} query")
print("-" * 92)
for i, d in enumerate(filas, 1):
    hora = (d.get("ts") or "")[11:19]
    via = d.get("via") or ""
    ciu = (d.get("ciudad") or "")[:18]
    g = "SI" if d.get("guardrail") else "-"
    v = str(d.get("veredicto") or "-")
    q = (d.get("query") or "").replace("\n", " ")[:42]
    print(f"{i:>2} {hora:<9} {via:<5} {ciu:<18} {g:<6} {v:<11} {q}")

# Detalle SOLO de los que tienen veredicto o guardrail (los marcados en la revision)
print("\n" + "=" * 92)
print("DETALLE de consultas marcadas (veredicto != None  o  guardrail=True)")
print("=" * 92)
for i, d in enumerate(filas, 1):
    if d.get("veredicto") is None and not d.get("guardrail"):
        continue
    print(f"\n#{i}  {d.get('ts')}   via={d.get('via')}  ciudad={d.get('ciudad')}")
    print(f"  QUERY: {d.get('query')}")
    print(f"  veredicto = {d.get('veredicto')!r}   guardrail = {d.get('guardrail')!r}   bloqueado = {d.get('bloqueado')!r}")
    print(f"  verificado_ts = {d.get('verificado_ts')!r}")
    print(f"  fuentes_citadas = {d.get('fuentes_citadas')!r}")
    if d.get("veredicto_nota"):
        print(f"  NOTA REVISION: {d.get('veredicto_nota')}")
