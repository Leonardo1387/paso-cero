#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""_probe_global_fusion.py — Diagnostico GLOBAL de FUSION, SIN etiquetas ($0).

A diferencia de _probe_retrieval_global.py (que exige un substring objetivo por
caso, solo viable para 4 casos de distractor), este probe NO necesita saber cual
es el chunk correcto. Mide el patron de FUSION de forma label-free sobre las 24
queries reales del usuario, y ademas SIMULA los 3 fixes candidatos:

  Por cada query mide (todo local, $0, sin Haiku/Sonnet):
    - cuantos hits NO-CERO devuelve BM25 (senal de mismatch lexico: pocos=malo)
    - solape FAISS-top5 vs BM25-top5 (bajo solape => estan "de acuerdo" en poco)
    - si el FAISS #1 y #2 SOBREVIVEN al RRF real (peso BM25 x2) dentro del Top-K=12
      -> si un top de FAISS NO sobrevive, BM25 lo esta hundiendo (el bug)

  Y RE-SIMULA la fusion bajo cada fix:
    FIX A  stemming/accent-fold en el tokenizador BM25 (recupera plural/acentos)
    FIX B  peso BM25 x1 en RRF (en vez de x2)
    FIX C  piso de garantia: FAISS #1-2 siempre entran al Top-K

USO:  venv/bin/python scripts/_probe_global_fusion.py
"""
import sys, re, json
from collections import defaultdict
sys.path.insert(0, ".")
import search
from sentence_transformers import SentenceTransformer
from rank_bm25 import BM25Okapi

TOP_K = 12          # Top-K real de produccion (perfil del usuario)
POOL  = 25          # pool de recuperacion

_MODELO = None
def modelo():
    global _MODELO
    if _MODELO is None:
        _MODELO = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
    return _MODELO

# --- tokenizadores -----------------------------------------------------------
def tok_base(texto):
    # replica EXACTA del search._tokenizar de produccion
    return re.findall(r"\w+", texto.lower())

_ACC = str.maketrans("áéíóúüñ", "aeiouun")
def tok_stem(texto):
    # FIX A simulado: accent-fold + strip de plural/inflexion ligera (es/s)
    out = []
    for w in re.findall(r"\w+", texto.lower().translate(_ACC)):
        if len(w) > 5 and w.endswith("es"):
            w = w[:-2]
        elif len(w) > 4 and w.endswith("s"):
            w = w[:-1]
        out.append(w)
    return out

# --- BM25 con tokenizador arbitrario (sin tocar el cache de produccion) ------
_BM = {}
def bm25_scores(ciudad, regs, tokfn, tag):
    key = (ciudad, tag)
    if key not in _BM:
        corpus = []
        for r in regs:
            base = r.get("texto", "")
            tags = r.get("tags_contextuales", "")
            combo = base + " " + " ".join(tags) if tags else base
            corpus.append(tokfn(combo))
        _BM[key] = BM25Okapi(corpus)
    return _BM[key]

def bm25_ranked(bm, query, tokfn, top_k):
    scores = bm.get_scores(tokfn(query))
    ranked = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)
    return [(pos, float(sc)) for pos, sc in ranked[:top_k] if sc > 0]

def rrf(faiss_r, bm25_r, w_bm25, k=60):
    acc = defaultdict(float)
    for rank, (idx, _) in enumerate(faiss_r, start=1):
        acc[idx] += 1.0 / (k + rank)
    for rank, (idx, _) in enumerate(bm25_r, start=1):
        acc[idx] += w_bm25 / (k + rank)
    return [i for i, _ in sorted(acc.items(), key=lambda x: x[1], reverse=True)]

CASOS = None  # cargado abajo de las baterias del usuario

def cargar_casos():
    q = {}
    ciudad = None
    path = "docs/queries_diagnostico_global_2026-07-07.md"
    for ln in open(path, encoding="utf-8"):
        m = re.match(r"^##\s+([A-ZÁÉÍÓÚÑ\-]+)", ln.strip())
        if m:
            ciudad = m.group(1)
            q[ciudad] = []
            continue
        m2 = re.match(r"^\d+\.\s+(.*)", ln.strip())
        if m2 and ciudad:
            # la query ciudadana es la parte antes de ':' si existe pregunta larga
            q[ciudad].append(m2.group(1).strip())
    return q

def run():
    casos = cargar_casos()
    tot = 0
    hundidos_base = 0     # FAISS#1 NO sobrevive Top-K bajo produccion
    hundidos_fixA = 0
    hundidos_fixB = 0
    bm25_pobre = 0        # BM25 devuelve < 3 hits no-cero
    recuperados_A = 0     # hundido en base pero rescatado por FIX A
    recuperados_B = 0

    for ciudad, queries in casos.items():
        try:
            index, regs, info = search.cargar_indice(ciudad)
        except SystemExit:
            print(f"\n### [{ciudad}] SIN INDICE - se omite")
            continue
        iv = list(range(len(regs)))
        bm_base = bm25_scores(ciudad, regs, tok_base, "base")
        bm_stem = bm25_scores(ciudad, regs, tok_stem, "stem")
        print(f"\n########## {ciudad}  ({len(regs)} chunks) ##########")
        for qi, query in enumerate(queries, 1):
            tot += 1
            faiss_r = search._faiss_search(query, index, regs, iv, POOL, modelo())
            f1 = faiss_r[0][0] if faiss_r else None
            f2 = faiss_r[1][0] if len(faiss_r) > 1 else None
            ftop5 = {i for i, _ in faiss_r[:5]}

            bm_b = bm25_ranked(bm_base, query, tok_base, POOL)
            bm_a = bm25_ranked(bm_stem, query, tok_stem, POOL)
            n_b = len(bm_b)
            n_a = len(bm_a)
            btop5 = {i for i, _ in bm_b[:5]}
            solape = len(ftop5 & btop5)

            # RRF real de produccion (peso BM25 x2)
            topk_base = rrf(faiss_r, bm_b, 2.0)[:TOP_K]
            # FIX A: mismo peso x2 pero BM25 con stemming
            topk_A = rrf(faiss_r, bm_a, 2.0)[:TOP_K]
            # FIX B: peso BM25 x1, BM25 base
            topk_B = rrf(faiss_r, bm_b, 1.0)[:TOP_K]

            surv_base = f1 in topk_base
            surv_A    = f1 in topk_A
            surv_B    = f1 in topk_B

            if n_b < 3:
                bm25_pobre += 1
            if not surv_base:
                hundidos_base += 1
            if not surv_A:
                hundidos_fixA += 1
            if not surv_B:
                hundidos_fixB += 1
            if not surv_base and surv_A:
                recuperados_A += 1
            if not surv_base and surv_B:
                recuperados_B += 1

            flag = "" if surv_base else "  <<< FAISS#1 HUNDIDO por fusion"
            fix = []
            if not surv_base and surv_A: fix.append("rescata-A")
            if not surv_base and surv_B: fix.append("rescata-B")
            fixs = ("  ["+",".join(fix)+"]") if fix else ""
            print(f"  {qi}. bm25hits base={n_b:2d}/stem={n_a:2d}  solapeF/B={solape}  "
                  f"survF1: base={int(surv_base)} A={int(surv_A)} B={int(surv_B)}{flag}{fixs}")
            print(f"      q: {query[:88]}")

    print("\n" + "="*70)
    print(f"RESUMEN GLOBAL ({tot} queries)")
    print(f"  BM25 pobre (<3 hits no-cero):        {bm25_pobre}/{tot}")
    print(f"  FAISS#1 HUNDIDO fuera de Top-{TOP_K} (base): {hundidos_base}/{tot}")
    print(f"  ... aun hundido con FIX A (stem):    {hundidos_fixA}/{tot}   rescatados por A: {recuperados_A}")
    print(f"  ... aun hundido con FIX B (bm25 x1): {hundidos_fixB}/{tot}   rescatados por B: {recuperados_B}")
    print(f"  FIX C (piso FAISS#1-2): rescata TODOS por construccion ({hundidos_base} -> 0)")
    print("="*70)
    print("$0 — retrieval local, sin API.")

if __name__ == "__main__":
    run()
