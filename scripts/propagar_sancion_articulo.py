#!/usr/bin/env python3
"""propagar_sancion_articulo.py — Fix GENERAL (no por-caso) del patron "sancion huerfana".

CLASE DE BUG (diagnosticada con el harness de produccion, Q10 cubre asientos):
  Muchos articulos del reglamento federal expresan la conducta en fracciones (I, II,
  III...) y la SANCION en un parrafo de cierre redactado como "a los conductores que
  contravengan las disposiciones de este articulo, se les aplicara multa de N a M
  veces la cuota diaria". Al chunkear por fraccion, esa sancion queda pegada SOLO a la
  ultima fraccion. Resultado: si el usuario pregunta por la conducta de otra fraccion
  (ej. Art.95 Frac.III "cubre asientos"), el chunk recuperado NO trae el monto y el
  modelo responde "no tengo el dato" (seguro, pero incompleto).

FIX GENERAL ($0 Anthropic, embedding local cacheado):
  Para CADA articulo, detecta un chunk-fraccion cuya sancion este redactada como
  "...de este articulo, se les aplicara/se sancionara... N a M veces la cuota diaria"
  (sancion que por su texto aplica a TODO el articulo). Propaga una NOTA de sancion,
  fiel a la fuente, a las demas fracciones del MISMO articulo que NO contengan ya un
  monto. La nota es factualmente correcta (el propio texto dice que aplica a todo el
  articulo) y queda grounded. Re-embebe SOLO los chunks modificados.

  NO inventa montos: solo copia el rango N-M que ya existe literal en el articulo.
  NO toca articulos cuya sancion sea especifica por-fraccion (no usa "de este articulo").

Idempotente: si un chunk ya tiene la nota [Sancion del articulo ...], no la duplica.

Correr en TU terminal (NO gasta Anthropic):
    cd /home/leoncio13_/code/paso-cero
    ./venv/bin/python scripts/propagar_sancion_articulo.py --ciudad CARRETERAS-FEDERAL
    ./venv/bin/python scripts/propagar_sancion_articulo.py --ciudad CARRETERAS-FEDERAL --aplicar
  (sin --aplicar = DRY-RUN: solo reporta que cambiaria, no toca nada ni embebe.)
"""
import argparse
import json
import re
import sys
from pathlib import Path

BASE = Path("/home/leoncio13_/code/paso-cero")
sys.path.insert(0, str(BASE))
import pipeline as P

# Sancion redactada como aplicable a TODO el articulo (no a una sola fraccion ni a UN parrafo).
# ESTRICTO: exige "disposiciones de este articulo" / "cualquiera de las fracciones" — es decir,
# una sancion que por su redaccion cubre el articulo completo. Se EXCLUYE explicitamente la
# forma "del primer parrafo de este articulo" (sancion de un solo parrafo: Art.74 personas en
# arrastre), que NO debe propagarse a las demas fracciones.
_PAT_SANCION_ARTICULO = re.compile(
    r"(?:disposiciones de este art[ií]culo|cualquiera de las fracciones[^.]*?de este art[ií]culo)"
    r"[^.]*?(\d+)\s*a\s*(\d+)\s*veces\s+la\s+cuota\s+diaria",
    re.IGNORECASE,
)
# Cualquier monto ya presente en un chunk (para no duplicar nota donde ya hay cifra).
_PAT_TIENE_MONTO = re.compile(r"\d+\s*a\s*\d+\s*veces\s+la\s+cuota\s+diaria", re.IGNORECASE)
_MARCADOR = "[Sancion del articulo"  # idempotencia


def _texto_embedding(r: dict) -> str:
    tags = r.get("tags_contextuales", [])
    base = r.get("contexto_global", "").strip()
    texto_base = f"{base}\n\n{r['texto']}".strip() if base else r["texto"]
    if tags:
        texto_base = texto_base + "\n\n[Conceptos relacionados: " + ", ".join(tags) + "]"
    return P._normalizar_texto_corpus(texto_base)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ciudad", default="CARRETERAS-FEDERAL")
    ap.add_argument("--aplicar", action="store_true", help="sin esto = DRY-RUN")
    args = ap.parse_args()

    from router import ciudades as C
    rutas = C.paths_ciudad(C.normalizar(args.ciudad))
    meta_path = Path(str(rutas["metadata"]))
    fa_path = Path(str(rutas["index_dir"])) / "faiss_index.bin"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))

    # agrupar indices por articulo
    por_art: dict = {}
    for i, r in enumerate(meta):
        a = str(r.get("articulo", "")).strip()
        if a:
            por_art.setdefault(a, []).append(i)

    cambios = []  # (idx, rango_str)
    for art, idxs in por_art.items():
        # buscar la sancion-de-articulo en alguno de sus chunks
        rango = None
        for i in idxs:
            m = _PAT_SANCION_ARTICULO.search(str(meta[i].get("texto", "")))
            if m:
                rango = (m.group(1), m.group(2))
                break
        if not rango:
            continue
        nota = (f"\n\n[Sancion del articulo {art}: la multa por contravenir cualquier disposicion "
                f"de este articulo es de {rango[0]} a {rango[1]} veces la cuota diaria.]")
        for i in idxs:
            t = str(meta[i].get("texto", ""))
            if _MARCADOR in t:
                continue  # idempotente
            if _PAT_TIENE_MONTO.search(t):
                continue  # ya tiene un monto propio; no tocar
            cambios.append((i, nota, art, meta[i].get("fraccion", "")))

    if not cambios:
        print("Nada que propagar (o ya aplicado). Sin cambios.")
        return 0

    print(f"{'APLICANDO' if args.aplicar else 'DRY-RUN'} — {len(cambios)} chunk(s) recibirian nota de sancion:")
    for i, nota, art, frac in cambios:
        print(f"  Art.{art} Frac.{frac or '-'} (pos {i})")

    if not args.aplicar:
        print("\n>> DRY-RUN. Re-corre con --aplicar para escribir y re-embeber.")
        return 0

    # aplicar al metadata
    for i, nota, _art, _frac in cambios:
        meta[i]["texto"] = str(meta[i]["texto"]).rstrip() + nota

    # re-embeber SOLO los chunks cambiados, sobrescribir sus vectores
    from sentence_transformers import SentenceTransformer
    import faiss
    idx = faiss.read_index(str(fa_path))
    assert idx.ntotal == len(meta), f"DESALINEADO faiss={idx.ntotal} meta={len(meta)}"
    print(f"\nCargando modelo '{P.EMBEDDING_MODEL}' (cacheado, $0)...")
    modelo = SentenceTransformer(P.EMBEDDING_MODEL)
    pos = [i for i, *_ in cambios]
    textos = [_texto_embedding(meta[i]) for i in pos]
    vecs = modelo.encode(textos, batch_size=P.INDEX_BATCH, show_progress_bar=False,
                         convert_to_numpy=True, normalize_embeddings=True).astype("float32")
    todos = idx.reconstruct_n(0, idx.ntotal)
    for k, i in enumerate(pos):
        todos[i] = vecs[k]
    nuevo = faiss.IndexFlatIP(P.EMBEDDING_DIM)
    nuevo.add(todos)
    assert nuevo.ntotal == len(meta)
    faiss.write_index(nuevo, str(fa_path))
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK. {len(pos)} chunks re-embebidos. faiss={nuevo.ntotal} == meta={len(meta)} ALINEADO.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
