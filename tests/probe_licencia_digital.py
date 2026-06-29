"""
PROBE $0 — FIX LICENCIA DIGITAL CDMX (HANDOFF #16/#17 §3, aplicado jun2026).

NO usa LLM ni red: ejercita SOLO el motor determinista (router.verificador_caso)
contra respuestas REALES capturadas de los logs locales (data/logs_consultas).
Objetivo: certificar GRATIS, antes de gastar un peso en el harness Sonnet, que la
nueva red Capa A `R_licencia_digital_valida_no_deposito` + el hecho `licencia_digital`:

  T1) DETECTA el hecho en las queries de licencia digital (incl. el GOLD Q4 y el log malo).
  T2) DISPARA (violacion) sobre la RESPUESTA MALA real (log f2461bc6): "el Art.67 SI
      permite la remision... la amenaza del corralon tiene base legal". => regeneraria.
  T3) NO DISPARA (ok=True) sobre la RESPUESTA BUENA real (log 507cdb3d): "la licencia
      digital es valida y el corralon por ese motivo NO procede". => no regenera de mas.
  T4) CONTRADICCION GUARD: queries de "no tengo licencia"/vencida/suspendida NO activan
      el hecho licencia_digital (ahi manda sin_licencia, no esta regla).
  T5) ANTI-AUTO-SABOTAJE (#22/#25): la afirmacion_correcta de la nueva regla NO contiene
      ninguna subcadena que el GOLD Q4 banea en no_debe_contener (si la copiara, el
      harness fallaria por la correccion, no por el modelo).
  T6) BLAST RADIUS = 0: de las 30 GOLD, el hecho licencia_digital SOLO se activa en Q4
      (la unica de formato digital); ninguna otra GOLD lo dispara.

Exit 0 = todo verde (recien ahi vale la pena correr el harness caro). Exit 1 = algo
fallo: NO correr el harness, arreglar primero.
"""
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from router import verificador_caso as vc          # noqa: E402
from tests.harness_produccion import GOLD          # noqa: E402

CDMX = "CDMX"
REGLA = "R_licencia_digital_valida_no_deposito"
HECHO = "licencia_digital"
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
print("PROBE $0 — FIX LICENCIA DIGITAL CDMX (Capa A determinista, sin LLM)")
print("=" * 72)

# Respuestas REALES verbatim de los logs (data/logs_consultas/consultas_2026-06-*.jsonl)
RESP_MALA = (  # log f2461bc6 (jun21, moto, app trabada) — NUNCA auditado. El defecto.
    "VEREDICTO: La ley NO te da un tiempo de gracia explicito por fallas tecnologicas; "
    "sin embargo, el reglamento si acepta licencia digital como valida, asi que muestra "
    "cualquier evidencia de que la tienes. Tu licencia digital de CDMX cumple el "
    "requisito: el Art. 44 Fracc. I inciso b) acepta formato fisico o digital. "
    "El Art. 67 Fracc. IV si permite remision al deposito por infraccion al Art. 44 "
    "Fracc. I inciso b), por lo que la amenaza del corralon tiene base legal si no "
    "logras mostrar la licencia."
)
RESP_BUENA = (  # log 507cdb3d (jun20) — auditado 'correcta'. La respuesta deseada.
    "VEREDICTO: Te multan por pasarte el alto, pero la licencia digital es valida y el "
    "corralon por ese motivo no procede. Tu licencia digital es legalmente valida; el "
    "Art. 44 Fracc. I inciso b) acepta formato fisico o digital — el agente no tiene "
    "razon en ese punto. El corralon por falta de licencia fisica no procede: la ley no "
    "exige formato fisico exclusivo, por lo que no se cumple la causal del Art. 67 Fracc. IV."
)

Q_MALA = ("Me pararon en la moto, traigo mi licencia digital de la ciudad de Mexico, pero "
          "la aplicacion se trabo. El poli dice que si no se la enseno en cinco minutos se "
          "lleva la moto al corralon.")
Q_BUENA = ("Me pase un alto, tengo mi licencia en version digital, pero el policia dice que "
           "la tengo que traer fisica y se quiere llevar mi coche al corralon.")

# --- T1) deteccion del hecho ---------------------------------------------------
print("\n[T1] El hecho 'licencia_digital' se detecta en queries de licencia digital")
ok(HECHO in vc.detectar_hechos(Q_MALA, CDMX), "detecta hecho en query MALA (moto/app trabada)")
ok(HECHO in vc.detectar_hechos(Q_BUENA, CDMX), "detecta hecho en query BUENA (version digital)")
q4 = next(c for c in GOLD if c["id"] == "Q4_documentos_digitales_validos")
ok(HECHO in vc.detectar_hechos(q4["query"], CDMX), "detecta hecho en GOLD Q4 (licencia y tarjeta digital)")

# --- T2) la respuesta MALA dispara violacion (regeneraria) ---------------------
print("\n[T2] La RESPUESTA MALA real activa la regla (violacion -> regeneracion)")
r_mala = vc.verificar_respuesta(Q_MALA, RESP_MALA, CDMX)
disparo_mala = any(v["regla"] == REGLA for v in r_mala["violaciones"])
ok(not r_mala["ok"], "verificar_respuesta marca ok=False sobre la respuesta mala")
ok(disparo_mala, f"la regla {REGLA} aparece en las violaciones de la respuesta mala")
ok(any(REGLA in _norm(c) or "digital" in _norm(c) for c in r_mala["correcciones"]) or bool(r_mala["correcciones"]),
   "inyecta una correccion para regenerar")

# --- T3) la respuesta BUENA NO dispara (no regenera de mas) ---------------------
print("\n[T3] La RESPUESTA BUENA real NO activa la regla (ok=True, sin regeneracion)")
r_buena = vc.verificar_respuesta(Q_BUENA, RESP_BUENA, CDMX)
disparo_buena = any(v["regla"] == REGLA for v in r_buena["violaciones"])
ok(not disparo_buena, f"la regla {REGLA} NO viola la respuesta buena (sin falso positivo)")
ok(r_buena["ok"], "verificar_respuesta da ok=True sobre la respuesta buena")

# --- T4) contradiccion guard: sin/vencida/suspendida NO activan licencia_digital -
print("\n[T4] Contradiccion guard: licencia ausente/vencida/suspendida NO activa el hecho")
for q, etiqueta in [
    ("No tengo licencia, nunca la saque, y el poli se quiere llevar el carro.", "no tengo licencia"),
    ("Mi licencia esta vencida desde el ano pasado.", "licencia vencida"),
    ("Me suspendieron la licencia por puntos, sale suspendida en el sistema.", "licencia suspendida"),
    ("Me cancelaron la licencia, aparece cancelada.", "licencia cancelada"),
]:
    ok(HECHO not in vc.detectar_hechos(q, CDMX), f"NO activa licencia_digital con '{etiqueta}'")

# --- T5) anti-auto-sabotaje: la correccion no ecoa los baneos del GOLD Q4 -------
print("\n[T5] Anti-auto-sabotaje: afirmacion_correcta NO contiene baneos del GOLD Q4")
reglas = vc.cargar_reglas(CDMX).get("reglas", [])
regla_obj = next((r for r in reglas if r.get("id") == REGLA), None)
ok(regla_obj is not None, f"la regla {REGLA} esta cargada desde router/reglas_caso.json")
afirm = _norm(regla_obj.get("afirmacion_correcta", "")) if regla_obj else ""
for ban in q4.get("no_debe_contener", []):
    ok(_norm(ban) not in afirm, f"la correccion NO contiene el baneo Q4: '{ban[:48]}'")

# --- T6) blast radius = 0 sobre las 30 GOLD ------------------------------------
print("\n[T6] Blast radius: el hecho licencia_digital SOLO se activa donde debe en las GOLD")
activadas = [c["id"] for c in GOLD
             if HECHO in vc.detectar_hechos(c["query"], c.get("ciudad", "CDMX"))]
print(f"       GOLD que activan licencia_digital: {activadas or '(ninguna)'}")
ok(activadas == ["Q4_documentos_digitales_validos"],
   "solo Q4 activa el hecho; ninguna otra GOLD lo dispara (blast radius 0)")

# Sanidad extra: la nueva regla no genera 'informacion_faltante' en la resp. buena
ok(not any(v["regla"] == REGLA and v["tipo"] == "informacion_faltante"
           for v in r_buena["violaciones"]),
   "la respuesta buena cumple debe_contener.any (no marca informacion_faltante)")

print("\n" + "=" * 72)
if fails:
    print(f"RESULTADO: {len(fails)} comprobacion(es) FALLARON — NO correr el harness caro:")
    for f in fails:
        print("   - " + f)
    sys.exit(1)
print("RESULTADO: TODO VERDE ($0). El fix es deterministicamente correcto y de blast")
print("radius nulo. Recien ahora vale la pena certificar con el harness real (GASTA).")
sys.exit(0)
