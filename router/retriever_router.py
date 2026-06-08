#!/usr/bin/env python3
"""
retriever_router.py — Opcion A: Enrutador de Articulos (corpus legal pequeno).

REEMPLAZA la capa de RECUPERACION parchada de search.py (mapas de categoria,
prioridades, cap, FIX-C, semillas, sub-queries) por UNA arquitectura limpia:

  1. ROUTER (1 llamada Haiku): recibe la pregunta del ciudadano + el catalogo
     compacto de los ~70 articulos (numero + titulo verbatim + terminos clave).
     Devuelve los numeros de articulo relevantes. Haiku ya conoce los sinonimos
     coloquiales (corralon=deposito=grua, WhatsApp=dispositivo de comunicacion),
     que es justo lo que BM25/FAISS no pueden resolver.

  2. RED BM25 (lexica, $0): top-N articulos por coincidencia de termino exacto.
     Atrapa el caso raro donde el router omita un articulo cuyo termino literal
     SI esta en la ley. Union(router, bm25) -> recall reforzado.

  3. FETCH DETERMINISTICO: trae los chunks de los articulos elegidos. Para
     articulos normales, todos sus chunks. Para el cajon de sastre (Art.70,
     264 chunks), selecciona internamente por BM25 (no se vuelca completo).

  4. RANKING INTERNO: ordena los chunks por relevancia BM25 a la query para que
     la fraccion correcta quede entre los primeros MAX_CHUNKS_LLM=8 que
     generar_respuesta() envia a Sonnet.

SALIDA: identica a buscar_con_evaluacion() ->
  (chunks: List[{"chunk": registro, "rerank_score": float, ...}], meta: dict)
para que generar_respuesta(), el guardrail, la cache y groundedness de search.py
funcionen SIN CAMBIOS.

NO importa nada de la capa de recuperacion parchada de search.py. Solo reusa
metadata.json (el corpus) y, opcionalmente, el cliente Anthropic.
"""
import os
import re
import json
import math
from pathlib import Path
from typing import List, Dict, Tuple, Optional

BASE_DIR = Path(__file__).parent.parent
META_JSON = BASE_DIR / "07-index" / "embeddings" / "metadata.json"
CATALOGO_JSON = Path(__file__).parent / "catalogo_articulos.json"
LEXICO_JSON = Path(__file__).parent / "lexico_coloquial.json"

MODELO_ROUTER = "claude-haiku-4-5"     # mismo modelo rapido que usa el repo
MAX_CHUNKS_LLM = 8                      # debe coincidir con search.MAX_CHUNKS_LLM
BM25_RED_TOP_ARTS = 4                  # arts extra de la red lexica
CAJON_MAX_CHUNKS = 6                   # tope de chunks a extraer de un cajon de sastre

# ---------------------------------------------------------------------------
# Carga perezosa de corpus y catalogo (una sola vez por proceso)
# ---------------------------------------------------------------------------
_CORPUS: Optional[List[dict]] = None
_BY_ART: Optional[Dict[str, List[dict]]] = None
_CATALOGO: Optional[dict] = None
_LEXICO: Optional[List[dict]] = None   # red determinista concepto-coloquial -> articulos
_BM25_ART = None          # indice BM25 a nivel ARTICULO (para router red de seguridad)
_BM25_ART_IDS: List[str] = []


def _norm(t: str) -> str:
    t = (t or "").lower()
    for k, v in {"á":"a","é":"e","í":"i","ó":"o","ú":"u","ñ":"n","ü":"u"}.items():
        t = t.replace(k, v)
    return t


def _tok(t: str) -> List[str]:
    return re.findall(r"[a-z0-9]{3,}", _norm(t))


def _cargar():
    global _CORPUS, _BY_ART, _CATALOGO, _LEXICO, _BM25_ART, _BM25_ART_IDS
    if _CORPUS is not None:
        return
    _CORPUS = json.loads(META_JSON.read_text(encoding="utf-8"))
    # ------------------------------------------------------------------
    # FIX DEDUP (causa raiz de la alucinacion de multa): el indice contiene
    # DOS chunkeos del MISMO PDF conviviendo en el mismo metadata.json:
    #   - "articulo"        (legacy: blobs de ~1400 chars que AMONTONAN varias
    #                        multas de fracciones distintas en un solo chunk;
    #                        envenenan a Sonnet -> agarra la multa del vecino)
    #   - "structure_aware" (uno por fraccion, con encabezado [Art.X | Frac.Y]
    #                        y UNA sola multa inequivoca)
    # structure_aware cubre los 70 articulos (verificado), asi que nos quedamos
    # SOLO con el chunkeo limpio. Filtrado en memoria: NO toca el indice ni
    # search.py; es 100% reversible y $0/query.
    _sa = [r for r in _CORPUS if r.get("chunking_strategy") == "structure_aware"]
    if _sa:
        _CORPUS = _sa
    _BY_ART = {}
    for r in _CORPUS:
        a = str(r.get("articulo", "")).strip()
        if a:
            _BY_ART.setdefault(a, []).append(r)
    # ordenar chunks de cada articulo por posicion natural
    for a in _BY_ART:
        _BY_ART[a].sort(key=lambda r: (r.get("num_chunk", 0), r.get("offset_inicio", 0)))
    _CATALOGO = json.loads(CATALOGO_JSON.read_text(encoding="utf-8"))

    # Red DETERMINISTA concepto-coloquial -> articulos (capa de recall, $0/query).
    # Puentea la brecha de vocabulario ciudadano<->ley que ni Haiku ni BM25 cierran
    # ("placas de fuera"->62/64, "corralon"->67, "sentido contrario"->8). Es ADITIVA:
    # solo suma articulos, nunca quita uno ya recuperado. Tolerante a ausencia del archivo.
    try:
        _lex_raw = json.loads(LEXICO_JSON.read_text(encoding="utf-8"))
        _LEXICO = []
        for c in _lex_raw.get("conceptos", []):
            pats = [re.compile(p) for p in c.get("triggers", [])]
            arts = [str(a).strip() for a in c.get("articulos", []) if str(a).strip()]
            if pats and arts:
                _LEXICO.append({"concepto": c.get("concepto", ""), "pats": pats, "arts": arts})
    except FileNotFoundError:
        _LEXICO = []

    # Indice BM25 a nivel articulo: cada "documento" = titulo + terminos + texto del art
    from rank_bm25 import BM25Okapi
    corpus_tokens = []
    _BM25_ART_IDS = []
    cat_by_art = {e["articulo"]: e for e in _CATALOGO["articulos"]}
    for a in sorted(_BY_ART, key=lambda x: (0, int(x)) if x.isdigit() else (1, x)):
        ce = cat_by_art.get(a, {})
        blob = (ce.get("titulo_verbatim", "") + " " +
                " ".join(ce.get("terminos_clave", [])) + " " +
                " ".join(str(r.get("texto", "")) for r in _BY_ART[a]))
        corpus_tokens.append(_tok(blob))
        _BM25_ART_IDS.append(a)
    _BM25_ART = BM25Okapi(corpus_tokens)


# ---------------------------------------------------------------------------
# 1. ROUTER (Haiku)
# ---------------------------------------------------------------------------
ROUTER_SYSTEM = (
    "Eres un enrutador juridico experto en el Reglamento de Transito de la Ciudad "
    "de Mexico. Recibes la pregunta de un ciudadano (lenguaje coloquial) y un "
    "catalogo de articulos. Tu unica tarea es decidir QUE ARTICULOS contienen la "
    "respuesta.\n"
    "Reglas:\n"
    "- Traduce el lenguaje coloquial a los conceptos del reglamento. Ejemplos: "
    "'corralon' = remision/deposito/grua; 'WhatsApp/mensaje manejando' = dispositivo "
    "de comunicacion/distractor; 'me pararon' = infraccion/sancion.\n"
    "- DESAMBIGUACION MOTO vs BICI: el Art.37 regula vehiculos NO motorizados "
    "(bicicletas, monopatines, VEMEPE) y reglas de casco/acompanantes; el Art.38 "
    "regula la responsabilidad del conductor de MOTOCICLETA, incluyendo prohibir "
    "transportar menores de doce anos. Si la pregunta es de MOTOCICLETA (moto, "
    "motociclista) con un menor de edad a bordo, el articulo correcto es el 38, "
    "NO el 37. Solo incluye el 37 si la pregunta es de bicicleta o vehiculo no "
    "motorizado.\n"
    "- SEMAFORO EN ROJO / ALTO: pasarse la luz roja o la senal de alto para un "
    "vehiculo motorizado particular esta tipificado en el Art.10 (reglas de "
    "intersecciones con semaforo y su sancion). Inclúyelo para esa conducta.\n"
    "- Incluye TODOS los articulos relevantes: la conducta infractora, la sancion "
    "(multa/UMA) y las consecuencias (remision, puntos, licencia) si aplican.\n"
    "- Si la pregunta defiende al conductor (ej. licencia vigente, no excedio el "
    "limite), incluye tambien el articulo que lo respalda.\n"
    "- Devuelve SOLO JSON valido, sin texto adicional."
)

ROUTER_USER_TMPL = (
    "PREGUNTA DEL CIUDADANO:\n{query}\n\n"
    "CATALOGO DE ARTICULOS (numero | titulo | terminos):\n{catalogo}\n\n"
    "Responde con este JSON exacto:\n"
    '{{"articulos": ["<num>", ...], "razon": "<1 frase>"}}\n'
    "Incluye entre 1 y 6 articulos, ordenados del mas al menos relevante."
)


def _catalogo_compacto() -> str:
    lineas = []
    for e in _CATALOGO["articulos"]:
        if e.get("es_cajon_sastre"):
            continue  # el cajon de sastre no se ofrece al router como destino directo
        t = e["titulo_verbatim"][:140]
        k = ", ".join(e["terminos_clave"][:30])   # mostrar amplio: el concepto que usa
        lineas.append(f'{e["articulo"]} | {t} | {k}')   # el ciudadano debe ser visible
    return "\n".join(lineas)


def _router_haiku(query: str, api_key: str) -> Tuple[List[str], str]:
    """Llama a Haiku con el catalogo. Retorna (lista_articulos, razon)."""
    try:
        import anthropic
    except ImportError:
        return [], "anthropic no instalado"
    if not api_key:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        return [], "sin api key"

    client = anthropic.Anthropic(api_key=api_key)
    user = ROUTER_USER_TMPL.format(query=query, catalogo=_catalogo_compacto())
    try:
        resp = client.messages.create(
            model=MODELO_ROUTER,
            max_tokens=300,
            temperature=0.0,
            system=ROUTER_SYSTEM,
            messages=[{"role": "user", "content": user}],
        )
        txt = resp.content[0].text.strip()
    except Exception as e:
        return [], f"error router: {type(e).__name__}: {e}"

    # extraer JSON robustamente
    m = re.search(r"\{.*\}", txt, re.DOTALL)
    if not m:
        return [], f"router sin json: {txt[:80]}"
    try:
        data = json.loads(m.group(0))
    except Exception:
        return [], f"json invalido: {txt[:80]}"
    arts = [str(a).strip() for a in data.get("articulos", []) if str(a).strip()]
    # filtrar a articulos que existen en el corpus
    arts = [a for a in arts if a in _BY_ART]
    return arts, data.get("razon", "")


# ---------------------------------------------------------------------------
# 2b. RED COLOQUIAL (determinista, $0) concepto -> articulos canonicos
# ---------------------------------------------------------------------------
def _red_coloquial(query: str) -> List[str]:
    """Mapea jerga del ciudadano a articulos canonicos via regex curadas.
    Cierra la brecha de vocabulario que ni Haiku ni BM25 resuelven cuando la
    palabra coloquial NO coincide con el texto legal ('placas de fuera' vs
    'otra entidad federativa'). Determinista => mata el 'una si y una no' de Haiku.
    Devuelve los articulos en el ORDEN de los conceptos del lexico (alta confianza)."""
    if not _LEXICO:
        return []
    qn = _norm(query)
    out: List[str] = []
    for c in _LEXICO:
        if any(p.search(qn) for p in c["pats"]):
            for a in c["arts"]:
                if a in _BY_ART and a not in out:
                    out.append(a)
    return out


# ---------------------------------------------------------------------------
# 2. RED BM25 (lexica) a nivel articulo
# ---------------------------------------------------------------------------
def _red_bm25(query: str, top_n: int = BM25_RED_TOP_ARTS) -> List[str]:
    toks = _tok(query)
    if not toks:
        return []
    scores = _BM25_ART.get_scores(toks)
    ranked = sorted(zip(_BM25_ART_IDS, scores), key=lambda x: -x[1])
    out = []
    for a, sc in ranked:
        if sc <= 0:
            break
        # excluir cajon de sastre de la red automatica
        cat_by_art = {e["articulo"]: e for e in _CATALOGO["articulos"]}
        if cat_by_art.get(a, {}).get("es_cajon_sastre"):
            continue
        out.append(a)
        if len(out) >= top_n:
            break
    return out


# ---------------------------------------------------------------------------
# 3+4. FETCH + RANKING INTERNO
# ---------------------------------------------------------------------------
def _chunks_de_articulo(art: str, query_toks: List[str]) -> List[dict]:
    """Devuelve los registros del articulo. Si es cajon de sastre, selecciona
    los CAJON_MAX_CHUNKS mas relevantes por solape lexico con la query."""
    cat_by_art = {e["articulo"]: e for e in _CATALOGO["articulos"]}
    regs = _BY_ART.get(art, [])
    if cat_by_art.get(art, {}).get("es_cajon_sastre") and len(regs) > CAJON_MAX_CHUNKS:
        qset = set(query_toks)
        def overlap(r):
            return len(qset & set(_tok(str(r.get("texto", "")))))
        regs = sorted(regs, key=overlap, reverse=True)[:CAJON_MAX_CHUNKS]
    return regs


def buscar_con_router(
    query: str,
    api_key: str = "",
    verbose: bool = False,
) -> Tuple[List[dict], dict]:
    """
    Recuperador Opcion A. Salida compatible con buscar_con_evaluacion():
      (chunks, meta) donde chunks = [{"chunk": registro, "rerank_score": float, ...}]
    """
    _cargar()
    query_toks = _tok(query)

    arts_router, razon = _router_haiku(query, api_key)
    arts_coloquial = _red_coloquial(query)   # determinista, alta confianza, $0
    arts_bm25 = _red_bm25(query)

    # Union preservando prioridad: router (semantico) + red coloquial (determinista)
    # primero, luego red lexica BM25. La red coloquial cierra la brecha de vocabulario
    # donde la palabra del ciudadano NO coincide con el texto legal.
    arts_final: List[str] = []
    for a in arts_router + arts_coloquial + arts_bm25:
        if a not in arts_final:
            arts_final.append(a)

    # Fetch determinístico de chunks, agrupados por articulo
    chunks_por_art: Dict[str, List[dict]] = {}
    for a in arts_final:
        regs = _chunks_de_articulo(a, query_toks)
        # ordenar chunks DENTRO del articulo por solape lexico con la query
        qset = set(query_toks)
        def _solape(reg):
            return len(qset & set(_tok(str(reg.get("texto", "")))))
        regs_ord = sorted(regs, key=_solape, reverse=True)
        chunks_por_art[a] = [{"chunk": r, "_articulo": a, "_solape": _solape(r)} for r in regs_ord]

    # RANKING INTERLEAVED (round-robin): el ORDEN DEL ROUTER domina.
    # El router ya decidio que articulos son relevantes y en que orden; el ranking
    # interno NO debe re-juzgar eso por solape lexico (ese fue el bug que hundia
    # Art.67 porque "corralon" no es literal en su texto). En su lugar, tomamos el
    # MEJOR chunk de cada articulo en orden del router, luego el 2o de cada uno, etc.
    # Los del router (en su orden), luego red coloquial (alta confianza), luego BM25.
    # Asi los ~4-6 articulos del router quedan GARANTIZADOS en el Top-8 que ve Sonnet.
    router_set = set(arts_router)
    # Conjunto de PRIORIDAD: router + coloquial reciben bonus y van al frente del orden.
    prioridad_set = set(arts_router) | set(arts_coloquial)
    # prioridad de articulo: router (orden), luego coloquial nuevos, luego red bm25
    orden_arts = (
        arts_router
        + [a for a in arts_coloquial if a not in router_set]
        + [a for a in arts_final if a not in prioridad_set]
    )
    items: List[dict] = []
    ronda = 0
    while True:
        agrego = False
        for a in orden_arts:
            lst = chunks_por_art.get(a, [])
            if ronda < len(lst):
                items.append(lst[ronda])
                agrego = True
        if not agrego:
            break
        ronda += 1

    if verbose:
        print(f"  [ROUTER] arts={arts_router} | razon=\"{razon}\"")
        print(f"  [COLOQUIAL] arts={arts_coloquial}")
        print(f"  [BM25 red] arts={arts_bm25}")
        print(f"  [UNION] arts={arts_final}")
        print(f"  [INTERLEAVE] {len(items)} chunks, orden por articulo: {orden_arts}")

    # Asignar rerank_score (0-10) DECRECIENTE por posicion interleaved + bonus router,
    # para que generar_respuesta (que ordena por rerank_score) respete este orden.
    n = len(items)
    for i, it in enumerate(items):
        base = 10.0 * (1.0 - i / max(n, 1))          # decreciente por posicion
        bonus = 1.0 if it["_articulo"] in prioridad_set else 0.0
        it["rerank_score"] = round(min(10.0, base + bonus), 2)
        it["score"] = it["rerank_score"]
        it["_router"] = it["_articulo"] in router_set

    meta = {
        "suficiente": bool(items),
        "bloqueado": False,
        "iteraciones": 1,
        "estrategia": "router_A",
        "articulos_router": arts_router,
        "articulos_coloquial": arts_coloquial,
        "articulos_bm25_red": arts_bm25,
        "articulos_final": arts_final,
        "razon_router": razon,
        "n_chunks": len(items),
    }
    return items, meta


# ---------------------------------------------------------------------------
# ADAPTADOR drop-in: firma identica a search.buscar_con_evaluacion()
# para que app.py despache entre estrategias con UN solo cambio de codigo.
# top_k / filtro_ciudad / max_iteraciones se aceptan por compatibilidad de
# firma; el router (corpus legal de un solo municipio, ya filtrado) no los usa.
# ---------------------------------------------------------------------------
def buscar_con_evaluacion(
    query: str,
    top_k: int = MAX_CHUNKS_LLM,
    filtro_ciudad: str = "",
    verbose: bool = False,
    api_key: str = "",
    max_iteraciones: int = 1,
) -> Tuple[List[dict], dict]:
    return buscar_con_router(query, api_key=api_key, verbose=verbose)


# ---------------------------------------------------------------------------
# CLI de prueba
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / ".env")
    api = os.getenv("ANTHROPIC_API_KEY", "")
    q = " ".join(sys.argv[1:]) or "Me pararon por los vidrios polarizados. Que multa me toca?"
    chunks, meta = buscar_con_router(q, api_key=api, verbose=True)
    print(f"\n  meta: {json.dumps({k:v for k,v in meta.items() if k!='razon_router'}, ensure_ascii=False)}")
    print(f"  razon: {meta['razon_router']}")
    print(f"\n  TOP-8 chunks que veria Sonnet:")
    for i, c in enumerate(chunks[:8]):
        ch = c["chunk"]
        print(f"    [{i+1}] art={ch.get('articulo')!r} frac={ch.get('fraccion','')!r} "
              f"score={c.get('rerank_score')} router={c.get('_router')}")
        print(f"        {str(ch.get('texto',''))[:90].replace(chr(10),' ')}")
