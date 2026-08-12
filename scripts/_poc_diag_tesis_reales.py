#!/usr/bin/env python3
"""_poc_diag_tesis_reales.py — $0. Diagnostica por que las tesis correctas no llegan
al usuario en 3 queries REALES que fallaron en Streamlit. Para cada query:
  1. Corre _recuperar_tesis_juris (los 6 candidatos-tesis que el pipeline recupera).
  2. Imprime clave/rubro/doc de cada tesis recuperada + su rank.
  3. Busca si algun termino-objetivo aparece en el texto de las tesis recuperadas.
Aisla: target en top-6? en top-2 (CUOTA)? o ni se recupera (bottleneck = indice juris).
NO gasta API (embeddings locales). No toca prod.
"""
import os, sys, unicodedata
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.environ["ANTHROPIC_API_KEY"] = ""
import search

def norm(s):
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()

CASOS = [
    {"rama": "FISCAL-SAT",
     "q": "materialidad de las operaciones pruebas para desvirtuar presuncion articulo 69-B EFO deducciones recurso de revocacion",
     "target": "materialidad"},
    {"rama": "FISCAL-SAT",
     "q": "embargo precautorio de cuentas bancarias visita domiciliaria excepcionalidad proporcionalidad amparo indirecto",
     "target": "embargo precautorio"},
    {"rama": "COMEX",
     "q": "causales de cancelacion Certificacion IVA IEPS Anexo 24 maquiladora retornos fuera de tiempo programa de fomento",
     "target": "anexo 24"},
]

for caso in CASOS:
    print("\n" + "="*100)
    print(f"RAMA={caso['rama']}  TARGET='{caso['target']}'")
    print(f"Q: {caso['q'][:90]}...")
    print("-"*100)
    tesis = search._recuperar_tesis_juris(caso["rama"], caso["q"])
    if not tesis:
        print("  !! _recuperar_tesis_juris devolvio [] (rama sin indice o fallo)")
        continue
    tgt = norm(caso["target"])
    hit_rank = None
    for t in tesis:
        reg = t["chunk"]
        clave = reg.get("clave", reg.get("clave_tesis", ""))
        doc = reg.get("documento", "")[:40]
        txt = norm(reg.get("texto", ""))
        rubro = reg.get("rubro", "")[:60]
        marca = ""
        if tgt in txt or tgt in norm(rubro) or tgt in norm(doc):
            marca = "  <== TARGET"
            if hit_rank is None:
                hit_rank = t["rank"]
        cuota = " [dentro CUOTA_TESIS=2]" if t["rank"] <= 2 else ""
        print(f"  tesis#{t['rank']}{cuota}  score={t['score']:.4f}  clave={clave!r}  doc={doc!r}")
        print(f"           rubro={rubro!r}{marca}")
    print("-"*100)
    if hit_rank is None:
        print(f"  VEREDICTO: TARGET NO se recupera ni en top-6 tesis -> cuello = recuperacion del indice juris")
    elif hit_rank <= 2:
        print(f"  VEREDICTO: TARGET en tesis#{hit_rank} (dentro de CUOTA) -> deberia llegar; revisar reranker/generador")
    else:
        print(f"  VEREDICTO: TARGET en tesis#{hit_rank} pero CUOTA_TESIS=2 lo corta -> subir CUOTA o mejorar orden")
print("\n" + "="*100)
