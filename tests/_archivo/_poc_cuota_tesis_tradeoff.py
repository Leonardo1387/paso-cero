#!/usr/bin/env python3
"""_poc_cuota_tesis_tradeoff.py — $0. Mide el trade-off de subir CUOTA_TESIS
(2->3->4) sobre el set final de las 2 queries FISCAL (riesgo: desplazar LEY) y
la query COMEX (objetivo: meter PR.A.C.CN. J/24 A). Path determinista api_key=""
(el mismo que produccion usa para tesis tras FIX #25). No gasta API. No toca prod.
"""
import os, sys
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.environ["ANTHROPIC_API_KEY"] = ""
import search

def creg(it):
    return it.get("chunk", it) if isinstance(it, dict) else it

CASOS = [
    ("FISCAL-SAT", "Estoy redactando un amparo indirecto contra un embargo precautorio de cuentas bancarias realizado durante una visita domiciliaria. Con base en el CFF, su reglamento y las tesis o jurisprudencias del Tribunal Federal de Justicia Administrativa (TFJA) aplicables, que criterios demuestran que la autoridad violo el principio de excepcionalidad y proporcionalidad de esta medida?"),
    ("FISCAL-SAT", "Estoy preparando un recurso de revocacion por un credito fiscal donde el SAT rechazo nuestras deducciones alegando que el proveedor es un EFO. Con base en el Codigo Fiscal de la Federacion y citando explicitamente los criterios jurisprudenciales recientes de la SCJN o del TFJA sobre la materialidad de las operaciones, que pruebas documentales son indispensables para desvirtuar la presuncion del articulo 69-B?"),
    ("COMEX", "Estoy en auditoria preventiva para una maquiladora con retornos fuera de tiempo, proxima a renovar su Certificacion IVA/IEPS. Con base en la Ley Aduanera, el Anexo 24 y los criterios de los tribunales colegiados sobre la cancelacion de programas de fomento, cuales son las causales exactas de cancelacion y como me defiendo legalmente antes del inicio de facultades?"),
]

def resumen_set(rama, q):
    chunks, _ = search.buscar_con_evaluacion(q, top_k=12, filtro_ciudad=rama, api_key="", verbose=False)
    sel = search._seleccionar_chunks_para_generador(chunks, rama)
    tesis, ley = [], []
    for it in sel:
        r = creg(it)
        if str(r.get("tipo", "")).lower() == "tesis":
            tesis.append(r.get("clave", ""))
        else:
            ley.append(f"{r.get('documento','')[:22]}|{r.get('articulo','')}")
    return len(sel), tesis, ley

for cuota in (2, 3, 4):
    search.CUOTA_TESIS = cuota
    print("\n" + "#" * 100)
    print(f"### CUOTA_TESIS = {cuota}")
    for rama, q in CASOS:
        n, tesis, ley = resumen_set(rama, q)
        print(f"\n[{rama}] set_final={n}  | tesis={len(tesis)} ley={len(ley)}")
        print(f"   TESIS: {tesis}")
        print(f"   LEY  : {ley}")
