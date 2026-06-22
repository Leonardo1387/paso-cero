#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tokenomics.py — Reporte de costo por consulta LEYENDO el log que el server YA
escribe (data/logs_consultas/consultas_AAAA-MM-DD.jsonl). $0: solo lectura
local, sin LLM, sin red, SIN tocar ni reiniciar el servidor.

DESGLOSE de costos por consulta (verificado en el codigo, jun2026):
  - STT (voz -> texto):  Whisper LOCAL (api.py: whisper.load_model("base")).
                         Corre en TU maquina. COSTO REAL = $0 (solo CPU/RAM).
  - Generador + guardrail: Claude Sonnet. SE LOGUEA en costo_usd. Dominante.
  - Pipeline Haiku (step-back, reranker, evaluador, self-check): NO se loguea;
    delta chico (~$0.001-0.003), no estimable desde el log -> se omite.
  - TTS (texto -> voz):  OpenAI tts-1 @ $15/1M chars. NO se loguea en costo_usd,
    PERO este script lo ESTIMA desde el largo de la respuesta (misma limpieza
    que tts_client.py: quita linea FUENTE: y notas [Nota:]). Con cache por hash,
    una respuesta repetida cuesta $0; la estimacion es el TECHO (asume MISS).

Total mostrado = costo_usd (Sonnet, real) + TTS estimado. Subestima solo por el
delta Haiku no registrado. Es el numero realista para tokenomics.

Uso:
    python3 scripts/tokenomics.py            # log de HOY
    python3 scripts/tokenomics.py 2026-06-20 # una fecha
    python3 scripts/tokenomics.py todo       # TODOS los dias acumulados
"""
import json, os, sys, glob
from collections import defaultdict
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGDIR = os.path.join(ROOT, "data", "logs_consultas")

# Precio OpenAI tts-1: $15.00 por 1,000,000 de caracteres de entrada.
TTS_PRECIO_POR_CHAR = 15.0 / 1_000_000

def _estimar_tts(respuesta):
    """Estima el costo de tts-1 replicando la limpieza de tts_client.py:
    elimina la linea 'FUENTE:' y las notas '[Nota:'/'[NOTA:' (no se vocalizan),
    trunca a 4096 chars (limite de la API). Devuelve (costo_usd, n_chars).
    Si la respuesta fue bloqueada por el guardrail no hubo TTS -> 0."""
    if not respuesta:
        return 0.0, 0
    r = respuesta.strip()
    if r.startswith("Guardrail interceptó") or r.startswith("Guardrail intercepto"):
        return 0.0, 0  # bloqueada: nunca se genero voz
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

def _archivos(arg):
    if arg == "todo":
        return sorted(glob.glob(os.path.join(LOGDIR, "consultas_*.jsonl")))
    fecha = arg if arg else date.today().isoformat()
    p = os.path.join(LOGDIR, f"consultas_{fecha}.jsonl")
    return [p] if os.path.exists(p) else []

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
    archivos = _archivos(arg)
    etiqueta = "TODOS los dias" if arg == "todo" else (arg if arg else date.today().isoformat())

    if not archivos:
        print(f"No hay log para: {etiqueta}")
        print(f"(busque en {LOGDIR})")
        # listar lo que si existe para orientar
        disponibles = sorted(glob.glob(os.path.join(LOGDIR, "consultas_*.jsonl")))
        if disponibles:
            print("Dias con log disponibles:")
            for d in disponibles:
                print("   ", os.path.basename(d).replace("consultas_", "").replace(".jsonl", ""))
        return

    regs = _cargar(archivos)
    if not regs:
        print(f"El log de {etiqueta} esta vacio (0 consultas).")
        return

    total = 0.0
    total_tts = 0.0
    costos = []          # solo Sonnet (costo_usd del log)
    costos_full = []     # Sonnet + TTS estimado
    n_cache = n_guard = n_voz = n_texto = 0
    por_ciudad = defaultdict(lambda: [0, 0.0])  # ciudad -> [n, costo_full]
    por_modelo = defaultdict(lambda: [0, 0.0])
    filas = []

    for d in regs:
        c = d.get("costo_usd")
        c = float(c) if isinstance(c, (int, float)) else 0.0
        tts, _nchars = _estimar_tts(d.get("respuesta", ""))
        full = c + tts
        total += c
        total_tts += tts
        costos.append(c)
        costos_full.append(full)
        ch = bool(d.get("cache_hit"))
        gr = bool(d.get("guardrail"))
        via = (d.get("via") or "?").lower()
        ciudad = d.get("ciudad") or d.get("reglamento_id") or "?"
        modelo = d.get("modelo") or "?"
        if ch: n_cache += 1
        if gr: n_guard += 1
        if via == "voz": n_voz += 1
        elif via == "texto": n_texto += 1
        por_ciudad[ciudad][0] += 1
        por_ciudad[ciudad][1] += full
        por_modelo[modelo][0] += 1
        por_modelo[modelo][1] += full
        ts = (d.get("ts") or "")[11:19]  # solo HH:MM:SS
        q = (d.get("query") or "").replace("\n", " ")
        if len(q) > 34:
            q = q[:31] + "..."
        flag = ""
        if ch: flag = "CACHE($0)"
        elif gr: flag = "GUARD($0)"
        filas.append((ts, ciudad, via, c, tts, full, flag, q))

    n = len(regs)
    pagadas = [c for c in costos_full if c > 0]
    prom_todas = (sum(costos_full) / n) if n else 0.0
    prom_pagadas = (sum(pagadas) / len(pagadas)) if pagadas else 0.0
    total_full = total + total_tts

    W = 84
    print("=" * W)
    print(f"  TOKENOMICS — Paso Cero   |   {etiqueta}")
    print(f"  STT=Whisper local ($0)  +  Sonnet (logueado)  +  TTS tts-1 (ESTIMADO).  Haiku omitido.")
    print("=" * W)
    print(f"  {'HORA':<8} {'CIUDAD':<14} {'VIA':<5} {'SONNET':>8} {'TTS~':>8} {'TOTAL~':>8}  NOTA/QUERY")
    print("  " + "-" * (W - 2))
    for ts, ciudad, via, c, tts, full, flag, q in filas:
        ciudad_s = (ciudad[:13]) if len(ciudad) > 13 else ciudad
        nota = (flag + " ") if flag else ""
        print(f"  {ts:<8} {ciudad_s:<14} {via:<5} {_money(c):>8} {_money(tts):>8} {_money(full):>8}  {nota}{q}")
    print("  " + "-" * (W - 2))

    print()
    print("  RESUMEN")
    print(f"    Consultas totales .............. {n}")
    print(f"    Costo Sonnet (logueado) ........ {_money(total)}")
    print(f"    Costo TTS tts-1 (estimado) ..... {_money(total_tts)}")
    print(f"    Costo STT (Whisper local) ...... $0.0000   (corre en tu maquina)")
    print(f"    --------------------------------")
    print(f"    TOTAL realista (Sonnet+TTS) .... {_money(total_full)}")
    print(f"    Promedio / consulta ............ {_money(prom_todas)}   (incluye las $0)")
    print(f"    Promedio / consulta PAGADA ..... {_money(prom_pagadas)}   ({len(pagadas)} pagadas)")
    if costos_full:
        print(f"    Min / Max pagada ............... {_money(min(pagadas) if pagadas else 0)} / {_money(max(costos_full))}")
    print(f"    Cache Sonnet hits ($0) ......... {n_cache}")
    print(f"    Bloqueadas guardrail ($0) ...... {n_guard}")
    print(f"    Por voz / texto ................ {n_voz} / {n_texto}")

    print()
    print("  POR CIUDAD")
    for ciudad, (cnt, cost) in sorted(por_ciudad.items(), key=lambda kv: -kv[1][1]):
        prom = cost / cnt if cnt else 0
        print(f"    {ciudad:<22} {cnt:>3} consultas   total {_money(cost):>10}   prom {_money(prom)}")

    if len(por_modelo) > 1 or (por_modelo and "?" not in por_modelo):
        print()
        print("  POR MODELO")
        for modelo, (cnt, cost) in sorted(por_modelo.items(), key=lambda kv: -kv[1][1]):
            print(f"    {modelo:<26} {cnt:>3} consultas   total {_money(cost)}")

    print()
    print("  PROYECCION (al promedio PAGADA actual, YA incluye Sonnet+TTS)")
    base = prom_pagadas if prom_pagadas > 0 else prom_todas
    for q in (50, 100, 200, 500):
        print(f"    {q:>4} consultas .......... ~{_money(base * q)}")
    print("  (Techo: asume TTS sin cache. Con respuestas repetidas, el real baja.)")
    print("=" * W)

if __name__ == "__main__":
    main()
