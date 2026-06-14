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
import threading
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

try:                       # importado como paquete: router.verificador_grounding
    from . import ciudades as _ciudades
except ImportError:        # importado con router/ directamente en sys.path
    import ciudades as _ciudades  # type: ignore

# MULTI-CIUDAD (fix BUG #1 de contaminacion cruzada):
# El estado ya NO es un unico cache global pegado al primer mapa cargado. Ahora es
# un REGISTRO por ciudad. `verificar_grounding(query, resp, ciudad=...)` valida
# SIEMPRE contra el mapa de ESA ciudad. Sin ciudad -> ciudad por defecto (CDMX),
# por lo que TODO caller viejo sigue funcionando sin cambios.
_MAPA_POR_CIUDAD: Dict[str, Dict] = {}
_MAPA_LOCK = threading.Lock()   # protege la PRIMERA carga de cada ciudad (file I/O)

# Compat: algunos call-sites/tests historicos leian estos nombres. Se mantienen
# como alias del estado de la ciudad por defecto para no romper imports viejos.
_MAPA_PATH = Path(str(_ciudades.paths_ciudad("")["mapa"]))
_MAPA_CACHE: Optional[Dict] = None

# Romano <-> entero (para normalizar fracciones citadas como "4" o "IV").
_ROMANO_A_INT = {
    "I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8,
    "IX": 9, "X": 10, "XI": 11, "XII": 12, "XIII": 13, "XIV": 14, "XV": 15,
    "XVI": 16, "XVII": 17, "XVIII": 18, "XIX": 19, "XX": 20, "XXI": 21,
}
_INT_A_ROMANO = {v: k for k, v in _ROMANO_A_INT.items()}


def cargar_mapa(ciudad: str = "", forzar: bool = False) -> Dict:
    """Carga (y cachea POR CIUDAD) el mapa_reglamento.json de `ciudad`.

    Sin `ciudad` -> ciudad por defecto (CDMX): retrocompatible al 100% con los
    callers viejos `cargar_mapa()` / `cargar_mapa(forzar=True)`.

    Fix BUG #1: cada ciudad tiene su PROPIA entrada en `_MAPA_POR_CIUDAD`, asi que
    consultar la Ciudad B nunca devuelve el mapa de la Ciudad A. La carga inicial
    de cada ciudad se serializa con `_MAPA_LOCK` (solo file I/O, sin red ni LLM:
    cero riesgo de deadlock con los pools de search.py). Si falta el archivo,
    retorna una estructura vacia SEGURA (no rompe el pipeline).
    """
    ckey = _ciudades.normalizar(ciudad)
    cached = _MAPA_POR_CIUDAD.get(ckey)
    if cached is not None and not forzar:
        return cached
    with _MAPA_LOCK:
        cached = _MAPA_POR_CIUDAD.get(ckey)
        if cached is not None and not forzar:
            return cached
        ruta = Path(str(_ciudades.paths_ciudad(ckey)["mapa"]))
        try:
            with open(ruta, encoding="utf-8") as f:
                datos = json.load(f)
        except Exception:
            datos = {
                "articulos_existentes": [], "articulos_derogados": [],
                "fracciones_por_articulo": {}, "fracciones_derogadas": {},
                "remision_enumeracion": {}, "remision_excepciones_art68": [],
            }
        _MAPA_POR_CIUDAD[ckey] = datos
        # Compat: mantener los alias del modulo apuntando a la ciudad por defecto.
        global _MAPA_CACHE
        if ckey == _ciudades.CIUDAD_DEFECTO:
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

# La respuesta NIEGA remision al deposito (corralon) — espejo de _RE_REMISION_AFIRMA.
# Conservador: construcciones negativas FUERTES y claras ("no procede la remision",
# "no va al corralon", "no sera remitido", "no aplica el corralon"). En prosa matizada
# preferimos NO disparar. Usado por la violacion 6 (remision indebidamente NEGADA, Patron C).
_RE_REMISION_NIEGA = re.compile(
    r"no\s+proced\w*\s+(?:la\s+|el\s+|de\s+)?(?:remisi[oó]n|corral[oó]n|dep[oó]sito)|"
    r"no\s+(?:va|ir[aá]n?|ir[ií]a|ser[aá]n?|ser[aá]s)\s+(?:remitid\w*|al\s+(?:corral[oó]n|dep[oó]sito))|"
    r"no\s+(?:se\s+)?(?:remit\w+|incaut\w+)\b|"
    r"no\s+(?:aplica|amerita|corresponde|hay|habr[aá])\s+(?:la\s+|el\s+|de\s+)?(?:remisi[oó]n|corral[oó]n|dep[oó]sito)|"
    r"no\s+(?:lo|la|los)\s+(?:remit\w+|lleva\w*\s+al\s+(?:corral[oó]n|dep[oó]sito))|"
    r"sin\s+remisi[oó]n\s+al\s+dep[oó]sito|"
    r"no\s+est[aá]\s+(?:en\s+)?(?:la\s+lista|contemplad\w*|previst\w*|incluid\w*)\b[^.]{0,40}(?:art[ií]?\.?\s*67|corral[oó]n|remisi[oó]n)|"
    r"(?:art[ií]?\.?\s*67|articulo\s+67)\s+no\s+(?:incluye|contempla|prev[eé]|enumera|menciona)",
    re.IGNORECASE,
)

# La negacion de remision es LEGITIMA si se ampara en la condicion del Art.67 Frac II:
# el conductor permanece a bordo y retira el vehiculo de inmediato (entonces NO hay
# remision). Si la respuesta invoca esta condicion, NO es Patron C -> no disparar.
_RE_COND_CONDUCTOR_ABORDO = re.compile(
    r"a\s+bordo|conductor\s+(?:presente|permanece|se\s+encuentra|sigue)|"
    r"retir(?:a|o|ar|[oó])\w*\s+(?:el\s+|de\s+|su\s+)?(?:veh[ií]culo|auto|carro|inmediat)|"
    r"se\s+retira\s+de\s+inmediato|retirarlo\s+de\s+inmediato",
    re.IGNORECASE,
)


def niega_remision(respuesta: str) -> bool:
    """True solo si la respuesta NIEGA remision al deposito de forma FUERTE y sin
    doble-negacion inmediata. Espejo conservador de afirma_remision()."""
    rn = _norm(respuesta)
    return bool(_RE_REMISION_NIEGA.search(rn))


def _cond_conductor_abordo(respuesta: str) -> bool:
    """True si la respuesta se ampara en la condicion del Art.67 Frac II (conductor a
    bordo que retira el vehiculo), una negacion de remision LEGITIMA -> no es Patron C."""
    return bool(_RE_COND_CONDUCTOR_ABORDO.search(_norm(respuesta)))


def _remision_en_lista_estricta(art: str, frac: str, enum: Dict) -> bool:
    """True SOLO si (art, frac) con FRACCION EXPLICITA esta en la lista taxativa del
    Art.67 (o el articulo entra con 'todas'). Mas estricto que _remision_valida_para:
    para acusar al modelo de NEGAR remision indebidamente exigimos certeza de que ESA
    fraccion concreta SI la activa. Un 'Art.30' citado sin fraccion podria ser una
    fraccion fuera de lista (ej. Art.30 IV), donde negar remision seria correcto."""
    entry = enum.get(str(art))
    if not entry:
        return False
    if entry.get("todas"):
        return True
    if not frac:
        return False
    return _frac_canon(frac) in [_frac_canon(f) for f in entry.get("fracciones", [])]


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


def verificar_grounding(query: str, respuesta: str, ciudad: str = "") -> Dict:
    """
    Verifica la respuesta contra el mapa estructural de `ciudad`.
    Sin `ciudad` -> ciudad por defecto (CDMX); 100% retrocompatible.

    Retorna:
      {
        "ok": bool,
        "violaciones": [ {tipo, cita, detalle} ],
        "correcciones": [str, ..],     # hechos estructurales a inyectar en regeneracion
      }
    """
    mapa = cargar_mapa(ciudad)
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

    # 6) REMISION INDEBIDAMENTE NEGADA (Patron C — espejo de la violacion 5).
    #    Q11 (doble fila = Art.30 Frac.XII) y Q15 (banqueta amarilla = Art.30 Frac.V):
    #    el modelo NEGO la remision ("no procede el corralon, no esta en la lista del
    #    Art.67") para una conducta cuyo (art,frac) SI figura en la lista taxativa del
    #    Art.67. Es una alucinacion de EXENCION negativa: inventa una salvedad que la
    #    fuente no respalda. Determinista, $0, GLOBAL. Solo dispara si:
    #      (a) la respuesta NIEGA remision de forma fuerte,
    #      (b) NO se ampara en la condicion legitima del Art.67 Frac II (conductor a
    #          bordo que retira el vehiculo de inmediato),
    #      (c) NO esta afirmando remision a la vez (evita correcciones contradictorias), y
    #      (d) cita un (art,frac) con FRACCION EXPLICITA que SI esta en la lista taxativa.
    if (enum and citas and niega_remision(respuesta)
            and not _cond_conductor_abordo(respuesta)
            and not afirma_remision(respuesta)):
        fundados = [(a, f) for (a, f) in citas
                    if _remision_en_lista_estricta(a, f, enum)]
        if fundados:
            cit = ", ".join(
                f"Art.{a}" + (f" Frac.{f}" if f else "") for a, f in fundados
            )
            violaciones.append({
                "tipo": "remision_indebidamente_negada",
                "cita": cit,
                "detalle": (
                    f"Niega remision al deposito pero {cit} SI figura en la lista "
                    f"taxativa del Art.67 (la remision SI procede)."
                ),
            })
            correcciones.append(
                f"El Art.67 enumera de forma TAXATIVA las conductas que SI activan remision al "
                f"deposito. La(s) cita(s) {cit} SI figura(n) en esa lista (Art.67 Frac.II remite a "
                f"esas fracciones del Art.30), por lo que la remision al deposito SI procede para "
                f"esta conducta cuando el conductor no se encuentra a bordo del vehiculo o se niega "
                f"a retirarlo de inmediato (condicion del Art.67). Es FALSO afirmar que no procede "
                f"el corralon por no estar en la lista del Art.67: SI esta. Corrige el veredicto: "
                f"indica la sancion (multa y/o puntos) Y que ademas procede la remision al deposito "
                f"en los terminos del Art.67."
            )

    # de-duplicar correcciones preservando orden
    vistas, dedup = set(), []
    for c in correcciones:
        if c not in vistas:
            vistas.add(c)
            dedup.append(c)

    return {"ok": not violaciones, "violaciones": violaciones, "correcciones": dedup}
