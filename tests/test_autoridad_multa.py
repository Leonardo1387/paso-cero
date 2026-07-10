"""
tests/test_autoridad_multa.py — FASE D (HANDOFF #59). $0, sin LLM.

Verifica el lookup determinista del Acuerdo 30/2026:
  - placa exacta (PRIMERO y SEGUNDO)
  - nombre no encontrado
  - nombre ambiguo (homónimos)
  - deteccion de intencion (gate)
  - adaptador drop-in recuperar_directo() -> (chunks, meta) con respuesta_directa

Correr:  venv/bin/python -m pytest tests/test_autoridad_multa.py -v
"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import pytest
from router import autoridad_multa as am


# --------------------------------------------------------------------------- #
# Datos disponibles
# --------------------------------------------------------------------------- #
def test_json_existe_y_conteos():
    d = am.cargar_acuerdo()
    assert d, "data/acuerdo_30_2026.json no existe o vacio — corre scripts/procesar_lista_multa.py"
    assert len(d["primero"]) == 717
    assert len(d["segundo"]) == 570
    assert am.existe() is True


# --------------------------------------------------------------------------- #
# normalizar_nombre
# --------------------------------------------------------------------------- #
def test_normalizar_nombre_quita_acentos():
    assert am.normalizar_nombre("GARCÍA") == "garcia"
    assert am.normalizar_nombre("  José   MISAEL ") == "jose misael"
    assert am.normalizar_nombre("MUÑOZ") == "munoz"


# --------------------------------------------------------------------------- #
# buscar_oficial — placa
# --------------------------------------------------------------------------- #
def test_placa_exacta_primero():
    r = am.buscar_oficial("1151407")
    assert r["encontrado"] is True
    assert r["lista"] == "PRIMERO"
    assert r["confidence"] == "HIGH"
    assert r["matches"][0]["nombre"] == "ABARCA CASTRO YANELI"


def test_placa_exacta_segundo_fotomulta():
    r = am.buscar_oficial("64559")  # AGUILAR GONZALEZ URIEL ALBERTO
    assert r["encontrado"] is True
    assert r["lista"] == "SEGUNDO"
    txt = am.generar_respuesta("puede multar?", r).lower()
    assert ("fotocívicas" in txt) or ("sistemas tecnológicos" in txt)
    assert "no para multar en la vía pública" in txt


def test_placa_inexistente():
    r = am.buscar_oficial("9999999")
    assert r["encontrado"] is False
    assert r["confidence"] == "NOT_FOUND"


# --------------------------------------------------------------------------- #
# buscar_oficial — nombre
# --------------------------------------------------------------------------- #
def test_nombre_no_existe():
    r = am.buscar_oficial("pedro ramirez martinez zzz")
    assert r["encontrado"] is False
    assert r["matches"] == []


def test_nombre_ambiguo():
    r = am.buscar_oficial("hernandez")  # 32 en PRIMERO
    assert r["encontrado"] is True
    assert r["ambiguo"] is True
    assert len(r["matches"]) > 1
    assert r["lista"] is None


def test_nombre_completo_unico():
    r = am.buscar_oficial("abarca castro yaneli")
    assert r["encontrado"] is True
    assert r["ambiguo"] is False
    assert r["lista"] == "PRIMERO"
    assert r["matches"][0]["placa"] == "1151407"


# --------------------------------------------------------------------------- #
# es_query_autoridad — gate
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("q", [
    "¿el oficial con placa 64559 puede multarme?",
    "¿está autorizado para multar Juan García?",
    "quién me puede multar en cdmx",
    "aparece en la lista del acuerdo 30/2026",
    "oficial con placa 1151407",
])
def test_gate_dispara(q):
    assert am.es_query_autoridad(q) is True


@pytest.mark.parametrize("q", [
    "¿cuánto es la multa por pasarme el alto?",
    "me multaron por estacionarme en lugar prohibido, cuánto pago",
    "qué dice el artículo 33 del reglamento",
    "puedo pagar mi multa con descuento",
])
def test_gate_no_dispara_en_consultas_normales(q):
    assert am.es_query_autoridad(q) is False


# --------------------------------------------------------------------------- #
# Adaptador drop-in
# --------------------------------------------------------------------------- #
def test_recuperar_directo_estructura():
    chunks, meta = am.recuperar_directo("el oficial con placa 1151407 puede multarme?", ciudad="CDMX")
    assert isinstance(chunks, list) and len(chunks) == 1
    assert meta["ciudad"] == "CDMX"
    assert meta["costo_usd"] == 0.0
    assert meta["bloqueado"] is False
    assert "respuesta_directa" in meta
    assert "ABARCA CASTRO YANELI" in meta["respuesta_directa"]
    assert "PRIMERO" in meta["respuesta_directa"]


def test_recuperar_directo_no_encontrado_es_impugnable():
    chunks, meta = am.recuperar_directo("la placa 9999999 puede multarme?", ciudad="CDMX")
    assert "impugnable" in meta["respuesta_directa"].lower()
    assert meta["resultado_lookup"]["encontrado"] is False


# --------------------------------------------------------------------------- #
# aplica — solo CDMX
# --------------------------------------------------------------------------- #
def test_aplica_solo_cdmx():
    assert am.aplica("CDMX") is True
    assert am.aplica("") is True          # default -> CDMX
    assert am.aplica(None) is True        # default -> CDMX
    assert am.aplica("GUADALAJARA") is False
    assert am.aplica("CARRETERAS-FEDERAL") is False


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
