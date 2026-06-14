#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BANCO DE VERIFICACIÓN $0 — Format-enforcer de viñetas (Fase D)
==============================================================================
Prueba determinista (sin API, sin costo) de search._normalizar_a_vinetas().

Verifica las dos garantías del enforcer:
  1) FORMATO: veredicto sin viñeta, detalle con "- ", FUENTE sin viñeta,
     notas [corchetes] y "Informacion adicional:" intactas.
  2) ANTI-PÉRDIDA: el contenido alfanumérico nunca cambia (cosmético puro).

Salida: VERDE/ROJO determinista, exit 0/1. Igual que banco_verificacion_cero.py.
Correr ANTES de declarar "D listo" o de pagar cualquier eval.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from search import _normalizar_a_vinetas  # noqa: E402


def _contenido(texto: str) -> str:
    """Solo caracteres de contenido — para comparar que nada se perdió."""
    return re.sub(r"[^0-9a-záéíóúñü]", "", texto.lower())


def _lineas_no_vacias(texto: str):
    return [l for l in texto.split("\n") if l.strip()]


# ---------------------------------------------------------------------------
# CASOS: (nombre, entrada cruda de Sonnet, validador(salida)->(ok, detalle))
# ---------------------------------------------------------------------------

def _v_detalle_con_vineta(salida: str):
    """Las líneas intermedias (no veredicto, no FUENTE, no nota) llevan '- '."""
    lns = _lineas_no_vacias(salida)
    if len(lns) < 3:
        return True, "pocas lineas, no aplica"
    cuerpo = []
    for i, l in enumerate(lns):
        s = l.strip()
        if i == 0:
            continue  # veredicto
        if re.match(r"(?i)^fuente\s*:", s):
            continue
        if s.startswith("[") or s.lower().startswith("informacion adicional"):
            continue
        cuerpo.append(s)
    malas = [c for c in cuerpo if not c.startswith("- ")]
    return (not malas), (f"sin viñeta: {malas}" if malas else "todas con viñeta")


def _v_veredicto_sin_vineta(salida: str):
    lns = _lineas_no_vacias(salida)
    if not lns:
        return False, "salida vacia"
    prim = lns[0].strip()
    return (not prim.startswith("- ")), (f"veredicto: {prim[:40]!r}")


def _v_fuente_sin_vineta(salida: str):
    for l in salida.split("\n"):
        s = l.strip()
        if re.match(r"(?i)^[-*•]?\s*fuente\s*:", s):
            return (not s.startswith("- ")), f"linea fuente: {s[:40]!r}"
    return True, "no hay FUENTE (ok si el caso no la trae)"


def _v_nota_intacta(salida: str):
    return ("[Nota:" in salida or "[nota:" in salida.lower()), "nota preservada"


def _v_complemento_intacto(salida: str):
    return ("Informacion adicional" in salida), "complemento preservado"


CASOS = [
    (
        "prosa_corrida_sin_marcadores",
        "Te multan por exceso de velocidad.\n"
        "Ibas a 80 km/h y el límite es 40 km/h.\n"
        "La multa es de 10 a 20 UMA.\n"
        "Debes pagar en Tesorería.\n"
        "FUENTE: Art. 10, Fracc. VI — Reglamento de Tránsito CDMX",
        [_v_veredicto_sin_vineta, _v_detalle_con_vineta, _v_fuente_sin_vineta],
    ),
    (
        "ya_trae_vinetas_idempotente",
        "Te remiten el vehículo al depósito.\n"
        "- Conducías sin licencia vigente.\n"
        "- Multa de 20 a 30 UMA.\n"
        "- Procede corralón.\n"
        "FUENTE: Art. 44 — Reglamento de Tránsito CDMX",
        [_v_veredicto_sin_vineta, _v_detalle_con_vineta, _v_fuente_sin_vineta],
    ),
    (
        "marcadores_mixtos_asterisco_bullet",
        "Te sancionan por invadir el paso peatonal.\n"
        "* Quedaste sobre el cruce en rojo.\n"
        "• Multa de 20 a 25 UMA.\n"
        "- Más 3 puntos a la licencia.\n"
        "FUENTE: Art. 11, Fracc. I — Reglamento de Tránsito CDMX",
        [_v_veredicto_sin_vineta, _v_detalle_con_vineta, _v_fuente_sin_vineta],
    ),
    (
        "con_nota_corchetes_se_preserva",
        "Te multan por falta de licencia.\n"
        "Asumo vehículo particular.\n"
        "Multa de 10 a 20 UMA.\n"
        "[Nota: monto para vehículo PARTICULAR o motocicleta.]\n"
        "FUENTE: Art. 44, Fracc. I — Reglamento de Tránsito CDMX",
        [_v_veredicto_sin_vineta, _v_detalle_con_vineta, _v_fuente_sin_vineta, _v_nota_intacta],
    ),
    (
        "con_complemento_selfcheck_se_preserva",
        "Te remiten al depósito por conducir menor de edad.\n"
        "Tu hijo de 16 no puede conducir VEMEPE.\n"
        "FUENTE: Art. 44, Fracc. I inciso a) — Reglamento de Tránsito CDMX\n\n"
        "Informacion adicional: el Art.67-IV ordena la remisión al depósito.",
        [_v_veredicto_sin_vineta, _v_detalle_con_vineta, _v_fuente_sin_vineta, _v_complemento_intacto],
    ),
    (
        "veredicto_solo_sin_detalle",
        "No hay infracción: ibas dentro del límite legal.\n"
        "FUENTE: Art. 9 — Reglamento de Tránsito CDMX",
        [_v_veredicto_sin_vineta, _v_fuente_sin_vineta],
    ),
]


def main() -> int:
    print("=" * 78)
    print("BANCO DE VERIFICACIÓN $0 — Format-enforcer de viñetas (search._normalizar_a_vinetas)")
    print("=" * 78)

    total = 0
    verdes = 0
    fallos = []

    for nombre, entrada, validadores in CASOS:
        salida = _normalizar_a_vinetas(entrada)

        # Garantía global anti-pérdida (vale para TODO caso).
        anti_perdida_ok = _contenido(salida) == _contenido(entrada)

        casos_ok = anti_perdida_ok
        detalles = []
        if not anti_perdida_ok:
            detalles.append("ANTI-PÉRDIDA ROTA: cambió el contenido")

        for v in validadores:
            ok, det = v(salida)
            casos_ok = casos_ok and ok
            if not ok:
                detalles.append(f"{v.__name__}: {det}")

        total += 1
        estado = "VERDE" if casos_ok else "ROJO"
        if casos_ok:
            verdes += 1
        else:
            fallos.append((nombre, detalles))
        print(f"  [{estado}] {nombre}")

    print("-" * 78)
    print(f"TOTAL: {verdes}/{total} verdes")
    if fallos:
        print("")
        print("DETALLE DE FALLOS:")
        for nombre, dets in fallos:
            print(f"  ✗ {nombre}")
            for d in dets:
                print(f"      - {d}")
        print("")
        print("❌ HAY ROJOS — el enforcer altera contenido o no normaliza bien. NO declarar D listo.")
        return 1

    print("")
    print("✅ TODO VERDE — el enforcer normaliza viñetas sin perder contenido.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
