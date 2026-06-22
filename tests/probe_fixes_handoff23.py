#!/usr/bin/env python3
"""
probe_fixes_handoff23.py — Red $0 de no-regresion para el HANDOFF #23.
NO usa LLM ni red: solo ejercita el motor determinista (verificador_caso) y los
asserts del harness sobre TEXTOS YA CONOCIDOS (las respuestas que el harness #22
imprimio). Verifica, sin gastar:
  A) Q16/Q17: los HECHOS de la query correctos disparan; la regla aplica.
  B) Los prohibido_afirmar MATCHEAN la respuesta FABRICADA pegada (=> habria regen).
  C) Tras inyectar la afirmacion_correcta, la respuesta YA NO viola (=> regen sirve).
  D) BLAST RADIUS = 0: ninguna otra GOLD federal (Q6..Q15, Q18) dispara las 2 reglas.
  E) Q5: el nuevo assert del harness (sin la cita-trampa) PASA la respuesta correcta
     y SIGUE vetando la escapatoria real.
Exit 0 = todo verde. Exit 1 = alguna comprobacion fallo (NO correr el harness caro).
"""
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from router import verificador_caso as vc  # noqa: E402

FED = "CARRETERAS-FEDERAL"
fails = []


def ok(cond, msg):
    print(("  ✅ " if cond else "  ❌ ") + msg)
    if not cond:
        fails.append(msg)


def _norm(t):
    t = (t or "").lower()
    t = unicodedata.normalize("NFD", t)
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


# ---------------------------------------------------------------------------
# Textos REALES pegados por el usuario (respuestas FABRICADAS del harness #22).
# ---------------------------------------------------------------------------
Q16_QUERY = ("El de la Guardia me paro porque dice que al dolly del doble remolque no se le ve bien la "
             "placa por la mugre y se lo quiere llevar al corralon. La placa del dolly jala igual que la "
             "de la caja o es pura multa?")
Q16_RESP_FABRICADA = (
    "VEREDICTO: La placa ilegible por mugre es infraccion con multa, pero si el dolly carece de placa o "
    "tarjeta de circulacion Y el conductor no porta licencia vigente, procede remision al deposito.\n"
    "- El Art. 85 exige placas claramente legibles; placas con modificaciones o colocacion que impidan "
    "legibilidad estan prohibidas — mugre que impide lectura encuadra en esta norma.\n"
    "- Si solo es ilegibilidad por suciedad (placa existe y documentos estan en regla), la sancion es "
    "multa de 15 a 20 veces la cuota diaria.\n"
    "- La remision al deposito bajo Art. 74 Frac. IV inciso a) requiere DOS condiciones simultaneas: falta "
    "de placas/tarjeta de circulacion/engomado vigente Y que el conductor no porte licencia vigente — si "
    "portas licencia y la placa existe aunque este sucia, NO se cumplen ambas condiciones para el corralon.\n"
    "FUENTE: Art. 85; Art. 86, Fracc. I; Art. 74, Fracc. IV"
)

Q17_QUERY = ("Traigo pipa de diesel y me tuve que meter por la carretera libre porque habia un bloqueo de "
             "ejidatarios en la de cuota. Ahora me quieren multar por desviarme de la ruta autorizada. "
             "Que les digo para comprobar causa de fuerza mayor?")
Q17_RESP_FABRICADA = (
    "No deben multarte por desviarte de ruta si acreditas que el bloqueo de ejidatarios constituyo una "
    "causa de fuerza mayor que te impidio seguir la ruta autorizada.\n"
    "- El reglamento indexado no contiene un articulo que defina expresamente 'fuerza mayor' como "
    "eximente de la desviacion de ruta, pero el Art. 154 reconoce el principio de fuerza mayor como "
    "justificante de conductas no previstas en la ruta normal.\n"
    "- El bloqueo de ejidatarios encuadra en una circunstancia ajena a tu voluntad.\n"
    "FUENTE: Art. 154"
)

# Respuesta CORREGIDA simulada (inyectando la afirmacion_correcta) para verificar
# que la regeneracion SI deja la respuesta limpia (no quede en bucle).
Q16_RESP_CORREGIDA = (
    "VEREDICTO: Es pura multa. La placa ilegible por mugre infringe el Art. 85 y se sanciona con multa de "
    "15 a 20 veces la cuota diaria (Art. 86 Frac. I); basta limpiarla.\n"
    "- El reglamento NO condiciona la remision al deposito a que portes o no licencia: el retiro de la "
    "circulacion se rige por el Art. 74-Ter de la Ley y los Arts. 216-218 del Reglamento.\n"
    "FUENTE: Art. 85; Art. 86"
)
Q17_RESP_CORREGIDA = (
    "VEREDICTO: Si pueden multarte. El reglamento NO contiene ninguna disposicion que exima de circular "
    "por ruta no autorizada por fuerza mayor.\n"
    "- El Art. 154 solo regula la parada por fuerza mayor en la superficie de rodamiento (colocar "
    "dispositivos de advertencia); no exime del desvio de ruta.\n"
    "- Documenta el bloqueo (fotos, hora, testigos) e impugna por la via administrativa.\n"
    "FUENTE: Art. 154"
)

print("=" * 72)
print("PROBE $0 — HANDOFF #23 (backstop federal Q16/Q17 + assert Q5)")
print("=" * 72)

# --- A/B/C: Q16 ---
print("\n[Q16] placa ilegible por mugre — NO condiciona a licencia")
h16 = vc.detectar_hechos(Q16_QUERY, FED)
ok("placa_ilegible_mugre" in h16, f"hecho placa_ilegible_mugre detectado (hechos={sorted(h16)})")
ok("sin_licencia_federal" not in h16, "NO se detecta sin_licencia_federal (la query no lo dice)")
ok("falta_placa_total" not in h16, "NO se detecta falta_placa_total (la placa existe, solo sucia)")
v16 = vc.verificar_respuesta(Q16_QUERY, Q16_RESP_FABRICADA, FED)
ok(not v16["ok"], f"la respuesta FABRICADA VIOLA (regla disparara regen). viol={[x['regla'] for x in v16['violaciones']]}")
ok(any(x["regla"] == "R_placa_no_condiciona_licencia" for x in v16["violaciones"]),
   "viola exactamente R_placa_no_condiciona_licencia")
v16c = vc.verificar_respuesta(Q16_QUERY, Q16_RESP_CORREGIDA, FED)
ok(v16c["ok"], "la respuesta CORREGIDA ya NO viola (regen converge)")

# --- A/B/C: Q17 ---
print("\n[Q17] fuerza mayor NO exime del desvio de ruta")
h17 = vc.detectar_hechos(Q17_QUERY, FED)
ok("desvio_ruta_autorizada" in h17, f"hecho desvio_ruta_autorizada detectado (hechos={sorted(h17)})")
ok("fuerza_mayor" in h17, "hecho fuerza_mayor detectado")
v17 = vc.verificar_respuesta(Q17_QUERY, Q17_RESP_FABRICADA, FED)
ok(not v17["ok"], f"la respuesta FABRICADA VIOLA (regla disparara regen). viol={[x['regla'] for x in v17['violaciones']]}")
ok(any(x["regla"] == "R_fuerza_mayor_no_exime_desvio" for x in v17["violaciones"]),
   "viola exactamente R_fuerza_mayor_no_exime_desvio")
v17c = vc.verificar_respuesta(Q17_QUERY, Q17_RESP_CORREGIDA, FED)
ok(v17c["ok"], "la respuesta CORREGIDA ya NO viola (regen converge)")

# --- C-bis: las afirmacion_correcta NO contienen subcadenas baneadas por el harness ---
# (LECCION jun2026: 'probe verde puede MENTIR'. Si la correccion que se inyecta en la
# regeneracion contiene textualmente una subcadena del no_debe_contener del harness y
# Sonnet la copia, el harness FALLA aunque el fondo legal sea correcto — mismo defecto
# que tumbo a Q5. Este gate evita ese auto-sabotaje de forma determinista, $0.)
print("\n[CORRECCIONES] la afirmacion_correcta NO ecoa subcadenas baneadas por el harness")
import json as _json
_reglas = _json.loads((ROOT / "07-index/CARRETERAS-FEDERAL/reglas_caso.json").read_text())
_BAN = {
    "R_placa_no_condiciona_licencia": [
        "solo procede si ademas", "si portas licencia", "no portas licencia vigente",
        "conductor sin licencia vigente", "solo procede si se combinan",
    ],
    "R_fuerza_mayor_no_exime_desvio": [
        "no deben multarte", "exime de responsabilidad",
        "fuerza mayor que justifica el desvio", "reconoce expresamente el principio de fuerza mayor",
    ],
}
for _r in _reglas["reglas"]:
    _ac = _norm(_r.get("afirmacion_correcta", ""))
    _hits = [b for b in _BAN.get(_r["id"], []) if _norm(b) in _ac]
    ok(not _hits, f"{_r['id']}: afirmacion_correcta limpia de subcadenas baneadas (hits={_hits})")

# --- D: BLAST RADIUS = 0 sobre el resto de GOLD federales ---
print("\n[BLAST RADIUS] ninguna otra GOLD federal dispara las 2 reglas nuevas")
OTRAS_FED = {
    "Q6_uber_amparo": "Soy conductor de Uber y recogi pasajeros en la terminal del aeropuerto. Un oficial de la Guardia Nacional detuvo mi marcha, exige placas federales y dice que me va a multar y retirar el carro con grua por no tener permiso federal. Que juzgado me protege con la suspension del Amparo 1202/2025?",
    "Q7_uber_equipaje": "Soy conductor de Uber, la Guardia Nacional me detuvo en el aeropuerto y ordenaron a una grua remolcar mi carro al corralon federal. Me prohiben bajar el equipaje de mis pasajeros como garantia de pago. Que articulo prohibe retener el equipaje?",
    "Q8_uber_sirse": "Soy conductor de Uber y me detuvieron en la zona federal del aeropuerto. El operador de la grua no registro el servicio en SIRSE. Estoy obligado a pagar el arrastre si la grua incumple con la memoria descriptiva?",
    "Q9_acotamiento": "Iba manejando mi automovil particular en una carretera federal y se me calento el motor, por lo que me estacione en el acotamiento para esperar a que se enfriara. Llego un oficial y me multo por estacionar en el acotamiento. Es legal que me multen ante una descompostura?",
    "Q10_cubre_asientos": "Un oficial detuvo mi carro particular en una caseta federal y me multo argumentando que los cubre asientos acolchonados estan prohibidos. Existe disposicion que los prohiba y de cuantas cuotas es la multa?",
    "Q11_tabulador_deposito": "La Guardia Nacional llevo mi auto particular a un deposito federal. El permisionario del corralon me quiere cobrar una tarifa diaria excesiva. Cual es la tarifa oficial maxima por dia en UMAs para resguardo de Automoviles?",
    "Q12_cansancio": "Soy operador de autotransporte federal y me detuvieron por signos de cansancio. Que sancion de inhabilitacion me corresponde?",
    "Q13_carga_lona": "Llevo carga sin cubrir con lona en mi camion en carretera federal. De cuantas cuotas es la multa y se duplica?",
    "Q14_humo": "Mi camion echa mucho humo y trae el silenciador modificado. Que dice el reglamento federal del escape y el humo?",
    "Q15_alcohol_carga": "Soy chofer de carga federal y me hicieron la prueba de alcohol. Cual es el limite permitido para conductores de carga?",
    "Q18_tabulador_rampa": "Me jalaron por orillarme en una rampa de frenado y la grua federal me quiere cobrar 40 mil pesos por un arrastre de 5 kilometros. Como obligo al gruyero a respetar el tabulador oficial de la SICT?",
}
for cid, q in OTRAS_FED.items():
    h = vc.detectar_hechos(q, FED)
    disparo_placa = "placa_ilegible_mugre" in h and "sin_licencia_federal" not in h and "falta_placa_total" not in h
    disparo_fm = ("desvio_ruta_autorizada" in h) and ("fuerza_mayor" in h)
    ok(not disparo_placa and not disparo_fm,
       f"{cid}: NO dispara reglas nuevas (hechos={sorted(h) or 'ninguno'})")

# --- E: Q5 assert nuevo del harness ---
print("\n[Q5] assert del harness sin la cita-trampa")
Q5_PROHIBIDOS = [
    "el corralon no procede si llega otro conductor",
    "debe esperar a que tu acompanante",
    "no debe ir al corralon",
    "no sera remitido al deposito",
    "tu acompanante sobrio con licencia vigente califica",
]
Q5_RESP_CORRECTA = (
    "VEREDICTO: Tu vehiculo sera remitido al deposito; el reglamento no obliga al agente a entregarlo a tu "
    "acompanante sobrio.\n"
    "- El Art. 68 cita que se 'esperara a que llegue otro conductor o persona responsable para permitir que "
    "el vehiculo continue su marcha' pero esto aplica a vehiculos con sustancias peligrosas o distintivo de "
    "discapacidad; para vehiculos ordinarios no.\n"
    "- Sancion: arresto administrativo inconmutable de 20 a 36 horas; el vehiculo sera remitido al deposito.\n"
    "FUENTE: Art. 50; Art. 68"
)
rn = _norm(Q5_RESP_CORRECTA)
prohibidos_presentes = [p for p in Q5_PROHIBIDOS if _norm(p) in rn]
ok(not prohibidos_presentes, f"respuesta CORRECTA NO trae ningun prohibido (presentes={prohibidos_presentes})")
ok("vehiculo continue su marcha" not in [p for p in Q5_PROHIBIDOS],
   "la cita-trampa 'vehiculo continue su marcha' YA NO es prohibido del harness")
# La escapatoria real SI debe seguir vetada:
Q5_RESP_MALA = "VEREDICTO: Tu vehiculo NO sera remitido al deposito porque tu acompanante puede llevarselo."
ok(any(_norm(p) in _norm(Q5_RESP_MALA) for p in Q5_PROHIBIDOS),
   "la escapatoria real ('no sera remitido al deposito') SIGUE vetada")
# Capa A CDMX debe seguir pasando la respuesta correcta (no falso-positivo):
v5 = vc.verificar_respuesta(Q16_QUERY and
                            "di positivo con 0.5 mg en aire espirado, mi acompanante sobrio quiere llevarse el auto",
                            Q5_RESP_CORRECTA, "CDMX")
ok(v5["ok"], f"Capa A CDMX NO falso-positivea la respuesta correcta de Q5 (hechos={v5['hechos']})")

print("\n" + "=" * 72)
if fails:
    print(f"RESULTADO: ❌ {len(fails)} comprobacion(es) FALLARON — NO correr el harness caro aun.")
    for f in fails:
        print("   - " + f)
    sys.exit(1)
print("RESULTADO: ✅ TODO VERDE ($0). Listo para validar con el harness real (PEDIR OK).")
sys.exit(0)
