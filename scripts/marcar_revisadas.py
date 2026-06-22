#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Marca consultas del log como REVISADAS (auditadas contra corpus).
Idempotente: fusiona los ts actuales del log en el set de revisadas.

Uso:
  python scripts/marcar_revisadas.py            -> marca TODAS las del log como revisadas
  python scripts/marcar_revisadas.py 2026-06-20T11:08:29 ...  -> marca solo esos ts

Se corre DESPUES de auditar contra corpus. Sin LLM, $0."""
import json, os, sys, datetime, glob

RAIZ = "/home/leoncio13_/code/paso-cero"
LOGDIR = os.path.join(RAIZ, "data/logs_consultas")
ESTADO = os.path.join(LOGDIR, "AUDITORIA_ESTADO.json")

def ts_del_log():
    out = []
    for path in sorted(glob.glob(os.path.join(LOGDIR, "consultas_*.jsonl"))):
        for l in open(path, encoding="utf-8"):
            if l.strip():
                d = json.loads(l)
                t = d.get("ts")
                if t:
                    out.append(t)
    return out

def cargar_estado():
    if os.path.exists(ESTADO):
        return json.load(open(ESTADO, encoding="utf-8"))
    return {"revisadas": [], "fecha_ultima_auditoria": None,
            "informe": "data/logs_consultas/AUDITORIA_CORPUS_2026-06-20.md",
            "nota": "ts de consultas ya auditadas LITERAL contra el corpus ($0)."}

def main():
    est = cargar_estado()
    rev = set(est.get("revisadas", []))
    objetivo = sys.argv[1:] if len(sys.argv) > 1 else ts_del_log()
    nuevos = [t for t in objetivo if t not in rev]
    rev.update(objetivo)
    est["revisadas"] = sorted(rev)
    est["fecha_ultima_auditoria"] = datetime.datetime.now().isoformat(timespec="seconds")
    json.dump(est, open(ESTADO, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"Marcadas como revisadas: +{len(nuevos)} nuevas. Total revisadas: {len(rev)}.")
    print(f"Estado: {ESTADO}")

if __name__ == "__main__":
    main()
