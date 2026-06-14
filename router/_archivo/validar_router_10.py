#!/usr/bin/env python3
"""
validar_router_10.py — Prueba E2E TERSA de 10 queries dificiles.

DISENO DE PRESUPUESTO:
  - Esta prueba consume PRESUPUESTO B (la API por-query: Haiku router + Sonnet
    generador). Son centavos (~$0.015/query => ~$0.15 las 10). La corres TU.
  - La salida a pantalla es TERSA: una linea PASS/FAIL por query con el
    articulo/fraccion/UMA citados vs esperados. El log verboso completo
    (chunks, contexto, respuesta integra) va a router/_ultimo_run_10.txt
    para que NO contamine el contexto del agente (presupuesto A).

GROUND TRUTH:
  Las respuestas esperadas (articulo, fraccion, multa UMA) las define el experto
  de dominio (TU / tu fuente juridica). Edita ESPERADOS abajo si una expectativa
  legal es incorrecta — el agente NO inventa la ley.

USO:
  source venv/bin/activate
  python router/validar_router_10.py
"""
import os
import re
import sys
import json
import time
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from dotenv import load_dotenv
load_dotenv(BASE_DIR / ".env")

import search as search_mod
from router import retriever_router

API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
LOG = BASE_DIR / "router" / "_ultimo_run_10.txt"

# ---------------------------------------------------------------------------
# 10 QUERIES DIFICILES + GROUND TRUTH (editable por el experto de dominio)
#
#   art_ok      : lista de articulos aceptables en la respuesta/recuperacion
#   frac_ok     : (opcional) fracciones romanas que deberian aparecer
#   uma_ok      : (opcional) substring de la multa exacta esperada, ej "15, 17 o 20"
#   nota        : por que es dificil (referencia para ti, no se evalua)
# ---------------------------------------------------------------------------
CASOS = [
    {
        "q": "Me estacione frente a una cochera y se llevaron el carro al corralon. Que hago?",
        "art_ok": ["30", "67"], "frac_ok": ["X"], "uma_ok": "15, 17 o 20",
        "nota": "El caso estrella: multa exacta Frac.X g) = 15/17/20, NO la generica 10/15/20.",
    },
    {
        "q": "Me pararon por los vidrios polarizados de mi coche. Que multa me toca?",
        "art_ok": ["43"], "frac_ok": [], "uma_ok": "",
        "nota": "Equipo/condiciones del vehiculo.",
    },
    {
        "q": "Llevaba a mi nino de 5 anos en la moto sin casco, que sancion hay?",
        "art_ok": ["38"], "frac_ok": [], "uma_ok": "",
        "nota": "GT auditado: menor de 12 en MOTO = Art.38 Frac.III inc.c). Art.37 es no-motorizado (distractor).",
    },
    {
        "q": "Modifique el claxon de mi camioneta para que suene mas fuerte. Es multa?",
        "art_ok": ["43"], "frac_ok": [], "uma_ok": "",
        "nota": "Antes mapeaba mal a Art.7/48.",
    },
    {
        "q": "No le di el paso a un peaton en una esquina sin semaforo. Que dice el reglamento?",
        "art_ok": ["6", "10"], "frac_ok": [], "uma_ok": "",
        "nota": "GT auditado: Art.6 Frac.II 'intersecciones que no cuenten con semaforos'.",
    },
    {
        "q": "Iba checando un mensaje de WhatsApp cuando me detuvo el oficial. Cuanto es la multa?",
        "art_ok": ["6", "38"], "frac_ok": [], "uma_ok": "",
        "nota": "Sinonimo coloquial: WhatsApp = dispositivo de comunicacion/distractor.",
    },
    {
        "q": "Me detectaron 0.9 de alcohol en el alcoholimetro, que me pueden hacer?",
        "art_ok": ["50", "52"], "frac_ok": [], "uma_ok": "",
        "nota": "GT auditado: Art.50 limite 0.8 + sancion; Art.51 procedimiento; Art.52 deteccion.",
    },
    {
        "q": "Me pase un alto en rojo, cuantos puntos y multa me ponen?",
        "art_ok": ["10"], "frac_ok": ["VI"], "uma_ok": "10, 15 o 20",
        "nota": "GT auditado: Art.10 Frac.VI inc.a) luz roja, multa 10/15/20 + 3 puntos. Caso del truncado (FIX 1).",
    },
    {
        "q": "Me multaron por ir a 80 en una avenida donde el limite es 50. Procede?",
        "art_ok": ["9"], "frac_ok": [], "uma_ok": "",
        "nota": "Velocidad. Verifica articulo real de limites.",
    },
    {
        "q": "Deje el coche en doble fila un momento y me infraccionaron. Es valido?",
        "art_ok": ["30"], "frac_ok": ["XII"], "uma_ok": "10, 15 o 20",
        "nota": "Doble fila = Art.30 Frac.XII. Multa 10/15/20. Prueba de precision de fraccion.",
    },
]


def _norm(s):
    return (s or "").lower()


def evaluar(caso, respuesta, meta):
    """Devuelve (passed: bool, motivo: str). Evalua sobre la RESPUESTA de Sonnet."""
    r = _norm(respuesta)
    # articulo citado en la respuesta
    arts_citados = re.findall(r"art[ií]?culo?\s*\.?\s*(\d{1,3})", r)
    arts_citados += re.findall(r"art\.\s*(\d{1,3})", r)
    art_hit = any(a in arts_citados for a in caso["art_ok"])

    motivos = []
    if not art_hit:
        motivos.append(f"articulo: cito {sorted(set(arts_citados)) or '∅'}, esperaba {caso['art_ok']}")

    uma_hit = True
    if caso.get("uma_ok"):
        uma_hit = caso["uma_ok"] in respuesta
        if not uma_hit:
            # extraer cualquier triplete UMA citado para diagnostico
            tripletes = re.findall(r"\d{1,2}\s*,\s*\d{1,2}\s*o\s*\d{1,2}", respuesta)
            motivos.append(f"multa: esperaba '{caso['uma_ok']}', respuesta dice {tripletes or '∅'}")

    frac_hit = True
    if caso.get("frac_ok"):
        frac_hit = any(re.search(rf"frac\w*\.?\s*{f}\b", respuesta, re.I) for f in caso["frac_ok"])
        if not frac_hit:
            motivos.append(f"fraccion: esperaba {caso['frac_ok']}")

    passed = art_hit and uma_hit and frac_hit
    return passed, "; ".join(motivos) if motivos else "ok"


def main():
    if not API_KEY:
        print("ERROR: falta ANTHROPIC_API_KEY en .env")
        sys.exit(1)

    estrategia = os.environ.get("ESTRATEGIA_RAG", "router")
    print("=" * 78)
    print(f"VALIDACION E2E — 10 queries dificiles | estrategia={estrategia}")
    print("=" * 78)

    log_lines = []
    n_pass = 0
    costo_total = 0.0
    t0 = time.time()

    for i, caso in enumerate(CASOS, 1):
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
        print(f"[{i:2}] {marca}  {q[:54]:<54}  {motivo[:60]}")

        # log verboso a archivo (NO a pantalla)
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
    print(f"RESULTADO: {n_pass}/{len(CASOS)} PASS | {dt:.1f}s | costo total ${costo_total:.4f}")
    print(f"Log verboso: {LOG}")
    print("=" * 78)

    LOG.write_text("\n".join(log_lines), encoding="utf-8")

    # Resumen compacto para pegar al agente (≤ ~15 lineas)
    print("\n--- PEGA ESTO AL AGENTE SI HAY FALLAS ---")
    for i, caso in enumerate(CASOS, 1):
        pass  # el detalle ya esta arriba; el bloque PASS/FAIL es suficiente


if __name__ == "__main__":
    main()
