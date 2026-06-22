"""
verificador_caso.py — Capa A: verificacion determinista post-generacion ($0/query).

QUE HACE
  Despues de que Sonnet redacta la respuesta, esta capa la valida contra una
  TABLA DE REGLAS (router/reglas_caso.json) que codifica el razonamiento legal
  de CRUCE (multi-hop) que el LLM hace de forma poco confiable. Ejemplos:
    - "sin licencia"  => SI procede remision al deposito (Art.44 I b -> Art.67 IV).
    - placas foraneas => el agente retira placa delantera / retiene tarjeta o licencia.
    - coherencia: si NO tienes licencia, prohibido afirmar "te retienen la licencia".

  No usa LLM ni red: es deterministica y cuesta $0. Solo si encuentra una
  violacion, generar_respuesta() hace UNA regeneracion dirigida (1 Sonnet extra),
  inyectando las correcciones exactas. Asi el costo solo se paga cuando hace falta.

BLUEPRINT
  Todo el conocimiento legal vive en reglas_caso.json (editable sin codigo).
  Para otro vertical (otra ciudad / industria) se reemplaza ese JSON. Este modulo
  es el MOTOR generico de verificacion; el JSON es la PERILLA por cliente.
"""
from __future__ import annotations

import json
import re
import threading
import unicodedata
from pathlib import Path
from typing import Dict, List, Set

try:                       # importado como paquete: router.verificador_caso
    from . import ciudades as _ciudades
except ImportError:        # importado con router/ directamente en sys.path
    import ciudades as _ciudades  # type: ignore

# MULTI-CIUDAD: registro de reglas POR CIUDAD (igual que verificador_grounding).
# `ciudad=""` -> ciudad por defecto (CDMX); todo caller viejo sigue funcionando.
_REGLAS_POR_CIUDAD: Dict[str, Dict] = {}
_REGLAS_LOCK = threading.Lock()   # protege la PRIMERA carga de cada ciudad (file I/O)

# Compat: nombres historicos como alias de la ciudad por defecto.
_REGLAS_PATH = Path(str(_ciudades.paths_ciudad("")["reglas"]))
_REGLAS_CACHE: Dict | None = None


def _norm(texto: str) -> str:
    """minuscula + sin diacriticos, para matching robusto.

    FIX GLOBAL (jun2026): antes usaba una tabla manual str.maketrans('aeiouun') que
    SOLO cubria acentos AGUDOS (a,e,i,o,u). Una query real con acento GRAVE ('no pase'
    escrito 'no pasè') NO se normalizaba -> 'pase' != 'pase' -> el hecho conduce_con_alcohol
    no disparaba (BUG 1 del probe). Eso era un parche-por-tipo-de-acento. Ahora se quitan
    TODOS los diacriticos via unicodedata (graves, agudos, circunflejos, dieresis, tilde
    de la ñ), de una sola pasada y para siempre. La 'ñ' se colapsa a 'n', consistente con
    el comportamiento anterior y con el matching de patrones (que se escriben sin acentos).
    """
    if not texto:
        return ""
    t = unicodedata.normalize("NFD", str(texto).lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def cargar_reglas(ciudad: str = "", forzar: bool = False) -> Dict:
    """Carga (y cachea POR CIUDAD) el reglas_caso.json de `ciudad`.
    Sin `ciudad` -> ciudad por defecto (CDMX); retrocompatible con cargar_reglas()
    y cargar_reglas(forzar=True). Si falla, retorna estructura vacia segura.
    Carga inicial serializada con _REGLAS_LOCK (solo file I/O; sin red/LLM)."""
    ckey = _ciudades.normalizar(ciudad)
    cached = _REGLAS_POR_CIUDAD.get(ckey)
    if cached is not None and not forzar:
        return cached
    with _REGLAS_LOCK:
        cached = _REGLAS_POR_CIUDAD.get(ckey)
        if cached is not None and not forzar:
            return cached
        ruta = Path(str(_ciudades.paths_ciudad(ckey)["reglas"]))
        try:
            with open(ruta, encoding="utf-8") as f:
                datos = json.load(f)
        except Exception:
            datos = {"hechos": {}, "reglas": [], "articulos_ruido": []}
        _REGLAS_POR_CIUDAD[ckey] = datos
        global _REGLAS_CACHE
        if ckey == _ciudades.CIUDAD_DEFECTO:
            _REGLAS_CACHE = datos
        return datos


def articulos_ruido(ciudad: str = "") -> List[str]:
    """Articulos puramente definitorios a excluir del contexto (Fase B). Ej: Art.4."""
    return [str(a) for a in cargar_reglas(ciudad).get("articulos_ruido", [])]


def _match_regex_any(qn: str, patrones_regex: List[str]) -> bool:
    """True si algun patron regex hace match en qn (ya normalizado: minuscula sin
    acentos). Un patron invalido se ignora — nunca rompe el detector."""
    for rx in patrones_regex:
        try:
            if re.search(rx, qn):
                return True
        except re.error:
            continue
    return False


def detectar_hechos(query: str, ciudad: str = "") -> Set[str]:
    """Detecta los hechos del caso presentes en la query (deterministico).

    FIX GLOBAL (13-Jun): cada hecho en reglas_caso.json puede declarar, ademas de
    las subcadenas literales, expresiones regulares — para capturar redacciones que
    NO estan escritas a mano (cualquier edad 0-17, 'moto' suelta, etc.) y acabar con
    el ciclo de 'parche por-frase'. Campos soportados por hecho:
      - patrones        : subcadenas literales (match por 'in'; retrocompatible).
      - patrones_regex  : regex (la red global). Se evaluan sobre qn normalizado,
                          asi que deben escribirse sin acentos (p.ej. 'anos').
      - excluir         : subcadenas que VETAN el match.
      - excluir_regex   : regex que vetan el match.
    """
    qn = _norm(query)
    hechos: Set[str] = set()
    for nombre, cfg in cargar_reglas(ciudad).get("hechos", {}).items():
        patrones = cfg.get("patrones", [])
        patrones_regex = cfg.get("patrones_regex", [])
        excluir = cfg.get("excluir", [])
        excluir_regex = cfg.get("excluir_regex", [])
        hit = any(_norm(p) in qn for p in patrones) or _match_regex_any(qn, patrones_regex)
        vetado = any(_norm(e) in qn for e in excluir) or _match_regex_any(qn, excluir_regex)
        if hit and not vetado:
            hechos.add(nombre)
    return hechos


def articulos_garantizados_por_hechos(query: str, ciudad: str = "") -> Set[str]:
    """Articulos que una regla APLICABLE (si_hechos ⊆ hechos del caso) avala en su
    afirmacion_correcta. Verificado contra la fuente, $0. Independiente de si hubo
    violacion/regeneracion: si la regla aplica, sus articulos quedan grounded para
    el guardrail (codifican el cruce multi-hop que la recuperacion lexica no trae,
    ej. Art.44 para 'menor conduce VEMEPE')."""
    hechos = detectar_hechos(query, ciudad)
    arts: Set[str] = set()
    for regla in cargar_reglas(ciudad).get("reglas", []):
        requeridos = set(regla.get("si_hechos", []))
        if requeridos and requeridos.issubset(hechos):
            for a in re.findall(r"art(?:[ií]culo)?\.?\s*(\d+)",
                                regla.get("afirmacion_correcta", ""), re.I):
                arts.add(a)
    return arts


def verificar_respuesta(query: str, respuesta: str, ciudad: str = "") -> Dict:
    """
    Verifica la respuesta contra las reglas activadas por los hechos de la query.
    Sin `ciudad` -> ciudad por defecto (CDMX); 100% retrocompatible.

    Retorna:
      {
        "ok": bool,                       # True si no hay violaciones
        "hechos": [..],                   # hechos detectados en la query
        "violaciones": [ {regla, tipo, detalle} ],
        "correcciones": [str, ..],        # afirmaciones correctas a inyectar en la regeneracion
      }
    """
    reglas_cfg = cargar_reglas(ciudad)
    hechos = detectar_hechos(query, ciudad)
    rn = _norm(respuesta)

    violaciones: List[Dict] = []
    correcciones: List[str] = []

    for regla in reglas_cfg.get("reglas", []):
        requeridos = set(regla.get("si_hechos", []))
        if not requeridos or not requeridos.issubset(hechos):
            continue  # esta regla no aplica a este caso

        # si_hechos_no: hechos que VETAN la regla. Si CUALQUIERA esta presente, la
        # regla no aplica. Sirve para excluir el caso legitimamente distinto sin
        # depender del texto de la respuesta (ej. la regla "auto SI va al deposito"
        # NO debe dispararse cuando el vehiculo es de carga peligrosa, que SI esta
        # exento por Art.68). El discriminador es un HECHO de la query, no una
        # subcadena de la respuesta que el LLM puede falsear citando el articulo.
        vetados = set(regla.get("si_hechos_no", []))
        if vetados and (vetados & hechos):
            continue

        rid = regla.get("id", "?")
        correccion = regla.get("afirmacion_correcta", "")

        # (1) prohibido_afirmar: la respuesta NO debe contener estos patrones
        for pa in regla.get("prohibido_afirmar", []):
            patron = pa.get("patron", "")
            if not patron:
                continue
            try:
                m = re.search(patron, rn)
            except re.error:
                continue
            if m:
                # excepto_si_contiene: si la respuesta ya matiza, no es violacion
                excepciones = [_norm(e) for e in pa.get("excepto_si_contiene", [])]
                if any(e in rn for e in excepciones):
                    continue
                violaciones.append({
                    "regla": rid,
                    "tipo": "afirmacion_prohibida",
                    "detalle": f"la respuesta afirma algo legalmente incorrecto: '{m.group(0)[:80]}'",
                })
                if correccion and correccion not in correcciones:
                    correcciones.append(correccion)

        # (2) debe_contener: la respuesta DEBE mencionar al menos uno de estos
        dc = regla.get("debe_contener", {})
        requeridos_any = [_norm(s) for s in dc.get("any", [])]
        if requeridos_any and not any(s in rn for s in requeridos_any):
            violaciones.append({
                "regla": rid,
                "tipo": "informacion_faltante",
                "detalle": "la respuesta omite informacion legal obligatoria para este caso",
            })
            if correccion and correccion not in correcciones:
                correcciones.append(correccion)

    return {
        "ok": not violaciones,
        "hechos": sorted(hechos),
        "violaciones": violaciones,
        "correcciones": correcciones,
    }
