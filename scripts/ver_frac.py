#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extractor COMPACTO $0: imprime solo el texto de un (reglamento, articulo, fraccion)
recortado, para verificar claims sin volcar todo el corpus.
Edita la lista PEDIDOS y corre. Sin LLM."""
import json, os, re

RAIZ = "/home/leoncio13_/code/paso-cero"
FUENTES = {
    "cdmx": os.path.join(RAIZ, "07-index/embeddings/metadata.json"),
    "federal": os.path.join(RAIZ, "07-index/CARRETERAS-FEDERAL/metadata.json"),
}
CACHE = {}
def cargar(reg):
    if reg not in CACHE:
        CACHE[reg] = json.load(open(FUENTES[reg], encoding="utf-8"))
    return CACHE[reg]

def art_num(v):
    if v is None: return None
    m = re.search(r"(\d{1,3})", str(v))
    return int(m.group(1)) if m else None

def frac_match(campo, frac):
    if frac is None: return True
    return str(campo or "").strip().upper() == frac.strip().upper()

def snippet(reg, art, frac=None, busca=None, maxlen=600):
    chunks = cargar(reg)
    hits = [c for c in chunks if art_num(c.get("articulo")) == int(art) and frac_match(c.get("fraccion"), frac)]
    print(f"\n{'─'*88}\n{reg.upper()} Art.{art}" + (f" Frac.{frac}" if frac else "") + (f"  /buscar={busca!r}" if busca else "") + f"  ({len(hits)} chunk)")
    for c in hits:
        t = c.get("texto","").strip()
        if busca:
            i = t.lower().find(busca.lower())
            if i >= 0:
                t = "..." + t[max(0,i-150):i+350].strip() + "..."
            else:
                t = "[no contiene '%s'] " % busca + t[:maxlen]
        else:
            # quitar el preambulo repetido "Artículo N.- Artículo N.-"
            t = re.sub(r"Art[ií]culo\s+\d+\.-\s*", "", t)
            t = t[:maxlen]
        print(f"  · {t}")

# (reglamento, articulo, fraccion|None, busca|None)
PEDIDOS = [
    # #5 doble fila / zona pasaje
    ("cdmx", 30, "VII", None),
    ("cdmx", 30, "XII", None),
    ("cdmx", 67, "II", None),
    # #7 licencia digital
    ("cdmx", 44, "I", "digital"),
    ("cdmx", 44, "I", None),
    # #9 placas foraneas
    ("cdmx", 67, "IV", None),
    ("cdmx", 62, None, None),
    # #12/#13 matricula extranjera
    ("cdmx", 45, "V", None),
    # #16 juez civico
    ("cdmx", 56, None, "Juez"),
    # #3 federal corralon Art.74
    ("federal", 74, None, None),
    ("federal", 81, "II", None),
    # #1 federal celular Art.95
    ("federal", 95, None, "comunic"),
    # #22 federal custodia
    ("federal", 209, None, None),
]
if __name__ == "__main__":
    for p in PEDIDOS:
        snippet(*p)
