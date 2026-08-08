#!/usr/bin/env python3
"""_poc_diag_comex_tesis_rank.py — $0. Analiza por que la tesis Anexo-24
(PR.A.C.CN. J/24 A) cae en rank#4 en COMEX. Vuelca texto de las 6 tesis y las
contribuciones FAISS-only vs BM25-only vs RRF con distintos pesos BM25, para
elegir palanca (subir CUOTA vs mejorar ranking). NO gasta API. No toca prod.
"""
import os, sys
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.environ["ANTHROPIC_API_KEY"] = ""
import search
from pathlib import Path
from router import ciudades as _ci

RAMA = "COMEX"
Q = "causales de cancelacion Certificacion IVA IEPS Anexo 24 maquiladora retornos fuera de tiempo programa de fomento"
TARGET_CLAVE = "PR.A.C.CN. J/24 A (12a.)"

juris = f"{RAMA}-JURISPRUDENCIA"
index_j, registros_j, info_j = search.cargar_indice(juris)
modelo = search._get_modelo(info_j.get("modelo_embedding", search.EMBEDDING_MODEL))
iv = list(range(len(registros_j)))
k_pool = min(max(6 * 4, 24), len(iv))

faiss_j = search._faiss_search(Q, index_j, registros_j, iv, k_pool, modelo)
bm25_j  = search._bm25_search(Q, registros_j, iv, k_pool)

def clave_of(idx):
    r = registros_j[idx]
    return r.get("clave", r.get("clave_tesis", r.get("documento", "")))

print(f"TOTAL tesis en indice {juris}: {len(registros_j)}")
print(f"\n--- FAISS-only top8 ---")
for rank, (idx, sc) in enumerate(faiss_j[:8], 1):
    print(f"  {rank}. score={sc:.4f} clave={clave_of(idx)!r}")
print(f"\n--- BM25-only top8 ---")
for rank, (idx, sc) in enumerate(bm25_j[:8], 1):
    print(f"  {rank}. score={sc:.4f} clave={clave_of(idx)!r}")

print(f"\n--- RRF con distintos peso_bm25 (top6) ---")
for peso in (1.0, 2.0, 3.0, 4.0, 6.0):
    rrf = search._rrf_fusion_multi([faiss_j], [bm25_j], peso_bm25=peso)
    claves = [clave_of(idx) for idx, _ in rrf[:6]]
    tgt_rank = next((i+1 for i, c in enumerate(claves) if c == TARGET_CLAVE), None)
    marca = f"  <== TARGET en rank#{tgt_rank}" if tgt_rank else "  <== TARGET fuera de top6"
    print(f"  peso_bm25={peso}: {[c[:22] for c in claves]}{marca}")

print(f"\n--- TEXTOS de las 6 tesis del RRF actual (peso=2.0) ---")
rrf = search._rrf_fusion_multi([faiss_j], [bm25_j], peso_bm25=2.0)
for rank, (idx, sc) in enumerate(rrf[:6], 1):
    r = registros_j[idx]
    txt = r.get("texto", "").replace("\n", " ")
    print(f"\n  #{rank} clave={clave_of(idx)!r} score={sc:.4f}")
    print(f"     {txt[:240]}")
