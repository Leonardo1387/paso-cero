#!/usr/bin/env python3
"""
PROBE $0 — Contaminacion cruzada del verificador de grounding (multi-ciudad).
Ref: HANDOFF_MULTICIUDAD_PLAN.md, RIESGO #1 + Paso 2.

HISTORIA
  Version original (pre-refactor): demostraba el BUG. El cache global de modulo
  (_MAPA_CACHE) se quedaba pegado al 1er mapa cargado; en Ciudad B seguia validando
  contra Ciudad A. Salia con codigo 2 = BUG CONFIRMADO.

  Version actual (post-refactor ciudad por-request): verifica que el FIX funciona.
  Ahora `verificar_grounding(query, respuesta, ciudad=...)` valida SIEMPRE contra el
  mapa de ESA ciudad, porque el estado es un registro POR CIUDAD (_MAPA_POR_CIUDAD)
  y la ruta se resuelve via router.ciudades.paths_ciudad(ciudad). Este probe
  monkeypatchea el resolver para dos ciudades sinteticas y exige CERO contaminacion,
  INCLUSO intercalando consultas A/B/A/B (lo que un mundo concurrente haria).

  Codigos de salida:  0 = SIN contaminacion (VERDE, fix correcto)
                      2 = contaminacion detectada (REGRESION)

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


def main():
    tmp = Path(tempfile.mkdtemp(prefix="probe_multiciudad_"))
    pa = tmp / "mapa_A.json"; pa.write_text(json.dumps(CIUDAD_A), encoding="utf-8")
    pb = tmp / "mapa_B.json"; pb.write_text(json.dumps(CIUDAD_B), encoding="utf-8")

    # --- Monkeypatch del resolver de ciudades: A -> mapa_A, B -> mapa_B ---
    _RUTAS = {"CIUDAD_A": pa, "CIUDAD_B": pb}

    def _fake_normalizar(ciudad):
        return (ciudad or "").strip().upper()

    def _fake_paths(ciudad):
        ck = _fake_normalizar(ciudad)
        return {"ciudad": ck, "mapa": _RUTAS.get(ck, pa)}

    vg._ciudades.normalizar = _fake_normalizar
    vg._ciudades.paths_ciudad = _fake_paths
    # Estado fresco (como un arranque limpio del proceso).
    vg._MAPA_POR_CIUDAD = {}

    print("=" * 78)
    print("PROBE $0 — Multi-ciudad: el verificador valida contra la ciudad CORRECTA")
    print("=" * 78)
    print("Modelo: requests intercaladas A, B, A, B (mundo concurrente). Cada cita se")
    print("evalua contra el reglamento de SU ciudad. Cero estado 'ciudad activa'.\n")

    # ----- Consulta en Ciudad A: el Art.500 SI existe en A -----
    r_a1 = vg.verificar_grounding("multa", "Procede conforme al Art. 500, Frac. I.", ciudad="CIUDAD_A")
    art500_ok_en_A = r_a1["ok"]
    print(f"[A] cita 'Art.500' -> ok={r_a1['ok']}  (esperado True)")

    # ----- Consulta en Ciudad B (sin reiniciar proceso) -----
    r_b_valida = vg.verificar_grounding("multa", "Procede conforme al Art. 999, Frac. I.", ciudad="CIUDAD_B")
    art999_visto = r_b_valida["ok"]
    r_b_fuga = vg.verificar_grounding("multa", "Procede conforme al Art. 500, Frac. I.", ciudad="CIUDAD_B")
    art500_aceptado_en_B = r_b_fuga["ok"]
    print(f"[B] cita 'Art.999' (valida en B) -> ok={art999_visto}  (esperado True)")
    print(f"[B] cita 'Art.500' (NO existe en B) -> ok={art500_aceptado_en_B}  (esperado False)")

    # ----- Volver a A: debe seguir viendo SU mapa, no quedar pegado al de B -----
    r_a2 = vg.verificar_grounding("multa", "Procede conforme al Art. 999, Frac. I.", ciudad="CIUDAD_A")
    art999_aceptado_en_A = r_a2["ok"]
    print(f"[A] cita 'Art.999' (NO existe en A) -> ok={art999_aceptado_en_A}  (esperado False)")

    # ----- Veredicto -----
    print("\n" + "-" * 78)
    sin_contaminacion = (
        art500_ok_en_A is True and
        art999_visto is True and
        art500_aceptado_en_B is False and
        art999_aceptado_en_A is False
    )
    if sin_contaminacion:
        print("RESULTADO: SIN CONTAMINACION  [FIX CORRECTO]")
        print("  * Cada ciudad valida contra su propio mapa, incluso intercalando A/B/A.")
        print("  * Sin estado 'ciudad activa': seguro para requests concurrentes.")
        codigo = 0
    else:
        print("RESULTADO: CONTAMINACION DETECTADA  [REGRESION]")
        print(f"  art500_ok_en_A={art500_ok_en_A} art999_en_B={art999_visto} "
              f"art500_en_B={art500_aceptado_en_B} art999_en_A={art999_aceptado_en_A}")
        codigo = 2
    print("-" * 78)
    sys.exit(codigo)


if __name__ == "__main__":
    main()
