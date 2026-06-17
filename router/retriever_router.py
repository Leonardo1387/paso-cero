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
import threading
import contextvars
from collections import OrderedDict
from pathlib import Path
from typing import List, Dict, Tuple, Optional

try:                       # importado como paquete: router.retriever_router
    from . import ciudades as _ciudades
except ImportError:        # importado con router/ directamente en sys.path
    import ciudades as _ciudades  # type: ignore

BASE_DIR = Path(__file__).parent.parent
# Rutas legacy (compat): ahora las resuelve router.ciudades por-ciudad. Se conservan
# como alias de la ciudad por defecto para imports historicos.
META_JSON = Path(str(_ciudades.paths_ciudad("")["metadata"]))
CATALOGO_JSON = Path(str(_ciudades.paths_ciudad("")["catalogo"]))
LEXICO_JSON = Path(str(_ciudades.paths_ciudad("")["lexico"]))

MODELO_ROUTER = "claude-haiku-4-5"     # mismo modelo rapido que usa el repo
MAX_CHUNKS_LLM = 8                      # debe coincidir con search.MAX_CHUNKS_LLM
BM25_RED_TOP_ARTS = 4                  # arts extra de la red lexica
CAJON_MAX_CHUNKS = 6                   # tope de chunks a extraer de un cajon de sastre
MAX_CIUDADES_EN_RAM = 3                # registro LRU: cuantos corpus mantener cargados

# ---------------------------------------------------------------------------
# MULTI-CIUDAD — registro de corpus POR CIUDAD (sin estado mutable global).
# ---------------------------------------------------------------------------
# Cada ciudad tiene su propio "estado" (dict inmutable tras construirse):
#   {ciudad, corpus, by_art, catalogo, lexico, bm25_art, bm25_art_ids}
# El registro es un LRU acotado a MAX_CIUDADES_EN_RAM. Soporta N usuarios en CDMX
# y M en otra ciudad CONCURRENTEMENTE: la ciudad en curso viaja por un ContextVar
# (aislado por hilo/contexto async), NO por una global "ciudad activa". Asi una
# request de la Ciudad B jamas contamina a una request de la Ciudad A en vuelo.
_CIUDADES: "OrderedDict[str, dict]" = OrderedDict()
_CARGA_LOCK = threading.Lock()    # protege solo construccion/eviccion del registro
_ESTADO_VAR: "contextvars.ContextVar[Optional[dict]]" = contextvars.ContextVar(
    "estado_ciudad", default=None
)

# Compat: globals historicos. Quedan como ALIAS del estado de la ciudad por defecto
# (CDMX) tras llamar _cargar(). Tests y call-sites viejos que leen rr._BY_ART siguen
# funcionando (el probe de presupuesto monkeypatchea _router_haiku y lee _BY_ART).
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


def _construir_estado(ciudad_norm: str) -> dict:
    """Construye el estado completo de UNA ciudad (corpus + by_art + catalogo +
    lexico + BM25). Logica identica a la carga original; solo cambia que escribe a
    un dict local (no a globals), para soportar varias ciudades en RAM a la vez."""
    rutas = _ciudades.paths_ciudad(ciudad_norm)
    corpus = json.loads(Path(str(rutas["metadata"])).read_text(encoding="utf-8"))
    # FIX DEDUP (causa raiz de la alucinacion de multa): el indice puede contener
    # DOS chunkeos del mismo PDF. structure_aware es el limpio (uno por fraccion con
    # encabezado [Art.X | Frac.Y]). Si existe, nos quedamos SOLO con el. Filtrado en
    # memoria: no toca el indice; 100% reversible y $0/query.
    _sa = [r for r in corpus if r.get("chunking_strategy") == "structure_aware"]
    if _sa:
        corpus = _sa
    by_art: Dict[str, List[dict]] = {}
    for r in corpus:
        a = str(r.get("articulo", "")).strip()
        if a:
            by_art.setdefault(a, []).append(r)
    for a in by_art:
        by_art[a].sort(key=lambda r: (r.get("num_chunk", 0), r.get("offset_inicio", 0)))

    catalogo = json.loads(Path(str(rutas["catalogo"])).read_text(encoding="utf-8"))

    # Red DETERMINISTA concepto-coloquial -> articulos (capa de recall, $0/query).
    lexico: List[dict] = []
    try:
        _lex_raw = json.loads(Path(str(rutas["lexico"])).read_text(encoding="utf-8"))
        for c in _lex_raw.get("conceptos", []):
            pats = [re.compile(p) for p in c.get("triggers", [])]
            arts = [str(a).strip() for a in c.get("articulos", []) if str(a).strip()]
            if pats and arts:
                lexico.append({"concepto": c.get("concepto", ""), "pats": pats, "arts": arts})
    except FileNotFoundError:
        lexico = []

    # Indice BM25 a nivel articulo: cada "documento" = titulo + terminos + texto del art
    from rank_bm25 import BM25Okapi
    corpus_tokens = []
    bm25_ids: List[str] = []
    cat_by_art = {e["articulo"]: e for e in catalogo["articulos"]}
    for a in sorted(by_art, key=lambda x: (0, int(x)) if x.isdigit() else (1, x)):
        ce = cat_by_art.get(a, {})
        blob = (ce.get("titulo_verbatim", "") + " " +
                " ".join(ce.get("terminos_clave", [])) + " " +
                " ".join(str(r.get("texto", "")) for r in by_art[a]))
        corpus_tokens.append(_tok(blob))
        bm25_ids.append(a)
    bm25_art = BM25Okapi(corpus_tokens)

    return {
        "ciudad": ciudad_norm,
        "corpus": corpus,
        "by_art": by_art,
        "catalogo": catalogo,
        "lexico": lexico,
        "bm25_art": bm25_art,
        "bm25_art_ids": bm25_ids,
    }


def _sync_globals_compat(estado: dict) -> None:
    """Refleja el estado de CDMX en los globals historicos (_BY_ART, _CORPUS, ...).
    Solo para compat con tests/call-sites viejos. La ruta multi-ciudad NO los usa."""
    global _CORPUS, _BY_ART, _CATALOGO, _LEXICO, _BM25_ART, _BM25_ART_IDS
    _CORPUS = estado["corpus"]
    _BY_ART = estado["by_art"]
    _CATALOGO = estado["catalogo"]
    _LEXICO = estado["lexico"]
    _BM25_ART = estado["bm25_art"]
    _BM25_ART_IDS = estado["bm25_art_ids"]


def obtener_estado(ciudad: str = "") -> dict:
    """Devuelve el estado (corpus+indices) de `ciudad`, construyendolo perezosamente.
    Mantiene un registro LRU acotado a MAX_CIUDADES_EN_RAM. Thread-safe: la
    construccion se serializa con _CARGA_LOCK (solo file I/O + BM25, sin red/LLM ->
    cero riesgo de deadlock con los pools de search.py)."""
    ckey = _ciudades.normalizar(ciudad)
    estado = _CIUDADES.get(ckey)
    if estado is not None:
        _CIUDADES.move_to_end(ckey)   # marcar como usada recientemente (LRU)
        return estado
    with _CARGA_LOCK:
        estado = _CIUDADES.get(ckey)
        if estado is not None:
            _CIUDADES.move_to_end(ckey)
            return estado
        estado = _construir_estado(ckey)
        _CIUDADES[ckey] = estado
        _CIUDADES.move_to_end(ckey)
        # Eviccion LRU si excedimos el tope de ciudades en RAM.
        while len(_CIUDADES) > MAX_CIUDADES_EN_RAM:
            _CIUDADES.popitem(last=False)
        if ckey == _ciudades.CIUDAD_DEFECTO:
            _sync_globals_compat(estado)
        return estado


def _estado_actual() -> dict:
    """Estado de la ciudad en curso para ESTE contexto (ContextVar). Si no se fijo
    una ciudad (callers viejos), cae a la ciudad por defecto (CDMX)."""
    est = _ESTADO_VAR.get()
    if est is None:
        est = obtener_estado(_ciudades.CIUDAD_DEFECTO)
    return est


def _cargar(ciudad: str = "") -> None:
    """Compat + carga: asegura que `ciudad` (default CDMX) este en RAM y sincroniza
    los globals historicos. Los tests llaman rr._cargar() sin args y leen rr._BY_ART."""
    estado = obtener_estado(ciudad)
    if _ciudades.normalizar(ciudad) == _ciudades.CIUDAD_DEFECTO:
        _sync_globals_compat(estado)




# ---------------------------------------------------------------------------
# 1. ROUTER (Haiku)
# ---------------------------------------------------------------------------
# PROMPT NEUTRAL POR-CIUDAD (fix fuga global): la base NO nombra ninguna ciudad
# ni cita numeros de articulo. El nombre de la jurisdiccion y las reglas de
# desambiguacion ESPECIFICAS de cada reglamento salen de los DATOS del catalogo
# de la ciudad en curso (_meta.ciudad / _meta.reglas_router), nunca del codigo.
# Asi CARRETERAS-FEDERAL jamas hereda los Art.37/38/10 de CDMX. Agregar una
# ciudad = (opcional) soltar su string reglas_router en su catalogo. Cero codigo.
ROUTER_SYSTEM_BASE = (
    "Eres un enrutador juridico experto en el reglamento de transito vigente "
    "para la jurisdiccion: {jurisdiccion}. Recibes la pregunta de un ciudadano "
    "(lenguaje coloquial) y un catalogo de articulos. Tu unica tarea es decidir "
    "QUE ARTICULOS contienen la respuesta.\n"
    "Reglas:\n"
    "- Traduce el lenguaje coloquial a los conceptos del reglamento. Ejemplos: "
    "'corralon' = remision/deposito/grua; 'WhatsApp/mensaje manejando' = dispositivo "
    "de comunicacion/distractor; 'me pararon' = infraccion/sancion.\n"
    "{reglas_especificas}"
    "- Incluye TODOS los articulos relevantes: la conducta infractora, la sancion "
    "(multa/UMA) y las consecuencias (remision, puntos, licencia) si aplican.\n"
    "- Si la pregunta defiende al conductor (ej. licencia vigente, no excedio el "
    "limite), incluye tambien el articulo que lo respalda.\n"
    "- Devuelve SOLO JSON valido, sin texto adicional."
)

# Compat: algunos call-sites/tests historicos podrian referenciar ROUTER_SYSTEM.
# Queda como alias de la base neutral (sin ciudad). La ruta real arma el prompt
# por-ciudad con _router_system_para().
ROUTER_SYSTEM = ROUTER_SYSTEM_BASE


def _router_system_para(estado: dict) -> str:
    """Arma el system prompt del router POR CIUDAD ($0, deterministico).

    Inyecta el nombre de la jurisdiccion (catalogo `_meta.ciudad`) y, si existen,
    las reglas de desambiguacion especificas de ese reglamento (`_meta.reglas_router`,
    string ya formateado o lista de bullets). Si una ciudad no define reglas_router,
    el prompt simplemente no lleva reglas especificas: queda limpio y sin sesgo.
    """
    meta = (estado.get("catalogo") or {}).get("_meta", {}) or {}
    jurisdiccion = str(meta.get("ciudad") or "").strip() or "la jurisdiccion configurada"
    reglas = meta.get("reglas_router", "")
    if isinstance(reglas, (list, tuple)):
        reglas = "".join(
            (str(r).rstrip("\n") if str(r).lstrip().startswith("-")
             else f"- {str(r).strip()}") + "\n"
            for r in reglas if str(r).strip()
        )
    reglas = str(reglas or "")
    if reglas and not reglas.endswith("\n"):
        reglas += "\n"
    return ROUTER_SYSTEM_BASE.format(jurisdiccion=jurisdiccion, reglas_especificas=reglas)

ROUTER_USER_TMPL = (
    "PREGUNTA DEL CIUDADANO:\n{query}\n\n"
    "CATALOGO DE ARTICULOS (numero | titulo | terminos):\n{catalogo}\n\n"
    "Responde con este JSON exacto:\n"
    '{{"articulos": ["<num>", ...], "razon": "<1 frase>"}}\n'
    "Incluye entre 1 y 6 articulos, ordenados del mas al menos relevante."
)


def _catalogo_compacto() -> str:
    catalogo = _estado_actual()["catalogo"]
    lineas = []
    for e in catalogo["articulos"]:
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
            system=_router_system_para(_estado_actual()),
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
    # filtrar a articulos que existen en el corpus de la ciudad en curso
    by_art = _estado_actual()["by_art"]
    arts = [a for a in arts if a in by_art]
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
    est = _estado_actual()
    lexico = est["lexico"]
    by_art = est["by_art"]
    if not lexico:
        return []
    qn = _norm(query)
    out: List[str] = []
    for c in lexico:
        if any(p.search(qn) for p in c["pats"]):
            for a in c["arts"]:
                if a in by_art and a not in out:
                    out.append(a)
    return out


# ---------------------------------------------------------------------------
# 2. RED BM25 (lexica) a nivel articulo
# ---------------------------------------------------------------------------
def _red_bm25(query: str, top_n: int = BM25_RED_TOP_ARTS) -> List[str]:
    toks = _tok(query)
    if not toks:
        return []
    est = _estado_actual()
    scores = est["bm25_art"].get_scores(toks)
    ranked = sorted(zip(est["bm25_art_ids"], scores), key=lambda x: -x[1])
    out = []
    cat_by_art = {e["articulo"]: e for e in est["catalogo"]["articulos"]}
    for a, sc in ranked:
        if sc <= 0:
            break
        # excluir cajon de sastre de la red automatica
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
    est = _estado_actual()
    cat_by_art = {e["articulo"]: e for e in est["catalogo"]["articulos"]}
    regs = est["by_art"].get(art, [])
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
    ciudad: str = "",
) -> Tuple[List[dict], dict]:
    """
    Recuperador Opcion A. Salida compatible con buscar_con_evaluacion():
      (chunks, meta) donde chunks = [{"chunk": registro, "rerank_score": float, ...}]

    `ciudad` (default CDMX) selecciona el corpus. Se fija en un ContextVar durante
    TODA la ejecucion para que los helpers (_router_haiku, _red_coloquial, _red_bm25,
    _chunks_de_articulo) lean el estado de ESA ciudad sin parametro extra. Aislado
    por contexto -> seguro para requests concurrentes de ciudades distintas.
    """
    estado = obtener_estado(ciudad)
    _token = _ESTADO_VAR.set(estado)
    try:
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
            print(f"  [CIUDAD] {estado['ciudad']}")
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
            "ciudad": estado["ciudad"],
            "articulos_router": arts_router,
            "articulos_coloquial": arts_coloquial,
            "articulos_bm25_red": arts_bm25,
            "articulos_final": arts_final,
            "razon_router": razon,
            "n_chunks": len(items),
        }
        return items, meta
    finally:
        _ESTADO_VAR.reset(_token)


# ---------------------------------------------------------------------------
# ADAPTADOR drop-in: firma identica a search.buscar_con_evaluacion()
# para que app.py despache entre estrategias con UN solo cambio de codigo.
# top_k / max_iteraciones se aceptan por compatibilidad de firma; el router
# (corpus de un solo municipio) no los usa. filtro_ciudad SI se respeta ahora:
# selecciona el corpus de esa ciudad (antes lo ignoraba — bug multi-ciudad).
# ---------------------------------------------------------------------------
def buscar_con_evaluacion(
    query: str,
    top_k: int = MAX_CHUNKS_LLM,
    filtro_ciudad: str = "",
    verbose: bool = False,
    api_key: str = "",
    max_iteraciones: int = 1,
) -> Tuple[List[dict], dict]:
    return buscar_con_router(query, api_key=api_key, verbose=verbose, ciudad=filtro_ciudad)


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
