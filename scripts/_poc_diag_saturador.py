#!/usr/bin/env python3
"""_poc_diag_saturador.py — aisla el efecto del saturador RMF_2026 ($0).
Para las 2 queries RESICO, sobre BM25 crudo POC: cuenta cuantos de los primeros
N chunks son RMF_2026, y calcula el rank del gold Ley_ISR si se aplicara un CAP
de M chunks por documento (patron 'cuota por doc'). Demuestra si lineaje+cap
lleva RESICO a top-12."""
import os, sys, json, unicodedata, re
ROOT="/home/leoncio13_/code/paso-cero"; sys.path.insert(0,ROOT)
os.environ["ANTHROPIC_API_KEY"]=""
from rank_bm25 import BM25Okapi
def norm(s):
    s=unicodedata.normalize("NFKD",str(s)); return "".join(c for c in s if not unicodedata.combining(c)).lower()
def tok(t): return re.findall(r"\w+", norm(t))
H="determinaran los pagos mensuales considerando el total de los ingresos"
QUERIES=["cuales son las obligaciones de los resico",
         "obligaciones del regimen simplificado de confianza"]
idx="FISCAL-SAT-POC"
regs=json.load(open(f"{ROOT}/07-index/{idx}/metadata.json"))
corpus=[tok(r.get("texto","")+" "+" ".join(r.get("tags_contextuales",[]))) for r in regs]
bm=BM25Okapi(corpus)
gold=set(i for i,r in enumerate(regs) if norm(r.get("documento",""))=="ley_isr" and H in norm(r.get("texto","")))
for q in QUERIES:
    sc=bm.get_scores(tok(q))
    order=sorted(range(len(regs)),key=lambda i:sc[i],reverse=True)
    # composicion del top-40 crudo
    top40=order[:40]
    from collections import Counter
    docs=Counter(regs[i]["documento"] for i in top40)
    print(f"\nq={q!r}")
    print("  top-40 crudo por doc:", dict(docs.most_common(6)))
    # aplicar CAP=2 por documento y recalcular rank del gold
    for CAP in (2,3):
        seen=Counter(); capped=[]
        for i in order:
            d=regs[i]["documento"]
            if seen[d]>=CAP: continue
            seen[d]+=1; capped.append(i)
        best=min((capped.index(g)+1 for g in gold if g in capped),default=None)
        print(f"  con CAP={CAP}/doc -> rank_gold={'#'+str(best) if best else 'n/a'}  (HIT@12={'SI' if best and best<=12 else 'NO'})")
