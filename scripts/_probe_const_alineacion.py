"""$0: verifica alineación FAISS/metadata de CONSTITUCION para el cross-APPEND."""
import json, faiss
idx = faiss.read_index('07-index/CONSTITUCION/faiss_index.bin')
with open('07-index/CONSTITUCION/metadata.json') as f:
    meta = json.load(f)
print(f"ntotal={idx.ntotal} metadata={len(meta)} alineados={idx.ntotal==len(meta)} dim={idx.d}")
# Verificar que reconstruct(i) funciona y que metadata[i] corresponde al vector i
# comparando con el indice de FISCAL que se sabe sano
v = idx.reconstruct(0)
import numpy as np
print(f"norma vec0={np.linalg.norm(v):.4f} (debe ser ~1.0, L2 normalizado)")
