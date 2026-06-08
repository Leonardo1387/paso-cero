#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validar_router_haiku_ab.py — A/B del CEREBRO: Haiku vs Sonnet como generador.

QUE PRUEBA
  Corre los MISMOS 12 casos coloquiales y el MISMO evaluador que
  validar_router_coloquial.py, pero cambiando UNA SOLA variable: el modelo
  generador pasa de claude-sonnet-4-6 a claude-haiku-4-5.

  Es el experimento limpio de una variable para decidir si Haiku puede ser el
  cerebro sin perder la comparacion numerica obligatoria del abogado vial.

POR QUE UN ARCHIVO NUEVO
  - search.py queda INTACTO (generar_respuesta ya acepta modelo_llm, no se toca).
  - Reusa CASOS_COLOQUIALES y evaluar() por import (DRY: un solo ground truth).
  - Reversible: borrar este archivo no afecta nada del pipeline.

COSTO REAL CORREGIDO
  search.generar_respuesta calcula 'costo_usd' con precio Sonnet HARDCODEADO
  ($3/$15 por millon). Con Haiku eso MIENTE (sobreestima). Aqui recalculamos el
  costo desde los tokens crudos (uso['input_tokens']/['output_tokens']) usando
  el precio real de Haiku, para que tu comparacion de unit-economics sea honesta.

COMO LEER EL RESULTADO
  - Si Haiku saca 11/12 o 12/12 Y las comparaciones numericas siguen correctas
    -> el cambio a Haiku es seguro: ganas velocidad y bajas costo/query.
  - Si Haiku tira un caso que Sonnet pasaba, o se equivoca en una resta
    (ej. 'ibas a 80, limite 80, NO excediste') -> te quedas con Sonnet de cerebro.
  - El veredicto FINAL lo da comparar este marcador contra el 11/12 de Sonnet.

USO
  cd ~/code/paso-cero && source venv/bin/activate
  python router/validar_router_haiku_ab.py
  # Verboso (respuestas completas para auditar la aritmetica) en:
  #   router/_ultimo_run_haiku_ab.txt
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
# Reusa el ground truth y el evaluador YA probados (DRY: no se duplica la ley).
from validar_router_coloquial import CASOS_COLOQUIALES
from validar_router_10 import evaluar

API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
LOG = BASE_DIR / "router" / "_ultimo_run_haiku_ab.txt"

# El modelo bajo prueba. UNICA variable que cambia respecto al harness Sonnet.
MODELO_AB = os.environ.get("MODELO_AB", "claude-haiku-4-5")

# Precio real de Claude Haiku 4.5 (USD por millon de tokens). Sirve solo para
# reportar el costo/query HONESTO; no afecta PASS/FAIL.
HAIKU_IN_POR_M = 1.0
HAIKU_OUT_POR_M = 5.0


def costo_real(uso: dict) -> float:
    """Recalcula el costo desde tokens crudos con precio Haiku (no el Sonnet
    hardcodeado en search.py). Si no hay tokens, cae al costo_usd reportado."""
    inp = uso.get("input_tokens", 0) or 0
    out = uso.get("output_tokens", 0) or 0
    if inp == 0 and out == 0:
        return uso.get("costo_usd", 0.0)
    return round((inp * HAIKU_IN_POR_M + out * HAIKU_OUT_POR_M) / 1_000_000, 6)


def main():
    if not API_KEY:
        print("ERROR: falta ANTHROPIC_API_KEY en .env")
        sys.exit(1)

    estrategia = os.environ.get("ESTRATEGIA_RAG", "router")
    print("=" * 78)
    print(f"A/B DEL CEREBRO — generador={MODELO_AB} | estrategia={estrategia}")
    print("Mismos 12 casos coloquiales / mismo evaluador. Solo cambia el modelo.")
    print("=" * 78)

    log_lines = [
        f"A/B GENERADOR: {MODELO_AB}",
        f"Comparar contra el marcador de Sonnet (validar_router_coloquial.py).",
        f"Costo recalculado con precio Haiku real (${HAIKU_IN_POR_M}/${HAIKU_OUT_POR_M} por M).",
        "",
    ]
    n_pass = 0
    costo_total = 0.0
    t0 = time.time()

    for i, caso in enumerate(CASOS_COLOQUIALES, 1):
        q = caso["q"]
        try:
            chunks, meta = retriever_router.buscar_con_router(q, api_key=API_KEY)
            respuesta, uso = search_mod.generar_respuesta(
                query=q, chunks=chunks, api_key=API_KEY,
                modelo_llm=MODELO_AB, meta_loop=meta,
            )
            costo = costo_real(uso)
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
        log_lines.append(f"COSTO (Haiku real): ${costo:.6f}")
        log_lines.append(f"--- RESPUESTA {MODELO_AB} ---")
        log_lines.append(respuesta)
        log_lines.append("")

    dt = time.time() - t0
    print("=" * 78)
    print(f"RESULTADO: {n_pass}/{len(CASOS_COLOQUIALES)} PASS | {dt:.1f}s | "
          f"costo total ${costo_total:.4f} (Haiku real)")
    print(f"Costo/query promedio: ${costo_total/max(len(CASOS_COLOQUIALES),1):.6f}")
    print(f"Log verboso (audita la aritmetica aqui): {LOG}")
    print("=" * 78)
    print("VEREDICTO: compara este marcador + la aritmetica numerica contra el")
    print("11/12 de Sonnet. Si Haiku iguala Y no falla restas -> cambia con confianza.")

    LOG.write_text("\n".join(log_lines), encoding="utf-8")


if __name__ == "__main__":
    main()
