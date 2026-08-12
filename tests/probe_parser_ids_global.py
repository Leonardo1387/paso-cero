#!/usr/bin/env python3
r"""
PROBE FASE 1 ($0, sin Anthropic) — PARSER ÚNICO DE IDs GLOBAL (HANDOFF_FIX_GLOBAL #17).

Valida el NUEVO extractor `router.legal_ids.extraer_ids_de_texto`, que jubila el
regex roto `(?:art(?:iculo)?\.?\s*)(\d+)` de search.py:5118. Este parser es la
pieza central del fix global: cosecha los IDs citables tanto del lado-RESPUESTA
(prosa de Sonnet) como del lado-CONTEXTO (texto de chunk), SIN gating por rama.

QUÉ VERIFICA (auditoría §1, los 5 tipos de ID medidos en el corpus):
  1. CAPTURA DE LOS 5 TIPOS en prosa Y en texto de chunk:
     - numeral entero: 59, 167
     - ordinal: 6o, 1o, 2o
     - sufijo alfabético / bis: 13-A, 29-A, 137 bis
     - punteado con/sin prefijo: Regla 2.5.1, RGCE-7.1.2, numeral 5.3, NOM-068
     (las CLAVES DE TESIS se validan aparte con claves_citadas_en_pool — pool-verbatim)
  2. ANTI-FUGA: un número/clave inventado NO matchea un contexto real (permit-only).
  3. NO-REGRESIÓN VIAL: extraer_ids_de_texto("el artículo 62 dispone") == {"62"} —
     el path vial ve EXACTAMENTE el mismo "62" que veía con el regex viejo.

$0 REAL: puro texto/regex, sin API, sin FAISS, sin embeddings. No importa search.

USO:
  cd /home/leoncio13_/code/paso-cero && ./venv/bin/python tests/probe_parser_ids_global.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from router.legal_ids import extraer_ids_de_texto, expandir_conjunto  # noqa: E402


def _check(nombre, cond, detalle=""):
    estado = "PASS" if cond else "FALLA"
    print(f"  [{estado}] {nombre}" + (f" — {detalle}" if (not cond and detalle) else ""))
    return bool(cond)


def main():
    print("=" * 80)
    print("PROBE FASE 1 — parser único de IDs (extraer_ids_de_texto)   [$0, sin API]")
    print("=" * 80)
    r = []

    # ---- BLOQUE 1: los 5 tipos, lado-RESPUESTA (prosa de Sonnet) -------------
    print("\n[1] Captura de los 5 tipos en PROSA (lado-respuesta):")
    casos_prosa = [
        # (texto, id_crudo_que_debe_estar, tipo)
        ("La sanción se establece en el artículo 59 del reglamento.", "59", "numeral entero"),
        ("Los ingresos por regalías se rigen por el Art. 167.", "167", "numeral entero"),
        ("El derecho está en el artículo 6o constitucional.", "6o", "ordinal"),
        ("Conforme al artículo 1o de la Ley Aduanera.", "1o", "ordinal"),
        ("La deducción procede según el artículo 29-A del CFF.", "29-A", "sufijo alfabético"),
        ("Aplica lo previsto en el artículo 137 bis.", "137 bis", "bis"),
        ("Conforme a la Regla 2.5.1 de las RGCE.", "2.5.1", "punteado sin 'art' (C5)"),
        ("El certificado se solicita bajo la regla 7.1.2.", "7.1.2", "punteado con guía 'regla'"),
        ("Debe cumplir el numeral 5.3 aplicable.", "5.3", "numeral sin 'art'"),
    ]
    for texto, debe, tipo in casos_prosa:
        got = extraer_ids_de_texto(texto)
        r.append(_check(f"{tipo}: {debe!r} en {texto[:45]!r}...", debe in got, f"got={sorted(got)}"))

    # NOM: clave + numeral juntos
    _nom = extraer_ids_de_texto("Conforme a la NOM-068-SCFI numeral 5.3 de seguridad.")
    r.append(_check("NOM: cosecha NOM068 y 5.3", "NOM068" in _nom and "5.3" in _nom, f"got={sorted(_nom)}"))

    # ---- BLOQUE 2: los mismos tipos, lado-CONTEXTO (texto de chunk) ----------
    print("\n[2] Captura en TEXTO DE CHUNK (lado-contexto, mismo parser):")
    casos_chunk = [
        ("[Art. 167.] Los residentes en el extranjero que obtengan ingresos por regalías...", "167"),
        ("[Art. 13-A] Para los efectos de esta Ley se entiende por establecimiento...", "13-A"),
        ("[Art. 7.1.2] Del Registro en el Esquema de Certificación de Empresas modalidad IVA e IEPS...", "7.1.2"),
        ("[Art. 6o] Toda persona tiene derecho al libre acceso a información plural...", "6o"),
    ]
    for texto, debe in casos_chunk:
        got = extraer_ids_de_texto(texto)
        r.append(_check(f"chunk contiene {debe!r}", debe in got, f"got={sorted(got)}"))

    # ---- BLOQUE 3: ANTI-FUGA (permit-only) ----------------------------------
    print("\n[3] ANTI-FUGA — número/clave inventado NO matchea contexto real:")
    ctx_real = expandir_conjunto(extraer_ids_de_texto(
        "[Art. 7.1.2] certificación IVA IEPS. [Art. 167.] regalías extranjero. [Art. 13-A] establecimiento."
    ))
    resp_hal = expandir_conjunto(extraer_ids_de_texto(
        "según el artículo 999 esto queda exento automáticamente"
    ))
    r.append(_check("Art. 999 inventado NO matchea contexto", not (ctx_real & resp_hal),
                    f"intersección={sorted(ctx_real & resp_hal)}"))

    # Números pelados sin palabra-guía (año, monto) NO se cosechan.
    ruido = extraer_ids_de_texto("En el año 2026 pagó 5000 pesos y esperó 30 días hábiles.")
    r.append(_check("números sin guía (año/monto/días) NO se cosechan", not ruido,
                    f"got={sorted(ruido)}"))

    # ---- BLOQUE 4: NO-REGRESIÓN VIAL ----------------------------------------
    print("\n[4] NO-REGRESIÓN VIAL — el path vial ve el mismo '62' de antes:")
    got62 = extraer_ids_de_texto("el artículo 62 dispone la remisión del vehículo al depósito")
    r.append(_check("extraer('...artículo 62...') == {'62'}", got62 == {"62"}, f"got={sorted(got62)}"))
    # múltiples artículos viales en una respuesta típica
    got_multi = extraer_ids_de_texto("Conforme al artículo 44 y al artículo 62 procede la sanción.")
    r.append(_check("multi-art vial {'44','62'}", got_multi == {"44", "62"}, f"got={sorted(got_multi)}"))

    print("-" * 80)
    n_ok, n_tot = sum(r), len(r)
    print(f"RESUMEN: {n_ok}/{n_tot} checks PASS")
    if n_ok == n_tot:
        print("VEREDICTO: VERDE — el parser único cosecha los 5 tipos en prosa y en chunk,")
        print("no deja pasar IDs inventados, y no altera el comportamiento del carril vial.")
        return 0
    print("VEREDICTO: ROJO — revisar los checks FALLA antes de cablear el guardrail (FASE 2).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
