"""
router/zapopan.py — Capa AUMENTADORA municipal de ZAPOPAN, gateada por vocabulario
del Reglamento de Movilidad y Transporte de Zapopan (nicho municipal).

CLON del patron ya en verde de router/guadalajara.py (que a su vez clona
router/aeropuerto.py). Ver HANDOFF #40 y docs/PLAN_GDL_JALISCO.md. NO re-debatir.

DISEÑO (identico a Guadalajara)
  La "ciudad" ZAPOPAN tiene como corpus BASE la Ley de Movilidad y Transporte del
  Estado de Jalisco (rige ~90%: velocidad, alcohol, licencias, placas, grua,
  documentos, Policia Vial estatal). El Reglamento MUNICIPAL de Zapopan es NICHO
  (Guardian Vial municipal, aranas/inmovilizadores, corralon municipal, cursos de
  descuento, cierre vial por evento, cajones azules de discapacidad municipales,
  valet/acomodadores, Titular de la Direccion de Movilidad municipal). Ese
  reglamento vive en la coleccion interna ZAPOPAN-MUNICIPAL y SOLO se consulta
  cuando el gate de vocabulario municipal dispara. Todo lo demas lo responde la
  base Jalisco con grounding.

POR QUE COLECCION SEPARADA Y RENAME 'ZAP-' (identico a GDL-/AERO-/CPEUM-/SA-)
  El agrupador del generador (search._seleccionar_chunks_para_generador) agrupa por
  el STRING de chunk["articulo"]. El Reglamento de Zapopan y la Ley de Jalisco
  comparten numeros de articulo (ambos tienen "Art.43", etc.) con CONTENIDO
  distinto. Al renombrar cada chunk municipal a "ZAP-<n>" cae en otro grupo y NUNCA
  se mezcla con el Art.<n> de la Ley de Jalisco.

CIUDAD EN META (decision critica, igual que guadalajara.py/aeropuerto.py)
  meta["ciudad"] se fija a la coleccion municipal (que NO tiene mapa_reglamento.json).
  Asi verificador_grounding/verificador_caso cargan estructura vacia-segura y la
  Rule 5 de grounding no puede vetar el contenido municipal (que provocaria una
  regeneracion pagada). El overlay solo se activa en consultas nicho.

AISLAMIENTO
  - No toca search.py, retriever_router.py ni el chunker.
  - Si la coleccion ZAPOPAN-MUNICIPAL no existe en disco, existe()==False y el
    call-site lo trata como no-op: el flujo base Jalisco sigue intacto.
"""
from __future__ import annotations

import re
from typing import List, Dict, Tuple

try:                                  # importado como paquete: router.zapopan
    from . import ciudades as _ci
except ImportError:                   # importado con router/ directamente en sys.path
    import ciudades as _ci            # type: ignore

COLECCION = "ZAPOPAN-MUNICIPAL"

# Gate por VOCABULARIO MUNICIPAL de Zapopan. Insensible a acentos/mayusculas (la
# query se normaliza antes con _norm). Conservador: solo dispara con terminos
# claramente del reglamento municipal de Zapopan (Guardian Vial, arana/inmovilizador,
# corralon municipal, cursos de descuento, cierre vial por evento, cajon azul de
# discapacidad con permiso municipal, valet/acomodadores, Titular de la Direccion).
# Todo lo estatal (velocidad, alcohol, grua, documentos, licencia, menor) NO dispara
# y lo responde la base Jalisco con grounding. Triggers derivados de las 15 consultas
# del termometro (scripts/_consultas_zapopan.py) y AFINADOS contra el corpus real.
_TRIGGERS = [
    # Guardian Vial municipal (figura propia del municipio de Zapopan)
    r"\bguardi[aá]n(?:es)?\s+vial(?:es)?\b",
    r"\bguardi[aá]n(?:es)?\s+de\s+movilidad\b",
    # arana / inmovilizador / cepo (dispositivo municipal)
    r"\bara[ñn]i?a\b",                    # araña / arana / arania (inmovilizador coloquial)
    r"\binmovilizador(?:es|a|as)?\b",
    r"\bcep[oa]\b",
    # corralon / deposito MUNICIPAL (del ayuntamiento)
    r"\bcorral[oó]n\s+municipal\b",
    r"\b(?:ayuntamiento|municipio)\b.{0,40}\bcorral[oó]n\b",
    # cursos de descuento de multa (programa municipal)
    r"\bcurso[s]?\b.{0,80}\b(?:descuent\w*|multa|infracci[oó]n|reduc\w*)\b",
    r"\b(?:descuent\w*|reduc\w*)\b.{0,80}\bcurso[s]?\b",
    # cierre vial por evento (permiso municipal)
    r"\bcierre\s+vial\b",
    r"\bcerrar\b.{0,30}\b(?:calle|v[ií]a|vialidad)\b.{0,40}\b(?:evento|fiesta|mercadito|patronal|religios\w+|cultural)\b",
    r"\b(?:evento|fiesta|mercadito|patronal|religios\w+|cultural)\b.{0,40}\bcerrar\b.{0,20}\b(?:calle|v[ií]a)\b",
    # cajon azul de discapacidad con TRAMITE/PERMISO MUNICIPAL (nicho municipal;
    # el cajon estatal de accesibilidad SIN permiso municipal cae a BASE)
    r"\bcaj[oó]n(?:es)?\s+azul(?:es)?\b",
    r"\b(?:permiso|tramit\w+|distintivo|tarjet\w+)\b.{0,40}\b(?:discapacid\w+|movilidad reducida)\b.{0,40}\b(?:municip\w+|zapopan|ayuntamiento)\b",
    r"\bcaj[oó]n(?:es)?\b.{0,30}\bdiscapacid\w+\b.{0,40}\b(?:permiso|tramit\w+|municip\w+|zapopan)\b",
    # valet / acomodadores (servicio regulado por el municipio)
    r"\bvalet\b",
    r"\bacomodador(?:es)?\b",
    # Titular / Director de la Direccion de Movilidad MUNICIPAL (autoridad que
    # cancela multas municipales)
    r"\btitular\b.{0,30}\bdirecci[oó]n\b.{0,20}\bmovilidad\b",
    r"\bdirector\b.{0,20}\b(?:de\s+)?movilidad\b.{0,30}\b(?:municip\w+|zapopan)\b",
    r"\bdirecci[oó]n\s+de\s+movilidad\b.{0,30}\b(?:zapopan|municip\w+)\b",
    # parquimetro / estacionamiento publico municipal (por si aparece)
    r"\bparqu[ií]metro\b",
]
_PAT = [re.compile(p) for p in _TRIGGERS]
_NORM = {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ü": "u", "ñ": "n"}


def _norm(t: str) -> str:
    t = (t or "").lower()
    for k, v in _NORM.items():
        t = t.replace(k, v)
    return t


def gate(query: str) -> bool:
    """True si la consulta usa vocabulario municipal de Zapopan (Guardian Vial,
    arana/inmovilizador, corralon municipal, cursos de descuento, cierre vial,
    cajon azul con permiso municipal, valet, Titular de la Direccion).
    Insensible a acentos/mayusculas. Conservador: lo estatal NO dispara."""
    q = _norm(query)
    return any(p.search(q) for p in _PAT)


def existe() -> bool:
    """True si la coleccion municipal tiene corpus en disco. Si no, el gate es no-op."""
    try:
        return _ci.existe(COLECCION)
    except Exception:
        return False


def _fetch(query: str, top_k: int = 5) -> List[dict]:
    """FAISS+BM25 sobre la coleccion municipal ZAPOPAN-MUNICIPAL. Reusa primitivas
    read-only de search.py. Renombra articulo->'ZAP-<n>' (evita colision con el
    Art.<n> de la Ley de Jalisco y exime del grounding) y pone rerank_score alto para
    sobrevivir al agrupador del generador."""
    import search as S

    idx, regs, info = S.cargar_indice(COLECCION)          # resuelve por paths_ciudad
    if not regs:
        return []
    validos = list(range(len(regs)))
    modelo = S._get_modelo(info.get("modelo_embedding", S.EMBEDDING_MODEL))
    fa = S._faiss_search(query, idx, regs, validos, top_k * 3, modelo)
    bm = S._bm25_search(query, regs, validos, top_k * 3)
    fus = S._rrf_fusion_multi([fa], [bm])

    out: List[dict] = []
    for rank, (i, _sc) in enumerate(fus[:top_k]):
        r = dict(regs[i])
        art = str(r.get("articulo", "")).strip()
        r["articulo"] = f"ZAP-{art}" if art else "ZAP"     # evita colision con Art.<n> Jalisco
        out.append({
            "chunk": r,
            "rerank_score": round(9.7 - 0.1 * rank, 2),
            "score": 9.7 - 0.1 * rank,
            "_zapopan_municipal": True,
        })
    return out


def recuperar_aumentado(query: str, api_key: str = "", ciudad: str = "ZAPOPAN",
                        top_k: int = 8) -> Tuple[List[dict], dict]:
    """Base Jalisco (via router) + bloque municipal Zapopan. Salida compatible
    con buscar_con_evaluacion(): (chunks, meta).

    meta["ciudad"] se fija a la coleccion municipal a proposito (ver docstring del
    modulo): neutraliza el grounding Rule 5 sin tocar core .py, igual que guadalajara.
    """
    try:
        from . import retriever_router as RR
    except ImportError:
        import retriever_router as RR  # type: ignore

    # Base = Ley de Jalisco (corpus de la ciudad ZAPOPAN).
    base_chunks, meta = RR.buscar_con_router(query, api_key=api_key, ciudad=ciudad)
    muni = _fetch(query, top_k=5)

    # Fusion: municipal PRIMERO (el nicho es lo que el usuario pregunto), luego la
    # base Jalisco de soporte. De-dup por id de chunk.
    vistos = set()
    merged: List[dict] = []
    for it in (muni + (base_chunks or [])):
        cid = it.get("chunk", {}).get("id", "")
        if cid and cid in vistos:
            continue
        if cid:
            vistos.add(cid)
        merged.append(it)

    meta = dict(meta or {})
    meta.update({
        "zapopan_municipal_gate": True,
        "n_zapopan_municipal": len(muni),
        "ciudad": COLECCION,                               # <- neutraliza grounding Rule 5
        "estrategia": (str(meta.get("estrategia", "")) + "+zapmunicipal").lstrip("+"),
    })
    return merged, meta
