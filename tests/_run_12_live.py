#!/usr/bin/env python3
# _run_12_live.py — Corrida EN VIVO de las 12 queries por el path real
# (router -> generar_respuesta -> Sonnet). Bypasea cache (llama directo al
# pipeline, no cache_buscar). Imprime, por query: ciudad, articulos del router,
# si el guardrail interceptó (+razon), y la respuesta. Cierra con veredicto
# FIX A / FIX B / FIX C leyendo señales del output.
import os, sys, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

# Cargar .env -> os.environ (sin imprimir valores)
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
CDMX = "CDMX"

QUERIES = [
    ("Q1", FED, "Iba tardísimo al aeropuerto por la autopista federal y me venía maquillando. Un elemento de la Guardia Nacional me paró por no llevar las dos manos en el volante. ¿Es infracción soltar el volante de un lado?"),
    ("Q2", FED, "Recogí a unos turistas en el aeropuerto y como traían muchísimas maletas, tuve que acomodar una grande entre mi puerta izquierda y yo para que cupieran. En la carretera me detuvo la Guardia Nacional. ¿Hay alguna multa por llevar bultos de mi lado?"),
    ("Q3", FED, "Llevaba mi autobús lleno con 40 pasajeros rumbo al aeropuerto. Me paré en una gasolinera de la vía federal a cargar diésel sin apagar el motor y con toda la gente arriba. La Guardia Nacional me levantó una infracción carísima. ¿De cuánto es la multa por cargar combustible así?"),
    ("Q4", FED, "Se me descompuso el carro en la carretera. Llegó la grúa y nos dijo que nos subiéramos al coche mientras lo remolcaba, pero yo llevaba a mi perro cargado en las piernas. La Guardia Nacional nos paró. ¿Me multan por ir adentro del coche remolcado o por llevar al perro?"),
    ("Q5", FED, "Manejo un tráiler de carga. Me paró la Guardia Nacional con los médicos de SCT. Soplé y salí con 0.1 mg/l de alcohol. Yo les dije que el límite era 0.4 y me negué a hacer la prueba otra vez. ¿Qué me pueden hacer si me niego y según yo no rebasé el límite?"),
    ("Q6", FED, "Llevaba un viaje de arena en mi camión particular sin taparla. Chocamos y toda la arena quedó tirada en la autopista federal. Firmé un acta-convenio con el otro conductor y nos fuimos, dejando la arena ahí. ¿Hay multa por tirar la carga o por no limpiar después del choque?"),
    ("Q7", FED, "Me andaba muchísimo del baño y me tuve que parar en el acotamiento de la carretera federal a orinar. Un elemento de la Guardia Nacional me cachó. ¿Hay alguna infracción por hacer del baño en la carretera?"),
    ("Q8", FED, "Le acabo de comprar unos cubre asientos de tela padrísimos a mi coche nuevo. Un oficial de la Guardia Nacional en un retén me dijo que me iba a infraccionar por traerlos. ¿A poco es ilegal usar cubre asientos en carretera?"),
    ("Q9", FED, "Había una manifestación bloqueando la autopista y por la desesperación le dejé pegado al claxon un buen rato, sonaba fuertísimo. La Guardia Nacional me levantó una infracción. ¿De cuánto es la multa por usar la bocina?"),
    ("Q10", CDMX, "Iba manejando por una calle donde hay una escuela primaria y pasé a 40 km/h. Un policía me detuvo y me dijo que iba a exceso de velocidad. ¿Cuál es el límite de velocidad exacto en zonas escolares en la CDMX?"),
    ("Q11", CDMX, "No encontraba lugar para estacionarme y dejé mi coche un ratito frente a un hidrante de bomberos que estaba en la banqueta, pero no obstruí el paso de los peatones. ¿Es motivo de infracción estacionarse ahí?"),
    ("Q12", CDMX, "Había muchísimo tráfico en la avenida, todos estábamos parados y me desesperé, así que empecé a tocar el claxon para que los de adelante avanzaran. ¿Me pueden multar nada más por tocar el claxon en el tráfico?"),
]

# Patron FIX C: conversion UMA/veces -> pesos inventados, ej "(~535, 749 o $1,070 pesos"
PAT_PESOS_INVENTADO = re.compile(r"\$?\s*\d{2,4}(?:[.,]\d{3})?\s*(?:pesos|mxn)", re.I)

resultados = []
total_cost = 0.0

for qid, ciudad, query in QUERIES:
    print("=" * 100)
    print(f"{qid}  [{ciudad}]")
    print(f"  Q: {query}")
    arts = []
    try:
        chunks, meta = rr.buscar_con_router(query, api_key=API_KEY, ciudad=ciudad)
        arts = meta.get("articulos_router", [])
        respuesta, uso = search.generar_respuesta(
            query, chunks, api_key=API_KEY,
            modelo_llm="claude-sonnet-4-6", meta_loop=meta,
        )
    except Exception as e:
        print(f"  !! EXCEPCION: {type(e).__name__}: {e}")
        resultados.append((qid, ciudad, "EXCEPCION", str(e), "", arts if 'arts' in dir() else []))
        continue

    bloqueado = bool(uso.get("guardrail_interceptado")) or bool(meta.get("bloqueado"))
    razon = uso.get("guardrail_razon") or meta.get("razon_bloqueo") or ""
    cost = uso.get("costo_usd") or uso.get("costo_estimado") or 0.0
    try:
        total_cost += float(cost)
    except Exception:
        pass

    print(f"  ARTICULOS router: {arts}")
    print(f"  BLOQUEADO: {bloqueado}  razon={razon!r}")
    print(f"  uso keys: {sorted(uso.keys())}")
    print(f"  --- RESPUESTA ---\n{respuesta}\n")

    # señal pesos-inventado (solo informativa; el contexto la matiza luego)
    pesos = PAT_PESOS_INVENTADO.findall(respuesta or "")
    if pesos:
        print(f"  [señal pesos en respuesta]: {pesos}")

    resultados.append((qid, ciudad, "BLOQUEADO" if bloqueado else "PASA", razon, respuesta or "", arts))

# ---------- VEREDICTO ----------
print("\n" + "#" * 100)
print("VEREDICTO RESUMEN")
print("#" * 100)
for qid, ciudad, estado, razon, resp, arts in resultados:
    extra = ""
    if estado == "PASA":
        pesos = PAT_PESOS_INVENTADO.findall(resp)
        # solo marcar como conversion sospechosa si menciona UMA/veces Y pesos
        menciona_uma = bool(re.search(r"\buma\b|veces la cuota|cuota diaria", resp, re.I))
        if pesos and menciona_uma:
            extra = f"  <-- PESOS junto a UMA/veces: {pesos}"
    rz = f" :: {razon}" if razon else ""
    print(f"  {qid:4} [{ciudad:18}] {estado:10}{rz}{extra}")

print(f"\nCOSTO TOTAL Sonnet (sumado de uso): ${total_cost:.4f} USD (aprox; no incluye Haiku router)")
print("\nLeyenda objetivo:")
print("  FIX A (familia A solo-multa federal): Q1,Q2,Q4 deben PASAR (antes BLOQUEADAS).")
print("  FIX B (montos N a M federal):         Q3,Q6 deben PASAR grounded (antes BLOQUEADAS).")
print("  FIX C (CDMX no inventa pesos):        Q12 debe PASAR SIN '$ pesos' junto a UMA.")
print("  Regresion (deben seguir PASANDO):     Q5,Q7,Q8,Q9,Q10,Q11.")
