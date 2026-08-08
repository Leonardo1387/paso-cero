#!/usr/bin/env python3
"""probe_juris_filtro_laboral.py - Red $0 de no-regresion para el FIX #25 (serie
FIX_GLOBAL, HANDOFF_FIX_GLOBAL_2026-08-08_25). NO usa LLM ni red: ejercita el
retrieval determinista de jurisprudencia (api_key vacia) sobre los indices reales.

Cubre las DOS palancas del handoff:
  TAREA 1 (query cruda para tesis): FISCAL recupera las tesis correctas; vial inerte.
  TAREA 2 (filtro anti-laboral-puro): la tesis laboral que robaba slot de CUOTA en
    COMEX queda FUERA del pool, y la tesis Anexo-24 sube a top-2 (cuota). Preserva
    materia mixta (Administrativa, Laboral NO cae).

Exit 0 = todo verde. Exit 1 = alguna comprobacion fallo (NO correr el harness caro).
"""
import os, sys
from pathlib import Path

os.environ["ANTHROPIC_API_KEY"] = ""  # camino determinista $0: sin Haiku/Sonnet
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import search  # noqa: E402

fails = []
def ok(cond, msg):
    print(("  OK  " if cond else "  XX  ") + msg)
    if not cond:
        fails.append(msg)

print("=" * 72)
print("PROBE $0 - FIX #25 FIX_GLOBAL (tesis query-cruda + filtro anti-laboral)")
print("=" * 72)

# --- Helper de materia (TAREA 2) -------------------------------------------
print("\n[helper] _es_tesis_solo_laboral: clasifica materia correctamente")
f = search._es_tesis_solo_laboral
ok(f("Laboral") is True, "'Laboral' -> filtra")
ok(f("Comun, Laboral") is True, "'Comun, Laboral' -> filtra")
ok(f("Laboral, Comun") is True, "'Laboral, Comun' -> filtra")
ok(f("Administrativa, Laboral") is False, "'Administrativa, Laboral' mixta -> NO filtra")
ok(f("Administrativa") is False, "'Administrativa' -> NO filtra")
ok(f("") is False, "materia vacia -> NO filtra (no arriesgar)")

# --- Gate vial: byte-identico (TAREA 1) ------------------------------------
print("\n[gate] vial sin indice -JURISPRUDENCIA -> [] sea cual sea la query")
ok(len(search._recuperar_tesis_juris("CUERNAVACA", "x")) == 0, "CUERNAVACA -> []")
ok(len(search._recuperar_tesis_juris("CDMX", "embargo precautorio")) == 0, "CDMX -> []")

# --- FISCAL: no-regresion (TAREA 1) ----------------------------------------
print("\n[FISCAL] recupera tesis con query cruda")
fis = search._recuperar_tesis_juris(
    "FISCAL-SAT", "embargo precautorio cuentas bancarias visita domiciliaria amparo indirecto")
ok(len(fis) > 0, f"FISCAL recupera >0 tesis (n={len(fis)})")
ok(all(not f(t["chunk"].get("materia", "")) for t in fis),
   "ninguna tesis laboral-pura en el pool FISCAL")

# --- COMEX: filtro laboral + Anexo-24 en cuota (TAREA 2) --------------------
print("\n[COMEX] tesis laboral fuera; Anexo-24 en top-2 (query real del usuario)")
Q_COMEX = ("Estoy en auditoria preventiva para una maquiladora con retornos fuera de tiempo, "
           "proxima a renovar su Certificacion IVA/IEPS. Con base en la Ley Aduanera, el Anexo 24 "
           "y los criterios de los tribunales colegiados sobre la cancelacion de programas de "
           "fomento, cuales son las causales exactas de cancelacion y como me defiendo "
           "legalmente antes del inicio de facultades?")
cx = search._recuperar_tesis_juris("COMEX", Q_COMEX)
claves = [t["chunk"].get("clave", t["chunk"].get("documento", "")) for t in cx]
ok("PR.P.T.CS. J/22 L (11a.)" not in claves,
   "tesis laboral 'separacion de juicios' (PR.P.T.CS. J/22 L) NO en pool")
ok("PR.A.C.CN. J/24 A (12a.)" in claves[:2],
   f"Anexo-24 (PR.A.C.CN. J/24 A) en top-2 cuota (top3={[c[:20] for c in claves[:3]]})")
ok(all(not f(t["chunk"].get("materia", "")) for t in cx),
   "ninguna tesis laboral-pura en el pool COMEX")

print("\n" + "=" * 72)
if fails:
    print(f"RESULTADO: XX {len(fails)} comprobacion(es) FALLARON - NO correr el harness caro aun.")
    for m in fails:
        print("   - " + m)
    sys.exit(1)
print("RESULTADO: OK TODO VERDE ($0). Fix #25 (T1+T2) sin regresion.")
sys.exit(0)
