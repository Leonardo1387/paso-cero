#!/usr/bin/env python
"""BLOQUE 2 — disecciona la PROP3 domain-cross-check ($0). Es la capa que
realmente bloquea Q1/Q4 (heuristica_local_dominio), NO el anti-excepcion."""
import os, sys
os.environ["TQDM_DISABLE"]="1"; os.environ["HF_HUB_DISABLE_PROGRESS_BARS"]="1"
ROOT="/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT); os.chdir(ROOT)
import search as s

_ARTS_SANCION_GENERICOS = {"60","61","62","64","65","66","67"}

casos = {
 "Q1 perrito (cita 38)": ("Iba manejando con mi perrito entre las piernas y me detuvo transito. Que sancion me corresponde?", {"38"}),
 "Q4 celular monopatin (cita 38)": ("Mi hijo de 14 usaba el celular manejando su monopatin electrico no motorizado. Que sancion aplica?", {"38"}),
 "Q7 zona escolar fotomulta (cita 9)": ("Iba a 35 km/h en zona escolar de 20, fotomulta me capto rebasando mas del 40%. Que sancion y puntos?", {"9"}),
}
for nombre,(q,arts_resp) in casos.items():
    cats = s._detectar_categoria_infraccion(q)
    esperados=set()
    for c in cats:
        esperados.update(s._CATEGORIA_ARTICULOS.get(c, []))
    de_query = set(s._extraer_articulos_de_query_original(q))
    esperados |= de_query
    dominio = esperados - _ARTS_SANCION_GENERICOS
    arts_infr_resp = arts_resp - _ARTS_SANCION_GENERICOS
    fuera = arts_infr_resp - esperados
    sospecha = bool(dominio and arts_infr_resp and fuera)
    print("="*78)
    print(nombre)
    print(f"  categorias detectadas = {sorted(cats)}")
    print(f"  arts esperados (dominio) = {sorted(dominio)}")
    print(f"  arts citados en respuesta = {sorted(arts_resp)}")
    print(f"  FUERA de dominio = {sorted(fuera)}  -> SOSPECHA={sospecha}")
print("\nSi SOSPECHA=True y la cita es CORRECTA => falso positivo que escala a Haiku")
print("(en prod gasta $) o bloquea (sin api). Q7 paso porque su cita cayo en dominio.")
