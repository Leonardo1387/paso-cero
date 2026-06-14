import os, sys, json, re
os.environ.setdefault("ESTRATEGIA_RAG", "router")
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
from dotenv import load_dotenv
load_dotenv(os.path.join(ROOT, ".env"))
api_key = os.getenv("ANTHROPIC_API_KEY", "")
assert api_key, "no api key"

import search as s
from router import retriever_router

q = "No tengo tarjeta de circulacion de mi auto particular y me detuvo transito. Que sancion me corresponde?"
chunks, meta = retriever_router.buscar_con_router(q, api_key=api_key, verbose=True)
print("\n=== chunks pool (arts) ===")
arts_pool = [c["chunk"].get("articulo") for c in chunks]
print("arts in pool:", arts_pool)
print("Art45 in pool:", "45" in [str(a) for a in arts_pool])

# Instrument the guardrail to see its verdict instead of just the blocked text
resp, uso = s.generar_respuesta(q, chunks, api_key=api_key, meta_loop=meta)
print("\n=== RESPUESTA ===")
print(resp)
print("\n=== USO ===")
print(json.dumps(uso, ensure_ascii=False, indent=2))
print("\ncontains 'multa'?", "multa" in s._normalizar_para_match(resp))
