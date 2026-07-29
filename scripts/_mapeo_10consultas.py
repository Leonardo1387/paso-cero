#!/usr/bin/env python3
"""_mapeo_10consultas.py -- retrieval PURO-LOCAL ($0) de las 10 consultas nuevas.
Sin API (sin Haiku/Sonnet). Solo FAISS local + embeddings locales.
Objetivo: ver que DOCUMENTOS recupera cada consulta en el cerebro correcto,
para saber que fundamentos estan al alcance ANTES de pagar generacion."""
import json, os
import numpy as np, faiss
from sentence_transformers import SentenceTransformer
from collections import Counter

ROOT = "/home/leoncio13_/code/paso-cero/07-index"
model = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")

def load(rama):
    d = os.path.join(ROOT, rama)
    idx = faiss.read_index(os.path.join(d, "faiss_index.bin"))
    meta = json.load(open(os.path.join(d, "metadata.json")))
    return idx, meta

def txt(r):
    return (r.get("texto") or r.get("texto_embedding") or "")[:85].replace("\n", " ")

def top(idx, meta, q, k=8):
    v = model.encode([q], normalize_embeddings=True).astype("float32")
    D, I = idx.search(v, k)
    return [(float(s), meta[i].get("documento", ""), str(meta[i].get("articulo", ""))[:14], txt(meta[i]))
            for s, i in zip(D[0], I[0])]

comex = load("COMEX")
fiscal = load("FISCAL-SAT")

QUERIES = [
 (1,"COMEX","embargo precautorio maquinaria aduana inexacta clasificacion arancelaria reglas generales interpretacion notas explicativas levantamiento articulo 151 152 ley aduanera multa error tipografico complemento carta porte traslado"),
 (2,"COMEX","regalias pagos matriz extranjero incrementables valor en aduana pedimento importacion uso de marca condicion de venta articulo 65 ley aduanera reglamento"),
 (3,"COMEX","verificacion de origen trato preferencial TMEC productor niega hoja de costos confidencialidad alternativas comprobar origen plazos codigo fiscal facultades comprobacion capitulo 5 reglamentaciones uniformes"),
 (4,"COMEX","embarque retenido NOM informacion comercial exencion mercancia ensamble programa fomento IMMEX acuerdo reglas criterios secretaria economia anexo 2.4.1 despacho bajo protesta"),
 (5,"COMEX","suspension registro Operador Economico Autorizado OEA diferencias control inventarios anexo 24 error transmision informatica causales plazos desvirtuar RGCE"),
 (6,"FISCAL","negativa devolucion saldo a favor IVA exportadores tasa 0 pedimentos exportacion folios fiscales recurso de revocacion buzon tributario anexo 1-A RMF"),
 (7,"FISCAL","bloqueo restriccion sellos digitales CSD 17-H Bis CFF diferencias ingresos facturados pagos provisionales escrito de aclaracion ficha tramite RMF plazos autoridad"),
 (8,"FISCAL","rechazo deduccion pago servicios nube residente extranjero Irlanda retencion establecimiento permanente titulo V ISR tratado doble tributacion constancia residencia RMF"),
 (9,"FISCAL","multa complemento carta porte omitir fraccion arancelaria revision gabinete articulo 83 84 CFF topes minimos maximos excepciones traslado local importacion primera mano"),
 (10,"FISCAL","precios de transferencia valor en aduana partes relacionadas deducciones compras extranjero titulo II ISR ley aduanera metodos distintos regimenes"),
]

for n, rama, q in QUERIES:
    idx, meta = comex if rama == "COMEX" else fiscal
    print("=" * 95)
    print(f"Q{n} [{rama}] {q[:78]}...")
    res = top(idx, meta, q, 8)
    docs = Counter(r[1] for r in res)
    print("  DOCS:", dict(docs))
    for s, doc, art, t in res[:6]:
        print(f"   {s:.3f} | {doc[:30]:30s} | art={art:14s} | {t}")
print("\nDONE ($0).")
