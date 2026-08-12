#!/usr/bin/env python3
"""
_fix_sict_prefix.py — Parche $0 (sin re-embeder) para el bug del prefijo SICT-.
================================================================================
CAUSA RAIZ: _recorte_sict.py elimina el preambulo "REGLAMENTO INTERIOR", por lo
que el norm recortado empieza en "ARTICULO 3". El detector _es_sict() de
_preprocess_noms.py buscaba "REGLAMENTO INTERIOR" en los primeros 8000 chars y
devolvia False -> los 188 chunks del SICT cayeron en la rama v2 SIN el rename,
quedando articulo="24" (colisiona con Art.24 federal en el agrupador del generador).

FIX aplicado en 2 lugares:
  1. _preprocess_noms._es_sict robustecido (builds futuros) — hecho por patch aparte.
  2. Este script parcha el build EXISTENTE (07-index + chunks_index + chunk files):
     articulo "N" -> "SICT-N" y contexto_global "Articulo: N" -> "Articulo: SICT-N",
     SOLO para documento == "reglamento_sict". NO toca vectores FAISS (el campo
     articulo no se embebe para retrieval), asi que el indice sigue valido.

Uso:  venv/bin/python scripts/_fix_sict_prefix.py
"""
import json, os, sys, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import pipeline as P

COL = "CARRETERAS-FEDERAL-B2B"
META = os.path.join(ROOT, "07-index", COL, "metadata.json")

def _fix_art(a):
    a = str(a).strip()
    if a and not a.startswith("SICT-"):
        return f"SICT-{a}"
    return a

def _fix_ctx(ctx):
    # "Articulo: 24" -> "Articulo: SICT-24" (respeta acentos/case)
    return re.sub(r"(Art[ií]culo:\s*)(?!SICT-)(\d+)", r"\1SICT-\2", ctx or "")

def patch_list(chunks, tag):
    n = 0
    for c in chunks:
        if c.get("documento") == "reglamento_sict":
            old = str(c.get("articulo", "")).strip()
            new = _fix_art(old)
            if new != old:
                c["articulo"] = new
                if "contexto_global" in c:
                    c["contexto_global"] = _fix_ctx(c["contexto_global"])
                if "texto_embedding" in c:
                    c["texto_embedding"] = _fix_ctx(c["texto_embedding"])
                n += 1
    print(f"  [{tag}] renombrados {n} chunks SICT -> SICT-<n>")
    return n

def main():
    # --- diagnostico de deteccion ---
    norm = open(os.path.join(ROOT, "03-clean-normalize/output/normalized/txt/reglamento_sict_norm.txt"),
                encoding="utf-8").read()
    import _preprocess_noms as PN
    print(">>> DIAGNOSTICO deteccion")
    print("    _es_sict(norm recortado):", PN._es_sict(norm))

    # --- 1. metadata.json (autoritativo en runtime) ---
    print(">>> Parchando", META)
    m = json.load(open(META, encoding="utf-8"))
    patch_list(m, "metadata.json")
    json.dump(m, open(META, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    # --- 2. chunks_index.json (para rebuilds de fase 7) ---
    cidx = os.path.join(str(P.DIRS["chunks_out"]), "chunks_index.json")
    if os.path.exists(cidx):
        print(">>> Parchando", cidx)
        ci = json.load(open(cidx, encoding="utf-8"))
        patch_list(ci["chunks"], "chunks_index.json")
        json.dump(ci, open(cidx, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        # --- 3. chunk files individuales referenciados ---
        cdir = str(P.DIRS["chunks_out"])
        n = 0
        for e in ci["chunks"]:
            if e.get("documento") == "reglamento_sict":
                fn = e.get("archivo_chunk")
                if not fn:
                    continue
                fp = os.path.join(cdir, fn)
                if os.path.exists(fp):
                    cj = json.load(open(fp, encoding="utf-8"))
                    old = str(cj.get("articulo", "")).strip()
                    new = _fix_art(old)
                    if new != old:
                        cj["articulo"] = new
                        cj["contexto_global"] = _fix_ctx(cj.get("contexto_global", ""))
                        cj["texto_embedding"] = _fix_ctx(cj.get("texto_embedding", ""))
                        json.dump(cj, open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
                        n += 1
        print(f"  [chunk files] actualizados {n}")
    else:
        print("!!! chunks_index.json no existe; solo se parcho metadata.json")

    # --- verificacion ---
    m2 = json.load(open(META, encoding="utf-8"))
    from collections import Counter
    arts = sorted(set(str(x.get("articulo", "")) for x in m2 if x.get("documento") == "reglamento_sict"))
    print(">>> VERIFICACION articulos SICT:", arts)
    # colision: algun art SICT sigue pelado?
    pelones = [a for a in arts if a and not a.startswith("SICT-")]
    print(">>> pelones restantes (debe ser []):", pelones)
    print(">>> OK" if not pelones else ">>> ROJO: quedan pelones")

if __name__ == "__main__":
    main()
