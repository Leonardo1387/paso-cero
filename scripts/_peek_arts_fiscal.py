import json
from collections import Counter
m = json.load(open("07-index/FISCAL-SAT/metadata.json"))
# show article-field samples for target docs
tgt_docs = {"Ley_ISR","Codigo_Fiscal_Federacion","Ley_IVA"}
seen = {}
for r in m:
    d = str(r.get("documento",""))
    if d in tgt_docs:
        a = str(r.get("articulo",""))
        seen.setdefault(d, Counter())[a]+=1
for d in tgt_docs:
    arts = seen.get(d, Counter())
    print(f"\n{d}: {len(arts)} distinct articulo values")
    # show a few interesting ones
    for a in sorted(arts)[:25]:
        print("   ", repr(a), arts[a])
# specifically hunt targets
print("\n--- TARGET HUNT ---")
def hunt(doc, needle):
    hits=[r for r in m if str(r.get("documento",""))==doc and needle in str(r.get("articulo",""))]
    print(f"{doc} art~{needle!r}: {len(hits)} chunks; articulos={sorted(set(str(r.get('articulo','')) for r in hits))[:8]}")
hunt("Ley_ISR","113")
hunt("Codigo_Fiscal_Federacion","22")
hunt("Codigo_Fiscal_Federacion","17-H")
hunt("Codigo_Fiscal_Federacion","40-A")
hunt("Codigo_Fiscal_Federacion","116")
