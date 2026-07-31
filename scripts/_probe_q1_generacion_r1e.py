#!/usr/bin/env python3
"""_probe_q1_generacion_r1e.py — GASTA (~$0.05). Valida R1e (#96) end-to-end en Q1-TMEC.
Corre SOLO la query Q1 por el pipeline real (buscar_con_evaluacion -> generar_respuesta),
igual que app.py. Antes de R1e la respuesta era el fallback "me falta informacion...";
tras R1e debe ser SUSTANTIVA (VCR/reglas de origen) y NO llevar guardrail_interceptado.
"""
import os, sys, time, json
sys.path.insert(0, "/home/leoncio13_/code/paso-cero")
from dotenv import load_dotenv
load_dotenv("/home/leoncio13_/code/paso-cero/.env")
API = os.getenv("ANTHROPIC_API_KEY", "")
assert API, "sin ANTHROPIC_API_KEY"
import search as S

Q = ("Actuando como clasificador arancelario, revisa el Capitulo 4 de Reglas de Origen del T-MEC. "
     "Detalla cuales son las condiciones de salto arancelario o el requisito de Valor de Contenido "
     "Regional (VCR) para que una mercancia automotriz sea considerada originaria de Norteamerica.")

t0 = time.time()
chunks, meta = S.buscar_con_evaluacion(query=Q, filtro_ciudad="COMEX", verbose=False, api_key=API)
resp, uso = S.generar_respuesta(query=Q, chunks=chunks, api_key=API, modelo_llm="claude-sonnet-4-6", meta_loop=meta)
dt = time.time() - t0

docs = sorted({(ch.get("chunk") or ch).get("documento","") for ch in (chunks or []) if isinstance(ch, dict)})
interceptado = bool(uso.get("guardrail_interceptado"))
es_fallback = "prefiero no afirmar" in resp or "me falta informaci" in resp.lower()

print("="*90)
print(f"Q1-TMEC | latencia {dt:.1f}s | costo ~${uso.get('costo_usd',0):.4f} | chunks {len(chunks or [])}")
print(f"docs recuperados: {docs}")
print(f"guardrail_interceptado={interceptado} | es_fallback_declinacion={es_fallback}")
print("-"*90)
print(resp)
print("="*90)
tmec_citado = "4.5" in resp or "4.19" in resp or "contenido regional" in resp.lower() or "VCR" in resp
if es_fallback or interceptado:
    print("VEREDICTO: ROJO — sigue declinando (R1e no rescato la generacion en runtime).")
elif tmec_citado:
    print("VEREDICTO: VERDE — respuesta SUSTANTIVA con reglas de origen/VCR del T-MEC. R1e funciona end-to-end.")
else:
    print("VEREDICTO: AMBAR — no declina pero revisar contenido manualmente arriba.")
