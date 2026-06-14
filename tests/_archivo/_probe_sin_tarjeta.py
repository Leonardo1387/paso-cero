import os, sys, json, re
os.environ.setdefault("ESTRATEGIA_RAG", "router")
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
from router import retriever_router as rr
rr._cargar()

q = "No tengo tarjeta de circulacion de mi auto particular y me detuvo transito. Que sancion me corresponde?"
toks = rr._tok(q)
qset = set(toks)

def solape(r):
    return len(qset & set(rr._tok(str(r.get("texto", "")))))

def has_sanc(t):
    return bool(re.search(r"\d{1,2}\s*,\s*\d{1,2}\s*o\s*\d{1,2}\s*veces", t))

print("coloquial:", rr._red_coloquial(q))
print("bm25 red :", rr._red_bm25(q))

print("\n=== Art.45 chunks (structure_aware only), ordered by overlap ===")
regs = rr._chunks_de_articulo("45", toks)
for r in sorted(regs, key=solape, reverse=True):
    t = r.get("texto", "")
    print(f"frac={r.get('fraccion')!r:>6} num={r.get('num_chunk')} solape={solape(r)} SANCION={has_sanc(t)} :: {t[:70].replace(chr(10),' ')}")

print("\n=== Full router fetch (NO Haiku — simulate router returning [45]) ===")
# Manually force arts_final=[45] to see what chunks the generator would receive for Art45 alone
import search as s
# Build items the way buscar_con_router does for art 45 only
regs_ord = sorted(rr._chunks_de_articulo("45", toks), key=solape, reverse=True)
items = [{"chunk": r, "_articulo": "45", "_solape": solape(r)} for r in regs_ord]
n = len(items)
for i, it in enumerate(items):
    it["rerank_score"] = round(min(10.0, 10.0*(1.0 - i/max(n,1)) + 1.0), 2)
sel = s._seleccionar_chunks_para_generador(items)
print(f"selected {len(sel)} chunks for generator:")
for it in sel:
    ch = it["chunk"]
    t = ch.get("texto","")
    print(f"  frac={ch.get('fraccion')!r} score={it.get('rerank_score')} SANCION={has_sanc(t)}")
print("\nAny selected chunk carries the sanction 20,25 o 30 UMA?",
      any(has_sanc(it['chunk'].get('texto','')) for it in sel))
