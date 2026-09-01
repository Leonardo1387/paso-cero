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

__all__ = [
    "normalizar_id_articulo",
    "formas_comparables",
    "expandir_conjunto",
    "extraer_ids_de_texto",
    "claves_citadas_en_pool",
]

# --- Prefijos de colección que preceden a un ID punteado/sintético -----------
# Consolidado de R1d/R1e/R1f (search.py L4909). 'TMEC\d+' cubre 'TMEC4-...'.
# 'ANEXO\d+DELASRGC' cubre ANEXO1/ANEXO5 de un golpe. 'NOM\d+' (R2, Ago 2026)
# cubre 'NOM068-5.3' -> '5.3' para que un numeral de NOM citado en prosa matchee.
#
# R1h (Ago 2026, DL9 LABORAL) — AUDITORÍA $0 (scripts/_diag_prefijos_dl9.py)
# encontró 27 familias de prefijo HUÉRFANAS que este regex NO reconocía y que
# por tanto el guardrail podía VETAR en falso (misma clase que R1d/R1e/R1f;
# caso raíz: metadata LABORAL 'NOM035STPS2018-5.3' vs cita 'numeral 5.3').
# Agregadas, permit-only, MISMISMO orden de especificidad (alternativa más
# específica ANTES de la general, porque el regex elige la primera que matchea
# en cada posición):
#   - NOM con código compuesto: NOM\d+[A-Z0-9]+ ANTES de NOM\d+ (regex NFA:
#     'NOM035STPS2018-' matchea la compuesta; 'NOM068-' cae a NOM\d+ porque el
#     sufijo alfanumérico exige al menos un char tras los dígitos y el '-' lo
#     impide). [A-Z0-9]+ cubre códigos con letras Y dígitos alternados
#     ('SSA1SCFI', 'SCFI2004', '051SCFISSA1'). Cubre NOM035STPS2018 (LABORAL,
#     204ch), NOM141SSA1SCFI/NOM050SCFI2004/NOM051SCFISSA1/NOM004SCFI2006/
#     NOM024SCFI2013/NOM015SCFI2007 (COMEX, 261ch).
#   - ANEXO\d+DELASRG ANTES de ANEXO\d+DELASRGC: cubre ANEXOs 11/12/15/16/18/
#     19/24/25/26/30 'DELASRG' (COMEX, 136ch) sin romper los 'DELASRGC'.
#   - GUIACOMPLETOCA / REGLASCOMPLEME / REGLASGENERALE (COMEX, 50ch).
#   - SICT (CARRETERAS-FEDERAL-B2B, 188ch, reglamentos SCT curados).
#   - ÉPOCAS de jurisprudencia VI|VII|VIII|IX como prefijo ('VIII-CASE-2CE-7'):
#     los índices -JURISPRUDENCIA guardan IDs sintéticos con época romana al
#     frente; quitarla deja el resto del ID (permit-only). Van ANTES de nada
#     más; la alternativa \b no aplica aquí porque el regex es anclado ^.
_RE_PREFIJO_COLECCION = re.compile(
    r"^(?:RGCE|RMF|INSTRUCTIVOCOM|IMMEX|SA|AERO|TABULADOR|TMEC\d+|TMEC"
    r"|ANEXO\d+DELASRGC|ANEXO20GUIADEL|ANEXO\d+DELASRG|CARTAPORTE"
    r"|NOTASNACIONALE|DOFLIGIE|GUIACOMPLETOCA|REGLASCOMPLEME|REGLASGENERALE"
    r"|SICT|NOM\d+[A-Z0-9]+|NOM\d+|VIII|VII|VI|IX)-",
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
# R2 (Ago 2026, HANDOFF_FIX_GLOBAL #17) — EXTRACTOR ÚNICO DE IDs DE TEXTO.
#
# Reemplaza el regex roto de search.py:5118 `(?:art(?:iculo)?\.?\s*)(\d+)`, que
# tenía DOS defectos estructurales (auditoría §1):
#   1) EXIGE la palabra "art": no veía "Regla 2.5.1", "numeral 5.3", "NOM-068".
#   2) SOLO captura \d+: "artículo 2.5.1" -> "2"; "13-A" -> "13"; "6o" -> "6".
#      Perdía jerarquía/sufijo/ordinal.
#
# Este extractor cosecha TODOS los IDs citables de un texto (respuesta O chunk)
# reconociendo las familias NUMÉRICAS de la §1 (numeral entero, ordinal, sufijo/
# bis, punteado con/sin prefijo de colección). Devuelve tokens CRUDOS
# normalizados; el matching permit-only lo sigue haciendo `formas_comparables`/
# `expandir_conjunto` (misma familia, nunca inventa un número ajeno). Es un
# SUPERSET compatible del regex viejo: para "el artículo 62 dispone" devuelve
# {"62"}, así que el carril vial ve exactamente el mismo "62" de antes.
#
# CLAVES DE TESIS: se mantienen en `claves_citadas_en_pool` (abajo) porque su
# validación REQUIERE el pool recuperado (match verbatim airtight). Unificar
# ambas en este módulo elimina el "canal separado" que diagnosticaba la SPEC,
# sin relajar el anti-alucinación de tesis. NO se mete la clave al set numérico.
#
# ROMANOS (fracción IV): NO se cosechan aquí. La verificación art+fracción vive
# en su propio bloque de `validar_groundedness` (pares art/frac); meter romanos
# al set de artículos sólo muddearía la intersección numérica sin ganar nada.
#
# Palabras-guía que introducen un ID legal en prosa. Sin una de ellas NO se
# cosecha un número pelado (evita cosechar años, montos, cantidades del texto).
_RE_CITA_ID = re.compile(
    r"\b(?:art[íi]culos?|art\.?|regla|numeral|apartado|inciso|fracci[óo]n(?:es)?)\s*"
    r"("
    r"\d+(?:\.\d+)+"              # punteado: 2.5.1, 7.1.2, 5.3
    r"|\d+\s*-\s*[A-Za-z]{1,4}\b"  # sufijo alfabético: 13-A, 29-A, 288-A
    r"|\d+\s+bis\b"               # bis: 137 bis
    r"|\d+\s*[oº]\b"             # ordinal: 6o, 1o, 2º
    r"|\d+"                        # numeral entero: 62, 167
    r")",
    re.I,
)
# NOM con numeral: "NOM-068 ... numeral 5.3" / "NOM-068-SCFI". Cosecha la clave
# NOM normalizada ('NOM068') para que matchee metadata 'NOM068-<numeral>' vía
# el prefijo NOM\d+ de _RE_PREFIJO_COLECCION (el numeral 5.3 lo cosecha _RE_CITA_ID).
_RE_NOM = re.compile(r"\bNOM-?(\d+)\b", re.I)

# ---------------------------------------------------------------------------
# R1i (Ago 2026, DL9 LABORAL post-R1h) — el borrador de Sonnet SÍ citaba bien
# ("FUENTE: Art. NOM035STPS2018-7.1, 5.3, 5.8, 7.6, 7.8, 7.9") pero el
# extractor solo cosechó {'NOM035','NOM030','035','030'} -> intersección vacía
# -> veto $0 (diag scripts/_diag_dl9_guardrail.py). DOS huecos estructurales:
#   (a) ID con prefijo de colección tras la palabra-guía: todas las alternativas
#       de _RE_CITA_ID empiezan con \d+, así que "Art. NOM035STPS2018-7.1" no
#       cosechaba NADA (el token empieza con letra).
#   (b) hermanos de lista de cita: "Art. X-7.1, 5.3, 5.8, 7.6" — los numerales
#       tras coma NO tienen palabra-guía propia y se perdían.
# Fix GLOBAL (no por-caso), permit-only, mismo caracter que R1/R1b..R1h: solo
# puede convertir veto-falso -> permitir; jamás inventa un número ajeno (los 3
# guards anti-alucinación corren ARRIBA en validar_groundedness y no se tocan).
#
# Tokens de ID citable, dos variantes:
#   _TOK_ID_COMPLETO — primera posición tras palabra-guía (admite entero pelado,
#       necesario para la no-regresión vial "artículo 62").
#   _TOK_ID_LISTA — hermanos tras coma/'y': SOLO formas distintivas (prefijo de
#       colección, punteado, sufijo, bis, ordinal). SIN entero pelado: un entero
#       suelto tras coma puede ser año/monto/días de prosa incidental y cosecharlo
#       abriría superficie de match espurio (ver PITFALL en autotest).
_TOK_PREFIJADO = r"[A-Z]{2,}[A-Z0-9]*-(?:\d+(?:\.\d+)*|s\d+)"  # NOM035STPS2018-7.1, TMEC4-4.5, IMMEX-s19
_TOK_PUNTEADO  = r"\d+(?:\.\d+)+"                              # 2.5.1, 7.1.2, 5.3
_TOK_SUFIJO    = r"\d+\s*-\s*[A-Za-z]{1,4}\b"                  # 13-A, 29-A
_TOK_BIS       = r"\d+\s+bis\b"                                # 137 bis
_TOK_ORDINAL   = r"\d+\s*[oº]\b"                               # 6o, 1o, 2º
_TOK_ENTERO    = r"\d+"                                        # 62, 167

_TOK_ID_COMPLETO = "|".join(
    [_TOK_PREFIJADO, _TOK_PUNTEADO, _TOK_SUFIJO, _TOK_BIS, _TOK_ORDINAL, _TOK_ENTERO])
_TOK_ID_LISTA = "|".join(
    [_TOK_PREFIJADO, _TOK_PUNTEADO, _TOK_SUFIJO, _TOK_BIS, _TOK_ORDINAL])

_RE_CITA_ID = re.compile(
    r"\b(?:art[íi]culos?|art\.?|regla|numeral|apartado|inciso|fracci[óo]n(?:es)?)\s*"
    r"((?:" + _TOK_ID_COMPLETO + r"))"
    r"((?:\s*[,y]\s*(?:" + _TOK_ID_LISTA + r"))*)",  # R1i(b): lista de cita
    re.I,
)
_RE_TOK_LISTA = re.compile(_TOK_ID_LISTA, re.I)

# R1i(a+) — ID con prefijo de colección es INEQUÍVOCO (un año/monto/día nunca
# tiene la forma LETRAS-dígitos.punteados), así que se cosecha GLOBALMENTE, sin
# palabra-guía. Cubre "FUENTE: NOM035STPS2018-7.1 ..." y prosa técnica. El
# matching permit-only lo sigue haciendo expandir_conjunto: un token espurio de
# prosa (ej. 'STPS-2009' dentro de 'NOM-035-STPS-2009') solo produce formas que
# no matchean ningún numeral del contexto -> inocuo.
_RE_ID_COLECCION = re.compile(r"\b(?:" + _TOK_PREFIJADO + r")\b", re.I)


def extraer_ids_de_texto(texto: str) -> set:
    """Cosecha TODOS los IDs citables (familias numéricas) de un texto —
    respuesta de Sonnet o texto de un chunk. Reconoce numeral, ordinal, sufijo/
    bis y punteado (con o sin prefijo de colección). Permit-only: devuelve tokens
    crudos normalizados; jamás inventa. Drop-in para el regex roto de L5118.

    Devuelve un set de strings listos para pasar por `expandir_conjunto`.
    """
    ids: set = set()
    if not texto:
        return ids
    for m in _RE_CITA_ID.finditer(texto):
        tok = normalizar_id_articulo(m.group(1))
        # ordinal '6º' -> '6o' para que formas_comparables (regla 4, ASCII) lo abra.
        tok = tok.replace("º", "o")
        if tok:
            ids.add(tok)
        # R1i(b): hermanos de la lista de cita ("Art. X-7.1, 5.3, 5.8 ...").
        cola = m.group(2)
        if cola:
            for m2 in _RE_TOK_LISTA.finditer(cola):
                t2 = normalizar_id_articulo(m2.group(0)).replace("º", "o")
                if t2:
                    ids.add(t2)
    for m in _RE_NOM.finditer(texto):
        ids.add("NOM" + m.group(1))
    # R1i(a+): IDs con prefijo de colección, inequívocos, sin palabra-guía.
    for m in _RE_ID_COLECCION.finditer(texto):
        tok = normalizar_id_articulo(m.group(0))
        if tok:
            ids.add(tok)
    return ids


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

    # R2 extraer_ids_de_texto: cosecha las familias numéricas de la §1 en PROSA
    # (lo que el regex viejo `art (\d+)` NO podía). Cada tupla: (texto, id que
    # DEBE aparecer en el set crudo cosechado).
    for texto, debe in [
        ("el artículo 62 dispone la sanción", "62"),          # numeral (NO-REGRESION VIAL)
        ("conforme a la Regla 2.5.1 del RGCE", "2.5.1"),        # punteado sin 'art' (C5!)
        ("según el numeral 5.3 aplicable", "5.3"),              # numeral sin 'art'
        ("de acuerdo con el artículo 13-A", "13-A"),           # sufijo alfabético
        ("lo previsto en el artículo 137 bis", "137 bis"),      # bis
        ("el artículo 6o constitucional", "6o"),               # ordinal
        ("art. 167 de la Ley del ISR", "167"),                 # abreviatura art.
    ]:
        got = extraer_ids_de_texto(texto)
        if debe not in got:
            fallos.append(f"extraer({texto!r}) no contiene {debe!r}: {sorted(got)}")

    # R2 NOM: 'NOM-068 numeral 5.3' -> cosecha 'NOM068' Y '5.3', y matchea la
    # metadata 'NOM068-5.3' vía expandir_conjunto (prefijo NOM\d+ + numeral).
    _ids_nom = extraer_ids_de_texto("conforme a la NOM-068 numeral 5.3")
    if "NOM068" not in _ids_nom or "5.3" not in _ids_nom:
        fallos.append(f"extraer NOM: {sorted(_ids_nom)} no trae NOM068 y 5.3")
    if not (expandir_conjunto(_ids_nom) & expandir_conjunto({"NOM068-5.3"})):
        fallos.append("NOM: respuesta 'NOM-068 numeral 5.3' no matchea metadata 'NOM068-5.3'")

    # R2 NO-REGRESION VIAL end-to-end: el path vial ve el MISMO '62' de antes.
    if extraer_ids_de_texto("el artículo 62 dispone") != {"62"}:
        fallos.append(f"NO-REGRESION VIAL: extraer('...art 62...')={extraer_ids_de_texto('el artículo 62 dispone')} != {{'62'}}")

    # R1i (DL9 LABORAL) — (a) ID con prefijo de colección tras palabra-guía y
    # (b) hermanos de lista de cita. Fixture: borrador REAL descartado de DL9.
    _borrador_dl9 = (
        "FUENTE: Art. NOM035STPS2018-7.1, 5.3, 5.8, 7.6, 7.8, 7.9 — NOM-035-STPS-2018"
    )
    _ids_dl9 = extraer_ids_de_texto(_borrador_dl9)
    for _debe in ("NOM035STPS2018-7.1", "5.3", "5.8", "7.6", "7.8", "7.9"):
        if _debe not in _ids_dl9:
            fallos.append(f"R1i: extraer(borrador DL9) no trae {_debe!r}: {sorted(_ids_dl9)}")
    # Variante en MINÚSCULAS (validar_groundedness normaliza la respuesta antes de extraer).
    _ids_dl9_lc = extraer_ids_de_texto(_borrador_dl9.lower())
    if not (_ids_dl9_lc & {"nom035stps2018-7.1", "5.3"}):
        fallos.append(f"R1i minúsculas: {sorted(_ids_dl9_lc)} no trae nom035stps2018-7.1 y 5.3")
    # End-to-end: el borrador DL9 (expandido) DEBE intersectar la metadata NOM035.
    _ctx_nom = expandir_conjunto({"NOM035STPS2018-5.3", "NOM035STPS2018-7.1",
                                  "NOM035STPS2018-7.6", "NOM035STPS2018-7.8"})
    if not (expandir_conjunto(_ids_dl9) & _ctx_nom):
        fallos.append(f"R1i E2E: borrador DL9 no matchea metadata NOM035: "
                      f"{sorted(expandir_conjunto(_ids_dl9))} vs {sorted(_ctx_nom)}")
    # R1i anti-leak: entero pelado tras coma NO se cosecha (puede ser año/monto);
    # y un token de prosa tipo 'STPS-2009' no matchea contexto NOM035.
    _ids_coma = extraer_ids_de_texto("el artículo 62, y en 2026 pagó 5000")
    if "2026" in _ids_coma or "5000" in _ids_coma:
        fallos.append(f"R1i anti-leak: cosechó entero tras coma: {sorted(_ids_coma)}")
    _ctx_nom35 = expandir_conjunto({"NOM035STPS2018-5.3"})
    _resp_nom30 = expandir_conjunto(extraer_ids_de_texto("conforme a la NOM-030-STPS-2009"))
    if _ctx_nom35 & _resp_nom30:
        fallos.append(f"R1i anti-leak: NOM-030 matcheó contexto NOM035: {sorted(_ctx_nom35 & _resp_nom30)}")
    # Anti-fuga inventado sigue bloqueado con el extractor nuevo.
    if expandir_conjunto({"NOM035STPS2018-5.3"}) & expandir_conjunto(extraer_ids_de_texto("según el artículo 999 inventado")):
        fallos.append("R1i anti-fuga: art 999 inventado matcheó contexto NOM035")

    # R2 ANTI-FUGA: un número pelado SIN palabra-guía (año, monto) NO se cosecha;
    # y una clave/numero inventado no matchea contexto real.
    if extraer_ids_de_texto("en el año 2026 pagó 5000 pesos de multa"):
        fallos.append(f"ANTI-FUGA: cosechó números sin palabra-guía: {sorted(extraer_ids_de_texto('en el año 2026 pagó 5000 pesos'))}")
    _ctx_real = expandir_conjunto({"RGCE-7.1.2", "IMMEX-s19"})
    _resp_hal = expandir_conjunto(extraer_ids_de_texto("según el artículo 999 esto se permite"))
    if _ctx_real & _resp_hal:
        fallos.append(f"ANTI-FUGA: art 999 inventado matcheó contexto {sorted(_ctx_real & _resp_hal)}")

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
    print("AUTOTEST legal_ids: OK (norm + formas + anti-leak + R2 extractor + clave-aware)")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(_autotest())
