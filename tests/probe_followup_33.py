# -*- coding: utf-8 -*-
"""
probe_followup_33.py — Validación $0 del HANDOFF_MVP_2026-09-29_33 (memoria
conversacional, OPCIÓN A). Sin API: solo el módulo compartido followup.py y la
firma de reescribir_query_con_contexto(neutro=...).

Correr: venv/bin/python tests/probe_followup_33.py
"""
import os
import sys
import inspect

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import followup
import search as search_mod

PASARON = 0
FALLARON = 0


def check(nombre, cond, detalle=""):
    global PASARON, FALLARON
    if cond:
        PASARON += 1
        print(f"  PASS  {nombre}")
    else:
        FALLARON += 1
        print(f"  FAIL  {nombre}  {detalle}")


BOT = {"rol": "bot", "contenido": (
    "SÍ es viable. La prenda de acciones se constituye mediante contrato escrito e "
    "inscripción en el libro de registro de accionistas (Art. 229 LGSM) y el "
    "fideicomiso de garantía requiere constar en escritura pública ante notario e "
    "inscribirse en el Registro Único de Garantías Mobiliarias (Art. 381 y 400 LGTOC). "
    "FUENTE: Art. 381 LGTOC")}
USER1 = {"rol": "user", "contenido": (
    "Una empresa constituida como S.A. de C.V., dedicada exclusivamente al "
    "autotransporte federal de carga y con un 49% de capital extranjero, busca un "
    "crédito millonario con un banco internacional. El banco exige dos garantías: "
    "primero, que todos los socios den en prenda sus acciones; y segundo, que los "
    "ingresos diarios del negocio se concentren en un fideicomiso de garantía. "
    "¿Es viable estructurar esto en México y qué formalidad legal específica "
    "requiere la creación de dicho fideicomiso?")}

print("== 1. Clasificador _es_followup: casos base del handoff §4.1 ==")
check("followup deíctico clásico (#34)",
      followup._es_followup("¿y qué pasa si mi cliente no tiene esos documentos?", [BOT]))
check("consulta independiente NO es followup",
      not followup._es_followup("consulta nueva independiente sobre despido", [BOT]))
check("primer turno (historial vacío) nunca es followup",
      not followup._es_followup("¿y qué pasa si eso no aplica?", []))
check("sin turno bot previo NO es followup",
      not followup._es_followup("explícame más", [USER1]))

print("\n== 2. CADENA REAL DE PRUEBA DEL USUARIO (4 turnos, CORPORATIVO) ==")
q1 = USER1["contenido"]
q2 = ("Si uno de los socios minoritarios se niega a entregar las suyas para "
      "cumplir con esa exigencia, ¿pueden los mayoritarios obligarlo mediante "
      "una resolución aprobada en asamblea extraordinaria?")
q3 = ("Supongamos que sí logran convencerlo y firman todo. Si en el mes 10 dejan "
      "de pagar el crédito, ¿cuál es el procedimiento extrajudicial exacto para "
      "que la institución se cobre con lo que hay ahí administrado?")
q4 = ("Tomando en cuenta el giro exacto de la compañía que te mencioné en mi "
      "primer mensaje, ¿deberían solicitar alguna resolución favorable o dar un "
      "aviso previo a la Secretaría de Economía en caso de que la institución "
      "extranjera termine adjudicándose eso por la falta de pago?")

check("T1 (sin historial) NO es followup", not followup._es_followup(q1, []))
check("T2 'las suyas… esa exigencia' SÍ es followup",
      followup._es_followup(q2, [USER1, BOT]))
check("T3 'convencerlo… lo que hay ahí' SÍ es followup",
      followup._es_followup(q3, [USER1, BOT, {"rol": "user", "contenido": q2}, BOT]))
check("T4 'te mencioné en mi primer mensaje… adjudicándose eso' SÍ es followup",
      followup._es_followup(q4, [USER1, BOT, {"rol": "user", "contenido": q2}, BOT]))

print("\n== 3. _contexto_turno_anterior con formato FRONTEND {rol, contenido} ==")
hist = [USER1, BOT, {"rol": "user", "contenido": q2}, BOT]
ctx = followup._contexto_turno_anterior(hist)
check("contexto no vacío", bool(ctx))
check("contexto incluye preguntas previas del hilo", "Preguntas previas" in ctx)
check("contexto incluye la pregunta del T1 (S.A. de C.V.)", "S.A. de C.V." in ctx)
check("contexto extrae Art. del texto del bot (sin chunks)", "Art. 381" in ctx)
check("contexto incluye extracto de respuesta previa", "Respuesta previa" in ctx)

print("\n== 4. Compatibilidad formato app.py {rol, texto, chunks} (vial intacto) ==")
hist_vial = [
    {"rol": "user", "texto": "me pararon los tránsitos", "chunks": []},
    {"rol": "bot", "texto": "El oficial debe fundar la multa. FUENTE: Art. 67",
     "chunks": [{"chunk": {"articulo": "67", "fraccion": "I"}}]},
]
ctx_vial = followup._contexto_turno_anterior(hist_vial)
check("formato vial: pregunta previa leída de 'texto'", "me pararon" in ctx_vial)
check("formato vial: Art/Frac desde chunks", "Art. 67, Frac. I" in ctx_vial)
check("followup vial clásico detectado",
      followup._es_followup("citame el articulo para el oficial", hist_vial))

print("\n== 5. sanear_historial (guardas §3.1a) ==")
s = followup.sanear_historial([{"rol": "user", "contenido": "a" * 5000}])
check("contenido truncado a 2000", len(s[0]["contenido"]) == 2000)
s = followup.sanear_historial([{"rol": x, "contenido": "hola"} for x in
                               ["user", "bot"] * 12])
check("máx 10 entradas", len(s) == 10)
s = followup.sanear_historial([{"rol": "hacker", "contenido": "x"}, "basura",
                               {"rol": "bot"}, {"rol": "bot", "contenido": "ok"}])
check("roles inválidos y vacíos descartados", s == [{"rol": "bot", "contenido": "ok"}])
check("None tolerado", followup.sanear_historial(None) == [])

print("\n== 6. Firma de reescribir_query_con_contexto(neutro=...) §3.2 ==")
sig = inspect.signature(search_mod.reescribir_query_con_contexto)
check("parámetro neutro existe con default False",
      "neutro" in sig.parameters and sig.parameters["neutro"].default is False)
check("REESCRITURA_SYSTEM_PROMPT_ESCUDO definido y neutro",
      hasattr(search_mod, "REESCRITURA_SYSTEM_PROMPT_ESCUDO")
      and "transito" not in search_mod.REESCRITURA_SYSTEM_PROMPT_ESCUDO.lower())
check("prompt vial intacto (menciona transito)",
      "transito" in search_mod.REESCRITURA_SYSTEM_PROMPT.lower())
# fallback sin key: retorna la query sin cambios ($0, sin red)
os.environ.pop("ANTHROPIC_API_KEY", None)
r = search_mod.reescribir_query_con_contexto("¿y si eso no aplica?", "ctx", "", neutro=True)
check("fallback sin key = query original", r == "¿y si eso no aplica?")
r = search_mod.reescribir_query_con_contexto("q", "", "falsa", neutro=True)
check("fallback sin contexto = query original", r == "q")

print("\n== 7. app.py importa del módulo compartido (UNA sola copia) §4.3 ==")
src_app = open(os.path.join(BASE, "app.py"), encoding="utf-8").read()
check("app.py importa followup", "from followup import" in src_app)
check("app.py ya NO define _es_followup local",
      "def _es_followup" not in src_app)
check("app.py ya NO define _RE_FOLLOWUP local",
      "_RE_FOLLOWUP = re.compile" not in src_app)

print("\n== 8. api.py: ConsultaRequest.historial presente ==")
src_api = open(os.path.join(BASE, "api.py"), encoding="utf-8").read()
check("ConsultaRequest tiene historial", "historial: Optional[List[dict]]" in src_api)
check("stream usa sanear_historial", "followup_mod.sanear_historial(req.historial)" in src_api)
check("stream salta cache en follow-up", "not _es_fu) else None" in src_api)
check("_procesar_query acepta historial", "historial: Optional[list] = None" in src_api)
check("_procesar_query pasa contexto_previo al generador",
      "contexto_previo = _ctx_prev" in src_api)
check("meta_loop anota followup", 'meta_loop["followup"] = _es_fu' in src_api)

print("\n" + "=" * 60)
print(f"RESULTADO: {PASARON} PASS / {FALLARON} FAIL")
if FALLARON == 0:
    print("TODO VERDE — probe_followup_33 ($0)")
    sys.exit(0)
sys.exit(1)
