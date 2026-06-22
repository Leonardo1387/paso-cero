#!/usr/bin/env python3
"""
run_live_7.py — Corre N queries por el camino LIVE EXACTO de la app (Tier 2, paga Sonnet).
================================================================================
Replica hacer_busqueda() de app.py SIN desviarse:
  1. cache_buscar (MISS garantizado: proceso nuevo, RAM vacia, NO se llama inicializar)
  2. _recuperar  -> gate aeropuerto -> router Haiku -> fallback hibrido  (identico a app.py)
  3. generar_respuesta (Claude Sonnet) + guardrail + format-enforcer + anota-pesos-federal
NO genera TTS. NO escribe al cache (no contamina; corre todo fresco cada vez).

Lee las queries de tests/queries_live.json. Imprime un reporte compacto a stdout
y un reporte COMPLETO a tests/reporte_live_7.txt.

Uso:
  ./venv/bin/python tests/run_live_7.py
"""
import os, sys, json, time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# .env -> ANTHROPIC_API_KEY (igual que app.py)
try:
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / ".env", override=True)
except ImportError:
    pass

API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
if not API_KEY:
    print("ERROR: ANTHROPIC_API_KEY vacia. Revisa .env"); sys.exit(1)

import search as search_mod  # noqa
ESTRATEGIA_RAG = os.environ.get("ESTRATEGIA_RAG", "router").strip().lower()


def _recuperar(query, ciudad, top_k=5):
    """COPIA VERBATIM del despachador de app.py (gate aeropuerto -> router -> fallback)."""
    aero_fired = False
    try:
        from router import aeropuerto as _aero
        if ciudad and ciudad.strip().upper().startswith("CARRETERAS-FEDERAL") \
           and _aero.gate(query) and _aero.existe():
            aero_fired = True
            chunks, meta = _aero.recuperar_aumentado(query, api_key=API_KEY, ciudad=ciudad, top_k=top_k)
            return chunks, meta, aero_fired
    except Exception as e:
        print(f"  [despachador] aeropuerto fallo ({type(e).__name__}: {e}); sigo flujo normal")

    if ESTRATEGIA_RAG == "router":
        try:
            from router import retriever_router
            chunks, meta = retriever_router.buscar_con_router(query, api_key=API_KEY, ciudad=ciudad)
            if chunks:
                return chunks, meta, aero_fired
        except Exception as e:
            print(f"  [despachador] router fallo ({type(e).__name__}: {e}); fallback a hibrido")
    chunks, meta = search_mod.buscar_con_evaluacion(
        query=query, top_k=top_k, filtro_ciudad=ciudad, verbose=False, api_key=API_KEY)
    return chunks, meta, aero_fired


def correr_una(query, ciudad):
    t0 = time.time()
    # 1 — cache (MISS garantizado en proceso nuevo, igual que arranque de app)
    hit = search_mod.cache_buscar(query, ciudad)
    if hit:
        return {"cache_hit": True, "query": query, "ciudad": ciudad,
                "respuesta": hit["entrada"]["respuesta"]}
    # 2 — recuperacion LIVE
    chunks, meta, aero = _recuperar(query, ciudad, top_k=5)
    # 3 — generacion Sonnet
    respuesta, uso = search_mod.generar_respuesta(
        query=query, chunks=chunks, api_key=API_KEY,
        modelo_llm="claude-sonnet-4-6", meta_loop=meta)
    dt = round(time.time() - t0, 1)
    top = []
    for c in chunks[:6]:
        ch = c.get("chunk", {})
        top.append({"art": ch.get("articulo"), "frac": ch.get("fraccion", ""),
                    "score": c.get("rerank_score"), "router": c.get("_router")})
    return {
        "cache_hit": False, "query": query, "ciudad": ciudad, "aero_gate": aero,
        "estrategia": meta.get("estrategia"), "ciudad_meta": meta.get("ciudad"),
        "arts_router": meta.get("articulos_router"),
        "arts_coloquial": meta.get("articulos_coloquial"),
        "arts_bm25": meta.get("articulos_bm25_red"),
        "arts_final": meta.get("articulos_final"),
        "razon_router": meta.get("razon_router"),
        "n_chunks": meta.get("n_chunks", len(chunks)),
        "top": top, "respuesta": respuesta,
        "guardrail": uso.get("guardrail_interceptado", False),
        "guardrail_razon": uso.get("guardrail_razon", ""),
        "correccion_det": uso.get("correccion_determinista", False),
        "in_tok": uso.get("input_tokens", 0), "out_tok": uso.get("output_tokens", 0),
        "costo": uso.get("costo_usd", 0.0), "seg": dt,
    }


def main():
    qfile = BASE_DIR / "tests" / "queries_live.json"
    data = json.loads(qfile.read_text(encoding="utf-8"))
    queries = data["queries"]
    print(f"=== RUN LIVE — {len(queries)} queries | estrategia={ESTRATEGIA_RAG} ===\n")

    resultados, costo_total = [], 0.0
    rep_full = []
    for i, item in enumerate(queries, 1):
        q, ciudad = item["q"], item.get("ciudad", "")
        print(f"[{i}/{len(queries)}] ({ciudad or 'CDMX'}) {q[:70]}")
        try:
            r = correr_una(q, ciudad)
        except Exception as e:
            import traceback
            print(f"   !! EXCEPCION: {type(e).__name__}: {e}")
            traceback.print_exc()
            continue
        resultados.append(r)
        costo_total += r.get("costo", 0.0)

        # ---- stdout compacto ----
        if r.get("cache_hit"):
            print("   [CACHE HIT — inesperado]")
        else:
            ar = r["arts_router"]; ac = r["arts_coloquial"]; af = r["arts_final"]
            print(f"   aero_gate={r['aero_gate']} estrat={r['estrategia']} ciudad_meta={r['ciudad_meta']}")
            print(f"   router={ar} coloquial={ac} final={af}")
            top_s = " ".join(f"{t['art']}/{t['frac']}({t['score']})" for t in r["top"])
            print(f"   TOP: {top_s}")
            print(f"   guardrail={r['guardrail']} {r['guardrail_razon']} | corr_det={r['correccion_det']} | {r['in_tok']}+{r['out_tok']}tok ${r['costo']:.4f} {r['seg']}s")
        print("   --- RESPUESTA ---")
        print("   " + (r["respuesta"] or "").replace("\n", "\n   "))
        print()

        # ---- reporte completo ----
        rep_full.append(f"{'='*78}\n[{i}] CIUDAD={ciudad}  QUERY: {q}\n{'-'*78}")
        rep_full.append(json.dumps({k: v for k, v in r.items() if k != "respuesta"},
                                   ensure_ascii=False, indent=2))
        rep_full.append("\nRESPUESTA:\n" + (r.get("respuesta") or ""))
        rep_full.append("")

    print(f"\n=== COSTO TOTAL Sonnet: ${costo_total:.4f} USD  ({len(resultados)} queries) ===")
    out = BASE_DIR / "tests" / "reporte_live_7.txt"
    out.write_text("\n".join(rep_full) + f"\n\nCOSTO TOTAL: ${costo_total:.4f}\n", encoding="utf-8")
    print(f"Reporte completo -> {out}")


if __name__ == "__main__":
    main()
