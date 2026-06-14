#!/usr/bin/env python3
"""
validar_router_coloquial.py — Prueba de ESTRÉS de lenguaje (voz/STT).

OBJETIVO:
  Validar que el router aguanta el lenguaje REAL que saldra del microfono
  cuando integremos Whisper (STT): jerga mexicana de calle, sin acentos, sin
  puntuacion, frases corridas con muletillas, errores foneticos.

DISENO (experimento controlado):
  Reusa los MISMOS 10 escenarios legales ya auditados en validar_router_10.py
  (ground truth impecable confirmado por el experto), pero MUTA SOLO el lenguaje
  a extremo-coloquial + estilo-STT. Asi se aisla UNA variable: la robustez del
  router al fraseo. Mismo resultado esperado, input radicalmente distinto.
    - 10/10 PASS  -> el router es a prueba de calle, listo para voz.
    - algun FAIL  -> sabemos EXACTAMENTE que frase lo rompio, sin re-auditar ley.

PRESUPUESTO:
  Consume PRESUPUESTO B (API por-query: Haiku router + Sonnet). ~$0.15 las 12.
  La corres TU. Salida TERSA a pantalla; log verboso a
  router/_ultimo_run_coloquial.txt (no contamina el contexto del agente).

EDITABLE:
  Tu conoces la jerga real de tus clientes mejor que nadie. Agrega/ajusta frases
  en CASOS_COLOQUIALES. El campo art_ok/frac_ok/uma_ok NO se cambia: es el mismo
  ground truth legal validado (solo cambia 'q', el lenguaje de entrada).

USO:
  source venv/bin/activate
  python router/validar_router_coloquial.py
"""
import os
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
if str(Path(__file__).parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
load_dotenv(BASE_DIR / ".env")

import search as search_mod
from router import retriever_router
# Reusa el evaluador YA probado del harness original (DRY: misma logica de PASS/FAIL)
from validar_router_10 import evaluar

API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
LOG = BASE_DIR / "router" / "_ultimo_run_coloquial.txt"

# ---------------------------------------------------------------------------
# 12 MUTACIONES extremo-coloquiales / estilo-STT de los escenarios validados.
# art_ok / frac_ok / uma_ok = MISMO ground truth legal auditado (NO cambiar).
# Solo cambia 'q' (lo que diria un conductor en panico hablandole al microfono).
# ---------------------------------------------------------------------------
CASOS_COLOQUIALES = [
    {   # corralon -> Art.30/67
        "q": "oyes me pare nomas tantito frente a un zaguan y cuando volvi ya no estaba mi nave los del corralon se la jalaron que onda",
        "art_ok": ["30", "67"], "frac_ok": [], "uma_ok": "",
        "nota": "STT: 'nave'=auto, 'se la jalaron', sin acentos/puntuacion.",
    },
    {   # polarizado -> Art.43
        "q": "este traigo los vidrios bien negros polarizados y un tira me marco el alto cuanto me va a costar la broma",
        "art_ok": ["43"], "frac_ok": [], "uma_ok": "",
        "nota": "Jerga: 'tira'=policia, 'la broma'=la multa.",
    },
    {   # nino moto -> Art.38
        "q": "subi a mi morrito de 5 años a la moto nomas a la vuelta sin casco eso se puede o me multan",
        "art_ok": ["38"], "frac_ok": [], "uma_ok": "",
        "nota": "Jerga: 'morrito'=nino chico. Trampa del distractor Art.37 (bici).",
    },
    {   # claxon -> Art.43
        "q": "le adapte un claxon bien escandaloso a mi troca pa que truene gacho eso me cuesta multa o no",
        "art_ok": ["43"], "frac_ok": [], "uma_ok": "",
        "nota": "Jerga norteña: 'troca'=camioneta, 'truene gacho'.",
    },
    {   # peaton -> Art.6
        "q": "no me fije y no le di el paso a un senor que iba cruzando en una esquina que ni semaforo tenia que dice el reglamento",
        "art_ok": ["6", "10"], "frac_ok": [], "uma_ok": "",
        "nota": "Sin acento en 'senor'; concepto enterrado 'ni semaforo tenia'.",
    },
    {   # whatsapp -> Art.6/38
        "q": "iba contestando un wasap rapidito y me cacho el oficial neta cuanto es la multa por eso",
        "art_ok": ["6", "38"], "frac_ok": [], "uma_ok": "",
        "nota": "Jerga: 'wasap', 'me cacho', 'neta'.",
    },
    {   # alcohol -> Art.50/52
        "q": "me soplaron en el alcoholimetro y marco cero punto nueve me van a meter al bote o que sigue",
        "art_ok": ["50", "52"], "frac_ok": [], "uma_ok": "",
        "nota": "'me soplaron', 'al bote'=arresto; numero escrito en palabras.",
    },
    {   # alto rojo -> Art.10 (el caso del truncado, FIX 1)
        "q": "me vole un alto la luz estaba en rojo y pos no alcance a frenar cuantos puntos me bajan y la multa",
        "art_ok": ["10"], "frac_ok": ["VI"], "uma_ok": "10, 15 o 20",
        "nota": "'me vole un alto'; valida que la multa tardia (FIX 1) sigue llegando.",
    },
    {   # velocidad -> Art.9
        "q": "me multaron por ir a ochenta donde segun ellos el limite era cincuenta esa procede o me estan viendo la cara",
        "art_ok": ["9"], "frac_ok": [], "uma_ok": "",
        "nota": "Numeros en palabras (STT real), tono de reclamo.",
    },
    {   # doble fila -> Art.30 XII
        "q": "deje la nave en doble fila tantito mientras bajaba algo y me llego el del infraccion eso es valido",
        "art_ok": ["30"], "frac_ok": ["XII"], "uma_ok": "10, 15 o 20",
        "nota": "Precision de fraccion bajo lenguaje vago.",
    },
    {   # EXTRA reten alcohol -> Art.50/52 (STT puro, muletillas)
        "q": "este eh me pararon en un reten de esos del conduce sin alcohol y pos si me habia echado unas chelas que me va a pasar",
        "art_ok": ["50", "52"], "frac_ok": [], "uma_ok": "",
        "nota": "STT puro: muletillas 'este eh', 'chelas'=cervezas, reten.",
    },
    {   # EXTRA corralon con mordida -> Art.30/67 (multi-intent)
        "q": "el oficial me queria morder porque deje el carro frente a una rampa de discapacitados pero no le entre y se lo llevaron al deposito como lo saco",
        "art_ok": ["30", "67"], "frac_ok": [], "uma_ok": "",
        "nota": "'morder'=soborno (ruido), foco real: rampa + recuperar del deposito.",
    },
]


def main():
    if not API_KEY:
        print("ERROR: falta ANTHROPIC_API_KEY en .env")
        sys.exit(1)

    estrategia = os.environ.get("ESTRATEGIA_RAG", "router")
    print("=" * 78)
    print(f"PRUEBA DE ESTRES — lenguaje coloquial / STT | estrategia={estrategia}")
    print("=" * 78)

    log_lines = []
    n_pass = 0
    costo_total = 0.0
    t0 = time.time()

    for i, caso in enumerate(CASOS_COLOQUIALES, 1):
        q = caso["q"]
        try:
            chunks, meta = retriever_router.buscar_con_router(q, api_key=API_KEY)
            respuesta, uso = search_mod.generar_respuesta(
                query=q, chunks=chunks, api_key=API_KEY,
                modelo_llm="claude-sonnet-4-6", meta_loop=meta,
            )
            costo = uso.get("costo_usd", 0.0)
            costo_total += costo
            passed, motivo = evaluar(caso, respuesta, meta)
        except Exception as e:
            passed, motivo, respuesta, meta, costo = False, f"EXCEPCION {type(e).__name__}: {e}", "", {}, 0.0
            chunks = []

        n_pass += int(passed)
        marca = "✓ PASS" if passed else "✗ FAIL"
        print(f"[{i:2}] {marca}  {q[:50]:<50}  {motivo[:58]}")

        log_lines.append("=" * 78)
        log_lines.append(f"Q{i}: {q}")
        log_lines.append(f"NOTA: {caso['nota']}")
        log_lines.append(f"ESPERADO: art={caso['art_ok']} frac={caso.get('frac_ok')} uma='{caso.get('uma_ok')}'")
        log_lines.append(f"ROUTER arts={meta.get('articulos_router')} | razon={meta.get('razon_router','')}")
        log_lines.append(f"FINAL arts={meta.get('articulos_final')} | n_chunks={meta.get('n_chunks')}")
        log_lines.append(f"RESULTADO: {marca} — {motivo}")
        log_lines.append(f"COSTO: ${costo:.4f}")
        log_lines.append("--- RESPUESTA SONNET ---")
        log_lines.append(respuesta)
        log_lines.append("")

    dt = time.time() - t0
    print("=" * 78)
    print(f"RESULTADO: {n_pass}/{len(CASOS_COLOQUIALES)} PASS | {dt:.1f}s | costo total ${costo_total:.4f}")
    print(f"Log verboso: {LOG}")
    print("=" * 78)

    LOG.write_text("\n".join(log_lines), encoding="utf-8")


if __name__ == "__main__":
    main()
