#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
auditoria_costos.py — Unit economics COMPLETOS de Paso Cero ($0, solo lectura).
================================================================================
Junta las DOS fuentes de verdad que el server escribe en vivo y arma el
desglose total por componente: SONNET + HAIKU + WHISPER (STT) + TTS.

  FUENTE 1  data/logs_consultas/llm_meter_AAAA-MM-DD.jsonl   (costos_meter.py)
            -> Costo REAL por token de TODAS las llamadas Anthropic, separado
               por modelo (Sonnet generador/correccion  +  Haiku router,
               step-back, reranker, evaluador, self-check). Esto es lo que
               tokenomics.py NO veia: el Haiku estaba invisible.

  FUENTE 2  data/logs_consultas/consultas_AAAA-MM-DD.jsonl   (logger_consultas.py)
            -> 1 linea por CONSULTA del usuario (la unidad de negocio): via
               (voz|texto), cache_hit, guardrail, ciudad. De aqui sale:
                 * cuantas consultas facturables hubo (la base de unit economics)
                 * cuantas transcripciones Whisper (via=voz) -> STT = $0 (local)
                 * estimacion de TTS (tts-1 @ $15/1M chars) con la MISMA limpieza
                   que tts_client.py (quita 'FUENTE:' y '[Nota:]', trunca 4096).

POR QUE DOS FUENTES: el llm_meter cuenta LLAMADAS (varias por consulta); el
log de consultas cuenta CONSULTAS. El costo total LLM sale del meter (real);
el costo por-consulta = total / consultas-facturables (las que no son cache hit).

Uso:
    python3 scripts/auditoria_costos.py            # HOY
    python3 scripts/auditoria_costos.py 2026-06-21 # una fecha
    python3 scripts/auditoria_costos.py todo       # TODOS los dias
"""
import json
import os
import sys
import glob
from collections import defaultdict
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGDIR = os.path.join(ROOT, "data", "logs_consultas")

TTS_PRECIO_POR_CHAR = 15.0 / 1_000_000  # OpenAI tts-1: $15 / 1M chars


def _familia_modelo(model: str) -> str:
    m = (model or "").lower()
    if m.startswith("claude-haiku"):
        return "Haiku"
    if m.startswith("claude-sonnet"):
        return "Sonnet"
    if m.startswith("claude-opus"):
        return "Opus"
    return model or "?"


def _estimar_tts(respuesta):
    """Costo tts-1 replicando la limpieza de tts_client.py. (usd, n_chars)."""
    if not respuesta:
        return 0.0, 0
    r = respuesta.strip()
    if r.startswith("Guardrail interceptó") or r.startswith("Guardrail intercepto"):
        return 0.0, 0
    lineas = []
    for linea in r.splitlines():
        l = linea.strip()
        if l.upper().startswith("FUENTE:"):
            continue
        if l[:6].upper() == "[NOTA:":
            continue
        lineas.append(linea)
    texto = "\n".join(lineas).strip()[:4096]
    n = len(texto)
    return round(n * TTS_PRECIO_POR_CHAR, 6), n


def _fechas(arg):
    if arg == "todo":
        metas = sorted(glob.glob(os.path.join(LOGDIR, "llm_meter_*.jsonl")))
        cons = sorted(glob.glob(os.path.join(LOGDIR, "consultas_*.jsonl")))
        return metas, cons
    fecha = arg if arg else date.today().isoformat()
    m = os.path.join(LOGDIR, f"llm_meter_{fecha}.jsonl")
    c = os.path.join(LOGDIR, f"consultas_{fecha}.jsonl")
    return ([m] if os.path.exists(m) else []), ([c] if os.path.exists(c) else [])


def _cargar(archivos):
    regs = []
    for a in archivos:
        try:
            for line in open(a, encoding="utf-8"):
                line = line.strip()
                if not line:
                    continue
                try:
                    regs.append(json.loads(line))
                except Exception:
                    pass
        except FileNotFoundError:
            pass
    return regs


def _money(x):
    return f"${x:,.4f}"


def main():
    arg = sys.argv[1].strip() if len(sys.argv) > 1 else ""
    etiqueta = "TODOS los dias" if arg == "todo" else (arg if arg else date.today().isoformat())
    meter_files, cons_files = _fechas(arg)

    meter = _cargar(meter_files)
    cons = _cargar(cons_files)

    W = 76
    print("=" * W)
    print(f"  AUDITORIA DE COSTOS — Paso Cero   |   {etiqueta}")
    print(f"  Sonnet+Haiku = REALES (por token, meter)  |  STT Whisper local = $0")
    print(f"  TTS tts-1 = ESTIMADO del largo de respuesta")
    print("=" * W)

    if not meter and not cons:
        print(f"\n  No hay logs para {etiqueta}.")
        disp = sorted(glob.glob(os.path.join(LOGDIR, "consultas_*.jsonl")))
        if disp:
            print("  Dias con consultas disponibles:")
            for d in disp:
                print("    ", os.path.basename(d).replace("consultas_", "").replace(".jsonl", ""))
        print("=" * W)
        return

    # --- BLOQUE LLM (meter: Sonnet + Haiku reales) ---
    por_modelo = defaultdict(lambda: {"n": 0, "in": 0, "out": 0, "cr": 0, "cw": 0, "usd": 0.0})
    total_llm = 0.0
    for d in meter:
        fam = _familia_modelo(d.get("model", ""))
        a = por_modelo[fam]
        a["n"] += 1
        a["in"] += int(d.get("input_tokens", 0) or 0)
        a["out"] += int(d.get("output_tokens", 0) or 0)
        a["cr"] += int(d.get("cache_read_tokens", 0) or 0)
        a["cw"] += int(d.get("cache_creation_tokens", 0) or 0)
        c = float(d.get("costo_usd", 0) or 0)
        a["usd"] += c
        total_llm += c

    # --- BLOQUE CONSULTAS (unidad de negocio + TTS + Whisper) ---
    n_total = len(cons)
    n_voz = n_texto = n_cache = n_guard = n_bloq = 0
    n_facturables = 0  # miss reales (no cache, no bloqueado) -> consumen LLM
    total_tts = 0.0
    for d in cons:
        via = (d.get("via") or "?").lower()
        if via == "voz":
            n_voz += 1
        elif via == "texto":
            n_texto += 1
        if d.get("cache_hit"):
            n_cache += 1
        if d.get("guardrail"):
            n_guard += 1
        if d.get("bloqueado"):
            n_bloq += 1
        if not d.get("cache_hit") and not d.get("bloqueado"):
            n_facturables += 1
        tts, _ = _estimar_tts(d.get("respuesta", ""))
        total_tts += tts

    total_general = total_llm + total_tts  # STT = $0

    if meter:
        print()
        print("  LLM REAL (por token, del meter)")
        print(f"    {'MODELO':<10}{'LLAMADAS':>9}{'IN_TOK':>11}{'OUT_TOK':>10}{'USD':>11}")
        print("    " + "-" * (W - 6))
        for fam in sorted(por_modelo, key=lambda k: -por_modelo[k]["usd"]):
            a = por_modelo[fam]
            print(f"    {fam:<10}{a['n']:>9}{a['in']:>11}{a['out']:>10}{_money(a['usd']):>11}")
        print("    " + "-" * (W - 6))
        print(f"    {'TOTAL LLM':<10}{sum(x['n'] for x in por_modelo.values()):>9}"
              f"{'':>11}{'':>10}{_money(total_llm):>11}")
    else:
        print("\n  LLM REAL: (sin llm_meter para esta fecha — corre el server con el medidor)")

    print()
    print("  COMPONENTES DE COSTO")
    sonnet_usd = por_modelo.get("Sonnet", {}).get("usd", 0.0)
    haiku_usd = por_modelo.get("Haiku", {}).get("usd", 0.0)
    print(f"    Sonnet (generador) .............. {_money(sonnet_usd)}")
    print(f"    Haiku  (router/rerank/eval) ..... {_money(haiku_usd)}")
    print(f"    Whisper STT (local) ............. $0.0000   ({n_voz} transcripciones)")
    print(f"    TTS tts-1 (estimado) ............ {_money(total_tts)}")
    print(f"    ---------------------------------")
    print(f"    TOTAL .......................... {_money(total_general)}")

    print()
    print("  CONSULTAS (unidad de negocio)")
    print(f"    Consultas totales .............. {n_total}")
    print(f"    Por voz / texto ................ {n_voz} / {n_texto}")
    print(f"    Cache hits ($0) ................ {n_cache}")
    print(f"    Bloqueadas guardrail ($0) ...... {n_guard if n_guard else n_bloq}")
    print(f"    Facturables (miss, pagan LLM) .. {n_facturables}")

    if n_facturables > 0:
        costo_por_fact = total_general / n_facturables
        print()
        print("  UNIT ECONOMICS")
        print(f"    Costo / consulta FACTURABLE .... {_money(costo_por_fact)}")
        if n_total > 0:
            print(f"    Costo / consulta (todas) ....... {_money(total_general / n_total)}   (incluye cache $0)")
        print()
        print("  PROYECCION (al costo/facturable actual)")
        for q in (100, 500, 1000, 5000):
            print(f"    {q:>5} consultas .......... ~{_money(costo_por_fact * q)}")
    elif total_general > 0:
        print()
        print("  (Sin consultas facturables en el log: hay costo LLM pero el log de")
        print("   consultas no registro miss. Revisa que LOG_CONSULTAS=on.)")

    print("=" * W)
    if meter_files and cons_files and not meter and cons:
        print("  NOTA: hay consultas pero NO meter -> el server corrio SIN el medidor.")
        print("        Reinicia con scripts/levantar_todo.sh para capturar Sonnet+Haiku.")
        print("=" * W)


if __name__ == "__main__":
    main()
