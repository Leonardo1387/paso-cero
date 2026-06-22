#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verificador $0 contra corpus. Extrae el TEXTO LITERAL de un articulo del
reglamento indexado. Sin LLM, sin tokens de API.

Uso:
  python scripts/ver_articulo.py cdmx 67          -> texto del Art.67 CDMX
  python scripts/ver_articulo.py federal 74        -> texto del Art.74 federal
  python scripts/ver_articulo.py cdmx 30 44 67     -> varios articulos
  python scripts/ver_articulo.py cdmx --buscar "doble fila"  -> grep semantico
"""
import json, os, re, sys

RAIZ = "/home/leoncio13_/code/paso-cero"
FUENTES = {
    "cdmx": os.path.join(RAIZ, "07-index/embeddings/metadata.json"),
    "federal": os.path.join(RAIZ, "07-index/CARRETERAS-FEDERAL/metadata.json"),
}

def cargar(reg):
    return json.load(open(FUENTES[reg], encoding="utf-8"))

def art_num(v):
    """Normaliza el campo 'articulo' a numero int, o None."""
    if v is None:
        return None
    m = re.search(r"(\d{1,3})", str(v))
    return int(m.group(1)) if m else None

def mostrar_articulo(reg, num):
    chunks = cargar(reg)
    num = int(num)
    hits = [c for c in chunks if art_num(c.get("articulo")) == num]
    print(f"\n{'='*92}\n{reg.upper()}  ART. {num}   ({len(hits)} chunk(s))\n{'='*92}")
    if not hits:
        # fallback: buscar el numero dentro del texto
        alt = [c for c in chunks if re.search(rf"[Aa]rt[ií]?culo?\.?\s*{num}\b", c.get('texto',''))]
        if alt:
            print(f"(sin chunk con articulo=={num}; {len(alt)} chunk(s) lo mencionan en texto)")
            for c in alt[:3]:
                print(f"\n--- chunk id={c.get('id')} articulo_campo={c.get('articulo')!r} ---")
                print(c.get("texto","")[:1400])
        else:
            print("NO ENCONTRADO en el corpus (ni por campo ni por texto).")
        return
    for c in sorted(hits, key=lambda x: x.get("num_chunk", 0)):
        print(f"\n--- chunk id={c.get('id')}  frac={c.get('fraccion')!r}  cap={c.get('capitulo')!r} ---")
        print(c.get("texto","").strip())

def buscar(reg, frase):
    chunks = cargar(reg)
    fl = frase.lower()
    hits = [c for c in chunks if fl in c.get("texto","").lower()]
    print(f"\n{'='*92}\n{reg.upper()}  BUSQUEDA: {frase!r}   ({len(hits)} chunk(s))\n{'='*92}")
    for c in hits[:6]:
        t = c.get("texto","")
        idx = t.lower().find(fl)
        ini = max(0, idx-200); fin = min(len(t), idx+400)
        print(f"\n--- id={c.get('id')} art={c.get('articulo')!r} frac={c.get('fraccion')!r} ---")
        print("..." + t[ini:fin].strip() + "...")

if __name__ == "__main__":
    reg = sys.argv[1].lower()
    if reg not in FUENTES:
        print("reglamento debe ser 'cdmx' o 'federal'"); sys.exit(1)
    if len(sys.argv) >= 3 and sys.argv[2] == "--buscar":
        buscar(reg, " ".join(sys.argv[3:]))
    else:
        for a in sys.argv[2:]:
            mostrar_articulo(reg, a)
