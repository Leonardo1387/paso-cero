#!/usr/bin/env python3
"""Lee logs/consultas_legal.jsonl y muestra, por cada consulta FISCAL reciente,
los articulos_recuperados (que se produjeron con la query TRADUCIDA por Haiku en
produccion). Se compara CONTRA el diag RAW ($0) para aislar H1 (traduccion degrada)."""
import json, os
P = "logs/consultas_legal.jsonl"
if not os.path.exists(P):
    print("NO EXISTE", P); raise SystemExit
rows = []
with open(P) as f:
    for ln in f:
        ln = ln.strip()
        if not ln: continue
        try: rows.append(json.loads(ln))
        except Exception: pass
fis = [r for r in rows if str(r.get("rama","")).upper()=="FISCAL-SAT"]
print(f"total registros: {len(rows)} | FISCAL-SAT: {len(fis)}")
for r in fis[-10:]:
    q = str(r.get("query",""))[:70]
    arts = r.get("articulos_recuperados", r.get("articulos", ""))
    docs = r.get("documentos","")
    resp = str(r.get("respuesta",""))
    decline = any(s in resp.lower() for s in ["no contiene","no contienen","me falta","prefiero no","no aparece","no se encuentra","fuente indexada no"])
    print("\n"+"-"*90)
    print(f"ts={r.get('ts','')}  decline={decline}  costo={r.get('costo_usd', r.get('costo',''))}")
    print(f"Q: {q}")
    print(f"docs: {docs}")
    print(f"arts_recuperados: {arts}")
