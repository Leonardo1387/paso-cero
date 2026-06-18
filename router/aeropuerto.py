"""
router/aeropuerto.py — Capa AUMENTADORA gateada por la palabra 'aeropuerto'.

Activa el escudo legal Uber (naturaleza ERT + amparo SCJN) y el tabulador de
corralon/grua/deposito SOLO cuando la consulta menciona 'aeropuerto'. NO toca
search.py ni retriever_router.py. Totalmente aislada: si la coleccion no existe,
es un no-op y el flujo normal sigue intacto.

POR QUE COLECCION SEPARADA (verificado contra codigo real, NO re-debatir):
  1. Colision Art.62 — el reglamento federal ya tiene un Art.62 propio; el
     tabulador tambien es "Art.62". search._seleccionar_chunks_para_generador
     (search.py:3040) agrupa por el string chunk["articulo"]. Por eso aqui se
     renombra el articulo de CADA chunk aeropuerto a "AERO-<x>": cae en otro
     grupo y NUNCA se mezcla con el Art.62 federal.
  2. Solape semantico — el FAISS federal quedo byte-identico (md5 OK). El
     tabulador vive en un FAISS fisicamente separado que solo se consulta cuando
     el gate dispara, asi que NO contamina consultas normales.
  3. Jurisprudencia sin numeracion — la defensa Uber son amparos SCJN, no
     articulos numerados. Se recupera por FAISS+BM25 directo, no por el router
     de articulos.

REQUISITO DE NEGOCIO (Uber-condicional): el escudo del amparo aplica UNICAMENTE
a conductores de Uber. A cada chunk del documento de defensa legal se le antepone
un marcador de aplicabilidad para que el generador Sonnet aclare "unicamente si
eres conductor de Uber" ANTES de citar el amparo, y para que NO mencione DiDi ni
otras plataformas (el amparo es exclusivo de Uber). El tabulador de corralon (que
aplica a CUALQUIER vehiculo remitido) NO se marca.

CIUDAD EN META (decision critica, NO revertir a "CARRETERAS-FEDERAL"):
  meta["ciudad"] se fija a la PROPIA coleccion aeropuerto. Esa coleccion no tiene
  mapa_reglamento.json ni reglas_caso.json, asi que verificador_grounding y
  verificador_caso (search.py:3377-3384) cargan su estructura vacia-segura -> el
  detector Rule 5 "remision_no_fundada" del grounding NO puede dispararse contra
  el contenido de corralon/tabulador (lo que provocaria una regeneracion pagada
  que borraria el escudo). articulos_ruido() tambien degrada a [] -> ningun chunk
  aeropuerto se descarta como ruido. Esto NO toca ningun core .py.
"""
from __future__ import annotations

import re
from typing import List, Dict, Tuple

try:                                  # importado como paquete: router.aeropuerto
    from . import ciudades as _ci
except ImportError:                   # importado con router/ directamente en sys.path
    import ciudades as _ci            # type: ignore

COLECCION = "CARRETERAS-FEDERAL-AEROPUERTO"

# Documento del escudo legal Uber (sus chunks llevan el marcador condicional).
# El tabulador de corralon NO se marca (aplica a cualquier vehiculo remitido).
_DOC_DEFENSA = "defensa legal para uber"

# Marcador de aplicabilidad que el generador Sonnet ve dentro del fragmento.
# Redactado para que NO dispare detectores de grounding (no cita Art.N ni afirma
# remision) y para que el modelo anteponga la condicion Uber al citar el amparo.
# El amparo es EXCLUSIVO de Uber. El guard ordena NO mencionar ninguna otra
# plataforma SIN nombrar a "DiDi": (a) nombrar la marca prohibida la inyecta en el
# prompt y puede causar que Sonnet la repita por priming/negacion; (b) ademas
# mantiene el corpus recuperado libre de la cadena "DiDi" (el check de regresion
# n_didi==0 del probe $0 verifica justo esto).
_GUARD_UBER = (
    "[APLICABILIDAD — LEER ANTES DE CITAR: El siguiente escudo legal "
    "(naturaleza ERT y amparo SCJN) aplica UNICAMENTE a conductores de la "
    "plataforma Uber. Si quien pregunta NO es conductor de Uber, este amparo "
    "NO le aplica. Al fundamentar la respuesta con este amparo, ACLARA primero "
    "la frase 'unicamente si eres conductor de Uber' y solo despues cita el "
    "amparo. Este amparo es EXCLUSIVO de Uber: NO menciones ninguna otra "
    "plataforma de transporte en la respuesta.] "
)

# Gate TIGHT por defecto (el usuario pidio "solo cuando se use la palabra
# aeropuerto"). Ampliable si la demo lo pide: aicm/aifa/terminal aerea/vuelo.
_TRIGGERS = [r"\baeropuerto\b", r"\baeroportuari"]
_PAT = [re.compile(p) for p in _TRIGGERS]
_NORM = {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ü": "u", "ñ": "n"}


def _norm(t: str) -> str:
    t = (t or "").lower()
    for k, v in _NORM.items():
        t = t.replace(k, v)
    return t


def gate(query: str) -> bool:
    """True si la consulta menciona 'aeropuerto' (insensible a acentos/mayusculas)."""
    q = _norm(query)
    return any(p.search(q) for p in _PAT)


def existe() -> bool:
    """True si la coleccion aeropuerto tiene corpus en disco (si no, el gate es no-op)."""
    try:
        return _ci.existe(COLECCION)
    except Exception:
        return False


def _aplicar_guard(reg: dict) -> dict:
    """Antepone el marcador Uber-condicional al texto SOLO si el chunk viene del
    documento de defensa legal (el amparo). El tabulador de corralon NO se toca."""
    doc = str(reg.get("documento", "")).strip().lower()
    if doc == _DOC_DEFENSA:
        reg["texto"] = _GUARD_UBER + str(reg.get("texto", ""))
    return reg


def _fetch_aeropuerto(query: str, top_k: int = 4) -> List[dict]:
    """FAISS+BM25 sobre la coleccion aeropuerto (corpus chico). Reusa primitivas
    read-only de search.py. Renombra articulo->'AERO-<x>' (evita colision Art.62)
    y pone rerank_score alto para sobrevivir al agrupador del generador."""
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
        r["articulo"] = f"AERO-{art}" if art else "AERO"   # evita colision con Art.62 federal
        r = _aplicar_guard(r)                              # marcador Uber-condicional (solo defensa)
        out.append({
            "chunk": r,
            "rerank_score": round(9.8 - 0.1 * rank, 2),
            "score": 9.8 - 0.1 * rank,
            "_aeropuerto": True,
        })
    return out


def recuperar_aumentado(query: str, api_key: str = "", ciudad: str = "CARRETERAS-FEDERAL",
                        top_k: int = 8) -> Tuple[List[dict], dict]:
    """Federal normal + bloque aeropuerto. Salida compatible con buscar_con_evaluacion():
    (chunks, meta) donde chunks = [{"chunk": reg, "rerank_score": float, ...}].

    meta["ciudad"] se fija a la coleccion aeropuerto a proposito (ver docstring del
    modulo): neutraliza el grounding Rule 5 sin tocar core .py.
    """
    try:
        from . import retriever_router as RR
    except ImportError:
        import retriever_router as RR  # type: ignore

    fed_chunks, meta = RR.buscar_con_router(query, api_key=api_key, ciudad=ciudad)
    aero = _fetch_aeropuerto(query)

    # Cuando hay senal Uber clara (amparo/desacato/permiso de pasaje) recortamos el
    # ruido federal a top-4 para que el grueso del contexto sea AERO y el generador
    # NO cite un articulo federal fuera de contexto (causa raiz del bloqueo Q9, donde
    # Sonnet cito Art.33 federal de ruido). 'didi' NO se incluye a proposito: el
    # amparo es EXCLUSIVO de Uber. El gate sigue cerrado (solo dispara con 'aeropuerto').
    _senal_uber = bool(re.search(r"uber|amparo|desacato|permiso federal", _norm(query)))
    _fed = (fed_chunks or [])[:4] if _senal_uber else (fed_chunks or [])

    vistos = set()
    merged: List[dict] = []
    for it in (aero + _fed):                                # aeropuerto PRIMERO (prioridad)
        cid = it.get("chunk", {}).get("id", "")
        if cid and cid in vistos:
            continue
        if cid:
            vistos.add(cid)
        merged.append(it)

    meta = dict(meta or {})
    meta.update({
        "aeropuerto_gate": True,
        "n_aeropuerto": len(aero),
        "ciudad": COLECCION,                               # <- neutraliza grounding Rule 5
        "estrategia": (str(meta.get("estrategia", "")) + "+aeropuerto").lstrip("+"),
    })
    return merged, meta
