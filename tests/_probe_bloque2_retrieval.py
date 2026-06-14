#!/usr/bin/env python
"""BLOQUE 2 — probe de RECUPERACION $0 (sin Haiku router). Llama buscar_con_router
con api_key='' => el router Haiku devuelve [], pero las redes DETERMINISTAS
(coloquial + BM25) si corren. Mide el PISO de recuperacion gratuito: que
articulos decisivos llegan al pool sin pagar el router."""
import os, sys
os.environ["TQDM_DISABLE"]="1"; os.environ["HF_HUB_DISABLE_PROGRESS_BARS"]="1"
ROOT="/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT); os.chdir(ROOT)
from router import retriever_router as rr

casos = {
 "Q1 perrito (Art.38 II c)": (
   "Iba manejando con mi perrito entre las piernas y me detuvo transito. Que sancion me corresponde?",
   {"38"}),
 "Q4 celular monopatin (Art.38 I d)": (
   "Mi hijo de 14 usaba el celular mientras manejaba su monopatin electrico no motorizado. Que sancion aplica?",
   {"38"}),
 "Q7 zona escolar +40% fotomulta (Art.9 V/VII)": (
   "Iba a 35 km/h en una zona escolar de 20, una fotomulta me capto rebasando mas del 40 por ciento. Que sancion y cuantos puntos?",
   {"9"}),
}

rr._cargar()
for nombre,(q,esp) in casos.items():
    items, meta = rr.buscar_con_router(q, api_key="", verbose=False)
    arts_pool = []
    for it in items:
        a = str(it.get("chunk",{}).get("articulo","")).strip()
        if a and a not in arts_pool:
            arts_pool.append(a)
    print("="*78)
    print(nombre)
    print(f"  router={meta.get('articulos_router')} coloquial={meta.get('articulos_coloquial')} bm25={meta.get('articulos_bm25_red')}")
    print(f"  POOL final (orden): {arts_pool}")
    for ae in sorted(esp):
        flag = "OK en pool" if ae in arts_pool else "AUSENTE (retrieval miss $0-net)"
        # rank del articulo en el pool
        rank = arts_pool.index(ae) if ae in arts_pool else None
        print(f"    Art {ae} decisivo -> {'pos '+str(rank) if rank is not None else 'NO'} [{flag}]")
print("\nNOTA: api_key='' => SIN router Haiku. Esto es el PISO gratis (coloquial+bm25).")
print("En prod el router Haiku SUMA articulos; este probe solo mide el piso determinista.")
