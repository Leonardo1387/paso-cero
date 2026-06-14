#!/usr/bin/env python
"""BLOQUE 2 — probe END-TO-END $0 de validar_groundedness (sin api_key => sin Haiku).
Corre el guardrail REAL contra respuestas realistas + chunks reales del corpus.
NO llama API de pago: api_key='' hace que CAPA 2 devuelva heuristica_local."""
import os, sys, json
os.environ["TQDM_DISABLE"]="1"; os.environ["HF_HUB_DISABLE_PROGRESS_BARS"]="1"
ROOT="/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT); os.chdir(ROOT)
import search as s

META=os.path.join(ROOT,"07-index/embeddings/metadata.json")
CORPUS=json.loads(open(META,encoding="utf-8").read())
CORPUS=[r for r in CORPUS if r.get("chunking_strategy")=="structure_aware"] or CORPUS
BY={}
for r in CORPUS:
    a=str(r.get("articulo","")).strip()
    if a: BY.setdefault(a,[]).append(r)

def chunks_de(*arts):
    out=[]
    for a in arts:
        for r in BY.get(a,[]):
            out.append({"chunk":r,"rerank_score":7.0,"_articulo":a})
    return out

print("="*78)
print("Q4 — amonestacion verbal (Art.38 I d) — bloquea el guardrail una respuesta correcta?")
print("="*78)
ch38=chunks_de("38")
q4="Mi hijo de 14 usaba el celular manejando su monopatin electrico no motorizado. Que sancion aplica?"
respuestas_q4=[
 "Veredicto: amonestacion verbal. Para conductores de vehiculos no motorizados, el Articulo 38, fraccion I, inciso d) establece una amonestacion verbal por usar el celular, no una multa. FUENTE: Art. 38, Fracc. I",
 "Veredicto: solo amonestacion verbal, no aplica la multa. FUENTE: Art. 38, Fracc. I",
]
for i,resp in enumerate(respuestas_q4,1):
    r=s.validar_groundedness(q4,ch38,resp,"",None)
    print(f"  Resp{i}: grounded={r['grounded']} accion={r['accion']} metodo={r['metodo']}")
    print(f"          razon={r['razon'][:140]}")

print("\n"+"="*78)
print("Q7 — zona escolar 20km/h + >40% exceso + fotomulta (Art.9 V/VII) — bloquea?")
print("="*78)
ch9=chunks_de("9")
q7="Iba a 35 km/h en zona escolar de 20, una fotomulta me capto rebasando mas del 40%. Que sancion y puntos?"
respuestas_q7=[
 "Veredicto: sancion especial. En zona escolar (Art. 9, Fracc. V) el limite es 20 km/h; al rebasar mas del 40% (Art. 9, Fracc. VII) se aplica la sancion especial con seis puntos a la licencia, y si fue fotomulta los puntos van a la matricula. FUENTE: Art. 9, Fracc. V",
 "Veredicto: multa y puntos. Rebasaste el limite en zona escolar; corresponde multa y puntos a la licencia. FUENTE: Art. 9",
]
for i,resp in enumerate(respuestas_q7,1):
    r=s.validar_groundedness(q7,ch9,resp,"",None)
    print(f"  Resp{i}: grounded={r['grounded']} accion={r['accion']} metodo={r['metodo']}")
    print(f"          razon={r['razon'][:140]}")

print("\n"+"="*78)
print("Q1 — Art.38 II c (sostener animales) — verifica el par (38,II) si Art.38 esta en pool?")
print("="*78)
q1="Iba manejando con mi perrito entre las piernas y me pararon. Que sancion?"
resp1="Veredicto: multa. Sostener animales entre brazos y piernas esta prohibido; el Articulo 38, fraccion II, inciso c) se sanciona con multa de 10, 15 o 20 UMA, tres puntos a la licencia y uno a la matricula. FUENTE: Art. 38, Fracc. II"
r=s.validar_groundedness(q1,ch38,resp1,"",None)
print(f"  Resp(38,II): grounded={r['grounded']} accion={r['accion']} metodo={r['metodo']}")
print(f"          razon={r['razon'][:140]}")
print("\nFIN probe e2e ($0, sin API)")
