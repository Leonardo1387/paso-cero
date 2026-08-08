#!/usr/bin/env python3
"""_poc_comex_ruido_laboral.py — $0. Inspecciona la tesis PR.P.T.CS. J/22 L que
ocupa un slot de CUOTA en COMEX con la query real del usuario, para juzgar si es
ruido (laboral, off-topic) o relevante. Vuelca rubro/texto. No gasta. No toca prod.
"""
import os, sys
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.environ["ANTHROPIC_API_KEY"] = ""
import search

RAMA = "COMEX"
Q = "Estoy en auditoria preventiva para una maquiladora con retornos fuera de tiempo, proxima a renovar su Certificacion IVA/IEPS. Con base en la Ley Aduanera, el Anexo 24 y los criterios de los tribunales colegiados sobre la cancelacion de programas de fomento, cuales son las causales exactas de cancelacion y como me defiendo legalmente antes del inicio de facultades?"

tesis = search._recuperar_tesis_juris(RAMA, Q)
print(f"_recuperar_tesis_juris con query REAL del usuario -> {len(tesis)} tesis:\n")
for t in tesis:
    r = t["chunk"]
    clave = r.get("clave", r.get("documento", ""))
    materia = r.get("materia", "")
    txt = r.get("texto", "").replace("\n", " ")
    print(f"#{t['rank']} score={t['score']:.4f} clave={clave!r} materia={materia!r}")
    print(f"    {txt[:260]}\n")
