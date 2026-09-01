"""$0 dry-run de la selección del cross-APPEND constitucional (sin tocar nada)."""
import json, re
idx_const_meta = json.load(open('07-index/CONSTITUCION/metadata.json'))
KW_CORP = re.compile(r'sociedad|mercantil|accion|empresa|banco|instituci[oó]n de cr[eé]dito', re.I)
sel = []
for pos, r in enumerate(idx_const_meta):
    art = str(r.get("articulo", "")).strip()
    if art in ("25", "26", "28"):
        sel.append((pos, r, art))
    elif art.startswith("27"):
        texto = r.get("texto", "")
        if texto.lstrip().startswith("[Art. 27") and KW_CORP.search(texto):
            sel.append((pos, r, art))
from collections import Counter
print("Totales:", Counter(x[2] for x in sel))
print()
for pos, r, art in sel:
    t = ' '.join(l for l in r.get('texto','').split('\n') if l.strip())[:120]
    print(f"pos={pos:>4} art={art:>3} frac={str(r.get('fraccion','')):>6} {r.get('chars',0):>5}ch | {t}")
