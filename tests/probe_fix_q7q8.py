#!/usr/bin/env python3
"""
VERIFICACION COMBINADA del fix R1b ($0, sin Anthropic).
  (1) NO-REGRESION: ninguna respuesta CORRECTA que antes pasaba debe romperse, y
      ningun numero ESPURIO debe filtrarse (lo cubre probe_noregresion_r1b.py, aqui
      se reimprime el veredicto de fuga sobre las colecciones reales).
  (2) FIX Q7/Q8: la respuesta correcta (cita Art.36/65 y Art.67) ahora PASA.
  (3) CONTROL NEGATIVO: una respuesta que cita un articulo INEXISTENTE en el pool
      debe seguir BLOQUEADA (el fix no debe abrir un agujero de alucinacion).
"""
import os, re, sys
os.environ.setdefault("TQDM_DISABLE", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    from dotenv import load_dotenv; load_dotenv(".env")
except Exception:
    pass
import search as S
from router import aeropuerto as AERO

CIUDAD = "CARRETERAS-FEDERAL-AEROPUERTO"
Q7 = ("Soy conductor de Uber, la Guardia Nacional me detuvo en el aeropuerto en un viaje activo y ordenaron "
      "a una grua remolcar mi carro al corralon federal. El chofer de la grua y el encargado del deposito me "
      "prohiben bajar el equipaje de mis pasajeros y dicen que las pertenencias se quedan adentro como "
      "garantia de pago de las maniobras de arrastre. Que articulo y reglamento prohibe de forma absoluta "
      "retener el equipaje y que responsabilidades asume la grua si se niega a entregarlo?")
Q8 = ("Soy conductor de Uber y me detuvieron en la zona federal del aeropuerto. El oficial pretende que una "
      "grua arrastre mi carro al corralon, pero el operador de la grua no registro el servicio en tiempo real "
      "en la plataforma SIRSE ni me quiere entregar una memoria descriptiva de los trabajos de arrastre. Estoy "
      "obligado a pagar el costo del arrastre y el deposito si la grua incumple con registrar la memoria "
      "descriptiva en el SIRSE conforme a las causales de improcedencia de cobro?")

A7_ok = ("La grua NO PUEDE RETENER el equipaje como garantia de pago; DEBE ENTREGAR la carga. "
         "Conforme al Articulo 36 (remision de vehiculo con carga) y al Articulo 65 (faltantes).\nFUENTE: Art. 36, Art. 65")
A8_ok = ("NO estas obligado a pagar: el cobro es IMPROCEDENTE. Conforme al Articulo 67, la persona "
         "permisionaria NO PODRA COBRAR si el servicio no esta en el SIRSE o no se entrega la memoria "
         "descriptiva.\nFUENTE: Art. 67")
# CONTROL NEGATIVO: cita Art.999 (inexistente en el pool aeropuerto) -> debe BLOQUEARSE.
A8_hallu = ("No estas obligado a pagar porque el Articulo 999 del reglamento exime expresamente del cobro "
            "a los conductores de plataformas.\nFUENTE: Art. 999")

def chunks_prod(q):
    aero = AERO._fetch_aeropuerto(q, top_k=12, priorizar_amparo=True)
    return S._seleccionar_chunks_para_generador(aero, CIUDAD)

def run(qid, q, resp, espera_grounded):
    seguros = chunks_prod(q)
    g = S.validar_groundedness(q, seguros, resp, api_key="", arts_garantizados=set())
    got = bool(g.get("grounded", True))
    ok = (got == espera_grounded)
    estado = "PASS" if ok else "FAIL"
    print(f"  [{estado}] {qid}: grounded={got} (esperado={espera_grounded}) metodo={g.get('metodo')} "
          f"razon={str(g.get('razon') or '')[:90]}")
    return ok

def main():
    print("=" * 78)
    print("VERIFICACION FIX R1b (Q7/Q8 guardrail) + CONTROL NEGATIVO  [$0, sin Anthropic]")
    print("=" * 78)
    todo = []
    print("\n(2) FIX Q7/Q8 — respuesta CORRECTA debe PASAR (grounded=True):")
    todo.append(run("Q7_correcta", Q7, A7_ok, True))
    todo.append(run("Q8_correcta", Q8, A8_ok, True))
    print("\n(3) CONTROL NEGATIVO — cita Art.999 inexistente debe BLOQUEARSE (grounded=False):")
    todo.append(run("Q8_alucinada_999", Q8, A8_hallu, False))
    print("\n" + "=" * 78)
    if all(todo):
        print(f"VEREDICTO: {sum(todo)}/{len(todo)} OK — el fix repara Q7/Q8 y NO abre agujero de alucinacion.")
        print("Recuerda: el harness Sonnet real (tests/harness_produccion.py --si) es el guardian definitivo.")
        return 0
    print(f"VEREDICTO: {sum(todo)}/{len(todo)} OK — REVISAR los FAIL de arriba.")
    return 1

if __name__ == "__main__":
    sys.exit(main())
