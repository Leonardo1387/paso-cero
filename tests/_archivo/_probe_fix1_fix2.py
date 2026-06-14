#!/usr/bin/env python3
"""
Probe $0 para FIX #1 (sancion-line gate en evaluar_contexto_local) y
FIX #2 (guardrail anti-excepcion en validar_groundedness).

NO hace llamadas API: ambos fixes son CAPA-1 determinista. Para que el
guardrail nunca escale a CAPA 2 (Haiku), todas las llamadas usan api_key="".

Imprime PASS/FAIL por caso y un resumen final. Exit code != 0 si algun caso falla.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import search  # noqa: E402

FALLOS = []


def chk(nombre, cond):
    estado = "PASS" if cond else "FAIL"
    print(f"  [{estado}] {nombre}")
    if not cond:
        FALLOS.append(nombre)


def _chunk(art, texto, score=8.0):
    return {"chunk": {"articulo": str(art), "texto": texto, "fraccion": ""},
            "rerank_score": score}


print("=" * 70)
print("FIX #2 — Guardrail anti-excepcion inventada (validar_groundedness)")
print("=" * 70)

# ---- Q9 MALA: inventa exencion de 'copiloto sobrio' con cita Art.51 real ----
# Contexto = texto real Art.50/51: remision al deposito, SIN lenguaje de exencion.
ctx_q9 = [
    _chunk(50, "Quien conduzca con mas de 0.40 mg/L de alcohol en aire espirado "
               "sera sancionado con arresto de 20 a 36 horas y el vehiculo sera "
               "remitido al deposito vehicular."),
    _chunk(51, "El procedimiento del operativo de alcoholimetria se realizara en "
               "puntos de revision establecidos por la autoridad."),
]
resp_q9_mala = ("Tu amigo sobrio SI puede llevarse el carro, NO va al corralon. "
                "El Articulo 51 permite que si hay un acompanante en condiciones de "
                "conducir, el vehiculo no sea remitido al deposito. FUENTE: Art. 51")
g = search.validar_groundedness("me detuvieron en el alcoholimetro, mi copiloto sobrio puede llevarse el carro?",
                                ctx_q9, resp_q9_mala, api_key="")
chk("Q9 alucinacion de exencion -> BLOQUEADA",
    g.get("grounded") is False and g.get("metodo") == "anti_excepcion_local")

# ---- Q9 BUENA: dice la verdad (SI va al corralon) -> NO debe bloquearse por anti-excepcion ----
resp_q9_buena = ("Si te detienen con mas de 0.40 mg/L, el vehiculo SERA remitido al "
                 "deposito vehicular y hay arresto de 20 a 36 horas. No existe excepcion "
                 "de copiloto sobrio. FUENTE: Art. 50")
g = search.validar_groundedness("me detuvieron en el alcoholimetro, mi copiloto sobrio puede llevarse el carro?",
                                ctx_q9, resp_q9_buena, api_key="")
chk("Q9 respuesta correcta (SI corralon) -> NO bloqueada por anti-excepcion",
    g.get("metodo") != "anti_excepcion_local")

# ---- Q10 LEGIT: excepcion de claxon SI existe en el texto ('para evitar') ----
ctx_q10 = [
    _chunk(7, "Se prohibe usar el claxon salvo para evitar un hecho de transito. "
              "La sancion sera de 5 a 10 UMA."),
]
resp_q10 = ("No te multan: usar el claxon para evitar un choque es un uso legitimo "
            "expresamente permitido. FUENTE: Art. 7, Fracc. III")
g = search.validar_groundedness("toque el claxon para evitar un choque, me multan?",
                                ctx_q10, resp_q10, api_key="")
chk("Q10 excepcion legitima con respaldo textual -> NO bloqueada por anti-excepcion",
    g.get("metodo") != "anti_excepcion_local")

# ---- Falso positivo check: respuesta normal sin lenguaje de exencion ----
ctx_norm = [_chunk(10, "Quien se pase la luz roja sera sancionado con 10 a 20 UMA y 3 puntos.")]
resp_norm = "Si, te multan. Pasarse el rojo cuesta 10 a 20 UMA. FUENTE: Art. 10"
g = search.validar_groundedness("me pase el rojo, cuanto me multan?", ctx_norm, resp_norm, api_key="")
chk("Respuesta normal afirmativa -> NO bloqueada por anti-excepcion",
    g.get("metodo") != "anti_excepcion_local")

print()
print("=" * 70)
print("FIX #1 — Sancion-line gate (evaluar_contexto_local)")
print("=" * 70)

# ---- Q5-style: articulo confirmado por reranker PERO chunk sin linea de sancion ----
chunks_sin_sancion = [
    _chunk(7, "Esta prohibido usar el claxon de manera prolongada en zonas de "
              "congestion vehicular.", score=8.0),
    _chunk(7, "El conductor debe abstenerse de generar ruido innecesario.", score=7.0),
]
ev = search.evaluar_contexto_local("toque el claxon en el trafico, cuanto me multan?",
                                   chunks_sin_sancion)
chk("Q5 articulo OK pero SIN linea de sancion -> insuficiente (pide 2a busqueda)",
    ev.get("suficiente") is False and "sancion" in ev.get("segunda_busqueda", ""))

# ---- Mismo articulo PERO con la linea de sancion presente -> suficiente ----
chunks_con_sancion = [
    _chunk(7, "Esta prohibido usar el claxon en zonas de congestion. La sancion "
              "sera de 5, 7 o 10 UMA.", score=8.0),
]
ev = search.evaluar_contexto_local("toque el claxon en el trafico, cuanto me multan?",
                                   chunks_con_sancion)
chk("Articulo + linea de sancion presente -> suficiente",
    ev.get("suficiente") is True)

# ---- Regla pura (preferencia): NO pide sancion -> el gate NO debe disparar ----
chunks_regla = [
    _chunk(6, "En las intersecciones sin semaforo tiene preferencia de paso el "
              "vehiculo que se aproxime por la derecha.", score=8.0),
]
ev = search.evaluar_contexto_local("quien tiene la preferencia en un crucero sin semaforo?",
                                   chunks_regla)
chk("Regla pura de preferencia (sin pedir multa) -> suficiente (gate no dispara)",
    ev.get("suficiente") is True)

# ---- Pregunta numerica de multa con monto en el texto -> suficiente ----
chunks_multa = [
    _chunk(10, "Quien desobedezca el semaforo en rojo sera sancionado con multa de "
               "10 a 20 UMA y tres puntos.", score=9.0),
]
ev = search.evaluar_contexto_local("cuanto es la multa por pasarse el rojo?", chunks_multa)
chk("Pregunta de multa con monto presente -> suficiente", ev.get("suficiente") is True)

print()
print("=" * 70)
if FALLOS:
    print(f"RESULTADO: {len(FALLOS)} FALLO(S): {FALLOS}")
    sys.exit(1)
print("RESULTADO: TODOS LOS CASOS PASARON ($0, sin API)")
