"""
verificador_grounding.py — Capa de GROUNDING ESTRUCTURAL ($0/query).

QUE HACE (deterministico, sin LLM, sin red)
  Coteja CADA cita "Art. X" / "Art. X, Frac. Y" de la respuesta de Sonnet contra
  el MAPA ESTRUCTURAL del reglamento (router/mapa_reglamento.json, derivado del
  .txt fuente). Detecta:
    1. ARTICULO INEXISTENTE  : la respuesta cita un articulo que no existe.
    2. ARTICULO DEROGADO     : cita como vigente un articulo derogado (ej. Art.61).
    3. FRACCION INEXISTENTE  : cita "Art.X Frac.Y" pero X no tiene la fraccion Y.
    4. FRACCION DEROGADA     : cita una fraccion derogada (ej. Art.67 Frac.VIII) <- Q2.
    5. REMISION NO FUNDADA   : afirma remision/deposito/corralon pero NINGUN
                               (art,frac) citado esta en la lista taxativa del
                               Art.67 (remision_enumeracion)               <- Q1 (parcial).

  Para cada violacion produce una CORRECCION estructural (texto a inyectar en la
  regeneracion dirigida). No bloquea por si solo: alimenta el mismo mecanismo de
  regeneracion-1-vez de la Capa A. Costo: $0 en verificacion; 1 Sonnet extra solo
  si hubo violacion real.

POR QUE EXISTE (la leccion)
  Verificar contra una tabla de reglas escrita de memoria solo caza errores
  anticipados. Verificar contra un mapa DERIVADO de la fuente caza la familia
  entera de "citas inventadas / fracciones derogadas", el modo de falla #1 de un
  RAG legal. El mapa se reconstruye con router/construir_mapa_reglamento.py.

BLUEPRINT
  Motor generico (este modulo) + mapa por vertical (mapa_reglamento.json).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

_MAPA_PATH = Path(__file__).parent / "mapa_reglamento.json"
_MAPA_CACHE: Optional[Dict] = None

# Romano <-> entero (para normalizar fracciones citadas como "4" o "IV").
_ROMANO_A_INT = {
    "I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8,
    "IX": 9, "X": 10, "XI": 11, "XII": 12, "XIII": 13, "XIV": 14, "XV": 15,
    "XVI": 16, "XVII": 17, "XVIII": 18, "XIX": 19, "XX": 20, "XXI": 21,
}
_INT_A_ROMANO = {v: k for k, v in _ROMANO_A_INT.items()}


def cargar_mapa(forzar: bool = False) -> Dict:
    """Carga (y cachea) mapa_reglamento.json. Si falta, retorna estructura vacia segura."""
    global _MAPA_CACHE
    if _MAPA_CACHE is not None and not forzar:
        return _MAPA_CACHE
    try:
        with open(_MAPA_PATH, encoding="utf-8") as f:
            datos = json.load(f)
    except Exception:
        datos = {
            "articulos_existentes": [], "articulos_derogados": [],
            "fracciones_por_articulo": {}, "fracciones_derogadas": {},
            "remision_enumeracion": {}, "remision_excepciones_art68": [],
        }
    _MAPA_CACHE = datos
    return datos


def _norm(texto: str) -> str:
    if not texto:
        return ""
    t = str(texto).lower()
    return t.translate(str.maketrans("áéíóúüñ", "aeiouun"))


def _frac_canon(frac: str) -> str:
    """Normaliza una fraccion citada a romana mayuscula. Acepta 'IV', 'iv', '4', 'IV Bis'."""
    if not frac:
        return ""
    f = frac.strip().upper().replace(".", "")
    bis = ""
    if f.endswith(" BIS"):
        bis = " Bis"
        f = f[:-4].strip()
    if re.fullmatch(r"[IVXLCDM]+", f):
        return f + bis
    if f.isdigit():
        return _INT_A_ROMANO.get(int(f), f) + bis
    return f + bis


# Patron de citas: "Art. 67, Frac. VIII" / "articulo 44 fraccion I" / "Art.21 Fracc. V" / "Art. 46"
# OJO: el prefijo de fraccion admite frac/fracc/fraccion para no dejar una 'c'
# suelta que el grupo de fraccion confundiria con el romano 'C'.
_RE_CITA = re.compile(
    r"art(?:[ií]culo)?\.?\s*(\d+)"
    r"(?:\s*[,;]?\s*fracc?(?:i[oó]n)?\.?\s*([IVXLCDM]+(?:\s+bis)?|\d+)\b)?",
    re.IGNORECASE,
)

# La respuesta AFIRMA remision (positivamente y SIN negacion cercana).
# Construcciones AFIRMATIVAS FUERTES: solo estas cuentan como "afirma remision".
# Deliberadamente conservador: en prosa legal matizada ("Art.67 permite remision
# solo si...", "NO procede el corralon") un detector laxo da falsos positivos que
# dispararian regeneraciones inutiles sobre respuestas correctas. Preferimos NO
# disparar antes que castigar una respuesta bien matizada.
_RE_REMISION_AFIRMA = re.compile(
    r"(ser[aá]n?\s+remitid|seras\s+remitid|"
    r"(?:te|lo|los|la)\s+remit(?:en|ir[aá]n?)|remiten\s+tu|remitir[aá]n?\s+tu|"
    r"procede\s+(?:la\s+)?(?:remisi[oó]n|el\s+corral[oó]n)|"
    r"remisi[oó]n\s+(?:es\s+)?obligatoria|remisi[oó]n\s+obligatoria|"
    r"se\s+(?:lo\s+|la\s+)?lleva(?:n|r[aá]n?)\b.{0,30}(?:dep[oó]sito|corral[oó]n))",
    re.IGNORECASE,
)

# FIX A (Paso 4 Lote 2): distinguir "remitir ante un JUEZ/MP" (remision de una PERSONA,
# Art.55/56/52) de "remision al DEPOSITO vehicular" (Art.67, el corralon). El detector
# de arriba matchea "te remiten ante el Juez Civico" y lo confundia con remision-corralon,
# vetando respuestas correctas de atropello-sin-lesion (Art.56) y de hechos con lesionados
# (Art.55). Si tras el verbo de remision la frase apunta a un juez/ministerio y NO menciona
# deposito/corralon, NO es remision al deposito -> no debe disparar remision_no_fundada.
_RE_REMISION_PERSONA = re.compile(
    r"\bante\b.{0,30}(juez|juzgado|civico|ministerio|autoridad)|"
    r"\b(juez|juzgado)\s+civico|ministerio\s+publico",
    re.IGNORECASE,
)
_RE_DEPOSITO = re.compile(r"dep[oó]sito|corral[oó]n", re.IGNORECASE)


def extraer_citas(respuesta: str) -> List[Tuple[str, str]]:
    """Devuelve lista de (articulo, fraccion_canon|'') citados en la respuesta, en orden."""
    citas: List[Tuple[str, str]] = []
    for m in _RE_CITA.finditer(respuesta):
        art = m.group(1)
        frac = _frac_canon(m.group(2)) if m.group(2) else ""
        citas.append((art, frac))
    return citas


def afirma_remision(respuesta: str) -> bool:
    """True solo si la respuesta afirma remision de forma FUERTE y sin negacion
    inmediata. Conservador a proposito (ver nota arriba)."""
    rn = _norm(respuesta)
    for m in _RE_REMISION_AFIRMA.finditer(rn):
        ini = max(0, m.start() - 22)
        previo = rn[ini:m.start()]
        if re.search(r"\bno\b|\btampoco\b|\bsin\b", previo):
            continue
        # FIX A: si tras el verbo de remision la frase remite a un juez/ministerio
        # (remision de PERSONA, Art.55/56/52) y NO menciona deposito/corralon, NO es
        # remision al deposito vehicular -> no cuenta como "afirma remision-corralon".
        post = rn[m.end():m.end() + 60]
        if _RE_REMISION_PERSONA.search(post) and not _RE_DEPOSITO.search(post):
            continue
        return True
    return False


def _remision_valida_para(art: str, frac: str, enum: Dict) -> bool:
    """True si (art,frac) esta en la enumeracion taxativa del Art.67."""
    entry = enum.get(str(art))
    if not entry:
        return False
    if entry.get("todas"):
        return True
    if not frac:
        # Cito el articulo sin fraccion: lo aceptamos como soporte plausible
        # (el detalle de fraccion lo cubre la regla de fracciones).
        return True
    return _frac_canon(frac) in [_frac_canon(f) for f in entry.get("fracciones", [])]


def verificar_grounding(query: str, respuesta: str) -> Dict:
    """
    Verifica la respuesta contra el mapa estructural.

    Retorna:
      {
        "ok": bool,
        "violaciones": [ {tipo, cita, detalle} ],
        "correcciones": [str, ..],     # hechos estructurales a inyectar en regeneracion
      }
    """
    mapa = cargar_mapa()
    existentes: Set[str] = set(str(a) for a in mapa.get("articulos_existentes", []))
    derogados: Set[str] = set(str(a) for a in mapa.get("articulos_derogados", []))
    fpa: Dict = mapa.get("fracciones_por_articulo", {})
    fdero: Dict = mapa.get("fracciones_derogadas", {})
    enum: Dict = mapa.get("remision_enumeracion", {})

    violaciones: List[Dict] = []
    correcciones: List[str] = []

    citas = extraer_citas(respuesta)

    for art, frac in citas:
        a = str(art)
        # 1) articulo inexistente (solo si tenemos mapa cargado)
        if existentes and a not in existentes:
            violaciones.append({
                "tipo": "articulo_inexistente", "cita": f"Art.{a}",
                "detalle": f"El Art.{a} no existe en el reglamento indexado.",
            })
            correcciones.append(
                f"El Articulo {a} NO existe en el Reglamento de Transito. NO lo cites. "
                f"Usa unicamente articulos presentes en los fragmentos del contexto."
            )
            continue

        # 2) articulo derogado citado como vigente
        if a in derogados:
            violaciones.append({
                "tipo": "articulo_derogado", "cita": f"Art.{a}",
                "detalle": f"El Art.{a} esta DEROGADO.",
            })
            correcciones.append(
                f"El Articulo {a} esta DEROGADO en el reglamento vigente. NO lo cites como fundamento."
            )
            continue

        if frac:
            fc = _frac_canon(frac)
            # 3) fraccion derogada (Q2: Art.67 Frac.VIII)
            fdero_art = [_frac_canon(x) for x in fdero.get(a, [])]
            if fc in fdero_art:
                violaciones.append({
                    "tipo": "fraccion_derogada", "cita": f"Art.{a} Frac.{fc}",
                    "detalle": f"La fraccion {fc} del Art.{a} esta DEROGADA.",
                })
                correcciones.append(
                    f"La fraccion {fc} del Articulo {a} esta DEROGADA ('Se deroga'). "
                    f"NO la cites. Si la regla aplicable esta en los parrafos generales del "
                    f"Art.{a} (sin numeral de fraccion), cita el Articulo {a} SIN fraccion."
                )
                continue
            # 4) fraccion inexistente para ese articulo
            fpa_art = [_frac_canon(x) for x in fpa.get(a, [])]
            if fpa_art and fc not in fpa_art:
                violaciones.append({
                    "tipo": "fraccion_inexistente", "cita": f"Art.{a} Frac.{fc}",
                    "detalle": f"El Art.{a} no tiene la fraccion {fc} (tiene: {fpa.get(a)}).",
                })
                correcciones.append(
                    f"El Articulo {a} NO tiene una fraccion {fc}. Sus fracciones reales son: "
                    f"{', '.join(fpa.get(a, [])) or 'ninguna'}. Cita la fraccion correcta del "
                    f"fragmento que respalda tu veredicto, o el articulo SIN fraccion si el "
                    f"respaldo esta en un parrafo general."
                )
                continue

    # 5) REMISION NO FUNDADA: afirma remision pero ningun (art,frac) citado la sostiene.
    if enum and afirma_remision(respuesta) and citas:
        sostiene = any(_remision_valida_para(a, f, enum) for (a, f) in citas)
        if not sostiene:
            arts_citados = sorted({a for a, _ in citas}, key=lambda s: (len(s), s))
            violaciones.append({
                "tipo": "remision_no_fundada", "cita": f"arts citados: {arts_citados}",
                "detalle": "Afirma remision al deposito pero ninguna cita esta en la lista taxativa del Art.67.",
            })
            correcciones.append(
                "El Art.67 enumera de forma TAXATIVA las unicas conductas que activan remision al "
                "deposito. Ninguno de los articulos/fracciones que citaste esta en esa lista, por lo "
                "tanto NO procede remision al deposito por esta conducta. NO afirmes remision ni "
                "corralon: indica la sancion que SI corresponde (multa y/o puntos) segun el fragmento."
            )

    # de-duplicar correcciones preservando orden
    vistas, dedup = set(), []
    for c in correcciones:
        if c not in vistas:
            vistas.add(c)
            dedup.append(c)

    return {"ok": not violaciones, "violaciones": violaciones, "correcciones": dedup}
