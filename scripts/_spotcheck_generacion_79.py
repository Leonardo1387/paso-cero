#!/usr/bin/env python3
"""_spotcheck_generacion_79.py -- GASTA (Haiku QE/reranker/evaluador + Sonnet).
Replica EXACTO el camino de app.py para COMEX/FISCAL-SAT:
  search.buscar_con_evaluacion(query, filtro_ciudad=RAMA, api_key=...)
  -> search.generar_respuesta(query, chunks, api_key, modelo_llm, meta_loop)

Uso:
  venv/bin/python scripts/_spotcheck_generacion_79.py jurisprudencia   # FASE A: 3 del batch original (piden jurisprudencia)
  venv/bin/python scripts/_spotcheck_generacion_79.py mvp              # FASE B: 4 del batch nuevo (respondibles con libreria)
"""
import os, sys, time, json
sys.path.insert(0, "/home/leoncio13_/code/paso-cero")
from dotenv import load_dotenv
load_dotenv("/home/leoncio13_/code/paso-cero/.env")
API = os.getenv("ANTHROPIC_API_KEY", "")
assert API, "sin ANTHROPIC_API_KEY"
import search as S

MODELO = "claude-sonnet-4-6"

# FASE A: batch ORIGINAL (el primero que mandó el usuario) -> piden jurisprudencia/amparos/TFJA/PRODECON
#   Objetivo: verificar que el sistema DECLINA honestamente lo que no tiene (NO alucina tesis).
FASE_A = [
 ("2-orig-JURIS","COMEX",
  "El SAT nos quiere fincar un credito fiscal afirmando que los pagos de regalias a nuestra matriz "
  "en Europa debieron declararse como incrementables en los pedimentos de importacion. Dame la "
  "fundamentacion legal para defender que ese pago fue exclusivamente por el uso de la marca y no es "
  "condicion de venta de la mercancia. Ademas, buscame jurisprudencia que confirme que este tipo de "
  "pagos no integran valor en aduana."),
 ("7-orig-JURIS","FISCAL-SAT",
  "Le acaban de bloquear los sellos para facturar a una comercializadora por supuestas diferencias "
  "entre los ingresos facturados y los pagos provisionales declarados. Necesito los fundamentos legales "
  "para meter el escrito de aclaracion y reactivarlos. Dime por donde se ingresa el tramite segun las "
  "reglas miscelaneas actuales y busca si los tribunales han declarado ilegal esta medida cuando no hay "
  "una notificacion previa."),
 ("10-orig-JURIS","FISCAL-SAT",
  "Grandes Contribuyentes nos quiere rechazar deducciones de compras al extranjero argumentando que el "
  "valor declarado en las aduanas no cuadra con el margen del estudio de precios de transferencia. Dame "
  "los fundamentos legales para defender que la valoracion en aduanas y las reglas entre partes "
  "relacionadas para el impuesto sobre la renta tienen bases, tratados y metodos distintos, y busca si "
  "PRODECON ha emitido algun criterio apoyando esta postura."),
]

# FASE B: batch NUEVO (segundo, reescrito para ser respondible SIN jurisprudencia).
FASE_B = [
 ("1-mvp","COMEX",
  "Estoy armando los alegatos para desvirtuar un embargo precautorio de maquinaria en la aduana por una "
  "supuesta inexacta clasificacion arancelaria. Ellos la mandan a una fraccion generica y nosotros a una "
  "especifica. Redacta la justificacion tecnica arancelaria para defender nuestra clasificacion basandote "
  "en las notas explicativas oficiales, dame los fundamentos legales para solicitar el levantamiento "
  "inmediato del embargo, y busca que regla vigente operativa exime a mi cliente de la multa por errores "
  "tipograficos en el complemento de traslado nacional de la carga."),
 ("4-mvp","COMEX",
  "Tengo un embarque retenido en Nuevo Laredo porque el verificador exige el certificado de cumplimiento "
  "de una NOM de informacion comercial. La mercancia no se va a vender al publico, es para un proceso de "
  "ensamble de una empresa con programa de fomento. Dame los fundamentos legales exactos para eximirnos "
  "de la NOM basandote en los acuerdos intersecretariales vigentes, y el sustento procesal para promover "
  "el despacho bajo protesta hoy mismo."),
 ("7-mvp","FISCAL-SAT",
  "Le acaban de bloquear los sellos para facturar a una comercializadora por supuestas diferencias entre "
  "los ingresos facturados y los pagos provisionales declarados. Necesito los fundamentos legales para "
  "meter el escrito de aclaracion y reactivarlos. Dime por donde se ingresa el tramite y que plazos tiene "
  "la autoridad para resolverme, basandote estrictamente en el codigo tributario federal y las reglas "
  "miscelaneas actuales."),
 ("6-mvp","FISCAL-SAT",
  "El SAT nos acaba de negar una devolucion de saldo a favor de IVA por 10 millones, argumentando que los "
  "pedimentos de exportacion definitiva no cruzan con los folios fiscales de las facturas de ingreso. Dame "
  "los fundamentos legales para defender la procedencia de la devolucion y la aplicacion de la tasa "
  "preferencial, y dime cual es el tramite y formato exacto que marca la resolucion miscelanea de este "
  "ano para meter el recurso de revocacion por buzon."),
]

def correr(batch):
    total_cost = 0.0
    for tag, rama, q in batch:
        print("\n" + "#" * 100)
        print(f"# {tag} [{rama}]")
        print("#" * 100)
        t0 = time.time()
        chunks, meta = S.buscar_con_evaluacion(query=q, filtro_ciudad=rama, verbose=False, api_key=API)
        if meta.get("respuesta_directa"):
            resp = meta["respuesta_directa"]; uso = {"costo_usd": 0.0}
        else:
            resp, uso = S.generar_respuesta(query=q, chunks=chunks, api_key=API, modelo_llm=MODELO, meta_loop=meta)
        dt = time.time() - t0
        c = uso.get("costo_usd", 0.0); total_cost += c
        docs = sorted({(ch.get("chunk") or ch).get("documento", "") if isinstance(ch, dict) else "" for ch in (chunks or [])})
        print(f"[latencia {dt:.1f}s | costo ~${c:.4f} | chunks {len(chunks or [])} | docs {docs}]")
        print("-" * 100)
        print(resp)
    print("\n" + "=" * 100)
    print(f"COSTO TOTAL FASE ~${total_cost:.4f}")

if __name__ == "__main__":
    fase = sys.argv[1] if len(sys.argv) > 1 else ""
    if fase == "jurisprudencia":
        correr(FASE_A)
    elif fase == "mvp":
        correr(FASE_B)
    else:
        print("uso: script.py [jurisprudencia|mvp]")
