#!/usr/bin/env python3
"""
construir_catalogo.py — Genera catalogo_articulos.json a partir del indice.

DISENO (Opcion A — Enrutador de Articulos):
  El catalogo es 100% DETERMINISTICO y VERBATIM del reglamento. Nada inventado
  por un LLM. Cada entrada se construye SOLO con texto de la ley:
    - articulo, capitulo
    - titulo_verbatim: primera(s) frase(s) literal(es) del articulo (auditable)
    - terminos_clave: terminos distintivos minados del texto via TF-IDF inverso
                      (frecuentes en ESTE articulo, raros en los demas)
    - n_chunks, total_chars
    - chunk_ids: lista ordenada de ids (para fetch deterministico)
    - es_cajon_sastre: True para articulos basurero del chunker (ej. Art.70)

  El router (Haiku) lee numero + titulo + terminos_clave y mapea la intencion
  del ciudadano al articulo. Haiku ya conoce sinonimos coloquiales
  (corralon=deposito=grua), por lo que el catalogo NO necesita pre-traducir.

Uso:
  python router/construir_catalogo.py
Salida:
  router/catalogo_articulos.json
"""
import json
import re
import math
from pathlib import Path
from collections import defaultdict, Counter

BASE_DIR = Path(__file__).parent.parent
META_JSON = BASE_DIR / "07-index" / "embeddings" / "metadata.json"
OUT_JSON = Path(__file__).parent / "catalogo_articulos.json"

# Articulos basurero conocidos del chunker (absorben transitorios/anexos/tablas)
CAJON_SASTRE = {"70"}

# Stopwords espanol + ruido legal/OCR para el minado de terminos distintivos
STOP = set("""
a al algo algun alguna algunas alguno algunos ante antes aquel aquella aquello como con
contra cual cuales cuando de del desde donde dos el ella ellas ello ellos en entre era
eran es esa esas ese eso esos esta estan estas este esto estos fue fueron ha hace hasta
hay la las le les lo los mas me mi mis mucho muchos muy ni no nos nuestra nuestro o os otra
otras otro otros para pero poco por porque que quien se sea segun ser si sin sobre solo son
su sus tal tan tanto te tiene todo toda todos todas tras un una uno unos us vez y ya
articulo articulos fraccion fracciones reglamento presente sera seran debe deben debera
deberan podra podran asi mismo dicho dicha cuyo cuya cada toda todo conforme respecto
correspondiente correspondientes siguientes siguiente efectos ley persona personas via publica
pagina dispositivos dispositivo manual numeral inciso parrafo capitulo titulo seccion
""".split())

def normaliza(t: str) -> str:
    t = t.lower()
    repl = {"á":"a","é":"e","í":"i","ó":"o","ú":"u","ñ":"n","ü":"u"}
    for k,v in repl.items():
        t = t.replace(k,v)
    return t

def tokeniza(t: str):
    t = normaliza(t)
    return [w for w in re.findall(r"[a-z]{4,}", t) if w not in STOP]

def art_key(a):
    try: return (0,int(a))
    except: return (1,a)

def primera_frase(texto: str, max_chars: int = 260) -> str:
    """Primera frase del articulo (hasta el primer punto-seguido razonable o N chars)."""
    t = texto.strip()
    # quitar marcadores de pagina/ocr al inicio
    t = re.sub(r"^[-|#\s]*P[aá]gina\s+\d+[-\s]*", "", t)
    t = re.sub(r"\s+", " ", t)
    # cortar en el primer ". " despues de >40 chars, o en max_chars
    m = re.search(r"\.\s", t[40:])
    if m:
        corte = 40 + m.start() + 1
        if corte <= max_chars:
            return t[:corte].strip()
    return t[:max_chars].strip()

def main():
    meta = json.loads(META_JSON.read_text(encoding="utf-8"))
    by_art = defaultdict(list)
    for r in meta:
        by_art[str(r.get("articulo","")).strip()].append(r)
    arts = sorted([a for a in by_art if a], key=art_key)

    # --- Minado TF-IDF inverso para terminos distintivos ---
    # df[term] = en cuantos articulos aparece
    df = Counter()
    tf_por_art = {}
    for a in arts:
        full = " ".join(str(r.get("texto","")) for r in by_art[a])
        toks = tokeniza(full)
        tf = Counter(toks)
        tf_por_art[a] = tf
        for term in tf:
            df[term] += 1
    N = len(arts)

    catalogo = []
    for a in arts:
        regs = sorted(by_art[a], key=lambda r:(r.get("num_chunk",0), r.get("offset_inicio",0)))
        full = " ".join(str(r.get("texto","")) for r in regs)
        total_chars = sum(len(str(r.get("texto",""))) for r in regs)
        es_cajon = a in CAJON_SASTRE

        # Terminos distintivos = ANCLAS SEMANTICAS (objetos/conceptos regulados).
        # Señal: idf (rareza) ELEVADA por log de la frecuencia, para que un concepto
        # central repetido (ej. "ruido" x6, "claxon" x3) gane a un termino hiper-raro
        # de una sola aparicion (ej. "oruga", "antirradares"). Esto evita que el ancla
        # que el ciudadano realmente usa quede sepultada bajo ruido df=1.
        tf = tf_por_art[a]
        scored = []
        for term, f in tf.items():
            d = df[term]
            if d > 0.4 * N:           # aparece en >40% de arts -> no distintivo
                continue
            if f < 2 and d > 2:       # 1 sola mencion y no-raro -> ruido
                continue
            idf = math.log((N + 1) / (d + 0.5))
            score = idf * math.log1p(f)          # idf elevado por frecuencia logaritmica
            scored.append((score, idf, f, term))
        scored.sort(reverse=True)
        terminos = [t for _, _, _, t in scored[:40]]

        entry = {
            "articulo": a,
            "capitulo": str(regs[0].get("capitulo","")).strip(),
            "titulo_verbatim": "" if es_cajon else primera_frase(str(regs[0].get("texto",""))),
            "terminos_clave": terminos,
            "n_chunks": len(regs),
            "total_chars": total_chars,
            "es_cajon_sastre": es_cajon,
            "chunk_ids": [r.get("id") for r in regs],
        }
        if es_cajon:
            entry["nota"] = ("Articulo basurero del chunker: absorbe transitorios, "
                             "anexos, tablas y specs tras el ultimo articulo numerado. "
                             "NO volcar completo; usar fetch con tope + filtro lexico.")
        catalogo.append(entry)

    out = {
        "_meta": {
            "fuente": "07-index/embeddings/metadata.json",
            "ciudad": "CIUDAD DE MEXICO",
            "total_articulos": len(catalogo),
            "total_chunks": sum(e["n_chunks"] for e in catalogo),
            "metodo": "deterministico_verbatim_tfidf",
            "descripcion": ("Catalogo de articulos para el Enrutador (Opcion A). "
                            "100% derivado del texto de la ley; sin generacion LLM. "
                            "Editable a mano: corregir 'terminos_clave' o 'titulo_verbatim' "
                            "de un articulo ajusta el ruteo sin tocar codigo."),
        },
        "articulos": catalogo,
    }
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK: {OUT_JSON}")
    print(f"  articulos: {len(catalogo)} | chunks: {out['_meta']['total_chunks']}")
    print(f"  cajon_sastre: {[e['articulo'] for e in catalogo if e['es_cajon_sastre']]}")

if __name__ == "__main__":
    main()
