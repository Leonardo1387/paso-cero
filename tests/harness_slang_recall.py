#!/usr/bin/env python3
"""
harness_slang_recall.py — NIVEL 0 del HANDOFF_DIAGNOSTICO_2026-08-07_21.
INSTRUMENTO DE MEDICION recall@12, $0 (ANTHROPIC_API_KEY="" -> camino determinista,
NO Sonnet, NO Haiku). Mide si el banco de slang por rama (tests/banco_slang.json)
recupera el articulado gold. Es el numero defendible que prueba si un fix es GLOBAL
(correr antes y despues del re-chunk jerarquico).

Un HIT = algun chunk del top-K recuperado contiene (norm NFKD, sin acentos) alguna
huella-texto gold. El gold es huella de TEXTO del cuerpo del articulo (NO el label
'articulo'), asi el numero es estable aunque el re-chunk cambie las etiquetas.

Correr (desde la raiz del repo):
    ANTHROPIC_API_KEY="" venv/bin/python tests/harness_slang_recall.py
Opcional guardar baseline: agrega  --tag baseline_prefix   (escribe tests/_recall_<tag>.json)
"""
import os, sys, json, unicodedata, time

ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.environ["ANTHROPIC_API_KEY"] = ""   # fuerza camino $0 determinista

TOP_K = 12
BANCO = os.path.join(ROOT, "tests", "banco_slang.json")


def norm(s):
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def chunk_reg(item):
    # buscar_con_evaluacion devuelve items {"chunk": reg, "rerank_score":...}
    if isinstance(item, dict) and "chunk" in item:
        return item["chunk"]
    return item


def main():
    tag = None
    if "--tag" in sys.argv:
        tag = sys.argv[sys.argv.index("--tag") + 1]

    import search
    banco = json.load(open(BANCO))

    resultados = []
    por_rama = {}
    for rama, items in banco.items():
        if rama == "_meta":
            continue
        hits = 0
        for it in items:
            q = it["slang"]
            gold_doc = norm(it["gold_doc"])
            huellas = [norm(h) for h in it["huellas"]]
            try:
                chunks, meta = search.buscar_con_evaluacion(
                    q, top_k=TOP_K, filtro_ciudad=rama, api_key="")
            except Exception as e:
                resultados.append((rama, it["concepto"], "ERROR", str(e)[:80], []))
                continue
            top = chunks[:TOP_K]
            hit = False
            pos = None
            docs_top = []
            for rank, item in enumerate(top, 1):
                reg = chunk_reg(item)
                doc = norm(reg.get("documento", ""))
                txt = norm(reg.get("texto", ""))
                docs_top.append(reg.get("documento", "")[:22])
                if gold_doc in doc and any(h in txt for h in huellas):
                    hit = True
                    pos = rank
                    break
            if hit:
                hits += 1
            resultados.append((rama, it["concepto"], "HIT" if hit else "MISS", pos, docs_top))
        por_rama[rama] = (hits, len(items))

    # reporte
    print("\n" + "=" * 78)
    print(f"NIVEL 0 — RECALL@{TOP_K} POR SLANG (baseline $0, camino determinista)")
    print("=" * 78)
    ancho = max(len(c) for _, c, *_ in resultados)
    for rama, concepto, estado, pos, docs in resultados:
        marca = {"HIT": f"HIT @#{pos}", "MISS": "MISS", "ERROR": "ERROR"}[estado]
        extra = "" if estado == "HIT" else "  top:" + ",".join(str(d) for d in docs[:6])
        print(f"  [{marca:9s}] {rama:11s} {concepto:{ancho}s}{extra}")

    print("\n" + "-" * 78)
    tot_hit = tot_n = 0
    for rama, (h, n) in por_rama.items():
        tot_hit += h; tot_n += n
        pct = 100.0 * h / n if n else 0
        print(f"  {rama:12s} recall@{TOP_K} = {h}/{n}  ({pct:5.1f}%)")
    pct_g = 100.0 * tot_hit / tot_n if tot_n else 0
    print("-" * 78)
    print(f"  GLOBAL       recall@{TOP_K} = {tot_hit}/{tot_n}  ({pct_g:5.1f}%)")
    print("=" * 78)

    if tag:
        out = os.path.join(ROOT, "tests", f"_recall_{tag}.json")
        json.dump({
            "tag": tag, "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
            "top_k": TOP_K, "global": [tot_hit, tot_n],
            "por_rama": {r: list(v) for r, v in por_rama.items()},
            "detalle": [[r, c, e, p] for r, c, e, p, _ in resultados],
        }, open(out, "w"), ensure_ascii=False, indent=2)
        print(f"snapshot guardado: {out}")


if __name__ == "__main__":
    main()
