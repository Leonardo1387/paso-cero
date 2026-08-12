#!/usr/bin/env python3
"""_poc_diag_tesis_sobrevive.py — $0. Corre el pipeline COMPLETO de retrieval
(buscar_con_evaluacion, api_key="") para las 3 queries reales y verifica si
algun chunk tipo=tesis SOBREVIVE en el set final que iria al generador.
Tambien aplica _seleccionar_chunks_para_generador manualmente para ver el
corte real que ve el Sonnet.
"""
import os, sys
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.environ["ANTHROPIC_API_KEY"] = ""
import search

def creg(it):
    return it.get("chunk", it) if isinstance(it, dict) else it

CASOS = [
    ("FISCAL-SAT", "Con base en el CFF y tesis del TFJA, embargo precautorio de cuentas bancarias en visita domiciliaria: criterios de excepcionalidad y proporcionalidad para amparo indirecto"),
    ("FISCAL-SAT", "recurso de revocacion 69-B EFO: que pruebas documentales desvirtuan la presuncion, criterios SCJN TFJA materialidad de las operaciones"),
    ("COMEX", "auditoria maquiladora Certificacion IVA IEPS: causales de cancelacion, Anexo 24, retornos fuera de tiempo, tribunales colegiados cancelacion programas de fomento"),
]
for rama, q in CASOS:
    print("\n" + "="*100)
    print(f"RAMA={rama}")
    print(f"Q: {q[:85]}...")
    chunks, meta = search.buscar_con_evaluacion(q, top_k=12, filtro_ciudad=rama, api_key="", verbose=False)
    n_tesis = sum(1 for it in chunks if str(creg(it).get("tipo","")).lower()=="tesis")
    print(f"  chunks devueltos={len(chunks)}   de ellos tipo=tesis: {n_tesis}")
    # aplicar el selector del generador
    sel = search._seleccionar_chunks_para_generador(chunks, rama)
    n_tesis_sel = sum(1 for it in sel if str(creg(it).get("tipo","")).lower()=="tesis")
    print(f"  tras _seleccionar_chunks_para_generador: {len(sel)} chunks, tipo=tesis: {n_tesis_sel}")
    print("  claves de tesis presentes en set final:")
    for it in sel:
        r = creg(it)
        if str(r.get("tipo","")).lower()=="tesis":
            print(f"      + {r.get('clave', r.get('articulo',''))!r}")
    if n_tesis_sel == 0:
        print("  >>> NINGUNA TESIS llega al generador -> por eso responde 'no hay tesis en fragmentos'")
print("\n" + "="*100)
