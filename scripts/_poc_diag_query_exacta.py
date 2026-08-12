#!/usr/bin/env python3
"""_poc_diag_query_exacta.py — $0. Usa el TEXTO EXACTO del usuario (verbatim de
Streamlit) para ver que tesis recupera el pipeline $0. Si aqui salen las tesis
CORRECTAS pero en produccion salieron irrelevantes -> el culpable es el Step-Back
QE (Haiku) que solo corre con api_key real. Si aqui tambien salen irrelevantes
-> el culpable es el matching de la query cruda.
"""
import os, sys
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.environ["ANTHROPIC_API_KEY"] = ""
import search

def creg(it):
    return it.get("chunk", it) if isinstance(it, dict) else it

CASOS = [
    ("FISCAL-SAT",
     "Estoy redactando un amparo indirecto contra un embargo precautorio de cuentas bancarias realizado durante una visita domiciliaria. Con base en el CFF, su reglamento y las tesis o jurisprudencias del Tribunal Federal de Justicia Administrativa (TFJA) aplicables, que criterios demuestran que la autoridad violo el principio de excepcionalidad y proporcionalidad de esta medida?"),
    ("FISCAL-SAT",
     "Estoy preparando un recurso de revocacion por un credito fiscal donde el SAT rechazo nuestras deducciones alegando que el proveedor es un EFO. Con base en el Codigo Fiscal de la Federacion y citando explicitamente los criterios jurisprudenciales recientes de la SCJN o del TFJA sobre la materialidad de las operaciones, que pruebas documentales son indispensables para desvirtuar la presuncion del articulo 69-B?"),
]
for rama, q in CASOS:
    print("\n" + "="*100)
    print(f"RAMA={rama}")
    print(f"Q (verbatim usuario): {q[:80]}...")
    chunks, meta = search.buscar_con_evaluacion(q, top_k=12, filtro_ciudad=rama, api_key="", verbose=False)
    sel = search._seleccionar_chunks_para_generador(chunks, rama)
    print(f"  set final={len(sel)} chunks")
    print("  TESIS que ve el generador:")
    hay = False
    for it in sel:
        r = creg(it)
        if str(r.get("tipo","")).lower()=="tesis":
            hay = True
            rub = r.get("texto","")[:90].replace(chr(10)," ")
            print(f"      + {r.get('clave','')!r}")
            print(f"          {rub}")
    if not hay:
        print("      (ninguna tesis)")
    print("  ARTICULOS-LEY que ve el generador:")
    for it in sel:
        r = creg(it)
        if str(r.get("tipo","")).lower()!="tesis":
            print(f"      - {r.get('documento','')[:30]!r} art={r.get('articulo','')!r}")
print("\n" + "="*100)
