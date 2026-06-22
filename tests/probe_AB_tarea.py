#!/usr/bin/env python3
"""
probe_AB_tarea.py — Verificacion $0 (sin Anthropic) de TAREA A + TAREA B.
Correr:  cd ~/code/paso-cero && ./venv/bin/python tests/probe_AB_tarea.py

TAREA B (gate por identidad uber): regex puro.
TAREA A (permiso-escudo determinista): usa chunks reales del escudo (FAISS+BM25 local,
  embeddings cacheados) y verifica que (1) una respuesta de consecuencias SIN cita de
  articulo PASA via el permiso-escudo, y (2) el control negativo Art.999 sigue BLOQUEADO.
"""
import os, sys
os.environ.setdefault("TQDM_DISABLE", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    from dotenv import load_dotenv; load_dotenv(".env")
except Exception:
    pass

import search as S
from router import aeropuerto as A

fallos = []
def check(cond, msg):
    print(f"  [{'OK  ' if cond else 'FALLA'}] {msg}")
    if not cond:
        fallos.append(msg)

print("=" * 78)
print("TAREA B — gate por IDENTIDAD uber (regex puro, $0)")
print("=" * 78)
# NUEVO: identidad uber dispara aunque NO diga 'aeropuerto'
check(A.gate("soy conductor de uber y me paro la guardia nacional en carretera federal") is True,
      "dispara: 'soy conductor de uber' SIN aeropuerto (TAREA B)")
check(A.gate("soy conductor de Uber, me quieren llevar el carro al corralon") is True,
      "dispara: identidad uber + corralon (TAREA B)")
# Legacy preservado
check(A.gate("recogi pasaje en el aeropuerto") is True, "dispara: 'aeropuerto' (legacy)")
check(A.gate("AEROPUERTO mayus y acento aeroportuário") is True, "dispara: mayus/acentos (legacy)")
# NO debe disparar en federal generico sin uber/aeropuerto (no contaminar)
check(A.gate("me multaron por exceso de velocidad en carretera federal") is False,
      "NO dispara: federal velocidad sin uber/aeropuerto")
check(A.gate("me llevaron al corralon, que tarifa me cobran?") is False,
      "NO dispara: corralon sin uber/aeropuerto")
check(A.gate("vidrios polarizados en carretera") is False,
      "NO dispara: carretera normal")

print("\n" + "=" * 78)
print("TAREA A — permiso-escudo determinista en validar_groundedness ($0)")
print("=" * 78)
CIUDAD = "CARRETERAS-FEDERAL-AEROPUERTO"
if not A.existe():
    print("  [AVISO] Coleccion CARRETERAS-FEDERAL-AEROPUERTO no en disco -> salto TAREA A live.")
    print("          (Corre scripts/ejecutar_aeropuerto_paso1a4.sh para poblarla.)")
else:
    Q = ("Soy conductor de Uber, la Guardia Nacional me detuvo en el aeropuerto y la grua se "
         "llevo mi carro al corralon reteniendo el equipaje de mis pasajeros.")
    seguros = S._seleccionar_chunks_para_generador(
        A._fetch_aeropuerto(Q, top_k=12, priorizar_amparo=True), CIUDAD)
    check(len(seguros) > 0, f"recupero chunks del escudo (n={len(seguros)})")

    # (1) Respuesta de CONSECUENCIAS, respaldada por el escudo procedimental, SIN cita de Art.N
    #     -> debe PASAR via el permiso-escudo (heuristica_escudo_uber).
    resp_consec = ("Unicamente si eres conductor de Uber: la retencion del vehiculo y del equipaje "
                   "es ilegal y genera responsabilidades penales, administrativas y civiles de forma "
                   "inmediata para el operador de la grua y el deposito, conforme al escudo "
                   "procedimental y a la suspension definitiva del Amparo 1202/2025.")
    g1 = S.validar_groundedness(Q, seguros, resp_consec, api_key="", arts_garantizados=set())
    check(bool(g1.get("grounded")) is True,
          f"consecuencias SIN cita de articulo -> PERMITE (metodo={g1.get('metodo')})")
    check(g1.get("metodo") == "heuristica_escudo_uber",
          f"el permiso usa la via determinista escudo_uber (metodo={g1.get('metodo')})")

    # (2) CONTROL NEGATIVO: cita Art.999 inexistente -> debe seguir BLOQUEADO.
    resp_999 = ("No estas obligado a pagar porque el Articulo 999 del reglamento exime del cobro. "
                "FUENTE: Art. 999")
    g2 = S.validar_groundedness(Q, seguros, resp_999, api_key="", arts_garantizados=set())
    check(bool(g2.get("grounded")) is False,
          f"control negativo Art.999 -> BLOQUEA (metodo={g2.get('metodo')}, razon={str(g2.get('razon'))[:70]})")

print("\n" + "=" * 78)
if fallos:
    print(f"RESULTADO: {len(fallos)} FALLA(S):")
    for f in fallos:
        print("   -", f)
    sys.exit(1)
print("RESULTADO: TODOS LOS PROBES $0 PASARON \u2713")
