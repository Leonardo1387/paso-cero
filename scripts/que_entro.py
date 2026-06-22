#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Para una consulta del log, dice EXACTAMENTE que articulo+fraccion entro al
contexto (resolviendo chunks_ids contra el corpus). Diferencia falla de
RECUPERACION (el chunk correcto no entro) de falla de GENERACION (entro y el LLM
no lo uso). $0, sin LLM."""
import json, os, sys

RAIZ = "/home/leoncio13_/code/paso-cero"
LOG = os.path.join(RAIZ, "data/logs_consultas/consultas_2026-06-20.jsonl")
FUENTES = {
    "CDMX": os.path.join(RAIZ, "07-index/embeddings/metadata.json"),
    "CARRETERAS-FEDERAL": os.path.join(RAIZ, "07-index/CARRETERAS-FEDERAL/metadata.json"),
    "CARRETERAS-FEDERAL-AEROPUERTO": os.path.join(RAIZ, "07-index/CARRETERAS-FEDERAL-AEROPUERTO/metadata.json"),
}
def idx_por_id(reg):
    out = {}
    for c in json.load(open(FUENTES[reg], encoding="utf-8")):
        out[c.get("id")] = c
    return out

filas = [json.loads(l) for l in open(LOG, encoding="utf-8") if l.strip()]
objetivo = int(sys.argv[1]) if len(sys.argv) > 1 else None
buscar_txt = sys.argv[2].lower() if len(sys.argv) > 2 else None

for i, d in enumerate(filas, 1):
    if objetivo and i != objetivo:
        continue
    reg = d.get("reglamento_familia") or d.get("ciudad") or "CDMX"
    reg = "CDMX" if reg == "CDMX" else reg
    fam = d.get("ciudad")
    # resolver familia de indice
    key = None
    for k in FUENTES:
        if k == fam or k.startswith(str(fam)):
            key = k; break
    if key is None:
        key = "CDMX" if fam == "CDMX" else "CARRETERAS-FEDERAL"
    ids = d.get("chunks_ids") or []
    catalog = idx_por_id(key)
    print(f"\n{'='*90}\n#{i} ciudad={fam} idx={key}  chunks={len(ids)}")
    print(f"QUERY: {d.get('query')}")
    vistos = []
    for cid in ids:
        c = catalog.get(cid)
        if not c:
            vistos.append((cid, "??", "NO-EN-INDICE", ""))
            continue
        art = c.get("articulo"); frac = c.get("fraccion")
        t = c.get("texto","")
        marca = ""
        if buscar_txt and buscar_txt in t.lower():
            marca = f"  <<<<< CONTIENE '{buscar_txt}'"
        vistos.append((cid[:8], art, frac, marca))
    # ordenar por articulo
    for cid, art, frac, marca in vistos:
        print(f"   id={cid}  Art.{art}  Frac.{frac}{marca}")
