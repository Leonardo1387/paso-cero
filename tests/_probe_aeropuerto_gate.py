"""
_probe_aeropuerto_gate.py — Probes $0 del blindaje Uber/aeropuerto.
NO llama a Sonnet. Solo regex + recuperacion local (FAISS+BM25, embeddings cacheados).

Correr:  cd ~/code/paso-cero && source venv/bin/activate && python tests/_probe_aeropuerto_gate.py

Verifica:
  A) gate(): dispara con 'aeropuerto', NO dispara en consultas normales.
  B) _fetch_aeropuerto(): renombra articulo -> AERO-* (anti-colision Art.62).
  C) Guard Uber-condicional: presente en chunks del amparo, AUSENTE en el tabulador.
  D) recuperar_aumentado(): meta['ciudad']==coleccion (neutraliza grounding Rule 5),
     n_aeropuerto>0, y los chunks aeropuerto vienen PRIMERO.
  E) NO-contaminacion: query SIN 'aeropuerto' -> gate False (flujo normal intacto).
"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from router import aeropuerto as A

fallos = []


def check(cond, msg):
    estado = "OK  " if cond else "FALLA"
    print(f"  [{estado}] {msg}")
    if not cond:
        fallos.append(msg)


print("=== A) GATE (regex puro, $0) ===")
check(A.gate("cuanto cuesta el corralon en el aeropuerto?") is True, "dispara: 'corralon en el aeropuerto'")
check(A.gate("me pararon en el aeropuerto, soy de uber") is True, "dispara: 'en el aeropuerto'")
check(A.gate("AEROPUERTO con mayusculas y acento aeroportuário") is True, "dispara: mayus/acentos")
check(A.gate("que multa por exceso de velocidad?") is False, "NO dispara: multa velocidad")
check(A.gate("vidrios polarizados en carretera") is False, "NO dispara: carretera normal")
check(A.gate("me llevaron al corralon, que tarifa me cobran?") is False, "NO dispara: corralon SIN aeropuerto")

print(f"\n=== existe() coleccion? -> {A.existe()} ===")
if not A.existe():
    print("  [AVISO] Coleccion CARRETERAS-FEDERAL-AEROPUERTO no encontrada en disco.")
    print("          Corre primero PASO 1-4 (scripts/ejecutar_aeropuerto_paso1a4.sh).")
    print("          Saltando probes B/C/D.")
else:
    print("\n=== B) _fetch_aeropuerto: renombrado anti-colision Art.62 ($0) ===")
    aero = A._fetch_aeropuerto("corralon deposito grua tabulador amparo aeropuerto uber", top_k=6)
    check(len(aero) > 0, f"recupero chunks aeropuerto (n={len(aero)})")
    arts = [str(c["chunk"].get("articulo", "")) for c in aero]
    print(f"      articulos: {arts}")
    check(all(a.startswith("AERO") for a in arts), "TODOS los articulos empiezan con 'AERO' (sin colision)")

    print("\n=== C) Guard Uber-condicional (solo amparo, NO tabulador) ($0) ===")
    n_def = n_tab = n_guard_def = n_guard_tab = 0
    for c in aero:
        reg = c["chunk"]
        doc = str(reg.get("documento", "")).strip().lower()
        tiene_guard = "unicamente si eres conductor de uber" in str(reg.get("texto", "")).lower()
        if doc == "defensa legal para uber":
            n_def += 1
            n_guard_def += int(tiene_guard)
        elif "tabulador" in doc:
            n_tab += 1
            n_guard_tab += int(tiene_guard)
    print(f"      defensa: {n_def} chunks, {n_guard_def} con guard | tabulador: {n_tab} chunks, {n_guard_tab} con guard")
    if n_def:
        check(n_guard_def == n_def, "TODO chunk del amparo lleva el guard Uber-condicional")
    if n_tab:
        check(n_guard_tab == 0, "NINGUN chunk del tabulador lleva el guard (corralon aplica a todos)")

    # Regresion: el amparo es EXCLUSIVO de Uber -> ningun chunk del bloque
    # aeropuerto debe mencionar 'DiDi' (ni el guard inyectado ni el corpus).
    n_didi = sum(1 for c in aero if "didi" in str(c["chunk"].get("texto", "")).lower())
    check(n_didi == 0, f"NINGUN chunk aeropuerto menciona 'DiDi' (amparo solo Uber) (n_didi={n_didi})")

    print("\n=== D) recuperar_aumentado: meta + prioridad ($0, api_key='') ===")
    merged, meta = A.recuperar_aumentado("soy de uber, me quieren llevar al corralon del aeropuerto", api_key="")
    check(meta.get("aeropuerto_gate") is True, "meta['aeropuerto_gate'] == True")
    check(meta.get("n_aeropuerto", 0) > 0, f"meta['n_aeropuerto'] > 0 (={meta.get('n_aeropuerto')})")
    check(meta.get("ciudad") == A.COLECCION,
          f"meta['ciudad'] == '{A.COLECCION}' (neutraliza grounding Rule 5)")
    if merged:
        n_top = meta.get("n_aeropuerto", 0)
        primeros = merged[:n_top] if n_top else []
        check(all(it.get("_aeropuerto") for it in primeros),
              "los primeros n_aeropuerto chunks son del bloque aeropuerto (prioridad)")

print("\n=== E) NO-contaminacion (el critico) ===")
check(A.gate("me multaron por no traer placa, que digo?") is False,
      "query normal -> gate False -> flujo de produccion intacto (0 chunks aeropuerto)")

print("\n" + ("=" * 56))
if fallos:
    print(f"RESULTADO: {len(fallos)} FALLA(S):")
    for f in fallos:
        print(f"   - {f}")
    sys.exit(1)
print("RESULTADO: TODOS LOS PROBES $0 PASARON ✓")
