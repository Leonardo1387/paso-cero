# -*- coding: utf-8 -*-
# Grep-verificador $0 para curar lexico_coloquial de CUERNAVACA.
# Mapea cada termino coloquial al ARTICULO contenedor en fuente_norm.txt.
import re, json

TXT = "07-index/CUERNAVACA/fuente_norm.txt"
lines = open(TXT, encoding="utf-8").read().split("\n")
art_re = re.compile(r"^\s*ART[IÍ]CULO\s+(\d+)", re.IGNORECASE)
bounds = [(i, int(m.group(1))) for i, l in enumerate(lines) if (m := art_re.match(l))]
print(f"Total lineas={len(lines)} | headers ARTICULO detectados={len(bounds)}")
print("primeros arts:", [n for _, n in bounds[:12]])
print("ultimos arts:", [n for _, n in bounds[-6:]])

def art_of(ln):
    cur = "?"
    for i, num in bounds:
        if i <= ln:
            cur = num
        else:
            break
    return cur

# Terminos sustantivos de transito a localizar (concepto -> lista de regex)
PATTERNS = {
    "alcohol/ebriedad": [r"ebriedad", r"alcoh", r"gramos de alcohol", r"aliento"],
    "cinturon": [r"cintur[oó]n"],
    "casco/moto": [r"casco", r"motocicl"],
    "distraccion/celular": [r"celular", r"tel[eé]fono", r"aud[ií]fono", r"distra"],
    "velocidad": [r"velocidad", r"kil[oó]metros por hora", r"zona escolar"],
    "licencia": [r"licencia"],
    "corralon/grua/deposito": [r"corral[oó]n", r"gr[uú]a", r"dep[oó]sito", r"arrastre", r"remolqu"],
    "estacionar": [r"estacionar", r"estacionamiento", r"doble fila"],
    "placas": [r"\bplaca"],
    "semaforo/alto": [r"sem[aá]foro", r"luz roja", r"se[nñ]al de alto", r"crucero"],
    "multa/tabulador/cuotas": [r"tabulador", r"cuotas", r"sanci[oó]n", r"UMA", r"salario m[ií]nimo"],
    "peaton": [r"peat[oó]n", r"peatonal"],
}

for concepto, pats in PATTERNS.items():
    print(f"\n=== {concepto} ===")
    for pat in pats:
        rx = re.compile(pat, re.IGNORECASE)
        hits = []
        for i, l in enumerate(lines):
            if rx.search(l):
                hits.append((art_of(i), i, l.strip()[:90]))
        arts = sorted({h[0] for h in hits}, key=lambda x: (x == "?", int(x) if str(x).isdigit() else 0))
        print(f"  [{pat}] n={len(hits)} arts={arts[:12]}")
        for a, i, snip in hits[:2]:
            print(f"       Art.{a} L{i}: {snip}")
