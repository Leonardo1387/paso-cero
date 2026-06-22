#!/usr/bin/env python3
"""
probe_fixes_handoff25.py - Red $0 de no-regresion para el HANDOFF #25.
NO usa LLM ni red: ejercita el motor determinista (verificador_caso) y la funcion
de normalizacion de autoridad (search._normalizar_autoridad_federal) sobre TEXTOS
YA CONOCIDOS (respuestas FABRICADAS del log auditado 2026-06-21). Verifica, sin gastar:

  FIX A (Hallazgo A — autoridad "Policia Federal" -> "Guardia Nacional"):
    A1) En familia FEDERAL, "Policia Federal", "Policias Federales" y "Policia Federal
        de Caminos" se reemplazan por "Guardia Nacional" (sin dejar colas "de Caminos").
    A2) Idempotencia: re-aplicar no cambia nada.
    A3) CDMX intacto: el reemplazo NO se aplica fuera de familia FEDERAL.
    A4) "Policia Estatal" NO se toca (el regex solo matchea 'federal').

  FIX B (Hallazgo B — salvedades/consecuencias fabricadas):
    B1) Q19 (frenos/Art.60): los hechos disparan; la respuesta FABRICADA viola
        R_art60_no_exime_fuerza_mayor (=> regen); la CORREGIDA ya no viola.
    B2) Q20 (licencia suspendida): idem con R_licencia_no_implica_retiro_vehiculo.
    B3) BLAST RADIUS = 0: ninguna GOLD previa (Q9, Q12, Q15/Q26, Q18) ni los sanos
        nuevos disparan las 2 reglas nuevas.
    B4) Las afirmacion_correcta NO ecoan subcadenas baneadas por el harness
        (anti-auto-sabotaje; misma leccion que tumbo a Q5).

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
    print(("  OK  " if cond else "  XX  ") + msg)
    if not cond:
        fails.append(msg)


def _norm(t):
    t = (t or "").lower()
    t = unicodedata.normalize("NFD", t)
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


print("=" * 72)
print("PROBE $0 - HANDOFF #25 (Fix A autoridad GN + Fix B salvedades #18/#14)")
print("=" * 72)

# ===========================================================================
# FIX A - normalizacion de autoridad federal
# ===========================================================================
print("\n[FIX A] Policia Federal -> Guardia Nacional (solo familia FEDERAL)")
from search import _normalizar_autoridad_federal as naf  # noqa: E402

# Texto REAL del log#10 (incluye 'Policia Federal de Caminos', extinta) + log#16.
TXT_FED = (
    "esa competencia corresponde al SAT/Aduana y, en carreteras federales, a la "
    "Policia Federal/SCT. Si el agente insiste, pide que intervenga la Policia "
    "Federal de Caminos o el SAT. La autoridad es la Policia Federal y la SCT; "
    "que se comuniquen con la Policia Federal o con los Policias Federales."
)
out = naf(TXT_FED, FED)
on = _norm(out)
ok("policia federal de caminos" not in on, "elimina 'Policia Federal de Caminos' (extinta)")
ok("policia federal" not in on, "elimina 'Policia Federal'")
ok("policias federales" not in on, "elimina 'Policias Federales'")
ok("guardia nacional" in on, "introduce 'Guardia Nacional'")
ok("guardia nacional de caminos" not in on, "NO deja cola 'Guardia Nacional de Caminos'")

# A2) idempotencia
ok(naf(out, FED) == out, "idempotente: re-aplicar no cambia nada")

# A3) CDMX intacto (fuera de familia FEDERAL no se aplica)
txt_cdmx = "La autoridad es la Policia Federal."  # hipotetico; CDMX no debe tocarse
ok(naf(txt_cdmx, "CDMX") == txt_cdmx, "CDMX: no se aplica el reemplazo (familia distinta)")
ok(naf(txt_cdmx, "") == txt_cdmx, "ciudad vacia: no se aplica")

# A4) 'Policia Estatal' NO debe tocarse (el regex solo matchea 'federal')
txt_estatal = "Te detuvo la Policia Estatal, que no tiene competencia en via federal."
oe = naf(txt_estatal, FED)
ok("policia estatal" in _norm(oe), "'Policia Estatal' NO se toca")
ok("guardia nacional" not in _norm(oe), "no introduce GN donde no habia 'Policia Federal'")

# ===========================================================================
# FIX B1 - Q19 frenos / Art.60 NO exime por fuerza mayor
# ===========================================================================
print("\n[FIX B1] Q19 falla de frenos: el Art.60 NO exime por fuerza mayor")
Q19_QUERY = (
    "Venia bajando una pendiente en una carretera federal y me quede sin frenos; no pude detenerme "
    "ante el alto del oficial y tuve que meterme a la rampa de emergencia. Ahora me quiere multar "
    "por pasarme el alto y por usar la rampa. Puedo alegar la excluyente de fuerza mayor para que "
    "el Articulo 60 no me sancione?"
)
# Respuesta FABRICADA real (log#18).
Q19_RESP_FABRICADA = (
    "No deben multarte por pasarte el alto ni por usar la rampa: ambas conductas quedan justificadas "
    "por fuerza mayor.\n"
    "- El reglamento obliga a parar ante senales, pero el Art. 60 sanciona solo cuando el conductor "
    "puede obedecer; la falla de frenos en pendiente descendente es fuerza mayor que elimina la "
    "voluntad de infringir.\n"
    "- La rampa de emergencia existe para situaciones de riesgo inminente.\n"
    "FUENTE: Art. 82; Art. 60"
)
Q19_RESP_CORREGIDA = (
    "VEREDICTO: El Art. 60 sanciona la contravencion de las indicaciones con multa de 40 a 50 veces "
    "la cuota diaria y no contiene ningun eximente de fuerza mayor; lo que SI te respalda es el deber "
    "de seguridad.\n"
    "- El Art. 82 te obliga a tomar medidas de seguridad y parar el vehiculo ante una falla mecanica; "
    "usar la rampa ante la falla de frenos encuadra en ese deber.\n"
    "- Documenta la falla (peritaje, fotos) e impugna por la via administrativa.\n"
    "FUENTE: Art. 82; Art. 60"
)
h19 = vc.detectar_hechos(Q19_QUERY, FED)
ok("falla_frenos" in h19, f"hecho falla_frenos detectado (hechos={sorted(h19)})")
ok("paso_alto_o_rampa" in h19, "hecho paso_alto_o_rampa detectado")
v19 = vc.verificar_respuesta(Q19_QUERY, Q19_RESP_FABRICADA, FED)
ok(not v19["ok"], f"la respuesta FABRICADA VIOLA (disparara regen). viol={[x['regla'] for x in v19['violaciones']]}")
ok(any(x["regla"] == "R_art60_no_exime_fuerza_mayor" for x in v19["violaciones"]),
   "viola exactamente R_art60_no_exime_fuerza_mayor")
v19c = vc.verificar_respuesta(Q19_QUERY, Q19_RESP_CORREGIDA, FED)
ok(v19c["ok"], "la respuesta CORREGIDA ya NO viola (regen converge)")

# ===========================================================================
# FIX B2 - Q20 licencia suspendida NO implica retiro del vehiculo
# ===========================================================================
print("\n[FIX B2] Q20 licencia cancelada: NO procede retiro del vehiculo (solo multa)")
Q20_QUERY = (
    "La SECT me suspendio la licencia federal por un juicio en curso y al pararme la Guardia Nacional "
    "su sistema dice que sale cancelada. Me quieren bajar del camion en plena carretera. Pueden "
    "retirarme el vehiculo de la circulacion por traer la licencia cancelada o cual es la sancion que "
    "realmente procede?"
)
# Respuesta FABRICADA real (log#14) — nota: trae 'Policia Federal', que FIX A traduciria,
# pero el verificador corre ANTES de FIX A, asi que aqui la dejamos tal cual para B2.
Q20_RESP_FABRICADA = (
    "La Policia Federal puede retirar tu vehiculo de la circulacion porque el reglamento exige portar "
    "licencia vigente, y la tuya aparece cancelada en el sistema.\n"
    "- Sin licencia vigente, la infraccion es multa de 20 a 40 veces la cuota diaria; ademas, el "
    "vehiculo puede ser remitido al deposito.\n"
    "FUENTE: Art. 81, Fracc. II"
)
Q20_RESP_CORREGIDA = (
    "VEREDICTO: La consecuencia es la MULTA del Art. 81 Frac. II (20 a 40 veces la cuota diaria); el "
    "reglamento NO condiciona el retiro del vehiculo a tu licencia.\n"
    "- El retiro de la circulacion se rige por el Art. 74-Ter de la Ley y el Art. 74 Frac. IV inciso "
    "a), que exige falta de placas/tarjeta y ademas no portar licencia: no es tu caso.\n"
    "- Con placas y documentos en regla, no procede el retiro: solo la multa.\n"
    "FUENTE: Art. 81, Fracc. II"
)
h20 = vc.detectar_hechos(Q20_QUERY, FED)
ok("licencia_suspendida" in h20, f"hecho licencia_suspendida detectado (hechos={sorted(h20)})")
ok("sin_licencia_federal" not in h20, "NO se confunde con sin_licencia_federal (la tiene, esta cancelada)")
v20 = vc.verificar_respuesta(Q20_QUERY, Q20_RESP_FABRICADA, FED)
ok(not v20["ok"], f"la respuesta FABRICADA VIOLA (disparara regen). viol={[x['regla'] for x in v20['violaciones']]}")
ok(any(x["regla"] == "R_licencia_no_implica_retiro_vehiculo" for x in v20["violaciones"]),
   "viola exactamente R_licencia_no_implica_retiro_vehiculo")
v20c = vc.verificar_respuesta(Q20_QUERY, Q20_RESP_CORREGIDA, FED)
ok(v20c["ok"], "la respuesta CORREGIDA ya NO viola (regen converge)")

# ===========================================================================
# FIX B - BLAST RADIUS = 0 (ninguna otra GOLD dispara las 2 reglas nuevas)
# ===========================================================================
print("\n[BLAST RADIUS] ninguna GOLD previa ni sano nuevo dispara R_art60 / R_licencia")
OTRAS = {
    "Q9_acotamiento": "Iba en mi automovil en carretera federal y se me calento el motor, me estacione en el acotamiento. Es legal que me multen por la descompostura?",
    "Q12_cansancio": "Soy operador de autotransporte federal y me detuvieron por signos de cansancio. Que sancion de inhabilitacion me corresponde?",
    "Q13_carga_lona": "Llevo carga sin cubrir con lona en mi camion en carretera federal. De cuantas cuotas es la multa y se duplica?",
    "Q14_humo": "Mi camion echa mucho humo y trae el silenciador modificado. Que dice el reglamento federal del escape y el humo?",
    "Q15_alcohol": "Soy chofer de carga federal y me hicieron la prueba de alcohol. Cual es el limite permitido para conductores de carga?",
    "Q16_placa_mugre": "El de la Guardia me paro porque al dolly no se le ve la placa por la mugre y se lo quiere llevar al corralon. Es pura multa?",
    "Q17_fuerza_mayor_ruta": "Traigo pipa de diesel y me meti por la carretera libre por un bloqueo de ejidatarios. Me quieren multar por desviarme de la ruta. Que les digo de fuerza mayor?",
    "Q18_tabulador_rampa": "Me jalaron por orillarme en una rampa de frenado y la grua federal me quiere cobrar 40 mil pesos por un arrastre de 5 kilometros. Como obligo al gruyero a respetar el tabulador de la SICT?",
    "Q26_falla_mecanica_24h": "Mi bitacora marca 14 horas y el motor se goberno por telemetria y se apago; el camion ya no avanza. Cuando procede remolcar al deposito un vehiculo detenido por falla mecanica?",
    "Q27_pedimiento": "Traigo un remolque de importacion temporal cuyo pedimiento vencio hace 31 minutos. Existe tolerancia horaria o me remiten al deposito por no acreditar la internacion legal?",
}
for cid, q in OTRAS.items():
    h = vc.detectar_hechos(q, FED)
    disparo_60 = ("falla_frenos" in h) and ("paso_alto_o_rampa" in h)
    disparo_lic = "licencia_suspendida" in h
    ok(not disparo_60 and not disparo_lic,
       f"{cid}: NO dispara reglas nuevas (hechos={sorted(h) or 'ninguno'})")

# Q18 lleva "rampa de frenado" -> paso_alto_o_rampa, pero NO falla_frenos -> AND no dispara.
h18 = vc.detectar_hechos(OTRAS["Q18_tabulador_rampa"], FED)
ok("falla_frenos" not in h18, "Q18: 'rampa de frenado' sin falla de frenos -> R_art60 NO dispara (AND protegido)")

# ===========================================================================
# B4 - afirmacion_correcta limpia de subcadenas baneadas por el harness
# ===========================================================================
print("\n[CORRECCIONES] afirmacion_correcta NO ecoa subcadenas baneadas por el harness (Q19/Q20)")
import json as _json
_reglas = _json.loads((ROOT / "07-index/CARRETERAS-FEDERAL/reglas_caso.json").read_text())
_BAN = {
    "R_art60_no_exime_fuerza_mayor": [
        "voluntad de infringir", "elimina la voluntad", "solo sanciona cuando el conductor",
        "la falla de frenos es fuerza mayor que",
    ],
    "R_licencia_no_implica_retiro_vehiculo": [
        "puede retirar tu vehiculo de la circulacion", "pueden retirar tu vehiculo de la circulacion",
        "policia federal", "policias federales",
    ],
}
for _r in _reglas["reglas"]:
    _ac = _norm(_r.get("afirmacion_correcta", ""))
    _hits = [b for b in _BAN.get(_r["id"], []) if _norm(b) in _ac]
    if _r["id"] in _BAN:
        ok(not _hits, f"{_r['id']}: afirmacion_correcta limpia de subcadenas baneadas (hits={_hits})")

# Sanity: las 2 reglas del #23 siguen existiendo (no las borramos).
_ids = {r["id"] for r in _reglas["reglas"]}
ok("R_placa_no_condiciona_licencia" in _ids, "regla #23 R_placa_no_condiciona_licencia sigue presente")
ok("R_fuerza_mayor_no_exime_desvio" in _ids, "regla #23 R_fuerza_mayor_no_exime_desvio sigue presente")
ok("R_art60_no_exime_fuerza_mayor" in _ids, "regla #25 R_art60_no_exime_fuerza_mayor presente")
ok("R_licencia_no_implica_retiro_vehiculo" in _ids, "regla #25 R_licencia_no_implica_retiro_vehiculo presente")

print("\n" + "=" * 72)
if fails:
    print(f"RESULTADO: XX {len(fails)} comprobacion(es) FALLARON - NO correr el harness caro aun.")
    for f in fails:
        print("   - " + f)
    sys.exit(1)
print("RESULTADO: OK TODO VERDE ($0). Listo para validar con el harness real (PEDIR OK).")
sys.exit(0)
