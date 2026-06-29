"""
test_cobro_guardrail.py — FASE B / BUG B-1 (handoff #22)
========================================================
Verifica la regla de negocio: "si va a guardrail, NO cobra consulta".

Definicion B.a (confirmada por el usuario):
  - cache_hit       -> NO cobra  (ya era asi, se reconfirma)
  - guardrail veto  -> NO cobra  (FIX B-1: guardrail_interceptado=True)
  - respuesta valida -> SI cobra (correccion exitosa del cerebro incluida)

COSTO: $0. No hay red, no se carga el modelo, no se llama a Anthropic/OpenAI/
Supabase. Todo lo pesado esta mockeado a nivel del modulo api.

Correr:
  ./venv/bin/python tests/test_cobro_guardrail.py
o bajo pytest:
  ./venv/bin/python -m pytest tests/test_cobro_guardrail.py -q
"""

import os
import sys
import types
import asyncio
from pathlib import Path

# La app vive un nivel arriba de tests/
_BASE = Path(__file__).resolve().parent.parent
if str(_BASE) not in sys.path:
    sys.path.insert(0, str(_BASE))

import api  # noqa: E402  (import ligero: el modelo se carga lazy en startup, no aqui)


# ---------------------------------------------------------------------------
# Doble de prueba: un espia de cobro reutilizable
# ---------------------------------------------------------------------------
class _Spy:
    """Registra cuantas veces se llamo a descontar_query y _verificar_cuota."""
    def __init__(self):
        self.descontar_calls = 0
        self.verificar_calls = 0


def _instalar_dobles(monkey, spy, *, cache_hit, guardrail):
    """
    Parchea api para un escenario dado. Devuelve la lista de 'restauradores'
    si monkey es None (modo standalone); si monkey es un MonkeyPatch de pytest
    usa setattr directamente.
    """
    usuario_fake = api.auth.Usuario(
        id="u-test", email="t@test.local", plan="pro",
        queries_usadas=0, queries_limite=9999,
    )
    resp_fake = api.ConsultaResponse(
        respuesta="respuesta de prueba",
        cache_hit=cache_hit,
        guardrail=guardrail,
    )

    def fake_autorizar(_auth):
        return usuario_fake

    def fake_procesar(query, ciudad, via="texto"):
        return resp_fake

    def fake_registrar(*a, **k):
        return None

    def spy_verificar(usuario):
        spy.verificar_calls += 1
        # no lanza: el usuario_fake tiene cuota de sobra

    def spy_descontar(user_id):
        spy.descontar_calls += 1
        return True

    patches = {
        "_ANTHROPIC_KEY": "test-key-no-vacia",
        "_autorizar_identidad": fake_autorizar,
        "_procesar_query": fake_procesar,
        "_verificar_cuota": spy_verificar,
    }
    originales = {}
    for name, val in patches.items():
        originales[name] = getattr(api, name)
        setattr(api, name, val)
    # telemetria y auth.descontar_query son submodulos
    originales["telemetria_cobertura.registrar"] = api.telemetria_cobertura.registrar
    api.telemetria_cobertura.registrar = fake_registrar
    originales["auth.descontar_query"] = api.auth.descontar_query
    api.auth.descontar_query = spy_descontar

    def restaurar():
        for name in patches:
            setattr(api, name, originales[name])
        api.telemetria_cobertura.registrar = originales["telemetria_cobertura.registrar"]
        api.auth.descontar_query = originales["auth.descontar_query"]

    return restaurar


# ---------------------------------------------------------------------------
# Escenarios /consulta (ruta texto sincrona)
# ---------------------------------------------------------------------------
def _run_consulta(cache_hit, guardrail):
    spy = _Spy()
    restaurar = _instalar_dobles(None, spy, cache_hit=cache_hit, guardrail=guardrail)
    try:
        req = api.ConsultaRequest(query="hola que pasa si me multan", ciudad="cdmx")
        api.consulta(req, authorization="Bearer fake")
        return spy
    finally:
        restaurar()


def test_consulta_respuesta_valida_SI_cobra():
    spy = _run_consulta(cache_hit=False, guardrail=False)
    assert spy.descontar_calls == 1, "respuesta valida debe cobrar exactamente 1"
    assert spy.verificar_calls == 1, "respuesta valida debe verificar cuota"


def test_consulta_guardrail_NO_cobra():
    spy = _run_consulta(cache_hit=False, guardrail=True)
    assert spy.descontar_calls == 0, "guardrail (veto) NO debe cobrar"
    assert spy.verificar_calls == 0, "guardrail (veto) NO debe verificar cuota"


def test_consulta_cache_hit_NO_cobra():
    spy = _run_consulta(cache_hit=True, guardrail=False)
    assert spy.descontar_calls == 0, "cache hit NO debe cobrar"
    assert spy.verificar_calls == 0, "cache hit NO debe verificar cuota"


# ---------------------------------------------------------------------------
# Escenarios /consulta/voz (ruta voz async; se mockea el STT de OpenAI)
# ---------------------------------------------------------------------------
class _FakeAudio:
    filename = "x.wav"

    async def read(self):
        return b"\x00\x00fake-audio-bytes"


def _instalar_stt_fake():
    """Inyecta un modulo 'openai' falso para que el STT no toque la red."""
    fake = types.ModuleType("openai")

    class _Tr:
        text = "que pasa si me multan"

    class _Audio:
        class transcriptions:
            @staticmethod
            def create(model, file, language):
                return _Tr()

    class _Client:
        def __init__(self, api_key=None):
            self.audio = _Audio()

    fake.OpenAI = _Client
    original = sys.modules.get("openai")
    sys.modules["openai"] = fake

    def restaurar():
        if original is not None:
            sys.modules["openai"] = original
        else:
            sys.modules.pop("openai", None)

    return restaurar


def _run_voz(cache_hit, guardrail):
    spy = _Spy()
    restaurar = _instalar_dobles(None, spy, cache_hit=cache_hit, guardrail=guardrail)
    restaurar_stt = _instalar_stt_fake()
    # _OPENAI_KEY debe existir para construir el cliente fake
    _ok_orig = api._OPENAI_KEY
    api._OPENAI_KEY = "test-openai"
    try:
        asyncio.run(api.consulta_voz(audio=_FakeAudio(), ciudad="cdmx",
                                     authorization="Bearer fake"))
        return spy
    finally:
        api._OPENAI_KEY = _ok_orig
        restaurar_stt()
        restaurar()


def test_voz_respuesta_valida_SI_cobra():
    spy = _run_voz(cache_hit=False, guardrail=False)
    assert spy.descontar_calls == 1, "voz: respuesta valida debe cobrar 1"
    assert spy.verificar_calls == 1


def test_voz_guardrail_NO_cobra():
    spy = _run_voz(cache_hit=False, guardrail=True)
    assert spy.descontar_calls == 0, "voz: guardrail (veto) NO debe cobrar"
    assert spy.verificar_calls == 0


def test_voz_cache_hit_NO_cobra():
    spy = _run_voz(cache_hit=True, guardrail=False)
    assert spy.descontar_calls == 0, "voz: cache hit NO debe cobrar"
    assert spy.verificar_calls == 0


# ---------------------------------------------------------------------------
# /consulta/stream: la regla NO aplica (Opcion 1). Se documenta el estado real:
# el stream cobra SIEMPRE y el guardrail esta hardcodeado False. Este test es
# un "contrato congelado": si alguien integra el cerebro al stream (Opcion 2 /
# H2) DEBE actualizar este test conscientemente.
# ---------------------------------------------------------------------------
def test_stream_cobra_siempre_es_estado_conocido_no_un_bug():
    src = (_BASE / "api.py").read_text(encoding="utf-8")
    # El descuento del stream existe y NO esta condicionado a guardrail.
    assert "auth.descontar_query(usuario.id)" in src
    # Las dos rutas con cerebro SI estan condicionadas a guardrail (FIX B-1).
    cond = "if not respuesta_obj.cache_hit and not respuesta_obj.guardrail:"
    assert src.count(cond) == 2, (
        "Deben existir exactamente 2 cobros condicionados al guardrail "
        "(/consulta y /consulta/voz). Si cambio, revisar FASE B."
    )


# ---------------------------------------------------------------------------
# Runner standalone ($0, sin pytest)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    tests = [
        test_consulta_respuesta_valida_SI_cobra,
        test_consulta_guardrail_NO_cobra,
        test_consulta_cache_hit_NO_cobra,
        test_voz_respuesta_valida_SI_cobra,
        test_voz_guardrail_NO_cobra,
        test_voz_cache_hit_NO_cobra,
        test_stream_cobra_siempre_es_estado_conocido_no_un_bug,
    ]
    fallidos = 0
    for t in tests:
        try:
            t()
            print(f"  PASS  {t.__name__}")
        except AssertionError as e:
            fallidos += 1
            print(f"  FAIL  {t.__name__}: {e}")
        except Exception as e:
            fallidos += 1
            print(f"  ERROR {t.__name__}: {type(e).__name__}: {e}")
    total = len(tests)
    print(f"\n{total - fallidos}/{total} verde")
    sys.exit(1 if fallidos else 0)
