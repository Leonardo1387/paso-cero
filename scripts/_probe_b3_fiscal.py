#!/usr/bin/env python3
"""Probe $0 post-rebuild FISCAL-SAT (FASE B, B3). Verifica:
1. Integridad ntotal == len(metadata)
2. Linaje chunker v2 presente (keys capitulo/seccion, RESICO 113-E..J con contexto)
3. Huellas gold: prescripcion 146 CFF + caducidad 67 CFF
4. LFD presente (~4000 chunks; extraído con fitz por OOM de pdfplumber)
Uso: venv/bin/python scripts/_probe_b3_fiscal.py
"""
import json
import unicodedata
from collections import Counter

import faiss

ROOT = "/home/leoncio13_/code/paso-cero/07-index/FISCAL-SAT"


def norm(s):
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


meta = json.load(open(f"{ROOT}/metadata.json"))
idx = faiss.read_index(f"{ROOT}/faiss_index.bin")
print("ntotal:", idx.ntotal, "== metadata:", len(meta), idx.ntotal == len(meta))

docs = Counter(r.get("documento") for r in meta)
print("docs:", dict(docs))

# chunker v2: keys de linaje presentes
k = sorted(meta[0].keys())
tiene_linaje = "capitulo" in meta[0] or "seccion" in meta[0]
print("\nkeys muestra:", k)
print("linaje chunker v2 aplicado:", tiene_linaje)

# RESICO: chunks 113-E..113-J de Ley_ISR
resico = [r for r in meta if r.get("documento") == "Ley_ISR"
          and str(r.get("articulo", "")).strip().rstrip(".").rstrip("oO") in
          {"113-E", "113-F", "113-G", "113-H", "113-I", "113-J"}]
con_sec = sum(1 for r in resico if "simplificado de confianza" in
              norm(r.get("texto", "")) + norm(r.get("seccion", "")) + norm(r.get("capitulo", "")))
print(f"\nchunks RESICO 113-E..J: {len(resico)} | con linaje 'regimen simplificado de confianza': {con_sec}")
if resico:
    r = resico[0]
    print("  muestra art:", r.get("articulo"), "| capitulo:", str(r.get("capitulo", ""))[:80])
    print("  texto[:200]:", repr(r["texto"][:200]))

# gold prescripcion 146 CFF y caducidad 67
for huella in ["el credito fiscal se extingue por prescripcion en el termino de cinco anos",
               "las facultades de las autoridades fiscales para determinar las contribuciones o aprovechamientos"]:
    hits = [(i, r.get("articulo")) for i, r in enumerate(meta)
            if r.get("documento") == "Codigo_Fiscal_Federacion" and huella in norm(r.get("texto", ""))]
    print(f"\nhuella '{huella[:40]}...' -> {len(hits)} chunks: {hits[:4]}")

# LFD presente?
lfd = sum(1 for r in meta if r.get("documento") == "Ley_Federal_de_Derechos")
print(f"\nLFD chunks: {lfd} (esperado ~4000)")
