# -*- coding: utf-8 -*-
"""Efecto REAL del boost sobre el ranking RRF (handoff #11 §6c). $0: FAISS+BM25
locales + RRF, SIN Haiku/Sonnet. Compara top-K RRF con boost OFF vs ON y mide
cuántos chunks del doc nombrado suben al top-12.
Uso: venv/bin/python scripts/_probe_boost_efecto_rrf.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import search as S
from router import documentos_nombrados as dn

TOPK = 12

CASOS = [
    ("FISCAL-SAT", "Con base en la Ley del Impuesto al Valor Agregado y su Reglamento, requisitos de la devolución de IVA saldo a favor", ["Ley_IVA", "Reglamento_LIVA"]),
    ("COMEX", "Con base en la Ley Aduanera y su Reglamento, plazo del PAMA y liberación de mercancía embargada por subvaluación", ["Ley_Aduanera", "Reglamento_Ley_Aduanera"]),
]

for rama, query, docs_interes in CASOS:
    print("=" * 72)
    print(f"[{rama}] {query[:60]}...")
    index, registros, info = S.cargar_indice(rama)
    modelo = S._get_modelo(info.get("modelo_embedding", S.EMBEDDING_MODEL))
    indices_validos = [i for i, r in enumerate(registros)
                       if r.get("ciudad", "").strip().upper() == rama
                       and r.get("sensitivity", "interno") in {"publico", "interno", ""}]
    if not indices_validos:  # algunas ramas no marcan ciudad==rama
        indices_validos = list(range(len(registros)))
    k_pool = S.RERANKER_POOL * 3
    peso = S._peso_bm25_para(rama)

    faiss_esp = S._faiss_search(query, index, registros, indices_validos, k_pool, modelo)
    bm25_esp  = S._bm25_search(query, registros, indices_validos, k_pool)

    # OFF
    rrf_off = S._rrf_fusion_multi([faiss_esp], [bm25_esp], peso_bm25=peso)
    # ON: listas restringidas al doc nombrado
    docs_boost = dn.detectar_docs_nombrados(query, rama)
    idx_boost = [i for i in indices_validos if dn.doc_coincide(registros[i].get("documento", ""), docs_boost)]
    faiss_b = S._faiss_search(query, index, registros, idx_boost, k_pool, modelo)
    bm25_b  = S._bm25_search(query, registros, idx_boost, k_pool)
    rrf_on  = S._rrf_fusion_multi([faiss_esp, faiss_b], [bm25_esp, bm25_b], peso_bm25=peso)

    def cuenta_top(rrf):
        top = [idx for idx, _ in rrf[:TOPK]]
        return sum(1 for i in top if registros[i].get("documento", "") in docs_interes)

    off_n = cuenta_top(rrf_off)
    on_n  = cuenta_top(rrf_on)
    print(f"  docs_boost={sorted(docs_boost)}  idx_boost={len(idx_boost)}")
    print(f"  chunks de {docs_interes} en top-{TOPK}:  OFF={off_n}  ON={on_n}  -> delta={on_n-off_n:+d}")
    # rank del primer chunk del doc nombrado
    def primer_rank(rrf):
        for r, (idx, _) in enumerate(rrf, 1):
            if registros[idx].get("documento", "") in docs_interes:
                return r
        return None
    print(f"  primer rank del doc nombrado:  OFF={primer_rank(rrf_off)}  ON={primer_rank(rrf_on)}")
    print(f"  {'SUBIÓ ✔' if on_n >= off_n and on_n > 0 else 'revisar'}")
print("=" * 72)
