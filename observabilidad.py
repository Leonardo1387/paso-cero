"""
observabilidad.py - Logging por-query de generacion (Paso Cero)
===============================================================
Registra una linea JSON por cada respuesta generada por el cerebro.
Archivo destino: 07-index/generacion_log.jsonl  (NO toca rag_audit_log.jsonl)

Campos registrados (todos ya disponibles en los dicts que devuelve search.py,
cero llamadas al LLM):
  - timestamp      : ISO-8601 UTC
  - query          : pregunta original del usuario
  - ciudad         : reglamento consultado
  - respuesta_len  : longitud de la respuesta en caracteres (no el texto completo)
  - input_tokens   : tokens de entrada al generador
  - output_tokens  : tokens de salida del generador
  - costo_usd      : costo estimado de la query
  - cache_hit      : True/False
  - guardrail_interceptado : True/False
  - guardrail_razon        : string o ""
  - correccion_determinista: True/False
  - bloqueado      : True/False (loop agentico sin evidencia)
  - suficiente     : True/False
  - iteraciones    : numero de intentos del loop
  - metodo_eval    : evaluador usado (ej. "haiku_batch")

Uso:
  from observabilidad import registrar_query
  registrar_query(query, respuesta, uso, meta_loop, ciudad)
"""

import json
from datetime import datetime, timezone
from pathlib import Path

_LOG_PATH = Path(__file__).parent / "07-index" / "generacion_log.jsonl"


def registrar_query(
    query: str,
    respuesta: str,
    uso: dict,
    meta_loop: dict,
    ciudad: str = "",
) -> None:
    """Escribe una linea JSON al log de generacion. Silencioso ante errores de I/O."""
    try:
        registro = {
            "timestamp":               datetime.now(timezone.utc).isoformat(),
            "ciudad":                  ciudad,
            "query":                   query,
            "respuesta_len":           len(respuesta),
            "input_tokens":            uso.get("input_tokens", 0),
            "output_tokens":           uso.get("output_tokens", 0),
            "costo_usd":               uso.get("costo_usd", 0.0),
            "cache_hit":               bool(uso.get("cache_hit", False)),
            "guardrail_interceptado":  bool(uso.get("guardrail_interceptado", False)),
            "guardrail_razon":         uso.get("guardrail_razon", ""),
            "correccion_determinista": bool(uso.get("correccion_determinista", False)),
            "bloqueado":               bool(meta_loop.get("bloqueado", False)),
            "suficiente":              bool(meta_loop.get("suficiente", True)),
            "iteraciones":             meta_loop.get("iteraciones", meta_loop.get("intento", 1)),
            "metodo_eval":             meta_loop.get("metodo_eval", ""),
        }
        _LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with _LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")
    except Exception:
        pass  # logging nunca debe romper el flujo principal
