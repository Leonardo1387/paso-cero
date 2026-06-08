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
from pathlib import Path
from typing import Dict, List, Set

_REGLAS_PATH = Path(__file__).parent / "reglas_caso.json"
_REGLAS_CACHE: Dict | None = None


def _norm(texto: str) -> str:
    """minuscula + sin acentos, para matching robusto."""
    if not texto:
        return ""
    t = str(texto).lower()
    trans = str.maketrans("áéíóúüñ", "aeiouun")
    return t.translate(trans)


def cargar_reglas(forzar: bool = False) -> Dict:
    """Carga (y cachea) reglas_caso.json. Si falla, retorna estructura vacia segura."""
    global _REGLAS_CACHE
    if _REGLAS_CACHE is not None and not forzar:
        return _REGLAS_CACHE
    try:
        with open(_REGLAS_PATH, encoding="utf-8") as f:
            datos = json.load(f)
    except Exception:
        datos = {"hechos": {}, "reglas": [], "articulos_ruido": []}
    _REGLAS_CACHE = datos
    return datos


def articulos_ruido() -> List[str]:
    """Articulos puramente definitorios a excluir del contexto (Fase B). Ej: Art.4."""
    return [str(a) for a in cargar_reglas().get("articulos_ruido", [])]


def detectar_hechos(query: str) -> Set[str]:
    """Detecta los hechos del caso presentes en la query (deterministico)."""
    qn = _norm(query)
    hechos: Set[str] = set()
    for nombre, cfg in cargar_reglas().get("hechos", {}).items():
        patrones = cfg.get("patrones", [])
        excluir = cfg.get("excluir", [])
        if any(_norm(p) in qn for p in patrones) and not any(_norm(e) in qn for e in excluir):
            hechos.add(nombre)
    return hechos


def articulos_garantizados_por_hechos(query: str) -> Set[str]:
    """Articulos que una regla APLICABLE (si_hechos ⊆ hechos del caso) avala en su
    afirmacion_correcta. Verificado contra la fuente, $0. Independiente de si hubo
    violacion/regeneracion: si la regla aplica, sus articulos quedan grounded para
    el guardrail (codifican el cruce multi-hop que la recuperacion lexica no trae,
    ej. Art.44 para 'menor conduce VEMEPE')."""
    hechos = detectar_hechos(query)
    arts: Set[str] = set()
    for regla in cargar_reglas().get("reglas", []):
        requeridos = set(regla.get("si_hechos", []))
        if requeridos and requeridos.issubset(hechos):
            for a in re.findall(r"art(?:[ií]culo)?\.?\s*(\d+)",
                                regla.get("afirmacion_correcta", ""), re.I):
                arts.add(a)
    return arts


def verificar_respuesta(query: str, respuesta: str) -> Dict:
    """
    Verifica la respuesta contra las reglas activadas por los hechos de la query.

    Retorna:
      {
        "ok": bool,                       # True si no hay violaciones
        "hechos": [..],                   # hechos detectados en la query
        "violaciones": [ {regla, tipo, detalle} ],
        "correcciones": [str, ..],        # afirmaciones correctas a inyectar en la regeneracion
      }
    """
    reglas_cfg = cargar_reglas()
    hechos = detectar_hechos(query)
    rn = _norm(respuesta)

    violaciones: List[Dict] = []
    correcciones: List[str] = []

    for regla in reglas_cfg.get("reglas", []):
        requeridos = set(regla.get("si_hechos", []))
        if not requeridos or not requeridos.issubset(hechos):
            continue  # esta regla no aplica a este caso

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
