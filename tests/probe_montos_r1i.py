#!/usr/bin/env python3
"""$0: no-regresion de montos tras el lookbehind R1i (casos Q3/Q6 historicos)."""
import sys
sys.path.insert(0, "/home/leoncio13_/code/paso-cero")
from dotenv import load_dotenv
load_dotenv("/home/leoncio13_/code/paso-cero/.env")
from search import _normalizar_montos

fallos = []
# Rangos reales DEBEN colapsarse (comportamiento historico FIX B).
for entrada, debe_contener in [
    ("multa de 100-150 veces la cuota diaria", "100 a 150 veces"),
    ("sancion de 200–300 UMA", "200 a 300"),            # en-dash
    ("rango 50—75 dias", "50 a 75"),                     # em-dash
    ("100 - 150 unidades", "100 a 150"),                 # con espacios
    ("veces la cuota diaria", "veces"),                  # cuota->veces
]:
    got = _normalizar_montos(entrada)
    if debe_contener not in got:
        fallos.append(f"montos({entrada!r})={got!r} no contiene {debe_contener!r}")

# IDs compuestos NO deben tocarse.
for entrada in ["NOM035STPS2018-5.3", "TMEC4-4.5", "RGCE-7.1.2", "IMMEX-s19", "art. 13-A"]:
    got = _normalizar_montos(entrada)
    if entrada not in got:
        fallos.append(f"montos({entrada!r})={got!r} DESTRUYO el ID")

# Fracciones con guion pegadas a palabra: '123-A' constitucional.
got = _normalizar_montos("articulo 123-A apartado A")
if "123-A" not in got:
    fallos.append(f"montos('123-A')={got!r} destruyo fraccion")

if fallos:
    print("PROBE MONTOS: FALLO")
    for f in fallos: print("  -", f)
    sys.exit(1)
print("PROBE MONTOS R1i: OK — rangos reales colapsan, IDs compuestos intactos")
