#!/usr/bin/env python3
"""
PROBE $0 — Contaminacion cruzada del verificador de grounding (multi-ciudad).
Ref: HANDOFF_LIMPIEZA_Y_MULTICIUDAD.md, RIESGO #1 (lineas 134-143, 169-171).

NO toca core. Solo IMPORTA verificador_grounding y manipula su _MAPA_PATH para
simular dos ciudades, demostrando que el cache de modulo (_MAPA_CACHE) se queda
pegado al PRIMER mapa cargado e ignora el cambio de ciudad.

Costo: $0 (sin red, sin LLM, sin API key). Determinista.
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from router import verificador_grounding as vg  # noqa: E402

# --- Dos "ciudades" sinteticas. Cada una tiene UN articulo que la otra NO tiene. ---
CIUDAD_A = {
    "articulos_existentes": ["500"],          # Ciudad A: existe el Art.500
    "articulos_derogados": [],
    "fracciones_por_articulo": {"500": ["I"]},
    "fracciones_derogadas": {},
    "remision_enumeracion": {},
    "remision_excepciones_art68": [],
}
CIUDAD_B = {
    "articulos_existentes": ["999"],          # Ciudad B: existe el Art.999 (NO el 500)
    "articulos_derogados": [],
    "fracciones_por_articulo": {"999": ["I"]},
    "fracciones_derogadas": {},
    "remision_enumeracion": {},
    "remision_excepciones_art68": [],
}

def _resetear_cache():
    """Estado limpio de modulo (como un arranque fresco del proceso)."""
    vg._MAPA_CACHE = None

def main():
    tmp = Path(tempfile.mkdtemp(prefix="probe_multiciudad_"))
    pa = tmp / "mapa_A.json"; pa.write_text(json.dumps(CIUDAD_A), encoding="utf-8")
    pb = tmp / "mapa_B.json"; pb.write_text(json.dumps(CIUDAD_B), encoding="utf-8")

    print("=" * 78)
    print("PROBE $0 — Contaminacion cruzada multi-ciudad del verificador de grounding")
    print("=" * 78)
    print("Modelo mental del bug: el usuario ELIGE Ciudad A (1a consulta), luego ELIGE")
    print("Ciudad B. El verificador deberia validar contra el reglamento de B, pero el")
    print("cache global de modulo se queda pegado al mapa de A.\n")

    # ----- Arranque fresco: el usuario elige CIUDAD A -----
    _resetear_cache()
    vg._MAPA_PATH = pa                      # la app 'abre' el indice de Ciudad A
    vg.cargar_mapa(forzar=True)             # 1a carga (como la 1a consulta del proceso)
    r_a = vg.verificar_grounding("multa en Ciudad A", "Procede conforme al Art. 500, Frac. I.")
    art500_ok_en_A = r_a["ok"]
    print(f"[Ciudad A activa] cita 'Art.500' -> ok={r_a['ok']}  "
          f"(esperado True: el 500 existe en A)")

    # ----- El usuario CAMBIA a CIUDAD B (sin reiniciar el proceso) -----
    vg._MAPA_PATH = pb                      # la app 'abre' el indice de Ciudad B
    vg.cargar_mapa()                        # <-- SIN forzar: como lo llama verificar_grounding()
    mapa_visible = set(vg._MAPA_CACHE.get("articulos_existentes", []))

    # Caso 1: una cita VALIDA de Ciudad B (Art.999). Deberia pasar; el bug la rechaza.
    r_b_valida = vg.verificar_grounding("multa en Ciudad B", "Procede conforme al Art. 999, Frac. I.")
    art999_visto = r_b_valida["ok"]

    # Caso 2: una cita de Ciudad A (Art.500) que NO existe en B. Deberia rechazarse;
    # el bug la sigue aceptando porque ve el mapa de A.
    r_b_fuga = vg.verificar_grounding("multa en Ciudad B", "Procede conforme al Art. 500, Frac. I.")
    art500_aceptado_en_B = r_b_fuga["ok"]

    print(f"[Ciudad B activa] _MAPA_PATH apunta a: {vg._MAPA_PATH.name}")
    print(f"[Ciudad B activa] articulos que el verificador CREE vigentes: {sorted(mapa_visible)}")
    print(f"[Ciudad B activa] cita 'Art.999' (valida en B) -> ok={art999_visto}  "
          f"(deberia ser True)")
    print(f"[Ciudad B activa] cita 'Art.500' (NO existe en B) -> ok={art500_aceptado_en_B}  "
          f"(deberia ser False)")

    # ----- Veredicto -----
    print("\n" + "-" * 78)
    contaminado = (mapa_visible == {"500"})         # ve el mapa de A estando en B
    falso_inexistente = (art999_visto is False)     # rechaza cita valida de B
    fuga_de_A = (art500_aceptado_en_B is True)      # acepta cita invalida (de A) en B

    if contaminado and falso_inexistente and fuga_de_A:
        print("RESULTADO: BUG CONFIRMADO  [CONTAMINACION CRUZADA]")
        print("  * Estando en Ciudad B, el verificador sigue viendo el mapa de Ciudad A.")
        print("  * Falso 'articulo inexistente' para el Art.999 (que SI existe en B).")
        print("  * Fuga: acepta el Art.500 (de A) como valido en B.")
        print("  -> Evidencia objetiva del RIESGO #1 del handoff. Se requiere refactor")
        print("     a cache POR CIUDAD (cargar_mapa(ciudad)). NO tocar core sin aprobacion.")
        codigo = 2  # 2 = bug confirmado
    else:
        print("RESULTADO: NO se reprodujo la contaminacion (revisar el probe).")
        codigo = 0
    print("-" * 78)
    sys.exit(codigo)

if __name__ == "__main__":
    main()
