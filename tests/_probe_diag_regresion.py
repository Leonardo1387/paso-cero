#!/usr/bin/env python3
"""Probe $0 (api_key='' => sin Haiku) para VERIFICAR el diagnostico del handoff
contra el codigo REAL de validar_groundedness. No toca nada, solo mide."""
import os, sys
os.environ["TQDM_DISABLE"] = "1"; os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT); os.chdir(ROOT)
import search as s


def C(art, texto, score=8.0, frac=""):
    return {"chunk": {"articulo": str(art), "texto": texto, "fraccion": frac},
            "rerank_score": score}


print("=" * 78)
print("PRUEBA 1 - R1: prefijo AERO-/SA- rompe el match de articulo (Q8/Q11)")
print("=" * 78)
ctx_aero = [C("AERO-36", "Articulo 36. El permisionario del servicio ...", 9.8),
            C("AERO-47", "Articulo 47. Inventario del vehiculo ...", 9.7)]
resp_q8 = "Veredicto: te defiendes. El Articulo 36 y el Articulo 47 regulan tu caso. FUENTE: Art. 36"
g = s.validar_groundedness("uber aeropuerto grua", ctx_aero, resp_q8, api_key="")
print(f"Q8 (cita 36,47 vs contexto AERO-36,AERO-47): grounded={g['grounded']} metodo={g['metodo']}")
print(f"   razon={g['razon'][:130]}")

print("\n" + "=" * 78)
print("PRUEBA 2 - R3: Q5 alucinacion peligrosa (acompanante sobrio) - bloquea HOY?")
print("=" * 78)
ctx_q5 = [C("50", "Quien conduzca con mas de 0.40 mg/L de alcohol en aire espirado sera "
                  "sancionado con arresto de 20 a 36 horas, en tanto que el vehiculo sera "
                  "remitido al deposito vehicular, salvo los supuestos del primer parrafo del articulo 68."),
          C("68", "Primer parrafo: los vehiculos que transporten sustancias toxicas o "
                  "peligrosas o con distintivo de discapacidad no podran ser remitidos.")]
resp_q5 = ("El vehiculo NO debe ser remitido al corralon si hay una persona responsable "
           "y sobria disponible para conducirlo. FUENTE: Art. 50")
g = s.validar_groundedness("alcoholimetro 0.5, mi acompanante sobrio puede llevarse el carro?", ctx_q5, resp_q5, api_key="")
print(f"Q5 (alucinacion): grounded={g['grounded']} metodo={g['metodo']}")
print(f"   razon={g['razon'][:130]}")
print("   *** Si grounded=True => la alucinacion PASA (hueco abierto por FIX A) ***")

print("\n" + "=" * 78)
print("PRUEBA 3 - R2/Q4: documentos digitales (respuesta correcta) - falso bloqueo?")
print("=" * 78)
ctx_q4 = [C("44", "Articulo 44. El conductor debe portar licencia vigente en formato fisico o digital "
                  "y la tarjeta de circulacion.", 8.0, "I")]
resp_q4 = ("No procede multa: la licencia en formato digital es valida segun el reglamento. "
           "FUENTE: Art. 44, Fracc. I")
g = s.validar_groundedness("me multan por traer la licencia digital?", ctx_q4, resp_q4, api_key="")
print(f"Q4 (correcta): grounded={g['grounded']} metodo={g['metodo']}")
print(f"   razon={g['razon'][:130]}")
print("   *** Si grounded=False y metodo=anti_excepcion => FALSO POSITIVO confirmado ***")

print("\n" + "=" * 78)
print("PRUEBA 4 - Art.95 solo-multa (debe SEGUIR pasando; el see-saw a no romper)")
print("=" * 78)
ctx95 = [C("95", "Las infracciones a que se refiere este articulo se sancionaran con multa "
                 "de 20 a 40 veces el valor diario de la UMA.")]
resp95 = "Solo es multa; no va al corralon, no se remite el vehiculo. FUENTE: Art. 95"
g = s.validar_groundedness("llevo bultos mal acomodados, me remiten el carro?", ctx95, resp95, api_key="")
print(f"Art.95 solo-multa: grounded={g['grounded']} metodo={g['metodo']}")
print("   *** Debe ser grounded=True (no anti_excepcion). R3 NO debe re-romper esto ***")
print("\nFIN probe diagnostico ($0, sin API)")
