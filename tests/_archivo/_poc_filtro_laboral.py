#!/usr/bin/env python3
"""_poc_filtro_laboral.py — $0. Valida un filtro anti-laboral-puro para tesis en
ramas escudo. Regla: excluir tesis cuya materia, tras quitar 'comun/general',
sea EXCLUSIVAMENTE laboral. Preserva materia mixta relevante (p.ej. Administrativa,
Laboral). Cuenta cuantas tesis caen por rama y confirma que la laboral ofensora
(PR.P.T.CS. J/22 L) cae y la Anexo-24 (PR.A.C.CN. J/24 A) sobrevive. No gasta.
"""
import os, sys, unicodedata
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.environ["ANTHROPIC_API_KEY"] = ""
import search

def _norm(s):
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()

# tokens genericos que no aportan dominio (no cuentan para decidir)
_GENERICOS = {"comun", "general", ""}

def es_tesis_solo_laboral(materia) -> bool:
    """True si la tesis es puramente laboral (ruido en ramas fiscal/comex)."""
    toks = [_norm(t).strip() for t in str(materia).replace("\r", " ").replace("\n", " ").split(",")]
    dominio = [t for t in toks if t not in _GENERICOS]
    if not dominio:
        return False  # sin dominio util -> no arriesgar, no filtrar
    return all("laboral" in t for t in dominio)

for rama in ("COMEX", "FISCAL-SAT"):
    juris = f"{rama}-JURISPRUDENCIA"
    _, registros, _ = search.cargar_indice(juris)
    total = len(registros)
    caen = [r for r in registros if es_tesis_solo_laboral(r.get("materia", ""))]
    print(f"\n=== {juris}: {total} tesis, filtradas por laboral-puro = {len(caen)} ({100*len(caen)//max(total,1)}%) ===")
    # muestrear materias filtradas para auditar
    import collections
    muestras = collections.Counter(str(r.get("materia","")).strip() for r in caen)
    for m, n in muestras.most_common(10):
        print(f"    {n:3d}  {m!r}")

# checks puntuales sobre las claves clave del caso COMEX
print("\n--- CHECK claves COMEX ---")
_, regs, _ = search.cargar_indice("COMEX-JURISPRUDENCIA")
by_clave = {}
for r in regs:
    by_clave.setdefault(r.get("clave", r.get("documento","")), r)
for clave in ("PR.P.T.CS. J/22 L (11a.)", "PR.A.C.CN. J/24 A (12a.)", "2a./J. 76/2022 (11a.)"):
    r = by_clave.get(clave)
    if r:
        mat = r.get("materia","")
        print(f"  {clave!r}: materia={mat!r} -> {'FILTRADA' if es_tesis_solo_laboral(mat) else 'sobrevive'}")
    else:
        print(f"  {clave!r}: (no encontrada por clave exacta)")
