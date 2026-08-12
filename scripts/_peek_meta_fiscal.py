import json
m = json.load(open("07-index/FISCAL-SAT/metadata.json"))
recs = m["registros"] if isinstance(m, dict) and "registros" in m else m
print("type:", type(m).__name__, "| n_regs:", len(recs))
r = recs[0]
print("keys:", sorted(r.keys()))
from collections import Counter
docs = Counter(str(x.get("documento","")) for x in recs)
print("n_docs:", len(docs))
for d,c in docs.most_common():
    print(f"  {c:6d}  {d}")
