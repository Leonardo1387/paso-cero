#!/usr/bin/env python3
"""_poc_diag_bm25.py — BM25 crudo: rank del gold 113-G, prod vs POC ($0)."""
import os, sys, json, unicodedata
ROOT="/home/leoncio13_/code/paso-cero"; sys.path.insert(0,ROOT)
os.environ["ANTHROPIC_API_KEY"]=""
from rank_bm25 import BM25Okapi
import re
def norm(s):
    s=unicodedata.normalize("NFKD",str(s)); return "".join(c for c in s if not unicodedata.combining(c)).lower()
def tok(t): return re.findall(r"\w+", norm(t))
H="determinaran los pagos mensuales considerando el total de los ingresos"
QUERIES=["cuales son las obligaciones de los resico",
         "obligaciones del regimen simplificado de confianza"]
def diag(idx):
    regs=json.load(open(f"{ROOT}/07-index/{idx}/metadata.json"))
    corpus=[tok(r.get("texto","")+" "+" ".join(r.get("tags_contextuales",[]))) for r in regs]
    bm=BM25Okapi(corpus)
    gold=[i for i,r in enumerate(regs) if norm(r.get("documento",""))=="ley_isr" and H in norm(r.get("texto",""))]
    for q in QUERIES:
        sc=bm.get_scores(tok(q))
        order=sorted(range(len(sc)),key=lambda i:sc[i],reverse=True)
        best=min((order.index(g)+1 for g in gold),default=None)
        print(f"  [{idx:16s}] best_gold_rank={'#'+str(best) if best else 'n/a':>6s}  q={q!r}")
for idx in ("FISCAL-SAT","FISCAL-SAT-POC"): 
    print(f"--- {idx} ---"); diag(idx)
