#!/usr/bin/env python3
# _run_q379_live.py — Corrida EN VIVO acotada a Q3/Q7/Q9 (las 3 que FIX D debe
# desbloquear). Mismo path real que _run_12_live.py (router -> generar_respuesta
# -> Sonnet), bypass cache. CUESTA Sonnet (~$0.07 las 3). Confirma E2E que el
# juez Haiku ya NO bloquea tras ampliar su ventana (_ctx_resumen [:12]/[:600]).
import os, sys, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); os.chdir(ROOT)

for line in (ROOT / ".env").read_text().splitlines():
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())

API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
assert API_KEY, "sin ANTHROPIC_API_KEY"

from router import retriever_router as rr
import search

FED = "CARRETERAS-FEDERAL"
QUERIES = [
    ("Q3", FED, "100 a 150 veces",
     "Llevaba mi autobús lleno con 40 pasajeros rumbo al aeropuerto. Me paré en una gasolinera de la vía federal a cargar diésel sin apagar el motor y con toda la gente arriba. La Guardia Nacional me levantó una infracción carísima. ¿De cuánto es la multa por cargar combustible así?"),
    ("Q7", FED, "5 a 10 veces",
     "Me andaba muchísimo del baño y me tuve que parar en el acotamiento de la carretera federal a orinar. Un elemento de la Guardia Nacional me cachó. ¿Hay alguna infracción por hacer del baño en la carretera?"),
    ("Q9", FED, "10 a 15 veces",
     "Había una manifestación bloqueando la autopista y por la desesperación le dejé pegado al claxon un buen rato, sonaba fuertísimo. La Guardia Nacional me levantó una infracción. ¿De cuánto es la multa por usar la bocina?"),
]

resultados = []
total_cost = 0.0

for qid, ciudad, monto_obj, query in QUERIES:
    print("=" * 100)
    print(f"{qid}  [{ciudad}]  monto_esperado='{monto_obj}'")
    print(f"  Q: {query}")
    try:
        chunks, meta = rr.buscar_con_router(query, api_key=API_KEY, ciudad=ciudad)
        arts = meta.get("articulos_router", [])
        respuesta, uso = search.generar_respuesta(
            query, chunks, api_key=API_KEY,
            modelo_llm="claude-sonnet-4-6", meta_loop=meta,
        )
    except Exception as e:
        print(f"  !! EXCEPCION: {type(e).__name__}: {e}")
        resultados.append((qid, "EXCEPCION", str(e), ""))
        continue

    bloqueado = bool(uso.get("guardrail_interceptado"))
    razon = uso.get("guardrail_razon") or ""
    metodo = uso.get("metodo") or ""
    cost = uso.get("costo_usd") or 0.0
    try:
        total_cost += float(cost)
    except Exception:
        pass

    monto_ok = monto_obj in (respuesta or "")
    print(f"  ARTICULOS router: {arts}")
    print(f"  BLOQUEADO: {bloqueado}  metodo={metodo!r}  razon={razon!r}")
    print(f"  monto '{monto_obj}' presente en respuesta: {monto_ok}")
    print(f"  --- RESPUESTA ---\n{respuesta}\n")
    resultados.append((qid, "BLOQUEADO" if bloqueado else "PASA", razon, "OK" if monto_ok else "FALTA-MONTO"))

print("\n" + "#" * 100)
print("VEREDICTO  (objetivo FIX D: las 3 deben PASAR con su monto correcto)")
print("#" * 100)
for qid, estado, razon, monto in resultados:
    rz = f" :: {razon}" if razon else ""
    print(f"  {qid:4} {estado:10} monto={monto}{rz}")
print(f"\nCOSTO TOTAL Sonnet (sumado de uso): ${total_cost:.4f} USD (aprox; no incluye Haiku router/juez)")
