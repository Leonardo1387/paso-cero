"""
telemetria_cobertura.py - Telemetria de cobertura determinista (Paso Cero)
==========================================================================
CAPA 4 del blindaje: convierte el "hueco residual" en DATO MEDIBLE, no en queja
de usuario.

POR QUE EXISTE
  El blindaje determinista (router.verificador_caso.detectar_hechos) solo cubre
  los escenarios para los que YA existe una regla en reglas_caso.json. Una query
  de PRODUCCION donde detectar_hechos() devuelve [] es un candidato a punto ciego:
  el sistema no reconocio ningun "hecho legal" accionable. Algunas de esas queries
  seran preguntas generales legitimas; otras seran violaciones reales sin regla.
  Este log las hace VISIBLES como backlog de revision -- la unica forma honesta de
  cazar el hueco que ninguna suite offline puede prever (la cola larga del fraseo
  real de usuarios).

QUE REGISTRA  (07-index/cobertura_log.jsonl, una linea JSON por query de prod)
  - timestamp, ciudad, query
  - n_hechos, hechos        : salida de detectar_hechos ($0, determinista)
  - cobertura_vacia         : True si n_hechos == 0  -> candidato a punto ciego
  - cache_hit, guardrail, confianza, costo_usd : señales de triage

  TRIAGE: la prioridad de revision es
      cobertura_vacia == True  Y  (guardrail == True  O  confianza == "baja")
  = el hueco mas probable y mas caro. Para extraer el backlog:
      grep '"cobertura_vacia": true' 07-index/cobertura_log.jsonl

GARANTIAS
  - NUNCA rompe el flujo: todo va envuelto en try/except y es 100% aditivo.
  - NO toca el cerebro: solo LEE la query y el objeto de respuesta ya generado.
  - $0: detectar_hechos es determinista, sin llamadas al LLM.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

_LOG_PATH = Path(__file__).parent / "07-index" / "cobertura_log.jsonl"


def _detectar(query: str):
    """Corre la capa determinista. Silencioso ante cualquier fallo de import/logica."""
    try:
        from router import verificador_caso
        return sorted(verificador_caso.detectar_hechos(query))
    except Exception:
        return []


def _campo(obj, nombre, default=None):
    """Lee un campo tanto de un dict como de un objeto Pydantic (ConsultaResponse)."""
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(nombre, default)
    return getattr(obj, nombre, default)


def registrar(query: str, respuesta_obj=None, ciudad: str = "") -> dict:
    """
    Escribe una linea JSON de cobertura al log. Devuelve el registro (util en tests).
    respuesta_obj: el ConsultaResponse (o dict) ya producido por el pipeline.
    Nunca lanza: ante error de I/O devuelve {} en silencio.
    """
    try:
        hechos = _detectar(query)
        registro = {
            "timestamp":       datetime.now(timezone.utc).isoformat(),
            "ciudad":          ciudad,
            "query":           query,
            "n_hechos":        len(hechos),
            "hechos":          hechos,
            "cobertura_vacia": len(hechos) == 0,
            "cache_hit":       bool(_campo(respuesta_obj, "cache_hit", False)),
            "guardrail":       bool(_campo(respuesta_obj, "guardrail", False)),
            "confianza":       _campo(respuesta_obj, "confianza", None),
            "costo_usd":       _campo(respuesta_obj, "costo_usd", None),
        }
        _LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with _LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")
        return registro
    except Exception:
        return {}  # la telemetria nunca debe romper el flujo principal


def resumen(path: Path = _LOG_PATH) -> dict:
    """
    Lee el log y devuelve metricas de cobertura ($0). Util para un dashboard o
    para revisar el backlog de puntos ciegos sin abrir el jsonl a mano.
    """
    total = vacias = vacias_criticas = 0
    huecos = []
    try:
        if not Path(path).exists():
            return {"total": 0, "cobertura_vacia": 0, "tasa_vacia": 0.0, "criticas": 0, "muestras": []}
        with open(path, encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    r = json.loads(ln)
                except Exception:
                    continue
                total += 1
                if r.get("cobertura_vacia"):
                    vacias += 1
                    critica = bool(r.get("guardrail")) or r.get("confianza") == "baja"
                    if critica:
                        vacias_criticas += 1
                    if len(huecos) < 20:
                        huecos.append({"query": r.get("query"), "critica": critica,
                                       "guardrail": r.get("guardrail"), "confianza": r.get("confianza")})
    except Exception:
        pass
    return {
        "total":           total,
        "cobertura_vacia": vacias,
        "tasa_vacia":      round(vacias / total, 4) if total else 0.0,
        "criticas":        vacias_criticas,
        "muestras":        huecos,
    }


if __name__ == "__main__":
    # Modo CLI: imprime el resumen del backlog de puntos ciegos.
    import sys
    r = resumen()
    print(json.dumps(r, ensure_ascii=False, indent=2))
    sys.exit(0)
