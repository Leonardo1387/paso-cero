#!/usr/bin/env python3
"""HANDOFF _31 §3.4 — Gate-proofs $0 de no-regresión (sustituyen al harness vial).

Prueba 1 (VIAL INTACTO): buscar_con_evaluacion(q_vial, filtro_ciudad="CDMX", api_key="")
  → meta["iteraciones"]==1 y metodo_eval ∈ {heuristica_local, bypass_traductor}
    (NO "escudo_neutral" ni evaluador Haiku nuevo).
Prueba 2 (ESCUDO DEGRADA SIN KEY): buscar_con_evaluacion(q_fiscal, filtro_ciudad="FISCAL-SAT", api_key="")
  → sin crash, sin colgar; suficiente=True por fallback; bloqueado=False SIEMPRE.
Prueba 3 (TECHO ESCUDO): con key vacía el clamp escudo debe permitir hasta 3
  (verificamos que max_iteraciones interno no se queda en 1 — indirecto: si el
  fallback devuelve suficiente=True, itera 1 vez y sale; NO debe colgar).
"""
import sys, time
sys.path.insert(0, "/home/leoncio13_/code/paso-cero")

import search

ok = True

print("=" * 62)
print("PRUEBA 1 — VIAL INTACTO (CDMX, key vacía)")
print("=" * 62)
t0 = time.time()
chunks, meta = search.buscar_con_evaluacion(
    "me multaron por no traer la tarjeta de circulacion cuanto me cuesta y hay corralon",
    filtro_ciudad="CDMX", api_key="", verbose=False,
)
print(f"  iteraciones={meta.get('iteraciones')} metodo_eval={meta.get('metodo_eval')!r}")
print(f"  bloqueado={meta.get('bloqueado')} chunks={len(chunks)} latencia={time.time()-t0:.1f}s")
if meta.get("iteraciones") != 1:
    print("  ✗ FALLO: vial debe seguir en 1 iteración"); ok = False
elif meta.get("metodo_eval") in ("escudo_neutral", "escudo_neutral_haiku", "escudo_fallback"):
    print("  ✗ FALLO: vial tomó el evaluador escudo"); ok = False
elif meta.get("metodo_eval") not in ("heuristica_local", "bypass_traductor", "heuristica_corpus_gap"):
    print(f"  ✗ FALLO: metodo_eval inesperado {meta.get('metodo_eval')!r}"); ok = False
else:
    print("  ✓ OK: vial single-pass con evaluador viejo")

print()
print("=" * 62)
print("PRUEBA 2 — ESCUDO DEGRADA SIN KEY (FISCAL-SAT, key vacía)")
print("=" * 62)
t0 = time.time()
chunks, meta = search.buscar_con_evaluacion(
    "mi cliente tiene los CSD restringidos por EFOS cual es el procedimiento para aclarar y que plazos aplica el CFF",
    filtro_ciudad="FISCAL-SAT", api_key="", verbose=False,
)
lat = time.time() - t0
print(f"  iteraciones={meta.get('iteraciones')} metodo_eval={meta.get('metodo_eval')!r}")
print(f"  suficiente={meta.get('suficiente')} bloqueado={meta.get('bloqueado')} chunks={len(chunks)} latencia={lat:.1f}s")
if meta.get("bloqueado"):
    print("  ✗ FALLO: escudo NUNCA debe bloquear (§3.1c)"); ok = False
elif meta.get("metodo_eval") not in ("escudo_fallback", "escudo_neutral", "escudo_neutral_haiku"):
    print(f"  ✗ FALLO: metodo_eval inesperado en escudo {meta.get('metodo_eval')!r}"); ok = False
elif lat > 300:
    print("  ✗ FALLO: colgado (>300s)"); ok = False
else:
    print("  ✓ OK: escudo degrada gracioso, sin bloqueo, sin colgar")

print()
print("=" * 62)
print("PRUEBA 3 — constante y clamp escudo")
print("=" * 62)
print(f"  MAX_AGENTIC_ITERATIONS={search.MAX_AGENTIC_ITERATIONS}")
print(f"  MAX_AGENTIC_ITERATIONS_ESCUDO={search.MAX_AGENTIC_ITERATIONS_ESCUDO}")
if search.MAX_AGENTIC_ITERATIONS != 1 or search.MAX_AGENTIC_ITERATIONS_ESCUDO != 3:
    print("  ✗ FALLO: constantes mal"); ok = False
else:
    print("  ✓ OK: vial=1, escudo=3")

print()
print("RESULTADO:", "TODO VERDE ✓" if ok else "HAY FALLOS ✗")
sys.exit(0 if ok else 1)
