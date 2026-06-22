#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Audita SOLO las consultas NUEVAS (no revisadas todavia) contra el corpus.
Lee el set de revisadas de AUDITORIA_ESTADO.json y vuelca, con grounding
automatico, unicamente las consultas cuyo ts NO esta marcado.
$0, sin LLM. Es el punto de partida cuando lleguen mas queries."""
import json, os, re, glob

RAIZ = "/home/leoncio13_/code/paso-cero"
LOGDIR = os.path.join(RAIZ, "data/logs_consultas")
ESTADO = os.path.join(LOGDIR, "AUDITORIA_ESTADO.json")

def revisadas():
    if os.path.exists(ESTADO):
        return set(json.load(open(ESTADO, encoding="utf-8")).get("revisadas", []))
    return set()

def nums_de_articulos(lista):
    out = set()
    for s in (lista or []):
        for m in re.findall(r"\b(\d{1,3})\b", str(s)):
            out.add(m)
    return out

def cargar_log():
    filas = []
    for path in sorted(glob.glob(os.path.join(LOGDIR, "consultas_*.jsonl"))):
        for l in open(path, encoding="utf-8"):
            if l.strip():
                filas.append(json.loads(l))
    return filas

def main():
    rev = revisadas()
    filas = cargar_log()
    nuevas = [d for d in filas if d.get("ts") not in rev]
    print("=" * 92)
    print(f"AUDITAR NUEVAS — {len(nuevas)} consulta(s) sin revisar de {len(filas)} totales")
    print("=" * 92)
    if not nuevas:
        print("\n>> No hay consultas nuevas. Todo el log esta auditado contra corpus.")
        print(">> Cuando lleguen mas queries, este script las listara aqui.")
        return
    for n, d in enumerate(nuevas, 1):
        q = (d.get("query") or "").replace("\n", " ")
        resp = d.get("respuesta") or ""
        recu = nums_de_articulos(d.get("articulos_recuperados"))
        cit = nums_de_articulos(d.get("fuentes_citadas"))
        fab = sorted(cit - recu)
        guard = bool(d.get("guardrail"))
        print(f"\n{'-'*92}")
        print(f"NUEVA #{n}  ts={d.get('ts')}  via={d.get('via')}  ciudad={d.get('ciudad')}  guardrail={guard}")
        print(f"QUERY: {q}")
        print(f"RESPUESTA:\n{resp}")
        print(f"  · RECUPERADOS: {sorted(recu, key=lambda x:int(x))}")
        print(f"  · CITADOS: {sorted(cit, key=lambda x:int(x)) if cit else '(ninguno)'}")
        if fab:
            print(f"  >> FLAG CITA-NO-RECUPERADA: {fab}")
        print(f"  >> PENDIENTE: verificar texto literal con scripts/ver_articulo.py y "
              f"scripts/que_entro.py {n}")
    print(f"\n{'='*92}")
    print("SIGUIENTE PASO: por cada NUEVA, verificar contra corpus (ver_articulo/ver_frac/que_entro),")
    print("registrar veredicto en el informe, agregar fixes a FIXES_PENDIENTES.md, y al terminar:")
    print("  python scripts/marcar_revisadas.py   (las marca todas como revisadas)")

if __name__ == "__main__":
    main()
