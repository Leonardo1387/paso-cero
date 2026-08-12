#!/usr/bin/env python3
r"""
PROBE FASE 2 ($0, sin Anthropic) — CABLEADO DEL PARSER ÚNICO en validar_groundedness
(HANDOFF_FIX_GLOBAL #17). Complementa tests/probe_noregresion_r1d.py demostrando la
capacidad NUEVA que el regex viejo `art (\d+)` era incapaz de ver, ahora end-to-end
a través del guardrail real:

  A) "Regla 2.5.1" citada SIN la palabra "art" (el síntoma que destapó el enojo: C5).
  B) Numeral punteado "5.3" sin 'art'.
  C) NOM citada como 'NOM-068 numeral 5.3' contra metadata 'NOM068-5.3'.
  D) SIN GATE POR RAMA: un caso punteado en una rama NO-COMEX/FISCAL (p.ej. LABORAL)
     ahora también se valida (antes el gate lo dejaba ciego).
  E) ANTI-FUGA: cita fabricada sin respaldo sigue bloqueada.
  F) NO-REGRESIÓN VIAL end-to-end: CDMX con "art 62" sigue grounded.

ANTI-TRAMPA: ANTHROPIC_API_KEY en blanco ANTES de importar search -> todo veredicto
es LOCAL ($0). Un PASS-grounded por método no-local se marca FALLA.

USO:
  cd /home/leoncio13_/code/paso-cero && ANTHROPIC_API_KEY= ./venv/bin/python tests/probe_parser_cableado_e2e.py
"""
import os
import sys

os.environ["ANTHROPIC_API_KEY"] = ""
os.environ.setdefault("TQDM_DISABLE", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import search as S  # noqa: E402

_METODOS_LOCALES = {"heuristica_local", "anti_excepcion_local", "clave_aware_local",
                    "anti_no_remision_alcohol_local", "anti_cita_ley_externa_local", "local"}


def C(articulo, texto, score=5.0, fraccion=""):
    return {"chunk": {"articulo": str(articulo), "texto": texto, "fraccion": fraccion},
            "rerank_score": score}


def _run(nombre, query, chunks, respuesta, ciudad, espera):
    g = S.validar_groundedness(query, chunks, respuesta, api_key="", ciudad=ciudad)
    grounded = bool(g.get("grounded"))
    metodo = g.get("metodo", "")
    ok = (grounded == espera)
    if espera and grounded and metodo not in _METODOS_LOCALES:
        ok = False
        nota = f"grounded por metodo NO-LOCAL '{metodo}'"
    else:
        nota = g.get("razon", "")[:100]
    print(f"  [{'PASS' if ok else 'FALLA'}] {nombre}: grounded={grounded} (esp={espera}) metodo={metodo}")
    if not ok:
        print(f"          {nota}")
    return ok


def main():
    print("=" * 80)
    print("PROBE FASE 2 — parser único CABLEADO en validar_groundedness  [$0, key en blanco]")
    print("=" * 80)
    r = []

    # A) C5: "Regla 2.5.1" SIN 'art'. Metadata COMEX 'RGCE-2.5.1'. Regex viejo -> {}.
    a_chunks = [C("RGCE-2.5.1", "[Art. 2.5.1] Del despacho aduanero mediante pedimento consolidado...")]
    a_resp = ("El despacho consolidado se rige por la Regla 2.5.1 de las RGCE.\n\n"
              "FUENTE: Regla 2.5.1 — RGCE 2026.")
    r.append(_run("A) 'Regla 2.5.1' sin 'art' matchea RGCE-2.5.1 (C5)",
                  "despacho consolidado pedimento", a_chunks, a_resp, "COMEX", True))

    # B) Numeral punteado '5.3' sin 'art'.
    b_chunks = [C("NOM068-5.3", "[Art. 5.3] Especificaciones de seguridad de frenos para autotransporte...")]
    b_resp = ("Las especificaciones de frenos están en el numeral 5.3 de la norma.\n\n"
              "FUENTE: numeral 5.3.")
    r.append(_run("B) 'numeral 5.3' sin 'art' matchea NOM068-5.3",
                  "especificaciones frenos autotransporte", b_chunks, b_resp, "COMEX", True))

    # C) NOM completa: 'NOM-068 numeral 5.3' contra metadata 'NOM068-5.3'.
    c_chunks = [C("NOM068-5.3", "[Art. 5.3] NOM-068-SCT-2-2014, especificaciones de seguridad...")]
    c_resp = ("Aplica la NOM-068 numeral 5.3 sobre condiciones físico-mecánicas.\n\n"
              "FUENTE: NOM-068 numeral 5.3.")
    r.append(_run("C) 'NOM-068 numeral 5.3' matchea NOM068-5.3",
                  "condiciones fisico mecanicas autotransporte", c_chunks, c_resp, "COMEX", True))

    # D) SIN GATE: caso punteado en rama NO-COMEX/FISCAL (LABORAL). Antes: gate ciego.
    d_chunks = [C("RGCE-7.1.2", "[Art. 7.1.2] Registro en el esquema de certificacion...")]
    d_resp = ("El registro procede conforme a la regla 7.1.2.\n\nFUENTE: regla 7.1.2.")
    r.append(_run("D) rama NO-COMEX (LABORAL) punteado ahora valida (gate eliminado)",
                  "registro certificacion", d_chunks, d_resp, "LABORAL", True))

    # E) ANTI-FUGA: cita fabricada sin respaldo sigue bloqueada.
    e_chunks = [C("RGCE-2.5.1", "[Art. 2.5.1] Del despacho aduanero...")]
    e_resp = ("El beneficio es automático conforme a la Regla 9.9.9.\n\nFUENTE: Regla 9.9.9.")
    r.append(_run("E) 'Regla 9.9.9' fabricada SIGUE bloqueada (sin fuga)",
                  "beneficio automatico", e_chunks, e_resp, "COMEX", False))

    # F) NO-REGRESIÓN VIAL end-to-end: CDMX con 'art 62' sigue grounded.
    f_chunks = [C("62", "[Art. 62] El vehiculo sera remitido al deposito cuando...")]
    f_resp = ("Tu vehículo puede ser remitido al depósito conforme al artículo 62.\n\n"
              "FUENTE: Art. 62 — Reglamento de Tránsito CDMX.")
    r.append(_run("F) CDMX vial 'art 62' sigue grounded (no-regresión)",
                  "remision vehiculo deposito", f_chunks, f_resp, "CDMX", True))

    print("-" * 80)
    n_ok, n_tot = sum(r), len(r)
    print(f"RESUMEN: {n_ok}/{n_tot} casos PASS")
    if n_ok == n_tot:
        print("VEREDICTO: VERDE — el parser único cableado valida los formatos que el regex")
        print("viejo no veía, sin gate por rama, sin fuga, y sin tocar el carril vial. Todo LOCAL ($0).")
        return 0
    print("VEREDICTO: ROJO — revisar los FALLA antes de FASE 4 (gasto).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
