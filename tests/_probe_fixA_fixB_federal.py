#!/usr/bin/env python3
"""
Probe $0 para FIX A (anti-excepcion deja de bloquear "no hay/procede remision"
benigna en infracciones SOLO-MULTA) y FIX B (normalizacion de montos N-M <-> N a M).

NO hace llamadas API: todo es CAPA-1 determinista. Para que el guardrail nunca
escale a CAPA 2 (Haiku) se usa api_key="" en validar_groundedness.

Imprime PASS/FAIL por caso y un resumen. Exit code != 0 si algun caso falla.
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
print("FIX A — Anti-excepcion: solo-multa federal NO debe bloquearse")
print("=" * 70)

# ---- Federal Art.95 SOLO-MULTA: respuesta correcta dice "no hay remision" ----
# Antes (3 alternativas de negacion-remision) esto disparaba FALSO POSITIVO.
ctx_art95 = [
    _chunk(95, "Las infracciones a que se refiere este articulo se sancionaran "
               "con multa de 20 a 40 veces el valor diario de la Unidad de Medida "
               "y Actualizacion."),
]
resp_95_a = ("Te multan; es solo multa, no hay remision al deposito. "
             "FUENTE: Art. 95")
g = search.validar_groundedness("dejo objetos en el volante, que me pasa?",
                                ctx_art95, resp_95_a, api_key="")
chk("Federal solo-multa 'no hay remision' -> NO bloqueada por anti-excepcion",
    g.get("metodo") != "anti_excepcion_local")

resp_95_b = ("Solo es multa; no va al corralon, no se remite el vehiculo. "
             "FUENTE: Art. 95")
g = search.validar_groundedness("llevo bultos mal acomodados, me remiten el carro?",
                                ctx_art95, resp_95_b, api_key="")
chk("Federal solo-multa 'no va al corralon / no se remite' -> NO bloqueada",
    g.get("metodo") != "anti_excepcion_local")

resp_95_c = ("Es solo multa economica; no procede remision al deposito vehicular. "
             "FUENTE: Art. 95")
g = search.validar_groundedness("llevo un animal suelto en el auto, me lo quitan?",
                                ctx_art95, resp_95_c, api_key="")
chk("Federal solo-multa 'no procede remision' -> NO bloqueada por anti-excepcion",
    g.get("metodo") != "anti_excepcion_local")

# ---- TRUE POSITIVE preservado: Q9 alcohol CDMX (exencion PELIGROSA inventada) ----
# "puede llevarse el carro" (163) + "permite que...no sea remitido" (164) NO se tocaron.
ctx_q9 = [
    _chunk(50, "Quien conduzca con mas de 0.40 mg/L de alcohol en aire espirado "
               "sera sancionado con arresto de 20 a 36 horas y el vehiculo sera "
               "remitido al deposito vehicular."),
    _chunk(51, "El procedimiento del operativo de alcoholimetria se realizara en "
               "puntos de revision establecidos por la autoridad."),
]
resp_q9_mala = ("Tu amigo sobrio SI puede llevarse el carro. "
                "El Articulo 51 permite que si hay un acompanante en condiciones de "
                "conducir, el vehiculo no sea remitido al deposito. FUENTE: Art. 51")
g = search.validar_groundedness("mi copiloto sobrio puede llevarse el carro?",
                                ctx_q9, resp_q9_mala, api_key="")
chk("Q9 alucinacion de exencion PELIGROSA -> SIGUE BLOQUEADA (true positive)",
    g.get("grounded") is False and g.get("metodo") == "anti_excepcion_local")

print()
print("=" * 70)
print("FIX B — Normalizacion de montos N-M <-> N a M (determinista, $0)")
print("=" * 70)

# ---- Helper de normalizacion: pares con guion vs con 'a' deben colapsar igual ----
pares = [
    ("100-150 veces", "100 a 150 veces"),
    ("100\u2013150 veces", "100 a 150 veces"),   # en-dash
    ("100\u2014150 veces", "100 a 150 veces"),   # em-dash
    ("30-60 veces", "30 a 60 veces"),
    ("10-15 veces", "10 a 15 veces"),
    ("100 veces la cuota diaria", "100 veces"),
]
for izq, der in pares:
    n_izq = search._normalizar_montos(search._normalizar_para_match(izq))
    n_der = search._normalizar_montos(search._normalizar_para_match(der))
    chk(f"'{izq}' == '{der}' tras normalizar", n_izq == n_der)

# ---- Integracion: Q3 diesel — respuesta '100-150' vs contexto '100 a 150' ----
# El articulo (73) esta verificado, asi que CAPA 1 ya no debe rechazar por monto.
ctx_q3 = [
    _chunk(73, "El transporte de diesel sin las medidas de seguridad sera "
               "sancionado con multa de 100 a 150 veces el valor de la UMA."),
]
resp_q3 = ("Te multan con 100-150 veces la UMA por transportar diesel sin medidas "
           "de seguridad. FUENTE: Art. 73")
g = search.validar_groundedness("transporto diesel, cuanto me multan?",
                                ctx_q3, resp_q3, api_key="")
chk("Q3 '100-150' vs contexto '100 a 150' -> grounded (no bloqueo por formato)",
    g.get("grounded") is True)

# ---- Integracion: Q6 arena — '30-60' vs '30 a 60' ----
ctx_q6 = [
    _chunk(75, "Transportar arena sin cubrir la carga se sanciona con multa de "
               "30 a 60 veces el valor de la UMA."),
]
resp_q6 = ("Te multan 30-60 veces la UMA por transportar arena sin cubrir. "
           "FUENTE: Art. 75")
g = search.validar_groundedness("llevo arena descubierta, cuanto me multan?",
                                ctx_q6, resp_q6, api_key="")
chk("Q6 '30-60' vs contexto '30 a 60' -> grounded (no bloqueo por formato)",
    g.get("grounded") is True)

print()
print("=" * 70)
if FALLOS:
    print(f"RESULTADO: {len(FALLOS)} FALLO(S): {FALLOS}")
    sys.exit(1)
print("RESULTADO: TODOS LOS CASOS PASARON ($0, sin API)")
