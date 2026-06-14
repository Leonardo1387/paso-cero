#!/usr/bin/env python3
"""
banco_verificacion_cero.py — Banco de verificación $0 (determinista, sin API).

POR QUÉ EXISTE
  El ciclo de fracaso histórico: alguien "arregla" un caso agregando LA FRASE EXACTA
  que falló a una lista literal en router/reglas_caso.json. Luego se prueba con una
  redacción NUEVA, el detector no la tiene en su lista, falla, y se siente como si el
  fix nunca se hubiera aplicado. Es el "parche por-frase".

  Este banco corre CADA escenario del consultor en VARIAS redacciones (coloquial,
  formal, con errores de dedo, regional) contra el detector REAL del sistema
  (router.verificador_caso.detectar_hechos / articulos_garantizados_por_hechos).
  Imprime ROJO/VERDE determinista. $0: no llama a Sonnet ni a Haiku ni a la red.

  REGLA DE ORO: antes de declarar "listo" o gastar un peso en una eval de generación,
  este banco debe estar 100% VERDE. Si está rojo, el detector está inerte para esas
  redacciones y Sonnet responderá a ciegas — no importa cuán correcta sea la regla legal.

USO
  cd /home/leoncio13_/code/paso-cero && source venv/bin/activate
  python tests/banco_verificacion_cero.py            # corre todo
  python tests/banco_verificacion_cero.py -v         # muestra hechos detectados por caso
  echo $?   # 0 = todo verde, 1 = hay rojos

CÓMO AGREGAR CASOS
  Añade entradas a CASOS. Cada caso declara:
    - query: la redacción del usuario (cómo lo escribiría de verdad).
    - hechos_esperados: hechos que el detector DEBE encender (subconjunto).
    - hechos_prohibidos: hechos que NO debe encender (para no falso-disparar).
    - arts_esperados: (opcional) artículos que articulos_garantizados_por_hechos debe avalar.
  NO agregues la frase a reglas_caso.json para "pasar" el banco: si el detector falla
  una redacción razonable, el detector es lo que hay que arreglar (global), no la lista.
"""
from __future__ import annotations

import sys
import os

# Permitir ejecutar desde la raíz del repo o desde tests/
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from router.verificador_caso import (  # noqa: E402
    detectar_hechos,
    articulos_garantizados_por_hechos,
)

# ──────────────────────────────────────────────────────────────────────────
# BANCO DE CASOS — escenarios del consultor × redacciones reales.
# Cada escenario jurídico se prueba en >=3 formas de escribirlo.
# ──────────────────────────────────────────────────────────────────────────
CASOS = [
    # ESCENARIO 6 — Menor conduciendo moto/VEMEPE → corralón (Art.44-I-a → Art.67-IV).
    # Este es el escenario que el handoff "des-arreglaba". El detector DEBE encender
    # menor_de_edad + conduce_moto_o_vemepe en TODAS estas redacciones.
    dict(esc="menor_vemepe", query="a mi hijo de 16 lo pararon en su scooter",
         hechos_esperados={"menor_de_edad", "conduce_moto_o_vemepe"}, hechos_prohibidos=set()),
    dict(esc="menor_vemepe", query="mi sobrino de 14 años en su monopatín",
         hechos_esperados={"menor_de_edad", "conduce_moto_o_vemepe"}, hechos_prohibidos=set()),
    dict(esc="menor_vemepe", query="sobrinito 14 vemepe",
         hechos_esperados={"menor_de_edad", "conduce_moto_o_vemepe"}, hechos_prohibidos=set()),
    dict(esc="menor_vemepe", query="menor manejando motoneta eléctrica",
         hechos_esperados={"menor_de_edad", "conduce_moto_o_vemepe"}, hechos_prohibidos=set()),
    dict(esc="menor_vemepe", query="mi hijo de 14 en patín del diablo",
         hechos_esperados={"menor_de_edad", "conduce_moto_o_vemepe"}, hechos_prohibidos=set()),
    dict(esc="menor_vemepe", query="llevaba a mi nieto de 12 en la moto",
         hechos_esperados={"menor_de_edad", "conduce_moto_o_vemepe"}, hechos_prohibidos=set()),
    dict(esc="menor_vemepe", query="tengo 16 y manejo moto",
         hechos_esperados={"menor_de_edad", "conduce_moto_o_vemepe"}, hechos_prohibidos=set()),
    dict(esc="menor_vemepe", query="mi hija menor en motoneta",
         hechos_esperados={"menor_de_edad", "conduce_moto_o_vemepe"}, hechos_prohibidos=set()),

    # CONTROL NEGATIVO — adulto en moto: NO debe encender menor_de_edad (evita falso positivo).
    dict(esc="adulto_moto", query="tengo 35 y manejo mi moto",
         hechos_esperados={"conduce_moto_o_vemepe"}, hechos_prohibidos={"menor_de_edad"}),
    dict(esc="adulto_moto", query="mi esposo de 40 en su motocicleta",
         hechos_esperados={"conduce_moto_o_vemepe"}, hechos_prohibidos={"menor_de_edad"}),
    dict(esc="adulto_moto", query="soy adulto, iba en mi vemepe",
         hechos_esperados={"conduce_moto_o_vemepe"}, hechos_prohibidos={"menor_de_edad"}),
]


def correr() -> int:
    verbose = "-v" in sys.argv or "--verbose" in sys.argv
    total = len(CASOS)
    verdes = 0
    rojos = []

    print("=" * 78)
    print("BANCO DE VERIFICACIÓN $0 — detector real (router.verificador_caso)")
    print("=" * 78)

    por_esc: dict[str, list[bool]] = {}
    for caso in CASOS:
        q = caso["query"]
        esp = caso["hechos_esperados"]
        prohibidos = caso.get("hechos_prohibidos", set())
        hechos = detectar_hechos(q)

        falta = esp - hechos
        sobra = prohibidos & hechos
        ok = not falta and not sobra

        por_esc.setdefault(caso["esc"], []).append(ok)
        if ok:
            verdes += 1
        else:
            rojos.append((caso, hechos, falta, sobra))

        estado = "VERDE" if ok else "ROJO "
        print(f"  [{estado}] ({caso['esc']:<12}) {q[:52]:<54}")
        if verbose or not ok:
            print(f"            detectó: {sorted(hechos) or '∅'}")
            if falta:
                print(f"            FALTA encender: {sorted(falta)}  <- detector inerte (parche por-frase)")
            if sobra:
                print(f"            NO debía encender: {sorted(sobra)}  <- falso positivo")

    print("-" * 78)
    print("RESUMEN POR ESCENARIO:")
    for esc, res in por_esc.items():
        v = sum(res)
        marca = "✅" if v == len(res) else "❌"
        print(f"  {marca} {esc:<14} {v}/{len(res)}")

    print("-" * 78)
    print(f"TOTAL: {verdes}/{total} verdes")
    if rojos:
        print(f"\n❌ {len(rojos)} ROJOS — el detector está inerte para redacciones razonables.")
        print("   NO declarar 'listo' ni pagar evals hasta que esto esté 100% verde.")
        print("   FIX correcto = global (regex de edad / vocabulario ampliado), NO agregar")
        print("   la frase exacta a reglas_caso.json.")
        return 1
    print("\n✅ TODO VERDE — el detector enciende en todas las redacciones probadas.")
    return 0


if __name__ == "__main__":
    sys.exit(correr())
