#!/usr/bin/env python3
"""prueba_e2e_router.py — Prueba E2E: router -> generar_respuesta(Sonnet).
Demuestra que el output del router es compatible con la capa de generacion
de search.py SIN modificar search.py. Una sola query (la mas dificil: corralon).
"""
import sys, os, time
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT); os.chdir(_ROOT)
sys.path.insert(0, os.path.join(_ROOT, "router"))
from dotenv import load_dotenv
load_dotenv()
import retriever_router as R
import search as s   # reuso de generar_respuesta SIN tocar nada

api = os.getenv("ANTHROPIC_API_KEY", "")
q = sys.argv[1] if len(sys.argv) > 1 else \
    "Me estacione frente a una cochera y se llevaron el carro al corralon. Que hago?"

print("="*82)
print("PRUEBA E2E — Router (Opcion A) + generar_respuesta(Sonnet) de search.py")
print("="*82)
print(f"PREGUNTA: {q}\n")

t0 = time.time()
chunks, meta = R.buscar_con_router(q, api_key=api, verbose=True)
t_rec = time.time() - t0

print(f"\n  recuperacion: {t_rec:.1f}s | chunks={len(chunks)} | suficiente={meta['suficiente']}")

# Generacion con Sonnet — reusando search.generar_respuesta TAL CUAL
t1 = time.time()
respuesta, uso = s.generar_respuesta(q, chunks, api_key=api, meta_loop=meta)
t_gen = time.time() - t1

print(f"  generacion: {t_gen:.1f}s | tokens_in={uso.get('input_tokens')} "
      f"tokens_out={uso.get('output_tokens')} | costo=${uso.get('costo_usd',0):.4f}")
print(f"  guardrail_interceptado={uso.get('guardrail_interceptado', False)}")
print(f"\n  --- RESPUESTA SONNET ({t_rec+t_gen:.1f}s total) ---")
for line in respuesta.strip().splitlines():
    print(f"    {line}")
print("="*82)
