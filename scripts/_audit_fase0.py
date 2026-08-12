#!/usr/bin/env python3
"""
_audit_fase0.py — Auditoría FASE 0 de la SPEC maestra (§7). $0: SOLO lee metadata.

Contrasta, por documento, la estructura real del texto vs las 3 fuentes de `articulo`
que hoy coexisten en cada chunk:
  (a) campo plano `articulo`  (lo que FIX-B repara y lo que ve Sonnet, search.py L4131)
  (b) la línea `Articulo:` embebida en `contexto_global`  (campo SOMBRA, no reparado)
  (c) lo detectado del texto por detectar_articulo()  (verdad estructural)
+ cobertura de campos de jerarquía §2 y sanidad de tags/tipo_documento (§7 H2/H3).

Uso:
  venv/bin/python scripts/_audit_fase0.py                 # docs por defecto (§7)
  venv/bin/python scripts/_audit_fase0.py COMEX:Ley_Aduanera FISCAL-SAT:Ley_ISR
"""
import json, re, sys, os, collections

BASE = "/home/leoncio13_/code/paso-cero/07-index"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.fix_b_repoblar_articulo import detectar_articulo  # noqa: E402

DEFAULT = [
    "COMEX:Ley_Aduanera", "COMEX:Reglamento_Ley_Aduanera", "COMEX:Anexo1delasRGCEpara2026",
    "FISCAL-SAT:Ley_ISR", "FISCAL-SAT:Reglamento_CFF",
]


def cg_articulo(cg):
    m = re.search(r"Articulo:\s*([^\n]*)", cg or "")
    return m.group(1).strip() if m else ""


def auditar(rama, doc):
    data = json.load(open(f"{BASE}/{rama}/metadata.json", encoding="utf-8"))
    ch = [d for d in data if d.get("documento") == doc]
    ch.sort(key=lambda d: int(d.get("num_chunk", 0)))
    n = len(ch)
    if not n:
        print(f"[{rama}] {doc}: 0 chunks (¿nombre correcto?)"); return
    flat_vs_cg = flat_vs_det = det_none = 0
    cap = sum(1 for d in ch if str(d.get("capitulo", "")).strip())
    frac = sum(1 for d in ch if str(d.get("fraccion", "")).strip())
    for d in ch:
        flat = str(d.get("articulo", "")).strip().rstrip(".")
        cg = cg_articulo(d.get("contexto_global", "")).rstrip(".")
        det = detectar_articulo(d.get("texto", ""))
        if det is None:
            det_none += 1
        else:
            if flat != det.strip().rstrip("."):
                flat_vs_det += 1
        if flat != cg:
            flat_vs_cg += 1
    tags = collections.Counter(str(d.get("tags", "")) for d in ch)
    tdoc = collections.Counter(str(d.get("tipo_documento", "")) for d in ch)
    print("=" * 66)
    print(f"[{rama}] {doc}  ({n} chunks)")
    print(f"  H1 flat(articulo) vs detectado-en-texto: {flat_vs_det}/{n}  "
          f"(0=FIX-B efectivo)")
    print(f"  H1 flat vs contexto_global(SOMBRA):      {flat_vs_cg}/{n} "
          f"({100*flat_vs_cg//n}%)  det=None:{det_none}/{n}")
    print(f"  H2 capitulo lleno:{cap}/{n}  fraccion llena:{frac}/{n}")
    print(f"  H3 tags:{dict(tags)}  tipo_documento:{dict(tdoc)}")


if __name__ == "__main__":
    objetivos = sys.argv[1:] or DEFAULT
    for o in objetivos:
        rama, doc = o.split(":", 1)
        auditar(rama, doc)
