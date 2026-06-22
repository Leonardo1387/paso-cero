"""
costos_meter.py — Medidor REAL de costo LLM por llamada (Paso Cero)
===================================================================
Cierra el hueco de tokenomics.py: ese script SOLO ve el costo de Sonnet
(que el cerebro loguea en costo_usd) y OMITE por completo Haiku (router,
step-back, reranker, evaluador, self-check, correcciones). Este modulo
intercepta TODAS las llamadas a la API de Anthropic — sin importar desde
que call-site del repo salgan — y anota modelo + tokens + costo real en un
JSONL diario. Asi la auditoria de unit economics tiene Sonnet Y Haiku de
verdad (no estimados).

COMO  (monkeypatch a nivel de CLASE, una sola vez)
  Parchea anthropic.resources.messages.Messages.create. Como search.py y
  router/retriever_router.py crean su cliente con anthropic.Anthropic(...),
  TODOS comparten la misma clase Messages -> un solo patch los cubre a todos,
  presentes y futuros, sin tocar el cerebro ni el router.

GARANTIA ANTI-ROTURA (critico: la app la usan testers en vivo)
  El wrapper LLAMA PRIMERO a la funcion original y guarda su retorno. Si esa
  llamada falla, lanza EXACTAMENTE el mismo error que lanzaria sin el medidor
  (cero superficie nueva de fallo en el camino real). El registro del costo va
  DESPUES, en su propio try/except: si algo del medidor falla, se ignora en
  silencio y la respuesta del LLM se devuelve intacta. Imposible que rompa una
  consulta.

COSTO: $0. Solo escribe un JSONL local; no hace llamadas de red propias.

INTERRUPTOR: env METER_LLM = "on" (default) | "off".
REVERTIR: quitar la linea `import costos_meter; costos_meter.activar()` de
  api.py (o poner METER_LLM=off en el .env). Nada mas depende de este modulo.

SALIDA: data/logs_consultas/llm_meter_AAAA-MM-DD.jsonl  (1 linea por llamada)
  {ts, model, input_tokens, output_tokens, cache_read_tokens,
   cache_creation_tokens, costo_usd}
  Lo lee scripts/auditoria_costos.py para el desglose Sonnet/Haiku/Whisper/TTS.
"""

import json
import os
import threading
from datetime import datetime
from pathlib import Path

_BASE = Path(__file__).parent
_LOG_DIR = _BASE / "data" / "logs_consultas"

# Precios por 1,000,000 de tokens (input, output). Mismos que usa el repo
# (search.py: sonnet 3/15; scripts/costo_requests.py: haiku 1/5, opus 15/75).
# Se resuelve por PREFIJO del nombre de modelo para tolerar sufijos de fecha
# (p.ej. "claude-haiku-4-5-20251001").
_PRECIOS = (
    ("claude-haiku",  (1.00,  5.00)),
    ("claude-sonnet", (3.00, 15.00)),
    ("claude-opus",   (15.00, 75.00)),
)
# Multiplicadores de prompt-caching de Anthropic (estandar):
#   lectura de cache = 0.10x del precio input ; escritura de cache = 1.25x.
_CACHE_READ_MULT = 0.10
_CACHE_WRITE_MULT = 1.25

_LOCK = threading.Lock()
_ACTIVADO = False  # guard de idempotencia (no re-parchear)


def _activo() -> bool:
    return os.environ.get("METER_LLM", "on").strip().lower() != "off"


def _precio_de(model: str):
    """(precio_in, precio_out) por 1e6 tokens segun el prefijo del modelo.
    Default a tarifa Sonnet si el modelo es desconocido (conservador)."""
    m = (model or "").lower()
    for pref, par in _PRECIOS:
        if m.startswith(pref):
            return par
    return (3.00, 15.00)


def _costo(model: str, inp: int, out: int, cache_read: int, cache_write: int) -> float:
    pin, pout = _precio_de(model)
    # input "fresco" = input_tokens reportado (Anthropic ya NO incluye en
    # input_tokens los leidos de cache; los expone aparte). Sumamos cada parte
    # con su multiplicador para no subestimar.
    usd = (
        inp * pin
        + out * pout
        + cache_read * pin * _CACHE_READ_MULT
        + cache_write * pin * _CACHE_WRITE_MULT
    ) / 1_000_000
    return round(usd, 6)


def _registrar(model: str, usage) -> None:
    """Anota una llamada en el JSONL diario. Tolera usage None o sin campos."""
    inp = int(getattr(usage, "input_tokens", 0) or 0)
    out = int(getattr(usage, "output_tokens", 0) or 0)
    cache_read = int(getattr(usage, "cache_read_input_tokens", 0) or 0)
    cache_write = int(getattr(usage, "cache_creation_input_tokens", 0) or 0)
    registro = {
        "ts":                     datetime.now().isoformat(timespec="seconds"),
        "model":                  model or "?",
        "input_tokens":           inp,
        "output_tokens":          out,
        "cache_read_tokens":      cache_read,
        "cache_creation_tokens":  cache_write,
        "costo_usd":              _costo(model, inp, out, cache_read, cache_write),
    }
    _LOG_DIR.mkdir(parents=True, exist_ok=True)
    ruta = _LOG_DIR / f"llm_meter_{datetime.now():%Y-%m-%d}.jsonl"
    with _LOCK:
        with ruta.open("a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")


def activar() -> bool:
    """Parchea Messages.create una sola vez. Devuelve True si quedo activo.
    Idempotente: llamarlo varias veces NO re-parchea ni duplica el registro."""
    global _ACTIVADO
    if _ACTIVADO or not _activo():
        return _ACTIVADO
    try:
        from anthropic.resources.messages import Messages
    except Exception as e:  # SDK no disponible: no rompemos nada
        print(f"[costos_meter] anthropic no importable ({e}); medidor inactivo")
        return False

    _orig_create = Messages.create

    def _create_medido(self, *args, **kwargs):
        # 1) Camino REAL primero: si esto falla, es el MISMO error de siempre.
        resp = _orig_create(self, *args, **kwargs)
        # 2) Registro aislado: jamas afecta la respuesta devuelta.
        try:
            model = kwargs.get("model")
            if model is None and args:
                model = args[0]
            _registrar(model, getattr(resp, "usage", None))
        except Exception:
            pass
        return resp

    _create_medido.__wrapped__ = _orig_create  # rastro para revertir/depurar
    Messages.create = _create_medido
    _ACTIVADO = True
    print(f"[costos_meter] activo -> {_LOG_DIR}/llm_meter_*.jsonl (METER_LLM=on)")
    return True


if __name__ == "__main__":
    # Autoprueba $0: NO llama a la API. Verifica el patch y el calculo con un
    # objeto usage falso (fake) inyectado a la funcion original monkeypatcheada.
    import types

    class _FakeUsage:
        input_tokens = 1000
        output_tokens = 500
        cache_read_input_tokens = 0
        cache_creation_input_tokens = 0

    class _FakeResp:
        usage = _FakeUsage()

    from anthropic.resources.messages import Messages
    # Sustituir la original por una que NO llama a la red, solo devuelve fake.
    Messages.create = lambda self, *a, **k: _FakeResp()
    activar()  # envuelve la fake
    fake_self = types.SimpleNamespace()
    # Sonnet: 1000 in *3 + 500 out *15 = 3000 + 7500 = 10500 / 1e6 = $0.0105
    Messages.create(fake_self, model="claude-sonnet-4-6", max_tokens=10, messages=[])
    # Haiku: 1000*1 + 500*5 = 1000 + 2500 = 3500 / 1e6 = $0.0035
    Messages.create(fake_self, model="claude-haiku-4-5", max_tokens=10, messages=[])
    ruta = _LOG_DIR / f"llm_meter_{datetime.now():%Y-%m-%d}.jsonl"
    print("Escrito en:", ruta)
    print("Calculo esperado: Sonnet=$0.010500  Haiku=$0.003500")
    print("Ultimas 2 lineas del meter:")
    lineas = ruta.read_text(encoding="utf-8").strip().splitlines()[-2:]
    for ln in lineas:
        print("  ", ln)
