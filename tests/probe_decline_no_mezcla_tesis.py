#!/usr/bin/env python3
r"""probe_decline_no_mezcla_tesis.py — DEFECTO A (HANDOFF_FIX_GLOBAL #19).  [$0, sin API]

Verifica que el TEXTO DE DECLINE (fallback de guardrail en generar_respuesta) NO meta
CLAVES DE TESIS dentro de la frase "los Art. X". Antes del fix, `_arts_fuente` cosechaba
`chunk["articulo"]` de TODOS los chunks_seguros; en ramas de jurisprudencia el chunk-tesis
guarda articulo == la CLAVE de la tesis, produciendo:
    "verificalo en los Art. PR.A.C.CN. J/7 A (11a.) y VI.1o.A.31 A (10a.) de el CFF"
(una clave de tesis NO es un articulo). El fix aisla la cosecha en la helper pura
_cosechar_fuente_decline: excluye tesis de _arts_fuente y las cita como CRITERIOS aparte.

ANTI-TRAMPA: no llama a Sonnet ni a ninguna API. Prueba la helper directamente ($0).
Se corre con ANTHROPIC_API_KEY en blanco por higiene, aunque no toca la red.

USO:
  cd /home/leoncio13_/code/paso-cero && ANTHROPIC_API_KEY= ./venv/bin/python tests/probe_decline_no_mezcla_tesis.py
"""
import os
import re
import sys

os.environ["ANTHROPIC_API_KEY"] = ""  # $0: no debe haber ninguna llamada API
sys.path.insert(0, "/home/leoncio13_/code/paso-cero")

import search as S  # noqa: E402

# Patron de una CLAVE de tesis (org.circuito + numero + materia + epoca), p.ej.
# "PR.A.C.CN. J/7 A (11a.)", "VI.1o.A.31 A (10a.)", "2a./J. 31/2025 (11a.)".
_PAT_CLAVE = re.compile(r"[A-Z]{1,3}[.\d/oa-z ]*\([0-9]+a\.\)")


def _chunk_ley(art, texto="texto de ley"):
    return {"chunk": {"tipo": "ley", "articulo": str(art), "texto": texto}}


def _chunk_tesis(clave, texto="rubro de la tesis"):
    # En el corpus real, el chunk-tesis guarda articulo == clave (JURIS articulo==clave).
    return {"chunk": {"tipo": "tesis", "clave": clave, "articulo": clave, "texto": texto}}


def _cita_str(cadena_arts, cadena_crit):
    """Reconstruye la parte 'los Art. ...' del texto de decline como lo hace el codigo."""
    return cadena_arts, cadena_crit


def main():
    fallos = []
    checks = 0

    # ---------------------------------------------------------------------
    # CASO 1 — pool MIXTO (ley + tesis): las claves NO deben entrar a "los Art."
    # Replica F2 del baseline: 2 tesis (PR.A.C.CN. J/7 A, VI.1o.A.31 A) + arts de ley.
    chunks = [
        _chunk_ley("145"), _chunk_ley("40-A"),
        _chunk_tesis("PR.A.C.CN. J/7 A (11a.)"),
        _chunk_tesis("VI.1o.A.31 A (10a.)"),
    ]
    arts, crit, cita, crit_txt = S._cosechar_fuente_decline(chunks)
    # (a) _arts_fuente solo trae articulos de ley (numericos), CERO claves de tesis.
    checks += 1
    if any(_PAT_CLAVE.search(a) for a in arts):
        fallos.append(f"[C1a] _arts_fuente contiene una CLAVE de tesis: {arts}")
    else:
        print(f"  [PASS] C1a) _arts_fuente solo articulos de ley: {arts}")
    # (b) la cadena 'los Art. ...' NO contiene ninguna clave de tesis.
    checks += 1
    if _PAT_CLAVE.search(cita):
        fallos.append(f"[C1b] cita de articulos mezcla una clave de tesis: {cita!r}")
    else:
        print(f"  [PASS] C1b) cita_fuente sin claves de tesis: {cita!r}")
    # (c) las claves SI aparecen, pero en el sufijo de CRITERIOS (separado).
    checks += 1
    if ("PR.A.C.CN. J/7 A (11a.)" in crit_txt and "VI.1o.A.31 A (10a.)" in crit_txt
            and "tesis" in crit_txt.lower() and "Art." not in crit_txt):
        print(f"  [PASS] C1c) claves citadas como CRITERIOS aparte: {crit_txt!r}")
    else:
        fallos.append(f"[C1c] criterios_txt mal formado: {crit_txt!r}")
    # (d) _criterios_fuente recoge exactamente las 2 claves.
    checks += 1
    if set(crit) == {"PR.A.C.CN. J/7 A (11a.)", "VI.1o.A.31 A (10a.)"}:
        print(f"  [PASS] C1d) _criterios_fuente = 2 claves: {crit}")
    else:
        fallos.append(f"[C1d] _criterios_fuente inesperado: {crit}")

    # ---------------------------------------------------------------------
    # CASO 2 — pool SOLO tesis (como F2/C4/C5 con n_ley=0 tras seleccion): no debe
    # inventar 'los Art. <clave>'; cae a marco generico y cita claves como criterio.
    chunks2 = [
        _chunk_tesis("I.4o.A.10 A (11a.)"),
        _chunk_tesis("I.4o.A.39 A (11a.)"),
    ]
    arts2, crit2, cita2, crit_txt2 = S._cosechar_fuente_decline(chunks2)
    checks += 1
    if arts2 == [] and not _PAT_CLAVE.search(cita2):
        print(f"  [PASS] C2a) sin ley -> cita generica sin claves: {cita2!r}")
    else:
        fallos.append(f"[C2a] cita con claves o arts espurios: arts={arts2} cita={cita2!r}")
    checks += 1
    if "I.4o.A.10 A (11a.)" in crit_txt2 and "I.4o.A.39 A (11a.)" in crit_txt2:
        print(f"  [PASS] C2b) claves como criterio: {crit_txt2!r}")
    else:
        fallos.append(f"[C2b] criterios_txt no cita ambas claves: {crit_txt2!r}")

    # ---------------------------------------------------------------------
    # CASO 3 — NO-REGRESION VIAL: pool solo ley (sin tesis) -> criterios_txt vacio y
    # comportamiento identico al anterior ("los Art. 44 y 62", sin sufijo de criterios).
    chunks3 = [_chunk_ley("62"), _chunk_ley("44")]
    arts3, crit3, cita3, crit_txt3 = S._cosechar_fuente_decline(chunks3)
    checks += 1
    if crit3 == [] and crit_txt3 == "":
        print(f"  [PASS] C3a) vial sin tesis -> criterios_txt vacio (comportamiento identico)")
    else:
        fallos.append(f"[C3a] vial genero criterios espurios: crit={crit3} txt={crit_txt3!r}")
    checks += 1
    if cita3 == "los Art. 44 y 62":
        print(f"  [PASS] C3b) cita vial ordenada intacta: {cita3!r}")
    else:
        fallos.append(f"[C3b] cita vial cambio: {cita3!r} (esperado 'los Art. 44 y 62')")
    checks += 1
    # Un solo articulo vial -> 'el Art. 62'
    a4, c4, cita4, t4 = S._cosechar_fuente_decline([_chunk_ley("62")])
    if cita4 == "el Art. 62" and t4 == "":
        print(f"  [PASS] C3c) vial 1 articulo -> {cita4!r}, sin criterios")
    else:
        fallos.append(f"[C3c] vial 1 art inesperado: {cita4!r} / {t4!r}")

    print("-" * 80)
    print(f"RESUMEN: {checks - len(fallos)}/{checks} checks PASS")
    if fallos:
        print("VEREDICTO: ROJO")
        for f in fallos:
            print("  " + f)
        sys.exit(1)
    print("VEREDICTO: VERDE — el texto de decline NUNCA mete claves de tesis en 'los Art.';")
    print("las cita como CRITERIOS aparte, y el carril vial (sin tesis) queda identico. $0.")
    sys.exit(0)


if __name__ == "__main__":
    main()
