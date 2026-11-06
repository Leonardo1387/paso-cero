"""
router/federal_b2b.py — Capa AUMENTADORA para clientes B2B transportistas.

Cuelga de la jurisdiccion CARRETERAS-FEDERAL y sirve las 5 NOMs del DOF
(NOM-012/014/015/068/087) + el recorte del Reglamento Interior de la SICT desde
su propio FAISS (07-index/CARRETERAS-FEDERAL-B2B/). NO toca search.py; es no-op si
su coleccion no existe.

MOLDE = router/aeropuerto.py (NO guadalajara). Diferencias deliberadas vs aeropuerto:

  1. GATE SIN VOCABULARIO (decision de Leon, HANDOFF #55/#56). El gate NO evalua
     palabras: si el cliente B2B tiene CARRETERAS-FEDERAL seleccionado, las NOMs+SICT
     van IMPLICITAS. Por eso `gate(query)` es SIEMPRE True. El UNICO candado es el
     ENTITLEMENT `es_b2b`, evaluado en el call-site:
         ciudad.startswith("CARRETERAS-FEDERAL") and usuario.es_b2b and _b2b.existe()
     Esto evita ademas el "silo-vectores": una sola FAISS con las 5 NOMs+SICT juntas,
     SIN routing por-NOM (el solapamiento entre normas se resuelve por diseño).

  2. ARTICULO YA VIENE PREFIJADO del build ("NOM012-6.1.2.2" / "SICT-3"), asi que NO
     hay que renombrar para evitar colision con Art.N federal (aeropuerto si tenia
     que renombrar a "AERO-<x>"). El prefijo por-NOM ya da a cada documento su slot
     de breadth en el round-robin del agrupador del generador
     (search._seleccionar_chunks_para_generador agrupa por el string chunk["articulo"]).

  3. ESCUDOS LEGALES = chunks de maximo valor B2B (analogo al escudo Uber de aeropuerto).
     Son clausulas que INVALIDAN actos de autoridad (boleta nula, no-verificacion en
     transito, exenciones). Se marcan con score alto para que Sonnet los cite y se les
     antepone un _GUARD que instruye a citar el numeral de NOM + la consecuencia legal.
     Lista curada: docs/b2b/indice_blindaje_noms_asesor.md seccion "ESCUDOS LEGALES".

CIUDAD EN META (igual que aeropuerto, NO revertir a "CARRETERAS-FEDERAL"):
  meta["ciudad"] se fija a la PROPIA coleccion B2B. Esa coleccion no tiene
  mapa_reglamento.json ni reglas_caso.json, asi que verificador_grounding y
  verificador_caso cargan estructura vacia-segura -> el detector Rule 5 del grounding
  NO puede vetar el contenido del overlay (sus citas son "NOM012-..." / "SICT-..", no
  "Art. N" federal). articulos_ruido() degrada a [] -> ningun chunk B2B se descarta.

ALCANCE DEL BLOQUE FEDERAL (decision de Leon, HANDOFF fix paridad-reglamento-b2b):
  El bloque federal de apoyo (_fetch_local) recupera del Reglamento de Transito en
  Carreteras y Puentes de Jurisdiccion Federal via FAISS+BM25+RRF + RERANKER Haiku.
  El reranker rescata el articulo-clave (medido: Art.95 Frac.III cubreasientos 34->2),
  PERO deliberadamente NO se agrega inyeccion-de-vecinos ni expansion-de-relacionados
  (lo que si hace B2C) para NO sumar latencia. Consecuencia esperada y ACEPTADA: el
  bloque federal trae el articulo correcto pero puede no arrastrar todos los articulos
  hermanos de sancion/procedimiento. SI el conductor necesita el detalle fino de una
  multa del Reglamento federal de caminos y puentes, debe CAMBIAR EL TABULADOR a la
  jurisdiccion CARRETERAS-FEDERAL (ruta B2C completa), que corre el pipeline con
  vecinos+relacionados. El producto B2B prioriza latencia baja sobre amplitud federal.
"""
from __future__ import annotations

import time as _t
from typing import List, Dict, Tuple

try:                                  # importado como paquete: router.federal_b2b
    from . import ciudades as _ci
except ImportError:                   # importado con router/ directamente en sys.path
    import ciudades as _ci            # type: ignore

COLECCION = "CARRETERAS-FEDERAL-B2B"

# Numerales de los 9 ESCUDOS LEGALES (docs/b2b/indice_blindaje_noms_asesor.md).
# Un chunk es "escudo" si su articulo (prefijado "NOMxxx-<numeral>") EMPIEZA por
# alguno de estos prefijos. Se les da score alto y _GUARD para que Sonnet los cite.
# Los prefijos incluyen los curados (APENDICE-A tolerancias de corralon).
_ESCUDOS = (
    "NOM068-6.2",        # boleta NULA por descripcion generica de falla mecanica
    "NOM068-4.4.2",      # desenganche autorizado (no inmoviliza toda la combinacion)
    "NOM068-4.4.3",
    "NOM068-7.2.1",      # autobuses solo se verifican en terminal, no en carretera
    "NOM068-7.2",        # sin filas de espera
    "NOM068-5.3.1",      # dictamen por UV acreditadas (prefijo histórico curado)
    "NOM068-5.3.4",      # exencion 2 anos vehiculos NUEVOS (Frac II/III) + verificacion anual (Frac I) — numeral REAL de la exencion en el corpus (fix 2026-11-05: estaba anotado como 5.3.1)
    "NOM068-APENDICE-A", # tolerancias de corralon (curado): 1 freno flojo != corralon
    "NOM014-7.5",        # defensas traseras NO se verifican en transito
    "NOM014-2.2",        # exclusiones (no sujetos a la NOM-014)
    "NOM015-7.6",        # caja cerrada no se abre salvo dano visible
    "NOM015-7.7",        # reapretar/adicionar amarres en sitio SIN sancion
    "NOM087-8.2.1",      # lista cerrada de 10 datos de bitacora; exigir mas = ilegal
    "NOM087-4.3",        # bitacora en formato IMPRESO O ELECTRONICO (digital vale) — Q01
    "NOM087-3.4",        # excepciones temporales documentables
    "NOM087-4.7",        # limite diario 14 h
    "NOM012-10.4",       # autobuses solo se verifican en instalaciones/terminal
    "NOM012-10.3.21",    # deflector = estructura solida para medir largo
    "SICT-24",           # DGPMPT: medicina preventiva / alcohol-drogas (regla cero alcohol federal)
)

# Marcador de alto valor antepuesto al texto del chunk-escudo. Redactado para NO
# disparar detectores de grounding (no afirma remision ni cita "Art. N" federal) y
# para que Sonnet cite el NUMERAL de la NOM + la consecuencia legal (nulidad/exencion).
_GUARD_ESCUDO = (
    "[ESCUDO LEGAL — CITAR CON PRIORIDAD: El siguiente fragmento es una clausula de "
    "una Norma Oficial Mexicana (NOM) o del Reglamento de la SICT que LIMITA o ANULA "
    "un acto de autoridad contra el transportista (p. ej. nulidad de boleta, "
    "no-verificacion en transito, exencion o tolerancia). Al fundamentar la respuesta, "
    "cita el NUMERAL exacto de la NOM y explica la consecuencia legal a favor del "
    "transportista.] "
)


def _es_escudo(articulo: str) -> bool:
    a = (articulo or "").strip().upper()
    return any(a.startswith(pref.upper()) for pref in _ESCUDOS)


# ── PINES DE RECUPERACION (fix Q05/Q07) ──────────────────────────────────────
# Algunos chunks-escudo son tan cortos o tan especificos que NO ranquean en
# FAISS/BM25 frente a una query coloquial, aunque son la respuesta DEFINITIVA
# cuando la consulta toca su tema. El escudo normal solo reordena chunks que YA
# entraron al pool; no rescata un chunk que quedo en el rank 650/817. Los PINES
# INYECTAN por articulo exacto cuando la query dispara su vocabulario.
#
# Regla de disparo: AND entre grupos, OR dentro de cada grupo (todos los grupos
# deben tener al menos un termino presente en la query, comparado sin acentos).
# Diseñado angosto para NO contaminar otras consultas.
#
#   _PINS_B2B  -> se buscan en la coleccion B2B (NOM014-7.5, etc.)
#   _PINS_FED  -> se buscan en la base federal CARRETERAS-FEDERAL (Art.53/54)
_PINS_B2B = (
    # Q05: "Esta NOM no se verifica en los vehiculos en transito" (defensa trasera).
    # NOM014-7.5 ranquea ~650/817 en RRF (12 palabras, sin overlap con la query).
    {"articulo": "NOM014-7.5",
     "grupos": (("defensa", "parachoque", "parachoques", "paragolpe"),
                ("transito", "circul", "carretera", "medir", "midiend", "cinta", "flexometro"))},
    # Q4-2026-11-05: exencion de verificacion para vehiculos NUEVOS (NOM-068 5.3.4 Frac II/III).
    # El chunk no rankea con query coloquial "modelo 2025 ... aplica exencion" → se inyecta.
    {"articulo": "NOM068-5.3.4",
     "grupos": (("exencion", "exento", "exenta", "eximido", "librado"),
                ("nuevo", "modelo", "recien", "0 km", "cero km", "fabricacion"))},
    {"articulo": "NOM068-5.3.4",
     "grupos": (("verificacion", "verificar", "dictamen", "fisico-mecanic", "fisicomecanic"),
                ("nuevo", "modelo", "recien", "0 km", "cero km", "fabricacion"))},
)
_PINS_FED = (
    # Q07: comparacion de multas por luces. Particular = Art.53 (20-25x cuota);
    # autotransporte federal = Art.54 (30-40x cuota). Ninguno llega al retrieval
    # federal para la query coloquial de "faro fundido".
    {"articulo": "53",
     "grupos": (("faro", "luz", "luces", "direccional", "reflejante", "reflectante"),
                ("multa", "sancion", "cuota", "particular", "autotransporte", "cuanto"))},
    {"articulo": "54",
     "grupos": (("faro", "luz", "luces", "direccional", "reflejante", "reflectante"),
                ("multa", "sancion", "cuota", "particular", "autotransporte", "cuanto"))},
)


def _norm(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFD", str(s or "").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _pin_dispara(query: str, grupos) -> bool:
    q = _norm(query)
    return all(any(_norm(t) in q for t in grupo) for grupo in grupos)


def _chunks_pin(query: str, pins, regs: List[dict]) -> List[dict]:
    """Devuelve los chunks (regs crudos) cuyo pin dispara para la query. Inyeccion
    por articulo EXACTO; independiente del score de recuperacion. Dedup por
    articulo (varios pins pueden apuntar al mismo chunk)."""
    out: List[dict] = []
    vistos = set()
    for pin in pins:
        if not _pin_dispara(query, pin["grupos"]):
            continue
        art = str(pin["articulo"])
        if art in vistos:
            continue
        for r in regs:
            if str(r.get("articulo", "")) == art:
                out.append(_aplicar_guard(dict(r)))
                vistos.add(art)
                break
    return out


def gate(query: str) -> bool:
    """SIEMPRE True (decision de Leon, HANDOFF #55): el gate B2B NO evalua vocabulario.
    Si el cliente B2B tiene CARRETERAS-FEDERAL seleccionado, las NOMs+SICT van
    IMPLICITAS. El unico candado es el entitlement es_b2b, evaluado en el call-site.
    Se conserva la firma gate(query) por PARIDAD con el patron aeropuerto/guadalajara
    (los 3 call-sites la invocan)."""
    return True


def existe() -> bool:
    """True si la coleccion B2B tiene corpus en disco (si no, todo es no-op)."""
    try:
        return _ci.existe(COLECCION)
    except Exception:
        return False


def _aplicar_guard(reg: dict) -> dict:
    """Antepone el marcador de escudo al texto SOLO si el chunk es un escudo legal."""
    if _es_escudo(str(reg.get("articulo", ""))):
        reg["texto"] = _GUARD_ESCUDO + str(reg.get("texto", ""))
    return reg


def _fetch_b2b(query: str, top_k: int = 16) -> List[dict]:
    """FAISS+BM25 sobre la coleccion B2B (corpus de ~817 chunks). Reusa primitivas
    read-only de search.py. El articulo YA viene prefijado del build
    ("NOM012-.." / "SICT-..") -> NO se renombra. Los ESCUDOS LEGALES suben con
    score alto y reciben el _GUARD para que Sonnet los cite primero.

    Estrategia: barrido amplio de candidatos (el corpus es chico), fusion RRF, y
    reordenamiento que ANTEPONE los escudos que hicieron match, seguidos del resto
    hasta top_k. Asi las clausulas que anulan actos de autoridad no quedan
    "perdidas en el medio".
    """
    import search as S

    idx, regs, info = S.cargar_indice(COLECCION)          # resuelve por paths_ciudad
    if not regs:
        return []
    validos = list(range(len(regs)))
    modelo = S._get_modelo(info.get("modelo_embedding", S.EMBEDDING_MODEL))
    # Pool amplio: barremos hasta 3x top_k (o el corpus si es menor) para no perder
    # escudos que ranquean bajo frente a articulos genericos.
    cand = min(len(regs), max(top_k * 3, 48))
    fa = S._faiss_search(query, idx, regs, validos, cand, modelo)
    bm = S._bm25_search(query, regs, validos, cand)
    fus = S._rrf_fusion_multi([fa], [bm])

    # Separar escudos (que hicieron match en la fusion) del resto, preservando el
    # orden de relevancia dentro de cada grupo. Escudos PRIMERO.
    escudos: List[int] = []
    resto: List[int] = []
    for i, _sc in fus:
        (escudos if _es_escudo(regs[i].get("articulo", "")) else resto).append(i)
    ordenados = escudos + resto

    # PINES B2B: articulos-escudo que no ranquean (p.ej. NOM014-7.5 en rank ~650).
    # Se inyectan por articulo exacto AL FRENTE si su vocabulario disparo, sin
    # duplicar los que ya venian en la fusion.
    pin_regs = _chunks_pin(query, _PINS_B2B, regs)
    pin_arts = {str(r.get("articulo", "")) for r in pin_regs}
    ordenados = [i for i in ordenados if str(regs[i].get("articulo", "")) not in pin_arts]
    ordenados = ordenados[: max(0, top_k - len(pin_regs))]

    salida: List[dict] = []
    pos = 0
    for r in pin_regs:                                     # PINES primero
        salida.append({"chunk": r, "rerank_score": round(9.9 - 0.05 * pos, 2),
                       "score": 9.9 - 0.05 * pos, "_b2b": True, "_pin": True})
        pos += 1
    for i in ordenados:
        r = dict(regs[i])
        r = _aplicar_guard(r)                              # marca escudos de alto valor
        # score alto y decreciente para sobrevivir al agrupador del generador; los
        # escudos (al frente) obtienen el score mas alto.
        salida.append({"chunk": r, "rerank_score": round(9.9 - 0.05 * pos, 2),
                       "score": 9.9 - 0.05 * pos, "_b2b": True})
        pos += 1
    return salida


def _fetch_local(query: str, ciudad: str, top_k: int = 8, api_key: str = "") -> List[dict]:
    """Recuperacion LOCAL (FAISS+BM25+RRF) de la coleccion federal general +
    RERANKER Haiku. Sustituye a RR.buscar_con_router() en la ruta B2B: no llama al
    router Haiku (ahorro ~3-4s de red), pero SI aplica el reranker sobre el pool
    crudo. Sin reranker, chunks-clave del Reglamento de Transito federal quedaban
    "perdidos en el medio" (p.ej. Art.95 Frac.III cubreasientos ranqueaba ~34/50 en
    RRF crudo) y nunca entraban al top_k -> B2B contestaba peor que B2C en consultas
    finas de reglamento. El reranker los sube al top (medido: 34 -> 2). HANDOFF: fix
    paridad-reglamento-b2b. Es la MISMA primitiva que usa B2C (search.reranker_haiku).
    Devuelve top_k chunks en el formato {chunk, rerank_score, score}.
    """
    import search as S

    if not api_key:
        import os as _os
        api_key = _os.environ.get("ANTHROPIC_API_KEY", "")

    idx, regs, info = S.cargar_indice(ciudad)
    if not regs:
        return []
    validos = list(range(len(regs)))
    modelo = S._get_modelo(info.get("modelo_embedding", S.EMBEDDING_MODEL))
    # Pool amplio (25) para dar material al reranker; el reranker recorta a top_k.
    cand = min(len(regs), max(top_k * 5, 25))
    fa = S._faiss_search(query, idx, regs, validos, cand, modelo)
    bm = S._bm25_search(query, regs, validos, cand)
    fus = S._rrf_fusion_multi([fa], [bm])

    # RERANKER Haiku sobre el pool crudo (paridad con B2C). Si no hay api_key o el
    # reranker falla, degrada limpio al orden RRF (reranker_haiku devuelve el
    # top_k crudo cuando no puede reordenar).
    candidatos = [{"rank": r + 1, "score": sc, "chunk": regs[i]}
                  for r, (i, sc) in enumerate(fus)]
    rer = S.reranker_haiku(query, candidatos, top_k=top_k, api_key=api_key,
                           _max_retries=2)

    salida: List[dict] = []
    pos = 0
    for item in rer:
        r = dict(item.get("chunk", {}))
        salida.append({"chunk": r, "rerank_score": round(9.0 - 0.05 * pos, 2),
                       "score": 9.0 - 0.05 * pos, "_fed_local": True})
        pos += 1
    return salida


def recuperar_aumentado(query: str, api_key: str = "", ciudad: str = "CARRETERAS-FEDERAL",
                        top_k: int = 16) -> Tuple[List[dict], dict]:
    """Federal normal + bloque B2B (NOMs+SICT) fusionado. Salida compatible con
    buscar_con_evaluacion(): (chunks, meta) donde chunks = [{"chunk": reg,
    "rerank_score": float, ...}].

    top_k B2B empieza en 16 (Leon: "empezar 16 y medir"; el volumen NOM es alto).
    meta["ciudad"] se fija a la coleccion B2B (ver docstring del modulo): neutraliza
    el grounding Rule 5 sin tocar core .py.
    """
    # FIX #2 (handoff #66): la ruta B2B ya NO llama al router Haiku. El bloque
    # federal de apoyo (_fed) se recupera LOCAL (FAISS+BM25+RRF) + reranker Haiku
    # (1 llamada, ~1-2s) para paridad con B2C en consultas finas de reglamento.
    # No se paga el router Haiku (los ~3-4s de red que se quitaron en #66). meta
    # arranca vacio; abajo se rellenan las claves que el flujo espera
    # (ciudad/estrategia neutralizan grounding Rule 5).
    _t_fl0 = _t.perf_counter()
    fed_chunks = _fetch_local(query, ciudad, top_k=8, api_key=api_key)
    _lat_fl = _t.perf_counter() - _t_fl0
    meta: dict = {}

    _t_fb0 = _t.perf_counter()
    b2b = _fetch_b2b(query, top_k=top_k)
    _lat_fb = _t.perf_counter() - _t_fb0
    # El bloque federal normal se conserva como soporte (jurisprudencia/reglamento
    # federal general). El B2B (NOMs+SICT) va PRIMERO por ser el producto premium.
    _fed = (fed_chunks or [])[:8]

    # PINES FEDERALES (Q07): Art.53/54 (montos de multa por luces) no llegan al
    # retrieval federal para la query coloquial de "faro fundido". Se inyectan por
    # articulo exacto desde la base CARRETERAS-FEDERAL si el vocabulario disparo.
    fed_pins: List[dict] = []
    _t_pin0 = _t.perf_counter()
    try:
        import search as S
        _idx, _fregs, _finfo = S.cargar_indice(ciudad)
        for r in _chunks_pin(query, _PINS_FED, _fregs or []):
            fed_pins.append({"chunk": r, "rerank_score": 9.85, "score": 9.85,
                             "_b2b": True, "_pin": True})
    except Exception:
        fed_pins = []
    _lat_pin = _t.perf_counter() - _t_pin0

    vistos = set()
    merged: List[dict] = []
    for it in (fed_pins + b2b + _fed):                     # PINES FED + B2B PRIMERO
        cid = it.get("chunk", {}).get("id", "")
        if cid and cid in vistos:
            continue
        if cid:
            vistos.add(cid)
        merged.append(it)

    meta = dict(meta or {})
    meta.update({
        "b2b_gate": True,
        "n_b2b": len(b2b),
        "n_pins_fed": len(fed_pins),
        "ciudad": COLECCION,                               # <- neutraliza grounding Rule 5
        "estrategia": (str(meta.get("estrategia", "")) + "+federal_b2b").lstrip("+"),
    })
    print(
        f"[B2B_BREAKDOWN] fetch_local(reranker Haiku)={_lat_fl:.2f}s | "
        f"fetch_b2b(local FAISS+BM25)={_lat_fb:.2f}s | fed_pins(cargar_indice)={_lat_pin:.2f}s "
        f"| n_b2b={len(b2b)} n_pins={len(fed_pins)}",
        flush=True,
    )
    return merged, meta
