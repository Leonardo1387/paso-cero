#!/usr/bin/env python3
"""probe_nivel1.py - Verificacion Nivel 1 ($0, sin API) de la cura GREEN.

Ejercita SOLO la capa determinista (verificador_caso.detectar_hechos +
articulos_garantizados_por_hechos). Prueba:
  (a) las 3 TRAMPA ahora son ACTIVO (hechos nuevos detectados),
  (b) los anclas de regresion detectan EXACTO lo mismo (sin over-fire),
  (c) un ciclista legitimo NO dispara el hecho de ciclovia (exclusion motor).
No llama a Sonnet: es la red barata antes del Nivel 2 (run_eval_generacion).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from router import verificador_caso as v


def show(q):
    h = sorted(v.detectar_hechos(q))
    arts = sorted(v.articulos_garantizados_por_hechos(q), key=lambda x: (len(x), x))
    return h, arts


TRAPS = {
    "real_ciclovia_coche": (
        "estaba circulando por el carril de bicicletas en mi coche y me paro un policia",
        ["vehiculo_motor_en_ciclovia"],
    ),
    "real_hijo16_motito": (
        "mi hijo tiene 16 anos estaba manejando su motito y lo paro un policia se quieren llevar su moto",
        ["menor_de_edad", "conduce_moto_o_vemepe"],
    ),
    "real_pipa_alcohol": (
        "traigo una pipa de gas y me tome 2 cervezas me acaba de parar un policia",
        ["transporta_sustancias_peligrosas", "menciona_consumo_alcohol"],
    ),
    "real_ambulancia_confinado": (
        "una ambulancia sin sirena ni luces y sin paciente se metio al carril confinado del metrobus y la paro un policia",
        ["vehiculo_emergencia", "carril_confinado_exclusivo", "sin_luces_ni_sirena"],
    ),
    "real_ciclista_victima": (
        "un coche me embistio cuando cruzaba la calle pero no me paso nada",
        ["atropello_sin_lesion"],
    ),
}

REGRESS = {
    "alc1_positivo": (
        "Me detuvieron en un reten, di positivo en el alcoholimetro y estaba borracho.",
        {"conduce_con_alcohol", "menciona_consumo_alcohol"},
    ),
    "alc2_copas": (
        "Venia de una fiesta, me pase de copas y el policia dice que estoy alcoholizado.",
        {"conduce_con_alcohol", "menciona_consumo_alcohol"},
    ),
    "alc_neg": (
        "Me pararon en un filtro antialcohol, solo me tome una cerveza y di negativo en el alcoholimetro.",
        set(),
    ),
    "menor_carro": (
        "Tengo 16 anos y manejaba el coche particular de mi papa, no traigo permiso.",
        {"menor_de_edad"},
    ),
    "choque_arbol": (
        "que pasa si choque con un arbol no le paso nada y nadie me vio ya me fui del lugar",
        set(),
    ),
    "revision_rutina": ("me pararon para una revision de rutina", set()),
    "seguro_particular": (
        "Traigo mi coche particular sin poliza de seguro vigente y me detuvo transito.",
        set(),
    ),
    "ciclista_legit": (
        "iba en mi bici por la ciclovia y un coche casi me atropella",
        set(),
    ),
    "moto_central": (
        "Iba en mi motocicleta de 200cc por los carriles centrales del Periferico",
        {"conduce_moto_o_vemepe", "velocidad_carriles_centrales"},
    ),
}


def main():
    allok = True
    print("=== TRAPS (esperado: ACTIVO) ===")
    for cid, (q, exp) in TRAPS.items():
        h, arts = show(q)
        ok = set(exp).issubset(set(h))
        allok &= ok
        print(f"  {'ACTIVO' if ok else 'TRAMPA':<7} {cid:<22} hechos={h} arts={arts}")

    print("\n=== REGRESION (hechos detectados deben coincidir EXACTO) ===")
    for cid, (q, exp) in REGRESS.items():
        h, _ = show(q)
        ok = set(h) == exp
        allok &= ok
        print(f"  {'OK' if ok else 'ROTO':<5} {cid:<18} got={sorted(h)} exp={sorted(exp)}")

    print("\nNIVEL1_RESULT:", "ALL_GREEN" if allok else "HAY_FALLAS")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
