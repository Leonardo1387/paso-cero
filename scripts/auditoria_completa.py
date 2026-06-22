#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AUDITORIA COMPLETA $0 de las 22 consultas. No usa LLM, no gasta tokens de API.
Para CADA consulta: respuesta completa + grounding de citas + flags automaticos."""
import json, os, re

RAIZ = "/home/leoncio13_/code/paso-cero"
path = os.path.join(RAIZ, "data/logs_consultas/consultas_2026-06-20.jsonl")
filas = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]

def nums_de_articulos(lista):
    """Extrae numeros de articulo de una lista de strings tipo 'Art. 18, Frac. I'."""
    out = set()
    for s in (lista or []):
        for m in re.findall(r"\b(\d{1,3})\b", str(s)):
            out.add(m)
    return out

def es_claim_legal(resp):
    """Heuristica: la respuesta afirma multas/sanciones/veredictos concretos?"""
    r = (resp or "").lower()
    señales = ["veredicto", "multa", "cuota", "uma", "corralón", "corralon",
               "remisión", "remision", "infracción", "infraccion", "art."]
    return sum(1 for s in señales if s in r)

print("=" * 96)
print("AUDITORIA COMPLETA — 22 CONSULTAS (grounding automatico $0)")
print("=" * 96)

resumen = []
for i, d in enumerate(filas, 1):
    q = (d.get("query") or "").replace("\n", " ")
    resp = d.get("respuesta") or ""
    recu = d.get("articulos_recuperados") or []
    citadas = d.get("fuentes_citadas") or []
    nums_recu = nums_de_articulos(recu)
    nums_cit = nums_de_articulos(citadas)
    citas_fabricadas = sorted(nums_cit - nums_recu)  # citó pero NO recuperó
    n_chunks = len(d.get("chunks_ids") or [])
    claim = es_claim_legal(resp)
    guard = bool(d.get("guardrail"))
    bloq = bool(d.get("bloqueado"))
    ver = d.get("veredicto")

    # FLAGS automaticos
    flags = []
    if citas_fabricadas:
        flags.append(f"CITA-NO-RECUPERADA:{','.join(citas_fabricadas)}")
    if claim >= 2 and not citadas and not guard and not bloq:
        flags.append("CLAIM-SIN-FUENTES")
    if guard and not bloq:
        flags.append("GUARDRAIL-PASO")  # guardrail marcado pero no bloqueo
    if ver == "incorrecta":
        flags.append("YA-MARCADA-INCORRECTA")

    resumen.append((i, ver, guard, flags))

    print(f"\n{'─'*96}")
    print(f"#{i}  {d.get('ts')}  via={d.get('via')}  ciudad={d.get('ciudad')}  iter={d.get('iteraciones')}  costo=${d.get('costo_usd')}")
    print(f"QUERY: {q}")
    print(f"RESPUESTA:\n{resp}")
    print(f"  · articulos RECUPERADOS ({len(nums_recu)}): {sorted(nums_recu, key=lambda x:int(x))}")
    print(f"  · articulos CITADOS en respuesta: {sorted(nums_cit, key=lambda x:int(x)) if nums_cit else '(ninguno)'}")
    print(f"  · chunks usados: {n_chunks}   guardrail={guard}   bloqueado={bloq}   veredicto_previo={ver!r}")
    print(f"  >> FLAGS AUTOMATICOS: {flags if flags else 'sin flags automaticos'}")
    if d.get("veredicto_nota"):
        print(f"  >> NOTA REVISION PREVIA: {d.get('veredicto_nota')}")

# TABLA RESUMEN
print("\n" + "=" * 96)
print("TABLA RESUMEN DE FLAGS")
print("=" * 96)
print(f"{'#':>3}  {'veredicto_previo':<16} {'guardrail':<10} flags_automaticos")
print("-" * 96)
con_flag = 0
for i, ver, guard, flags in resumen:
    fl = [f for f in flags if f != "YA-MARCADA-INCORRECTA"]
    if fl: con_flag += 1
    print(f"{i:>3}  {str(ver):<16} {str(guard):<10} {', '.join(flags) if flags else '-'}")
print("-" * 96)
print(f"Consultas con al menos un flag automatico (excl. ya-marcadas): {con_flag}/{len(filas)}")
print(f"Total consultas: {len(filas)}")
