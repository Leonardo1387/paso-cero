"""
router/servicios_auxiliares.py — Capa AUMENTADORA de SERVICIOS AUXILIARES
(costos de corralon/grua/deposito) para consultas federales GENERALES.

QUE RESUELVE (decision de negocio, Q7 del HANDOFF_live7)
  El reglamento federal clasico (DOF 2012, coleccion CARRETERAS-FEDERAL) cuantifica
  el corralon de forma generica (Art.211-V + tabulador en UMA). Pero el reglamento
  NUEVO de servicios auxiliares (DOF 2023) trae la informacion FINA que el ciudadano
  necesita cuando le remiten el auto al deposito:
    - Tabulador de TARIFAS por hora/km (Art.62): cuanto cuesta el arrastre/deposito.
    - Improcedencia del cobro (Art.67): cuando la permisionaria NO puede cobrarte
      (memoria descriptiva fuera del SIRSE, informacion falsa, etc.).
    - Requisitos para recuperar el vehiculo (Art.64) y obligacion por faltantes (Art.65).
    - Inventario del vehiculo (Art.47/48).
  Esa informacion vive en la coleccion CARRETERAS-FEDERAL-AEROPUERTO, pero hasta ahora
  SOLO era consultable cuando la consulta mencionaba 'aeropuerto' (gate de router/
  aeropuerto.py). El usuario decidio que los COSTOS de corralon deben ser consultables
  en CUALQUIER consulta federal de corralon/grua/deposito, no solo aeropuerto.

QUE HACE
  Gate determinista por senales de corralon/grua/deposito/tabulador (NO 'aeropuerto').
  Cuando dispara, recupera de la coleccion de servicios auxiliares SOLO los chunks
  GENERALES (tabulador + improcedencia + requisitos + inventario) y los fusiona con
  el federal clasico. Resultado: el generador ve los costos finos del reglamento 2023
  ademas del marco del 2012.

POR QUE EXCLUYE EL ESCUDO AMPARO UBER (critico, NO re-debatir)
  La MISMA coleccion contiene la seccion 'AMPARO DE UBER. PRONTUARIO' (jurisprudencia
  SCJN, suspension de amparo 1202/2025, desacato GN), que es EXCLUSIVA de conductores
  de Uber y SOLO debe salir bajo el gate 'aeropuerto'. Este modulo la FILTRA por
  marcadores deterministas (_MARC_UBER_AMPARO): un chunk con cualquiera de esos
  marcadores NO entra al contexto general. Asi una consulta de corralon comun NUNCA
  recibe el amparo Uber (que la confundiria o la haria citar jurisprudencia ajena).

DIFERENCIA CLAVE CON router/aeropuerto.py (decision deliberada)
  aeropuerto.py NEUTRALIZA el grounding fijando meta['ciudad'] a la coleccion sin mapa
  (para no vetar el escudo Uber). Aqui NO hace falta y por eso NO se hace: el mapa
  federal tiene remision_enumeracion={} (verificado), asi que las reglas de remision
  5/6 del verificador_grounding NUNCA disparan en federal -> cero falsos positivos.
  Mantener meta['ciudad']='CARRETERAS-FEDERAL' conserva la PROTECCION real de
  grounding (citas inventadas/derogadas) sobre el resto de la respuesta.

AISLAMIENTO
  - No toca search.py ni retriever_router.py.
  - Renombra articulo -> 'SA-<x>' en cada chunk: cae en otro grupo del agrupador de
    search._seleccionar_chunks_para_generador y NUNCA colisiona con el Art.62/67/64...
    PROPIOS del federal 2012.
  - Si la coleccion no existe, es un no-op y el flujo normal sigue intacto.
"""
from __future__ import annotations

import re
from typing import List, Dict, Tuple

try:                                  # importado como paquete: router.servicios_auxiliares
    from . import ciudades as _ci
except ImportError:                   # importado con router/ directamente en sys.path
    import ciudades as _ci            # type: ignore

COLECCION = "CARRETERAS-FEDERAL-AEROPUERTO"

# Marcadores de JURISPRUDENCIA/AMPARO UBER. Un chunk que contenga CUALQUIERA de
# estos NO es reglamento general de servicios auxiliares: es el escudo Uber y se
# filtra (solo debe salir bajo el gate 'aeropuerto' de router/aeropuerto.py).
# Verificado contra los 35 chunks: estos marcadores excluyen EXACTAMENTE los 8
# chunks de la seccion 'AMPARO DE UBER. PRONTUARIO' (indices 24-31) y dejan los 27
# chunks generales (tabulador Art.62, improcedencia Art.67, requisitos Art.64/65,
# inventario Art.47/48, objeto Art.2, deposito Art.33/36/66).
_MARC_UBER_AMPARO = [
    "amparo de uber", "prontuario", "socios conductores", "socios co",
    "escudo judicial", "suspension definitiva de amparo", "suspension federal de amparo",
    "violando la suspension", "naturaleza privada de las plataformas",
    "medida cautelar federal", "1202/2025", "454/2020", "desacato",
    "escudo procedimental", "precedente obligatorio", "suprema corte", "scjn",
]

# Gate por senales de corralon/grua/deposito/tabulador/costos. Insensible a
# acentos/mayusculas (la query se normaliza antes). NO incluye 'aeropuerto' (ese
# tiene su propio gate con el escudo Uber). Conservador: dispara solo cuando el
# ciudadano habla claramente de remision al deposito o de su costo.
_TRIGGERS = [
    r"\bcorral[oó]n\b",
    r"\bgr[uú]a\b",
    r"\barrastre\b",
    r"\bsalvamento\b",
    r"\bdep[oó]sito\b",
    r"\bbanderazo\b",
    r"\btabulador\b",
    r"se\s+(?:lo|me|la)?\s*llevaron\s+(?:el|mi|la)\s+(?:carro|coche|veh[ií]culo|auto|camioneta|moto|troca)",
    r"remit\w+\s+(?:el|mi|la|tu)\s+(?:carro|coche|veh[ií]culo|auto|camioneta)",
    r"(?:sacar|recuperar|liberar)\s+(?:el|mi|la)\s+(?:carro|coche|veh[ií]culo|auto|camioneta)\s+del\s+(?:corral[oó]n|dep[oó]sito)",
    r"cu[aá]nto\s+(?:cuesta|sale|cobran|es)\s+(?:el|la)?\s*(?:corral[oó]n|gr[uú]a|dep[oó]sito|arrastre|salvamento)",
    r"tarifa\s+(?:del|de)?\s*(?:corral[oó]n|gr[uú]a|dep[oó]sito|arrastre|salvamento)",
    r"memoria\s+descriptiva",
    r"\bsirse\b",
    r"inventario\s+del\s+veh[ií]culo",
]
_PAT = [re.compile(p) for p in _TRIGGERS]
_NORM = {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ü": "u", "ñ": "n"}


def _norm(t: str) -> str:
    t = (t or "").lower()
    for k, v in _NORM.items():
        t = t.replace(k, v)
    return t


def gate(query: str) -> bool:
    """True si la consulta habla de corralon/grua/deposito/tabulador (no 'aeropuerto')."""
    q = _norm(query)
    return any(p.search(q) for p in _PAT)


def existe() -> bool:
    """True si la coleccion de servicios auxiliares tiene corpus en disco."""
    try:
        return _ci.existe(COLECCION)
    except Exception:
        return False


def _es_amparo_uber(reg: dict) -> bool:
    """True si el chunk pertenece al escudo amparo Uber (se filtra del contexto general)."""
    t = _norm(str(reg.get("texto", "")))
    return any(m in t for m in _MARC_UBER_AMPARO)


def _fetch_servicios_auxiliares(query: str, top_k: int = 5) -> List[dict]:
    """FAISS+BM25 sobre la coleccion de servicios auxiliares, EXCLUYENDO el amparo
    Uber. Reusa primitivas read-only de search.py. Renombra articulo->'SA-<x>'
    (evita colision con el Art.62/67/64 federal) y pone rerank_score alto para
    sobrevivir al agrupador del generador.

    PISO DEL TABULADOR: los chunks del tabulador (Art.62, tablas de TARIFAS en UMA)
    son la respuesta de COSTO que el usuario pide cuando le remiten el auto, pero al
    ser tablas de numeros casi nunca matchean semanticamente 'cuanto me cobran'. Por
    eso, cuando el gate ya disparo, se GARANTIZAN en el contexto (son solo ~3 chunks).
    """
    import search as S

    idx, regs, info = S.cargar_indice(COLECCION)          # resuelve por paths_ciudad
    if not regs:
        return []
    # Solo chunks GENERALES: se excluyen los del escudo amparo Uber.
    validos = [i for i, r in enumerate(regs) if not _es_amparo_uber(r)]
    if not validos:
        return []
    modelo = S._get_modelo(info.get("modelo_embedding", S.EMBEDDING_MODEL))
    fa = S._faiss_search(query, idx, regs, validos, top_k * 3, modelo)
    bm = S._bm25_search(query, regs, validos, top_k * 3)
    fus = S._rrf_fusion_multi([fa], [bm])

    # Indices ganadores del fusion (top_k) + PISO del tabulador (siempre presente).
    elegidos: List[int] = [i for i, _sc in fus[:top_k]]
    tabulador = [i for i in validos
                 if "tabulador" in str(regs[i].get("documento", "")).lower()]
    for i in tabulador:
        if i not in elegidos:
            elegidos.append(i)

    out: List[dict] = []
    for rank, i in enumerate(elegidos):
        r = dict(regs[i])
        art = str(r.get("articulo", "")).strip()
        es_tab = "tabulador" in str(r.get("documento", "")).lower()
        # El tabulador no trae numero de articulo en el chunk -> lo etiquetamos SA-62
        # (su articulo real, segun el encabezado 'Articulo 62. Tabuladores...').
        if es_tab:
            r["articulo"] = "SA-62"
        else:
            r["articulo"] = f"SA-{art}" if art else "SA"   # evita colision con federal 2012
        out.append({
            "chunk": r,
            "rerank_score": round(9.6 - 0.1 * rank, 2),
            "score": 9.6 - 0.1 * rank,
            "_servicios_auxiliares": True,
        })
    return out


def recuperar_aumentado(query: str, api_key: str = "", ciudad: str = "CARRETERAS-FEDERAL",
                        top_k: int = 8) -> Tuple[List[dict], dict]:
    """Federal normal + bloque de servicios auxiliares (costos de corralon).
    Salida compatible con buscar_con_evaluacion(): (chunks, meta).

    A DIFERENCIA de aeropuerto: NO toca meta['ciudad'] -> el grounding federal sigue
    activo (es seguro: remision_enumeracion={} en el mapa federal -> las reglas de
    remision nunca dan falso positivo). Asi la respuesta conserva la proteccion
    estructural contra citas inventadas/derogadas del resto del federal.
    """
    try:
        from . import retriever_router as RR
    except ImportError:
        import retriever_router as RR  # type: ignore

    fed_chunks, meta = RR.buscar_con_router(query, api_key=api_key, ciudad=ciudad)
    sa = _fetch_servicios_auxiliares(query)

    # Fusion: servicios auxiliares PRIMERO (el costo fino es lo que el usuario pidio),
    # luego el federal clasico. De-dup por id de chunk.
    vistos = set()
    merged: List[dict] = []
    for it in (sa + (fed_chunks or [])):
        cid = it.get("chunk", {}).get("id", "")
        if cid and cid in vistos:
            continue
        if cid:
            vistos.add(cid)
        merged.append(it)

    meta = dict(meta or {})
    meta.update({
        "servicios_auxiliares_gate": True,
        "n_servicios_auxiliares": len(sa),
        "estrategia": (str(meta.get("estrategia", "")) + "+servaux").lstrip("+"),
    })
    return merged, meta
