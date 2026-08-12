#!/usr/bin/env python3
"""
_verificar_norm.py — Guard de integridad de Fase 4 para el build federal-B2B.
================================================================================
La normalizacion (Fase 4) del PDF grande (NOM-068, ~640K chars) falla de forma
INTERMITENTE dejando el _norm.txt en ~1 char (normalizacion parcial). Eso vaciaria
la coleccion silenciosamente. Este guard compara cada _norm.txt contra su .txt
consolidado; si alguno quedo < UMBRAL del origen, sale con codigo !=0 para que el
build re-corra Fase 4 (self-healing). $0, deterministico.

  venv/bin/python scripts/_verificar_norm.py   # exit 0 = todo sano ; 1 = re-run fase4
================================================================================
"""
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONS_DIR = os.path.join(ROOT, "02-consolidate/output/clean/txt")
NORM_DIR = os.path.join(ROOT, "03-clean-normalize/output/normalized/txt")
UMBRAL = 0.5   # el _norm.txt debe conservar >= 50% de los chars del consolidado

def main():
    problemas = []
    consolidados = sorted(glob.glob(os.path.join(CONS_DIR, "*.txt")))
    if not consolidados:
        print("!!! No hay consolidados; corre fase 3 primero.")
        sys.exit(2)
    for cons in consolidados:
        base = os.path.basename(cons)[:-4]  # sin .txt
        norm = os.path.join(NORM_DIR, f"{base}_norm.txt")
        n_cons = os.path.getsize(cons)
        n_norm = os.path.getsize(norm) if os.path.exists(norm) else 0
        ok = n_norm >= n_cons * UMBRAL
        print(f"    {'OK ' if ok else 'BAD'} {base:32} consolidado={n_cons:>8} norm={n_norm:>8}")
        if not ok:
            problemas.append(base)
    if problemas:
        print(f"!!! Fase 4 incompleta en: {problemas} -> re-correr fase 4")
        sys.exit(1)
    print(">>> Fase 4 integra: todos los _norm.txt sanos")
    sys.exit(0)

if __name__ == "__main__":
    main()
