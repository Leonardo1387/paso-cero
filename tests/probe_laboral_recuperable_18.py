#!/usr/bin/env python3
"""$0 probe FASE 3: los 18 docs de la rama LABORAL son recuperables en top-12
con una query representativa por documento. Camino determinista (sin API).
Ampliacion del probe_laboral_append_recuperable.py (3 docs) al corpus completo."""
import os, sys, unicodedata
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.environ["ANTHROPIC_API_KEY"] = ""  # fuerza $0

def norm(s):
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()

import search  # noqa

# (query, doc_gold esperado en top-12) — 1 por cada uno de los 18 docs
CASOS = [
    ("derechos laborales constitucionales jornada maxima de ocho horas apartado A", "Constitucion_Art123"),
    ("proteccion de datos personales en posesion de los particulares tratamiento", "LFPDPPP"),
    ("prevenir y eliminar la discriminacion medidas de igualdad", "LFPED"),
    ("despido injustificado indemnizacion tres meses de salario", "LFT"),
    ("trabajadores al servicio del estado apartado B nombramiento base", "LFTSE"),
    ("fondo nacional de la vivienda para los trabajadores credito infonavit", "LIFNVT"),
    ("pension por jubilacion del issste seguro de retiro cesantia", "LISSSTE"),
    ("seguro social cotizacion semanas cesantia en edad avanzada y vejez", "LSS"),
    ("factores de riesgo psicosocial en el trabajo obligaciones del patron", "NOM_035_STPS_2018"),
    ("convenio sobre el trabajo forzoso u obligatorio supresion", "OIT_C029"),
    ("libertad sindical y proteccion del derecho de sindicacion", "OIT_C087"),
    ("derecho de sindicacion y de negociacion colectiva convenio", "OIT_C098"),
    ("igualdad de remuneracion mano de obra masculina y femenina trabajo igual valor", "OIT_C100"),
    ("abolicion del trabajo forzoso convenio", "OIT_C105"),
    ("discriminacion en materia de empleo y ocupacion convenio", "OIT_C111"),
    ("edad minima de admision al empleo convenio", "OIT_C138"),
    ("peores formas de trabajo infantil convenio prohibicion", "OIT_C182"),
    ("capitulo laboral del t-mec obligaciones declaracion de la OIT derechos en el trabajo", "TMEC_23ESPLaboral"),
]

def chunk_reg(item):
    return item["chunk"] if isinstance(item, dict) and "chunk" in item else item

print("=" * 82)
print("PROBE $0 FASE 3 — recuperabilidad de los 18 docs LABORAL (top-12)")
print("=" * 82)
ok = 0
misses = []
for q, gold in CASOS:
    chunks, _ = search.buscar_con_evaluacion(q, top_k=12, filtro_ciudad="LABORAL", api_key="")
    docs_top = [chunk_reg(it).get("documento", "") for it in chunks[:12]]
    pos = next((i + 1 for i, d in enumerate(docs_top) if norm(gold) == norm(d)), None)
    hit = pos is not None
    ok += hit
    if not hit:
        misses.append((gold, q, docs_top[:6]))
    print(f"  [{'HIT @#'+str(pos) if hit else 'MISS':9s}] gold={gold:22s} q={q[:42]!r}")
    if not hit:
        print(f"       top6: {docs_top[:6]}")
print("-" * 82)
print(f"  RECUPERABILIDAD: {ok}/{len(CASOS)}")
print("=" * 82)
