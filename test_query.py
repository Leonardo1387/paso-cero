#!/usr/bin/env python3
"""Test rapido: pipeline completo (retrieval + generacion) en terminal."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from dotenv import load_dotenv
load_dotenv()

import search as s

QUERY = "Cual es la velocidad maxima permitida para manejar en zonas escolares y de cuanto es la multa si la rebaso?"

print("=" * 70)
print(f"QUERY: {QUERY}")
print("=" * 70)

# 1. Retrieval + loop agentico
docs, meta = s.buscar_con_evaluacion(QUERY, top_k=12, filtro_ciudad="CDMX", verbose=True)

# 2. Generacion con Sonnet
print("\n[...generando respuesta con Claude Sonnet...]\n")
respuesta, uso = s.generar_respuesta(QUERY, docs, meta_loop=meta)

print("=" * 70)
print("RESPUESTA FINAL")
print("=" * 70)
print(respuesta)

print("\n--- CHUNKS USADOS ---")
for i, doc in enumerate(docs, 1):
    chunk = doc.get("chunk", {})
    art  = chunk.get("articulo", "?")
    frac = chunk.get("fraccion", "-")
    score = doc.get("score", 0)
    texto = chunk.get("texto", chunk.get("contenido", ""))
    print(f"\n[{i}] art={art} frac={frac} score={score:.3f}")
    print(str(texto)[:300])

print("\n--- META LOOP ---")
for k, v in meta.items():
    if k != "historial":
        print(f"  {k}: {v}")

print("\n--- USO LLM ---")
for k, v in uso.items():
    print(f"  {k}: {v}")
