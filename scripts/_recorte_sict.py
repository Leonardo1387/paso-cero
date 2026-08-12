#!/usr/bin/env python3
"""
_recorte_sict.py — Recorta el _norm.txt del Reglamento Interior de la SICT a SOLO
los articulos que el asesor marco como pertinentes (docs/b2b/recorte_sict_asesor.md).
================================================================================
El SICT completo son 45 articulos / 204K chars, la mayoria irrelevante para el
transportista (organigrama interno de la Secretaria). El asesor curo 9 articulos:
3, 15, 18, 19, 20, 22, 23, 24, 40. Este script deja SOLO esos bloques en el
_norm.txt ANTES de fase 5 -> coleccion limpia, sin ruido organico.

El SICT esta estructurado por "ARTICULO N" con headers limpios (v2 los parsea bien),
asi que NO necesita chunker numeral: corre por el v2 original. El prefijo "SICT-<n>"
de la metadata se aplica en _preprocess_noms.py (chunker hibrido), NO aqui.

Correr ENTRE fase 4 y fase 5, sobre 03-clean-normalize/output/normalized/txt/.
  venv/bin/python scripts/_recorte_sict.py
  venv/bin/python scripts/_recorte_sict.py --dry-run
================================================================================
"""
from __future__ import annotations
import argparse
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NORM_DIR = os.path.join(ROOT, "03-clean-normalize/output/normalized/txt")

# Articulos que el asesor conserva (docs/b2b/recorte_sict_asesor.md).
ARTS_CONSERVAR = {"3", "15", "18", "19", "20", "22", "23", "24", "40"}

# Header de articulo (case-insensitive, tolera dobles espacios del PDF).
_HDR = re.compile(r"(?im)^\s*Art(?:i|í)culo\s+(\d+)\b")


# Nombre EXACTO del _norm.txt del SICT. Filtrar por nombre de archivo es la unica
# forma robusta: es_sict() por CONTENIDO daba FALSO-POSITIVO en las 5 NOMs, porque
# todas citan al "Reglamento Interior de la SICT" en sus referencias/considerandos
# (las frases caen en los primeros 8000 chars). Ese falso-positivo recortaba NOM-068
# a 1 char (su unico header suelto "Articulo 47" no esta en ARTS_CONSERVAR) y mutilaba
# NOM-015. El recorte SOLO debe tocar el SICT real. Ver HANDOFF #56.
SICT_NORM_BASENAME = "reglamento_sict_norm.txt"


def es_sict_por_nombre(path: str) -> bool:
    return os.path.basename(path) == SICT_NORM_BASENAME


def es_sict(texto: str) -> bool:
    """DEPRECADO como filtro (daba falso-positivo en las NOMs). Se conserva por
    compatibilidad, pero el gate real del recorte es es_sict_por_nombre()."""
    cab = texto[:8000].upper()
    return "REGLAMENTO INTERIOR" in cab and (
        "COMUNICACIONES Y TRANSPORTES" in cab or "INFRAESTRUCTURA" in cab
    )


def recortar(texto: str) -> tuple[str, list]:
    matches = list(_HDR.finditer(texto))
    if not matches:
        return texto, []
    conservados = []
    partes = []
    for i, m in enumerate(matches):
        num = m.group(1)
        ini = m.start()
        fin = matches[i + 1].start() if i + 1 < len(matches) else len(texto)
        if num in ARTS_CONSERVAR:
            partes.append(texto[ini:fin].strip())
            conservados.append(num)
    return "\n\n".join(partes) + "\n", conservados


def main():
    ap = argparse.ArgumentParser(description="Recorta el SICT a los articulos curados por el asesor.")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    archivos = sorted(glob.glob(os.path.join(NORM_DIR, "*_norm.txt")))
    if not archivos:
        print("!!! No hay _norm.txt en", NORM_DIR, "(corre fases 1-4 primero)")
        sys.exit(1)

    tocados = 0
    for path in archivos:
        if not es_sict_por_nombre(path):
            continue
        texto = open(path, encoding="utf-8").read()
        if not es_sict(texto):
            print(f"!!! {os.path.basename(path)} tiene nombre de SICT pero su contenido "
                  f"no valida como SICT; NO se recorta (seguridad).")
            continue
        nuevo, conservados = recortar(texto)
        faltan = ARTS_CONSERVAR - set(conservados)
        print(f"=== {os.path.basename(path)} (SICT) ===")
        print(f"    chars {len(texto)} -> {len(nuevo)} | articulos conservados: "
              f"{sorted(conservados, key=int)}")
        if faltan:
            print(f"    !!! ADVERTENCIA: no se hallaron los articulos {sorted(faltan, key=int)} "
                  f"(revisar headers del PDF)")
        if args.dry_run:
            print("    (dry-run: no se escribio)")
            continue
        open(path, "w", encoding="utf-8").write(nuevo)
        print("    escrito (recortado).")
        tocados += 1

    if tocados == 0 and not args.dry_run:
        print("No se hallo el _norm.txt del SICT (nada que recortar).")
    print("Listo.")


if __name__ == "__main__":
    main()
