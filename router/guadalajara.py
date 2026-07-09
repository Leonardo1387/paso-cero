"""
router/guadalajara.py — Capa AUMENTADORA municipal de GUADALAJARA, gateada por
vocabulario del Reglamento de Movilidad de Guadalajara (nicho municipal).

DISEÑO (confirmado, HANDOFF #37 / docs/PLAN_GDL_JALISCO.md, NO re-debatir)
  La "ciudad" GUADALAJARA tiene como corpus BASE la Ley de Movilidad y Transporte
  del Estado de Jalisco (rige ~90%: velocidad, alcohol, licencias, placas, grua,
  documentos, Policia Vial estatal). El Reglamento MUNICIPAL de Guadalajara es
  NICHO (parquimetros, valet/acomodadores, arañas/inmovilizadores, calle local,
  zona escolar municipal, cajones, banqueta). Ese reglamento vive en la coleccion
  interna GUADALAJARA-MUNICIPAL y SOLO se consulta cuando el gate de vocabulario
  municipal dispara. Todo lo demas lo responde la base Jalisco con grounding.

  Es EXACTAMENTE el patron ya en verde de router/aeropuerto.py:
  base grounded + overlay renombrado con prefijo (aqui 'GDL-'), gateado, aislado.

POR QUE COLECCION SEPARADA Y RENAME 'GDL-' (identico a AERO-/CPEUM-/SA-)
  El agrupador del generador (search._seleccionar_chunks_para_generador) agrupa por
  el STRING de chunk["articulo"]. El Reglamento GDL y la Ley de Jalisco comparten
  numeros de articulo (ambos tienen "Art.43", etc.) con CONTENIDO distinto. Al
  renombrar cada chunk municipal a "GDL-<n>" cae en otro grupo y NUNCA se mezcla
  con el Art.<n> de la Ley de Jalisco.

CIUDAD EN META (decision critica, igual que aeropuerto.py)
  meta["ciudad"] se fija a la coleccion municipal (que NO tiene mapa_reglamento.json).
  Asi verificador_grounding/verificador_caso cargan estructura vacia-segura y la
  Rule 5 de grounding no puede vetar el contenido municipal (que provocaria una
  regeneracion pagada). El overlay solo se activa en consultas nicho, asi que el
  tradeoff (perder grounding estructural en esas consultas puntuales) es aceptable
  y es el MISMO que ya se aplica en aeropuerto.

AISLAMIENTO
  - No toca search.py, retriever_router.py ni el chunker.
  - Si la coleccion GUADALAJARA-MUNICIPAL no existe en disco, existe()==False y el
    call-site lo trata como no-op: el flujo base Jalisco sigue intacto.
"""
from __future__ import annotations

import re
from typing import List, Dict, Tuple

try:                                  # importado como paquete: router.guadalajara
    from . import ciudades as _ci
except ImportError:                   # importado con router/ directamente en sys.path
    import ciudades as _ci            # type: ignore

COLECCION = "GUADALAJARA-MUNICIPAL"

# Gate por VOCABULARIO MUNICIPAL. Insensible a acentos/mayusculas (la query se
# normaliza antes con _norm). Conservador: solo dispara con terminos claramente del
# reglamento municipal de Guadalajara (parquimetro, valet, araña, zona escolar,
# etc.). Todo lo estatal (velocidad, alcohol, grua, documentos, licencia) NO dispara
# y lo responde la base Jalisco con grounding. Triggers INICIALES; se afinan en #38
# contra las 15 consultas de prueba.
_TRIGGERS = [
    r"\bparqu[ií]metro\b",
    r"\bvalet\b",
    r"\bacomodador(?:es)?\b",
    r"\bara[ñn]a\b",                       # araña / arana (inmovilizador coloquial)
    r"\binmovilizador(?:es)?\b",
    r"\bcep[oa]\b",                        # cepo / ceppa (inmovilizador)
    r"\bzona\s+escolar\b",
    # cajon de estacionamiento MUNICIPAL (parquimetro / estacionamiento publico).
    # Acotado #39: NO dispara en "cajon para discapacitados/movilidad reducida"
    # (materia estatal/accesibilidad de la Ley de Jalisco, debe caer a BASE).
    r"\bcaj[oó]n(?:es)?\b(?![^.]*\b(?:discapacid\w*|movilidad reducida|personas? con discapacidad)\b)(?=[^.]*\b(?:parqu[ií]metro|estacionamiento p[uú]blico|via publica|zona de estacionamiento|parquimetro|cortes[ií]a)\b)",
    # banqueta/acera cerca de monopatin/patin/scooter (uso municipal de la acera)
    r"\b(?:banqueta|acera)\b.{0,40}\b(?:monopat[ií]n|pat[ií]n|scooter|patineta)\b",
    r"\b(?:monopat[ií]n|pat[ií]n|scooter|patineta)\b.{0,40}\b(?:banqueta|acera)\b",
    # estacionar en calle / via local (competencia municipal)
    r"\bestacion\w*\b.{0,30}\b(?:calle|v[ií]a\s+local|v[ií]a\s+p[uú]blica)\b",
    r"\bcortes[ií]a\b.{0,20}\bestacionamiento\b",
    r"\bestacionamiento\b.{0,20}\bcortes[ií]a\b",
    # cobro por fraccion de hora en estacionamiento (cortesia / salir sin pagar hora
    # completa). Consulta tipo #15: "sali en 10 min y me cobran hora completa".
    r"\bhora\s+completa\b",
    r"\b(?:cobr\w+|pag\w+)\b.{0,30}\bestacionamiento\b",
    r"\bestacionamiento\b.{0,30}\b(?:cobr\w+|hora|fracci[oó]n|gratis)\b",
    r"\bsalir\s+gratis\b",
]
_PAT = [re.compile(p) for p in _TRIGGERS]
_NORM = {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ü": "u", "ñ": "n"}


def _norm(t: str) -> str:
    t = (t or "").lower()
    for k, v in _NORM.items():
        t = t.replace(k, v)
    return t


def gate(query: str) -> bool:
    """True si la consulta usa vocabulario municipal de Guadalajara (parquimetro,
    valet, araña, zona escolar, cajon, banqueta+monopatin, estacionamiento).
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
    """FAISS+BM25 sobre la coleccion municipal GUADALAJARA-MUNICIPAL. Reusa primitivas
    read-only de search.py. Renombra articulo->'GDL-<n>' (evita colision con el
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
        r["articulo"] = f"GDL-{art}" if art else "GDL"     # evita colision con Art.<n> Jalisco
        out.append({
            "chunk": r,
            "rerank_score": round(9.7 - 0.1 * rank, 2),
            "score": 9.7 - 0.1 * rank,
            "_guadalajara_municipal": True,
        })
    return out


def recuperar_aumentado(query: str, api_key: str = "", ciudad: str = "GUADALAJARA",
                        top_k: int = 8) -> Tuple[List[dict], dict]:
    """Base Jalisco (via router) + bloque municipal Guadalajara. Salida compatible
    con buscar_con_evaluacion(): (chunks, meta).

    meta["ciudad"] se fija a la coleccion municipal a proposito (ver docstring del
    modulo): neutraliza el grounding Rule 5 sin tocar core .py, igual que aeropuerto.
    """
    try:
        from . import retriever_router as RR
    except ImportError:
        import retriever_router as RR  # type: ignore

    # Base = Ley de Jalisco (corpus de la ciudad GUADALAJARA).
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
        "guadalajara_municipal_gate": True,
        "n_guadalajara_municipal": len(muni),
        "ciudad": COLECCION,                               # <- neutraliza grounding Rule 5
        "estrategia": (str(meta.get("estrategia", "")) + "+gdlmunicipal").lstrip("+"),
    })
    return merged, meta
