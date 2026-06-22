"""
_probe_alcohol_gate.py — Probe $0 (sin LLM) para el blind-spot de ALCOHOL.

Bug reportado por el usuario (caso real en produccion):
  Query : "no pasè el alcoholimetro, pero vengo con un amigo que no tomo nada,
           se puede llevar el coche?"
  La respuesta omitio el ARRESTO administrativo inconmutable (20-36h), el juez
  civico y las horas en El Torito. Solo hablo del deposito y la licencia.

Dos causas (ver verificador_caso.py + reglas_caso.json):
  BUG 1: el hecho `conduce_con_alcohol` NO matchea "no pase el alcoholimetro"
         (ni reprobe / no aprobe / falle). Sin numero, los regex no disparan.
  BUG 2: el gate `debe_contener.any` se satisface con "deposito" SOLO, asi que
         el arresto (lo mas importante) se puede omitir en silencio.

Este probe NO llama a ningun LLM: detectar_hechos() y verificar_respuesta() son
deterministas (regex + substring). Costo Anthropic = $0.
"""
import sys
from pathlib import Path

# repo root al path para importar el paquete `router`
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from router.verificador_caso import detectar_hechos, verificar_respuesta  # noqa: E402

QUERY = "no pasè el alcoholimetro, pero vengo con un amigo que no tomo nada, se puede llevar el coche?"

# La respuesta REAL que el usuario pego (omite el arresto):
RESP_MALA = (
    "Tu vehiculo sera remitido al deposito; tu amigo NO puede llevarselo en ese momento. "
    "Tu resultado supera el limite legal (Art. 50): el agente debe retenerte la licencia de "
    "conducir de inmediato. El reglamento no contempla que un acompanante no infractor retire "
    "el vehiculo para evitar la remision al deposito vehicular. Con calma, solicita al agente su "
    "numero de identificacion y folio de la boleta. FUENTE: Art. 50; Art. 62, Fracc. III."
)

# Una respuesta CORRECTA (menciona el arresto inconmutable): no debe disparar violacion.
RESP_BUENA = (
    "Ademas de la remision del vehiculo al deposito vehicular, no pasar el alcoholimetro implica "
    "un ARRESTO administrativo INCONMUTABLE de 20 a 36 horas (Art. 50): seras presentado ante el "
    "Juez Civico (El Torito) y el arresto no se puede conmutar por el pago de una multa. Tu amigo "
    "NO puede llevarse el coche. FUENTE: Art. 50; Art. 67, Frac. VI."
)

# Regresion: una query SIN alcohol no debe disparar el hecho de alcohol.
QUERY_SIN_ALCOHOL = "me pase un alto en rojo, que multa me ponen?"


def main():
    print("=" * 70)
    print("PROBE ALCOHOL GATE  (costo Anthropic = $0)")
    print("=" * 70)

    h = detectar_hechos(QUERY)
    print(f"\n[1] detectar_hechos(query_alcohol) = {sorted(h)}")
    fire = "conduce_con_alcohol" in h
    print(f"    -> conduce_con_alcohol disparo? {fire}   "
          f"{'OK' if fire else 'FALLO (BUG 1)'}")

    v = verificar_respuesta(QUERY, RESP_MALA)
    print(f"\n[2] verificar_respuesta(query, RESP_MALA) -> ok={v['ok']}")
    print(f"    hechos      = {v['hechos']}")
    print(f"    violaciones = {[ (x['regla'], x['tipo']) for x in v['violaciones'] ]}")
    flagged = (not v["ok"])
    print(f"    -> la respuesta SIN arresto fue marcada? {flagged}   "
          f"{'OK' if flagged else 'FALLO (BUG 2: gate laxo)'}")

    v2 = verificar_respuesta(QUERY, RESP_BUENA)
    print(f"\n[3] verificar_respuesta(query, RESP_BUENA) -> ok={v2['ok']}")
    print(f"    violaciones = {[ (x['regla'], x['tipo']) for x in v2['violaciones'] ]}")
    no_fp = v2["ok"]
    print(f"    -> la respuesta CON arresto pasa limpia? {no_fp}   "
          f"{'OK' if no_fp else 'FALLO (falso positivo)'}")

    h3 = detectar_hechos(QUERY_SIN_ALCOHOL)
    print(f"\n[4] detectar_hechos(query_sin_alcohol) = {sorted(h3)}")
    no_leak = "conduce_con_alcohol" not in h3
    print(f"    -> NO dispara alcohol en query no relacionada? {no_leak}   "
          f"{'OK' if no_leak else 'FALLO (falso positivo detector)'}")

    print("\n" + "=" * 70)
    todos = fire and flagged and no_fp and no_leak
    print("RESULTADO:", "TODO VERDE ✅" if todos else "HAY FALLOS (esperado antes del fix) ❌")
    print("=" * 70)
    return 0 if todos else 1


if __name__ == "__main__":
    sys.exit(main())
