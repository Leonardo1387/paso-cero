#!/usr/bin/env python3
"""derivar_keywords.py — PROP 1: Capa de cobertura keyword->articulo derivada del INDICE.

Lee metadata.json del indice activo y calcula, por artICULO, las keywords mas
ESPECIFICAS (TF-IDF con df==1) extraidas del TEXTO REAL del reglamento. Escribe
el mapa resultante en rag_config.json bajo la clave "keywords_articulo_derivadas".

Objetivo: eliminar la CEGUERA estructural del mapa keyword->articulo curado, que
se construyo por casos vistos y deja huecos (polarizado/Art.43, claxon/Art.43 VI,
preferencia peatonal/Art.6). En vez de parchear caso por caso, derivamos un
disparador para CADA articulo tipificado directamente del corpus.

Esta capa es ADITIVA y de RESPALDO: en runtime corre DESPUES del mapa curado y
solo AGREGA semillas; nunca borra ni reemplaza. El ruido potencial se mitiga con
el cap del pool (35) + seed priority + reranker que ya existen en el pipeline.

Uso:
    python derivar_keywords.py --ciudad CDMX            # escribe al config
    python derivar_keywords.py --ciudad CDMX --dry-run  # solo reporta

Determinista, sin llamadas API.
"""
import argparse
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

BASE_DIR = Path(__file__).parent
INDEX_DIR = BASE_DIR / "07-index" / "embeddings"

# Fuente de verdad de rutas por-ciudad (la MISMA que usan search.py, retriever_router
# y los verificadores). Evita la convencion divergente 07-index/<ciudad>/embeddings/.
try:                       # ejecutado desde la raiz: python derivar_keywords.py
    from router import ciudades as _ciudades
except ImportError:        # fallback defensivo si cambia el sys.path
    _ciudades = None  # type: ignore

# Parametros de derivacion (ajustables, conservadores para minimizar ruido)
MIN_LEN = 5          # longitud minima del termino
MIN_TF = 2           # frecuencia minima dentro del articulo (descarta OCR garbage de 1 sola aparicion)
MAX_DF = 1           # df==1: el termino aparece en EXACTAMENTE 1 articulo -> mapeo univoco art<-kw
CAP_POR_ART = 12     # tope de keywords por articulo (ordenadas por tf)
DF_GENERICO = 0.30   # termino presente en >30% de articulos -> demasiado generico, se descarta

# Stopwords: articulos, conectores y vocabulario JURIDICO-ESTRUCTURAL ubicuo que
# no discrimina entre articulos (sancion, multa, conductor, vehiculo, etc.).
_STOP_RAW = """de la el los las en y a que por para con se del al un una su sus o e u
articulo articulos fraccion fracciones inciso incisos veces unidad medida actualizacion vigente
sera seran debe deben debera deberan podra podran cuando donde como esta este estas estos lo le les
siguiente siguientes presente disposicion disposiciones sancion sancionado sancionada sancionados
sancionara sancionaran multa multas puntos punto licencia matricula matriculas
conductor conductores vehiculo vehiculos persona personas autoridad autoridades secretaria pagina
caso casos forma parte partes numero numeral romano siempre solo solamente mismo misma mismas mismos
manera correspondiente correspondientes asi tambien entre sobre hasta desde cada todo toda
todos todas otro otra otros otras dicho dicha dichos dichas mas menos muy ser estar haber hacer
cuyo cuya cuyos cuyas tales tal aquel aquella ello esto eso aquello segun conforme respecto
mediante durante tras ante bajo cabe contra hacia sino pero aunque porque pues entonces
publico publica publicos publicas via vias circulacion circular transito vialidad vialidades
deberá podrá será trafico trafico general generales especial especiales acuerdo establecido
establecida establecidos establecidas previsto prevista lugar lugares momento tiempo efecto efectos
fin fines objeto materia presente capitulo capitulos titulo titulos seccion secciones
operador operadores propietario propietarios titular titulares ciudadano ciudadanos""".split()


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return s.lower()


def _resolver_index_dir(ciudad: str) -> Path:
    """Resuelve el directorio de indice via router.ciudades.paths_ciudad — la UNICA
    fuente de verdad de rutas del sistema. Para CDMX devuelve 07-index/embeddings/
    (identico al comportamiento previo); para otra ciudad devuelve 07-index/<CIUDAD>/
    PLANO (donde el resto del sistema lee/escribe), NO el 07-index/<ciudad>/embeddings/
    anidado que usaba la convencion divergente anterior.
    """
    if _ciudades is not None:
        return Path(str(_ciudades.paths_ciudad(ciudad)["index_dir"]))
    # Fallback solo si el import fallo: conserva el comportamiento legacy CDMX.
    if not ciudad or ciudad.upper() in ("CDMX", "CIUDAD DE MEXICO", "DEFAULT"):
        return INDEX_DIR
    cand = BASE_DIR / "07-index" / ciudad
    return cand if cand.exists() else INDEX_DIR


def derivar(meta_path: Path):
    data = json.loads(meta_path.read_text(encoding="utf-8"))
    stop = {_norm(w) for w in _STOP_RAW}

    # Texto agregado por articulo
    art_text = defaultdict(str)
    for r in data:
        a = str(r.get("articulo", "")).strip()
        if a:
            art_text[a] += " " + (r.get("texto", "") or "")

    # Counter de terminos por articulo
    art_terms = {}
    for a, txt in art_text.items():
        toks = re.findall(r"[a-zñ]{%d,}" % MIN_LEN, _norm(txt))
        toks = [t for t in toks if t not in stop]
        art_terms[a] = Counter(toks)

    # Document frequency global (en cuantos articulos aparece cada termino)
    df = Counter()
    for c in art_terms.values():
        for t in c:
            df[t] += 1
    n_arts = max(len(art_terms), 1)
    umbral_generico = n_arts * DF_GENERICO

    # Construir mapa keyword -> articulo (solo df==MAX_DF, univoco)
    kw_to_art = {}
    art_to_kws = defaultdict(list)
    for a, c in art_terms.items():
        candidatos = []
        for t, f in c.items():
            if f < MIN_TF:
                continue
            if df[t] > MAX_DF:
                continue
            if df[t] > umbral_generico:
                continue
            candidatos.append((f, t))
        candidatos.sort(reverse=True)
        for f, t in candidatos[:CAP_POR_ART]:
            kw_to_art[t] = a
            art_to_kws[a].append(t)

    return kw_to_art, art_to_kws, n_arts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ciudad", default="CDMX")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    idx = _resolver_index_dir(args.ciudad)
    meta_path = idx / "metadata.json"
    cfg_path = idx / "rag_config.json"
    if not meta_path.exists():
        print(f"ERROR: no existe {meta_path}", file=sys.stderr)
        sys.exit(1)

    kw_to_art, art_to_kws, n_arts = derivar(meta_path)
    print(f"Articulos procesados: {n_arts}")
    print(f"Keywords derivadas (df==1): {len(kw_to_art)}")
    print(f"Articulos con >=1 keyword derivada: {len(art_to_kws)}")
    cubiertos = set(art_to_kws.keys())
    todos = {str(i) for i in range(1, n_arts + 1)}
    huecos = sorted(todos - cubiertos, key=lambda x: int(x) if x.isdigit() else 9999)
    if huecos:
        print(f"Articulos SIN keyword derivada (cubiertos solo por mapa curado): {huecos}")

    # Muestra de los articulos blind-spot conocidos
    for a in ("43", "6", "10", "7"):
        print(f"  Art.{a}: {art_to_kws.get(a, [])}")

    if args.dry_run:
        print("\n[DRY-RUN] No se escribio el config.")
        return

    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    cfg["keywords_articulo_derivadas"] = kw_to_art
    cfg.setdefault("_meta", {})["keywords_derivadas_generado"] = True
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nOK: escrito 'keywords_articulo_derivadas' ({len(kw_to_art)} entradas) en {cfg_path}")


if __name__ == "__main__":
    main()
