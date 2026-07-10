"""
router/autoridad_multa.py — Fast-path DETERMINISTA (lookup JSON, $0, sin LLM).

Verifica si un oficial esta autorizado para multar en CDMX segun el
Acuerdo 30/2026 (Gaceta Oficial CDMX No. 1877, 10 jun 2026).

Datos estructurados (717 + 570 nombres) -> lookup determinista, NO FAISS.
Ver HANDOFF_2026-07-09_59.md y memoria "structured-data va a JSON lookup".

Contrato: mismo patron que router/derechos.py / router/guadalajara.py.
  - aplica(ciudad) / existe() / es_query_autoridad(query): gates $0.
  - recuperar_directo(query, ...) -> (chunks, meta) compatible con el resto
    del pipeline, pero meta["respuesta_directa"] lleva el texto grounded ya
    redactado, de modo que el consumidor lo entregue SIN llamar a Sonnet.

NO toca search.py ni ningun otro modulo. No-op seguro si el JSON no existe.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    from . import ciudades as _ci
except ImportError:  # ejecucion directa / tests
    import ciudades as _ci  # type: ignore

BASE_DIR = Path(__file__).resolve().parent.parent
JSON_PATH = BASE_DIR / "data" / "acuerdo_30_2026.json"

# Solo CDMX: el Acuerdo 30/2026 es de la SSC CDMX (decision 3 del handoff).
_CIUDADES_APLICA = {"CDMX"}

_acuerdo_cache: Optional[dict] = None


# --------------------------------------------------------------------------- #
# Normalizacion
# --------------------------------------------------------------------------- #
def normalizar_nombre(s: str) -> str:
    """Lowercase + quitar acentos (NFKD -> ascii) + colapsar espacios.
    Debe ser IDENTICA a scripts/procesar_lista_multa.py para que los
    nombre_norm precomputados casen con los del query."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip().lower()


# --------------------------------------------------------------------------- #
# Carga (singleton lazy)
# --------------------------------------------------------------------------- #
def cargar_acuerdo() -> dict:
    """Carga data/acuerdo_30_2026.json una sola vez. {} si no existe (no-op seguro)."""
    global _acuerdo_cache
    if _acuerdo_cache is not None:
        return _acuerdo_cache
    try:
        _acuerdo_cache = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    except Exception:
        _acuerdo_cache = {}
    return _acuerdo_cache or {}


def existe() -> bool:
    """True si el JSON del acuerdo esta disponible con ambas listas."""
    d = cargar_acuerdo()
    return bool(d.get("primero")) and bool(d.get("segundo"))


def aplica(ciudad: Optional[str]) -> bool:
    """True solo para CDMX (el acuerdo es de la SSC CDMX)."""
    try:
        return _ci.normalizar(ciudad) in _CIUDADES_APLICA
    except Exception:
        return _ci_normalizar_fallback(ciudad) in _CIUDADES_APLICA


def _ci_normalizar_fallback(ciudad: Optional[str]) -> str:
    if not ciudad:
        return "CDMX"
    c = str(ciudad).strip().upper()
    return "CDMX" if (not c or c == "CDMX") else c


# --------------------------------------------------------------------------- #
# Deteccion de intencion (gate) — conservador para no robarle queries al RAG
# --------------------------------------------------------------------------- #
# Señales FUERTES: frases inequivocas de verificacion de autoridad. Disparan solas.
_SIGNAL_FUERTE = [
    r"autoriz\w*\s+(para\s+)?multar",
    r"multar\w*\s+(esta\s+)?autoriz",
    r"esta\s+autoriz\w*\s+(el|la|ese|este)?\s*(oficial|policia|agente)",
    r"aparece\s+en\s+la\s+lista",
    r"esta\s+en\s+la\s+lista",
    r"lista\s+de\s+(los\s+)?(oficiales|policias|agentes|quien(es)?\s+puede)",
    r"quien(es)?\s+(me\s+)?pued[ae]n?\s+multar",
    r"tiene\s+(autorizacion|permiso|facultad)\s+para\s+multar",
    r"placa\s+del\s+(oficial|policia|agente)",
    r"(numero\s+de\s+)?placa\s+\d{3,7}",
    r"oficial\s+con\s+placa",
    r"acuerdo\s+30",
    r"esta\s+facultad\w*\s+para\s+multar",
    r"puede\s+(el\s+)?(oficial|policia|agente)\s+multar",
]
_PAT_FUERTE = [re.compile(p) for p in _SIGNAL_FUERTE]

# Señales DEBILES: solo cuentan si ademas hay una IDENTIDAD (placa o nombre propio).
_SIGNAL_DEBIL = [
    r"me\s+puede\s+multar",
    r"puede\s+multarme",
    r"pueden\s+multarme",
    r"me\s+pueden\s+multar",
]
_PAT_DEBIL = [re.compile(p) for p in _SIGNAL_DEBIL]

_RE_PLACA = re.compile(r"\b\d{4,7}\b")
# Nombre propio: >=2 palabras Capitalizadas seguidas en el query ORIGINAL
# (no al inicio de oracion obligatoriamente). Heuristica para "Juan Garcia".
_RE_NOMBRE_PROPIO = re.compile(
    r"\b([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+)\s+([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+)"
)


def _norm_query(t: str) -> str:
    return normalizar_nombre(t)


def _tiene_identidad(query: str) -> bool:
    if _RE_PLACA.search(query):
        return True
    if _RE_NOMBRE_PROPIO.search(query):
        return True
    return False


def es_query_autoridad(texto: str) -> bool:
    """True si la consulta pide verificar la autoridad/competencia de un oficial
    para multar (Acuerdo 30/2026). Conservador: las señales debiles requieren
    una identidad (placa o nombre propio) para no capturar consultas normales
    del reglamento (p.ej. '¿cuanto es la multa por pasarme el alto?')."""
    if not texto:
        return False
    if not existe():
        return False  # sin datos -> caer al RAG normal (decision 4 del handoff)
    q = _norm_query(texto)
    if any(p.search(q) for p in _PAT_FUERTE):
        return True
    if any(p.search(q) for p in _PAT_DEBIL) and _tiene_identidad(texto):
        return True
    return False


def saltar_cache(ciudad: Optional[str], query: str) -> bool:
    """True si esta consulta NO debe usar el cache semantico. Cada oficial/placa
    es una identidad distinta; frases casi identicas ('¿X me puede multar?' vs
    '¿Y me puede multar?') colisionarian en el cache y devolverian la respuesta
    del oficial equivocado. Por eso las queries de autoridad se sirven siempre
    en vivo desde el lookup determinista ($0) y nunca se cachean."""
    try:
        return aplica(ciudad) and existe() and es_query_autoridad(query)
    except Exception:
        return False


# --------------------------------------------------------------------------- #
# Busqueda
# --------------------------------------------------------------------------- #
# Palabras a ignorar al extraer el nombre del query (verbos/pronombres/dominio).
_STOP = {
    "el", "la", "los", "las", "un", "una", "unos", "unas", "de", "del", "al",
    "a", "en", "con", "por", "para", "que", "quien", "quienes", "es", "esta",
    "este", "ese", "esa", "me", "mi", "tu", "su", "y", "o", "si", "no",
    "puede", "pueden", "puedo", "multar", "multarme", "multa", "multas",
    "oficial", "oficiales", "policia", "policias", "agente", "agentes",
    "autoriz", "autorizado", "autorizada", "autorizacion", "lista", "listas",
    "placa", "placas", "numero", "aparece", "acuerdo", "verificar", "verifica",
    "buscar", "busca", "tiene", "facultad", "permiso", "cdmx", "ciudad",
    "mexico", "transito", "gaceta", "esta", "estan", "fue", "señor", "senor",
    "sr", "sra", "don", "dona", "doña",
}


def _tokens_nombre(query: str) -> List[str]:
    q = _norm_query(query)
    toks = [t for t in re.split(r"[^a-z0-9]+", q) if t]
    return [t for t in toks if t not in _STOP and not t.isdigit() and len(t) >= 2]


def _buscar_por_placa(acuerdo: dict, placa: str) -> List[dict]:
    out = []
    for lista_key, lista_nombre in (("primero", "PRIMERO"), ("segundo", "SEGUNDO")):
        for reg in acuerdo.get(lista_key, []):
            if str(reg.get("placa", "")).strip() == placa:
                out.append({"nombre": reg["nombre"], "placa": reg["placa"], "lista": lista_nombre})
    return out


def _buscar_por_nombre(acuerdo: dict, tokens: List[str]) -> List[dict]:
    if not tokens:
        return []
    out = []
    for lista_key, lista_nombre in (("primero", "PRIMERO"), ("segundo", "SEGUNDO")):
        for reg in acuerdo.get(lista_key, []):
            nn = reg.get("nombre_norm", "")
            if all(tok in nn for tok in tokens):
                out.append({"nombre": reg["nombre"], "placa": reg["placa"], "lista": lista_nombre})
    return out


def buscar_oficial(query: str) -> dict:
    """Busca en ambas listas (PRIMERO y SEGUNDO). Retorna:
    {
      "encontrado": bool,
      "lista": "PRIMERO" | "SEGUNDO" | None,   # solo si match unico
      "matches": [{"nombre","placa","lista"}],
      "ambiguo": bool,                          # >1 resultado
      "confidence": "HIGH" | "MEDIUM" | "NOT_FOUND",
    }"""
    acuerdo = cargar_acuerdo()
    vacio = {"encontrado": False, "lista": None, "matches": [], "ambiguo": False, "confidence": "NOT_FOUND"}
    if not acuerdo:
        return vacio

    # 1) placa exacta (4-7 digitos)
    m_placa = _RE_PLACA.search(query or "")
    if m_placa:
        matches = _buscar_por_placa(acuerdo, m_placa.group(0))
        if matches:
            unica = matches[0]["lista"] if len(matches) == 1 else None
            return {
                "encontrado": True,
                "lista": unica,
                "matches": matches,
                "ambiguo": len(matches) > 1,
                "confidence": "HIGH" if len(matches) == 1 else "MEDIUM",
            }
        # placa no encontrada -> seguir intentando por nombre si lo hay

    # 2) por nombre (todos los tokens del query deben aparecer en nombre_norm)
    tokens = _tokens_nombre(query)
    matches = _buscar_por_nombre(acuerdo, tokens)
    if not matches:
        return vacio
    if len(matches) == 1:
        return {
            "encontrado": True,
            "lista": matches[0]["lista"],
            "matches": matches,
            "ambiguo": False,
            "confidence": "HIGH",
        }
    return {
        "encontrado": True,
        "lista": None,
        "matches": matches,
        "ambiguo": True,
        "confidence": "MEDIUM",
    }


# --------------------------------------------------------------------------- #
# Redaccion determinista (grounded, $0)
# --------------------------------------------------------------------------- #
def generar_respuesta(query: str, resultado: dict) -> str:
    """Texto determinista grounded en el Acuerdo 30/2026. Sin LLM."""
    acuerdo = cargar_acuerdo()
    fuente = acuerdo.get("fuente", "Gaceta Oficial CDMX No. 1877, 10 jun 2026")
    fund = acuerdo.get("fundamento_legal", "Arts. 59-60 Reglamento de Tránsito CDMX")

    if not resultado.get("encontrado"):
        return (
            f"No encontré a esa persona en ninguna de las dos listas del Acuerdo 30/2026 "
            f"({fuente}). Si el oficial no aparece en ese listado, su firma en la boleta "
            f"carece de respaldo legal y la infracción es impugnable por incompetencia de "
            f"la autoridad ({fund}).\n\n"
            f"IMPORTANTE: anota el número de placa del oficial (4 a 7 dígitos en su "
            f"credencial); con la placa la búsqueda es exacta e irrefutable."
        )

    matches = resultado.get("matches", [])

    # Ambiguo: varios homónimos -> pedir placa.
    if resultado.get("ambiguo"):
        listado = "\n".join(
            f"  • {m['nombre']} — placa {m['placa']} ({m['lista']})" for m in matches[:20]
        )
        extra = "" if len(matches) <= 20 else f"\n  … y {len(matches) - 20} más."
        return (
            f"Encontré {len(matches)} personas con ese nombre en las listas del Acuerdo "
            f"30/2026. Por favor anota el número de placa (4 a 7 dígitos en la credencial "
            f"del oficial) para identificarlo con certeza.\n\n"
            f"Personas encontradas:\n{listado}{extra}"
        )

    m = matches[0]
    nombre, placa = m["nombre"], m["placa"]
    listas = {mm["lista"] for mm in matches}

    # Aparece en AMBOS listados.
    if "PRIMERO" in listas and "SEGUNDO" in listas:
        return (
            f"{nombre} (placa {placa}) aparece en AMBOS puntos del Acuerdo 30/2026 "
            f"({fuente}): en el PRIMERO (vía pública, equipo electrónico portátil) y en el "
            f"SEGUNDO (sistemas tecnológicos/fotocívicas). Está autorizado para expedir "
            f"boletas tanto en la calle como para firmar fotomultas. Vigente desde el 11 de "
            f"junio de 2026."
        )

    # Solo PRIMERO (vía pública).
    if m["lista"] == "PRIMERO":
        return (
            f"Sí. {nombre} (placa {placa}) aparece en el Punto PRIMERO del Acuerdo 30/2026 "
            f"({fuente}): está autorizado para expedir boletas en vía pública con equipo "
            f"electrónico portátil. Vigente desde el 11 de junio de 2026."
        )

    # Solo SEGUNDO (fotomulta).
    return (
        f"ATENCIÓN: {nombre} (placa {placa}) aparece SOLO en el Punto SEGUNDO del Acuerdo "
        f"30/2026 ({fuente}): está autorizado únicamente para firmar boletas emitidas por "
        f"sistemas tecnológicos (fotocívicas/cámaras), NO para multar en la vía pública. "
        f"Si este oficial te detuvo en la calle, la boleta es impugnable por incompetencia "
        f"de la autoridad ({fund})."
    )


# --------------------------------------------------------------------------- #
# Adaptador drop-in: firma compatible con buscar_con_evaluacion() -> (chunks, meta)
# --------------------------------------------------------------------------- #
def recuperar_directo(query: str, api_key: str = "", ciudad: str = "", top_k: int = 12) -> Tuple[List[dict], dict]:
    """Fast-path completo. Devuelve (chunks, meta) donde meta['respuesta_directa']
    lleva el texto ya redactado ($0). El consumidor debe entregar ese texto SIN
    llamar a generar_respuesta/Sonnet cuando meta['respuesta_directa'] este presente.

    Se incluye un chunk sintetico (fuente citada) para que el resto del pipeline
    —badges, historial, render de fuentes— no reciba una lista vacia."""
    acuerdo = cargar_acuerdo()
    resultado = buscar_oficial(query)
    texto = generar_respuesta(query, resultado)

    chunk_sintetico = {
        "chunk": {
            "id": "acuerdo-30-2026",
            "articulo": "ACUERDO-30-2026",
            "texto": (
                "Acuerdo 30/2026 — SSC CDMX. Lista de personas servidoras públicas "
                "autorizadas para expedir boletas de infracción de tránsito. "
                f"Fuente: {acuerdo.get('fuente', '')}."
            ),
            "fuente": acuerdo.get("fuente", ""),
            "ciudad": "CDMX",
        },
        "rerank_score": 9.9,
        "score": 9.9,
        "_autoridad_lookup": True,
    }

    meta = {
        "ciudad": "CDMX",
        "estrategia": "autoridad_multa_lookup",
        "respuesta_directa": texto,
        "resultado_lookup": resultado,
        "fuente": acuerdo.get("fuente", "Acuerdo 30/2026 — Gaceta Oficial CDMX"),
        "iteraciones": 1,
        "intento": 1,
        "suficiente": True,
        "bloqueado": False,
        "costo_usd": 0.0,
        "metodo_eval": "AUTORIDAD_LOOKUP",
    }
    return [chunk_sintetico], meta
