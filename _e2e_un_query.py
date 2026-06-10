#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
_e2e_un_query.py — Corre UN query por el path REAL (router -> Sonnet -> capa A),
identico al de la app. Para validar el fix de respuesta concisa sin disparar la
suite GEN completa (~$2). Costo: 1 Sonnet (~2c), 2 si hay correccion.
NO toca ningun .py del core. Borrable.
"""
import os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("ESTRATEGIA_RAG", "router")

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass

api_key = os.getenv("ANTHROPIC_API_KEY", "")
if not api_key:
    print("[ERROR] No hay ANTHROPIC_API_KEY en .env."); sys.exit(2)

import search as s
from router import retriever_router

QUERY = "No tengo licencia, mis placas son de fuera y me paró un policía."

print("=" * 74)
print("QUERY:", QUERY)
print("=" * 74)

chunks, meta = retriever_router.buscar_con_router(QUERY, api_key=api_key)
respuesta, uso = s.generar_respuesta(QUERY, chunks, api_key=api_key, meta_loop=meta)

print("\n----- RESPUESTA FINAL (lo que ve el usuario) -----\n")
print(respuesta)
print("\n----- METRICAS -----")
# longitud aproximada en tokens (~4 chars/token) para ver el recorte
chars = len(respuesta)
print(f"caracteres        : {chars}")
print(f"~tokens salida     : {chars // 4} (aprox)")
print(f"input_tokens       : {uso.get('input_tokens')}")
print(f"output_tokens      : {uso.get('output_tokens')}")
print(f"costo_usd          : {uso.get('costo_usd')}")
print(f"correccion_determ. : {uso.get('correccion_determinista')}")
print(f"estrategia/meta    : suficiente={meta.get('suficiente')} bloqueado={meta.get('bloqueado')}")
