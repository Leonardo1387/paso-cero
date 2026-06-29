"""
router/derechos.py — Capa AUMENTADORA: respaldo constitucional (derechos ciudadanos).

Conecta el documento curado 'derechos_ciudadanos' (11 articulos CPEUM relevantes a
transito) a TODOS los reglamentos EXCEPTO la Constitucion completa (CONSTITUCION) y
las colecciones internas. Patron identico a router/aeropuerto.py:
  - Coleccion FISICA separada (07-index/DERECHOS-CIUDADANOS/), su propio FAISS.
  - Rename articulo -> 'CPEUM-<x>': evita colision con Art.16/21/22 homonimos del
    reglamento (search agrupa por chunk['articulo']).
  - meta['ciudad'] se MANTIENE en la ciudad real (NO se neutraliza): el prefijo
    'CPEUM-' hace que el grounding (regex art\\d+) NO vea estas citas -> proteccion
    anti-alucinacion intacta sobre las citas REALES del reglamento.
  - Gate por SEÑALES DE DERECHOS (no 'multa' a secas).
  - No-op si la coleccion no existe o la ciudad esta excluida.
NO toca search.py ni retriever_router.py ni pipeline.py.
"""
from __future__ import annotations
import re
from typing import List, Dict, Tuple
try:
    from . import ciudades as _ci
except ImportError:
    import ciudades as _ci  # type: ignore

COLECCION = "DERECHOS-CIUDADANOS"
# Ciudades donde NO se aumenta (constitucion = redundante; colecciones internas).
_EXCLUIDAS = {"CONSTITUCION", "DERECHOS-CIUDADANOS", "CARRETERAS-FEDERAL-AEROPUERTO"}

# Gate por señales de DERECHO/constitucional. Deliberadamente NO incluye 'multa' a
# secas (dispararia en casi toda consulta). Cubre las queries objetivo + vocabulario
# de derechos. regex sobre texto normalizado (sin acentos, minusculas).
_TRIGGERS = [
    r"multa\s+(excesiv|injust|desproporcion|muy alta|carisima)", r"excesiv",
    r"desproporcion", r"proporcional", r"no tengo (mucho )?dinero", r"es mucho dinero",
    r"inconstitucional", r"constituci", r"mis derechos", r"derechos humanos",
    r"debido proceso", r"garantia de audiencia", r"me detuvieron", r"me pararon sin",
    r"revisar mi (coche|auto|carro|vehiculo)", r"sin orden", r"sin mostrarme",
    r"fundad[oa] y motiv", r"por escrito", r"impugnar", r"inconform", r"defenderme",
    r"abuso de autoridad", r"arbitrari", r"jornal", r"un dia de (salario|ingreso|sueldo)",
    r"me quitaron (el|la|mi) (coche|auto|licencia|placa)", r"retencion del vehiculo",
    r"supremacia", r"que ley vale mas", r"vale mas",
    # Art.109 (responsabilidad patrimonial): SOLO con señal de daño/robo/perdida o
    # indemnizacion. NO 'corralon'/'grua'/'deposito' a secas (apareceria en consultas
    # normales de retencion donde el respaldo constitucional no aplica).
    r"indemnizaci", r"responsabilidad del estado", r"responsabilidad patrimonial",
    r"da(n|ñ)aron mi (coche|auto|carro|vehiculo|moto)",
    r"me devolvieron (el|mi) (coche|auto|carro|vehiculo) (golpead|dana|rayad|chocad)",
    r"(robaron|me robaron|hurtaron|faltan|falta|perdi|perdieron).{0,45}(coche|auto|carro|vehiculo|moto|autoparte|pieza|espejo|estereo|llanta|placa|herramienta|objeto|cosa)",
    r"(coche|auto|carro|vehiculo|moto).{0,30}(da(n|ñ)ad|golpead|rayad|chocad|robad).{0,30}(corralon|deposito|grua|custodia)",
    r"(corralon|deposito|grua|custodia).{0,40}(da(n|ñ)|golpe|rayo|robo|robaron|perdi|faltan)",
]
_PAT = [re.compile(p) for p in _TRIGGERS]
_NORM = {"á":"a","é":"e","í":"i","ó":"o","ú":"u","ü":"u","ñ":"n"}

def _norm(t: str) -> str:
    t = (t or "").lower()
    for k, v in _NORM.items():
        t = t.replace(k, v)
    return t

def aplica(ciudad: str) -> bool:
    """True si la ciudad debe recibir respaldo constitucional (todas menos excluidas)."""
    try:
        return _ci.normalizar(ciudad) not in _EXCLUIDAS
    except Exception:
        return False

def gate(query: str) -> bool:
    """True si la consulta toca un tema de derechos/constitucional."""
    q = _norm(query)
    return any(p.search(q) for p in _PAT)

def existe() -> bool:
    try:
        return _ci.existe(COLECCION)
    except Exception:
        return False

def _fetch(query: str, top_k: int = 3) -> List[dict]:
    """FAISS+BM25 sobre DERECHOS-CIUDADANOS. Renombra articulo->'CPEUM-<x>' (evita
    colision) y pone rerank_score alto para sobrevivir el corte del generador."""
    import search as S
    idx, regs, info = S.cargar_indice(COLECCION)   # resuelve por paths_ciudad
    if not regs:
        return []
    validos = list(range(len(regs)))
    modelo = S._get_modelo(info.get("modelo_embedding", S.EMBEDDING_MODEL))
    cand = max(top_k * 3, 6)
    fa = S._faiss_search(query, idx, regs, validos, cand, modelo)
    bm = S._bm25_search(query, regs, validos, cand)
    fus = S._rrf_fusion_multi([fa], [bm])
    out = []
    for rank, (i, _sc) in enumerate(fus[:top_k]):
        r = dict(regs[i])
        art = str(r.get("articulo", "")).strip()
        r["articulo"] = f"CPEUM-{art}" if art else "CPEUM"   # evita colision + exime grounding
        out.append({"chunk": r, "rerank_score": round(8.8 - 0.1 * rank, 2),
                    "score": 8.8 - 0.1 * rank, "_derechos": True})
    return out

def aumentar(query: str, base_chunks: List[dict], base_meta: dict,
             api_key: str = "", ciudad: str = "") -> Tuple[List[dict], dict]:
    """Federal/CDMX/... normal + bloque constitucional. Salida compatible con
    buscar_con_evaluacion(): (chunks, meta). meta['ciudad'] INTACTO (no neutralizar)."""
    der = _fetch(query, top_k=3)
    if not der:
        return base_chunks, base_meta
    vistos = set()
    merged: List[dict] = []
    for it in (list(base_chunks or []) + der):   # reglamento PRIMERO, respaldo despues
        cid = it.get("chunk", {}).get("id", "")
        if cid and cid in vistos:
            continue
        if cid:
            vistos.add(cid)
        merged.append(it)
    meta = dict(base_meta or {})
    meta.update({
        "derechos_gate": True,
        "n_derechos": len(der),
        "estrategia": (str(meta.get("estrategia", "")) + "+derechos").lstrip("+"),
    })
    return merged, meta
