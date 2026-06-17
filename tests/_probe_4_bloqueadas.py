#!/usr/bin/env python3
# _probe_4_bloqueadas.py — $0 (solo router Haiku ~$0.0004 total, sin Sonnet).
# Para cada una de las 4 federales bloqueadas, re-corre el RETRIEVER y reconstruye
# EXACTAMENTE el _ctx_resumen que ve el juez Haiku (chunks[:6], texto[:300]).
# Decide: FALSO POSITIVO del juez (monto SI esta en pool pero NO visible) vs
# HUECO de recuperacion (monto NO esta en pool) vs corpus truncado.
import os, sys, json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
for line in (ROOT/".env").read_text().splitlines():
    line=line.strip()
    if line and not line.startswith("#") and "=" in line:
        k,v=line.split("=",1); os.environ.setdefault(k.strip(), v.strip())
API=os.environ.get("ANTHROPIC_API_KEY","")
from router import retriever_router as rr

CASES = [
    ("Q2","CARRETERAS-FEDERAL","72","20 a 25 veces",
     "Recogí a unos turistas en el aeropuerto y como traían muchísimas maletas, tuve que acomodar una grande entre mi puerta izquierda y yo para que cupieran. En la carretera me detuvo la Guardia Nacional. ¿Hay alguna multa por llevar bultos de mi lado?"),
    ("Q3","CARRETERAS-FEDERAL","73","100 a 150 veces",
     "Llevaba mi autobús lleno con 40 pasajeros rumbo al aeropuerto. Me paré en una gasolinera de la vía federal a cargar diésel sin apagar el motor y con toda la gente arriba. La Guardia Nacional me levantó una infracción carísima. ¿De cuánto es la multa por cargar combustible así?"),
    ("Q7","CARRETERAS-FEDERAL","94","5 a 10 veces",
     "Me andaba muchísimo del baño y me tuve que parar en el acotamiento de la carretera federal a orinar. Un elemento de la Guardia Nacional me cachó. ¿Hay alguna infracción por hacer del baño en la carretera?"),
    ("Q9","CARRETERAS-FEDERAL","100","10 a 15 veces",
     "Había una manifestación bloqueando la autopista y por la desesperación le dejé pegado al claxon un buen rato, sonaba fuertísimo. La Guardia Nacional me levantó una infracción. ¿De cuánto es la multa por usar la bocina?"),
]

for qid, ciudad, art_obj, monto_obj, query in CASES:
    print("="*90)
    chunks, meta = rr.buscar_con_router(query, api_key=API, ciudad=ciudad)
    arts_router = meta.get("articulos_router", [])
    ctx_resumen = "\n".join(
        f"[{i+1}] Art.{c.get('chunk',{}).get('articulo','?')}: " + c.get("chunk",{}).get("texto","")[:600].replace("\n"," ")
        for i,c in enumerate(chunks[:12])
    )
    posiciones = [i+1 for i,c in enumerate(chunks) if str(c.get("chunk",{}).get("articulo",""))==art_obj]
    en_top6 = any(p<=12 for p in posiciones)
    monto_en_resumen = monto_obj in ctx_resumen
    monto_en_pool=False; pos_monto=[]
    for i,c in enumerate(chunks):
        t=c.get("chunk",{}).get("texto","")
        if monto_obj in t:
            monto_en_pool=True
            pos_monto.append((i+1,str(c.get('chunk',{}).get('articulo','')), "<=300" if t.find(monto_obj)<300 else ">300char"))
    # Veredicto
    if not monto_en_pool:
        diag="HUECO RECUPERACION o CORPUS: monto no llega en NINGUN chunk"
    elif monto_en_pool and not monto_en_resumen:
        diag="FALSO POSITIVO JUEZ: monto SI en pool pero NO visible (chunk>6 o offset>300)"
    else:
        diag="monto VISIBLE al juez -> bloqueo por OTRA razon (revisar manualmente)"
    print(f"{qid} [{ciudad}] objetivo=Art.{art_obj} monto='{monto_obj}'")
    print(f"  router arts: {arts_router}  | total chunks: {len(chunks)}")
    print(f"  Art.{art_obj} en posiciones: {posiciones}  en_top6={en_top6}")
    print(f"  monto en POOL: {monto_en_pool}  detalle(pos,art,offset): {pos_monto}")
    print(f"  monto VISIBLE para Haiku (chunks[:6],txt[:300]): {monto_en_resumen}")
    print(f"  >>> DIAGNOSTICO: {diag}")
    print(f"  --- _ctx_resumen REAL que vio Haiku ---")
    print("  " + ctx_resumen.replace("\n","\n  ")[:1500])
