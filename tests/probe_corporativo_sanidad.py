#!/usr/bin/env python3
"""$0 probes de sanidad FAISS CORPORATIVO (FASE 3 skill paso-cero-rama-nueva):
1. Integridad: ntotal == len(metadata)
2. Recuperabilidad: cada uno de los 12 docs aparece en top-12 de su query típica
3. Determinismo: 0 flaky (misma query 3 veces -> mismo top-5)
Camino determinista, sin API.
"""
import os, sys, unicodedata, json
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.environ["ANTHROPIC_API_KEY"] = ""  # fuerza $0

def norm(s):
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()

import faiss

# ---------- 1. INTEGRIDAD ----------
idx = faiss.read_index(f"{ROOT}/07-index/CORPORATIVO/faiss_index.bin")
with open(f"{ROOT}/07-index/CORPORATIVO/metadata.json") as f:
    meta = json.load(f)
ok_integridad = idx.ntotal == len(meta)
print(f"[1] INTEGRIDAD: ntotal={idx.ntotal} metadata={len(meta)} -> {'OK' if ok_integridad else 'FALLO'}")

# ---------- 2. RECUPERABILIDAD ----------
import search

CASOS = [
    ("constitucion de una sociedad anonima capital variable requisitos", "Ley_General_de_Sociedades_Mercantiles"),
    ("administrador unico responsabilidad socios sociedad mercantil", "Ley_General_de_Sociedades_Mercantiles"),
    ("actos de comercio comerciantes obligaciones", "Codigo_de_Comercio"),
    ("registro publico de comercio inscripcion", "Codigo_de_Comercio"),
    ("concurso mercantil declaracion etapas", "Ley_de_Concursos_Mercantiles"),
    ("practicas monopolicas absolutas sanciones", "Ley_Federal_de_Competencia_Economica"),
    ("concentracion economica notificacion cofece", "Ley_Federal_de_Competencia_Economica"),
    ("patente invencion requisitos registro", "Ley_Federal_de_Proteccion_a_la_Propiedad_Industrial"),
    ("marca registro signos distintivos", "Ley_Federal_de_Proteccion_a_la_Propiedad_Industrial"),
    ("sociedad cooperativa principios bases", "Ley_General_de_Sociedades_Cooperativas"),
    ("titulo de credito letra de cambio cheque", "Ley_General_de_Titulos_y_Operaciones_de_Credito"),
    ("institucion de credito banca multiple autorizacion", "Ley_de_Instituciones_de_Credito"),
    ("inversion extranjera participacion accionaria limites", "Ley_de_Inversion_Extranjera"),
    ("casas de bolsa mercado de valores", "Ley_del_Mercado_de_Valores"),
    ("sociedades mercantiles terrenos rusticos articulo 27", "Constitucion_Art25_28"),
]

def chunk_reg(item):
    return item["chunk"] if isinstance(item, dict) and "chunk" in item else item

ok = 0
for q, gold in CASOS:
    chunks, _ = search.buscar_con_evaluacion(q, top_k=12, filtro_ciudad="CORPORATIVO", api_key="")
    docs_top = [chunk_reg(it).get("documento", "") for it in chunks[:12]]
    pos = next((i + 1 for i, d in enumerate(docs_top) if norm(gold) in norm(d)), None)
    hit = pos is not None
    ok += hit
    print(f"  [{'HIT @#'+str(pos) if hit else 'MISS':8s}] gold={gold[:38]:38s} q={q[:40]!r}")
    if not hit:
        print(f"       top: {docs_top[:6]}")
print(f"[2] RECUPERABILIDAD: {ok}/{len(CASOS)}")

# ---------- 3. DETERMINISMO ----------
flaky = 0
Q = "requisitos para constituir una sociedad anonima"
base = None
for i in range(3):
    chunks, _ = search.buscar_con_evaluacion(Q, top_k=5, filtro_ciudad="CORPORATIVO", api_key="")
    ids = tuple(chunk_reg(it).get("id", "") for it in chunks[:5])
    if base is None:
        base = ids
    elif ids != base:
        flaky += 1
print(f"[3] DETERMINISMO: flaky={flaky}/2 re-corridas -> {'OK' if flaky == 0 else 'FALLO'}")

print("=" * 70)
verde = ok_integridad and ok == len(CASOS) and flaky == 0
print(f"VEREDICTO: {'VERDE' if verde else 'ROJO'} — integridad={'OK' if ok_integridad else 'MAL'}, "
      f"recuperabilidad={ok}/{len(CASOS)}, determinismo={'OK' if flaky==0 else 'MAL'}")
