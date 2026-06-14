#!/usr/bin/env python
"""Probe: ¿cuántos de los 26 casos de la suite de GENERACION caen en la trampa
hechos=[] (la red determinista queda INERTE)?

$0 — sin API, sin red. Solo corre detectar_hechos() / articulos_garantizados_por_hechos()
del router sobre cada query del eval_generacion.jsonl y lo cruza contra el campo
hechos_esperados[] que el autor del caso anotó.

Buckets:
  ACTIVO       : el detector dispara >=1 hecho  -> la red funciona
  INERTE-OK    : detector=[] Y esperado=[]      -> inerte por diseño (no hay cruce que forzar)
  TRAMPA       : detector=[] PERO esperado!=[]  -> BUG de cobertura (debía disparar y no lo hizo)
  PARCIAL      : detector!=[] pero != esperado  -> dispara, pero le faltan/sobran hechos

No toca ningún .py del pipeline. Read-only.
"""
import json
import sys

sys.path.insert(0, ".")
from router import verificador_caso as vc

PATH = "tests/eval_generacion.jsonl"

casos = []
with open(PATH, encoding="utf-8") as f:
    for ln in f:
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        casos.append(json.loads(ln))

filas = []
for c in casos:
    cid = c["id"]
    q = c["query"]
    esperado = set(c.get("hechos_esperados", []))
    detectado = set(vc.detectar_hechos(q))
    arts = sorted(vc.articulos_garantizados_por_hechos(q), key=lambda x: int(x))

    if not detectado and not esperado:
        bucket = "INERTE-OK"
    elif not detectado and esperado:
        bucket = "TRAMPA"
    elif detectado == esperado:
        bucket = "ACTIVO"
    else:
        bucket = "PARCIAL"

    faltan = sorted(esperado - detectado)
    sobran = sorted(detectado - esperado)
    filas.append((bucket, cid, sorted(detectado), sorted(esperado), faltan, sobran, arts))

orden = {"TRAMPA": 0, "PARCIAL": 1, "INERTE-OK": 2, "ACTIVO": 3}
filas.sort(key=lambda r: (orden[r[0]], r[1]))

print(f"\nTotal casos en suite: {len(casos)}\n")
print(f"{'BUCKET':<10} {'ID':<28} {'DETECTADO':<40} {'ESPERADO':<40} ARTS_FORZADOS")
print("-" * 150)
for bucket, cid, det, esp, faltan, sobran, arts in filas:
    det_s = ",".join(det) if det else "[]"
    esp_s = ",".join(esp) if esp else "[]"
    print(f"{bucket:<10} {cid:<28} {det_s:<40} {esp_s:<40} {arts if arts else '[]'}")

print("\n" + "=" * 60)
from collections import Counter
cnt = Counter(r[0] for r in filas)
total = len(filas)
for b in ["TRAMPA", "PARCIAL", "INERTE-OK", "ACTIVO"]:
    n = cnt.get(b, 0)
    print(f"  {b:<10}: {n:2d}/{total}  ({100*n//total if total else 0}%)")
print("=" * 60)

print("\nDETALLE DE TRAMPAS (detector=[] pero el caso esperaba hechos):")
trampas = [r for r in filas if r[0] == "TRAMPA"]
if not trampas:
    print("  (ninguna)")
for _, cid, det, esp, faltan, sobran, arts in trampas:
    print(f"  - {cid:<28} esperaba {esp} -> detectó NADA -> red INERTE")

print("\nDETALLE DE PARCIALES (dispara pero no coincide con lo esperado):")
parciales = [r for r in filas if r[0] == "PARCIAL"]
if not parciales:
    print("  (ninguna)")
for _, cid, det, esp, faltan, sobran, arts in parciales:
    detalle = []
    if faltan:
        detalle.append(f"FALTAN={faltan}")
    if sobran:
        detalle.append(f"SOBRAN={sobran}")
    print(f"  - {cid:<28} detectó {det}  esperaba {esp}  ({'; '.join(detalle)})")
