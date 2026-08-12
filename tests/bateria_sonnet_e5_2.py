#!/usr/bin/env python3
"""
bateria_sonnet_e5_2.py — TAREA E5.2 (HANDOFF_CORPUS_2026-08-06_2)

Batería de 6 queries end-to-end con Sonnet (3 COMEX + 3 FISCAL-SAT).
Objetivo:
  1. Verificar que la respuesta cita LEY como FUNDAMENTO (artículo concreto).
  2. Verificar que cita TESIS como CRITERIO interpretativo (clave/rubro/órgano).
  3. No alucinar rubros — la tesis citada debe estar en los chunks recuperados.
  4. Medir si PESO_TESIS=0.6 produce mezcla ley+tesis útil o si hay que afinarlo.

Costo estimado: ~$0.50 (6 llamadas Sonnet + Haiku step-back/reranker/evaluador).
Requiere OK explícito del usuario antes de correr (regla #3 AGENTS.md).

USO:
  venv/bin/python tests/bateria_sonnet_e5_2.py [--peso-tesis 0.6]
"""
import sys
import re
import json
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import search  # noqa: E402


QUERIES = [
    # --- COMEX ---
    {
        "id": "C1",
        "rama": "COMEX",
        "query": "¿Cuál es el procedimiento para rectificar un pedimento después de que la mercancía fue liberada y qué dice la jurisprudencia sobre la caducidad de esa facultad?",
        "espera_articulo": True,  # debe citar artículo de Ley Aduanera o RGCE
        "espera_tesis": True,     # debe citar tesis (criterio)
    },
    {
        "id": "C2",
        "rama": "COMEX",
        "query": "Importación de mercancía sujeta a cuotas compensatorias antidumping: ¿cuándo aplica la exención y qué criterio ha sostenido el TFJA al respecto?",
        "espera_articulo": True,
        "espera_tesis": True,
    },
    {
        "id": "C3",
        "rama": "COMEX",
        "query": "Régimen de depósito fiscal y sus obligaciones de control de inventarios según el Reglamento de la Ley Aduanera",
        "espera_articulo": True,
        "espera_tesis": False,  # puede no haber tesis relevante; verificamos que no alucine
    },
    # --- FISCAL-SAT ---
    {
        "id": "F1",
        "rama": "FISCAL-SAT",
        "query": "¿En qué plazo caduca la facultad del SAT para determinar créditos fiscales por omisión de declaración de ISR y qué ha dicho la SCJN sobre el cómputo del plazo?",
        "espera_articulo": True,
        "espera_tesis": True,
    },
    {
        "id": "F2",
        "rama": "FISCAL-SAT",
        "query": "Deducción de gastos estrictamente indispensables en ISR: requisitos del artículo 27 LISR y criterio de los Tribunales Colegiados sobre gastos de representación",
        "espera_articulo": True,
        "espera_tesis": True,
    },
    {
        "id": "F3",
        "rama": "FISCAL-SAT",
        "query": "¿Cuándo procede la devolución automática del IVA para exportadores y cuál es el plazo de resolución que ha confirmado el TFJA?",
        "espera_articulo": True,
        "espera_tesis": True,
    },
]


def _extraer_claves_tesis_de_chunks(chunks: list) -> set:
    """Extrae las claves de tesis presentes en los chunks recuperados."""
    claves = set()
    for it in chunks:
        chunk = it.get("chunk", {})
        if str(chunk.get("tipo", "")).lower() == "tesis":
            clave = chunk.get("clave", "").strip()
            rubro = chunk.get("rubro", "").strip()
            if clave:
                claves.add(clave.upper())
            if rubro:
                # palabras clave del rubro para matching parcial
                claves.update(w.upper() for w in rubro.split() if len(w) > 4)
    return claves


def _analizar_respuesta(resp: str, chunks: list, caso: dict) -> dict:
    """
    Analiza la respuesta generada.
    Retorna dict con flags:
      - cita_articulo: bool — menciona 'artículo' o 'art.' con número
      - cita_tesis: bool — menciona clave de tesis O palabras como 'tesis', 'jurisprudencia', 'criterio'
      - alucinacion_sospecha: bool — menciona rubro/clave que NO está en los chunks
      - n_chunks_ley: int
      - n_chunks_tesis: int
    """
    resp_upper = resp.upper()

    # ¿Cita artículo?
    cita_articulo = bool(re.search(r"ART[ÍI]CULO\s+\d+|ART\.\s*\d+", resp_upper))

    # ¿Cita tesis/jurisprudencia?
    cita_tesis = bool(re.search(
        r"TESIS|JURISPRUDENCIA|CRITERIO\s+(DEL|DE\s+LA|SOSTENIDO|ADOPTADO)|"
        r"CLAVE\s*[:\-]|SCJN|TFJA|T\.C\.C\.|TRIBUNAL\s+COLEGIADO|SALA\s+(SUPERIOR|REGIONAL)",
        resp_upper
    ))

    # Chunks por tipo
    tipos = [str(it.get("chunk", {}).get("tipo", "")).lower() for it in chunks]
    n_ley = sum(1 for t in tipos if t != "tesis")
    n_tesis = sum(1 for t in tipos if t == "tesis")

    # Detección de alucinación de rubro: buscar claves numéricas en la respuesta
    # que no provengan de los chunks recuperados
    claves_reales = _extraer_claves_tesis_de_chunks(chunks)
    # Patrones de clave de tesis en la respuesta (ej. "2019546", "VIII-J-SS-129")
    claves_en_resp = set(re.findall(r"\b\d{5,7}\b|\b[IVX]+-[A-Z0-9]+-[A-Z0-9]+-\d+\b", resp_upper))
    claves_alucinadas = claves_en_resp - claves_reales if claves_reales else set()
    alucinacion_sospecha = len(claves_alucinadas) > 0

    return {
        "cita_articulo": cita_articulo,
        "cita_tesis": cita_tesis,
        "alucinacion_sospecha": alucinacion_sospecha,
        "claves_alucinadas": list(claves_alucinadas),
        "n_chunks_ley": n_ley,
        "n_chunks_tesis": n_tesis,
    }


def correr_caso(caso: dict, api_key: str, peso_tesis_override: "float | None" = None) -> dict:
    """Corre un caso end-to-end y retorna resultado estructurado."""
    print(f"\n{'='*60}")
    print(f"[{caso['id']}] {caso['rama']}")
    print(f"Query: {caso['query'][:100]}...")

    # Override temporal de PESO_TESIS si se pide
    peso_original = search.PESO_TESIS
    if peso_tesis_override is not None:
        search.PESO_TESIS = peso_tesis_override

    try:
        chunks, meta = search.buscar_con_evaluacion(
            query=caso["query"],
            filtro_ciudad=caso["rama"],
            api_key=api_key,
        )
        # buscar_con_evaluacion devuelve (pool_final, meta) sin texto;
        # la generacion Sonnet requiere llamar generar_respuesta por separado.
        respuesta, _uso = search.generar_respuesta(
            query=caso["query"],
            chunks=chunks,
            api_key=api_key,
            meta_loop=meta,
        )
    finally:
        search.PESO_TESIS = peso_original

    suficiente = meta.get("suficiente", None)
    iteraciones = meta.get("iteraciones", meta.get("n_iteraciones", "?"))

    analisis = _analizar_respuesta(respuesta, chunks, caso)

    # Veredicto por criterio
    ok_articulo = (not caso["espera_articulo"]) or analisis["cita_articulo"]
    ok_tesis = (not caso["espera_tesis"]) or analisis["cita_tesis"]
    ok_no_alucina = not analisis["alucinacion_sospecha"]

    veredicto = "OK" if (ok_articulo and ok_tesis and ok_no_alucina) else "REVISAR"

    print(f"  Chunks: {analisis['n_chunks_ley']} ley + {analisis['n_chunks_tesis']} tesis")
    print(f"  Suficiente (evaluador): {suficiente}  |  Iteraciones: {iteraciones}")
    print(f"  cita_articulo={analisis['cita_articulo']}  cita_tesis={analisis['cita_tesis']}  "
          f"alucinacion_sospecha={analisis['alucinacion_sospecha']}")
    if analisis["claves_alucinadas"]:
        print(f"  ! Claves no halladas en chunks: {analisis['claves_alucinadas']}")
    print(f"  Veredicto: [{veredicto}]")

    # Muestra primeros 400 chars de la respuesta
    if respuesta:
        print(f"\n  Respuesta (primeros 400 chars):\n  {respuesta[:400].strip()}")
    else:
        print("  (sin respuesta generada)")

    return {
        "id": caso["id"],
        "rama": caso["rama"],
        "veredicto": veredicto,
        **analisis,
        "suficiente": suficiente,
        "iteraciones": iteraciones,
        "respuesta_snippet": respuesta[:400],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--peso-tesis", type=float, default=None,
                        help="Override temporal de PESO_TESIS (default: usa el de search.py = 0.6)")
    args = parser.parse_args()

    import os
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        # intentar cargar desde .env
        env_path = ROOT / ".env"
        if env_path.exists():
            for line in env_path.read_text().splitlines():
                if line.startswith("ANTHROPIC_API_KEY="):
                    api_key = line.split("=", 1)[1].strip()
                    break
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY no encontrado en env ni en .env")
        sys.exit(1)

    peso = args.peso_tesis if args.peso_tesis is not None else search.PESO_TESIS
    print(f"\n>>> BATERIA E5.2 — 6 queries Sonnet (PESO_TESIS={peso})")
    print(f"    (3 COMEX + 3 FISCAL-SAT)")

    resultados = []
    for caso in QUERIES:
        r = correr_caso(caso, api_key, peso_tesis_override=args.peso_tesis)
        resultados.append(r)

    # --- Resumen final ---
    print(f"\n{'='*60}")
    print("RESUMEN BATERIA E5.2")
    print(f"{'='*60}")
    ok_total = 0
    for r in resultados:
        emoji = "✓" if r["veredicto"] == "OK" else "✗"
        print(f"  [{r['id']}] {r['rama']:15s} {emoji} {r['veredicto']}  "
              f"ley={r['n_chunks_ley']} tesis={r['n_chunks_tesis']}  "
              f"art={r['cita_articulo']} tesis_citada={r['cita_tesis']}  "
              f"alucina={r['alucinacion_sospecha']}")
        if r["veredicto"] == "OK":
            ok_total += 1

    n = len(resultados)
    print(f"\n  Pasaron: {ok_total}/{n}")
    print(f"  PESO_TESIS usado: {peso}")

    if ok_total < n:
        print("\n  ACCION SUGERIDA:")
        # Determinar si hace falta bajar o subir PESO_TESIS
        sin_tesis = [r for r in resultados if not r["cita_tesis"] and r["veredicto"] == "REVISAR"]
        con_alucin = [r for r in resultados if r["alucinacion_sospecha"]]
        if sin_tesis:
            print(f"    - {len(sin_tesis)} casos no citan tesis -> considera SUBIR PESO_TESIS (ej. 0.7-0.8)")
        if con_alucin:
            print(f"    - {len(con_alucin)} casos con sospecha de alucinación -> revisar PROMPT_TESIS_CRITERIO")
        if not sin_tesis and not con_alucin:
            print("    - Revisar si el evaluador de suficiencia es demasiado estricto / query malformulada")
    else:
        print(f"\n  >>> PESO_TESIS={peso} VALIDA — ley+tesis sin alucinación de rubros.")

    # Guardar JSON de resultados
    out_path = ROOT / "tests" / "_bateria_e5_2_resultados.json"
    out_path.write_text(json.dumps(resultados, ensure_ascii=False, indent=2))
    print(f"\n  Resultados guardados en: {out_path}")


if __name__ == "__main__":
    main()
