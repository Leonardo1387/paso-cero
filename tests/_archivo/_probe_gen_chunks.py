import os, sys, json, re
os.environ.setdefault("ESTRATEGIA_RAG", "router")
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
import search as s

# Rebuild the EXACT pool the router produced (arts in this order), $0 (no Haiku),
# by reading the structure_aware corpus directly.
from router import retriever_router as rr
rr._cargar()
q = "No tengo tarjeta de circulacion de mi auto particular y me detuvo transito. Que sancion me corresponde?"
toks = rr._tok(q); qset = set(toks)
def solape(r): return len(qset & set(rr._tok(str(r.get("texto","")))))
arts_final = ['44','45','46','59','1','6']
chunks_por_art = {}
for a in arts_final:
    regs = rr._chunks_de_articulo(a, toks)
    regs_ord = sorted(regs, key=solape, reverse=True)
    chunks_por_art[a] = [{"chunk": r, "_articulo": a} for r in regs_ord]
items=[]; ronda=0
while True:
    agg=False
    for a in arts_final:
        lst=chunks_por_art.get(a,[])
        if ronda < len(lst):
            items.append(lst[ronda]); agg=True
    if not agg: break
    ronda+=1
n=len(items)
for i,it in enumerate(items):
    it["rerank_score"]=round(min(10.0,10.0*(1.0-i/max(n,1))+1.0),2)

# Now run the generator's chunk selection + LIM reordering (the real code path, $0)
sel = s._seleccionar_chunks_para_generador(items)
TERMINOS_SANCION = ("multa","sancion","sancionara","remision","deposito","inmoviliz","arrastre","amonestacion","penalidad")
def menc(it): 
    t=it.get("chunk",{}).get("texto","").lower(); return any(x in t for x in TERMINOS_SANCION)
def score(it):
    try: return float(it.get("rerank_score",0) or 0)
    except: return 0.0
MIN=s.MIN_RERANK_SCORE
alta=[c for c in sel if score(c)>=MIN]
sanc=[c for c in sel if menc(c) and c not in alta]
centro=[c for c in sel if c not in alta and c not in sanc]
reord = alta+centro+sanc

print(f"Generator sees {len(reord)} chunks (after selection + LIM reorder):\n")
for i,it in enumerate(reord,1):
    ch=it["chunk"]; t=s._recortar_preservando_sancion(ch.get("texto",""),1200)
    has_sanc = bool(re.search(r"\d{1,2}\s*,\s*\d{1,2}\s*o\s*\d{1,2}\s*veces", t))
    print(f"[{i}] Art.{ch.get('articulo')} Frac.{ch.get('fraccion','-')} score={it.get('rerank_score')} SANCION_UMA={has_sanc}")
    if str(ch.get('articulo'))=='45':
        print("     TXT45:", t.replace(chr(10)," ")[:300])
print("\nArt45 sanction (20,25,30 UMA) reaches generator?",
      any(str(it['chunk'].get('articulo'))=='45' and re.search(r'20\s*,\s*25\s*o\s*30', it['chunk'].get('texto','')) for it in reord))
