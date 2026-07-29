#!/usr/bin/env python3
"""
_spotcheck_comex.py — verificacion $0 del indice 07-index/COMEX/ (#78).

Dos partes, ambas SIN API (sin Haiku, sin Sonnet):
  1) Salud de metadata: #vectores, corrupcion fines, tipo presente, sinArticulo, ruido CAMARA.
  2) Retrieval PURO-LOCAL: FAISS IndexFlatIP + embeddings de query LOCALES
     (paraphrase-multilingual-MiniLM-L12-v2). Una query por cada uno de los 4 caminos.
Esto NO usa buscar_con_evaluacion (que dispararia Haiku QE/reranker/evaluador = gasto).
"""
import json, re, os, sys
import numpy as np

ROOT = "/home/leoncio13_/code/paso-cero"
IDX = os.path.join(ROOT, "07-index/COMEX")

meta = json.load(open(os.path.join(IDX, "metadata.json")))
print("=" * 90)
print("SPOTCHECK COMEX (#78) — $0, sin API")
print("=" * 90)
print("total registros:", len(meta))

from collections import Counter
docs = Counter(r.get("documento", "") for r in meta)
print("num documentos:", len(docs))
tipos = Counter(r.get("tipo", "") for r in meta)
print("tipos:", dict(tipos))

# corrupcion 'fines' (texto termina a media palabra tipica de PDF roto) -> heuristica simple:
# texto vacio o articulo vacio
sin_art = sum(1 for r in meta if not r.get("articulo"))
print(f"sin articulo: {sin_art} ({sin_art/len(meta)*100:.2f}%)")
cam = sum(1 for r in meta if "CAMARA DE DIPUTADOS DEL H" in
          (str(r.get("contexto_global", "")) + str(r.get("texto_embedding", ""))).upper())
print("ruido CAMARA header:", cam)
sin_tipo = sum(1 for r in meta if not r.get("tipo"))
print("registros sin campo tipo:", sin_tipo)

# --- Retrieval puro-local ---
import faiss
from sentence_transformers import SentenceTransformer

print("\ncargando FAISS + modelo local...")
index = faiss.read_index(os.path.join(IDX, "faiss_index.bin"))
print("faiss vectores:", index.ntotal, "| dim:", index.d)
assert index.ntotal == len(meta), "desajuste faiss vs metadata"

model = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")

def texto_de(r):
    return r.get("texto") or r.get("texto_embedding") or ""

def buscar(q, k=5):
    v = model.encode([q], normalize_embeddings=True).astype("float32")
    D, I = index.search(v, k)
    out = []
    for score, idx in zip(D[0], I[0]):
        r = meta[idx]
        out.append((score, r.get("documento", ""), r.get("articulo", ""),
                    r.get("tipo", ""), texto_de(r)[:110].replace("\n", " ")))
    return out

QUERIES = [
    ("ley_mx",   "¿qué dice el artículo 1o de la Ley Aduanera?"),
    ("rgce",     "regla 1.1.1 de las Reglas Generales de Comercio Exterior 2026"),
    ("tmec_cap", "Artículo 7.1 facilitación del comercio T-MEC"),
    ("prosa",    "estructura del complemento Carta Porte cadena original"),
]

print("\n" + "=" * 90)
print("RETRIEVAL PURO-LOCAL (top-5 por query)")
print("=" * 90)
for camino, q in QUERIES:
    print(f"\n[{camino}] {q}")
    for score, doc, art, tipo, txt in buscar(q):
        print(f"   {score:.3f} | {doc[:34]:34s} | art={str(art)[:18]:18s} | {tipo[:9]:9s} | {txt}")

print("\nDONE (todo local, $0).")
