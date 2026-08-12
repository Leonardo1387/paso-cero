"""Prueba UNA sola consulta federal b2b para verificar que el pipeline responde
(no 422 / no 'no encontre suficiente informacion'). Reusa entry-points de app.py."""
import os, sys, textwrap
from pathlib import Path

BASE = Path(__file__).parent.parent
sys.path.insert(0, str(BASE))
try:
    from dotenv import load_dotenv
    load_dotenv(BASE / ".env", override=False)
except ImportError:
    pass

API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
CIUDAD = "CARRETERAS-FEDERAL"
CONSULTA = ("Me paro un federal porque segun el traia una manguera de aire de los "
            "frenos floja y una camara desajustada. Mi camion tiene 10 frenos y solo "
            "fallaba uno. Es legal que me manden todo el tracto al corralon por una "
            "sola camara desajustada?")

import search as S
from app import _recuperar, _limpiar_prefijos_coleccion

chunks, meta = _recuperar(S, query=CONSULTA, top_k=12, ciudad=CIUDAD,
                          api_key=API_KEY, es_b2b=True)
print(f"CHUNKS={len(chunks)} estrategia={meta.get('estrategia','?')} "
      f"b2b_gate={meta.get('b2b_gate',False)} bloqueado={meta.get('bloqueado','?')}")

resp, uso = S.generar_respuesta(query=CONSULTA, chunks=chunks, api_key=API_KEY,
                                modelo_llm="claude-sonnet-4-6", meta_loop=meta)
resp = _limpiar_prefijos_coleccion(resp)
print("\n=== RESPUESTA ===")
print(textwrap.fill(resp, width=90))
print(f"\nTOKENS {uso.get('input_tokens',0)}in/{uso.get('output_tokens',0)}out "
      f"${uso.get('costo_usd',0):.5f}")
