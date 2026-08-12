#!/usr/bin/env python3
"""_poc_diag_resico.py — diagnostico $0: donde rankea el chunk gold 113-G (RESICO)
en FAISS crudo, prod vs POC, para la query slang. Aisla si el linaje ayudo al
retrieval independientemente del reranker deterministico."""
import os, sys, json, unicodedata
ROOT="/home/leoncio13_/code/paso-cero"; sys.path.insert(0,ROOT)
os.environ["ANTHROPIC_API_KEY"]=""
import faiss, numpy as np
from sentence_transformers import SentenceTransformer

def norm(s):
    s=unicodedata.normalize("NFKD",str(s))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()

HUELLA="determinaran los pagos mensuales considerando el total de los ingresos"
QUERIES=["cuales son las obligaciones de los resico",
         "obligaciones del regimen simplificado de confianza"]
modelo=SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")

def rank_gold(idx_dir):
    regs=json.load(open(f"{ROOT}/07-index/{idx_dir}/metadata.json"))
    index=faiss.read_index(f"{ROOT}/07-index/{idx_dir}/faiss_index.bin")
    # indices gold = Ley_ISR chunks cuyo texto contiene la huella
    gold_ids=[i for i,r in enumerate(regs)
              if norm(r.get("documento",""))=="ley_isr" and HUELLA in norm(r.get("texto",""))]
    out={}
    for q in QUERIES:
        qv=modelo.encode([q],convert_to_numpy=True,normalize_embeddings=True).astype("float32")
        D,I=index.search(qv,200)
        order=list(I[0])
        best=None
        for g in gold_ids:
            if g in order:
                r=order.index(g)+1
                if best is None or r<best: best=r
        out[q]=(len(gold_ids),best)
    return out

for idx in ("FISCAL-SAT","FISCAL-SAT-POC"):
    print(f"\n=== {idx} (FAISS crudo top-200) ===")
    r=rank_gold(idx)
    for q,(ng,pos) in r.items():
        print(f"  gold_chunks={ng}  mejor_rank_gold={'#'+str(pos) if pos else 'FUERA_DE_200'}   q={q!r}")
