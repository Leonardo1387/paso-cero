"""_probe_coldstart.py — $0, sin API. Mide cold-start (carga torch+modelo+FAISS) y
el costo de encode con 1 hilo (Railway) vs multinucleo (local). Sospechosos #1 y #2."""
import os, sys, time
from pathlib import Path

MODE = sys.argv[1] if len(sys.argv) > 1 else "default"
if MODE == "1hilo":
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"

BASE = Path(__file__).resolve().parent
t0 = time.perf_counter()
import torch  # noqa
t_torch = time.perf_counter() - t0

t1 = time.perf_counter()
from sentence_transformers import SentenceTransformer
t_import_st = time.perf_counter() - t1

t2 = time.perf_counter()
m = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
t_load = time.perf_counter() - t2

try:
    n_threads = torch.get_num_threads()
except Exception:
    n_threads = "?"

# Encode representativo: el pipeline hace varios encodes por query (query, step-back, HyDE)
frases = [
    "no tengo licencia, mis placas son de fuera y me paro un policia",
    "documento legal hipotetico sobre conducir sin licencia con placas foraneas en carretera federal",
    "que sancion aplica si no porto licencia de conducir",
]
# warmup
m.encode("warmup", convert_to_numpy=True, normalize_embeddings=True)
t3 = time.perf_counter()
for _ in range(5):
    for f in frases:
        m.encode(f, convert_to_numpy=True, normalize_embeddings=True)
t_encode = time.perf_counter() - t3  # 15 encodes

print(f"MODE={MODE}  torch_threads={n_threads}")
print(f"  import torch            : {t_torch:6.2f}s")
print(f"  import sentence_transf. : {t_import_st:6.2f}s")
print(f"  load SentenceTransformer: {t_load:6.2f}s")
print(f"  COLD-START (suma carga) : {t_torch + t_import_st + t_load:6.2f}s")
print(f"  encode x15 (3 frases x5): {t_encode:6.2f}s  -> {t_encode/15*1000:6.1f} ms/encode")
