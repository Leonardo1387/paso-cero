#!/usr/bin/env python3
"""
FIX-B — Repoblar el campo `articulo` en metadata.json (POST-PROCESO, $0 embeddings).

Bug (ver docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md sec 6 + docs/INVENTARIO_CORPUS_POR_FAISS.md
sec 0): el chunker viejo `structure_aware` congeló el artículo del chunk-cabecera y lo
arrastró a las continuaciones. Resultado: 95% de chunks COMEX / 52% FISCAL-SAT con el
campo `articulo` que NO coincide con el artículo real de su texto. Eso alimenta un
encabezado equivocado a Sonnet (search.py L4131) y hace que validar_groundedness
(L4778) vete citas correctas.

Fix: recorrer los chunks EN ORDEN (num_chunk) por documento y re-derivar `articulo` del
PRIMER encabezado real del texto de cada chunk. Si el chunk no abre artículo nuevo
(continuación real), HEREDA el del chunk anterior. NO se re-embeddea: el vector FAISS
no cambia, sólo la metadata. Reversible (backup .bak antes de escribir).

Uso:
  python scripts/fix_b_repoblar_articulo.py --rama COMEX --dry-run   # solo mide, no escribe
  python scripts/fix_b_repoblar_articulo.py --rama COMEX --apply     # backup + reescribe

Diseño permit-only de seguridad: sólo cambia el campo `articulo`. No toca `texto`,
`embedding`, `id`, ni ningún otro campo. El .faiss NO se toca.
"""
import json, re, argparse, os, shutil, datetime, collections, sys

BASE = "/home/leoncio13_/code/paso-cero/07-index"

# Parser canonico compartido (SPEC maestra §1 / §6). _norm local ahora delega.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from router.legal_ids import normalizar_id_articulo

# --- Detección de encabezado de artículo ---
# 1) Encabezado estructural inyectado por el chunker: "[Art. 151 | Frac. II]" / "[Art. 137 bis"
_PAT_ESTRUCT = re.compile(r"^\s*\[\s*[Aa]rt\.?\s*([0-9]+(?:[-\s](?:bis|ter|[A-Za-z]))?)", re.I)
# 2) Encabezado en prosa: "ARTICULO 151.", "Artículo 14-B.", "ARTÍCULO 137 bis"
#    Exige que sea inicio de encabezado (mayúsculas ARTICULO/ARTÍCULO o "Artículo N.-")
_PAT_PROSA = re.compile(
    r"ART[IÍ]CULO\s+([0-9]+(?:\s*[-\s]\s*(?:bis|ter|[A-Z]))?)\b",
    re.I,
)

# Palabras que NO son número de artículo (evita falsos positivos "ARTICULO reformado")
_STOP = {"reformado", "adicionado", "derogado", "vigente"}


def detectar_articulo(texto: str):
    """Devuelve el número de artículo del PRIMER encabezado real del texto, o None."""
    # Prioridad 1: encabezado estructural al inicio
    m = _PAT_ESTRUCT.match(texto)
    if m:
        return _norm(m.group(1))
    # Prioridad 2: primer "ARTICULO N" en prosa que no sea palabra-stop
    for m in _PAT_PROSA.finditer(texto):
        cand = m.group(1).strip()
        if cand.lower().split()[0] in _STOP:
            continue
        return _norm(cand)
    return None


def _norm(a: str) -> str:
    """Normaliza el ID de articulo a forma canonica. DELEGA en el parser
    compartido router/legal_ids.py (SPEC §6). Se conserva el nombre local por
    compatibilidad con detectar_articulo()."""
    return normalizar_id_articulo(a)


def procesar(data, docs_orden):
    """Re-deriva `articulo` por chunk. Devuelve (nuevos_valores, stats)."""
    nuevos = {}   # id -> nuevo articulo
    cambios = 0
    # Agrupar por documento y ordenar por num_chunk
    por_doc = collections.defaultdict(list)
    for d in data:
        por_doc[d["documento"]].append(d)
    for doc, chunks in por_doc.items():
        chunks.sort(key=lambda d: d.get("num_chunk", 0))
        carry = None
        for d in chunks:
            det = detectar_articulo(d.get("texto", ""))
            if det is not None:
                nuevo = det
                carry = det
            elif carry is not None:
                nuevo = carry            # continuación: hereda
            else:
                nuevo = str(d.get("articulo", "")).strip()  # sin nada previo: deja el que había
            viejo = str(d.get("articulo", "")).strip()
            if nuevo != viejo:
                cambios += 1
            nuevos[d["id"]] = nuevo
    return nuevos, cambios


def medir_mismatch(data, campo_por_id=None):
    """% de chunks (con encabezado en texto) cuyo campo `articulo` no coincide."""
    marker = re.compile(r"ART[IÍ]CULO\s+(\d+)", re.I)
    tot = mis = 0
    for d in data:
        ta = set(marker.findall(d.get("texto", "")))
        if not ta:
            continue
        tot += 1
        if campo_por_id is not None:
            campo = str(campo_por_id.get(d["id"], "")).strip().rstrip(".")
        else:
            campo = str(d.get("articulo", "")).strip().rstrip(".")
        # match si el número base del campo está entre los markers del texto
        base = re.match(r"(\d+)", campo)
        base = base.group(1) if base else campo
        if base not in ta:
            mis += 1
    return tot, mis, (100 * mis / tot if tot else 0.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rama", required=True, help="COMEX / FISCAL-SAT / ...")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    path = os.path.join(BASE, args.rama, "metadata.json")
    data = json.load(open(path, encoding="utf-8"))

    tot0, mis0, pct0 = medir_mismatch(data)
    nuevos, cambios = procesar(data, [d["documento"] for d in data])
    tot1, mis1, pct1 = medir_mismatch(data, nuevos)

    print(f"=== FIX-B {args.rama} ===")
    print(f"chunks totales: {len(data)}")
    print(f"chunks cambiados por el fix: {cambios}")
    print(f"mismatch ANTES:   {mis0}/{tot0} ({pct0:.0f}%)")
    print(f"mismatch DESPUES: {mis1}/{tot1} ({pct1:.0f}%)")

    if args.apply:
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        bak = path + f".bak_fixb_{stamp}"
        shutil.copy2(path, bak)
        print(f"backup -> {bak}")
        for d in data:
            d["articulo"] = nuevos[d["id"]]
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        print(f"ESCRITO {path} (el .faiss NO se tocó)")
    else:
        print("(dry-run: no se escribió nada)")


if __name__ == "__main__":
    main()
