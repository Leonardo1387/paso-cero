import json, re, random, faiss

META = '07-index/LABORAL/metadata.json'
with open(META) as f:
    meta = json.load(f)

# Integridad faiss intacta
idx = faiss.read_index('07-index/LABORAL/faiss_index.bin')
integ = 'OK' if idx.ntotal == len(meta) else f'FALLA {idx.ntotal}!={len(meta)}'
print(f"Integridad faiss.ntotal==len(meta): {integ}  (ntotal={idx.ntotal}, meta={len(meta)})")

# --- Metrica HONESTA: articulo vs encabezado [Art. N] ---
PAT_ENC = re.compile(r'\[\s*Art\.\s*([\w\-\.]+?)\s*\]', re.I)
def norm(a): return str(a).strip().rstrip('.').lower()
PRESERVAR = {'NOM_035_STPS_2018', 'Constitucion_Art123', 'TMEC_23ESPLaboral'}
con_enc = neq = 0
for r in meta:
    if r.get('documento') in PRESERVAR:
        continue
    m = PAT_ENC.search(r.get('texto', '')[:120])
    if m:
        con_enc += 1
        if norm(m.group(1)) != norm(r.get('articulo', '')):
            neq += 1
pct_h = 100*neq/con_enc if con_enc else 0
print(f"\n[HONESTO] articulo != encabezado: {neq}/{con_enc} = {pct_h:.2f}%  (objetivo <4%)")

# --- Metrica del handoff (PAT_TEXTO sobre cuerpo, muestra 500) ---
PAT_TXT = re.compile(r'art[íi]culo\s+([\d][\w\-]*)', re.I)
random.seed(42)
sample = random.sample(meta, min(500, len(meta)))
mis = 0
for r in sample:
    campo = str(r.get('articulo', '')).strip()
    m = PAT_TXT.search(r.get('texto', '')[:500])
    if m and campo and m.group(1).lower() != campo.lower():
        mis += 1
print(f"[handoff-metric] articulo != cuerpo: {mis}/{len(sample)} = {100*mis/len(sample):.1f}%  (falso-positivo: cuenta cross-refs)")

# --- Gates tags y tipo ---
tags_malos = sum(1 for r in meta if 'transito' in r.get('tags', []))
tipo_malo = sum(1 for r in meta if r.get('tipo_documento') in ('desconocido', 'formato'))
vacios = sum(1 for r in meta if not str(r.get('articulo', '')).strip())
print(f"\ntags 'transito': {tags_malos}/{len(meta)}  (objetivo 0)")
print(f"tipo_doc desconocido/formato: {tipo_malo}/{len(meta)}  (objetivo 0)")
print(f"articulo_vacio: {vacios}/{len(meta)}  (objetivo 0)")

# Perfil final por doc
print("\n=== PERFIL FINAL POR DOC ===")
seen = {}
for r in meta:
    d = r.get('documento', '')
    if d not in seen:
        seen[d] = (r.get('tipo_documento'), r.get('tags'))
for d in sorted(seen):
    print(f"  {d:24s} tipo={seen[d][0]:12s} tags={seen[d][1]}")

verde = (integ == 'OK' and pct_h < 4 and tags_malos == 0 and tipo_malo == 0 and vacios == 0)
print(f"\n{'>>> VERDE' if verde else '>>> ROJO'} <<<")
