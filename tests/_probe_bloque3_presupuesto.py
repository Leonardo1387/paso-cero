#!/usr/bin/env python3
"""BLOQUE 3 — probe de PRESUPUESTO DE CHUNKS en la ruta LIVE (router) — $0.

La app corre ESTRATEGIA_RAG=router (NO la ruta hibrida FAISS+BM25+RRF+reranker
que el plan original del handoff asumia). En router NO hay Top-K/reranker pool;
el unico corte que decide que ve Sonnet es search._seleccionar_chunks_para_generador
(Fase B: BREADTH MAX_CHUNKS_GEN=12 + PROFUNDIDAD DECISIVA +6 + PISO SANCION +6).

Este probe mide, para queries multi-articulo, si el CHUNK DECISIVO de baja
superposicion lexica (ej. Art.9 Frac.VII: '>40% ... seis puntos ... sancion
especial') sobrevive hasta el contexto final que ve Sonnet, en dos escenarios:

  (1) PISO $0  : api_key='' => router Haiku devuelve [] (solo coloquial+BM25).
  (2) CARGA PROD (simulada $0): se monkeypatchea _router_haiku para devolver un
      set realista de articulos como lo haria Haiku en prod, INCLUYENDO ruido,
      para reproducir el escenario 'el router agrega muchos articulos' del handoff.

Para cada escenario reporta:
  - pool interleaved del router: posicion del articulo+fraccion decisivos
  - seleccion final (_seleccionar_chunks_para_generador): si el chunk decisivo
    SOBREVIVE y en que etapa entro (breadth / decisivo / piso-sancion).

Decision:
  decisivo SOBREVIVE en ambos escenarios -> presupuesto OK, no hay fix que hacer.
  decisivo CAE bajo carga prod          -> fix global (subir breadth / forzar
                                           fraccion-sancion garantizada).
$0: cero llamadas pagadas. Correr con keys vacias.
"""
import os, sys, json
os.environ["TQDM_DISABLE"] = "1"
os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from router import retriever_router as rr
import search

# --- casos: query, articulo decisivo, regex que identifica la FRACCION decisiva ---
import re
CASOS = {
    "Q7 zona escolar +40% fotomulta": {
        "query": ("Iba a 35 km/h en una zona escolar de 20, una fotomulta me capto "
                  "rebasando mas del 40 por ciento. Que sancion y cuantos puntos?"),
        "art_decisivo": "9",
        # la fraccion decisiva habla de >40% / puntos / sancion especial
        "pat_decisivo": re.compile(r"(40|cuarenta).{0,40}(por\s*ciento|%)|seis\s+puntos|seis\s*\(6\)\s*puntos", re.I),
        # simular lo que Haiku devolveria en prod (muchos articulos): 9 + ruido vial
        "router_prod": ["10", "9", "62", "64", "44", "67"],
    },
    "multi: sin licencia + placas fuera + alcohol": {
        "query": ("No traigo licencia, mis placas son de fuera y ademas me hicieron "
                  "la prueba de alcohol y sali positivo. Me llevan el carro al corralon?"),
        "art_decisivo": "67",
        "pat_decisivo": re.compile(r"remis|deposit|corral", re.I),
        "router_prod": ["52", "44", "62", "67", "64", "9"],
    },
    "multi: celular + sentido contrario + se paso alto": {
        "query": ("Iba usando el celular, me meti en sentido contrario y me pase un alto. "
                  "Que multas me corresponden?"),
        "art_decisivo": "8",
        "pat_decisivo": re.compile(r"sentido\s+contrario|circulaci[oó]n.{0,20}sentido", re.I),
        "router_prod": ["11", "10", "8", "9", "38", "70"],
    },
}


def _art(it):  return str(it.get("chunk", {}).get("articulo", "")).strip()
def _frac(it): return str(it.get("chunk", {}).get("fraccion", "")).strip()
def _txt(it):  return str(it.get("chunk", {}).get("texto", ""))


def _localiza_decisivo(items, art, pat):
    """Devuelve (idx, frac, snippet) del primer chunk del art cuyo texto matchea pat."""
    for i, it in enumerate(items):
        if _art(it) == art and pat.search(_txt(it)):
            return i, _frac(it), _txt(it)[:90].replace("\n", " ")
    # fallback: cualquier chunk del articulo
    for i, it in enumerate(items):
        if _art(it) == art:
            return i, _frac(it), "(art presente pero NINGUN chunk matchea pat decisivo)"
    return None, None, "(articulo AUSENTE del pool)"


rr._cargar()
_orig_haiku = rr._router_haiku

print("=" * 80)
print("BLOQUE 3 — PRESUPUESTO DE CHUNKS (ruta LIVE = router). $0, sin Haiku real.")
print(f"MAX_CHUNKS_GEN={search.MAX_CHUNKS_GEN}  MAX_DECISIVO_EXTRA={search.MAX_DECISIVO_EXTRA}  "
      f"MAX_SANCION_FLOOR={search.MAX_SANCION_FLOOR}")
print("=" * 80)

for nombre, c in CASOS.items():
    q = c["query"]; art = c["art_decisivo"]; pat = c["pat_decisivo"]
    print("\n" + "#" * 80)
    print(f"# {nombre}")
    print(f"#   art decisivo = {art}")

    for escenario, router_arts in (("PISO $0 (sin router)", None),
                                   ("CARGA PROD (router simulado)", c["router_prod"])):
        if router_arts is None:
            rr._router_haiku = _orig_haiku  # api_key='' -> devuelve []
        else:
            rr._router_haiku = lambda query, api_key, _a=router_arts: (
                [a for a in _a if a in rr._BY_ART], "prod-sim")

        items, meta = rr.buscar_con_router(q, api_key="")
        idx_pool, frac_pool, snip_pool = _localiza_decisivo(items, art, pat)

        seleccion = search._seleccionar_chunks_para_generador(items)
        idx_sel, frac_sel, snip_sel = _localiza_decisivo(seleccion, art, pat)

        arts_pool = []
        for it in items:
            a = _art(it)
            if a and a not in arts_pool:
                arts_pool.append(a)

        print(f"\n  --- {escenario} ---")
        print(f"    router={meta.get('articulos_router')} coloquial={meta.get('articulos_coloquial')} "
              f"bm25={meta.get('articulos_bm25_red')}")
        print(f"    pool interleave: {len(items)} chunks | arts={arts_pool}")
        pos_pool = f"pos {idx_pool}" if idx_pool is not None else "AUSENTE"
        print(f"    DECISIVO en POOL  -> {pos_pool}  (frac={frac_pool})  {snip_pool}")
        print(f"    seleccion final  : {len(seleccion)} chunks (lo que ve Sonnet)")
        pos_sel = f"pos {idx_sel}" if idx_sel is not None else "AUSENTE"
        veredicto = "SOBREVIVE ✓" if idx_sel is not None and "matchea" not in snip_sel and "AUSENTE" not in snip_sel else "CAE ✗"
        print(f"    DECISIVO en SELECCION -> {pos_sel}  (frac={frac_sel})  [{veredicto}]")

rr._router_haiku = _orig_haiku
print("\n" + "=" * 80)
print("NOTA: $0 (api_key=''). 'CARGA PROD' monkeypatchea _router_haiku con un set")
print("realista para reproducir 'el router agrega muchos articulos' SIN pagar Haiku.")
