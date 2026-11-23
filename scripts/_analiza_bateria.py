#!/usr/bin/env python3
"""Clasifica respuestas de una batería prod (GREEN/PARCIAL/GAP) + costo total. $0.

Uso:  python3 _analiza_bateria.py <prefijo> <N> [rama1,tema1 rama2,tema2 ...]
  ej: python3 _analiza_bateria.py /tmp/boardy_q 10 \
        CORPORATIVO:establecer-filial COMEX:padron-importadores ...
  (los temas son opcionales; si se pasan debe haber exactamente N)

CLASIFICACIÓN (heurística — el veredicto final es LECTURA MANUAL de los GAP/PARCIAL):
  GAP     = respuesta arranca con el fallback "me falta información para confirmártelo"
            o contiene >=2 marcadores de no-cobertura.
  PARCIAL = 1 marcador de no-cobertura.
  GREEN   = sin marcadores.
PITFALL CRÍTICO (descubierto 2026-11-23): un "GAP" de esta clasificación NO implica hueco
de corpus — puede ser RANKING (el doc SÍ está indexado pero no subió al top-K). SIEMPRE
confirmar con `corpus_dedup.py <RAMA>` (chunks por doc) ANTES de decidir un APPEND.
Decline con doc indexado = ranking; decline con doc ausente/truncado (chunks anormalmente
bajos vs hermanos) = corpus.
"""
import json, re, os, sys

MARKERS_NOCUBRE = [
    "no contienen", "no contiene", "no consta", "no está", "no se encuentra",
    "no puedo afirmar", "me falta información", "fuera del alcance",
    "no incluye", "no hay fragmentos", "sin cobertura", "no cubre",
]
FALLBACK = "me falta información para confirmártelo con total certeza"
RE_CITAS = (r"Art\.?\s*[\w\-\.]+(?:,\s*Frac\.?\s*[\w]+)?|NOM-\d+[\w\-]*|CPEUM[- ]?\d+"
            r"|RGCE[\w\-\. ]*|LISR|LIVA|LFT\b|LGSM|LFPC|LFPPI|Ley Aduanera|T-MEC|IMMEX|NEEC")

prefijo, n = sys.argv[1], int(sys.argv[2])
temas = [a.split(":", 1) for a in sys.argv[3:]] if len(sys.argv) > 3 else [("?", "?")] * n
assert len(temas) == n, f"se esperan {n} temas, pasaron {len(temas)}"

total, cuentas = 0.0, {"GREEN": 0, "PARCIAL": 0, "GAP": 0, "MISSING": 0}
pendientes = []
print(f"{'Q':<3}{'CLASE':<9}{'RAMA':<13}{'iter':<5}{'costo':<8}{'len':<6}CITAS")
print("-" * 108)
for i in range(1, n + 1):
    rama, tema = temas[i - 1]
    p = f"{prefijo}{i}.json"
    if not os.path.exists(p):
        cuentas["MISSING"] += 1
        print(f"{i:<3}{'MISSING':<9}{rama:<13}—       —        —     {p} no existe")
        pendientes.append(("MISSING", i, rama, tema))
        continue
    d = json.load(open(p))
    r = d.get("respuesta", "")
    fb = FALLBACK in r[:200]
    hits = [m for m in MARKERS_NOCUBRE if m in r]
    citas = sorted(set(re.findall(RE_CITAS, r)))
    cls = "GAP" if (fb or len(hits) >= 2) else ("PARCIAL" if hits else "GREEN")
    cost = d.get("costo_usd") or 0
    total += cost
    cuentas[cls] += 1
    print(f"{i:<3}{cls:<9}{rama:<13}{str(d.get('iteraciones')):<5}{cost:<8.4f}{len(r):<6}"
          f"{', '.join(citas[:6])}")
    if hits:
        print(f"    └─ marcadores no-cobertura: {'; '.join(hits)}")
    if cls in ("GAP", "PARCIAL"):
        pendientes.append((cls, i, rama, tema))

print("-" * 108)
print(f"TOTAL: {cuentas['GREEN']} GREEN | {cuentas['PARCIAL']} PARCIAL | {cuentas['GAP']} GAP"
      f" | {cuentas['MISSING']} MISSING | costo ${total:.4f}")
if pendientes:
    print("\nPRIORIZAR (confirmar ranking-vs-corpus con corpus_dedup.py ANTES de APPEND):")
    for cls, i, rama, tema in pendientes:
        print(f"  [{cls}] Q{i} {rama}: {tema}")
