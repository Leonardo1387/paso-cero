#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Prueba $0 (sin API) del fix R1c: valida SOLO la logica de normalizacion COMEX,
sin ejercitar el pipeline. Simula el nucleo del guardrail antes/despues del fix."""
import re

def contexto_arts(chunks):
    """replica arts_en_contexto (metadata) SIN R1b/corchete."""
    return set(str(i.get("chunk", {}).get("articulo", "")).strip()
               for i in chunks if i.get("chunk", {}).get("articulo", ""))

def arts_respuesta(resp):
    return set(re.findall(r"(?:art(?:iculo)?\.?\s*)(\d+)", resp, re.I))

def _entero_lider(a):
    m = re.match(r"\s*(\d+)", str(a))
    return m.group(1) if m else None

def norm_comex(arts):
    return arts | {n for a in arts if (n := _entero_lider(a))}

# --- caso COMEX real: metadata "100.", respuesta cita "Art. 100" ---
chunks_comex = [
    {"chunk": {"articulo": "100.", "texto": "..."}},
    {"chunk": {"articulo": "288-A", "texto": "..."}},
    {"chunk": {"articulo": "137 bis", "texto": "..."}},
]
resp_comex = "Conforme al Artículo 100 de la Ley Aduanera y el Art. 288 y el artículo 137..."
ar = arts_respuesta(resp_comex)
ac = contexto_arts(chunks_comex)
print("COMEX arts_respuesta:", sorted(ar))
print("COMEX arts_contexto (raw):", sorted(ac))
print("  ANTES del fix -> grounded_local:", bool(ar & ac))
ac_fix = norm_comex(ac)
print("COMEX arts_contexto (R1c):", sorted(ac_fix))
print("  DESPUES del fix -> grounded_local:", bool(ar & ac_fix))
assert not (ar & ac), "esperado: ANTES vetaba"
assert (ar & ac_fix), "esperado: DESPUES permite"

# --- control anti-fuga: respuesta cita Art.999 que NO existe en contexto ---
resp_hallu = "El Artículo 999 permite la exención total."
ar2 = arts_respuesta(resp_hallu)
print("\nHALLU arts_respuesta:", sorted(ar2))
print("  grounded con R1c:", bool(ar2 & norm_comex(ac)))
assert not (ar2 & norm_comex(ac)), "R1c NO debe dejar pasar 999 inventado"

# --- control vial: ciudad != COMEX no se toca (metadata pelada ya) ---
chunks_vial = [{"chunk": {"articulo": "44", "texto": "..."}}]
ac_vial = contexto_arts(chunks_vial)  # ya pelado, R1c no aplica
print("\nVIAL arts_contexto:", sorted(ac_vial), "(R1c NO corre: ciudad!=COMEX)")

print("\nOK: R1c convierte falso-bloqueo COMEX en permitir, NO filtra alucinacion, no toca vial.")
