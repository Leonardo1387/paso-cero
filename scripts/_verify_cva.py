import json
from collections import Counter
m=json.load(open("07-index/CUERNAVACA/metadata.json",encoding="utf-8"))
pob=sum(1 for x in m if str(x.get("articulo","")).strip())
strat=Counter(x.get("chunking_strategy","") for x in m)
print(f"CUERNAVACA: {len(m)} chunks | articulo poblado={pob} | strat={dict(strat)}")

cat=json.load(open("07-index/CUERNAVACA/catalogo_articulos.json",encoding="utf-8"))
if isinstance(cat,dict):
    print("catalogo dict keys:", list(cat.keys())[:8])
    for k in ("articulos","catalogo"):
        if k in cat:
            print(f"  n {k}:", len(cat[k]))
else:
    print("catalogo len:", len(cat))

mapa=json.load(open("07-index/CUERNAVACA/mapa_reglamento.json",encoding="utf-8"))
print("mapa keys:", list(mapa.keys())[:12])
for k in ("articulos_existentes","articulos"):
    v=mapa.get(k)
    if isinstance(v,(list,dict)):
        print(f"  {k}: len={len(v)}")
