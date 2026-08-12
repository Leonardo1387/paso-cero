#!/usr/bin/env python3
"""_poc_diag_contenido_tesis.py — $0. Inspecciona el CONTENIDO REAL del chunk de tesis
que SI se recupera dentro de CUOTA pero que el generador reporto como ausente.
Pregunta clave: el chunk trae el CUERPO de la tesis (texto util) o solo la clave vacia?
Tambien mide cuanto texto tiene, y que campos existen.
"""
import os, sys
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.environ["ANTHROPIC_API_KEY"] = ""
import search

CASOS = [
    ("FISCAL-SAT", "embargo precautorio de cuentas bancarias visita domiciliaria excepcionalidad proporcionalidad amparo indirecto"),
    ("FISCAL-SAT", "materialidad de las operaciones pruebas para desvirtuar presuncion articulo 69-B EFO deducciones"),
]
for rama, q in CASOS:
    print("\n" + "="*100)
    print(f"RAMA={rama}  Q={q[:70]}...")
    tesis = search._recuperar_tesis_juris(rama, q)
    for t in tesis[:2]:
        reg = t["chunk"]
        print("-"*100)
        print(f"tesis#{t['rank']}  CAMPOS DISPONIBLES: {sorted(reg.keys())}")
        for campo in ("clave","rubro","documento","tipo","articulo","contexto_global"):
            v = reg.get(campo, "<AUSENTE>")
            print(f"  {campo:16s} = {str(v)[:80]!r}")
        txt = reg.get("texto","")
        print(f"  texto  (len={len(txt)}):")
        print("    " + txt[:600].replace("\n"," ⏎ "))
print("\n" + "="*100)
