import json, faiss

idx = faiss.read_index('07-index/LABORAL/faiss_index.bin')
with open('07-index/LABORAL/metadata.json') as f:
    m = json.load(f)

assert idx.ntotal == len(m), f'FALLA: {idx.ntotal} != {len(m)}'
print(f'OK: ntotal={idx.ntotal} == meta={len(m)}')

docs = {}
for r in m:
    d = r.get('documento', '')
    docs[d] = docs.get(d, 0) + 1
print(f'docs totales: {len(docs)}')
for k, v in sorted(docs.items()):
    print(f'  {k}: {v}')

# diagnostico bugs A/B/C
vacios = sum(1 for r in m if not str(r.get('articulo', '')).strip())
tags_transito = sum(1 for r in m if 'transito' in r.get('tags', []))
tipo_malo = sum(1 for r in m if r.get('tipo_documento') in ('desconocido', 'formato'))
print(f'articulo_vacio: {vacios}/{len(m)}')
print(f"tags 'transito': {tags_transito}/{len(m)}")
print(f'tipo_doc malo (desconocido/formato): {tipo_malo}/{len(m)}')
