#!/usr/bin/env python3
"""
_preprocess_romano.py - SOLUCION REUSABLE "NUMEROS ROMANOS / MANUAL-TABLA".
================================================================================
PROBLEMA QUE RESUELVE (descubierto en Zapopan, HANDOFF #41):
  El chunker de pipeline.py (chunking_legal_semantico_v2) corta por headers
  "Articulo N" a inicio de linea. Si un PDF NO esta estructurado por articulos
  sino por SECCIONES ROMANAS (I. GLOSARIO, VII. ATRIBUCIONES...) y/o TABLAS de
  funciones (Manual de Organizacion que transcribe articulos como columnas),
  el doc suele traer solo 2-3 lineas sueltas "Articulo N" que son CITAS a otros
  reglamentos. v2 ancla en la primera y DESCARTA todo el texto anterior.
  Resultado real Zapopan: 21 chunks / 42K chars de un PDF de 112K (se perdio 65%).

LA SOLUCION ($0, sin tocar pipeline.py):
  De-anclar esos falsos headers "Articulo N" -> el chunker v2 encuentra 0
  articulos y cae al fallback por PAGINA (marcadores "--- Pagina N ---"), que
  cubre el 100% del documento. Con Zapopan: 21 -> 162 chunks, todo el vocabulario
  sustantivo presente (parabrisas, boleta, guardian, inmovilizador, acomodador,
  parquimetro, deposito, RMTSVMZJ/RAPMZJ/RRFOUGVMZJ).

  El de-anclaje solo antepone "ref. " a la linea (ej. "ref. Articulo 81..."),
  lo cual ademas es SEMANTICAMENTE CORRECTO: esas lineas son referencias a
  articulos de OTROS ordenamientos, no articulos operativos del propio doc.
  El texto legal sustantivo (las tablas de funciones) queda intacto.

CUANDO SE APLICA:
  - AUTO (default): solo si el doc es "patologico" -> <=UMBRAL_ARTS headers de
    articulo Y ratio > UMBRAL_CHARS_POR_ART chars por header. Un reglamento
    normal (CDMX, GDL, Federal) tiene cientos de "Articulo N.-" y NUNCA dispara.
  - --force: de-ancla siempre (para docs que sabes que son manual-tabla/romano).

USO:
  Se corre ENTRE fase 4 (normalizar) y fase 5 (chunk) del pipeline, sobre el
  _norm.txt del doc aislado en 03-clean-normalize/output/normalized/txt/.
  Idempotente (no re-prefija si ya tiene "ref. ").

  venv/bin/python scripts/_preprocess_romano.py            # auto-detect
  venv/bin/python scripts/_preprocess_romano.py --force    # forzar
  venv/bin/python scripts/_preprocess_romano.py --dry-run  # solo diagnostica
================================================================================
"""
import argparse
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NORM_DIR = os.path.join(ROOT, "03-clean-normalize/output/normalized/txt")

# Umbrales del auto-detector. Un doc es "manual-tabla/romano" si tiene POCOS
# headers de articulo linea-inicio para su tamano.
UMBRAL_ARTS = 8            # <= 8 headers "Articulo N" a inicio de linea
UMBRAL_CHARS_POR_ART = 8000  # y > 8000 chars por header (muy disperso)

# Anclaje que usa el chunker v2 (debe coincidir con pipeline.py::pat_art).
PAT_ART_HEADER = re.compile(r"(?im)^(Art(?:i|í)culo\s+\d+[A-Za-z]?)")
PAT_PAGINA = re.compile(r"(?im)^---\s*Pagina\s+\d+\s*---\s*$")
# No re-prefijar lineas ya de-ancladas.
PAT_YA_DEANCLADA = re.compile(r"(?im)^ref\.\s+Art(?:i|í)culo")


def diagnosticar(texto: str):
    headers = PAT_ART_HEADER.findall(texto)
    n_art = len(headers)
    n_pag = len(PAT_PAGINA.findall(texto))
    chars = len(texto)
    ratio = chars // max(n_art, 1)
    patologico = (n_art <= UMBRAL_ARTS) and (ratio > UMBRAL_CHARS_POR_ART)
    return {
        "chars": chars,
        "headers_articulo": n_art,
        "marcadores_pagina": n_pag,
        "chars_por_header": ratio,
        "patologico": patologico,
    }


def de_anclar(texto: str) -> str:
    """Antepone 'ref. ' a los headers 'Articulo N' a inicio de linea (idempotente)."""
    def repl(m):
        return "ref. " + m.group(1)
    # Evitar doble-prefijo: primero comprobamos que la linea no este ya de-anclada.
    lineas = texto.splitlines(keepends=True)
    out = []
    for ln in lineas:
        if PAT_YA_DEANCLADA.match(ln):
            out.append(ln)
        else:
            out.append(PAT_ART_HEADER.sub(lambda m: "ref. " + m.group(1), ln))
    return "".join(out)


def main():
    ap = argparse.ArgumentParser(description="Preprocesa docs romano/manual-tabla para el chunker.")
    ap.add_argument("--force", action="store_true", help="De-anclar siempre, sin auto-detect.")
    ap.add_argument("--dry-run", action="store_true", help="Solo diagnosticar, no escribir.")
    ap.add_argument("--file", type=str, default="", help="Ruta a un _norm.txt especifico (default: todos).")
    args = ap.parse_args()

    if args.file:
        archivos = [args.file]
    else:
        archivos = sorted(glob.glob(os.path.join(NORM_DIR, "*_norm.txt")))

    if not archivos:
        print("!!! No hay _norm.txt en", NORM_DIR, "(corre fases 1-4 primero)")
        sys.exit(1)

    cambiados = 0
    for path in archivos:
        with open(path, encoding="utf-8") as f:
            texto = f.read()
        diag = diagnosticar(texto)
        nombre = os.path.basename(path)
        print(f"\n=== {nombre} ===")
        print(f"    chars={diag['chars']}  headers_articulo={diag['headers_articulo']}  "
              f"marcadores_pagina={diag['marcadores_pagina']}  "
              f"chars/header={diag['chars_por_header']}  patologico={diag['patologico']}")

        aplicar = args.force or diag["patologico"]
        if not aplicar:
            print("    -> NO se de-ancla (parece reglamento por-articulo normal). Sin cambios.")
            continue
        if diag["marcadores_pagina"] == 0:
            print("    !!! ADVERTENCIA: no hay marcadores '--- Pagina N ---'. El fallback por "
                  "pagina no cortara; el doc caeria a un solo chunk recursivo. Revisar fase 3.")

        nuevo = de_anclar(texto)
        n_antes = len(PAT_ART_HEADER.findall(texto))
        n_despues = len(PAT_ART_HEADER.findall(nuevo))
        print(f"    -> DE-ANCLANDO ({'--force' if args.force else 'auto'}): "
              f"headers {n_antes} -> {n_despues} (v2 caera al fallback por pagina)")
        if args.dry_run:
            print("    (dry-run: no se escribio)")
            continue
        with open(path, "w", encoding="utf-8") as f:
            f.write(nuevo)
        print("    escrito.")
        cambiados += 1

    print(f"\nListo. Archivos de-anclados: {cambiados}")


if __name__ == "__main__":
    main()
