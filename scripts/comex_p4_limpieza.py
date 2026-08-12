#!/usr/bin/env python3
"""P4 COMEX: limpieza/normalizacion + dedup semantico ligero + marcar vigencia. $0.
- Detecta duplicados exactos por sha256 (ya se hizo antes, re-verifica).
- Afina flag 'anticipada' (antes era demasiado amplio).
- Marca version vigente en documentos con multiples ediciones (RGCE/RMF/Anexo por anio).
- Normaliza whitespace de los .md consolidados.
Escribe manifiesto enriquecido _MANIFIESTO_COMEX_v2.csv (no toca el original)."""
import os, csv, re, json, hashlib
from collections import defaultdict

ROOT = "/home/leoncio13_/code/paso-cero"
SRC = f"{ROOT}/01-ocr/input/comex"
MANIFEST = f"{SRC}/_MANIFIESTO_COMEX.csv"
MANIFEST2 = f"{SRC}/_MANIFIESTO_COMEX_v2.csv"
MDDIR = f"{ROOT}/02-consolidate/output/comex"

rows = list(csv.DictReader(open(MANIFEST, encoding="utf-8")))

# 1) duplicados exactos por sha256
byhash = defaultdict(list)
for r in rows:
    byhash[r["sha256"]].append(r["nombre"])
dups = {h: n for h, n in byhash.items() if len(n) > 1}

# 2) afinar 'anticipada': solo si el nombre dice explicitamente Anticipada / RMRGCE numerada
def anticipada_fina(name):
    n = name.lower()
    return bool(re.search(r"(anticipad|_\dar[mn]rgce|primeramodificacion|segundamodificacion|"
                          r"terceramodificacion|\darmrgce)", n))

# 3) agrupar familias versionables y marcar vigente = anio mas reciente
def familia(name):
    n = name.lower()
    m = re.match(r"(anexo\d+|reglasgeneralescomercioexterior|rmf|ligie|"
                 r"c_fraccionarancelaria|c_codigopostal|c_colonia)", n)
    return m.group(1) if m else None

def anio(name):
    m = re.findall(r"(20\d{2})", name)
    return max(int(x) for x in m) if m else 0

fam = defaultdict(list)
for r in rows:
    f = familia(r["nombre"])
    if f:
        fam[f].append(r)
vigente_por_nombre = {}
for f, items in fam.items():
    if len(items) <= 1:
        for it in items:
            vigente_por_nombre[it["nombre"]] = "SI"
        continue
    maxy = max(anio(it["nombre"]) for it in items)
    for it in items:
        vigente_por_nombre[it["nombre"]] = "SI" if anio(it["nombre"]) == maxy else "SUPERSEDED"

# 4) enriquecer filas
for r in rows:
    r["anticipada"] = "SI" if anticipada_fina(r["nombre"]) else "NO"
    if r["nombre"] in vigente_por_nombre:
        r["vigente"] = vigente_por_nombre[r["nombre"]]
    else:
        r["vigente"] = "SI"  # sin familia con multiples versiones -> unica -> vigente
    r["dup_exacto"] = "SI" if r["sha256"] in dups else "NO"

with open(MANIFEST2, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

# 5) normalizar whitespace en .md
norm = 0
for fn in os.listdir(MDDIR):
    if not fn.endswith(".md"):
        continue
    p = os.path.join(MDDIR, fn)
    txt = open(p, encoding="utf-8").read()
    new = re.sub(r"[ \t]+\n", "\n", txt)
    new = re.sub(r"\n{4,}", "\n\n\n", new)
    if new != txt:
        open(p, "w", encoding="utf-8").write(new)
        norm += 1

from collections import Counter
vc = Counter(r["vigente"] for r in rows)
ac = Counter(r["anticipada"] for r in rows)
print(f"Manifiesto v2: {MANIFEST2} ({len(rows)} filas)")
print("Duplicados exactos (grupos):", len(dups), {h[:8]: n for h, n in list(dups.items())[:5]})
print("Vigencia:", dict(vc))
print("Anticipadas (afinado):", dict(ac))
print(".md normalizados:", norm)
print("SUPERSEDED (conservados como historico):",
      [r["nombre"] for r in rows if r["vigente"] == "SUPERSEDED"][:20])
