#!/usr/bin/env python3
"""
router/legal_ids.py — PARSER ÚNICO de IDs de artículo del derecho mexicano.

Origen: SPEC maestra §1 (docs/ESPEC_MAESTRA_CHUNKING_LEGAL_MX.md) TODO §6.
Promueve y unifica DOS lógicas que hasta hoy vivían duplicadas y divergentes:

  1. `_norm()` de scripts/fix_b_repoblar_articulo.py  -> normalizar_id_articulo()
     Normalización a forma CANÓNICA ('14 - B' -> '14-B'). La usa el post-proceso
     de metadata (FIX-B) y la debe usar el chunker legal_smart_v2 (Fase 2).

  2. familia `_formas_art` R1d/R1e/R1f de search.py::validar_groundedness  ->
     formas_comparables()
     Expansión PERMIT-ONLY: dado un ID guardado en metadata (con prefijo de
     colección, dotted, sufijo alfabético o punto final), devuelve TODAS las
     formas comparables para que el guardrail no vete una cita correcta.

CONTRATO (por qué existe este módulo):
  - Chunker y guardrail DEBEN usar el MISMO parser. Cuando divergen aparece la
    familia R1x de parches ad-hoc (R1..R1f), que es exactamente la deuda que la
    SPEC §0 diagnostica. Este módulo es la fuente única.
  - `formas_comparables` es MONOTÓNICA / permit-only: sólo AGREGA formas de la
    MISMA familia de un ID; nunca inventa números ajenos. Un 'Art. 999' inventado
    no matchea porque 999 no es forma comparable de ningún ID del contexto.

$0: puro texto/regex, sin API, sin FAISS, sin embeddings.

Autotest: `python router/legal_ids.py`  (corre los casos de abajo, exit!=0 si falla).
"""
import re

__all__ = ["normalizar_id_articulo", "formas_comparables", "expandir_conjunto"]

# --- Prefijos de colección que preceden a un ID punteado/sintético -----------
# Consolidado de R1d/R1e/R1f (search.py L4909). 'TMEC\d+' cubre 'TMEC4-...'.
# 'ANEXO\d+DELASRGC' cubre ANEXO1/ANEXO5 de un golpe.
_RE_PREFIJO_COLECCION = re.compile(
    r"^(?:RGCE|RMF|INSTRUCTIVOCOM|IMMEX|SA|AERO|TABULADOR|TMEC\d+|TMEC"
    r"|ANEXO\d+DELASRGC|ANEXO20GUIADEL|CARTAPORTE|NOTASNACIONALE|DOFLIGIE)-",
    re.I,
)


def normalizar_id_articulo(a: str) -> str:
    """Forma CANÓNICA de un ID de artículo (reemplaza fix_b._norm).

    Reglas: colapsa el guion con espacios y comprime espacios internos.
      '14 - B'   -> '14-B'
      '137  bis' -> '137 bis'
      '151'      -> '151'
      '  29-A '  -> '29-A'
    NO quita el punto final ni el prefijo de colección: eso es trabajo de
    `formas_comparables` (matching permit-only), no de la forma canónica que se
    ESCRIBE en metadata. Mantener esta separación evita re-corromper el campo.
    """
    a = (a or "").strip()
    a = re.sub(r"\s*-\s*", "-", a)   # '14 - B'  -> '14-B'
    a = re.sub(r"\s+", " ", a)        # '137  bis' -> '137 bis'
    return a


def formas_comparables(a) -> set:
    """Conjunto de TODAS las formas comparables de un ID (reemplaza _formas_art).

    Permit-only: sólo agrega formas de la MISMA familia normalizada; nunca
    inventa números ajenos. Usado por el guardrail para decidir si una cita de
    Sonnet ('Art. 15') corresponde a un ID de metadata ('15-B' / 'IMMEX-s19' /
    'RGCE-7.1.2' / '167.').
    """
    formas = set()
    a = str(a).strip()
    if not a:
        return formas
    formas.add(a)
    # 1) quitar prefijo alfabético de colección (RGCE-/RMF-/IMMEX-/TMEC4-/...)
    core = _RE_PREFIJO_COLECCION.sub("", a).strip()
    if core:
        formas.add(core)
    # 2) quitar punto final y espacios sobrantes ('167.' -> '167')
    core2 = core.rstrip(". ").strip()
    if core2:
        formas.add(core2)
    # 3) dotted: agregar SOLO el primer entero embebido ('7.1.2' -> '7')
    if "." in core2:
        md = re.match(r"(\d+)", core2)
        if md:
            formas.add(md.group(1))
    # 4) sufijo alfabético con guion/espacio ('15-B' / '29 A' / '137 bis')
    ms = re.match(r"^(\d+)\s*[-\s]?\s*([A-Za-z]+)$", core2)
    if ms:
        num, suf = ms.group(1), ms.group(2)
        formas.add(num)              # '15'
        formas.add(num + suf)        # '15B'
        formas.add(num + "-" + suf)  # '15-B'
    # 5) prefijo alfabético + dígitos ('s19' -> '19', conservando 's19')
    mp = re.match(r"^([A-Za-z]+)(\d+)$", core2)
    if mp:
        formas.add(mp.group(2))      # '19'
    return formas


def expandir_conjunto(conjunto) -> set:
    """Aplica formas_comparables a cada elemento y une el resultado.
    (reemplaza el _expandir local de search.py)."""
    out = set()
    for x in conjunto:
        out |= formas_comparables(x)
    return out


# ---------------------------------------------------------------------------
# R1g (Ago 2026, HANDOFF EVAL #15) — GUARDRAIL CLAVE-AWARE PARA JURISPRUDENCIA.
#
# Diagnostico (PASO 1 $0+, scripts/_paso1_hipotesis_claveaware.py): el nucleo de
# `validar_groundedness` es 100% NUMERICO-centrico — cosecha `art N` (enteros) de la
# respuesta y exige interseccion con los articulos numericos del contexto. Las TESIS
# guardan su identidad en el campo `clave` (ej. '1a./J. 174/2025 (11a.)',
# 'I.4o.A.10 A (11a.)'), NUNCA un entero. Resultado: aunque una tesis del pool sea
# citada CORRECTAMENTE por Sonnet como criterio, el guardrail no puede verificarla y
# VETA la respuesta (7 declinaciones falsas medidas; en la re-corrida #15, 3 flips
# reales: F3-CSD, F5-resp-solidaria, C4-clasif-NOMs).
#
# FIX permit-only, MISMA clase que R1/R1b..R1f: una CLAVE de tesis citada en la
# respuesta que esta LITERALMENTE en el pool cuenta como grounded-por-criterio.
# AIRTIGHT anti-alucinacion: la clave es un match VERBATIM (normalizado por espacios)
# contra la metadata REALMENTE recuperada — no puede fabricarse (probado: 0 claves
# fuera de pool en 10 queries). Solo convierte bloqueo-falso->permitir; los 3 guards
# anti-alucinacion (excepcion inventada, cita de ley externa, alcohol) corren ARRIBA
# y NO se relajan.
#
# NO usa `preceptos_interpretados` (parsear "articulo N" del texto de la tesis): se
# evaluo en el PASO 1 y NO aporto ningun flip adicional en la bateria, pero SI abre
# superficie de fuga (una tesis que menciona 'art. 47' de pasada avalaria una cita
# alucinada de 'Art. 47'). El clave-aware verbatim es estrictamente mas seguro y
# cubre los 3 flips por si solo. Por eso el fix NO requiere reindexar las tesis: la
# `clave` ya vive en metadata; se lee en tiempo de guardrail.
def _norm_clave(s) -> str:
    """Normaliza una clave de tesis para comparacion robusta a espacios/caja."""
    return re.sub(r"\s+", "", str(s or "")).lower()


def claves_citadas_en_pool(respuesta: str, claves_pool) -> set:
    """Devuelve las claves de tesis del POOL que aparecen LITERALMENTE en la
    respuesta (permit-only clave-aware). `claves_pool` = iterable de claves de las
    tesis efectivamente recuperadas. Match verbatim normalizado -> no alucina."""
    rn = _norm_clave(respuesta)
    if not rn:
        return set()
    out = set()
    for c in claves_pool:
        cn = _norm_clave(c)
        if cn and cn in rn:
            out.add(c)
    return out


# ---------------------------------------------------------------------------
# Autotest $0 — paridad con fix_b._norm y con la familia _formas_art de search.py
# ---------------------------------------------------------------------------
def _autotest() -> int:
    fallos = []

    # normalizar_id_articulo: paridad con fix_b._norm
    for entrada, esperado in [
        ("14 - B", "14-B"),
        ("137  bis", "137 bis"),
        ("151", "151"),
        ("  29-A ", "29-A"),
        ("14-A", "14-A"),
    ]:
        got = normalizar_id_articulo(entrada)
        if got != esperado:
            fallos.append(f"normalizar({entrada!r})={got!r} != {esperado!r}")

    # formas_comparables: cada ID de metadata debe contener el número base que
    # Sonnet cita (permit) — casos reales de los comentarios R1d/e/f.
    for id_meta, debe_contener in [
        ("IMMEX-s19", "19"),
        ("RGCE-7.1.2", "7"),
        ("RMF-2.7.7.2.1", "2"),
        ("TMEC4-4.5", "4"),           # R1e
        ("CARTAPORTE-s1", "1"),        # R1f producto C
        ("ANEXO1DELASRGC-preambulo", "ANEXO1DELASRGC-preambulo"),
        ("15-B", "15"),
        ("29 A", "29"),
        ("137 bis", "137"),
        ("167.", "167"),
        ("275.", "275"),
    ]:
        formas = formas_comparables(id_meta)
        if debe_contener not in formas:
            fallos.append(f"formas({id_meta!r}) no contiene {debe_contener!r}: {sorted(formas)}")

    # ANTI-LEAK permit-only: un número inventado NO debe matchear un ID ajeno.
    # 'Art. 999' contra un contexto que sólo tiene '15-B' -> intersección vacía.
    ctx = expandir_conjunto({"15-B", "IMMEX-s19", "RGCE-7.1.2"})
    resp_inventada = expandir_conjunto({"999"})
    if ctx & resp_inventada:
        fallos.append(f"ANTI-LEAK roto: 999 matchea contexto {sorted(ctx & resp_inventada)}")

    # R1g clave-aware: una clave del pool citada verbatim -> match; una clave
    # inventada (no en pool) o ausente -> sin match (permit-only, no alucina).
    _pool = ["1a./J. 174/2025 (11a.)", "I.4o.A.10 A (11a.)"]
    _r_ok = "conforme a la tesis 1a./J.  174/2025 (11a.) el criterio..."  # espacios distintos
    if claves_citadas_en_pool(_r_ok, _pool) != {"1a./J. 174/2025 (11a.)"}:
        fallos.append(f"clave-aware: no detecto clave del pool citada (espacios): {claves_citadas_en_pool(_r_ok, _pool)}")
    _r_hal = "segun la tesis 9a./J. 999/2099 (11a.) inventada"
    if claves_citadas_en_pool(_r_hal, _pool):
        fallos.append(f"clave-aware ANTI-LEAK roto: clave fuera de pool matcheo: {claves_citadas_en_pool(_r_hal, _pool)}")
    if claves_citadas_en_pool("respuesta sin ninguna clave", _pool):
        fallos.append("clave-aware: match espurio sin clave en respuesta")

    if fallos:
        print("AUTOTEST legal_ids: FALLÓ")
        for f in fallos:
            print("  -", f)
        return 1
    print("AUTOTEST legal_ids: OK (5 norm + 11 formas + 1 anti-leak)")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(_autotest())
