#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""_probe_retrieval_global.py — Diagnostico de recuperacion PURO ($0, sin Haiku/Sonnet).

Para cada (ciudad, query) mide la posicion del chunk objetivo en FAISS, BM25 y RRF
ANTES de reranker/generador. Sirve para confirmar el patron global:
  - FAISS suele traer el chunk correcto en pos #1-2 (semantico sano)
  - BM25 lo pierde (None) por mismatch de plural/acentos (sin stemming)
  - RRF (peso BM25 x2) lo hunde fuera del pool -> generador no lo ve

USO:
  venv/bin/python scripts/_probe_retrieval_global.py

Edita CASOS abajo para agregar (ciudad, query, substring_objetivo).
substring_objetivo se busca (lowercase, sin acentos) dentro del texto del chunk
para localizar el chunk que DEBERIA recuperarse.
"""
import sys, json
sys.path.insert(0, ".")
import search
from sentence_transformers import SentenceTransformer

_MODELO = None
def modelo():
    global _MODELO
    if _MODELO is None:
        _MODELO = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
    return _MODELO

def norm(s):
    return str(s).translate(str.maketrans("áéíóúüñ", "aeiouun")).lower()

# (ciudad, query_ciudadana, substring que identifica el chunk objetivo en su texto)
CASOS = [
    ("CUERNAVACA", "me pararon por ir viendo el celular manejando, es multa?", "celulares"),
    ("CUERNAVACA", "puedo usar audifonos manejando", "audifonos"),
    ("MONTERREY",  "es multa traer un televisor prendido en el tablero manejando", "television"),
    ("MONTERREY",  "usar audifonos manejando en monterrey es infraccion", "audifonos"),
]

def buscar_target(regs, substr):
    s = norm(substr)
    for i, r in enumerate(regs):
        if s in norm(r.get("texto", "")):
            return i
    return None

def probe(ciudad, query, substr):
    index, regs, info = search.cargar_indice(ciudad)
    iv = list(range(len(regs)))
    target = buscar_target(regs, substr)
    print(f"\n=== [{ciudad}] {query!r}")
    if target is None:
        print(f"    substring {substr!r} NO existe en el corpus -> posible OCR/chunking o doc equivocado")
        return
    print(f"    objetivo: art={regs[target].get('articulo')} frac={regs[target].get('fraccion')} (idx={target})")
    faiss_r = search._faiss_search(query, index, regs, iv, 25, modelo())
    bm25_r  = search._bm25_search(query, regs, iv, 25)
    rrf     = search._rrf_fusion_multi([faiss_r], [bm25_r])
    top     = [i for i, _ in rrf[:25]]
    pf = next((r+1 for r,(i,_) in enumerate(faiss_r) if i==target), None)
    pb = next((r+1 for r,(i,_) in enumerate(bm25_r) if i==target), None)
    pr = next((r+1 for r,i in enumerate(top) if i==target), None)
    print(f"    FAISS pos={pf}  BM25 pos={pb}  RRF pos(en top25)={pr}")
    if pf and pf <= 3 and (pb is None or pr is None):
        print("    >>> PATRON CONFIRMADO: FAISS sano, BM25/RRF lo pierden (mismatch lexico)")

if __name__ == "__main__":
    for c, q, s in CASOS:
        probe(c, q, s)
    print("\nFIN. Recordar: esto es $0 (retrieval local, sin API).")
