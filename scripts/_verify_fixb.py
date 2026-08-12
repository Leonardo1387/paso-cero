#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""_verify_fixb.py — verificacion $0 de FIX B (peso BM25 en RRF). Sin API."""
import ast, sys
sys.path.insert(0, ".")

# 1) syntax
ast.parse(open("search.py").read())
print("SYNTAX search.py: OK")

# 2) import + valor del peso
import search
print("peso BM25 (_RRF_PESO_BM25):", search._RRF_PESO_BM25)

# 3) sanity: la fusion RRF respeta el peso. Dos listas triviales.
faiss = [(10, 0.9), (11, 0.8)]   # FAISS pone 10 primero
bm25  = [(11, 5.0), (12, 4.0)]   # BM25 pone 11 primero
orden = [i for i, _ in search._rrf_fusion_multi([faiss], [bm25])]
print("orden RRF con peso actual:", orden)

# con peso 2.0 (viejo) 11 ganaria; con 1.0 (FIX B) 10 (FAISS#1) deberia liderar o empatar-arriba
orden_viejo = [i for i, _ in search._rrf_fusion_multi([faiss], [bm25], peso_bm25=2.0)]
print("orden RRF con peso 2.0 (pre-fix):", orden_viejo)
print("FIX B cambia el orden:", orden != orden_viejo)
