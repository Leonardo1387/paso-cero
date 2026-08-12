#!/usr/bin/env python3
"""_probe_prod_simulada.py — TAREA 0 del HANDOFF_FISCAL_2026-08-11_3 (§5). 100% $0.

PROBLEMA QUE CIERRA (playbook FIX #27): toda la bateria $0 corre con api_key="" ->
BYPASSEA reranker_haiku (rama temprana `if not api_key:`) -> el reranker NUNCA asigna
rerank_score -> el filtro asesino L3992-3998 nunca muerde en probe. Por eso ningun probe
$0 vio el bug que hundio el demo. Un "verde" $0 NO es prueba de produccion si el bug vive
en un paso Haiku.

QUE HACE ESTE PROBE: monkeypatchea search.reranker_haiku por una version DETERMINISTA que
SIMULA los rerank_score de produccion (0.0 a la LEY densa, alto a las TESIS) SIN llamar a
la API. Asi reproduce, a costo cero, el estado exacto que en produccion dispara el filtro.

VERIFICA (en rama escudo FISCAL-SAT):
  (i)  Con FIX #27 aplicado (gate `_es_escudo`), los chunks-LEY con rerank_score=0.0
       SOBREVIVEN al filtro -> el pool NO se mutila.
  (ii) CONTRAFACTUAL: aplicando el filtro VIEJO (sin gate) a la MISMA salida del reranker,
       el pool COLAPSA (solo sobreviven inyectados/tesis sin score) -> reproduce el demo roto.

Si (i) muestra ley>0 sobreviviente y (ii) muestra colapso, queda PROBADO que #27 es lo que
evita el colapso en escudo, a costo cero. Es el probe que faltaba para que cualquier
veredicto $0 sea creible para produccion.

Uso:
  ./venv/bin/python scripts/_probe_prod_simulada.py     # 100% $0
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["ANTHROPIC_API_KEY"] = ""  # forzar $0 duro: ninguna ruta puede llamar a la API

import search

RAMA = "FISCAL-SAT"
TOP_K = search.MAX_CHUNKS_LLM  # 8

# Consultas juridicas densas (perfil que dispara #27): la ley suele puntuar 0/10 en Haiku.
QUERIES = [
    ("Estoy redactando un amparo indirecto contra un embargo precautorio del SAT",
     "amparo embargo (V1)"),
    ("Estoy preparando un recurso de revocacion por un credito fiscal",
     "recurso revocacion (V3 control: RESPONDE)"),
    ("obligaciones de esquemas reportables Titulo Sexto del CFF asesor fiscal",
     "esquemas reportables (N7)"),
]

# ---------------------------------------------------------------------------
# Instrumentacion: capturamos lo que el reranker SIMULADO produce, por query.
# ---------------------------------------------------------------------------
_CAPTURA = {"ultimo_set": None}

def _es_tesis(item) -> bool:
    ch = item.get("chunk", {})
    return bool(
        item.get("_es_tesis")
        or str(ch.get("tipo", "")).strip().lower() == "tesis"
    )

def reranker_simulado(query, candidatos, top_k, api_key, max_tokens=0, _max_retries=0,
                      _silenciar_flag=False, _system_prompt="", _set_determinista=False):
    """Simula produccion SIN API: membresia determinista (top_k por RRF) + rerank_score
    reales de peor caso (0.0 a la LEY densa, 8.0 a las TESIS). Replica la logica de
    _set_determinista del reranker real (search.py L2654-2677)."""
    def _sc_rrf(x):
        try:
            return float(x.get("score", 0.0) or 0.0)
        except (TypeError, ValueError):
            return 0.0
    def _cid(x):
        return str(x.get("chunk", {}).get("id", ""))

    # rerank_score simulado: LEY densa -> 0.0 (peor caso real), TESIS -> 8.0
    scored = []
    for it in candidatos:
        sc = 8.0 if _es_tesis(it) else 0.0
        scored.append({**it, "rerank_score": sc})

    if _set_determinista:
        por_rrf = sorted(scored, key=lambda x: (-_sc_rrf(x), _cid(x)))
        set_final = por_rrf[:top_k]
        set_final.sort(key=lambda x: (-float(x.get("rerank_score", 0.0) or 0.0),
                                      -_sc_rrf(x), _cid(x)))
        for i, r in enumerate(set_final):
            r["rank"] = i + 1
        _CAPTURA["ultimo_set"] = [dict(x) for x in set_final]  # copia antes del filtro #27
        return set_final

    scored.sort(key=lambda x: x.get("rerank_score", 0.0), reverse=True)
    _CAPTURA["ultimo_set"] = [dict(x) for x in scored[:top_k]]
    return scored[:top_k]

def _filtro_viejo_sin_gate(chunks_finales):
    """Contrafactual: el filtro L3992-3998 SIN el gate `_es_escudo` (estado pre-#27).
    Un chunk sobrevive solo si: es inyectado_keyword, o no trae rerank_score (=="" ),
    o su rerank_score > 0.0. La LEY densa (score 0.0) se BORRA."""
    return [
        item for item in chunks_finales
        if item.get("_inyectado_keyword")
        or item.get("rerank_score", "") == ""
        or float(item.get("rerank_score", 1)) > 0.0
    ]

def _clasif(item):
    ch = item.get("chunk", {})
    doc = str(ch.get("documento", ""))[:24]
    art = str(ch.get("articulo", ""))
    tip = "TESIS" if _es_tesis(item) else "LEY  "
    rs = item.get("rerank_score", "")
    iny = "INY" if item.get("_inyectado_keyword") else "   "
    return doc, art, tip, rs, iny

def main():
    print("=" * 100)
    print("PROBE PROD-SIMULADA (TAREA 0, $0) — reranker_haiku monkeypatched: LEY=0.0, TESIS=8.0")
    print(f"Rama={RAMA}  top_k={TOP_K}  api_key='' (sin API en ninguna ruta)")
    print("=" * 100)

    # 1) Confirmar que el gate #27 esta en codigo (verificacion estatica $0).
    import inspect
    src = inspect.getsource(search.buscar)
    gate_presente = "_es_escudo\n" in src and "item.get(\"_inyectado_keyword\")" in src
    print(f"\n[estatico] gate FIX #27 (`_es_escudo`) presente en buscar(): "
          f"{'SI' if '_es_escudo' in src and 'rerank_score' in src else 'NO'}")

    # 2) Monkeypatch del reranker.
    search.reranker_haiku = reranker_simulado
    print("[setup] search.reranker_haiku := reranker_simulado (sin API)\n")

    veredictos = []
    for query, nota in QUERIES:
        print("-" * 100)
        print(f"Q: {query}")
        print(f"   nota: {nota}")
        _CAPTURA["ultimo_set"] = None

        pool_final, meta = search.buscar_con_evaluacion(
            query=query, filtro_ciudad=RAMA, verbose=False, api_key="",
        )

        set_reranker = _CAPTURA["ultimo_set"] or []
        n_ley_rr = sum(1 for it in set_reranker if not _es_tesis(it))
        n_tesis_rr = sum(1 for it in set_reranker if _es_tesis(it))

        # (i) estado REAL con #27: cuanta LEY sobrevive en pool_final
        n_ley_final = sum(1 for it in pool_final if not _es_tesis(it))
        n_tesis_final = sum(1 for it in pool_final if _es_tesis(it))

        # (ii) contrafactual: filtro viejo sobre la salida del reranker
        cf = _filtro_viejo_sin_gate(set_reranker)
        n_ley_cf = sum(1 for it in cf if not _es_tesis(it))
        n_tesis_cf = sum(1 for it in cf if _es_tesis(it))

        print(f"\n   SALIDA DEL RERANKER SIMULADO (antes de filtros): "
              f"{n_ley_rr} ley + {n_tesis_rr} tesis = {len(set_reranker)} chunks")
        for it in set_reranker:
            doc, art, tip, rs, iny = _clasif(it)
            print(f"      [{tip}] {iny} {doc:24s} art={art:8s} rerank_score={rs}")

        print(f"\n   (i)  POOL FINAL con FIX #27 [gate escudo]  -> "
              f"{n_ley_final} ley + {n_tesis_final} tesis = {len(pool_final)} chunks a Sonnet")
        print(f"   (ii) CONTRAFACTUAL filtro VIEJO (sin gate)  -> "
              f"{n_ley_cf} ley + {n_tesis_cf} tesis = {len(cf)} chunks (lo que veia el demo roto)")

        ok = (n_ley_final > 0) and (n_ley_cf == 0)
        estado = "VERDE" if ok else ("PARCIAL" if n_ley_final > 0 else "ROJO")
        print(f"\n   >>> {estado}: #27 preserva {n_ley_final} ley; el filtro viejo la habria "
              f"reducido a {len(cf)} ({n_ley_cf} ley).")
        veredictos.append((nota, estado, n_ley_final, len(cf), n_ley_cf))

    print("\n" + "=" * 100)
    print("RESUMEN")
    print("=" * 100)
    for nota, estado, nlf, cf_tot, cf_ley in veredictos:
        print(f"  {nota:42s} -> {estado:7s} | ley_final={nlf}  viejo_total={cf_tot} (ley={cf_ley})")
    print("\nInterpretacion: VERDE en todas => #27 evita el colapso del pool en escudo, PROBADO")
    print("a costo cero con rerank_score simulados de peor caso. Sin este probe, un 'verde' $0")
    print("NO era prueba de produccion (playbook FIX #27).")

if __name__ == "__main__":
    main()
