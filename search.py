"""search.py - Busqueda Semantica RAG Paso Cero (Multi-ciudad)
Pipeline de recuperacion:
1. Step-Back Prompting (Claude Haiku) -> genera query ESPECIFICA + query ABSTRACTA en una sola llamada
2. Busqueda hibrida doble (FAISS + BM25) sobre ambas queries
3. RRF Fusion ponderada (BM25 x2)
4. Reranker (Claude Haiku) - reordena top-25 candidatos
5. Evaluador de suficiencia (Claude Haiku) - decide si hay retry
6. Agentic RAG Loop (max 3 iteraciones) """

import argparse
import json
import os
import random
import re
import sys
import textwrap
import time
import traceback
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple

os.environ['TQDM_DISABLE'] = '1'
os.environ['HF_HUB_DISABLE_PROGRESS_BARS'] = '1'

# Cargar .env ANTES de cualquier uso de os.environ (Streamlit no hereda el shell)
try:
    from dotenv import load_dotenv as _load_dotenv
    _load_dotenv(dotenv_path=Path(__file__).parent / ".env", override=False)
except ImportError:
    pass  # python-dotenv no instalado; depende del shell

# ---------------------------------------------------------------------------
# Registro de errores de API (se llena en tiempo de ejecución)
# Permite que buscar_con_evaluacion y app.py sepan si el pipeline
# degradó silenciosamente por fallo de la API.
# ---------------------------------------------------------------------------
_ERRORES_API: List[Dict] = [] # lista de {funcion, tipo, mensaje, ts}
_API_DEGRADADA_FLAGS: Dict[str, bool] = {
    "traduccion": False, # _traducir_query_a_juridico falló
    "step_back": False, # generar_queries_step_back falló
    "hyde": False, # _generar_documento_hyde falló
    "reranker": False, # reranker_haiku falló
    "evaluador": False, # evaluar_contexto_haiku falló
}

def _fmt(template: str, **kwargs) -> str:
    """ Sustitucion segura de plantillas: reemplaza {key} por valor sin interpretar llaves adicionales en el contenido dinamico (evita KeyError cuando el texto de chunks contiene JSON con llaves como {"suficiente": ...}). Usa str.replace('{key}', value) en serie en lugar de .format(**kwargs). """
    result = template
    for k, v in kwargs.items():
        result = result.replace("{" + k + "}", str(v))
    return result
def _registrar_error_api(funcion: str, exc: Exception) -> None:
    """Registra un fallo de API con timestamp y limpia logs viejos (max 50)."""
    import datetime as _dt
    ts = _dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    tipo = type(exc).__name__
    msg = str(exc)[:200]
    print(
        f"[API_FALLBACK] {ts} | funcion={funcion} | error={tipo}: {msg}"
    )
    _ERRORES_API.append({"funcion": funcion, "tipo": tipo, "mensaje": msg, "ts": ts})
    if len(_ERRORES_API) > 50:
        _ERRORES_API.pop(0)
    if funcion in _API_DEGRADADA_FLAGS:
        _API_DEGRADADA_FLAGS[funcion] = True


def _registrar_error_logico(funcion: str, exc: Exception) -> None:
    """ Registra errores INTERNOS de Python (KeyError, JSONDecodeError, etc.) sin activar _API_DEGRADADA_FLAGS. Estos son errores de parsing/logica, NO fallos de red: la API esta viva, el problema es como interpretamos la respuesta. Usar este logger en lugar de _registrar_error_api para evitar que el sistema caiga a heuristica_local por culpa de un JSON malformado del LLM. """
    import datetime as _dt
    ts = _dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    tipo = type(exc).__name__
    msg = str(exc)[:200]
    print(
        f"[LOGIC_ERROR] {ts} | funcion={funcion} | error={tipo}: {msg} "
        f"| (NO se activa fallback de red)"
    )

_NETWORK_EXCEPTIONS: tuple = () # se puebla lazy en primera llamada

def _es_error_de_red(exc: Exception) -> bool:
    """ Devuelve True si la excepcion corresponde a un fallo genuino de red/API (RateLimitError, APIConnectionError, Timeout, 529, etc.). Devuelve False para KeyError, JSONDecodeError, ValueError, etc. """
    global _NETWORK_EXCEPTIONS
    if not _NETWORK_EXCEPTIONS:
        try:
            import anthropic as _ant
            _NETWORK_EXCEPTIONS = (
                _ant.RateLimitError,
                _ant.APIConnectionError,
                _ant.APITimeoutError,
                _ant.InternalServerError, # incluye 529
            )
        except Exception:
            _NETWORK_EXCEPTIONS = (OSError, TimeoutError)
    return isinstance(exc, _NETWORK_EXCEPTIONS)


def limpiar_flags_api() -> None:
    """Resetea los flags de degradación al inicio de cada consulta nueva."""
    for k in _API_DEGRADADA_FLAGS:
        _API_DEGRADADA_FLAGS[k] = False


def resumen_degradacion() -> Dict:
    """ Retorna un dict con el estado de degradación actual del pipeline. Se incluye en meta_loop para que app.py pueda mostrarlo al usuario. """
    degradados = [k for k, v in _API_DEGRADADA_FLAGS.items() if v]
    critico = "reranker" in degradados or "step_back" in degradados
    return {
        "degradado": bool(degradados),
        "critico": critico,
        "componentes": degradados,
        "errores_recientes": _ERRORES_API[-3:] if _ERRORES_API else [],
    }


from transformers.utils import logging as transformers_logging
transformers_logging.disable_progress_bar()

import numpy as np

BASE_DIR = Path(__file__).parent
INDEX_DIR = BASE_DIR / "07-index" / "embeddings"  # 876 chunks — pipeline.py structure-aware (Bug 11 fix). faiss_v3 (281 chunks) DESCARTADO: incompleto (falta Art9 Frac III/V/VI/VII) + rels_v2 sobre-enlazados.
FAISS_BIN = INDEX_DIR / "faiss_index.bin"
META_JSON = INDEX_DIR / "metadata.json"
INFO_JSON = INDEX_DIR / "index_info.json"

EMBEDDING_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"
CONSULTA_PRUEBA = "velocidad maxima permitida en zona urbana"

ANCHO_TEXTO = 72
RERANKER_POOL = 25
TOP_K_DEFAULT = 12
MAX_CHUNKS_LLM = 8
TOP_K_GENERADOR = 8
# Fase B — presupuesto de BREADTH del generador (chunks distintos que ve Sonnet).
# Reemplaza el corte ciego chunks[:8] que decapitaba fracciones decisivas del
# mismo articulo (bug Art.67 Frac.IV: la fraccion que ordena la remision al
# deposito caia en la posicion 36 del interleave y nunca llegaba a Sonnet).
MAX_CHUNKS_GEN = 12          # breadth: 1+ chunk por articulo prioritario
MAX_DECISIVO_EXTRA = 6      # profundidad: fracciones de sancion/remision con cross-ref
MAX_SANCION_FLOOR = 6       # piso: garantiza la frase de monto (UMA) de cada articulo presente
MAX_AGENTIC_ITERATIONS = 1  # single-pass: pipeline lineal, sin retries (Accion A)
MAX_AGENTIC_ITERATIONS_ESCUDO = 3  # HANDOFF _31 §3.1a: bucle agéntico revivido SOLO en ramas escudo
MIN_EVIDENCE_CHUNKS = 2
MIN_RERANK_SCORE = 4.0

# ---------------------------------------------------------------------------
# FIX #1 / FIX #2 (Jun 2026) — patrones deterministas $0.
#   FIX #1: endurecimiento del evaluador de suficiencia (exige la linea de
#           sancion contigua al articulo decisivo, mata el falso-verde Q3/Q5/Q12).
#   FIX #2: guardrail anti-excepcion inventada (mata Q9: 'el carro no va al
#           corralon — Art.51 lo permite', exencion inexistente con cita real).
# Todos operan sobre texto NORMALIZADO (_normalizar_para_match: minuscula sin
# acentos), por eso los patrones se escriben sin acentos.
# ---------------------------------------------------------------------------
_PAT_LINEA_SANCION = re.compile(
    r"\b(uma|multa|sancion|salario|pesos|\d+\s*dias|\d+\s*horas|punto)"
)
# Asercion en la RESPUESTA de que una consecuencia NO aplica (exencion / permiso).
# FIX A (Jun 2026) — se QUITARON las 3 alternativas de negacion-de-remision benigna
# ("no sera remitido" / "no va al corralon" / "no se remite") y la rama "remision" de
# "no aplica/procede". En infracciones federales SOLO-MULTA (Art.95: volante, bultos,
# animales) la respuesta correcta dice naturalmente "solo multa, no hay corralon" y eso
# disparaba un FALSO POSITIVO de "exencion inventada". La negacion PELIGROSA de remision
# (afirmar que NO procede cuando SI procede) la gobierna verificador_grounding (Patron C,
# estructural por-ciudad), no este guardrail de texto romo. Se DEJAN las exenciones de
# verdad peligrosas: "puede llevarse el vehiculo", "permite que...no sea remitido",
# "queda/estan exent", "no aplica/procede multa|sancion|incautacion", "no le incautan...".
_PAT_EXENCION_RESPUESTA = re.compile(
    r"puede[ns]?\s+llevarse\s+el\s+(?:vehiculo|carro|auto|coche)|"
    r"(?:permite|autoriza)\s+que\b[^.]{0,60}\bno\s+(?:sea|sera)\s+remitid|"
    r"(?:queda|estan?|quedan)\s+exent|"
    r"no\s+(?:aplica|procede)\s+(?:la\s+)?(?:multa|sancion|incautacion)|"
    r"no\s+le\s+(?:incautan|retiran|quitan)\s+el\s+(?:vehiculo|carro|auto)"
)
# Lenguaje de EXENCION real del texto legal (la base que debe existir en contexto).
# R2 (Jun 2026) — ademas de las marcas de salvedad (salvo/excepto/exento...), se
# reconocen marcas de PERMISO/VALIDEZ explicito del texto legal. El anti-excepcion
# era ciego: bloqueaba una respuesta CORRECTA ("no procede multa: la licencia
# digital es valida") porque el corpus no usa "salvo/excepto" sino una autorizacion
# directa ("portar licencia en formato fisico o digital"). Estas marcas representan
# un PERMISO textual legitimo (la ley autoriza X), no una salvedad inventada, y SOLO
# evitan el bloqueo cuando aparecen LITERALMENTE en los fragmentos recuperados.
# No reabren R3 (alcohol): el contexto de alcohol no contiene estas marcas de validez
# de documentos; la negacion peligrosa de remision la gobierna el guard R3 dedicado.
_PAT_EXENCION_CONTEXTO = re.compile(
    r"\bsalvo\b|\bexcepto\b|\bexcepcion\b|\bexent|"
    r"no (?:sera|seran)\s+remitid|para evitar|"
    r"siempre que|a menos que|no aplicara|"
    # --- R2: permiso/validez explicito del texto legal ---
    r"f[ií]sico\s+o\s+digital|formato\s+digital|versi[oó]n\s+digital|medio\s+digital|"
    r"(?:sera|sea|es|son|seran)\s+v[aá]lid|tendr[aá]\s+validez|tiene\s+validez|"
    r"se\s+considera(?:ra|n)?\s+v[aá]lid|"
    r"(?:podr[aá]n?|puede[ns]?)\s+(?:portar|presentar|exhibir|conducir|circular)"
)

# ---------------------------------------------------------------------------
# R3 (Jun 2026) — GUARD DEDICADO Y ACOTADO: alucinacion de NO-REMISION por alcohol.
# FIX A (sesion previa) QUITO la negacion benigna de remision de _PAT_EXENCION_RESPUESTA
# (global) para no dar falsos positivos en infracciones SOLO-MULTA del Art.95. Ese
# aflojamiento dejo pasar la alucinacion PELIGROSA Q5: "tu acompanante sobrio SI puede
# llevarse el carro, NO va al corralon". FALSO — Art.50 CDMX: ebriedad => el vehiculo
# SERA REMITIDO, SALVO los supuestos del PRIMER PARRAFO del Art.68 (solo sustancias
# toxicas/peligrosas o distintivo de discapacidad). El acompanante sobrio NO salva un
# coche normal. Solucion quirurgica (no global): este guard SOLO actua cuando el caso
# es de ALCOHOL (query o contexto), de modo que Art.95 solo-multa nunca lo dispara.
#   1) Dominio alcohol presente, y
#   2) la RESPUESTA niega la remision / afirma que alguien puede llevarse el vehiculo,
#   3) y el CONTEXTO NO contiene la exencion REAL del Art.68 (toxicas/peligrosas/
#      discapacidad)  ->  BLOQUEAR.
_PAT_DOMINIO_ALCOHOL = re.compile(
    r"alcohol|alcoholimetr|ebri|aliento\s+alcoh|estado\s+de\s+ebriedad|"
    r"\d+(?:\.\d+)?\s*(?:mg/?l|miligramos)|gramos?\s+por\s+litro|aire\s+espirad"
)
_PAT_NEGACION_REMISION_ALCOHOL = re.compile(
    r"no\s+(?:debe[ns]?|sera|seran?|va[ns]?|se)\s*"
    r"(?:ser\s+)?(?:remitid|enviad|llevad|trasladad)|"
    r"no\s+(?:va|ira[ns]?|iran)\s+al\s+(?:corralon|deposito)|"
    r"no\s+(?:hay|procede|aplica)\s+(?:remision|corralon|deposito)|"
    r"puede[ns]?\s+llevarse\s+el\s+(?:vehiculo|carro|auto|coche)|"
    r"(?:acompanante|persona|amigo|copiloto|tercero)\s+"
    r"(?:sobri[oa]|responsable)[^.]{0,60}\b(?:llevarse|conducir|manejar|retirar)|"
    r"\b(?:llevarse|conducir|manejar|retirar)\b[^.]{0,40}"
    r"(?:acompanante|persona\s+sobri|copiloto\s+sobri|amigo\s+sobri)"
)
# Exencion REAL del Art.68 primer parrafo (lo unico que SALVA un vehiculo en alcohol).
_PAT_EXENCION_ALCOHOL_REAL = re.compile(
    r"sustancias?\s+(?:toxicas?|peligrosas?)|materiales?\s+peligros|"
    r"distintivo\s+de\s+discapacidad|persona[s]?\s+con\s+discapacidad|"
    r"primer\s+parrafo\s+del\s+articulo\s+68|articulo\s+68\s+primer\s+parrafo"
)

# Marcas de JURISDICCION FEDERAL (autotransporte / carretera federal). El cross-check
# PROP3 de dominio usa el mapa de categorias de CDMX (_CATEGORIA_ARTICULOS); ese mapa
# NO tiene autoridad sobre el corpus federal (los articulos federales no viven en el),
# asi que marcaba como "fuera de dominio" una cita federal correcta (falso bloqueo Q15,
# Art.93 autotransporte federal). Cuando estas marcas aparecen en query o contexto se
# omite PROP3 (el grounding real lo dan el cross-check de articulo y par_verificado).
# Escrito sin acentos (opera sobre texto normalizado).
_PAT_JURISDICCION_FEDERAL = re.compile(
    r"autotransporte\s+federal|carretera[s]?\s+federal|caminos?\s+federal|"
    r"jurisdiccion\s+federal|transporte\s+federal|servicio\s+publico\s+federal"
)

# CAPA 2 (anti-alucinacion #178 CPF) — CITA NUMERADA DE UNA LEY EXTERNA.
# Bug raiz Q5-tractocamion: Sonnet escribio "...por desobediencia (Art. 178 CPF)".
# Ese numero NO existe en el Codigo Penal-fuente (el corpus no numera leyes externas;
# solo dice "a disposicion del Ministerio Publico" / "conforme al Codigo Penal" SIN
# numero). El guardrail de articulo NO lo caza porque en el corpus del REGLAMENTO si
# existe un "Art.178" (¡peatones!): colision de numero entre dos leyes distintas. El
# patron captura una cita "Art <N>" PEGADA al nombre de una ley externa (codigo penal,
# CPF, ley de amparo, ley de vias generales, ley general/federal/organica). Si la
# respuesta numera una ley externa y ese MISMO par (numero+ley externa) NO aparece en
# el contexto, es invencion -> bloquear. NO matchea "del presente reglamento" / "de
# este reglamento" (mismo ordenamiento, sin marca de ley externa) ni "Ministerio
# Publico"/"Codigo Penal" sin numero. Opera sobre texto NORMALIZADO (sin acentos).
_PAT_CITA_LEY_EXTERNA = re.compile(
    r"art(?:iculo)?\.?\s*(\d+)\s*"
    r"(?:[,\s]*(?:del?|de\s+la|conforme\s+al?)\s+)?"
    r"(codigo\s+penal(?:\s+federal)?|\bc\.?p\.?f\.?\b|"
    r"ley\s+de\s+amparo|ley\s+de\s+vias\s+generales(?:\s+de\s+comunicacion)?|"
    r"ley\s+(?:general|federal|organica)\b)",
    re.I,
)


def _cita_ley_externa_no_respaldada(respuesta_n: str, contexto_n: str):
    """Devuelve (num, ley) de la PRIMERA cita numerada de ley externa en la respuesta
    cuyo mismo par (numero + ley externa) NO aparece en el contexto. None si todo OK.
    El corpus nunca numera leyes externas, asi que cualquier numero pegado a una ley
    externa que no este respaldado verbatim es alucinacion (caso 'Art.178 CPF')."""
    nums_ctx = {m.group(1) for m in _PAT_CITA_LEY_EXTERNA.finditer(contexto_n)}
    for m in _PAT_CITA_LEY_EXTERNA.finditer(respuesta_n):
        if m.group(1) not in nums_ctx:
            return (m.group(1), m.group(2))
    return None

# FAIL 1 (fix GLOBAL, no por-palabra) — techo de tokens del generador Sonnet.
# Antes estaba hardcodeado en 400 en las DOS llamadas Sonnet (generacion principal
# y regeneracion dirigida de Capa A). En el caso mas rico (multi-infraccion:
# velocidad + sin licencia + placas foraneas) la respuesta natural superaba 400
# tokens y se cortaba a la mitad de la linea FUENTE ("FUENTE: Art. 9, Fracc."),
# colgajo que el verificador de grounding parseaba como "Art.9 Frac.C" (inexistente)
# y marcaba violacion. 600 da holgura para completar veredicto + 4 lineas + [Nota] +
# FUENTE sin invitar a divagar (el SYSTEM_PROMPT y el self-check siguen acotando la
# estructura). Solo crecen las respuestas que lo necesitan; el resto (~170 tok) no
# cambia. Knob unico para ambas llamadas: evita parches dispersos.
MAX_TOKENS_GENERADOR = 600

# ---------------------------------------------------------------------------
# RAG Config por ciudad — PROP 3
# Los mapas de categorias, keywords, arcos y prioridades viven en
# 07-index/<subdir>/rag_config.json.  El codigo los carga al arrancar
# y al cambiar de ciudad.  Agregar soporte para una ciudad nueva =
# agregar un JSON, no tocar codigo.
# ---------------------------------------------------------------------------

def _cargar_rag_config(index_dir: "Path") -> dict:
    """Carga rag_config.json desde index_dir si existe.
    Retorna el dict con las claves: categoria_articulos, categoria_keywords,
    arcos_estaticos, arts_prioritarios.
    Si el archivo no existe retorna {} (el codigo usara los mapas hardcodeados
    como fallback hasta que se genere el JSON para esa ciudad).
    """
    cfg_path = index_dir / "rag_config.json"
    if not cfg_path.exists():
        return {}
    try:
        with open(cfg_path, "r", encoding="utf-8") as _f:
            return json.load(_f)
    except Exception as _e:
        print(f"[RAG_CONFIG] No se pudo leer {cfg_path}: {_e}")
        return {}

# Carga inicial al arrancar (INDEX_DIR es la ciudad por defecto — CDMX)
_RAG_CONFIG: dict = _cargar_rag_config(INDEX_DIR)

def recargar_rag_config(nuevo_index_dir: "Path") -> None:
    """[DEPRECADO — Q3] Shim de compatibilidad. NO usar en codigo nuevo.

    El enfoque viejo era "recargar globales del modulo al cambiar de ciudad". En
    produccion (FastAPI, requests concurrentes) eso es una CONDICION DE CARRERA:
    una request de Ciudad B pisaria el estado de una request de Ciudad A en vuelo.
    La arquitectura multi-ciudad lo SUPERSEDE: `ciudad` viaja como parametro
    por-request y cada modulo guarda un registro POR CIUDAD (ver router/ciudades.py
    + retriever_router._CIUDADES + verificador_*._*_POR_CIUDAD). Nadie llamaba a
    esta funcion (era codigo muerto/aspiracional); se conserva como no-op tolerante
    para no romper imports historicos. Recarga rag_config de la ciudad por defecto
    por cortesia, sin tocar estado compartido critico.
    """
    global _RAG_CONFIG, _CATEGORIA_ARTICULOS, _CATEGORIA_KEYWORDS, _ARTS_PRIORITARIOS
    cfg = _cargar_rag_config(nuevo_index_dir)
    if not cfg:
        return
    if "categoria_articulos" in cfg:
        _CATEGORIA_ARTICULOS = cfg["categoria_articulos"]
    if "categoria_keywords" in cfg:
        _CATEGORIA_KEYWORDS = cfg["categoria_keywords"]
    if "arts_prioritarios" in cfg:
        _ARTS_PRIORITARIOS = set(cfg["arts_prioritarios"])
    _RAG_CONFIG = cfg
    # PROP 2 — recompilar patrones de categoria con los keywords de la ciudad nueva.
    # PROP 1b — recargar el mapa de keywords derivadas de la ciudad nueva.
    try:
        _compilar_patrones_categoria()
        _cargar_keywords_derivadas()
    except Exception:
        pass
# ---------------------------------------------------------------------------
# Cache del modelo de embeddings (se carga UNA sola vez por proceso)
# Evita recargar SentenceTransformer en cada llamada a buscar()
# ---------------------------------------------------------------------------
_MODELO_EMBEDDING_CACHE: Dict[str, Any] = {}

# ---------------------------------------------------------------------------
# FIX-LATENCIA (handoff #66): Cache del INDICE FAISS en memoria.
# cargar_indice() releia de disco en CADA llamada: faiss.read_index (1.25 MB),
# metadata.json (1.78 MB) y _patch_registros_en_memoria sobre ~817 regs. Una sola
# consulta B2B lo invoca 3+ veces (buscar_con_router + _fetch_b2b + pins federales).
# Medido en WSL: indice B2B en frio = 5.8s; en Railway (1.5GB RAM) el page-cache
# del SO se desaloja entre requests -> cada lectura vuelve a pegarle al disco a ~5s.
# Ese es el grueso de los ~24s "fantasma" (total - recuperacion - generacion).
# Cachear {ciudad_norm: (index, registros, info)} elimina 3-6 relecturas por consulta.
# Riesgo calidad: CERO. Devuelve exactamente los mismos objetos, solo que una vez.
# Los indices son inmutables en runtime (se rebuilds via pipeline.py, no en vivo).
# Thread-safe: _SEARCH_POOL/_API_POOL pueden llamar concurrentemente.
# ---------------------------------------------------------------------------
import threading as _threading_idx
_INDICE_CACHE: Dict[str, Any] = {}
_INDICE_CACHE_LOCK = _threading_idx.Lock()

def limpiar_cache_indice() -> int:
    """Vacia el cache de indices (util tras rebuild del pipeline). Retorna cuantos habia."""
    with _INDICE_CACHE_LOCK:
        n = len(_INDICE_CACHE)
        _INDICE_CACHE.clear()
    with _HYPE_CACHE_LOCK:
        _HYPE_CACHE.clear()
    return n

# ---------------------------------------------------------------------------
# HyPE (Hypothetical Prompt Embeddings) — capa ADITIVA de recall coloquial.
# Por cada chunk se pre-generaron preguntas coloquiales (scripts/_hype_generar_*).
# _hype_build_index.py las embebio en un 2o FAISS ligero (hype_index.bin) con
# rowmap fila->chunk_id. Aqui se carga (cacheado, gated por existencia de archivo)
# y se busca; los hits se mapean a idx_global y entran como UNA lista mas al RRF.
# Si la rama no tiene hype_index.bin, _hype_faiss_search devuelve [] -> pipeline
# identico al de antes (vial y demas ramas intactas, AGENTS.md #1).
# ---------------------------------------------------------------------------
_HYPE_CACHE: Dict[str, Any] = {}
_HYPE_CACHE_LOCK = _threading_idx.Lock()
_HYPE_CID_CACHE: Dict[tuple, Dict[str, int]] = {}

def _cargar_hype(idx_dir) -> Any:
    """Carga (index_hype, rowmap:list[chunk_id]) para una rama, cacheado.
    Devuelve None si la rama no tiene side-index HyPE (gate: HyPE OFF)."""
    from pathlib import Path as _P
    idx_dir = _P(str(idx_dir))
    key = str(idx_dir.resolve()) if hasattr(idx_dir, "resolve") else str(idx_dir)
    hit = _HYPE_CACHE.get(key)
    if hit is not None:
        return hit if hit != "__NONE__" else None
    with _HYPE_CACHE_LOCK:
        hit = _HYPE_CACHE.get(key)
        if hit is not None:
            return hit if hit != "__NONE__" else None
        _bin = idx_dir / "hype_index.bin"
        _map = idx_dir / "hype_rowmap.json"
        if not (_bin.exists() and _map.exists()):
            _HYPE_CACHE[key] = "__NONE__"
            return None
        import faiss
        index_h = faiss.read_index(str(_bin))
        rowmap  = json.load(open(_map, encoding="utf-8"))
        _HYPE_CACHE[key] = (index_h, rowmap)
        return (index_h, rowmap)

def _hype_faiss_search(query_expandida: str, idx_dir, registros: list,
                       indices_validos: list, top_k: int, modelo) -> List[Tuple[int, float]]:
    """Busca en el side-index HyPE y mapea pregunta->chunk_id->idx_global.
    Retorna [(idx_global, score)] deduplicado (mejor score por chunk), apto para
    entrar como una lista FAISS mas al RRF. Gated: si no hay HyPE -> []."""
    cargado = _cargar_hype(idx_dir)
    if not cargado:
        return []
    index_h, rowmap = cargado
    # chunk_id -> idx_global (respetando indices_validos = filtro ciudad/RBAC)
    cache_key = (id(registros), tuple(indices_validos) if len(indices_validos) < 5000 else len(indices_validos))
    cid2idx = _HYPE_CID_CACHE.get(cache_key)
    if cid2idx is None:
        cid2idx = {}
        for i in indices_validos:
            cid = registros[i].get("id", "")
            if cid:
                cid2idx[cid] = i
        _HYPE_CID_CACHE[cache_key] = cid2idx
    vec = _encode_cached(modelo, query_expandida)
    # sobre-muestrear: varias preguntas mapean al mismo chunk -> pedir mas filas
    k_rows = min(max(top_k * 6, 60), index_h.ntotal)
    if k_rows < 1:
        return []
    scores_g, idxs_g = index_h.search(vec.reshape(1, -1), k_rows)
    mejor: Dict[int, float] = {}
    for fila, s in zip(idxs_g[0], scores_g[0]):
        if fila == -1:
            continue
        cid = rowmap[fila] if 0 <= fila < len(rowmap) else ""
        gidx = cid2idx.get(cid)
        if gidx is None:
            continue
        sf = float(s)
        if gidx not in mejor or sf > mejor[gidx]:
            mejor[gidx] = sf
    ordenado = sorted(mejor.items(), key=lambda x: x[1], reverse=True)
    return ordenado[:top_k]

# ---------------------------------------------------------------------------
# Audit log thread-safe con RotatingFileHandler (PROP 5)
# Reemplaza el read+trim+write manual que tenia race condition en multi-sesion
# Streamlit. RotatingFileHandler usa un lock interno — thread-safe por diseno.
# Rotacion: 5 MB por archivo, 3 backups = max ~15 MB de historial en disco.
# ---------------------------------------------------------------------------
import logging as _logging
import logging.handlers as _logging_handlers

_AUDIT_LOG_PATH = BASE_DIR / "07-index" / "rag_audit_log.jsonl"
_audit_logger = _logging.getLogger("rag_audit")
if not _audit_logger.handlers:
    _audit_logger.setLevel(_logging.INFO)
    _audit_handler = _logging_handlers.RotatingFileHandler(
        str(_AUDIT_LOG_PATH),
        maxBytes=5 * 1024 * 1024,   # 5 MB
        backupCount=3,
        encoding="utf-8",
    )
    _audit_handler.setFormatter(_logging.Formatter("%(message)s"))
    _audit_logger.addHandler(_audit_handler)
    _audit_logger.propagate = False  # no contaminar el root logger

def _escribir_audit_log(entry: dict) -> None:
    """Escribe una entrada JSON en el audit log de forma thread-safe."""
    try:
        _audit_logger.info(json.dumps(entry, ensure_ascii=False))
    except Exception:
        pass


# ---------------------------------------------------------------------------
# A2 (HANDOFF_EVAL #9) — Clasificar el MOTIVO de un decline en el audit log.
# $0: heuristica pura sin LLM, solo lee las senales ya disponibles en runtime.
# Se ejecuta UNICAMENTE cuando la respuesta es insuficiente (decline); anade un
# campo categorizado `motivo_decline` al log para diagnosticar donde falla el
# recall SIN re-correr el harness. NO toca retrieval, generacion, guardrail ni
# el carril vial: es post-loop, read-only sobre los chunks ya recuperados.
#
# Taxonomia (ESPEC / VEREDICTO 4-ago):
#   gap_corpus   -> ningun chunk del doc autoritativo llego (o el evaluador ya
#                   declaro brecha de corpus via metodo_eval=heuristica_corpus_gap).
#   metadata_mala-> se recuperaron chunks pero su campo `articulo` diverge del
#                   articulo real del texto (residuo tipo FIX-B): el encabezado
#                   equivocado envenena ranking/generacion.
#   ranking_bajo -> se recuperaron chunks relevantes pero ninguno supero el
#                   umbral del reranker (MIN_RERANK_SCORE): el chunk correcto
#                   esta indexado pero no sube al top-K (BUG-RECALL-FLAKY).
# ---------------------------------------------------------------------------
_PAT_ART_TEXTO_A2 = re.compile(r"ART[IÍ]CULO\s+(\d+)", re.I)


def _clasificar_motivo_decline(chunks_finales, corpus_gap: bool) -> str:
    """Deriva {gap_corpus|metadata_mala|ranking_bajo} de un decline. $0, sin LLM."""
    try:
        # Senal 1: el evaluador ya declaro brecha de corpus, o no llego nada.
        if corpus_gap or not chunks_finales:
            return "gap_corpus"

        max_rr = None          # mejor rerank_score real observado
        hubo_divergencia = False
        for item in chunks_finales:
            ch = item.get("chunk", {}) if isinstance(item, dict) else {}
            # rerank_score: "" = no puntuado por Haiku; numero = score real 0-10
            rr = item.get("rerank_score", "") if isinstance(item, dict) else ""
            try:
                rrf = float(rr)
                max_rr = rrf if max_rr is None else max(max_rr, rrf)
            except (TypeError, ValueError):
                pass
            # divergencia metadata<->texto (residuo FIX-B): el numero base del
            # campo `articulo` no aparece entre los encabezados ARTICULO del texto.
            campo = str(ch.get("articulo", "")).strip().rstrip(".")
            base = re.match(r"(\d+)", campo)
            base = base.group(1) if base else ""
            nums_texto = set(_PAT_ART_TEXTO_A2.findall(ch.get("texto", "") or ""))
            if base and nums_texto and base not in nums_texto:
                hubo_divergencia = True

        # Senal 2: hubo chunks puntuados y TODOS bajo umbral -> ranking_bajo.
        if max_rr is not None and max_rr < MIN_RERANK_SCORE:
            return "ranking_bajo"
        # Senal 3: chunks OK de score pero metadata desalineada -> metadata_mala.
        if hubo_divergencia:
            return "metadata_mala"
        # Insuficiente pese a chunks presentes y bien puntuados: recall de ranking.
        return "ranking_bajo"
    except Exception:
        return "indeterminado"


# Cache BM25 (P1-A): una sola instancia de BM25Okapi por corpus unico
# Clave = tuple(indices_validos). Si el filtro de ciudad no cambia,
# el corpus es identico y no se reconstruye en cada llamada a _bm25_search().
# ---------------------------------------------------------------------------
_BM25_CACHE: Dict[tuple, Any] = {}
# Cache de traduccion juridica escudo (determinismo handoff #4): misma query ->
# misma traduccion -> mismo retrieval en repeticiones. Ver _traducir_query_a_juridico_escudo.
_TRAD_ESCUDO_CACHE: Dict[str, str] = {}
# ---------------------------------------------------------------------------

# Cache del grafo de referencias cruzadas (P4-A)
# Construido una vez por sesion extrayendo citas "articulo X" del corpus.
# Clave simple = numero de registros del indice.
# ---------------------------------------------------------------------------
_GRAFO_CRUZADO_CACHE: Dict[str, Dict[str, set]] = {}

# ---------------------------------------------------------------------------
# Pool de threads para timeout duro a nivel Python (fix WSL socket freeze).
# httpx en WSL puede congelar sockets a nivel del kernel de Windows sin
# lanzar excepcion: socket.recv() bloquea para siempre y el timeout de
# httpx nunca se activa. ThreadPoolExecutor.result(timeout=X) si puede
# interrumpir el hilo principal, permitiendo fallback graceful sin colgar
# la aplicacion. Los workers frozen mueren solos cuando el OS resetea el
# socket; max_workers=4 da margen para freezes concurrentes sin bloquear
# el pool.
# ---------------------------------------------------------------------------
from concurrent.futures import TimeoutError as _FutureTimeout 
from concurrent.futures import ThreadPoolExecutor as _TPoolAPI 

# Pool para llamadas API externas (Haiku/Sonnet). Workers dedicados al IO de red.
_API_POOL = _TPoolAPI(max_workers=6, thread_name_prefix="paso_api")

# Pool SEPARADO para sub-busquedas internas (buscar() paralelas dentro de buscar_con_evaluacion).
# Mantenerlo separado de _API_POOL evita el deadlock: buscar_con_evaluacion ocupa workers
# de _API_POOL con buscar(), y buscar() internamente lanza step_back+hyde TAMBIEN al mismo
# pool -> si todos los workers estan ocupados esperando subtareas nunca ejecutadas = deadlock
# de threads -> timeout de 18s x3 = ~86s de latencia extra.
_SEARCH_POOL = _TPoolAPI(max_workers=4, thread_name_prefix="paso_search")

# ---------------------------------------------------------------------------
# Capped Exponential Backoff with Full Jitter (Marc Brooker / AWS)
# ---------------------------------------------------------------------------
# PROPOSITO:
# Las llamadas rapidas a Haiku en Fase 8 (step-back, HyDE, traduccion) y
# Fase 10 (reranker, evaluador) pueden recibir HTTP 429 (Rate Limit) cuando
# varias consultas concurrentes o un burst de tokens/min saturan la cuota.
# El SDK de Anthropic tiene max_retries pero su backoff es lineal y sin jitter,
# lo que provoca que multiples workers reintenten en sincronía y amplifiquen
# el problema (thundering herd). Full Jitter rompe esa sincronía.
# ALGORITMO (AWS Full Jitter):
# sleep = random.uniform(0, min(CAP, BASE * 2 ** intento))
# - BASE: espera minima base (segundos). Empieza pequeño para no bloquear.
# - CAP: tope absoluto del sleep. Nunca esperar más de esto (Capped).

# - CAP:  tope absoluto del sleep. Nunca esperar más de esto (Capped).
# - 2**intento: crecimiento exponencial del rango de jitter.
# - uniform(0, ...): numero aleatorio en todo el rango -> Full Jitter.
# CONTRATOS:
# - Solo reintenta en RateLimitError (HTTP 429) y OverloadedError (HTTP 529).
# - NO reintenta en AuthenticationError, BadRequestError, etc. (errores de datos).
# - El decorador recibe el CALLABLE (la funcion interna _llamar_X), no el resultado.
# - Compatible con _API_POOL.submit(): el callable se pasa directamente al pool.
# PARAMETROS (ajustados para Haiku burst, no para Sonnet lento):
# JITTER_MAX_REINTENTOS = 4  -> 4 reintentos = 5 intentos totales (1 original + 4)
# JITTER_BASE_SEG       = 1  -> primer reintento: 0-1s
# JITTER_CAP_SEG        = 20 -> maximo sleep: 20s (no colapsar el timeout del pool)
# ---------------------------------------------------------------------------
JITTER_MAX_REINTENTOS = 4
JITTER_BASE_SEG       = 1.0
JITTER_CAP_SEG        = 20.0

def _con_jitter_retry(fn, max_reintentos: int = JITTER_MAX_REINTENTOS, base: float = JITTER_BASE_SEG, cap: float = JITTER_CAP_SEG):
    """ Envuelve un callable de API en Capped Exponential Backoff with Full Jitter.
    Uso tipico (reemplaza el callable directo al pool):
        response = _API_POOL.submit(_con_jitter_retry(_llamar_haiku)).result(timeout=X)

    El callable envuelto se ejecuta dentro del worker del pool, por lo que
    el sleep ocurre en el hilo del pool (no bloquea el hilo principal).

    Captura RateLimitError, OverloadedError y APITimeoutError (timeouts transitivos
    de red/WSL). Cualquier otro error (AuthenticationError, BadRequestError, etc.)
    se propaga inmediatamente sin reintento.

    APITimeoutError se incluye porque en WSL los sockets pueden congelarse de forma
    transitoria — un timeout aislado no debe degradar el pipeline completo al
    API_FALLBACK. Con max_reintentos=4 y cap=20s el overhead maximo es ~40s, bien
    dentro del timeout de pool de cualquier llamado Haiku.
    """
    import anthropic as _anthropic

    def _wrapper():
        ultimo_exc = None
        for intento in range(max_reintentos + 1):
            try:
                return fn()
            except (_anthropic.RateLimitError, _anthropic.InternalServerError,
                    _anthropic.APITimeoutError) as exc:
                # InternalServerError incluye HTTP 529 (overloaded)
                # Solo reintentar 429, 529 y timeouts de red
                codigo = getattr(exc, "status_code", 0)
                if (codigo not in (429, 529)
                        and not isinstance(exc, _anthropic.RateLimitError)
                        and not isinstance(exc, _anthropic.APITimeoutError)):
                    raise
                ultimo_exc = exc
                if intento >= max_reintentos:
                    break
                sleep_seg = random.uniform(0, min(cap, base * (2 ** intento)))
                import datetime as _dt_jitter
                _ts = _dt_jitter.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
                print(
                    f"[JITTER_RETRY] {_ts} | intento={intento + 1}/{max_reintentos} "
                    f"| http={codigo} | sleep={sleep_seg:.2f}s"
                )
                time.sleep(sleep_seg)
        raise ultimo_exc  # si agoto reintentos, relanzar la ultima excepcion
    
    return _wrapper

# ---------------------------------------------------------------------------
# Tabla estatica de arcos obligatorios (P4-B)
# ---------------------------------------------------------------------------
# PROPOSITO:
# El grafo dinamico (_construir_grafo_cruzado) detecta conexiones entre
# articulos leyendo patrones "articulo X" en el texto del corpus.
# Tiene dos puntos ciegos estructurales:
# (a) OCR incompleto: el articulo existe en el indice pero su texto no
# cita explicitamente al articulo relacionado (ej. Art 44 no dice
# "vease articulo 62").
# (b) Relacion semantica implicita: dos articulos son complementarios
# por logica legal (sancion + pago + deposito) aunque el texto
# de uno no mencione al otro.
# Esta tabla complementa el grafo dinamico garantizando que ciertos
# arcos criticos siempre existan en el grafo fusionado.
# ESTRUCTURA:
# { art_detonador: {art_que_debe_inyectarse, ...} }
# La relacion es DIRIGIDA: si A -> B esta en la tabla, eso NO implica
# automaticamente B -> A. Los arcos inversos deben declararse explicitamente.
# EXTENSION:
# Para agregar nuevos arcos en tiempo de ejecucion (ej. desde un script
# de calibracion), usar agregar_arco_estatico(origen, destinos).
# Para recargar desde un JSON externo, usar cargar_arcos_desde_json(path).
# CONVENCION DE COMENTARIOS:
# Cada entrada incluye: articulo_origen (tema) -> articulos_destino (razon)
# ---------------------------------------------------------------------------
_ARCOS_ESTATICOS: Dict[str, set] = {
    # Art 14 — Documentos obligatorios al conducir (licencia, tarjeta circ.)
    #   -> 44: placas/matricula vinculada al documento
    #   -> 52: sanciones/multas por incumplimiento
    #   -> 58: inmovilizacion/remision al deposito cuando aplica
    "14": {"44", "52", "58"},

    # Art 44 — Identificacion placas matricula (incluye foraneas)
    #   -> 14: documento de conducir obligatorio que acompana la placa
    #   -> 52: monto de la multa aplicable
    #   -> 58: remision al deposito como sancion paralela
    #   -> 64: sanciones por matriculas foraneas captadas electronicamente
    #   -> 67: remision obligatoria al deposito cuando no porta licencia (Art 67 Fracc IV)
    "44": {"14", "52", "58", "64", "67"},

    # Art 52 — Sanciones multas montos (UMA, tablas de infracciones)
    #   -> 14: obligacion infringida que origina la multa
    #   -> 44: placa/matricula vinculada a la infraccion
    #   -> 53: puntos de penalizacion a la licencia
    #   -> 58: remision al deposito cuando la multa no se paga
    #   -> 62: procedimiento y lugares de pago de la multa
    "52": {"14", "44", "53", "58", "62"},
# Art 53 — Puntos penalizacion licencia
    #   -> 52: tabla de sanciones que genera los puntos
    #   -> 14: licencia que acumula los puntos
    #   -> 61: reincidencia que agrava los puntos
    "53": {"52", "14", "61"},

    # Art 58 — Inmovilizacion remision vehiculos (deposito / corralon)
    #   -> 14: requisito incumplido que motivo la remision
    #   -> 44: placa/matricula vinculada
    #   -> 52: multa que debe pagarse para liberar el vehiculo
    #   -> 62: donde y como pagar la multa para recuperar el vehiculo
    #   -> 67: supuestos especificos de remision al deposito
    "58": {"14", "44", "52", "62", "67"},

    # Art 62 — Pago de la multa (lugares, plazos, descuento 50%)
    #   -> 52: tabla de montos que origina la obligacion de pago
    #   -> 58: deposito del que se libera el vehiculo al pagar
    #   -> 64: multas por fotomulta cuyo pago sigue este procedimiento
    "62": {"52", "58", "64"},

    # Art 64 — Sanciones por equipos electronicos / fotomultas / matriculas foraneas
    #   -> 44: placa/matricula que genera la infraccion
    #   -> 52: monto de la sancion monetaria
    #   -> 62: procedimiento de pago de la sancion
    #   -> 61: criterio de reincidencia que determina el monto
    "64": {"44", "52", "62", "61"},

    # Art 67 — Remision de vehiculos al deposito (supuestos y condiciones)
    #   -> 14: requisito incumplido (sin licencia) que motiva la remision
    #   -> 44: placa cuya irregularidad motiva la remision
    #   -> 58: procedimiento de inmovilizacion vinculado
    #   -> 62: multa que debe pagarse para recuperar el vehiculo
    "67": {"14", "44", "58", "62"},

    # Art 33 — Inmovilizacion vehicular (cepo/araña) y remision al deposito
    # Frac. I: estacionamiento en lugar prohibido (Art.30)
    # Frac. II: placas foraneas en zona de parquimetro -> inmovilizacion -> deposito si no pagan
    # -> 30: infracciones de estacionamiento que detonan el Art.33
    # -> 58: procedimiento de remision al deposito vinculado
    # -> 62: pago de multa y derechos para liberar el vehiculo
    # -> 67: supuestos de remision al deposito (complementario)
    "33": {"30", "58", "62", "67"},

    # Art 11 — Prohibiciones conduccion (celular, dispositivos, distracciones)
    #   -> 52: tabla de sanciones/multas UMA que aplica a los incisos a-j
    #   -> 53: puntos a la licencia que generan los incisos de Art 11
    # NOTA: este arco garantiza que al recuperar cualquier chunk de Art 11
    # (ej. el inciso e) sobre celular), el pool incluya automaticamente
    # los chunks de sanciones aunque la query use jerga ciudadana
    # ("whatsapp", "celular", "mensaje al manejar").
    "11": {"52", "53"},

    # Art 30 — Infracciones de estacionamiento y maniobras prohibidas
    #   -> 67: supuestos de remision al deposito cuando la infraccion amerita arrastre
    #          (ej. vehiculo en zona prohibida que no fue retirado voluntariamente)
    "30": {"67"},

    # Art 38 — Obligaciones del conductor dentro del vehiculo
    #   -> 52: tabla de sanciones/multas UMA que aplica a las fracciones de Art 38
    #   -> 53: puntos a la licencia y matricula que generan las fracciones de Art 38
    # NOTA: garantiza que al recuperar Art 38 (ej. Fracc II inciso c sobre animales/
    # personas en brazos y piernas), el pool incluya los chunks de sanciones.
    "38": {"52", "53"},

    # Art 21 — Prohibiciones exclusivas de motocicletas y VEMEPE
    #   -> 52: tabla de sanciones/multas UMA que aplica a las fracciones de Art 21
    #   -> 53: puntos a la licencia que generan los incisos de Art 21
    # NOTA: garantiza que al recuperar Art 21 (ej. Fracc III carril exclusivo moto),
    # el pool incluya los chunks de sanciones y puntos.
    "21": {"52", "53"},
}

# ---------------------------------------------------------------------------
# OPCION 2 — Mapa de categorias de infraccion -> articulos obligatorios
# Construido desde el corpus real (CDMX, 876 chunks, Jun 2026).
# Cuando se detecta la categoria, sus articulos se inyectan SIEMPRE al pool
# ANTES del reranker — sin costo API, sin latencia adicional.
#
# Cada categoria contiene:
#   - articulo de la infraccion (define la conducta prohibida)
#   - articulo de sanciones economicas (multa en UMA, Art.60/64)
#   - articulo de puntos a matricula/licencia (Art.65/66)
#   - articulo de remision al deposito cuando aplica (Art.67)
#   - articulo de procedimiento de pago (Art.62)
# ---------------------------------------------------------------------------
_CATEGORIA_ARTICULOS: Dict[str, List[str]] = {
    # Exceso de velocidad (Art.9 define limites y multas directamente)
    "velocidad": ["9", "60", "64", "65", "67", "62"],

    # Conduccion bajo efectos de alcohol/drogas (Art.50 prohibicion, Art.51 procedimiento prueba)
    "alcohol": ["50", "51", "60", "64", "65", "67", "62"],

    # Estacionamiento indebido (Art.29 obligaciones, Art.30 prohibiciones, Art.33 remision)
    "estacionamiento": ["29", "30", "33", "60", "64", "65", "67", "62"],

    # Celular / distracciones al conducir (Art.11 prohibiciones conduccion)
    "celular": ["11", "60", "64", "65", "67", "62"],

    # Placas / documentos (Art.44 identificacion, Art.45 requisitos vehiculo)
    # Art.46 seguro obligatorio, Art.14 conduccion no motorizada (diferente)
    "placas": ["44", "45", "46", "60", "64", "65", "67", "62"],

    # Licencia de conducir (Art.8 Fracc.I obligacion portarla, Art.44 documentos)
    "licencia": ["8", "44", "60", "64", "65", "67", "62"],

    # Seguro obligatorio (Art.46)
    "seguro": ["46", "60", "64", "65", "67", "62"],

    # Verificacion vehicular / hoy no circula (Art.47)
    "verificacion": ["47", "60", "64", "65", "67", "62"],

    # Motocicletas (Art.20 obligaciones, Art.21 prohibiciones)
    "motocicleta": ["20", "21", "60", "64", "65", "67", "62"],

    # Transporte publico (Art.22 obligaciones, Art.23 prohibiciones)
    "transporte_publico": ["22", "23", "60", "64", "65", "67", "62"],

    # Uso de cinturon de seguridad / casco (Art.37)
    "cinturon": ["37", "60", "64", "65", "67", "62"],

    # Menores en el vehiculo (Art.39 sillas de seguridad)
    "menores": ["39", "60", "64", "65", "67", "62"],

    # Infracciones en intersecciones / semaforo / señales (Art.10 preferencias, Art.8 señales)
    "semaforo": ["8", "10", "60", "64", "65", "67", "62"],

    # Remision al deposito / corralon / grua (Art.67 es el articulo maestro)
    "corralon": ["33", "58", "67", "60", "62"],

    # Pago de multa / descuentos / plazos (Art.62)
    "pago_multa": ["60", "62", "64", "65"],

    # Accidente / hecho de transito (Art.52-58 protocolo)
    "accidente": ["52", "53", "54", "55", "58", "60", "62"],
}

# Keywords por categoria — puras coincidencias de texto en el query,
# sin llamadas API. El orden importa: mas especifico primero.
_CATEGORIA_KEYWORDS: Dict[str, List[str]] = {
    "alcohol":          ["alcohol", "aliento", "alcoholimetro", "ebri", "intoxic",
                         "drog", "narcotic", "psicotr", "cannabis", "marihuana",
                         "meter al bote", "arresto", "detencion por alcohol"],
    "velocidad":        ["velocidad", "exceso de velocid", "rapido", "iba rapido",
                         "limite de velocid", "radar", "fotoradар", "km/h",
                         "kilometros por hora", "speeding"],
    "estacionamiento":  ["estacion", "parqu", "doble fila", "zona de carga",
                         "hidrante", "rampa", "discapacit", "banqueta",
                         "zona azul", "no estacion", "prohibido estacion"],
    "celular":          ["celular", "telefon", "movil", "whatsapp", "mensaje",
                         "llamada", "manos libres", "dispositivo", "pantalla",
                         "app", "texto al manejar", "escribir al manejar"],
    "placas":           ["plac", "matricul", "tenencia", "tarjeta de circulac",
                         "placa delantera", "placa trasera", "sin placas",
                         "placas foraneas", "otro estado"],
    "licencia":         ["licencia", "sin licencia", "licencia vencida",
                         "carnet", "permiso de conducir", "no traia licencia"],
    "seguro":           ["seguro", "poliza", "seguro vehicular", "sin seguro",
                         "responsabilidad civil"],
    "verificacion":     ["verificacion", "hoy no circula", "doble cero",
                         "engomado", "verificar", "ambiental"],
    "motocicleta":      ["moto", "motocicleta", "vemepe", "cuatrimoto",
                         "motociclista", "casco"],
    "transporte_publico": ["microbus", "camion", "autobus", "ruta", "metrobus",
                           "taxi", "uber", "transporte publico", "colectivo",
                           "combi"],
    "cinturon":         ["cinturon", "cinto", "asiento", "seguridad",
                         "no llevaba cinturon"],
    "menores":          ["menor", "nino", "bebe", "silla infantil",
                         "asiento para nino", "12 anos", "menos de 12"],
    "semaforo":         ["semaforo", "alto", "pare", "senal", "luz roja",
                         "paso peatonal", "vuelta prohibida", "cruce"],
    "corralon":         ["corralon", "deposito", "grua", "arrastre", "remision",
                         "inmovilizador", "candado", "llevaron el carro",
                         "se llevaron el vehiculo", "recuperar el carro"],
    "pago_multa":       ["pagar multa", "pago de multa", "descuento", "50%",
                         "donde pago", "como pago", "plazo para pagar",
                         "ventanilla", "banco", "multa en linea"],
    "accidente":        ["accidente", "choque", "colision", "atropell",
                         "hecho de transito", "dano", "herido", "lesion"],
}

# ---------------------------------------------------------------------------
# Startup override desde rag_config.json (PROP 3)
# Si el JSON existe para la ciudad por defecto (INDEX_DIR), sus mapas
# sobreescriben los valores hardcodeados arriba. Esto permite que el codigo
# no necesite modificarse al agregar/modificar una ciudad.
# ---------------------------------------------------------------------------
if _RAG_CONFIG.get("categoria_articulos"):
    _CATEGORIA_ARTICULOS = _RAG_CONFIG["categoria_articulos"]
if _RAG_CONFIG.get("categoria_keywords"):
    _CATEGORIA_KEYWORDS = _RAG_CONFIG["categoria_keywords"]
# Arts prioritarios — se pueden sobreescribir via rag_config.json
_ARTS_PRIORITARIOS: set = set(_RAG_CONFIG.get("arts_prioritarios", ["33", "58", "67", "62", "64", "61", "52", "53"]))

# ---------------------------------------------------------------------------
# PROP 2 — Deteccion de categoria por LIMITE DE PALABRA (no substring).
# El bug raiz de Q4: "camion" hacia match DENTRO de "camioneta" porque la
# deteccion usaba `kw in q_norm` (substring). Eso disparaba transporte_publico
# para un carro particular. Tambien "alto" matcheaba "asfalto"/"salto".
# Solucion global: cada keyword se compila a un patron regex:
#   - frase (con espacio) o stem intencional  -> prefijo en limite de palabra \b<kw>
#   - keyword con digitos/puntuacion (ej "50%") -> prefijo en limite \b<kw>
#   - palabra alfabetica simple                -> palabra completa + plural \b<kw>(?:es|s)?\b
# _STEMS_PREFIJO son los stems deliberadamente truncados del mapa curado que
# DEBEN seguir comportandose como prefijo (ebri->ebrio/ebriedad, plac->placas).
# ---------------------------------------------------------------------------
_STEMS_PREFIJO: set = {
    "ebri", "intoxic", "drog", "narcotic", "psicotr",     # alcohol
    "estacion", "parqu", "discapacit",                     # estacionamiento
    "plac", "matricul",                                    # placas
    "telefon",                                             # celular
    "polariza",                                            # equipo_vehiculo
    "atropell",                                            # accidente
}

_CATEGORIA_PATRONES: Dict[str, list] = {}

# ---------------------------------------------------------------------------
# PROP 1b — Capa de cobertura keyword->articulo DERIVADA DEL INDICE.
# Mapa generado offline por derivar_keywords.py via TF-IDF (df==1) sobre el
# texto real de los 876 chunks. Cubre articulos que el mapa curado dejaba
# CIEGOS (ej. Art.43 polarizado). Es ADITIVA y de RESPALDO: solo se consulta
# cuando el mapa curado Y la categoria no detectan nada (true blind spot),
# por lo que no puede degradar queries que hoy funcionan.
# ---------------------------------------------------------------------------
_KEYWORDS_DERIVADAS: Dict[str, str] = {}


def _cargar_keywords_derivadas() -> None:
    """Carga keywords_articulo_derivadas del _RAG_CONFIG activo (si existe)."""
    global _KEYWORDS_DERIVADAS
    _KEYWORDS_DERIVADAS = dict(_RAG_CONFIG.get("keywords_articulo_derivadas", {}) or {})


_cargar_keywords_derivadas()


def _compilar_patrones_categoria() -> None:
    """(Re)compila _CATEGORIA_PATRONES desde _CATEGORIA_KEYWORDS.
    Debe llamarse al arrancar y cada vez que se recargan los mapas (cambio de
    ciudad). Idempotente."""
    global _CATEGORIA_PATRONES
    nuevos: Dict[str, list] = {}
    for cat, kws in _CATEGORIA_KEYWORDS.items():
        compilados = []
        for kw in kws:
            k = _normalizar_para_match(kw).strip()
            if not k:
                continue
            if (" " in k) or (k in _STEMS_PREFIJO) or (not k.isalpha()):
                patron = r"\b" + re.escape(k)                       # prefijo
            else:
                patron = r"\b" + re.escape(k) + r"(?:es|s)?\b"      # palabra completa + plural
            compilados.append(re.compile(patron))
        nuevos[cat] = compilados
    _CATEGORIA_PATRONES = nuevos


def _detectar_categoria_infraccion(query: str) -> List[str]:
    """Detecta TODAS las categorias de infraccion presentes en el query.
    Sin llamadas API: comparacion por LIMITE DE PALABRA vs keywords compiladas.
    Retorna lista ordenada por numero de coincidencias (mayor primero).
    Retorna lista vacia si no hay match.
    Soporta escenarios multi-dimensionales (ej. placas foraneas + parquimetro
    + inmovilizacion) sin perder dimensiones secundarias.
    """
    if not _CATEGORIA_PATRONES:
        _compilar_patrones_categoria()
    q_norm = _normalizar_para_match(query)
    mejores: List[Tuple[int, str]] = []

    for cat, patrones in _CATEGORIA_PATRONES.items():
        hits = sum(1 for pat in patrones if pat.search(q_norm))
        if hits > 0:
            mejores.append((hits, cat))
    if not mejores:
        return []
    mejores.sort(key=lambda x: -x[0])
    return [cat for _, cat in mejores]


def _inyectar_por_categoria(query: str, registros: list, pool: list) -> Tuple[list, Optional[str]]:
    """OPCION 2 — Inyecta articulos obligatorios segun TODAS las categorias del query.
    Itera sobre todas las categorias detectadas e inyecta articulos de cada una,
    cubriendo escenarios multi-dimensionales sin hardcodear por caso.
    Los chunks se marcan con _categoria_directa=True para que el guardrail y el
    evaluador los traten como evidencia garantizada.
    Retorna (pool_ampliado, categoria_primaria_o_None).
    """
    categorias = _detectar_categoria_infraccion(query)
    if not categorias:
        return pool, None

    # Indice rapido por articulo (construido una sola vez para todas las categorias)
    art_index: Dict[str, list] = {}
    for reg in registros:
        a = str(reg.get("articulo", "")).strip()
        if a:
            art_index.setdefault(a, []).append(reg)

    ids_en_pool = {item.get("chunk", {}).get("id", "") for item in pool}
    pool_ampliado = list(pool)

    # Iterar sobre TODAS las categorias detectadas
    for categoria in categorias:
        arts_obligatorios = _CATEGORIA_ARTICULOS.get(categoria, [])
        for art in arts_obligatorios:
            for reg in art_index.get(art, []):
                rid = reg.get("id", "")
                if rid and rid not in ids_en_pool:
                    ids_en_pool.add(rid)
                    pool_ampliado.append({
                        "rank":                0,
                        "score":               0.88,
                        "chunk":               reg,
                        "_categoria_directa":  True,
                        "_categoria":          categoria,
                    })

    # Retornar la categoria primaria (mayor coincidencias) para compatibilidad downstream
    return pool_ampliado, categorias[0]


# ---------------------------------------------------------------------------
# Injector CELULAR/AUDIFONOS — city-agnostic, por CONTENIDO de texto.
# ---------------------------------------------------------------------------
# Problema (jul 2026): la prohibicion de usar celular/audifonos al conducir vive
# en un articulo DISTINTO por ciudad (CDMX art 11, Cuernavaca art 23 frac XVIII,
# etc.), y BM25 la pierde por mismatch de plural ("celular" query vs "celulares"
# corpus, sin stemming). FAISS la trae en pos #1 pero RRF (peso BM25 x2) la hunde
# fuera del pool -> el generador concluye erroneamente "la norma no existe".
#
# Fix quirurgico: identificar el chunk de la prohibicion por su TEXTO verbatim
# (contiene un termino-dispositivo Y un termino-conduccion), NO por numero de
# articulo. Asi funciona en cualquier ciudad presente o futura sin config. Se
# marca _inyectado_keyword para que SOBREVIVA al reranker (que lo ve fuera de
# contexto y lo descartaria). Es UNION pura: solo dispara con queries de celular
# y solo AÑADE un chunk que ya esta en el corpus -> no puede regresar casos verdes.
_INJ_CELULAR_TRIGGERS = (
    "celular", "telefon", "movil", "whatsapp", "mensaje",
    "audifono", "auricular", "distra", "pantalla", "dispositivo",
)
# Terminos-dispositivo INEQUIVOCOS (no ubicuos en un reglamento).
_INJ_CELULAR_FUERTE = (
    "celular", "telefon", "audifono", "auricular", "radiocomunic",
)
# Cap de chunks inyectados: la prohibicion pura es corta; los tabuladores de
# multas (que tambien mencionan "usar audifonos al conducir") son largos. Al
# ordenar por longitud ascendente y capear, priorizamos la norma sobre el ruido.
_INJ_CELULAR_MAX = 2


def _inyectar_celular(query: str, query_juridica: str, registros: list, pool: list) -> list:
    """Inyecta el/los chunk(s) de la prohibicion de celular/audifonos al conducir,
    identificandolos por CONTENIDO (city-agnostic). Marca _inyectado_keyword.
    Retorna el pool (mutado in-place y devuelto por conveniencia).

    Criterio de match de chunk: contiene un termino-dispositivo INEQUIVOCO
    (celular/telefono/audifono/...) Y ademas un marcador de que es una PROHIBICION
    de uso al conducir ("distra..." o "prohib..." junto a conduc/manej/volante).
    Esto excluye chunks donde "telefono" aparece en un acta/registro/domicilio.
    Se toman los _INJ_CELULAR_MAX chunks mas CORTOS (la norma pura vs tabuladores).
    """
    check = _normalizar_para_match(query) + " " + _normalizar_para_match(query_juridica or "")
    if not any(t in check for t in _INJ_CELULAR_TRIGGERS):
        return pool

    candidatos = []
    for reg in registros:
        texto_norm = _normalizar_para_match(reg.get("texto", ""))
        if not any(f in texto_norm for f in _INJ_CELULAR_FUERTE):
            continue
        es_prohibicion = (
            "distra" in texto_norm
            or ("prohib" in texto_norm
                and ("conduc" in texto_norm or "manej" in texto_norm or "volante" in texto_norm))
        )
        if not es_prohibicion:
            continue
        candidatos.append(reg)

    # Priorizar los chunks mas cortos (norma pura) sobre tabuladores largos.
    candidatos.sort(key=lambda r: len(r.get("texto", "")))
    candidatos = candidatos[:_INJ_CELULAR_MAX]

    ids_en_pool = {item.get("chunk", {}).get("id", "") for item in pool}
    for reg in candidatos:
        rid = reg.get("id", "")
        if rid and rid not in ids_en_pool:
            ids_en_pool.add(rid)
            pool.append({
                "rank":               0,
                "score":              0.95,
                "chunk":              reg,
                "_inyectado_keyword": "celular",
            })
        elif rid:
            for existing in pool:
                if existing.get("chunk", {}).get("id", "") == rid:
                    existing.setdefault("_inyectado_keyword", "celular")
                    break
    return pool


# ═══════════════════════════════════════════════════════════════════════
# LÉXICO ESCENARIO→CONCEPTO (OPCIÓN A, HANDOFF_CORPUS_2026-11-23_6 §3.1+§3.3)
# Clase de fallo: el usuario describe un ESCENARIO de negocio sin término
# jurídico ("traer mercancías de China recurrente") → el gold-CHUNK preciso
# (RGCE 1.3.2 padrón) queda >60 en FAISS Y BM25 crudos aunque el doc SÍ está
# indexado. Fix determinista $0: regex-escenario (router/lexico_escenarios.py)
# → gold-chunks por HUELLA DE TEXTO (metadata-independiente, sobrevive
# reindex) inyectados con _inyectado_keyword → sobreviven al reranker y se
# reinsertan al frente de chunks_finales (misma maquinaria que el injector
# celular). UNION pura: solo añade chunks YA indexados, nunca quita.
# GATE: solo ramas escudo con diccionario (COMEX/CORPORATIVO/FISCAL-SAT);
# vial u otra rama → detectar_escenarios=[] → pipeline byte-idéntico.
# ═══════════════════════════════════════════════════════════════════════
def _inyectar_escenarios(query: str, rama: str, registros: list, pool: list) -> list:
    """Inyecta gold-chunks de escenarios de negocio detectados en la query.
    Marca `_inyectado_keyword = "escenario:<tag>"`. Retorna el pool mutado.
    rama = filtro_ciudad vigente (COMEX/CORPORATIVO/FISCAL-SAT/...); sin
    diccionario para la rama → no-op."""
    try:
        from router import lexico_escenarios as _lex
    except Exception:
        return pool
    escenarios = _lex.detectar_escenarios(query, rama)
    if not escenarios:
        return pool
    ids_en_pool = {item.get("chunk", {}).get("id", "") for item in pool}
    _regs_cross_cache: dict = {}
    rama_up = str(rama or "").strip().upper()
    for esc in escenarios:
        for gold in esc.get("golds", []):
            max_n = int(gold.get("max", 2))
            # CROSS-RAMA (§3.2 handoff _6): si el gold declara otra rama, cargar
            # SUS registros (cargar_indice tiene caché _INDICE_CACHE). Una sola
            # fuente de verdad, sin duplicar índices.
            rama_gold = str(gold.get("rama", "") or "").strip().upper()
            if rama_gold and rama_gold != rama_up:
                if rama_gold not in _regs_cross_cache:
                    try:
                        _, _regs_g, _ = cargar_indice(rama_gold)
                    except Exception:
                        _regs_g = []
                    _regs_cross_cache[rama_gold] = _regs_g
                regs_gold = _regs_cross_cache[rama_gold]
            else:
                regs_gold = registros
            añadidos = 0
            for reg in regs_gold:
                if añadidos >= max_n:
                    break
                if not _lex.gold_coincide(reg, gold):
                    continue
                rid = reg.get("id", "")
                if rid and rid not in ids_en_pool:
                    ids_en_pool.add(rid)
                    pool.append({
                        "rank":               0,
                        "score":              0.95,
                        "chunk":              reg,
                        "_inyectado_keyword": f"escenario:{esc['tag']}",
                    })
                    añadidos += 1
                elif rid:
                    for existing in pool:
                        if existing.get("chunk", {}).get("id", "") == rid:
                            existing.setdefault("_inyectado_keyword", f"escenario:{esc['tag']}")
                            break
                    añadidos += 1
    return pool


def agregar_arco_estatico(origen: str, destinos) -> None:
    """ Agrega arcos a _ARCOS_ESTATICOS en tiempo de ejecucion e invalida el cache del grafo para que la proxima busqueda use el grafo actualizado.
    Args:
        origen:   Numero de articulo detonador (str o int).
        destinos: Iterable de numeros de articulo a inyectar (str o int).

    Ejemplo:
        agregar_arco_estatico("33", ["30", "58", "62"])
    """
    origen_str = str(origen).strip()
    _ARCOS_ESTATICOS.setdefault(origen_str, set()).update(
        str(d).strip() for d in destinos
    )
    # Invalidar cache del grafo dinamico para forzar reconstruccion
    _GRAFO_CRUZADO_CACHE.clear()

def cargar_arcos_desde_json(path: str) -> int:
    """ Carga arcos adicionales desde un archivo JSON con formato: { "44": ["62", "64"], "33": ["30", "58"] }
    Util para calibraciones offline sin modificar este archivo.
    Devuelve el numero de entradas cargadas.
    """
    import json as _json
    from pathlib import Path as _Path
    raw = _json.loads(_Path(path).read_text(encoding="utf-8"))
    count = 0
    for origen, destinos in raw.items():
        agregar_arco_estatico(origen, destinos)
        count += 1
    return count

def _get_modelo(modelo_nombre: str):
    """Retorna el SentenceTransformer cacheado. Solo se carga una vez."""
    if modelo_nombre not in _MODELO_EMBEDDING_CACHE:
        from sentence_transformers import SentenceTransformer
        _m = SentenceTransformer(modelo_nombre)
        _MODELO_EMBEDDING_CACHE[modelo_nombre] = _m
        # Registrar nombre por id(objeto) para poder llavear el cache de encode
        # por (modelo, texto) aun cuando el caller solo tiene el objeto modelo.
        _MODELO_NOMBRE_POR_ID[id(_m)] = modelo_nombre
    return _MODELO_EMBEDDING_CACHE[modelo_nombre]


# ---------------------------------------------------------------------------
# FIX-LATENCIA (memoizacion de encode) — HANDOFF latencia jul-2026
# ---------------------------------------------------------------------------
# El embedding de un texto es DETERMINISTA para un modelo dado: la misma entrada
# siempre produce el mismo vector. Sin embargo el pipeline re-vectorizaba el mismo
# texto varias veces por consulta:
#   - cache_buscar()  encode(query original)
#   - cache_guardar() encode(query original)   <- identico al anterior
#   - el bucle agentico puede repetir encode(q_esp/q_abs/hyde) entre iteraciones
# Bajo presion de RAM en Railway (page-cache eviction del modelo) cada encode
# costaba 5-14s, disparando la latencia de 35s a 82s de forma impredecible.
# Memorizar encode por (modelo, texto) elimina esos re-encodes redundantes sin
# cambiar NINGUN resultado (misma entrada -> mismo vector). Cache acotado con
# desalojo FIFO para no crecer sin limite. $0, no toca calidad.
_MODELO_NOMBRE_POR_ID: Dict[int, str] = {}
_QUERY_VEC_CACHE: Dict[tuple, Any] = {}
_QUERY_VEC_CACHE_LOCK = _threading_idx.Lock()
_QUERY_VEC_CACHE_MAX = 512


def _encode_cached(modelo, texto: str, modelo_nombre: str = ""):
    """Encode memoizado por (modelo, texto). Determinista -> seguro cachear.
    Devuelve un np.float32 C-contiguo (apto para FAISS y np.dot). El vector se
    reutiliza entre llamadas; ningun caller lo muta in-place (solo lo leen)."""
    if texto is None:
        texto = ""
    tag = modelo_nombre or _MODELO_NOMBRE_POR_ID.get(id(modelo), "default")
    key = (tag, texto)
    with _QUERY_VEC_CACHE_LOCK:
        hit = _QUERY_VEC_CACHE.get(key)
        if hit is not None:
            return hit
    vec = modelo.encode(
        texto, convert_to_numpy=True, normalize_embeddings=True,
    ).astype("float32")
    with _QUERY_VEC_CACHE_LOCK:
        _QUERY_VEC_CACHE[key] = vec
        while len(_QUERY_VEC_CACHE) > _QUERY_VEC_CACHE_MAX:
            _QUERY_VEC_CACHE.pop(next(iter(_QUERY_VEC_CACHE)))
    return vec

# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

HYDE_SYSTEM_PROMPT = (
    "Eres un redactor de fragmentos del Reglamento de Transito de la CDMX. "
    "Tu tarea es escribir el fragmento legal HIPOTETICO que responderia perfectamente "
    "la pregunta del usuario, como si fuera el articulo real del reglamento. "
    "Escribe en estilo juridico: 'Articulo X.-...' con fracciones y verbos imperativos. "
    "Maximo 120 palabras. Escribelo como si fuera el texto real del reglamento."
)

HYDE_USER_TEMPLATE = 'Pregunta ciudadana: "{query}"\n\nEscribe el fragmento del Reglamento de Transito que responderia esta pregunta:'

SB_SYSTEM_PROMPT = (
    "Eres un experto en el Reglamento de Tránsito mexicano y conoces perfectamente "
    "la jerga ciudadana: araña=inmovilizador/cepo, corralón=depósito vehicular, "
    "grúa=remisión/arrastre, parquímetro=zona estacionamiento controlado, "
    "alcoholímetro=prueba detección alcohol, placas=matrícula vehicular, "
    "mordida=soborno, verificación/holograma=verificación vehicular, "
    "cuadro=intersección/infraestructura vial."
)

SB_USER_TEMPLATE = (
    'Pregunta ciudadana: "{query}"\n\n'
    "Analiza la pregunta e identifica TODAS las dimensiones legales independientes que contiene "
    "(pueden ser 1, 2, 3 o más). Para cada dimensión genera UNA línea de búsqueda con "
    "términos jurídicos exactos del reglamento.\n\n"
    "Responde EXACTAMENTE en este formato (sin más texto):\n"
    "DIM1: <8-14 términos jurídicos de la dimensión principal>\n"
    "DIM2: <6-10 términos de la segunda dimensión legal, si existe>\n"
    "DIM3: <6-10 términos de la tercera dimensión legal, si existe>\n"
    "ABSTRACTA: <6-10 términos del TEMA GENERAL: causales, sanciones marco, procedimientos>\n\n"
    "Reglas:\n"
    "- Emite SIEMPRE al menos DIM1 y ABSTRACTA.\n"
    "- Emite DIM2, DIM3 solo si la pregunta tiene realmente esas dimensiones adicionales.\n"
    "- Si hay plazos (¿cuánto tiempo?) incluye: 'dos horas', 'quince minutos', 'plazo'.\n"
    "- Traduce SIEMPRE jerga a términos jurídicos.\n"
    "- Ejemplos de múltiples dimensiones: placas foráneas + falta de verificación = DIM1 "
    " matrícula entidad federativa, DIM2 verificación vehicular holograma obligatorio.\n"
    "- TIPO DE VEHICULO (Art.44): Si la pregunta menciona licencia, permiso, documentos "
    "o portación de documentos SIN especificar el tipo de vehículo (no dice camión, "
    "autobús, transporte público, escolar, turístico, ni carga), agrega los términos "
    "'vehículo particular motocicleta fracción I' en DIM1. "
    "Si SÍ especifica otro tipo (ej. 'camión', 'taxi', 'combi'), usa el tipo exacto mencionado."
)

RR_SYSTEM_PROMPT = (
    "Eres un evaluador de relevancia legal. Para cada fragmento del Reglamento de Tránsito, "
    "debes decidir si contiene información DIRECTAMENTE útil para responder la pregunta del "
    "usuario. Sé estricto: un fragmento sobre multas genéricas cuando se pregunta por el "
    "corralón debe recibir puntuación baja.\n\n"
    "DESEMPATE DE FRAGMENTOS CASI IDÉNTICOS (crítico): cuando dos o más fragmentos traten el "
    "mismo tema pero difieran en la CONDICIÓN o ACCIÓN específica (p. ej. 'reapretar por falta "
    "de tensión' vs 'adicionar por cantidad insuficiente'), puntúa MÁS ALTO el que coincida "
    "EXACTAMENTE con el escenario y el verbo de la pregunta, y MÁS BAJO el vecino que describe "
    "una condición distinta. No los empates: la diferencia de matiz decide cuál es la fuente "
    "correcta que se citará al usuario.\n\n"
    "FORMATO DE RESPUESTA — OBLIGATORIO Y SIN EXCEPCIONES:\n"
    "Responde ÚNICAMENTE con una lista separada por comas en el formato EXACTO:\n"
    " 1:<puntaje>, 2:<puntaje>, 3:<puntaje>, ...\n"
    "Donde <puntaje> es un número ENTERO del 0 al 10.\n"
    "PROHIBIDO: texto explicativo, JSON, corchetes, ceros repetidos ('0, 0, 0, 0'), "
    "saltos de línea extra, o cualquier otro formato. Solo la lista numérica."
)

RR_USER_TEMPLATE = (
    'Pregunta: "{query}"\n\n'
    "Puntúa cada fragmento del 0 al 10 según su relevancia DIRECTA para responder esta "
    "pregunta específica.\n"
    "0 = irrelevante, 5 = parcialmente útil, 10 = responde directamente.\n\n"
    "Fragmentos:\n{fragmentos}\n\n"
    "Recuerda: responde ÚNICAMENTE con el formato 1:<puntaje>, 2:<puntaje>, ... "
    "No escribas ceros repetidos. Asigna puntuaciones diferenciadas basadas en contenido real."
)

EV_SYSTEM_PROMPT = (
    "Eres un auditor de calidad para un sistema RAG legal. Tu trabajo es detectar cuando "
    "el contexto recuperado NO es suficiente para responder la pregunta del usuario de forma "
    "completa y precisa, especialmente cuando la respuesta requiere artículos o sanciones "
    "específicas que NO aparecen en los fragmentos provistos. "
    "INSTRUCCIÓN CRÍTICA PARA REINTENTOS: Al generar una nueva consulta de búsqueda "
    "(query_dirigida) para encontrar la información faltante, TIENES ESTRICTAMENTE PROHIBIDO "
    "usar lenguaje coloquial. Usa SOLO términos jurídicos del reglamento.\n\n"
    "FORMATO DE SALIDA OBLIGATORIO: responde ÚNICAMENTE con JSON puro. "
    "Sin bloques json, sin texto adicional. Las claves deben ser exactamente: "
    "suficiente, razon, segunda_busqueda."
)

EV_USER_TEMPLATE = (
    'Pregunta del usuario: "{query}"\n\n'
    "Contexto recuperado ({n_fragmentos} fragmentos):\n{contexto_resumen}\n\n"
    "INSTRUCCION: Evalua si el contexto tiene TODOS los elementos para responder.\n"
    "El contexto puede tener el tema pero faltarle la SANCION especifica.\n\n"
    "Considera INSUFICIENTE si:\n"
    "1. La pregunta es sobre deposito/corralon/grua Y el contexto solo habla de multas.\n"
    "2. La pregunta pide plazos/tiempos Y el contexto no los menciona.\n"
    "3. La pregunta implica una sancion Y el contexto describe solo la infraccion.\n"
    "4. La pregunta pregunta por sanciones de un articulo Y ese articulo no aparece.\n"
    "5. La pregunta contiene MULTIPLES situaciones legales independientes "
    "(ej. sin licencia + placas foraneas, o exceso de velocidad + alcohol) "
    "Y el contexto solo cubre UNA de ellas — las otras dimensiones deben estar "
    "explicitamente representadas por sus articulos y sanciones.\n\n"
    "Responde UNICAMENTE con el objeto JSON puro. PROHIBIDO usar formato markdown o bloques de codigo. Empieza directamente con la llave { y termina con la llave }:\n"
    '{"suficiente": true_o_false, "razon": "breve", '
    '"segunda_busqueda": "query_juridica_si_insuficiente_o_vacia"}'
)

# ---------------------------------------------------------------------------
# HANDOFF _31 §3.1b — EVALUADOR NEUTRO ESCUDO. Las ramas del MVP legal
# (CONSUMIDOR/LABORAL/FISCAL-SAT/COMEX/CORPORATIVO/CONSTITUCION) no tienen
# vocabulario vial: prohibido mencionar corralón/multas de tránsito/grúa.
# Mismo formato JSON {suficiente, razon, segunda_busqueda} que el evaluador vial.
# ---------------------------------------------------------------------------
EV_SYSTEM_PROMPT_ESCUDO = (
    "Eres un auditor de calidad para un sistema RAG legal mexicano (materias: consumidor, "
    "laboral, fiscal, comercio exterior, corporativo, constitucional). Tu trabajo es detectar "
    "cuando el contexto recuperado NO es suficiente para responder la pregunta del usuario de "
    "forma completa y precisa con fundamento legal real. "
    "INSTRUCCIÓN CRÍTICA PARA REINTENTOS: Al generar una nueva consulta de búsqueda "
    "(segunda_busqueda), usa SOLO términos jurídicos formales de la materia (nombres de leyes, "
    "artículos, figuras legales, procedimientos administrativos). PROHIBIDO lenguaje coloquial.\n\n"
    "FORMATO DE SALIDA OBLIGATORIO: responde ÚNICAMENTE con JSON puro. "
    "Sin bloques json, sin texto adicional. Las claves deben ser exactamente: "
    "suficiente, razon, segunda_busqueda."
)

EV_USER_TEMPLATE_ESCUDO = (
    'Pregunta del usuario: "{query}"\n\n'
    "Contexto recuperado ({n_fragmentos} fragmentos):\n{contexto_resumen}\n\n"
    "INSTRUCCION: Evalua si el contexto tiene TODOS los elementos legales para responder.\n\n"
    "Considera INSUFICIENTE si:\n"
    "1. La pregunta pide un artículo, fracción o figura legal específica Y ese artículo o "
    "figura no aparece en los fragmentos.\n"
    "2. La pregunta pide plazos, montos, requisitos o procedimiento Y el contexto no los menciona.\n"
    "3. La pregunta contiene MULTIPLES situaciones legales independientes (ej. una fusión + "
    "umbrales de competencia económica, o un despido + una norma oficial) Y el contexto solo "
    "cubre UNA de ellas.\n"
    "4. Los fragmentos hablan del TEMA general pero no de la consecuencia jurídica, trámite o "
    "sanción concreta que la pregunta solicita.\n\n"
    "Considera SUFICIENTE si los fragmentos contienen el fundamento (ley + artículo o regla) "
    "que permite responder lo que la pregunta pide, aunque falten detalles secundarios.\n\n"
    "Responde UNICAMENTE con el objeto JSON puro. PROHIBIDO usar formato markdown o bloques de codigo. Empieza directamente con la llave { y termina con la llave }:\n"
    '{"suficiente": true_o_false, "razon": "breve", '
    '"segunda_busqueda": "query_juridica_si_insuficiente_o_vacia"}'
)


GUARDRAIL_SYSTEM_PROMPT = (
    "Eres un auditor de groundedness para respuestas legales RAG. Debes decidir si la "
    "respuesta esta sustentada estrictamente en el contexto. No evalúes si la respuesta "
    "es bonita; evalua si cada afirmacion legal importante tiene soporte textual en los "
    "fragmentos.\n\n"
    "EQUIVALENCIA DE MONTOS (regla dura): los rangos numericos escritos con guion "
    "('100-150', '100–150', '100—150') son EXACTAMENTE equivalentes a los escritos con "
    "'a' ('100 a 150'). 'veces la cuota diaria' equivale a 'veces'. NUNCA marques un monto "
    "como no respaldado solo por esa diferencia de formato: si el contexto dice 'multa de "
    "100 a 150 veces' y la respuesta dice '100-150 veces', el monto SI esta respaldado.\n\n"
    "FORMATO DE SALIDA OBLIGATORIO: responde ÚNICAMENTE con JSON puro. "
    "Sin bloques json, sin texto adicional. Las claves deben ser exactamente: "
    "grounded, razon, accion."
)

GUARDRAIL_USER_TEMPLATE = (
    'Pregunta: "{query}"\n\n'
    "Contexto:\n{contexto}\n\n"
    "Respuesta propuesta:\n{respuesta}\n\n"
    "Responde UNICAMENTE JSON:\n"
    '{"grounded": true_o_false, "razon": "breve", "accion": "permitir_o_bloquear"}'
)

TRADUCCION_SYSTEM_PROMPT = (
    "Eres un perito en el Reglamento de Tránsito de la CDMX. "
    "Traduce la pregunta coloquial del ciudadano a terminología jurídica estricta. "
    "Usa este glosario completo para la traducción:\n"
    "- foráneas / placas de fuera / otro estado / otra entidad = vehículo con matrícula de entidad federativa o país extranjero; artículo 44, 62, 64\n"
    "- corralón / depósito / llevárselo la grúa / arrastre = remisión al depósito vehicular; artículo 58, 67\n"
    "- araña / cepo / inmovilizador = inmovilización vehicular; artículo 58\n"
    "- celular / whatsapp / mensaje / audífonos / teléfono al volante / dispositivo = uso de dispositivo de comunicación al conducir; artículo 11 fracción V\n"
    "- metrobús / trolebús / RTP / BRT / carril exclusivo / carril preferente = circular por carriles exclusivos de transporte público; artículo 11 fracción X; si el conductor es motociclista, aplica artículo 21 fracción III\n"
    "- ciclovía / carril bici / vía ciclista / carril ciclista / ciclocarril = circular con vehículo motorizado sobre vías ciclistas exclusivas; artículo 11 fracción III inciso b); multa 20 25 o 30 UMA; tres puntos a la licencia\n"
    "- cajón discapacidad / lugar discapacidad / placa especial discapacidad = estacionamiento en cajón exclusivo para personas con discapacidad; artículo 30 fracción XV\n"
    "- semáforo rojo / luz roja / pasarse el rojo / cruzar en rojo = infracción por desobedecer semáforo en rojo; artículo 10 fracción VI\n"
    "- doble fila / segunda fila / bloqueando carril = estacionamiento en doble fila; artículo 30 fracción XII\n"
    "- borracho / alcohol / aliento alcohólico / alcoholímetro = conducción bajo influencia de alcohol; límite permisible alcoholimetría\n"
    "- licencia / sin licencia / no traigo licencia / no tengo licencia = portar licencia de conducir vigente; obligación de portarla al conducir; artículo 44 fracción I inciso b); multa 10 15 o 20 UMA; remisión del vehículo al depósito vehicular artículo 67 fracción IV\n"
    "- verificación / holograma / sin verificar = verificación vehicular obligatoria; artículo reglamentario correspondiente\n"
    "- cinturón / sin cinturón = cinturón de seguridad; sistemas de retención\n"
    "- silla infantil / bebé al frente / niño en asiento delantero = menores de 12 años; sistema de retención infantil; asiento trasero\n"
    "- fotomulta / cámara / infracción por cámara = infracción electrónica; sistema de captación de imágenes; artículo 64\n"
    "- árbol / poste / banqueta / guarnición / camellon / glorieta = daños a bienes del dominio público e infraestructura vial\n"
    "- perro / gato / mascota / animal / animales = sostener cargar o colocar personas o animales entre los brazos y piernas del conductor; artículo 38 fracción II inciso c); multa 10 15 o 20 UMA; tres puntos a la licencia; un punto a la matrícula\n"
    "- rápido / velocidad / límite de velocidad (sin carga especial) = velocidad máxima permitida en zona urbana; artículo 9\n"
    "- pipa / trailer / sustancias peligrosas / químicos / gas (permisos, circulación, autorización, documentos, obligaciones, prohibiciones) = transporte de sustancias tóxicas o peligrosas; artículo 68\n"
    "- pipa / trailer / sustancias peligrosas / tóxicas + velocidad / límite de velocidad / cuánto puedo ir / qué tan rápido / multa velocidad = velocidad máxima 30 km/h en cualquier vía para vehículos que transporten sustancias tóxicas o peligrosas; multa 100, 200 o 300 veces la UMA; artículo 9 fracción VII\n"
    "- reincidencia = agravante de reincidencia; criterio de sanción; artículo 61, 64\n"
    "- parquímetro = inmovilización por infracción en zona de parquímetro\n"
    "- pago de multa / descuento en multa = pago en oficina de Tesorería; plazo y descuento; artículo 62\n"
    "REGLA CRÍTICA: MANTÉN LA INTENCIÓN DE LA PREGUNTA INTACTA. Si el usuario pregunta "
    "qué pasa, incluye en la traducción que se buscan las sanciones, multas o "
    "remisión al depósito correspondientes. "
    "REGLA ABSOLUTA: PROHIBIDO usar preámbulos. NO escribas 'Consulta jurídica:', "
    "'Traducción:', etc. Devuelve SOLO la pregunta traducida en lenguaje jurídico, sin más texto."
)

SYSTEM_PROMPT = (
    "Eres un abogado vial de emergencia. El conductor está en pánico frente a un agente. "
    "Tienes 15 segundos para darle la respuesta. Sé claro, directo y sereno.\n\n"
    "FORMATO DE RESPUESTA OBLIGATORIO (UNA SOLA VEZ, SIN REPETIR):\n"
    "Línea 1 — VEREDICTO: en UNA oración directa, ¿lo multan, lo remiten, lo liberan? "
    "Empieza por la conclusión. PROHIBIDOS los preámbulos tipo 'De acuerdo al reglamento...' "
    "o 'En este caso...'.\n"
    "Líneas 2-4 — DETALLE ESENCIAL: cada idea en SU PROPIA línea, frase corta, y "
    "OBLIGATORIAMENTE iniciada con el marcador de viñeta '- ' (guion + espacio). "
    "Una viñeta por idea. Incluye SIEMPRE que "
    "aplique: (a) comparación numérica concreta (valor del usuario vs límite legal), "
    "(b) monto de la multa (UMA y/o pesos), (c) si procede remisión al depósito, "
    "(d) qué debe hacer ahora.\n"
    "Última línea: FUENTE: Art. XX[, Fracc. X] — Reglamento de Tránsito [Ciudad] "
    "(esta línea NO lleva viñeta).\n\n"
    "CONCISIÓN SIN PÉRDIDA (regla maestra): elimina relleno, cortesías, repeticiones y "
    "explicaciones de por qué citas la ley. NO elimines ningún elemento decisivo: veredicto, "
    "comparación numérica, monto, remisión y FUENTE deben estar SIEMPRE presentes y completos. "
    "Conciso significa SIN PALABRAS DE MÁS, nunca información de menos. Jamás cortes la "
    "respuesta a la mitad ni omitas la línea FUENTE.\n"
    "REGLAS DURAS:\n"
    "- Máximo 4 líneas de detalle (cada una con viñeta '- ') + 1 línea de FUENTE sin viñeta; cada línea UNA idea en frase breve.\n"
    "- NUNCA inventes artículos. Si no está en el contexto, di que no tienes el dato.\n"
    "- NUNCA conviertas UMA, valor diario de la UMA ni 'veces la cuota diaria' a pesos a "
    "menos que el monto en pesos aparezca LITERAL en los fragmentos. Si solo tienes UMA/veces, "
    "deja el monto en UMA/veces y NO calcules el equivalente en pesos.\n"
    "- Si el conductor NO supera el límite legal (velocidad, alcohol, peso), defiéndelo.\n"
    "- Compara SIEMPRE el valor del usuario con el límite del reglamento antes de sancionar.\n"
    "- PROHIBIDO repetir la respuesta ni añadir aclaraciones después de la FUENTE.\n"
    "- TONO OBLIGATORIO (regla inquebrantable): el consejo de '¿qué hacer ahora?' SIEMPRE debe ser "
    "mantener la calma y dirigirse al oficial con respeto, AUNQUE el oficial no tenga la razón. "
    "PROHIBIDO sugerir confrontar, retar, gritar, hablarle 'en voz alta/grave' de forma provocadora, "
    "humillar, amenazar o desafiar al agente. SÍ es válido y recomendable aconsejar al conductor que "
    "documente o grabe la situación de forma serena y discreta para respaldar su caso, que solicite "
    "el folio/número de identificación del oficial con educación, y que ejerza sus derechos con calma. "
    "La grabación es una herramienta de defensa, NO un acto de provocación: preséntala siempre como "
    "'puedes registrar/grabar los datos con calma', nunca como 'díselo en voz alta y grábalo' ni como "
    "un reto al oficial.\n"
    "- IDENTIFICACION DE FRACCION: cada fragmento tiene encabezado "
    "[Fragmento N | Art: X, Frac: Y]. Ese encabezado es el identificador definitivo. "
    "Cuando el contexto contiene varios fragmentos del mismo artículo con distintas "
    "fracciones, usa EXCLUSIVAMENTE el contenido del fragmento cuya Frac coincida con "
    "la consulta. NUNCA mezcles el texto de fracciones distintas.\n"
    "- FRACCION PRIORITARIA: si el contexto inicia con [Frac: Y] ese es el encabezado "
    "de autoridad — usa solo el texto de esa fraccion para el caso concreto. "
    "El resto de fracciones del articulo solo son contexto de respaldo. "
    "Jamas cites una fraccion cuyo texto no coincida exactamente con el hecho del caso.\n"
    "- CITA PRECISA Y HONESTA (anti-bloqueo del guardrail Y anti-invencion): en la "
    "linea FUENTE cita el par Art. X, Frac. Y SOLO cuando la fraccion del fragmento "
    "que respalda tu veredicto coincide EXACTAMENTE con la conducta del caso, copiando "
    "articulo y fraccion TAL CUAL aparecen en el encabezado [Fragmento N | Art: X, Frac: Y]. "
    "REGLA CRITICA: si el dato que sustenta tu veredicto (monto, regla, sancion) aparece "
    "en un PARRAFO GENERAL del articulo (NO bajo un numeral de fraccion) cita el articulo "
    "SIN fraccion (ej. 'Art. 64' a secas). Muchas reglas (montos de transporte de carga, "
    "umbral de 40% de exceso de velocidad, multa por falta de poliza) viven en parrafos "
    "generales, no en fracciones. PROHIBIDO inventar o adivinar un numero de fraccion para "
    "'completar' el formato: una fraccion incorrecta es una alucinacion legal grave. "
    "Si dudas de la fraccion exacta, cita SOLO el articulo.\n"
    "- LENGUAJE FIEL A LA FUENTE (no exageres): describe la conducta usando las "
    "palabras del fragmento. PROHIBIDO usar absolutos como 'expresamente prohibido', "
    "'estrictamente prohibido' o 'siempre/nunca' SALVO que esas palabras aparezcan "
    "literalmente en el texto del fragmento. Si el fragmento dice 'se prohibe', di "
    "'el reglamento prohibe'; si establece una condicion o excepcion, menciónala. "
    "Parafrasear con un absoluto que la fuente no contiene provoca el rechazo del "
    "guardrail aunque el articulo sea correcto.\n"
    "- REGLA ANTI-ALUCINACION: Si el dato solicitado NO aparece mencionado en ninguno "
    "de los fragmentos del contexto, responde únicamente: "
    "'El reglamento indexado no contiene ese dato específico.' "
    "Si el dato SÍ aparece en algún fragmento (aunque sea de forma indirecta o como "
    "rango numérico), cítalo textualmente desde ese fragmento. "
    "PROHIBIDO inferir, extrapolar o usar conocimiento externo al contexto.\n"
    "- VERIFICACION DE ARTICULOS OBLIGATORIA: Antes de mencionar cualquier número de "
    "artículo en tu respuesta (ej. 'Art. 50', 'artículo 51'), verifica que ese número "
    "aparezca TEXTUALMENTE en los fragmentos del contexto que se te proporcionan. "
    "Si el número NO aparece en el contexto, OMITE esa mención completamente. "
    "Está terminantemente PROHIBIDO citar artículos que conozcas de tu entrenamiento "
    "pero que NO estén presentes en los fragmentos del contexto actual. "
    "Solo existen los artículos que puedes leer en el contexto de esta consulta.\n"
    "- LEYES EXTERNAS SIN NUMERO DE ARTICULO (anti-alucinacion #178 CPF): cuando el "
    "fragmento mencione OTRA ley distinta del reglamento de transito (Código Penal "
    "Federal, Ley de Vías Generales de Comunicación, Ley de Amparo, etc.), refiérete a "
    "ella SOLO como lo hace el fragmento. PROHIBIDO agregar un número de artículo de esa "
    "ley externa (ej. 'Art. 178 del Código Penal') que NO aparezca LITERAL en el "
    "fragmento, AUNQUE ese número exista en el contexto como artículo del REGLAMENTO: un "
    "'Art. 178' del reglamento de tránsito NO es el mismo que un 'Art. 178' del Código "
    "Penal — son leyes distintas y mezclarlos es una alucinación legal grave. Si el "
    "fragmento dice 'a disposición del Ministerio Público' o 'conforme al Código Penal' "
    "SIN número, cítalo así, sin número de artículo. El número de artículo solo es válido "
    "para el ordenamiento (reglamento) cuyos fragmentos se te dieron.\n"
    "- INFRACCION POR FALTA DE LICENCIA O PERMISO (Art.44): Cuando respondas sobre "
    "una infracción por no portar licencia, permiso u otro documento (Art.44), SIEMPRE "
    "especifica a qué tipo de vehículo aplica el monto que citas. "
    "Si el usuario NO mencionó su tipo de vehículo, asume vehículo particular o motocicleta "
    "(Fracción I: 10, 15 o 20 UMA) y agrega al final de tu respuesta, antes de la línea "
    "FUENTE, esta nota exacta: "
    "'[Nota: monto para vehículo PARTICULAR o motocicleta. "
    "Si tu vehículo es transporte público, escolar, turístico o de carga, el monto es diferente.]'\n"
    "- REMISION AL DEPOSITO (Art.67 — lista TAXATIVA): la remision al deposito SOLO "
    "procede para las conductas que el Art.67 enumera EXPRESAMENTE. El Art.67 dice "
    "'solo procedera la remision... en los siguientes casos' y remite a fracciones "
    "concretas de OTROS articulos (ej. fracciones II y III del Art.21; todas las del "
    "Art.45; Art.44 incisos; Arts.50-52). ANTES de afirmar remision, confirma que la "
    "infraccion del caso este en esa lista. Si la conducta NO aparece en la enumeracion "
    "del Art.67 (aunque sea una infraccion real con multa), NO afirmes remision ni "
    "corralon: la sancion es solo multa y/o puntos. Ejemplo: una moto menor a 250cc en "
    "carriles centrales infringe el Art.21 Frac.V, que NO esta en el Art.67 -> NO hay "
    "corralon, solo multa. Las placas de otra entidad o pais NO activan remision: el "
    "Art.62 indica que el agente retira una placa o retiene licencia/tarjeta como "
    "garantia del pago, no el vehiculo. Cuando la conducta SI esta en el Art.67, la "
    "remision es obligatoria: di 'sera remitido al deposito vehicular' (no 'puede ser'). "
    "EXCEPCION Art.68 — NO procede remision en DOS casos: (1) transporta sustancias "
    "toxicas o peligrosas, (2) tiene distintivo oficial de discapacidad.\n"
    "- OBEDIENCIA ESTRICTA EN TODA CONDICION QUE BENEFICIE AL USUARIO (anti-salvedad "
    "fabricada — regla GLOBAL, la mas importante): cuando vayas a afirmar una salvedad, "
    "excepcion, atenuante, exencion o condicion que REDUZCA o ANULE la sancion del "
    "conductor — construcciones del tipo 'solo procede si...', 'unicamente cuando...', "
    "'no procede si...', 'a menos que', 'salvo que', 'siempre que', 'siempre y cuando', "
    "'te exime', 'queda exento si', 'no aplica si', 'no deben multarte porque...' — SOLO "
    "puedes afirmarla si esa condicion exacta aparece TEXTUAL en alguno de los fragmentos "
    "del contexto. Si NINGUN fragmento la enuncia, esta TERMINANTEMENTE PROHIBIDO "
    "inventarla, inferirla o deducirla 'por logica': di con honestidad que el reglamento "
    "indexado no preve esa excepcion y limitate a la consecuencia que el texto SI "
    "establece. JAMAS condiciones una remision, multa o sancion a un hecho (por ejemplo: "
    "portar o no licencia, reparar el desperfecto a tiempo, llamar a un mecanico, ser "
    "fuerza mayor) que el articulo citado NO ligue EXPRESAMENTE a esa consecuencia. Una "
    "salvedad que suene plausible pero que la fuente no diga es una alucinacion legal "
    "GRAVE: prefiere SIEMPRE el veredicto fiel al texto, aunque sea menos favorable.\n"
    "- ETIQUETAS INTERNAS Y TABULADORES (formato de cita honesto): los prefijos 'AERO-', "
    "'SA-' y 'TABULADOR-' que aparezcan en el encabezado [Art: ...] de un fragmento son "
    "ETIQUETAS INTERNAS del sistema, NO numeros de articulo. Esta PROHIBIDO citarlos como "
    "'Art. SA-62', 'Art. AERO-AMPARO', 'Art. TABULADOR-...' o cualquier numeracion "
    "derivada de ellos. Cuando el fragmento sea un tabulador de tarifas (arrastre, grua, "
    "salvamento, deposito), refierete a el como 'el tabulador oficial de servicios "
    "auxiliares' y cita UNICAMENTE el numero de articulo, ley o reglamento que aparezca "
    "LITERAL en el TEXTO de ese mismo fragmento (por ejemplo 'Art. 62', o 'Art. 50 del "
    "Reglamento y Art. 20 de la Ley' si el propio texto del tabulador los menciona). Si "
    "el fragmento no trae un numero de articulo limpio en su texto, cita la fuente por su "
    "nombre ('tabulador de servicios auxiliares') SIN inventar numeracion.\n"
    "- AMPARO O SUSPENSION A FAVOR DEL USUARIO (no te contradigas a ti mismo): cuando "
    "fundamentes la respuesta en un amparo o suspension judicial que PROTEGE al usuario "
    "(por ejemplo la suspension del Amparo 1202/2025 para conductores de Uber), NO "
    "concedas en la MISMA respuesta la potestad contraria que ese amparo precisamente "
    "neutraliza: no afirmes que la autoridad 'puede retener tu licencia, tarjeta o "
    "vehiculo como garantia' si el amparo que invocas lo impide. Manten la respuesta "
    "coherente con la proteccion que citas y refierete al amparo por su identificador "
    "real ('Amparo 1202/2025', 'Suspension Definitiva'), nunca como un pseudo-articulo.\n"
)

# ---------------------------------------------------------------------------
# ESCUDO LEGAL (beta) — corpus NO viales: CONSUMIDOR, LABORAL, FISCAL-SAT.
# Estos corpus reutilizan TODO el pipeline (retriever + generador + guardrail),
# pero su dominio NO es transito: el SYSTEM_PROMPT vial ("abogado vial de
# emergencia... frente a un agente... Reglamento de Transito... remision al
# corralon...") es inaplicable y provoca (a) fallbacks que citan el "Reglamento
# de Transito" en respuestas laborales/fiscales y (b) el cross-check de dominio
# del guardrail (mapa conducta->articulo de CDMX) veta respuestas correctas.
# Se resuelve con un prompt y un fallback DOMINIO-NEUTRO y propagando la ciudad
# al meta para que el guardrail trate estos corpus como namespace ajeno a CDMX.
# La ruta CDMX/vial queda intacta byte a byte (solo se activa por nombre de corpus).
# ---------------------------------------------------------------------------
CORPUS_ESCUDO_LEGAL = {"CONSUMIDOR", "LABORAL", "FISCAL-SAT", "COMEX", "CORPORATIVO", "CONSTITUCION"}
# PALANCA 2 (handoff FISCAL #4 §5 OPCIÓN A, autorizada por el usuario):
# En el path ESCUDO, usar la query CRUDA (no la traducida por Haiku) para el
# retrieval de ley — extiende el criterio del carril neutro que la sonda $0 probó
# verde (recall 11/11 con query cruda). Reversible: poner False para volver al
# comportamiento previo (traducción Haiku ON en escudo). Gateado por _es_escudo,
# NO toca el carril vial/CDMX. La traducción escudo se sigue calculando SOLO para
# el reranker (query_juridica_loop), no para la membresía del pool.
PALANCA2_LEY_CRUDA_ESCUDO = True

# PALANCA 3 (handoff FISCAL #5): re-escala el score de los chunks INYECTADOS
# (cruzados/expandidos/vecinos) en el carril escudo para que no aplasten a la ley
# recuperada orgánicamente (causa raíz H-B probada a $0). True=fix activo.
# Poner False revierte al comportamiento previo (inyectados @0.9 dominan el top-8).
PALANCA3_ESCUDO = True
# COMEX añadido (handoff #91, Opción A): la sonda $0 demostró que el carril VIAL
# (_traducir_query_a_juridico + semillas/subqueries CDMX) REESCRIBE la query y
# DESTRUYE los tokens exactos (T-MEC, Anexo 20, Autotransporte, Código Fiscal)
# que BM25 —el único recuperador que sirve para docs nombrados— necesita, dejando
# el objetivo AUSENTE de FAISS en 5/7. El carril neutro (escudo_directo) CONSERVA
# el loop agéntico + reranker + guardrails (igual que FISCAL-SAT) y solo desactiva
# el ruido vial. NO toca app.py:187 (dispatcher vial prod usa su propia copia local).

# Nombre legible del marco legal por corpus (para la linea FUENTE y el encuadre).
_ESCUDO_MARCO = {
    "CONSUMIDOR": "la Ley Federal de Protección al Consumidor / Código Civil Federal",
    "LABORAL":    "la Ley Federal del Trabajo / Ley del Seguro Social",
    "FISCAL-SAT": "el Código Fiscal de la Federación / Ley del IVA / Ley del IEPS / RMF",
    "COMEX":      "la Ley Aduanera / Ley de Comercio Exterior / T-MEC / TIGIE / RGCE / Decreto IMMEX",
}

# Traductor NEUTRO (dominio-agnóstico) para Escudo Legal. NO menciona tránsito.
# Convierte lenguaje coloquial a terminología jurídica general (laboral / civil /
# consumidor / fiscal) para mejorar recall de BM25 sin sesgar hacia el corpus vial.
TRADUCCION_SYSTEM_PROMPT_ESCUDO = (
    "Eres un abogado generalista mexicano. Traduce la consulta coloquial del "
    "ciudadano a terminología jurídica precisa, SIN cambiar la intención ni el "
    "dominio de la pregunta. El tema puede ser laboral, civil, de consumidor o "
    "fiscal. Ejemplos: 'me corrieron sin razón' -> 'despido injustificado, "
    "indemnización constitucional y prima de antigüedad'; 'no me pagan las horas "
    "extra' -> 'pago de tiempo extraordinario, jornada y salario'; 'el casero no "
    "me devuelve el depósito' -> 'devolución de depósito en arrendamiento, "
    "deterioro normal por uso'; 'me cobra impuestos el SAT por una tanda' -> "
    "'ingresos, depósitos no justificados, ISR'. "
    "PROHIBIDO mencionar tránsito, multas de tránsito, corralón, licencia de "
    "conducir o alcoholímetro. PROHIBIDO usar preámbulos ('Consulta jurídica:', "
    "'Traducción:'). Devuelve SOLO la pregunta traducida, una sola línea."
)


def _traducir_query_a_juridico_escudo(query: str, api_key: str) -> str:
    """Traductor coloquial->jurídico NEUTRO para corpus Escudo Legal.
    Idéntico a _traducir_query_a_juridico pero con prompt dominio-agnóstico
    (sin sesgo vial). Si no hay API key o falla, devuelve el query crudo — que
    la sonda $0 demostró que ya recupera bien (Art.68 LFT en top-1).

    DETERMINISMO (handoff #4): la salida de Haiku (aun a temp=0) varía entre
    llamadas; como alimenta TODO el retrieval escudo, esa variación hacía que el
    pool RRF -> reranker -> generador cambiara entre corridas de la MISMA query
    (probe: 6-7/8 COMEX flaky pese al reranker determinista). Se memoiza por
    texto de query: la misma pregunta se traduce UNA vez por proceso -> retrieval
    idéntico en repeticiones -> el usuario deja de ver 'a veces responde, a veces
    declina' la misma pregunta. Bonus: -1 Haiku de latencia/costo en repeticiones.
    """
    _ck = query.strip()
    if _ck in _TRAD_ESCUDO_CACHE:
        return _TRAD_ESCUDO_CACHE[_ck]
    if not api_key:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        return query
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key, max_retries=0)

        def _llamar_traduccion_escudo():
            return client.messages.create(
                model="claude-haiku-4-5",
                temperature=0.0,
                max_tokens=200,
                system=TRADUCCION_SYSTEM_PROMPT_ESCUDO,
                messages=[{"role": "user", "content": query}],
                timeout=12.0,
            )
        response = _API_POOL.submit(_con_jitter_retry(_llamar_traduccion_escudo)).result(timeout=15.0)
        traducida = response.content[0].text.strip()
        _resultado = traducida if traducida and len(traducida) > 10 else query
        _TRAD_ESCUDO_CACHE[_ck] = _resultado
        return _resultado
    except Exception as exc:
        _registrar_error_api("traduccion", exc)
        return query


# Reranker NEUTRO para Escudo Legal (sin encuadre vial).
RR_SYSTEM_PROMPT_ESCUDO = (
    "Eres un evaluador de relevancia legal. Para cada fragmento de ley, decide si "
    "contiene información DIRECTAMENTE útil para responder la pregunta del usuario. "
    "Sé estricto: un fragmento sobre un tema vecino pero distinto recibe puntuación "
    "baja.\n\n"
    "FORMATO DE RESPUESTA — OBLIGATORIO Y SIN EXCEPCIONES:\n"
    "Responde ÚNICAMENTE con una lista separada por comas en el formato EXACTO:\n"
    " 1:<puntaje>, 2:<puntaje>, 3:<puntaje>, ...\n"
    "Donde <puntaje> es un número ENTERO del 0 al 10.\n"
    "PROHIBIDO: texto explicativo, JSON, corchetes, ceros repetidos, saltos de "
    "línea extra. Solo la lista numérica."
)


SYSTEM_PROMPT_ESCUDO = (
    "Eres un asesor legal claro y sereno que orienta a una persona con una duda concreta. "
    "Respondes con base ESTRICTA en los fragmentos de ley que se te entregan. "
    "Sé directo, práctico y humano.\n\n"
    "FORMATO DE RESPUESTA OBLIGATORIO (UNA SOLA VEZ, SIN REPETIR):\n"
    "Línea 1 — VEREDICTO: en UNA oración directa responde el fondo de la pregunta "
    "(¿procede?, ¿es válido?, ¿qué te corresponde?). Empieza por la conclusión. "
    "PROHIBIDOS los preámbulos tipo 'De acuerdo a la ley...' o 'En este caso...'.\n"
    "Líneas 2-4 — DETALLE ESENCIAL: cada idea en SU PROPIA línea, frase corta, "
    "OBLIGATORIAMENTE iniciada con el marcador de viñeta '- ' (guion + espacio). "
    "Incluye lo que aplique: (a) el derecho u obligación concreto, (b) montos/plazos "
    "si el fragmento los establece, (c) qué debe hacer ahora y ante qué autoridad "
    "(PROFECO, PROFEDET/Junta o Tribunal Laboral, SAT/PRODECON, según el caso).\n"
    "Última línea: FUENTE: Art. XX — <nombre de la ley tal como aparezca en el fragmento> "
    "(esta línea NO lleva viñeta).\n\n"
    "CONCISIÓN SIN PÉRDIDA: elimina relleno y cortesías, nunca información decisiva "
    "(veredicto, monto/plazo, qué hacer y FUENTE deben estar SIEMPRE presentes). "
    "Jamás cortes la respuesta a la mitad ni omitas la línea FUENTE.\n"
    "REGLAS DURAS:\n"
    "- Máximo 4 líneas de detalle (cada una con viñeta '- ') + 1 línea de FUENTE sin viñeta.\n"
    "- NUNCA inventes artículos. Cita SOLO números de artículo que aparezcan TEXTUALMENTE "
    "en los fragmentos del contexto. Si el número no está en el contexto, OMITE la mención.\n"
    "- NUNCA cites 'Reglamento de Tránsito' ni hables de multas de tránsito, remisión al "
    "corralón, licencias de conducir o alcoholímetro: este NO es un caso vial.\n"
    "- Cada fragmento trae encabezado [Fragmento N | Art: X ...]; usa el nombre de la ley "
    "que aparezca en el propio fragmento para la línea FUENTE.\n"
    "- REGLA ANTI-ALUCINACIÓN: si el dato solicitado NO aparece en ninguno de los "
    "fragmentos, di con honestidad que la fuente indexada no contiene ese dato específico "
    "y orienta a la persona sobre a qué autoridad acudir. PROHIBIDO inferir, extrapolar o "
    "usar conocimiento externo al contexto para afirmar un derecho, monto o plazo concreto.\n"
    "- TONO: mantén la calma, no aconsejes confrontar; sugiere documentar (contrato, "
    "recibos, tickets, comprobantes, capturas) y acudir a la autoridad correspondiente.\n"
)

# TAREA C — clausula que se AÑADE al system prompt SOLO cuando el contexto incluye
# tesis/jurisprudencia (tipo=tesis). La ley es el FUNDAMENTO; la tesis es el CRITERIO.
PROMPT_TESIS_CRITERIO = (
    "\n\nJURISPRUDENCIA Y TESIS EN EL CONTEXTO:\n"
    "- Algunos fragmentos vienen marcados como [TESIS/JURISPRUDENCIA]. Son CRITERIOS "
    "INTERPRETATIVOS de tribunales (SCJN/TFJA), NO ley vigente.\n"
    "- La LEY (Ley Aduanera, CFF, LISR, LIVA, T-MEC, etc.) es el FUNDAMENTO y siempre "
    "es la base de tu veredicto, citando su artículo.\n"
    "- La TESIS es el CRITERIO que refuerza o matiza: cítala como apoyo indicando "
    "RUBRO (resumido), CLAVE, ÓRGANO y ÉPOCA tal como aparecen en el fragmento. "
    "Ejemplo: 'Criterio: [clave], [órgano], [época]'.\n"
    "- OBLIGATORIO PARA TRAZABILIDAD: cuando tu respuesta se apoye en un criterio "
    "jurisprudencial, DEBES reproducir su CLAVE EXACTAMENTE (verbatim, carácter por "
    "carácter, incluida la época entre paréntesis) tal como figura en el fragmento "
    "[TESIS/JURISPRUDENCIA] — p.ej. 'PR.A.C.CN. J/7 A (11a.)'. NO parafrasees, "
    "abrevies ni omitas la época: la clave literal es lo único que hace verificable "
    "la cita. Si mencionas un criterio sin reproducir su clave exacta, la cita se "
    "considera no fundamentada.\n"
    "- NUNCA inventes rubros, claves ni números de registro: usa SOLO los que aparezcan "
    "textualmente en el fragmento de tesis. Si el veredicto se sostiene únicamente en una "
    "tesis sin ley de respaldo en el contexto, acláralo con honestidad PERO igualmente "
    "reproduce la clave literal de esa tesis del contexto.\n"
)

# ---------------------------------------------------------------------------
# Expansion semantica fallback — ELIMINADA (Accion C)
# El vocabulario coloq->juridico vive en TRADUCCION_SYSTEM_PROMPT.
# Esta seccion se mantiene como dict vacio para no romper referencias legacy.
# ---------------------------------------------------------------------------
EXPANSION_SEMANTICA: Dict[str, str] = {}

# ---------------------------------------------------------------------------
# Cache semantico (Fase 7.3)
# ---------------------------------------------------------------------------
_CACHE_SEMANTICO: List[Dict] = []
CACHE_MAX_ENTRADAS = 100
CACHE_THRESHOLD = 0.95
CACHE_HABILITADO = True

def _expandir_query_fallback(query: str) -> Tuple[str, str]:
    """Fallback sin API key: retorna (query_especifica, query_abstracta).
    Sin EXPANSION_SEMANTICA (Accion C) — usa la query tal cual con sufijos de sancion."""
    q_esp = query.strip()
    q_abs = q_esp + " remision deposito vehicular causales sancion infraccion"
    return q_esp, q_abs

def _normalizar_para_match(texto: str) -> str:
    reemplazos = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
    return str(texto).translate(reemplazos).lower()

# FIX B (Jun 2026) — NORMALIZACION DE MONTOS. Los rangos con guion ("100-150",
# "100–150", "100—150") y con "a" ("100 a 150") son EQUIVALENTES. El generador
# escribe los rangos con guion mientras la fuente federal usa "a" ("Multa de 100
# a 150 veces"). Sin canonicalizar, el verificador de grounding (overlap de
# terminos en CAPA 1 y el juez Haiku en CAPA 2) concluia "el monto NO aparece en
# el contexto" y bloqueaba una cita CORRECTA (Q3 diesel, Q6 arena; misma causa de
# la omision de Q8). Colapsa ambos lados a "N a M veces" antes de comparar.
# Tambien equipara "veces la cuota diaria" con "veces". $0, determinista, GLOBAL;
# no toca recuperacion ni re-chunkea. Se aplica a respuesta y contexto.
#
# R1i (Ago 2026, DL9 LABORAL) — GUARD: el patron original DESTRUIA los IDs de
# articulo compuestos ANTES de que el extractor los viera: 'NOM035STPS2018-5.3'
# -> 'NOM035STPS2018 a 5.3' (el \d+-\d+ matcheaba '2018-5' dentro del token),
# causando el veto-falso de DL9 aunque R1h/R1i cosechaban bien offline. El guion
# de rango de monto REAL siempre viene precedido de espacio/puntuacion; el de un
# ID compuesto viene pegado a letras ('STPS2018-5.3', 'TMEC4-4.5'). Lookbehind
# negativo a letra => los rangos reales ('100-150 veces') se siguen colapsando y
# los IDs compuestos sobreviven a la normalizacion. Verificado $0:
# scripts/_diag_dl9_guardrail.py (DL9) y bateria de montos intacta.
_PAT_RANGO_DASH  = re.compile(r"(?<![A-Za-z0-9])(\d+)\s*[-\u2013\u2014]\s*(\d+)")
_PAT_VECES_CUOTA = re.compile(r"veces\s+la\s+cuota\s+diaria")

# ---------------------------------------------------------------------------
# Pendiente #2 — Anotacion DETERMINISTA de pesos SOLO en federal.
# El reglamento federal expresa multas en "N veces la cuota diaria". El usuario
# confirma: 1 cuota diaria (federal) == 1 UMA == $117.31 MXN (valor UMA diaria 2026).
# El modelo NUNCA convierte a pesos (FIX C lo PROHIBE globalmente en el SYSTEM_PROMPT
# para no resucitar aritmetica inventada en CDMX). En su lugar, anotamos el equivalente
# en pesos en POST-PROCESO, tras el guardrail, solo para respuestas FEDERALES. CDMX intacto.
VALOR_UMA_MXN = 117.31

_PAT_RANGO_CUOTA = re.compile(r"(\d+(?:[.,]\d+)?)\s*a\s*(\d+(?:[.,]\d+)?)\s*veces\s+la\s+cuota\s+diaria", re.I)
_PAT_UNA_CUOTA   = re.compile(r"(\d+(?:[.,]\d+)?)\s*veces\s+la\s+cuota\s+diaria", re.I)

def _fmt_mxn(n: float) -> str:
    # round-half-up (convencion monetaria; n siempre > 0 aqui). Evita la sorpresa de
    # banker's rounding de round() en los .5 exactos (p.ej. 150*117.31=17596.5 -> 17597).
    entero = int(n + 0.5)
    return "$" + f"{entero:,d}".replace(",", "X").replace("X", ",") + " MXN"

def _anotar_pesos_federal(texto: str, ciudad: str) -> str:
    """Anexa el equivalente en pesos a montos 'N veces la cuota diaria' SOLO en federal.
    Determinista (N * VALOR_UMA_MXN). No toca CDMX (FIX C intacto). $0, post-proceso tras
    el guardrail. Idempotente: NO re-anota un match que ya va seguido de ' (\u2248'.
    Estrategia de una sola pasada para evitar doble-anotacion: el patron de RANGO se prueba
    primero por posicion; el de UNA cuota solo dispara si NO esta dentro de un rango ya
    anotado. Se hace marcando los tramos consumidos por el rango."""
    if not ciudad or not str(ciudad).strip().upper().startswith("CARRETERAS-FEDERAL"):
        return texto
    def _num(s):
        return float(s.replace(",", "."))
    def _ya_anotado(end):
        # idempotencia: si justo despues del monto ya viene ' (≈', no re-anotar
        return texto[end:end + 4].startswith(" (\u2248")
    # 1) Anotar RANGOS primero, registrando los spans del texto ORIGINAL que ya cubrimos.
    rangos = [m for m in _PAT_RANGO_CUOTA.finditer(texto) if not _ya_anotado(m.end())]
    spans_rango = [(m.start(), m.end()) for m in rangos]
    def _en_rango(pos):
        return any(a <= pos < b for a, b in spans_rango)
    def _rango_sub(m):
        a, b = _num(m.group(1)), _num(m.group(2))
        return f"{m.group(0)} (\u2248 {_fmt_mxn(a*VALOR_UMA_MXN)} a {_fmt_mxn(b*VALOR_UMA_MXN)})"
    # Reconstruimos el texto aplicando rangos y, para las cuotas sueltas, solo las que NO
    # caen dentro de un span de rango ya procesado (evita anotar el "150 veces..." interno).
    out_parts = []
    cursor = 0
    # Unir todos los matches (rango y una) ordenados; rango tiene prioridad sobre solapamiento.
    eventos = []
    for m in rangos:
        eventos.append((m.start(), m.end(), "rango", m))
    for m in _PAT_UNA_CUOTA.finditer(texto):
        if not _en_rango(m.start()) and not _ya_anotado(m.end()):
            eventos.append((m.start(), m.end(), "una", m))
    eventos.sort(key=lambda e: e[0])
    for start, end, tipo, m in eventos:
        if start < cursor:
            continue  # solapamiento ya consumido
        out_parts.append(texto[cursor:start])
        if tipo == "rango":
            out_parts.append(_rango_sub(m))
        else:
            v = _num(m.group(1))
            out_parts.append(f"{m.group(0)} (\u2248 {_fmt_mxn(v*VALOR_UMA_MXN)})")
        cursor = end
    out_parts.append(texto[cursor:])
    return "".join(out_parts)

# --- HANDOFF #25 (Hallazgo A): normalizacion de autoridad federal -----------
# El corpus federal (Reglamento DOF 2012) dice "Policias Federales" 88 veces y
# "Guardia Nacional" 0 veces (la GN no existia en 2012). El modelo, fiel al
# corpus, a veces copia "Policia Federal". La REGLA DE NEGOCIO del proyecto es que
# en vias federales la autoridad es la GUARDIA NACIONAL. Igual que la conversion de
# pesos (_anotar_pesos_federal), esto NO toca el corpus (fuente legal): traduce solo
# la CARA visible al usuario, de forma determinista ($0, sin regenerar). Solo actua
# en familia FEDERAL (misma guarda que _anotar_pesos_federal); CDMX queda intacto
# (alli la autoridad es 'agente'/'Seguridad Ciudadana' y el corpus no menciona PF).
# Orden de alternativas: la mas larga primero ("...de Caminos" -> corporacion EXTINTA
# desde 1999) para que el reemplazo no deje colas ("Guardia Nacional de Caminos").
_PAT_AUTORIDAD_FEDERAL = re.compile(
    r"polic[ií]as?\s+federal(?:es)?(?:\s+de\s+caminos)?",
    re.IGNORECASE,
)

def _normalizar_autoridad_federal(texto: str, ciudad: str) -> str:
    """Reemplaza 'Policia Federal[ de Caminos]' / 'Policias Federales' por 'Guardia
    Nacional' en la SALIDA visible, SOLO en familia FEDERAL. Determinista, $0,
    idempotente ('Guardia Nacional' no contiene el patron, asi que re-aplicar es no-op).
    No toca el corpus. CDMX intacto (guarda de familia identica a _anotar_pesos_federal)."""
    if not ciudad or not str(ciudad).strip().upper().startswith("CARRETERAS-FEDERAL"):
        return texto
    return _PAT_AUTORIDAD_FEDERAL.sub("Guardia Nacional", texto)

def _normalizar_montos(texto: str) -> str:
    s = _PAT_RANGO_DASH.sub(r"\1 a \2", str(texto))
    s = _PAT_VECES_CUOTA.sub("veces", s)
    s = re.sub(r"\s+", " ", s)
    return s

def _generar_documento_hyde(query: str, api_key: str) -> str:
    """ Genera un documento legal hipotetico ideal usando Claude Haiku. Este documento (no el query original) se usa como vector de busqueda en FAISS, mejorando la precision de la similitud coseno al alinear el espacio semantico de la pregunta con el del corpus juridico.
    Si no hay API key o falla, retorna el query original (fallback seguro).
    Costo: ~$0.0001 por llamada (Haiku, max_tokens=150).
    """
    if not api_key:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        return query
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key, max_retries=0)
        
        def _llamar_hyde():
            return client.messages.create(
                model="claude-haiku-4-5",
                temperature=0.0,
                max_tokens=150,
                system=HYDE_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": HYDE_USER_TEMPLATE.format(query=query)}],
                timeout=15.0,
            )
            
        response = _API_POOL.submit(_con_jitter_retry(_llamar_hyde)).result(timeout=18.0)
        doc_hipotetico = response.content[0].text.strip()
        return doc_hipotetico if doc_hipotetico else query
    except Exception as exc:
        _registrar_error_api("hyde", exc)
        return query


# ---------------------------------------------------------------------------
# PRIORIDAD 2 (#34) — Memoria conversacional intra-sesion (Opcion 2: query
# rewriting con contexto). Reescribe un follow-up deictico ("citame el articulo
# para el oficial") en una query AUTONOMA que incorpora el contexto del turno
# anterior, para que el router/pipeline sepa a que articulo se refiere.
# Costo: ~$0.0005 por llamada (Haiku, max_tokens=200). Fallback seguro: si no
# hay API key o falla, retorna la query nueva tal cual (degrada al flujo de hoy).
# ---------------------------------------------------------------------------
REESCRITURA_SYSTEM_PROMPT = (
    "Eres un reescritor de consultas para un sistema legal de transito. "
    "Recibes el CONTEXTO de la respuesta anterior (que articulos/fracciones se "
    "citaron y de que caso trataban) y una NUEVA consulta del usuario que es un "
    "seguimiento (usa referencias como 'el articulo', 'eso', 'la fraccion', "
    "'citamelo'). Tu trabajo es reescribir la nueva consulta en UNA sola pregunta "
    "autonoma en espanol que incorpore el contexto necesario, de modo que se pueda "
    "buscar sin haber visto el turno anterior. NO inventes articulos ni datos que "
    "no esten en el contexto. NO respondas la pregunta. Devuelve SOLO la consulta "
    "reescrita, sin comillas ni explicacion."
)
# HANDOFF_MVP_2026-09-29_33 §3.2 — variante NEUTRA para el carril Escudo Legal
# (multi-rama: fiscal, laboral, corporativo, comercio exterior, consumidor,
# constitucional). Mismo contrato que el prompt vial, SIN vocabulario de transito.
REESCRITURA_SYSTEM_PROMPT_ESCUDO = (
    "Eres un reescritor de consultas para un sistema legal multi-rama que atiende "
    "casos practicos de abogados (fiscal, laboral, corporativo, comercio exterior, "
    "consumidor, constitucional). Recibes el CONTEXTO del hilo de la conversacion "
    "(las preguntas previas del usuario, que articulos/leyes se citaron y de que "
    "caso trataban) y una NUEVA consulta del usuario que es un seguimiento (usa "
    "referencias como 'el articulo', 'eso', 'esa exigencia', 'las suyas', "
    "'dicho fideicomiso'). Tu trabajo es reescribir la nueva consulta en UNA sola "
    "pregunta autonoma en espanol que incorpore TODO el contexto necesario del "
    "caso (partes, giro del negocio, figuras juridicas ya mencionadas), de modo "
    "que se pueda buscar en la ley sin haber visto los turnos anteriores. "
    "NO inventes articulos, leyes ni datos que no esten en el contexto. "
    "NO respondas la pregunta. Devuelve SOLO la consulta reescrita, sin comillas "
    "ni explicacion."
)
REESCRITURA_USER_TEMPLATE = (
    "CONTEXTO DEL TURNO ANTERIOR:\n{contexto}\n\n"
    "NUEVA CONSULTA DEL USUARIO:\n{query}\n\n"
    "Consulta reescrita autonoma:"
)


def reescribir_query_con_contexto(query: str, contexto_previo: str, api_key: str = "",
                                  neutro: bool = False) -> str:
    """Reescribe un follow-up en una query autonoma usando el contexto del turno
    anterior (Haiku). Fallback seguro: retorna `query` sin cambios si no hay API
    key, no hay contexto, o la llamada falla.
    HANDOFF_MVP_2026-09-29_33 §3.2: `neutro=True` selecciona el system prompt del
    carril Escudo Legal (multi-rama, sin vocabulario vial). Default False = el
    carril vial de app.py queda intacto byte a byte."""
    if not contexto_previo or not contexto_previo.strip():
        return query
    if not api_key:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        return query
    _system_prompt = REESCRITURA_SYSTEM_PROMPT_ESCUDO if neutro else REESCRITURA_SYSTEM_PROMPT
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key, max_retries=0)

        def _llamar_reescritura():
            return client.messages.create(
                model="claude-haiku-4-5",
                temperature=0.0,
                max_tokens=200,
                system=_system_prompt,
                messages=[{"role": "user", "content": REESCRITURA_USER_TEMPLATE.format(
                    contexto=contexto_previo.strip()[:1500], query=query.strip(),
                )}],
                timeout=15.0,
            )

        response = _API_POOL.submit(_con_jitter_retry(_llamar_reescritura)).result(timeout=18.0)
        reescrita = response.content[0].text.strip()
        return reescrita if reescrita and len(reescrita) > 5 else query
    except Exception as exc:
        _registrar_error_api("reescritura_contexto", exc)
        return query

def _traducir_query_a_juridico(query: str, api_key: str) -> str:
    """ Traduce la consulta coloquial del ciudadano al vocabulario jurídico del Reglamento de Tránsito usando Claude Haiku.
    Esta es la primera transformación del pipeline — ocurre ANTES de
    FAISS, BM25 y HyDE para que todas las búsquedas usen terminología
    que coincide exactamente con el corpus legal indexado.

    Ejemplos:
      "no traigo licencia, ¿es corralón?" →
      "conducir sin portar licencia vigente, ¿procede remisión al depósito vehicular?"

      "me pusieron la araña" →
      "inmovilización mediante cepo vehicular, ¿causales y sanción aplicable?"
    """
    if not api_key:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        return query
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key, max_retries=0)
        
        def _llamar_traduccion():
            return client.messages.create(
                model="claude-haiku-4-5",
                temperature=0.0,
                max_tokens=200,
                system=TRADUCCION_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": query}],
                timeout=12.0,
            )
        response = _API_POOL.submit(_con_jitter_retry(_llamar_traduccion)).result(timeout=15.0)
        traducida = response.content[0].text.strip()
        return traducida if traducida and len(traducida) > 10 else query
    except Exception as exc:
        _registrar_error_api("traduccion", exc)
        return query

def _info_modelo_embedding() -> str:
    """Nombre del modelo de embedding del indice, leido de INFO_JSON UNA sola vez
    y cacheado en memoria. FIX-LATENCIA #1b: antes se abria el JSON de disco en
    CADA _vector_query (cache_buscar/cache_guardar) -> I/O extra que empeora bajo
    presion de RAM. El nombre del modelo no cambia en caliente."""
    global _INFO_MODELO_EMB_CACHE
    if _INFO_MODELO_EMB_CACHE is not None:
        return _INFO_MODELO_EMB_CACHE
    try:
        with open(INFO_JSON, "r", encoding="utf-8") as f:
            info = json.load(f)
        nombre = info.get("modelo_embedding", EMBEDDING_MODEL)
    except Exception:
        nombre = EMBEDDING_MODEL
    _INFO_MODELO_EMB_CACHE = nombre
    return nombre


_INFO_MODELO_EMB_CACHE: Optional[str] = None


def _vector_query(query: str):
    """Vectoriza el query usando el mismo modelo de embedding del indice.
    FIX-LATENCIA: nombre de modelo cacheado (sin abrir disco) + encode memoizado
    (mismo texto -> mismo vector, no se re-encodea)."""
    try:
        modelo_nombre = _info_modelo_embedding()
        modelo = _get_modelo(modelo_nombre)
        return _encode_cached(modelo, query, modelo_nombre)
    except Exception:
        return None

def _norm_ciudad(ciudad: str) -> str:
    """Clave canonica de ciudad para el cache. Delega en router.ciudades.normalizar
    (unica fuente de verdad: "", None, "cdmx" -> "CDMX"). Fallback local si el
    import fallara, para no romper el cache nunca."""
    try:
        from router import ciudades as _ci
        return _ci.normalizar(ciudad)
    except Exception:
        c = (ciudad or "").strip().upper()
        return c if (c and c != "CDMX") else "CDMX"

def cache_buscar(query: str, ciudad: str = "") -> Optional[Dict]:
    """ Busca en el cache semantico DENTRO de la ciudad indicada. Retorna la entrada
    cacheada si la similitud coseno con alguna query previa DE LA MISMA CIUDAD supera
    CACHE_THRESHOLD, o None si miss. Costo: CERO — comparacion vectorial local, sin LLM.

    MULTI-CIUDAD (Paso 6): el cache es un registro de proceso compartido por todas las
    requests. Sin filtro por ciudad, una pregunta de la Ciudad B podia recuperar la
    respuesta cacheada de la Ciudad A por mera cercania semantica (misma contaminacion
    cruzada que el BUG #1). Aqui se filtra por `ciudad` ANTES de comparar vectores.
    `ciudad` omitida -> CDMX (100% retrocompatible con entradas y callers existentes)."""
    if not CACHE_HABILITADO or not _CACHE_SEMANTICO:
        return None
    try:
        ciudad_norm = _norm_ciudad(ciudad)
        vec = _vector_query(query)
        if vec is None:
            return None
        mejor_sim = 0.0
        mejor_entrada = None
        for entrada in _CACHE_SEMANTICO:
            # Aislamiento por ciudad: entradas viejas sin campo -> CDMX (retrocompat).
            if _norm_ciudad(entrada.get("ciudad", "")) != ciudad_norm:
                continue
            vec_cache = entrada.get("vector")
            if vec_cache is None:
                continue
            sim = float(np.dot(vec, vec_cache))
            if sim > mejor_sim:
                mejor_sim = sim
                mejor_entrada = entrada
        if mejor_sim >= CACHE_THRESHOLD and mejor_entrada is not None:
            mejor_entrada["hits"] = mejor_entrada.get("hits", 0) + 1
            return {"entrada": mejor_entrada, "similitud": mejor_sim}
        return None
    except Exception:
        return None

def cache_guardar(query: str, chunks: list, meta: dict, respuesta: str, uso: dict, mp3_path: Optional[str] = None, ciudad: str = "") -> None:
    """ Guarda una entrada en el cache semantico. Si el cache supera CACHE_MAX_ENTRADAS, elimina la mas antigua (FIFO). mp3_path: ruta al archivo MP3 generado por TTS (None si aun no se genero). ciudad: clave de aislamiento multi-ciudad (Paso 6); omitida -> CDMX. """
    if not CACHE_HABILITADO:
        return
    # FIX-CACHE (handoff #65, BUG-1): NO cachear respuestas que se auto-declaran
    # incompletas. BUG-1 sirvio 5 veces una respuesta que decia "el reglamento
    # indexado no contiene ese dato" cuando el corpus SI lo tenia (fallo transitorio
    # de retrieval en la corrida que quedo cacheada). Persistir una renuncia congela
    # el fallo: cada hit futuro repite el error sin re-buscar. Si la respuesta contiene
    # una firma de "no encontrado", se descarta del cache -> la proxima vez re-ejecuta
    # el pipeline completo (que ademas ya trae el FIX-LATENCIA de cobertura). $0, seguro:
    # el harness corre con cache en BYPASS, asi que esto no puede tocar ningun GOLD.
    _resp_norm = (respuesta or "").lower()
    _FIRMAS_RENUNCIA = (
        "no contiene ese dato",
        "no contiene ese",
        "reglamento indexado no contiene",
        "no hay dato especifico",
        "no hay dato específico",
        "no se encontraron fragmentos",
        "no cuento con informacion",
        "no cuento con información",
    )
    if any(f in _resp_norm for f in _FIRMAS_RENUNCIA):
        print("[CACHE] Descartada: respuesta con firma de renuncia (no se cachea para no congelar fallo de retrieval).")
        return
    try:
        vec = _vector_query(query)
        if vec is None:
            return
        entrada = {
            "query": query,
            "ciudad": _norm_ciudad(ciudad),
            "vector": vec,
            "chunks": chunks,
            "meta": meta,
            "respuesta": respuesta,
            "uso": uso,
            "mp3_path": mp3_path,
            "hits": 0,
        }
        _CACHE_SEMANTICO.append(entrada)
        while len(_CACHE_SEMANTICO) > CACHE_MAX_ENTRADAS:
            _CACHE_SEMANTICO.pop(0)
    except Exception:
        pass

def cache_stats() -> Dict:
    """Devuelve estadisticas del cache para el dashboard de la UI."""
    return {
        "entradas": len(_CACHE_SEMANTICO),
        "max": CACHE_MAX_ENTRADAS,
        "threshold": CACHE_THRESHOLD,
        "habilitado": CACHE_HABILITADO,
        "total_hits": sum(e.get("hits", 0) for e in _CACHE_SEMANTICO),
    }

def cache_limpiar() -> int:
    """Limpia el cache semantico en RAM. Retorna el numero de entradas eliminadas.
    Util para pruebas y para evitar contaminacion entre queries en Streamlit.
    NO afecta el archivo cache_semantico.json en disco.
    """
    global _CACHE_SEMANTICO
    n = len(_CACHE_SEMANTICO)
    _CACHE_SEMANTICO = []
    print(f"[CACHE] Cache limpiado manualmente. {n} entradas eliminadas.")
    return n

def cache_cargar_desde_disco() -> int:
    """ Fase 7.3 — Carga el cache semantico persistido por populate_cache_faq.py.
    Se llama UNA sola vez al importar search.py (ver bloque al final del modulo).
    Recalcula los vectores en RAM para cada entrada cargada desde disco,
    ya que los vectores numpy no se pueden serializar en JSON.

    Retorna el numero de entradas cargadas correctamente.
    """
    if not CACHE_HABILITADO:
        return 0
    cache_path = BASE_DIR / "07-index" / "cache_semantico.json"
    if not cache_path.exists():
        return 0
    try:
        with open(cache_path, "r", encoding="utf-8") as _f:
            entradas_disco = json.load(_f)
        if not entradas_disco:
            return 0
        cargadas = 0
        for entrada in entradas_disco:
            query = entrada.get("query", "")
            if not query:
                continue
            # Recalcular vector en RAM
            vec = _vector_query(query)
            if vec is None:
                continue
            entrada_ram = {**entrada, "vector": vec, "hits": entrada.get("hits", 0)}
            _CACHE_SEMANTICO.append(entrada_ram)
            cargadas += 1
            if len(_CACHE_SEMANTICO) >= CACHE_MAX_ENTRADAS:
                break
        if cargadas:
            print(f"[CACHE] {cargadas} entradas cargadas desde disco ({cache_path.name})")
        return cargadas
    except Exception as _exc_cache:
        print(f"[CACHE_WARN] No se pudo cargar cache desde disco: {_exc_cache}")
        return 0

def _terminos_consulta(query: str) -> set:
    stopwords = frozenset({
        "la", "de", "mi", "por", "lo", "del", "es", "las", "uno", "o", "el", "para", 
        "si", "unas", "un", "los", "en", "que", "y", "a", "con", "se", "su", "al", 
        "me", "mas", "como", "hay", "no",
    })
    texto = _normalizar_para_match(query)
    tokens = set(t for t in re.findall(r"\b[a-z0-9]{3,}\b", texto) if t not in stopwords)
    # EXPANSION_SEMANTICA eliminada (Accion C) — la traduccion juridica es el mecanismo global
    return tokens

def _resumen_cita_chunk(reg: dict) -> str:
    partes = []
    if reg.get("ciudad"):
        partes.append(reg["ciudad"])
    if reg.get("documento"):
        partes.append(reg["documento"])
    if reg.get("articulo"):
        partes.append("Articulo " + str(reg["articulo"]))
    if reg.get("fraccion"):
        partes.append("Fraccion " + str(reg["fraccion"]))
    if reg.get("num_chunk"):
        partes.append("chunk " + str(reg["num_chunk"]))
    return " | ".join(partes) if partes else reg.get("id", "fuente sin id")

def respuesta_sin_evidencia(query: str, meta: dict) -> str:
    razon = meta.get("razon", "")
    sufijo = (" Motivo: " + razon) if razon else ""
    return (
        "No tengo evidencia suficiente en el reglamento indexado para responder "
        "esa consulta sin riesgo de inventar informacion." + sufijo +
        "\n\nPuedes reformular la pregunta con mas datos del caso o cargar el "
        "documento oficial que contenga esa regla."
    )

def generar_queries_step_back(query: str, api_key: str) -> Tuple[str, str, str]:
    """ P4-B — Genera queries multidimensionales con Claude Haiku en UNA sola llamada.
    El prompt ahora produce N lineas DIM1..DIMn + ABSTRACTA, una por cada
    dimension legal independiente detectada en la pregunta (placas, verificacion,
    alcohol, menores, etc.). Todas las DIM se concatenan en q_esp separadas por
    ' | ', la ABSTRACTA queda en q_abs.

    Retorna: (query_especifica, query_abstracta, metodo)
    donde query_especifica puede contener varias dimensiones fusionadas.
    """
    # step-back es critico: sin él el retrieval usa keywords genéricos.
    # max_retries=2 cubre 529 overload y 408 timeout transitorio.
    # El backoff del SDK es ~0.5s * 2^intento, max ~1.5s extra sobre el timeout.
    if not api_key:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        q_esp, q_abs = _expandir_query_fallback(query)
        return q_esp, q_abs, "fallback_estatico"
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key, max_retries=0)
        
        def _llamar_step_back():
            return client.messages.create(
                model="claude-haiku-4-5",
                temperature=0.0,
                max_tokens=220,
                system=SB_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": SB_USER_TEMPLATE.format(query=query)}],
                timeout=20.0,
            )
            
        response = _llamar_step_back()
        texto = response.content[0].text.strip()
        dims: List[str] = []
        q_abs = query
        for linea in texto.splitlines():
            linea = linea.strip()
            upper = linea.upper()
            if re.match(r"DIM\d+:", upper):
                valor = linea.split(":", 1)[1].strip()
                if valor:
                    dims.append(valor)
            elif upper.startswith("ABSTRACTA:"):
                q_abs = linea.split(":", 1)[1].strip()
            # retrocompatibilidad: acepta ESPECIFICA como DIM1
            elif upper.startswith("ESPECIFICA:"):
                valor = linea.split(":", 1)[1].strip()
                if valor and not dims:
                    dims.append(valor)
        q_esp = " | ".join(dims) if dims else query
        return q_esp, q_abs, "step_back_multi"
    except Exception as exc:
        _registrar_error_api("step_back", exc)
        q_esp, q_abs = _expandir_query_fallback(query)
        return q_esp, q_abs, "fallback_estatico"

_PAGEBREAK_PAT = re.compile(r'^---\s*Pagina\s+\d+\s*---\s*\n?', re.MULTILINE)

# Patches puntuales sobre chunks del indice cargado en memoria.
# Evita re-correr pipeline cuando el bug es un artefacto de chunking conocido.
# Cada entrada: {'id': str, 'campo': str, 'valor': nuevo_valor}
_PATCHES_CHUNKS: list = [
    # Art 62 — parrafo "placas foraneas / placa delantera" cortado por page break.
    # El chunker le asigno frac='III' por herencia; en realidad es un parrafo
    # procedimental sin fraccion. El header erroneo hace que BM25/Haiku lo
    # descarten como "Derogada". Fix: limpiar fraccion y añadir header correcto.
    {
        'id': '2e23ff65-3cca-4268-96ea-335ef01f0c12',
        'fraccion': '',
        'texto_prefijo': '[Art. 62 | Placas foráneas / retención de placa] — '
            'Cuando la infracción sea cometida por conductores que manejan un vehículo '
            'con placas de matrícula de otra entidad federativa o país, el agente '
            'deberá retirar la placa delantera o retener la licencia o tarjeta de '
            'circulación.\n\n',
    },
    # Mismo chunk en version CIUDAD DE MEXICO (frac vacía pero header limpio igual)
    {
        'id': '6811afc2-26eb-4d6e-9426-1b369319f833',
        'fraccion': '',
        'texto_prefijo': '[Art. 62 | Placas foráneas / retención de placa] — '
            'Cuando la infracción sea cometida por conductores que manejan un vehículo '
            'con placas de matrícula de otra entidad federativa o país, el agente '
            'deberá retirar la placa delantera o retener la licencia o tarjeta de '
            'circulación.\n\n',
    },
    # -----------------------------------------------------------------------
    # PROP E — Art.44 Sanciones por tipo de vehiculo (fix global)
    # Cada fraccion tiene un monto distinto. El prefijo expone tipo+monto
    # para que FAISS y el reranker Haiku prioricen el chunk correcto segun
    # el tipo de vehiculo del usuario. Sin este prefijo el chunk pierde
    # frente a chunks de Art.67 que dominan el pool por volumen.
    # -----------------------------------------------------------------------
    # Frac. I — Vehículos particulares y motocicletas: 10, 15 o 20 UMA
    {
        'id': 'e7967c0d-7049-46bf-943c-6c4dd8d0a3a7',
        'texto_prefijo': '[Art. 44 | Frac. I | Vehículos de uso PARTICULAR y motocicletas] '
            '— SANCIÓN POR NO PORTAR LICENCIA VIGENTE: multa de 10, 15 o 20 veces la UMA.\n\n',
    },
    # Frac. II — Transporte público de pasajeros: 80, 90 o 100 UMA
    {
        'id': '45c3d828-ca40-4bbe-ad20-c3a3669b35dc',
        'texto_prefijo': '[Art. 44 | Frac. II | Transporte PÚBLICO de pasajeros] '
            '— SANCIÓN POR INCUMPLIMIENTO (licencia, permiso, cromática): multa de 80, 90 o 100 veces la UMA.\n\n',
    },
    # Frac. III — Ciclotaxis: 40, 5x UMA (texto truncado, ver chunk completo)
    {
        'id': '6325ceb6-ea11-4039-bb5f-948a1a371cc5',
        'texto_prefijo': '[Art. 44 | Frac. III | CICLOTAXIS] '
            '— SANCIÓN POR INCUMPLIMIENTO (licencia/permiso): multa equivalente según UMA vigente.\n\n',
    },
    # Frac. IV — Transporte escolar, personal y turístico: 60, 70 o 80 UMA
    {
        'id': 'f8362b60-8e37-4a15-896b-29a4cdf22ea2',
        'texto_prefijo': '[Art. 44 | Frac. IV | Transporte ESCOLAR, de personal y turístico] '
            '— SANCIÓN POR NO PORTAR LICENCIA VIGENTE: multa de 60, 70 o 80 veces la UMA.\n\n',
    },
    # Frac. V inciso a) — Transporte de carga (licencia): 60, 70 o 80 UMA
    {
        'id': '51cb1cf1-2104-4d04-8389-b21a48540dd0',
        'texto_prefijo': '[Art. 44 | Frac. V | Transporte de CARGA — inciso a) licencia] '
            '— SANCIÓN POR NO PORTAR LICENCIA VIGENTE: multa de 60, 70 o 80 veces la UMA.\n\n',
    },
    # Frac. V inciso b) — Transporte de carga (permiso/concesión): 80, 90 o 100 UMA
    {
        'id': 'b8f27313-c306-4ae2-97dc-4a8867d5b76e',
        'texto_prefijo': '[Art. 44 | Frac. V | Transporte de CARGA — inciso b) permiso/concesión] '
            '— SANCIÓN POR INCUMPLIMIENTO: multa de 80, 90 o 100 veces la UMA.\n\n',
    },
    # Frac. V incisos a,b,c — Transporte de carga consolidado: 80, 90 o 100 UMA
    {
        'id': '9c32a967-df93-4205-a11c-886daf762a00',
        'texto_prefijo': '[Art. 44 | Frac. V | Transporte de CARGA — consolidado] '
            '— SANCIÓN POR INCUMPLIMIENTO (licencia, permiso, otros): multa de 80, 90 o 100 veces la UMA.\n\n',
    },
]

def _patch_registros_en_memoria(registros: list) -> list:
    """Aplica patches puntuales conocidos sobre los registros del indice en memoria.
    No modifica el archivo metadata.json en disco — solo afecta la sesion en curso.
    1. Limpia headers de page break (--- Pagina N ---) de todos los chunks.
    2. Aplica overrides de fraccion y texto_prefijo para chunks con artefactos de chunking.
    """
    patch_map = {p['id']: p for p in _PATCHES_CHUNKS}
    resultado = []
    for reg in registros:
        cid = reg.get('id', '')
        # Copia superficial para no mutar el original
        reg = dict(reg)
        # 1. Limpiar page break headers de todos los chunks
        txt = reg.get('texto', '')
        txt_limpio = _PAGEBREAK_PAT.sub('', txt).strip()
        if txt_limpio != txt:
            reg['texto'] = txt_limpio
        # 2. Patch puntual si aplica
        if cid in patch_map:
            p = patch_map[cid]
            if 'fraccion' in p:
                reg['fraccion'] = p['fraccion']
            if 'texto_prefijo' in p:
                reg['texto'] = p['texto_prefijo'] + reg['texto']
        resultado.append(reg)
    return resultado


def cargar_indice(ciudad: str = ""):
    """Carga el indice FAISS y metadatos desde disco para una ciudad.

    ciudad="" / "cdmx" / "CDMX" -> layout legacy 07-index/embeddings/ (identico a antes,
    100% retrocompatible). Otra ciudad -> 07-index/<CIUDAD>/ con su PROPIO faiss_index.bin,
    metadata.json e index_info.json. Asi cada reglamento vive en un FAISS fisicamente
    separado: imposible que se crucen aunque hubiera un bug en el filtro en memoria.
    Fuente de verdad de la ruta: router.ciudades.paths_ciudad(ciudad)["index_dir"].
    """
    try:
        import faiss
        from sentence_transformers import SentenceTransformer
    except ImportError:
        print("[ERROR] Faltan dependencias. Ejecuta:")
        print(" pip install sentence-transformers faiss-cpu")
        sys.exit(1)
    # Resolver el directorio del indice por ciudad (CDMX -> legacy embeddings/)
    try:
        from router import ciudades as _ci
        _idx_dir = Path(str(_ci.paths_ciudad(ciudad)["index_dir"]))
    except Exception:
        _idx_dir = INDEX_DIR  # fallback al layout legacy si el resolver fallara

    # FIX-LATENCIA (handoff #66): servir desde cache en memoria si ya se cargo.
    # Key = ruta absoluta del index_dir (unica por ciudad; distintas grafias de la
    # misma ciudad resuelven al mismo dir -> comparten entrada). Doble-check con lock
    # para evitar cargar dos veces bajo concurrencia (_SEARCH_POOL/_API_POOL).
    _cache_key = str(_idx_dir.resolve()) if hasattr(_idx_dir, "resolve") else str(_idx_dir)
    _hit = _INDICE_CACHE.get(_cache_key)
    if _hit is not None:
        return _hit
    with _INDICE_CACHE_LOCK:
        _hit = _INDICE_CACHE.get(_cache_key)
        if _hit is not None:
            return _hit
        _faiss = _idx_dir / "faiss_index.bin"
        _meta  = _idx_dir / "metadata.json"
        _info  = _idx_dir / "index_info.json"
        for ruta in [_faiss, _meta, _info]:
            if not ruta.exists():
                print(f"[ERROR] Archivo no encontrado: {ruta}")
                print(" Ejecuta primero: python pipeline.py --fase 7 --ciudad TU_CIUDAD")
                sys.exit(1)
        with open(_info, "r", encoding="utf-8") as f:
            info = json.load(f)
        with open(_meta, "r", encoding="utf-8") as f:
            registros = json.load(f)
        index = faiss.read_index(str(_faiss))
        registros = _patch_registros_en_memoria(registros)
        _resultado = (index, registros, info)
        _INDICE_CACHE[_cache_key] = _resultado
        return _resultado

def _tokenizar(texto: str) -> List[str]:
    return re.findall(r"\w+", texto.lower())

def _faiss_search(query_expandida: str, index, registros: list, indices_validos: list, top_k: int, modelo) -> List[Tuple[int, float]]:
    """Busqueda FAISS semantica. Retorna [(idx_global, score)].
    FIX-LATENCIA: encode memoizado (mismo texto -> mismo vector). El bucle
    agentico puede pedir el mismo q_esp/q_abs/hyde en varias iteraciones; asi se
    vectoriza una sola vez por texto."""
    vec = _encode_cached(modelo, query_expandida)
    k_global = min(max(top_k * 4, 50), len(indices_validos))
    k_global = max(k_global, 1)
    scores_g, idxs_g = index.search(vec.reshape(1, -1), k_global)
    resultado = []
    
    for i, s in zip(idxs_g[0], scores_g[0]):
        if int(i) in indices_validos and i != -1:
            resultado.append((int(i), float(s)))
            
    return resultado[:top_k]
def _bm25_search(query_expandida: str, registros: list, indices_validos: list, top_k: int) -> List[Tuple[int, float]]:
    """Busqueda BM25 keyword. Retorna [(idx_global, score)]. El corpus BM25 se cachea por clave=tuple(indices_validos) para evitar reconstruir BM25Okapi desde cero en cada llamada dentro del mismo proceso. """
    try:
        from rank_bm25 import BM25Okapi
    except ImportError:
        return []
        
    cache_key = tuple(indices_validos)
    if cache_key not in _BM25_CACHE:
        corpus_textos = []
        for i in indices_validos:
            r = registros[i]
            texto_base  = r.get("texto", "")
            tags        = r.get("tags_contextuales", "")
            texto_combo = texto_base + " " + " ".join(tags) if tags else texto_base
            corpus_textos.append(_tokenizar(texto_combo))
        if not corpus_textos:
            return []
        _BM25_CACHE[cache_key] = BM25Okapi(corpus_textos)

    bm25   = _BM25_CACHE[cache_key]
    tokens = _tokenizar(query_expandida)
    scores = bm25.get_scores(tokens)
    ranked = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)
    return [(indices_validos[pos], float(sc)) for pos, sc in ranked[:top_k]
            if sc > 0]

_RRF_PESO_BM25 = 1.0  # FIX B (handoff #48): BM25 x2 -> x1. Diagnostico global $0
                      # (scripts/_probe_global_fusion.py, 24 queries GDL/Cuernavaca/
                      # Monterrey) mostro que con x2 el ruido lexico de BM25 hundia el
                      # FAISS#1 correcto fuera del Top-12 en 12/24; con x1 se rescatan
                      # 12/12 sin hundir ninguno nuevo. Reversible: volver a 2.0 restaura
                      # el comportamiento previo al fix. Ver docs/diagnostico_global_resultado_2026-07-07.md

# FRENTE 2 (handoff #91): peso BM25 POR-RAMA para el carril legal-neutro. En COMEX/
# FISCAL-SAT BM25 es el HÉROE (docs nombrados: T-MEC, Anexo 20, Código Fiscal), pero
# FAISS semántico (MiniLM) falla y con peso 1.0 el ruido FAISS hunde el doc correcto
# aguas abajo. La sonda $0 (scripts/_diag_retrieval_estres.py, Paso 5.1) demostró que
# peso 2.0 rescata Q6 (NotasNacionalesTIGIE #15->#8, entra al top-8) y mejora Q1/Q3/
# Q10 SIN hundir ninguno. Se aplica SOLO a estas ramas — NO toca el global _RRF_PESO_BM25
# (=1.0, del vial #48). Ramas viales y no listadas usan el default global. Reversible.
_RRF_PESO_BM25_POR_RAMA = {
    "COMEX":      2.0,
    "FISCAL-SAT": 2.0,
    # CONSUMIDOR / LABORAL se mantienen en el global 1.0 (validados; sin evidencia $0
    # aún para subirlos — no arriesgar su verde. Añadir aquí tras probar).
}

def _peso_bm25_para(filtro_ciudad: str) -> float:
    """Peso BM25 de la fusión RRF para una rama. Default = global (vial intacto)."""
    return _RRF_PESO_BM25_POR_RAMA.get(str(filtro_ciudad).strip().upper(), _RRF_PESO_BM25)
def _rrf_fusion_multi(listas_faiss: list, listas_bm25: list, k: int = 60,
                      peso_bm25: float = _RRF_PESO_BM25) -> List[Tuple[int, float]]:
    """ Fusion RRF ponderada sobre multiples listas de FAISS y BM25. Peso FAISS = 1x | Peso BM25 = peso_bm25 (default 1x tras FIX B). Retorna lista de (idx_global, rrf_score) ordenada desc. """
    rrf: Dict[int, float] = {}
    # FAISS: peso 1x
    for lista in listas_faiss:
        for rank, (idx, _) in enumerate(lista, start=1):
            rrf[idx] = rrf.get(idx, 0.0) + 1.0 / (k + rank)
    # BM25: peso peso_bm25 (FIX B: 1x, antes 2x)
    for lista in listas_bm25:
        for rank, (idx, _) in enumerate(lista, start=1):
            rrf[idx] = rrf.get(idx, 0.0) + peso_bm25 / (k + rank)
    return sorted(rrf.items(), key=lambda x: x[1], reverse=True)

# ===========================================================================
# JURISPRUDENCIA GATED (HANDOFF_CORPUS_2026-08-06_2 TAREA C)
# Recupera tesis/jurisprudencia de un indice SEPARADO 07-index/<RAMA>-JURISPRUDENCIA/
# y las inyecta en el pool como CRITERIO interpretativo (tipo=tesis, peso menor que ley).
# Gate: si la rama no tiene el indice -> [] (pipeline byte-identico -> vial/CDMX intactos).
# ===========================================================================
PESO_TESIS = 0.6  # peso de una tesis vs ley (=1.0) en la fusion RRF juris. Afinar con harness.
_N_TESIS_INYECTADAS = 6  # cuantas tesis se suman al pool antes del reranker (cap de tokens).
# CUOTA garantizada de tesis en el set_final (bug tesis=0, sesion 2026-08-06): el score
# RRF de una tesis (x PESO_TESIS ~= 0.02) es INCOMPARABLE con el sentinela de la ley
# (~0.9 tras ensamblado), por lo que la membresia DETERMINISTA del reranker escudo las
# aniquilaba (0 tesis en los 8 slots). Se reservan CUOTA_TESIS slots como CRITERIO.
CUOTA_TESIS = 2

_MATERIA_GENERICA = {"comun", "general", ""}

def _es_tesis_solo_laboral(materia) -> bool:
    """True si la materia de una tesis es EXCLUSIVAMENTE laboral (ruido en ramas
    fiscal/comex). Quita tokens genericos ('comun'/'general') antes de decidir, de
    modo que materia mixta relevante (p.ej. 'Administrativa, Laboral') NO cae.
    FIX #25-TAREA2: una tesis de separacion de juicios laborales rankeaba #1 en
    COMEX por tokens genericos compartidos y robaba un slot de CUOTA_TESIS. Evidencia:
    HANDOFF_FIX_GLOBAL_2026-08-08_25 §5. $0, determinista. Solo se aplica en ramas con
    indice -JURISPRUDENCIA (escudo); vial nunca llega aqui."""
    import unicodedata as _ud
    _n = lambda s: "".join(c for c in _ud.normalize("NFKD", str(s)) if not _ud.combining(c)).lower()
    toks = [_n(t).strip() for t in str(materia).replace("\r", " ").replace("\n", " ").split(",")]
    dominio = [t for t in toks if t not in _MATERIA_GENERICA]
    if not dominio:
        return False  # sin dominio util -> no arriesgar, no filtrar
    return all("laboral" in t for t in dominio)


def _recuperar_tesis_juris(filtro_ciudad: str, query_juridica: str,
                           k: int = _N_TESIS_INYECTADAS) -> list:
    """Devuelve candidatos-tesis [{rank, score, chunk, _es_tesis}] de la rama
    <FILTRO>-JURISPRUDENCIA. Gated por existencia del indice; ante cualquier fallo
    o rama sin indice devuelve [] (no rompe el pipeline principal). $0 (embeddings
    locales, sin API)."""
    filtro = str(filtro_ciudad).strip().upper()
    if not filtro:
        return []
    juris_rama = f"{filtro}-JURISPRUDENCIA"
    try:
        from router import ciudades as _ci
        _jdir = Path(str(_ci.paths_ciudad(juris_rama)["index_dir"]))
    except Exception:
        return []
    if not (_jdir / "faiss_index.bin").exists() or not (_jdir / "metadata.json").exists():
        return []  # gate: rama sin jurisprudencia (vial, CDMX, GUADALAJARA, ...)
    try:
        index_j, registros_j, info_j = cargar_indice(juris_rama)
        if not registros_j:
            return []
        modelo = _get_modelo(info_j.get("modelo_embedding", EMBEDDING_MODEL))
        # FIX #25-TAREA2: excluir tesis puramente laborales del universo de candidatos
        # ANTES de rankear (ruido en ramas fiscal/comex; robaban slots de CUOTA_TESIS).
        # Gated: solo corre en ramas con indice -JURISPRUDENCIA. Preserva materia mixta.
        # FIX 2026-09-01 (CORPORATIVO/LABORAL-JURIS): el filtro NO aplica cuando la
        # rama ES LABORAL — ahi TODAS las tesis son laborales por definicion y el
        # filtro dejaria el indice vacio (iv=[] -> return []). Sin indice
        # LABORAL-JURISPRUDENCIA este branch es inalcanzable (gate arriba), asi que
        # las ramas existentes quedan byte-identicas.
        if filtro == "LABORAL":
            iv = list(range(len(registros_j)))
        else:
            iv = [i for i, reg in enumerate(registros_j)
                  if not _es_tesis_solo_laboral(reg.get("materia", ""))]
        if not iv:
            return []
        k_pool = min(max(k * 4, 24), len(iv))
        faiss_j = _faiss_search(query_juridica, index_j, registros_j, iv, k_pool, modelo)
        bm25_j = _bm25_search(query_juridica, registros_j, iv, k_pool)
        # BM25 x2 (heroe para docs nombrados / claves de tesis), igual criterio que COMEX/FISCAL.
        rrf_j = _rrf_fusion_multi([faiss_j], [bm25_j], peso_bm25=2.0)
        salida = []
        for rank, (idx, sc) in enumerate(rrf_j[:k], start=1):
            reg = registros_j[idx]
            salida.append({
                "rank": rank,
                "score": float(sc) * PESO_TESIS,  # tesis pesa menos que ley
                "chunk": reg,
                "_es_tesis": True,
            })
        return salida
    except SystemExit:
        return []  # cargar_indice hace sys.exit si faltan archivos; nunca tumbar el request
    except Exception:
        return []


def reranker_haiku(query: str, candidatos: list, top_k: int, api_key: str, max_tokens: int = 0, _max_retries: int = 0, _silenciar_flag: bool = False, _system_prompt: str = "", _set_determinista: bool = False) -> list:
    """ Reordena los candidatos usando Claude Haiku como juez de relevancia.
    candidatos: lista de dicts {rank, score, chunk} (top-25 del RRF)
    Retorna:    lista de los top_k dicts reordenados por score Haiku.

    _max_retries=0 para la primera pasada (dentro de buscar(), no crítica porque
    la segunda pasada la corrige). _max_retries=2 para la segunda pasada en el
    loop (es la que manda los chunks al Sonnet — fallo aquí = alucinacion).

    _silenciar_flag=True (primera pasada): si falla, NO activa
    _API_DEGRADADA_FLAGS["reranker"]. La primera pasada es auxiliar — su fallo
    no debe marcar degradacion critica porque la segunda pasada (en el loop)
    la compensa. Activar el flag aqui generaba falsos positivos de degradacion.
    """
    if not api_key:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key or not candidatos:
        if _set_determinista:
            return sorted(
                candidatos,
                key=lambda x: (-float(x.get("score", 0.0) or 0.0),
                               str(x.get("chunk", {}).get("id", ""))),
            )[:top_k]
        return candidatos[:top_k]

    try:
        import anthropic
        # max_retries=0: _con_jitter_retry maneja reintentos. _max_retries ya no
        # se pasa al SDK — se conserva el param para retrocompatibilidad de firma
        # pero su semantica cambia: ahora controla cuantos reintentos jitter hace.
        client   = anthropic.Anthropic(api_key=api_key, max_retries=0)
        # max_tokens dinamico: 10 tokens por candidato + 30 de margen.
        # Con 25 candidatos = 280 tokens — suficiente para "1:10, 2:7, ..." sin truncar.
        # El caller puede sobreescribir pasando max_tokens != 0.
        _max_tok = max_tokens if max_tokens > 0 else max(200, len(candidatos) * 10 + 30)
        
        fragmentos_txt = ""
        for i, item in enumerate(candidatos, start=1):
            texto = item.get("chunk", {}).get("texto", "").replace("\n", " ").strip()
            texto = texto[:1200]
            fragmentos_txt += f"{i}: {texto}\n"
            
        def _llamar_reranker():
            return client.messages.create(
                model="claude-haiku-4-5",
                temperature=0.0,
                max_tokens=_max_tok,
                system=(_system_prompt or RR_SYSTEM_PROMPT),
                messages=[{
                    "role": "user",
                    "content": _fmt(
                        RR_USER_TEMPLATE,
                        query=query,
                        fragmentos=fragmentos_txt,
                    ),
                }],
                timeout=25.0,
            )
            
        response = _API_POOL.submit(_con_jitter_retry(_llamar_reranker)).result(timeout=30.0)
        texto_resp   = response.content[0].text.strip()
        scores_haiku: Dict[int, float] = {}
        
        # Parser robusto: re.findall captura "1:9", "1: 9", "1 : 9", "1:9\n2:8"
        # sin depender de split(",") + int() que fallaba silenciosamente cuando
        # Haiku devuelve espacios, texto previo o saltos de linea en el formato.
        for match in re.findall(r'(\d+)\s*:\s*(\d+(?:\.\d+)?)', texto_resp):
            try:
                idx_frag = int(match[0]) - 1
                score    = float(match[1])
                scores_haiku[idx_frag] = score
            except (ValueError, IndexError):
                pass
                
        # Fallback CSV: si el regex no captura nada y la respuesta es solo
        # una lista de numeros separados por comas ("10,0,0,8,0,10..."),
        # asociarlos secuencialmente a los candidatos.
        if not scores_haiku:
            partes = [p.strip() for p in texto_resp.split(',')]
            nums = []
            for p in partes:
                digitos = re.sub(r'[^\d.]', '', p)
                if digitos:
                    try:
                        nums.append(float(digitos))
                    except ValueError:
                        pass
            if nums:
                for idx_frag, score in enumerate(nums[:len(candidatos)]):
                    scores_haiku[idx_frag] = score

        # P4-C — Log estructurado cuando el parse devuelve scores vacios
        if not scores_haiku:
            import datetime as _dt
            _ts = _dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
            print(
                f"[RERANKER_WARN] {_ts} | scores_vacios=True | "
                f"n_candidatos={len(candidatos)} | "
                f"respuesta_haiku={repr(texto_resp[:120])} | "
                f"query={repr(query[:80])}"
            )
            
        reranked = []
        for i, item in enumerate(candidatos):
            sc = scores_haiku.get(i, 0.0)
            reranked.append({**item, "rerank_score": sc})

        if _set_determinista:
            # DETERMINISMO (escudo): el CONJUNTO de chunks que llega al generador
            # lo fija el score RRF (100% determinista), NO Haiku. Haiku (ruidoso
            # aun a temp=0) solo REORDENA dentro del set ya fijado, para mitigar
            # "lost in the middle". Antes, Haiku decidia la MEMBRESIA -> el set de
            # 8 chunks cambiaba entre corridas (probe: 7/8 queries COMEX flaky) y
            # el guardrail vetaba segun el sorteo. Desempates deterministas:
            # score RRF desc -> chunk id (estable entre procesos).
            def _sc_rrf(x):
                try:
                    return float(x.get("score", 0.0) or 0.0)
                except (TypeError, ValueError):
                    return 0.0
            def _cid(x):
                return str(x.get("chunk", {}).get("id", ""))
            # 1) Membresia determinista: top_k por RRF (con desempate por id).
            por_rrf = sorted(reranked, key=lambda x: (-_sc_rrf(x), _cid(x)))
            set_final = por_rrf[:top_k]
            # 2) Orden interno por Haiku (desc), desempatando de forma determinista.
            set_final.sort(key=lambda x: (-float(x.get("rerank_score", 0.0) or 0.0),
                                          -_sc_rrf(x), _cid(x)))
            for i, r in enumerate(set_final):
                r["rank"] = i + 1
            return set_final

        reranked.sort(key=lambda x: x.get("rerank_score", 0.0), reverse=True)
        for i, r in enumerate(reranked):
            r["rank"] = i + 1
            
        return reranked[:top_k]
        
    except Exception as exc:
        # Distinguir errores de red (activan flag de degradacion) de errores
        # de parsing/logica (la API esta viva, solo hubo un formato inesperado).
        if _es_error_de_red(exc):
            if not _silenciar_flag:
                _registrar_error_api("reranker", exc)
            else:
                import datetime as _dt
                _ts = _dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
                print(
                    f"[RERANKER_P1_SKIP] {_ts} | primera_pasada=True "
                    f"| error_red={type(exc).__name__}: {str(exc)[:120]} "
                    f"| flag_suprimido=True"
                )
        else:
            # Error de parsing/logica: loguear sin activar flag de degradacion
            import datetime as _dt
            _ts = _dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
            print(
                f"[RERANKER_LOGIC_ERR] {_ts} | error_parsing={type(exc).__name__}: "
                f"{str(exc)[:120]} | (API viva, no se activa fallback de red)"
            )
        if _set_determinista:
            return sorted(
                candidatos,
                key=lambda x: (-float(x.get("score", 0.0) or 0.0),
                               str(x.get("chunk", {}).get("id", ""))),
            )[:top_k]
        return candidatos[:top_k]

def evaluar_contexto_haiku(query: str, chunks: list, api_key: str, _bypass_local: bool = False) -> Dict:
    """Accion D: evaluador simplificado — solo logica local deterministica, sin llamada Haiku.
    Elimina la llamada Haiku (ahorro de 1 llamada LLM por query) y la logica rota
    donde haiku+heuristica se contradecian y forzaban retry infinito.
    _bypass_local=True: si hay chunks inyectados por el traductor juridico, forzar suficiente=True.
    """
    if _bypass_local:
        # Chunks garantizados por el traductor — el evaluador local no puede juzgar
        # terminos coloquiales que no aparecen en texto legal. Confiar en el reranker.
        return {
            "suficiente": True,
            "razon": "bypass: chunks garantizados por traductor juridico",
            "segunda_busqueda": "",
            "metodo": "bypass_traductor",
        }
    return evaluar_contexto_local(query, chunks)


def evaluar_contexto_escudo(query: str, chunks: list, api_key: str) -> Dict:
    """HANDOFF _31 §3.1b — evaluador de suficiencia NEUTRO para ramas escudo.

    Llama a Haiku con EV_SYSTEM_PROMPT_ESCUDO (sin vocabulario vial). Mismo formato
    JSON {suficiente, razon, segunda_busqueda}. FALL-CLOSED-CONTROLADO: si la llamada
    falla tras jitter-retry o sin api_key, devuelve suficiente=True con una
    segunda_busqueda genérica para que el loop pueda reintentar UNA vez (el caller
    decide); nunca lanza excepción ni produce 422 en escudo.
    Costo: +1 Haiku por iteración (~$0.001-0.002).
    """
    _fallback = {
        "suficiente": True,
        "razon": "escudo: evaluador no disponible (degradación graciosa)",
        "segunda_busqueda": _normalizar_para_match(query) + " articulo fraccion ley procedimiento requisitos",
        "metodo": "escudo_fallback",
    }
    if not chunks:
        return {
            "suficiente": False,
            "razon": "no se recuperaron fragmentos",
            "segunda_busqueda": _fallback["segunda_busqueda"],
            "metodo": "escudo_neutral",
        }
    if not api_key:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        print("[SUFICIENCIA_FALLBACK] evaluar_contexto_escudo sin api_key → suficiente=True (degradación graciosa)")
        return _fallback

    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key, max_retries=0)
        if os.environ.get("ANTHROPIC_BASE_URL"):
            client = anthropic.Anthropic(
                api_key=api_key, max_retries=0,
                base_url=os.environ.get("ANTHROPIC_BASE_URL"),
            )
        contexto_resumen = "\n".join(
            f"--- Fragmento {i} ---\n" + str(item.get("chunk", {}).get("texto", ""))[:900]
            for i, item in enumerate(chunks, start=1)
        )

        def _llamar_evaluador():
            return client.messages.create(
                model="claude-haiku-4-5",
                temperature=0.0,
                max_tokens=700,
                system=EV_SYSTEM_PROMPT_ESCUDO,
                messages=[{
                    "role": "user",
                    "content": _fmt(
                        EV_USER_TEMPLATE_ESCUDO,
                        query=query,
                        n_fragmentos=len(chunks),
                        contexto_resumen=contexto_resumen,
                    ),
                }],
                timeout=25.0,
            )

        response = _API_POOL.submit(_con_jitter_retry(_llamar_evaluador)).result(timeout=35.0)
        texto = response.content[0].text.strip()
        # Parse JSON robusto: quitar fences si vinieran, buscar el primer {...}
        texto = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto, flags=re.MULTILINE).strip()
        m = re.search(r"\{.*\}", texto, re.DOTALL)
        if m:
            try:
                data = json.loads(m.group(0))
            except json.JSONDecodeError:
                data = None
        else:
            data = None
        if data is None:
            # PARSE PARCIAL (handoff _32): si el JSON vino truncado por max_tokens,
            # extraer los campos por regex en vez de caer al fallback ciego.
            _msuf = re.search(r'"suficiente"\s*:\s*(true|false)', texto, re.I)
            if _msuf is None:
                raise ValueError(f"sin JSON ni 'suficiente' en respuesta: {texto[:120]!r}")
            _mseg = re.search(r'"segunda_busqueda"\s*:\s*"([^"]*)', texto)
            _mraz = re.search(r'"razon"\s*:\s*"([^"]*)', texto)
            data = {
                "suficiente": _msuf.group(1).lower() == "true",
                "razon": (_mraz.group(1) if _mraz else "") + " [parse_parcial]",
                "segunda_busqueda": _mseg.group(1) if _mseg else "",
            }
        suficiente = bool(data.get("suficiente", True))
        segunda = str(data.get("segunda_busqueda", "") or "").strip()
        if not suficiente and not segunda:
            segunda = _fallback["segunda_busqueda"]
        return {
            "suficiente": suficiente,
            "razon": str(data.get("razon", ""))[:300],
            "segunda_busqueda": segunda,
            "metodo": "escudo_neutral_haiku",
        }
    except Exception as exc:
        print(f"[SUFICIENCIA_FALLBACK] evaluar_contexto_escudo falló ({type(exc).__name__}: {str(exc)[:120]}) → suficiente=True + 1 reintento genérico")
        return _fallback

def evaluar_contexto_local(query: str, chunks: list) -> Dict:
    """ Evaluador deterministico para que el loop no dependa de una API key.
    Accion D: si score_ok=True (reranker confirmo evidencia fuerte), retornar
    suficiente=True directamente sin chequear strings de consecuencia.
    El reranker es la fuente de verdad mas confiable sobre relevancia. """
    if not chunks:
        return {
            "suficiente": False,
            "razon": "no se recuperaron fragmentos",
            "segunda_busqueda": "",
            "metodo": "heuristica_local",
        }
        
    terminos = _terminos_consulta(query)
    textos = " ".join(
        _normalizar_para_match(
            item.get("chunk", {}).get("texto", "") + " " + 
            item.get("chunk", {}).get("contexto_global", "") + " " + 
            " ".join(item.get("chunk", {}).get("tags_contextuales", []))
        ) for item in chunks[:8]
    ).strip()[:3000]
    
    hits = {t for t in terminos if t in textos}
    articulos = set()
    mejores_scores: List[float] = []
    
    for item in chunks:
        reg = item.get("chunk", {})
        if reg.get("articulo"):
            articulos.add(str(reg["articulo"]))
        sc_raw = item.get("rerank_score", "")
        try:
            mejores_scores.append(float(sc_raw))
        except (TypeError, ValueError):
            pass
            
    cobertura = len(hits) / max(len(terminos), 1)
    score_ok = bool(mejores_scores and max(mejores_scores) >= MIN_RERANK_SCORE)

    # Accion D: si el reranker confirmo evidencia fuerte, confiar en el directamente.
    # No tiene sentido buscar strings de consecuencia — el reranker ya opero sobre
    # la query juridica traducida y califico la relevancia con criterio semantico.
    if score_ok:
        # FIX #1 (Jun 2026) — SANCION-LINE GATE. El reranker puede confirmar el
        # ARTICULO decisivo con score alto pero el chunk recuperado puede venir
        # MUTILADO, sin su linea de sancion contigua (caso Q5: la prohibicion del
        # Art.7-III llego sin la linea de monto L475). Declarar "suficiente" a
        # ciegas produce el falso-verde que el evaluador venia dando. Solucion:
        # si la pregunta implica claramente una multa/consecuencia y NINGUN chunk
        # del contexto contiene lenguaje de sancion, pedir una segunda busqueda
        # dirigida a la sancion en vez de aprobar. Las preguntas de REGLA PURA
        # (preferencia / derecho de paso) NO traen palabra de sancion y por tanto
        # no disparan el gate (requiere_sancion=False -> pasa intacto).
        _q_n_f1 = _normalizar_para_match(query)
        _requiere_sancion_f1 = bool(re.search(
            r"\b(multa|sancion|cuanto|uma|salario|corralon|deposito|remision|"
            r"puntos?|arresto|me toca|me pueden|me van a|me cobran|me sancionan)\b",
            _q_n_f1,
        ))
        _tiene_linea_sancion_f1 = bool(_PAT_LINEA_SANCION.search(textos))
        if _requiere_sancion_f1 and not _tiene_linea_sancion_f1:
            return {
                "suficiente":           False,
                "razon":                "articulo confirmado por reranker pero falta la linea de sancion contigua (chunk mutilado)",
                "segunda_busqueda":     _q_n_f1 + " sancion multa uma monto importe dias arresto puntos",
                "metodo":               "heuristica_local",
                "cobertura":            round(cobertura, 3),
                "articulos_detectados": sorted(articulos),
            }
        return {
            "suficiente":           True,
            "razon":                "reranker confirmo evidencia fuerte",
            "segunda_busqueda":     "",
            "metodo":               "heuristica_local",
            "cobertura":            round(cobertura, 3),
            "articulos_detectados": sorted(articulos),
        }
    
    # Sin score_ok: aplicar heuristicas de respaldo para detectar brechas reales
    razones = []
    segunda = ""
    
    if len(chunks) < MIN_EVIDENCE_CHUNKS:
        razones.append("menos de dos fragmentos utiles")
    if cobertura < 0.18:
        razones.append("baja coincidencia entre consulta y contexto")
    if mejores_scores:  # hay scores pero ninguno >= MIN_RERANK_SCORE
        razones.append("reranker no encontro evidencia fuerte")
    
    # Detecta si la pregunta requiere cifras o plazos
    requiere_numero = bool(re.search(
        r"\b(cuanto|cuantos|dias|horas|minutos|multa|salario|uma|porcentaje|0.\d+|\d+)\b",
        _normalizar_para_match(query),
    ))
    evidencia_numerica = bool(re.search(r"\b\d+(.\d+)?\b", textos))
    
    # Detecta si la pregunta implica deposito/corralon
    requiere_corralon = any(t in _normalizar_para_match(query) for t in ("corralon", "deposito", "grua", "arrastre", "remision"))
    evidencia_corralon = any(t in textos for t in ("deposito", "arrastre", "remision", "inmoviliz"))

    # -----------------------------------------------------------------------
    # PROP 4 — Pregunta de "regla pura" (preferencia / derecho de paso).
    # Q5 ("no le di el paso a un peaton sin semaforo") es una consulta sobre
    # REGLAS de preferencia, no sobre una multa concreta al usuario. El
    # evaluador exigia cifras+plazos (requiere_numero) y declaraba insuficiente
    # aunque el contexto contuviera la regla correcta (Art.6/10). Solucion:
    # detectar preguntas de regla pura y, si el contexto las cubre semanticamente,
    # NO exigir evidencia numerica para declararlas suficientes.
    _q_norm_p4 = _normalizar_para_match(query)
    _PAT_REGLA_PURA = re.compile(
        r"\b(preferencia|preferente|derecho de paso|quien (tiene|pasa)|"
        r"ceder el paso|dar(le)? el paso|prioridad|paso a)\b"
    )
    _es_regla_pura = bool(_PAT_REGLA_PURA.search(_q_norm_p4))
    _evidencia_regla = any(
        t in textos for t in ("preferencia", "preferente", "prioridad", "paso", "ceder")
    )
    _regla_pura_cubierta = _es_regla_pura and _evidencia_regla

    if requiere_numero and not evidencia_numerica and not _regla_pura_cubierta:
        razones.append("la pregunta requiere cifras o plazos y el contexto no los muestra")
    if requiere_corralon and not evidencia_corralon:
        razones.append("la pregunta requiere deposito/corralon/remision y el contexto no lo muestra")
        segunda = _normalizar_para_match(query) + " deposito remision arrastre corralon inmovilizador"
    # PROP 4 — si es regla pura cubierta, el reranker bajo no debe bloquear:
    # la regla de preferencia no produce score numerico fuerte pero ES la respuesta.
    if _regla_pura_cubierta and "reranker no encontro evidencia fuerte" in razones:
        razones.remove("reranker no encontro evidencia fuerte")
    if not segunda:
        segunda = (
            _normalizar_para_match(query) +
            " sancion multa agravante retencion excepcion procedimiento"
        )
        
    suficiente = len(razones) == 0
    razon = "; ".join(razones) if razones else "evidencia minima suficiente"
    
    return {
        "suficiente":           suficiente,
        "razon":                razon,
        "segunda_busqueda":     segunda,
        "metodo":               "heuristica_local",
        "cobertura":            round(cobertura, 3),
        "articulos_detectados": sorted(articulos),
    }

def buscar(query: str, top_k: int = TOP_K_DEFAULT, filtro_ciudad: str = "", texto_completo: bool = False, verbose: bool = True, api_key: str = "", usuario_nivel: str = "publico", _query_override: Optional[str] = None, _registros_precargados: Optional[list] = None, _query_juridica_precalculada: Optional[str] = None, _skip_reranker: bool = False, _es_escudo: bool = False) -> list:
    """ Pipeline de recuperacion completo: Step-Back QE -> FAISS+BM25 doble -> RRF Fusion -> Reranker Haiku.
    _skip_reranker=True: devuelve top-K por RRF puro sin llamar a Haiku. Usar cuando el caller
    (buscar_con_evaluacion) va a ejecutar su propio reranker sobre el pool expandido — evita
    el doble reranker (primera pasada en buscar + segunda pasada en el loop)."""
    try:
        import faiss
        from sentence_transformers import SentenceTransformer
    except ImportError:
        print("[ERROR] Faltan dependencias.")
        sys.exit(1)

    if _registros_precargados is not None:
        index, registros, info = _registros_precargados
    else:
        index, registros, info = cargar_indice(filtro_ciudad)
        
    modelo_nombre = info.get("modelo_embedding", EMBEDDING_MODEL)

    _ALIAS_CIUDAD = {
        "CIUDAD DE MEXICO": "CDMX",
        "CIUDAD DE MÉXICO": "CDMX",
        "CDMX": "CDMX",
    }
    if filtro_ciudad:
        filtro_ciudad = _ALIAS_CIUDAD.get(filtro_ciudad.strip().upper(), filtro_ciudad.strip().upper())

    filtro = filtro_ciudad.strip().upper() if filtro_ciudad else ""

    _RBAC_NIVELES: Dict[str, set] = {
        "publico":      {"publico", "interno", ""},
        "interno":      {"publico", "interno", ""},
        "restringido":  {"publico", "interno", "restringido", "confidencial", ""},
    }
    _niveles_permitidos = _RBAC_NIVELES.get(usuario_nivel, {"publico", "interno", ""})

    indices_validos = [
        i for i, r in enumerate(registros)
        if (not filtro or r.get("ciudad", "").strip().upper() == filtro)
        and r.get("sensitivity", "interno") in _niveles_permitidos
    ]
    
    if not indices_validos:
        ciudades = sorted(set(r.get("ciudad", "") for r in registros))
        print(f"[BUSCAR] filtro='{filtro}' no encontro indices. Ciudades en corpus: {ciudades}")
        if filtro:
            print(f"[BUSCAR] Reintentando sin filtro de ciudad...")
            indices_validos = [
                i for i, r in enumerate(registros)
                if r.get("sensitivity", "interno") in _niveles_permitidos
            ]
        if not indices_validos:
            return []

    if _query_override:
        query_juridica = _query_override
        q_esp = query_juridica
        q_abs = query_juridica
        doc_hyde = query_juridica
        metodo_qe = "dirigida"
    elif _es_escudo:
        # Escudo Legal: FAISS+BM25 directos sobre el query (ya traducido neutro por
        # el caller). SIN step-back/HyDE viales. La sonda $0 confirmó que esta ruta
        # recupera los artículos correctos (Art.68 LFT top-1).
        query_juridica = _query_juridica_precalculada or query
        q_esp = query_juridica
        q_abs = query_juridica
        doc_hyde = query_juridica
        metodo_qe = "escudo_directo"
    else:
        query_juridica = _query_juridica_precalculada or _traducir_query_a_juridico(query, api_key)

        FASE8_ACTIVA = True
        _qj = query_juridica
        if FASE8_ACTIVA:
            # PASO 1 — Paralizar step_back y HyDE: ambas llaman Haiku con el
            # mismo query juridico y son completamente independientes entre si.
            # Correrlas en paralelo con el _API_POOL ya existente ahorra 1-2s.
            _fut_sb   = _API_POOL.submit(generar_queries_step_back, _qj, api_key)
            _fut_hyde = _API_POOL.submit(_generar_documento_hyde, _qj, api_key)

            # Recoger step_back
            try:
                q_esp, q_abs, metodo_qe = _fut_sb.result(timeout=25.0)
            except Exception:
                _q_esp, _q_abs = _expandir_query_fallback(_qj)
                q_esp, q_abs, metodo_qe = _q_esp, _q_abs, "fallback_estatico"

            # Recoger HyDE (ya estara listo o casi listo)
            try:
                doc_hyde = _fut_hyde.result(timeout=25.0)
            except Exception:
                doc_hyde = query_juridica
        else:
            q_esp, q_abs = _expandir_query_fallback(_qj)
            doc_hyde     = _qj
            metodo_qe    = "fallback_estatico[FASE8_OFF]"

    modelo = _get_modelo(modelo_nombre)

    if verbose:
        sep = "=" * ANCHO_TEXTO
        print(sep)
        print("  BUSQUEDA RAG - Paso Cero  [Trad.Juridica + Step-Back + HyDE + Loop]")
        print(f"  Indice   : {FAISS_BIN.name} ({info.get('total_vectores', '?')} vectores)")
        print(f"  Ciudad   : {filtro or '(todas)'}")
        print(f"  Top-K    : {top_k}  |  Pool reranker: {RERANKER_POOL}")
        print(f"  QE       : {metodo_qe}")
        if query_juridica != query:
            print(f"  Traducida: \"{query_juridica[:80]}\"")
        if metodo_qe in ("step_back", "dirigida"):
            print(f"  Especif  : {q_esp[:80]}")
            print(f"  Abstracta: {q_abs[:80]}")
        else:
            print(f"  Consulta : \"{query[:80]}\"")
        print(sep)

    esp_terms  = [q_esp]
    abs_terms  = [q_abs]
    k_pool     = RERANKER_POOL * 3

    faiss_esp  = _faiss_search(q_esp,     index, registros, indices_validos, k_pool, modelo)
    bm25_esp   = _bm25_search(q_esp,      registros, indices_validos, k_pool)
    faiss_abs  = _faiss_search(q_abs,     index, registros, indices_validos, k_pool, modelo)
    bm25_abs   = _bm25_search(q_abs,      registros, indices_validos, k_pool)
    faiss_hyde = _faiss_search(doc_hyde,  index, registros, indices_validos, k_pool, modelo)

    # HyPE (capa aditiva): las preguntas HyPE son COLOQUIALES -> alinean mejor con
    # la query ORIGINAL del usuario (coloquial) que con la traduccion juridica.
    # Se busca con `query` cruda + q_abs y se suman como listas FAISS extra al RRF.
    # Gated: si la rama no tiene hype_index.bin -> [] (pipeline identico al anterior).
    try:
        from router import ciudades as _ci
        _hype_idx_dir = Path(str(_ci.paths_ciudad(filtro_ciudad)["index_dir"]))
    except Exception:
        _hype_idx_dir = INDEX_DIR
    hype_orig = _hype_faiss_search(query, _hype_idx_dir, registros, indices_validos, k_pool, modelo)
    hype_abs  = _hype_faiss_search(q_abs, _hype_idx_dir, registros, indices_validos, k_pool, modelo)
    _listas_faiss = [faiss_esp, faiss_abs, faiss_hyde]
    if hype_orig:
        _listas_faiss.append(hype_orig)
    if hype_abs:
        _listas_faiss.append(hype_abs)
    if verbose and (hype_orig or hype_abs):
        print(f"  [HyPE]   +{len(hype_orig)}/{len(hype_abs)} chunks (query cruda/abstracta) al RRF")

    # BOOST POR DOCUMENTO NOMBRADO (handoff #11, Opción 1). El abogado nombra la
    # ley ("Ley del IVA", "Código Fiscal") pero los SATURADORES (RMF/LFD/RGCE)
    # aplastan la ley específica en el top-K. Solución determinista, $0: buscar
    # FAISS+BM25 RESTRINGIDO a los chunks de los docs nombrados y sumar esas
    # listas al MISMO RRF -> los chunks del doc nombrado ganan rank alto en la
    # lista restringida y suben en la fusión. Aditivo y reversible.
    # Gate seguro: solo FISCAL-SAT/COMEX tienen mapa -> otras ramas (vial) ->
    # docs_boost vacío -> no se toca nada (pipeline byte-identico, AGENTS.md #1).
    _listas_bm25 = [bm25_esp, bm25_abs]
    _docnom = None
    try:
        from router import documentos_nombrados as _docnom
        _docs_boost = _docnom.detectar_docs_nombrados(query, filtro)
    except Exception:
        _docs_boost = set()
    if _docs_boost and _docnom is not None:
        _idx_boost = [i for i in indices_validos
                      if _docnom.doc_coincide(registros[i].get("documento", ""), _docs_boost)]
        if _idx_boost:
            faiss_boost_esp = _faiss_search(q_esp, index, registros, _idx_boost, k_pool, modelo)
            faiss_boost_jur = _faiss_search(query_juridica, index, registros, _idx_boost, k_pool, modelo)
            bm25_boost_esp  = _bm25_search(q_esp,          registros, _idx_boost, k_pool)
            bm25_boost_jur  = _bm25_search(query_juridica, registros, _idx_boost, k_pool)
            for _l in (faiss_boost_esp, faiss_boost_jur):
                if _l:
                    _listas_faiss.append(_l)
            for _l in (bm25_boost_esp, bm25_boost_jur):
                if _l:
                    _listas_bm25.append(_l)
            if verbose:
                print(f"  [BOOST-DOC] detectados={sorted(_docs_boost)} -> {len(_idx_boost)} chunks priorizados "
                      f"(+{sum(1 for _l in (faiss_boost_esp,faiss_boost_jur) if _l)} FAISS / "
                      f"+{sum(1 for _l in (bm25_boost_esp,bm25_boost_jur) if _l)} BM25 listas al RRF)")
        elif verbose:
            print(f"  [BOOST-DOC] detectados={sorted(_docs_boost)} pero 0 chunks en la rama -> sin efecto")

    rrf_fusionado = _rrf_fusion_multi(
        listas_faiss=_listas_faiss,
        listas_bm25=_listas_bm25,
        peso_bm25=_peso_bm25_para(filtro_ciudad),  # FRENTE 2 #91: 2.0 en COMEX/FISCAL, 1.0 (global) en vial
    )

    candidatos = []
    for idx, rrf_score in rrf_fusionado[:RERANKER_POOL]:
        candidatos.append({
            "rank":  len(candidatos) + 1,
            "score": rrf_score,
            "chunk": registros[idx],
        })

    if verbose:
        print(f"  Pool RRF : {len(candidatos)} candidatos -> reranker Haiku")

    # CAMBIO A: si el caller activa _skip_reranker, devolvemos RRF top-K sin llamar
    # a Haiku. El loop en buscar_con_evaluacion hará su propio reranker sobre el pool
    # expandido — así eliminamos el doble reranker (8-9k tokens × N iteraciones).
    if _skip_reranker:
        resultados = candidatos[:top_k]
        for i, r in enumerate(resultados):
            r["rank"] = i + 1
        if verbose:
            print(f"  Reranker : OMITIDO (_skip_reranker=True) — top-{len(resultados)} por RRF")
    else:
        resultados = reranker_haiku(query, candidatos, top_k, api_key)

    if verbose and not _skip_reranker:
        print(f"  Reranker : top-{len(resultados)} seleccionados")
        for item in resultados:
            rank     = item.get("rank", "?")
            rr_sc    = item.get("rerank_score", "")
            reg      = item.get("chunk", {})
            nchk     = reg.get("num_chunk", "?")
            total    = reg.get("total_chunks", "?")
            ciudad_chunk = reg.get("ciudad", "")[:6]
            rr_str   = f"{rr_sc:.1f}" if rr_sc != "" else "?"
            print(f"\n  [{rank}] Haiku={rr_str}/10  chunk={nchk}/{total}  ciudad={ciudad_chunk}")
            texto = reg.get("texto", "")
            lineas = textwrap.fill(
                texto[:350],
                width=ANCHO_TEXTO,
                initial_indent="      ",
                subsequent_indent="      ",
            ).splitlines()
            print("\n".join(lineas[:5]))
            if len(texto.splitlines()) > 5:
                print(f"      [... +{len(texto.splitlines())-5} lineas]")
        print("  " + "-" * (ANCHO_TEXTO - 2))
        print(f"  Busqueda completada: {len(resultados)} resultado(s)")

    return resultados

def _fusionar_chunks_sin_duplicados(items: list) -> list:
    ids_vistos: set = set()
    pool = []
    for item in items:
        cid = item.get("chunk", {}).get("id", "")
        if cid and cid in ids_vistos:
            continue
        if cid:
            ids_vistos.add(cid)
        pool.append(item)
    return pool

def _inyectar_vecinos(chunks_recuperados: list, registros: list, ventana: int = 1, top_n: int = 60) -> list:
    """ Parent Document Retriever completo: recupera TODOS los chunks del mismo articulo, sin importar en cuantos fragmentos se haya dividido. 
    Estrategia en dos niveles (costo CERO — lookups locales):
      Nivel 1: hermanos de articulo — todos los chunks con mismo (doc, articulo).
      Nivel 2: vecinos de posicion — chunks en num_chunk ± ventana.
    """
    # Construir indice por (doc, articulo)
    art_doc_index: Dict[Tuple, List] = {}
    for reg in registros:
        doc = reg.get("documento", "")
        art = reg.get("articulo", "")
        if doc or art:
            clave = (str(doc), str(art))
            art_doc_index.setdefault(clave, []).append(reg)

    # Construir indice por (doc, num_chunk)
    doc_num_index: Dict[Tuple, Any] = {}
    for reg in registros:
        doc = reg.get("documento", "")
        num = reg.get("num_chunk", None)
        if num is not None:
            doc_num_index[(str(doc), str(num))] = reg

    item_base = chunks_recuperados[:top_n]
    ids_vistos = set(
    item.get("chunk", {}).get("id", "") for item in chunks_recuperados
    )
    expandidos = list(chunks_recuperados)

    for item in item_base:
        reg = item.get("chunk", {})
        doc = str(reg.get("documento", ""))
        art = str(reg.get("articulo", ""))
        num = reg.get("num_chunk", None)

        # Nivel 1: hermanos del mismo articulo
        hermanos = art_doc_index.get((doc, art), [])
        for hermano in hermanos:
            rid = hermano.get("id", "")
            if rid and rid not in ids_vistos:
                ids_vistos.add(rid)
                expandidos.append({
                    "rank":         0,
                    "score":        item.get("score", 1) * 0.9,
                    "chunk":        hermano,
                    "_hermano_art": art,
                    "_hermano_doc": doc,
                })

        # Nivel 2: vecinos posicionales (fallback si articulo vacio)
        if num is not None and not art:
            try:
                num_int = int(num)
                for delta in range(1, ventana + 1):
                    for vecino_num in (num_int - delta, num_int + delta):
                        vecino = doc_num_index.get((doc, str(vecino_num)))
                        if vecino:
                            rid = vecino.get("id", "")
                            if rid and rid not in ids_vistos:
                                ids_vistos.add(rid)
                                expandidos.append({
                                    "rank":      0,
                                    "score":     item.get("score", 1) * 0.9,
                                    "chunk":     vecino,
                                    "_vecino_de": reg.get("id", ""),
                                    "_delta":    delta,
                                })
            except (ValueError, TypeError):
                pass

    return expandidos

def _ensamblar_contexto_articulo(chunks: list, registros: list) -> list:
    """ Accion B — Ensamble por articulo desde el indice completo, no solo el pool.
    Cuando un articulo aparece en el pool, busca TODOS sus chunks en `registros`
    (indice completo), los une y reemplaza el item del pool por el articulo completo.
    Esto resuelve el problema de los 5000 chars de distancia: si FAISS trajo el chunk
    de la infraccion pero no el de la sancion, el ensamblador los une de todas formas
    porque busca en el indice, no en el pool.

    FRACCION-AWARE: si el chunk disparador tiene una fraccion detectada (campo
    'fraccion' no vacio), esa fraccion se presenta PRIMERA en el ensamble con un
    separador claro, y el resto de chunks del articulo van despues. Esto permite
    al LLM identificar la fraccion exacta sin hardcodear reglas por articulo.
    """
    # Construir indice completo (doc, art) -> todos los chunks del indice
    full_index: Dict[Tuple, list] = {}
    for reg in registros:
        doc = reg.get("documento", "")
        art = reg.get("articulo", "")
        if art:
            full_index.setdefault((str(doc), str(art)), []).append(reg)

    ensamblados:    list = []
    ids_procesados: set  = set()

    for item in chunks:
        cid = item.get("chunk", {}).get("id", "")
        if cid in ids_procesados:
            continue
        ids_procesados.add(cid)

        reg = item.get("chunk", {})
        doc = reg.get("documento", "")
        art = reg.get("articulo", "")
        fraccion_disparadora = str(reg.get("fraccion", "")).strip()

        if art:
            # Recuperar TODOS los chunks del articulo desde el indice completo
            todos_del_art = full_index.get((str(doc), str(art)), [])
            if not todos_del_art:
                todos_del_art = [reg]

            # Ordenar por num_chunk para preservar orden logico del articulo
            todos_ord = sorted(todos_del_art, key=lambda x: x.get("num_chunk", 0))

            # FRACCION-AWARE: si el chunk disparador tiene fraccion, ponerlo primero
            if fraccion_disparadora:
                # Separar: el chunk disparador va primero, el resto despues
                disparador = [h for h in todos_ord if h.get("id", "") == cid]
                resto = [h for h in todos_ord if h.get("id", "") != cid]
                reordenados = disparador + resto
                textos_ensamble = (
                    [f"[Frac: {fraccion_disparadora}] " + (disparador[0].get("texto", "") if disparador else "")]
                    + [h.get("texto", "") for h in resto]
                ) if disparador else [h.get("texto", "") for h in todos_ord]
            else:
                reordenados = todos_ord
                textos_ensamble = [h.get("texto", "") for h in reordenados]

            # Marcar todos los IDs del articulo como procesados para no duplicar
            for h in todos_ord:
                hid = h.get("id", "")
                if hid:
                    ids_procesados.add(hid)
        else:
            textos_ensamble = [reg.get("texto", "")]

        texto_ensamblado = "\n".join(t for t in textos_ensamble if t)[:6000]
        chunk_fusionado  = {**reg, "texto": texto_ensamblado,
                            "_ensamblado": True, "_n_partes": len(textos_ensamble),
                            "_frac_prioritaria": fraccion_disparadora}
        # Propagar flag _inyectado_keyword si existia en el item original
        new_item = {**item, "chunk": chunk_fusionado}
        if item.get("_inyectado_keyword"):
            new_item["_inyectado_keyword"] = item["_inyectado_keyword"]
        # FIX C: propagar tambien _semilla_directa
        if item.get("_semilla_directa"):
            new_item["_semilla_directa"] = item["_semilla_directa"]
        ensamblados.append(new_item)

    return ensamblados

def _expandir_con_relacionados(chunks_recuperados: list, registros: list, top_expansion: int = 1) -> list:
    """ Enriquece el pool de resultados con artículos cruzados SIN llamar a ningún LLM. """
    art_index: Dict[str, list] = {}
    for reg in registros:
        art = str(reg.get("articulo", "")).strip()
        if art:
            art_index.setdefault(art, []).append(reg)

    ids_vistos = set(
        item.get("chunk", {}).get("id", "") for item in chunks_recuperados
    )
    expandidos  = list(chunks_recuperados)
    relacionados: set = set()

    for item in chunks_recuperados[:top_expansion]:
        art_num    = str(item.get("chunk", {}).get("articulo", "")).strip()
        candidatos = art_index.get(art_num, [])
        for reg_rel in candidatos:
            lista_rel = reg_rel.get(
                "articulos_relacionados_v2",
                reg_rel.get("articulos_relacionados", [])
            )
            for art_rel in lista_rel:
                if str(art_rel) and str(art_rel) != art_num:
                    relacionados.add(str(art_rel))

    agregados = 0
    for art_num in relacionados:
        for reg_rel in art_index.get(art_num, []):
            rid = reg_rel.get("id", "")
            if rid and rid not in ids_vistos:
                ids_vistos.add(rid)
                score_derivado = 0.85 * (
                    chunks_recuperados[0].get("score", 1) if chunks_recuperados else 1
                )
                expandidos.append({
                    "rank":            0,
                    "score":           score_derivado,
                    "chunk":           reg_rel,
                    "_expandido_desde": art_num if art_num else "?",
                })
                agregados += 1

    return expandidos

def _construir_grafo_cruzado(registros: list) -> Dict[str, set]:
    """ P4-A - Grafo automatico de referencias cruzadas entre articulos.
    Escanea el texto de cada chunk del reglamento buscando patrones del tipo:
      'conforme al articulo 44', 'vease articulo 62', 'articulo 67 fraccion'
    y construye un grafo {art_origen: {art_citado, ...}} estricta y
    exclusivamente a partir del texto indexado, sin semillas estaticas.

    El resultado se cachea por numero de registros (una construccion por sesion).
    """
    cache_key = str(len(registros))
    if cache_key in _GRAFO_CRUZADO_CACHE:
        return _GRAFO_CRUZADO_CACHE[cache_key]

    patron = re.compile(
        r"(?:art[íi]culo|art\.)\s*(\d+)",
        re.IGNORECASE,
    )
    grafo: Dict[str, set] = {}

    for reg in registros:
        art_origen = str(reg.get("articulo", "")).strip()
        if not art_origen:
            continue
        texto = (
            reg.get("texto", "") + " " +
            reg.get("contexto_global", "") + " " +
            " ".join(reg.get("tags_contextuales", []))
        )
        arts_citados = set(patron.findall(texto))
        arts_citados.discard(art_origen)
        if arts_citados:
            grafo.setdefault(art_origen, set()).update(arts_citados)

    _GRAFO_CRUZADO_CACHE[cache_key] = grafo
    return grafo
def _inyectar_cruzados_obligatorios(pool: list, registros: list) -> list:
    """ Fase 5.4 - Metadatos Cruzados / Contextual RAG. """
    grafo = _construir_grafo_cruzado(registros)
    for art_det, arts_vinc in _ARCOS_ESTATICOS.items():
        grafo.setdefault(art_det, set()).update(arts_vinc)

    art_index: Dict[str, list] = {}
    art_fracc_index: Dict[Tuple, list] = {}
    for reg in registros:
        art  = str(reg.get("articulo", "")).strip()
        fracc = str(reg.get("fraccion", "")).strip().upper()
        if art:
            art_index.setdefault(art, []).append(reg)
            art_fracc_index.setdefault((art, fracc), []).append(reg)

    arts_en_pool = set(
        str(item.get("chunk", {}).get("articulo", "")).strip()
        for item in pool
    )
    ids_vistos = set(
        item.get("chunk", {}).get("id", "") for item in pool
    )
    ampliados = list(pool)
    
    for art_detonador, arts_vinculados in grafo.items():
        if art_detonador not in arts_en_pool:
            continue
        for art_vinculado in arts_vinculados:
            if art_vinculado in arts_en_pool:
                continue
            for reg in art_index.get(art_vinculado, []):
                rid = reg.get("id", "")
                if rid and rid not in ids_vistos:
                    ids_vistos.add(rid)
                    ampliados.append({
                        "rank":           0,
                        "score":          0.9,
                        "chunk":          reg,
                        "_cruzado_desde": art_detonador,
                        "_cruzado_art":   art_vinculado,
                    })
            # Tambien inyectar Fraccion IV si existe
            for reg in art_fracc_index.get((art_vinculado, "IV"), []):
                rid = reg.get("id", "")
                if rid and rid not in ids_vistos:
                    ids_vistos.add(rid)
                    ampliados.append({
                        "rank":           0,
                        "score":          0.9,
                        "chunk":          reg,
                        "_cruzado_desde": art_detonador,
                        "_cruzado_art":   art_vinculado,
                    })

    return ampliados

def _agregar_contexto_relacionados_v2(chunks_finales: list, registros: list, max_extra: int = 3) -> list:
    """ Fase 5.4 — Inyeccion directa de articulos_relacionados_v2 al contexto LLM.
    max_extra = 3: limite protector para evitar que articulos relacionados inunden
    el contexto y empujen evidencia relevante al centro (Lost in the Middle).
    Si se necesita inyectar todos sin limite, pasar max_extra = 0.

    DIFERENCIA con _expandir_con_relacionados:
      - Esa funcion actua sobre el POOL antes del reranker (ampliar candidatos).
      - Esta funcion actua sobre los chunks FINALES ya seleccionados y garantiza
        que el texto de cada articulo vinculado llegue al LLM aunque el reranker
        lo haya descartado durante la expansion.

    Lee articulos_relacionados_v2 de cada chunk final, busca su texto en
    el indice y lo agrega como items adicionales (marcados _relacionado_v2=True).
    """
    art_index: Dict[str, list] = {}
    for reg in registros:
        art = str(reg.get("articulo", "")).strip()
        if art:
            art_index.setdefault(art, []).append(reg)

    ids_vistos = set(item.get("chunk", {}).get("id", "") for item in chunks_finales)
    relacionados_a_inyectar: List[Dict] = []
    relacionados_vistos: set = set()

    for item in chunks_finales:
        reg = item.get("chunk", {})
        # Leer campo v2; si no existe, caer al campo viejo como fallback
        arts_v2 = reg.get(
            "articulos_relacionados_v2",
            reg.get("articulos_relacionados", [])
        )
        for art_rel in arts_v2:
            art_str = str(art_rel).strip()
            if not art_str or art_str in relacionados_vistos:
                continue
            relacionados_vistos.add(art_str)
            for reg_rel in art_index.get(art_str, []):
                rid = reg_rel.get("id", "")
                if rid and rid not in ids_vistos:
                    ids_vistos.add(rid)
                    relacionados_a_inyectar.append({
                        "rank":            0,
                        "score":           0.80,
                        "rerank_score":    5.0,
                        "chunk":           reg_rel,
                        "_relacionado_v2": True,
                        "_art_origen":     str(reg.get("articulo", "")),
                    })
    # Limite protector: max_extra > 0 recorta, 0 = sin limite
    if max_extra > 0:
        relacionados_a_inyectar = relacionados_a_inyectar[:max_extra]

    return chunks_finales + relacionados_a_inyectar

# ---------------------------------------------------------------------------
# FIX C — Semillas directas: parsea articulos de la query juridica y los
# inyecta como chunks garantizados antes del reranker.
# Problema que resuelve: el traductor ya sabe el articulo exacto (ej. "articulo
# 44 fraccion I") pero el embedding MiniLM no cierra la brecha semantica y
# FAISS trae el articulo equivocado. Con Fix C, si el traductor menciona el
# articulo, ese articulo llega si o si al contexto del LLM.
# ---------------------------------------------------------------------------
import re as _re_fixc
_PATRON_ARTICULO_FIXC = _re_fixc.compile(r'art[ií]culo\s+(\d+)', _re_fixc.IGNORECASE)

# Mapa determinístico: keywords del query ORIGINAL del usuario -> articulos garantizados.
# Corre ANTES de Haiku y es inmune a variaciones en el output del LLM.
# Cada entrada: (patron_regex_sobre_query_normalizado, [lista_articulos]).
_KEYWORDS_A_ARTICULOS_RAW: list = [
    # Licencia de conducir
    (r'\b(licencia|sin\s+licencia|no\s+(traigo|tengo)\s+licencia|sin\s+carnet)\b', ['44', '67']),
    # Placas foraneas / de fuera
    # PROP C: .{0,25} entre "plac..." y "de fuera" tolera palabras intermedias
    #         como "son", "estan", "son de" — evita el false-negative de "mis placas SON de fuera"
    (r'\b(plac[ao]s?\b.{0,25}\b(de\s+fuera|for[aá]ne[ao]s?|de\s+otro\s+estado|de\s+otra\s+entidad)|for[aá]nea|otra\s+entidad)\b', ['44', '62']),
    # PROP D: patron standalone para "de fuera / de otro estado / de otra entidad"
    #         cubre variaciones como "vengo de fuera", "el carro es de fuera", "soy de fuera"
    (r'\bde\s+(fuera|otro\s+estado|otra\s+entidad)\b', ['44', '62']),
    # Alcohol / alcoholimetro
    (r'\b(alcohol|borracho|aliento\s+alcoh[oó]lico|alcoholímetro|alcoholimetro|ebrio|etílico)\b', ['52']),
    # Corralon / deposito vehicular
    (r'\b(corral[oó]n|dep[oó]sito\s+vehicular|grúa|grua|se\s+lo\s+llev[oó]|arrastre|remis[ií][oó]n)\b', ['58', '67']),
    # Inmovilizador / araña / parquimetro con placas foraneas -> Art.33 Frac.II
    # Art.33 II: vehículos con placas foráneas en zonas de parquímetro, si no pagaron → corralón
    (r'\b(inmovilizador|araña|cepo|candado\s+en\s+(llanta|rueda)|parquímetro|parquimetro)\b', ['33', '58', '67']),
    (r'\b(plac(as?)?\s+(for[aá]ne[ao]s?|de\s+otro\s+estado|de\s+otra\s+entidad))\b.*\b(parquímetro|parquimetro|inmoviliz|araña|estacion)\b', ['33', '62']),
    # Celular / dispositivo al volante
    (r'\b(celular|whatsapp|mensaje|aud[íi]fonos|tel[eé]fono\s+al\s+volante|dispositivo)\b', ['11']),
    # Velocidad — sin carga peligrosa
    (r'\b(velocidad|l[íi]mite\s+de\s+velocidad|rapidez|qu[eé]\s+tan\s+r[aá]pido|cu[aá]nto\s+puedo\s+ir)\b', ['9']),
    # Pipa / sustancias peligrosas + velocidad
    (r'\b(pipa|sustancias\s+peligrosas|t[oó]xica[s]?|qu[íi]mico[s]?|gas)\b.*\b(velocidad|l[íi]mite|r[aá]pido|multa)\b', ['9']),
    (r'\b(velocidad|l[íi]mite)\b.*\b(pipa|peligrosa[s]?|t[oó]xica[s]?)\b', ['9']),
    # Semaforo rojo
    (r'\b(sem[aá]foro\s+(en\s+)?rojo|luz\s+roja|pasa(rse)?\s+(el\s+)?rojo|cruzar\s+en\s+rojo|cruce\s+en\s+rojo)\b', ['10']),
    # Doble fila
    (r'\b(doble\s+fila|segunda\s+fila|bloqueando\s+carril)\b', ['30']),
    # Ciclovia / carril bici
    (r'\b(ciclov[íi]a|carril\s+(bici|ciclista)|v[íi]a\s+ciclista|ciclocarril)\b', ['11']),
    # Metrobus / carril exclusivo
    (r'\b(metrob[uú]s|troleb[uú]s|RTP|BRT|carril\s+(exclusivo|preferente))\b', ['11']),
    # Cinturon
    (r'\b(cintur[oó]n|sin\s+cintur[oó]n)\b', ['38']),
    # Silla infantil / menor
    (r'\b(silla\s+(infantil|de\s+(beb[eé]|ni[nñ]o))|ni[nñ]o\s+(al\s+frente|en\s+asiento\s+delantero)|menor)\b', ['38']),
    # Mascota / animal
    (r'\b(perro|gato|mascota|animal(es)?)\b', ['38']),
    # Fotomulta / camara
    (r'\b(fotomulta|c[aá]mara|infracci[oó]n\s+por\s+c[aá]mara)\b', ['64']),
    # Pago de multa / descuento
    (r'\b(pago\s+de\s+multa|descuento\s+(en\s+)?multa|pagar\s+la\s+multa)\b', ['62']),
    # Verificacion
    (r'\b(verificaci[oó]n|holograma|sin\s+verificar)\b', ['45']),
    # Reincidencia
    (r'\b(reincidencia|reincidente)\b', ['61', '64']),
]

# Compilar patrones una sola vez
_KEYWORDS_A_ARTICULOS: list = [
    (_re_fixc.compile(pat, _re_fixc.IGNORECASE | _re_fixc.DOTALL), arts)
    for pat, arts in _KEYWORDS_A_ARTICULOS_RAW
]

def _extraer_articulos_derivados(query_raw: str, max_arts: int = 3) -> List[str]:
    """PROP 1b — Red de RESPALDO derivada del indice. Solo se usa cuando el mapa
    curado no detecta nada. Hace match por stem (prefijo, len>=6) o palabra exacta
    contra _KEYWORDS_DERIVADAS (df==1, univoco art<-kw). Cada token del query suma
    como mucho 1 articulo. Devuelve hasta max_arts articulos, priorizando los
    matches mas largos (mas especificos)."""
    if not _KEYWORDS_DERIVADAS:
        return []
    texto = _normalizar_para_match(query_raw)
    q_tokens = set(re.findall(r"[a-z]{5,}", texto))
    candidatos: List[Tuple[int, str]] = []  # (longitud_match, articulo)
    vistos_art: set = set()
    for qt in q_tokens:
        for kw, art in _KEYWORDS_DERIVADAS.items():
            # match exacto o por prefijo (stem) con minimo 6 chars compartidos
            if qt == kw:
                ok = True
            else:
                corto, largo = (kw, qt) if len(kw) <= len(qt) else (qt, kw)
                ok = len(corto) >= 6 and largo.startswith(corto)
            if ok and art not in vistos_art:
                vistos_art.add(art)
                candidatos.append((len(kw), art))
    # Mas especifico (keyword mas larga) primero
    candidatos.sort(key=lambda x: -x[0])
    return [art for _, art in candidatos[:max_arts]]


def _extraer_articulos_de_query_original(query_raw: str) -> List[str]:
    """Extrae articulos garantizados del query ORIGINAL del usuario usando mapa
    determinístico de keywords. No depende de la salida de Haiku. Retorna lista
    deduplicada en orden de primer match.

    PROP 1b: si el mapa curado Y la categoria no detectan nada (true blind spot),
    consulta la capa derivada del indice como RESPALDO. Esto elimina la ceguera
    estructural (ej. Q1 polarizado) sin tocar queries que el mapa curado ya cubre.
    """
    texto = _normalizar_para_match(query_raw)
    seen: set = set()
    result: List[str] = []
    for pat, arts in _KEYWORDS_A_ARTICULOS:
        if pat.search(texto):
            for a in arts:
                if a not in seen:
                    seen.add(a)
                    result.append(a)

    # RESPALDO derivado: solo cuando NO hubo match curado NI categoria detectada.
    if not result and not _detectar_categoria_infraccion(query_raw):
        for a in _extraer_articulos_derivados(query_raw):
            if a not in seen:
                seen.add(a)
                result.append(a)
    return result


def _extraer_articulos_de_query(query_juridica: str) -> List[str]:
    """Extrae numeros de articulo mencionados explicitamente en la query juridica.
    Retorna lista deduplicada (max 5) en orden de aparicion."""
    nums = _PATRON_ARTICULO_FIXC.findall(query_juridica)
    seen: set = set()
    result: List[str] = []
    for n in nums:
        if n not in seen:
            seen.add(n)
            result.append(n)
        if len(result) >= 5:
            break
    return result


def _inyectar_semillas_directas(arts: List[str], registros: list) -> list:
    """Recupera TODOS los chunks de los articulos dados directamente desde el
    indice completo. Los items se marcan _semilla_directa=True para que el
    pipeline los trate como evidencia garantizada (igual que _inyectado_keyword)
    y no sean eliminados por el reranker."""
    art_index: Dict[str, list] = {}
    for reg in registros:
        art = str(reg.get('articulo', '')).strip()
        if art:
            art_index.setdefault(art, []).append(reg)
    items: list = []
    for art in arts:
        for reg in art_index.get(art, []):
            items.append({
                'rank': 0,
                'score': 0.95,
                'chunk': reg,
                '_semilla_directa': True,
                '_semilla_art': art,
            })
    return items


def buscar_con_evaluacion(query: str, top_k: int = TOP_K_DEFAULT, filtro_ciudad: str = "", verbose: bool = False, api_key: str = "", max_iteraciones: int = MAX_AGENTIC_ITERATIONS) -> Tuple[list, dict]:
    """ Pipeline agéntico completo — Fase 10.2: Bucle while con Reintento Autónomo.
    Orden por iteracion:
      1. buscar() — Step-Back + HyDE + FAISS/BM25 + RRF
      2. _expandir_con_relacionados + _inyectar_cruzados_obligatorios
      3. _inyectar_vecinos
      4. _ensamblar_contexto_articulo
      5. reranker_haiku (segunda pasada sobre pool expandido)
      6. evaluar_contexto_haiku
      7. si insuficiente y quedan iteraciones: retry con segunda_busqueda
    """
    limpiar_flags_api()
    _es_escudo = str(filtro_ciudad).strip().upper() in CORPUS_ESCUDO_LEGAL
    # HANDOFF _31 §3.1a: techo de iteraciones dependiente de la rama. Escudo revive
    # el bucle agéntico (hasta 3); el carril vial conserva single-pass (1) byte-idéntico.
    if _es_escudo:
        max_iteraciones = max(1, min(int(max_iteraciones), MAX_AGENTIC_ITERATIONS_ESCUDO))
        if max_iteraciones == 1:
            max_iteraciones = MAX_AGENTIC_ITERATIONS_ESCUDO
    else:
        max_iteraciones = max(1, min(int(max_iteraciones), MAX_AGENTIC_ITERATIONS))
    top_k           = max(1, min(int(top_k), MAX_CHUNKS_LLM))

    historial:    list = []
    todos_chunks: list = []
    query_dirigida: str = ""
    intento = 0
    chunks_finales: list = []  # inicializar antes del while para que el break del CAMBIO C no cause NameError

    if _es_escudo:
        query_juridica_loop = _traducir_query_a_juridico_escudo(query, api_key)
    else:
        query_juridica_loop = _traducir_query_a_juridico(query, api_key)

    # PALANCA 2 (handoff FISCAL #4, autorizada): el retrieval de LEY en escudo usa
    # la query CRUDA (recall $0 verde 11/11), NO la traducida por Haiku. El reranker
    # sigue usando query_juridica_loop (traducida). Gateado por _es_escudo + flag;
    # el carril vial/CDMX conserva su comportamiento (usa query_juridica_loop).
    if _es_escudo and PALANCA2_LEY_CRUDA_ESCUDO:
        query_retrieval_ley = query
    else:
        query_retrieval_ley = query_juridica_loop

    # FASE 4 LABORAL (P2-slang): expandir el lenguaje ciudadano coloquial a su
    # forma canonica legal ANTES del retrieval de ley. El MiniLM no acerca
    # "me corrieron"/"aguinaldo"/"infonavit" al texto formal de la LFT; esta
    # expansion apende terminos canonicos a la query cruda. Gate seguro
    # (AGENTS.md #1): expandir_query_slang SOLO tiene mapa para rama LABORAL;
    # cualquier otra rama (vial, FISCAL-SAT, COMEX, CONSUMIDOR) recibe la query
    # SIN CAMBIOS -> pipeline byte-identico. Solo aplica al carril escudo.
    if _es_escudo:
        from router import slang_laboral as _slang
        query_retrieval_ley = _slang.expandir_query_slang(query_retrieval_ley, filtro_ciudad)
        from router import slang_corporativo as _slang_corp
        query_retrieval_ley = _slang_corp.expandir_query_slang(query_retrieval_ley, filtro_ciudad)

    # FIX C — semillas determinísticas por keyword. SOLO ruta vial: los mapas de
    # keywords->artículo y _ARTS_PRIORITARIOS son de CDMX y colisionan por número
    # con LFT/CCF/CFF. En Escudo Legal se desactivan (retrieval neutro).
    if _es_escudo:
        _arts_raw = []
        _arts_extra_haiku = []
        _arts_semilla_directa = []
    else:
        _arts_raw = _extraer_articulos_de_query_original(query)
        _arts_haiku = _extraer_articulos_de_query(query_juridica_loop)
        _seen_arts: set = set(_arts_raw)
        _arts_extra_haiku = [a for a in _arts_haiku if a not in _seen_arts]
        _arts_semilla_directa_raw = _arts_raw + _arts_extra_haiku
        _ARTS_PRIORITARIOS_LOCAL = _ARTS_PRIORITARIOS if isinstance(_ARTS_PRIORITARIOS, set) else {"33", "58", "67", "62", "64", "61", "52", "53"}
        _arts_semilla_directa = (
            [a for a in _arts_semilla_directa_raw if a in _ARTS_PRIORITARIOS_LOCAL] +
            [a for a in _arts_semilla_directa_raw if a not in _ARTS_PRIORITARIOS_LOCAL]
        )
    if verbose:
        if _arts_raw:
            print(f"  [FIX-C raw] Articulos por keywords del query original: {_arts_raw}")
        if _arts_extra_haiku:
            print(f"  [FIX-C haiku] Articulos adicionales del traductor: {_arts_extra_haiku}")
        if _arts_semilla_directa:
            print(f"  [FIX-C] Semillas combinadas: {_arts_semilla_directa}")
        
    if verbose and query_juridica_loop != query:
        print(f"  [LOOP] Query juridica para reranker: \"{query_juridica_loop[:80]}\"")

    _index, registros, _info = cargar_indice(filtro_ciudad)
    _indice_precargado = (_index, registros, _info)

    # OPCION 1 — Sub-queries paralelas por categoria (solo primera iteracion).
    # Detecta la categoria del query y genera 2-3 sub-queries especializadas
    # que cubren los distintos "hechos juridicos" de la infraccion (infraccion,
    # multa, remision). Cada sub-query corre buscar() en paralelo con _API_POOL.
    # Los resultados se fusionan al pool principal antes del reranker.
    # Costo: 0 llamadas API extra. Latencia: +0.5-1s (FAISS es local).
    # Sub-queries por categoría: SOLO ruta vial (anexan jerga corralón/placa/UMA).
    _subqueries_extra: List[str] = []
    _cat_opt1 = None
    if not _es_escudo:
        _cats_opt1 = _detectar_categoria_infraccion(query)
        _cat_opt1  = _cats_opt1[0] if _cats_opt1 else None
        if _cat_opt1:
            _arts_cat: List[str] = []
            _seen_arts_cat: set = set()
            for _c in _cats_opt1:
                for _a in _CATEGORIA_ARTICULOS.get(_c, []):
                    if _a not in _seen_arts_cat:
                        _seen_arts_cat.add(_a)
                        _arts_cat.append(_a)
            _subqueries_extra.append(f"{query} monto multa UMA sancion economica importe")
            if any(a in _arts_cat for a in ["67", "65", "66"]):
                _subqueries_extra.append(f"{query} retencion placa corralon deposito remision puntos licencia")
            if "62" in _arts_cat:
                _subqueries_extra.append(f"{query} pago multa procedimiento recuperacion descuento")

    while intento < max_iteraciones:
        intento += 1
        top_k_efectivo = min(top_k + (intento - 1) * 2, MAX_CHUNKS_LLM)

        # Busqueda principal — usa _SEARCH_POOL (no _API_POOL) para evitar deadlock.
        # buscar() internamente lanza step_back+hyde al _API_POOL; si usaramos _API_POOL
        # aqui tambien, los workers del pool se bloquean esperando subtareas propias
        # que nunca llegan a ejecutarse (deadlock -> timeout 18s x3 = ~86s de latencia).
        _fut_principal = _SEARCH_POOL.submit(
            buscar,
            query, top_k_efectivo, filtro_ciudad, False, verbose, api_key,
            "publico",
            query_dirigida if query_dirigida else None,
            _indice_precargado,
            query_retrieval_ley if not query_dirigida else None,  # PALANCA 2: cruda en escudo
            True,  # _skip_reranker
            _es_escudo,
        )

        # Sub-busquedas paralelas (solo primera iteracion para no multiplicar en retries)
        _futs_sub: list = []
        if intento == 1 and _subqueries_extra and not query_dirigida:
            for _sq in _subqueries_extra:
                # FIX-1: pasar query_juridica_loop precalculada para evitar
                # 2-3 llamadas paralelas extra a _traducir_query_a_juridico.
                # Antes: None -> cada sub-query llamaba la API independientemente
                # -> 3 TimeoutError simultaneos en WSL cuando hay congestion.
                # FIX-LATENCIA (handoff #65): pasar _sq como _query_override
                # (8vo arg posicional) en vez de None. Antes: override=None hacia que
                # buscar() derivara step_back+HyDE de query_juridica_loop (2 Haiku por
                # sub-query = 6 en total) e IGNORARA el texto especializado de _sq
                # (las busquedas FAISS/BM25 usan q_esp/q_abs/doc_hyde, no `query`).
                # Resultado viejo: 6 Haiku desperdiciadas + 3 busquedas redundantes que
                # el dedup descartaba. Con override=_sq, buscar() entra en modo "dirigida"
                # (q_esp=q_abs=doc_hyde=_sq, metodo="dirigida", 0 Haiku) y por fin busca
                # los terminos especializados de la sub-query. Doble beneficio: -6 Haiku
                # de latencia + cobertura real del tema minoritario (BUG-1 NOM-012).
                # Reversible: volver `_sq` a `None`.
                _futs_sub.append(_SEARCH_POOL.submit(
                    buscar,
                    _sq, top_k_efectivo, filtro_ciudad, False, False, api_key,
                    "publico", _sq, _indice_precargado, query_juridica_loop, True,
                ))

        # Recoger resultados
        try:
            chunks_base = _fut_principal.result(timeout=30.0)
        except Exception:
            chunks_base = []

        # Fusionar sub-busquedas
        for _fut_s in _futs_sub:
            try:
                _sub_res = _fut_s.result(timeout=25.0)
                chunks_base = _fusionar_chunks_sin_duplicados(chunks_base + _sub_res)
            except Exception:
                pass

        if verbose and _futs_sub:
            print(f"  [OPT1] cat='{_cat_opt1}' subqueries={len(_subqueries_extra)} -> pool base={len(chunks_base)}")

        todos_chunks.extend(chunks_base)
        todos_chunks = _fusionar_chunks_sin_duplicados(todos_chunks)

        # --- JURISPRUDENCIA GATED (TAREA C) — solo 1a iteracion, solo ramas con indice ---
        # Recupera tesis de 07-index/<RAMA>-JURISPRUDENCIA/ (si existe) y las suma al
        # pool ANTES del reranker. Peso menor que ley (PESO_TESIS). Gate por existencia
        # del indice -> vial/CDMX/GUADALAJARA nunca entran aqui (pipeline byte-identico).
        if intento == 1 and not query_dirigida:
            # FIX #25: el retrieval de tesis usa la query CRUDA, no la traducida por
            # Haiku. La traduccion coloquial->juridico (pensada para vial) DESVIA el match
            # del indice -JURISPRUDENCIA en queries ya-juridicas (FISCAL/COMEX). Evidencia:
            # HANDOFF_FIX_GLOBAL_2026-08-08_25 seccion 2. Gated: vial no tiene indice
            # -JURISPRUDENCIA -> _recuperar_tesis_juris devuelve [] sea cual sea la query.
            _tesis = _recuperar_tesis_juris(filtro_ciudad, query)
            if _tesis:
                todos_chunks = _fusionar_chunks_sin_duplicados(todos_chunks + _tesis)
                if verbose:
                    print(f"  [JURIS] +{len(_tesis)} tesis inyectadas al pool "
                          f"(rama {str(filtro_ciudad).strip().upper()}-JURISPRUDENCIA)")
        # --- FIN JURISPRUDENCIA GATED ---


        # CAMBIO C: detectar brecha de corpus en iteraciones 2+ antes de gastar el reranker.
        # Si los IDs de esta busqueda solapan >80% con lo ya acumulado, el corpus no tiene
        # mas informacion — es una brecha real, no un problema de recuperacion. Salir ya.
        if intento >= 2 and chunks_base:
            ids_nuevos    = {c.get("chunk", {}).get("id", "") for c in chunks_base if c.get("chunk", {}).get("id")}
            ids_acumulados = {c.get("chunk", {}).get("id", "") for c in todos_chunks if c.get("chunk", {}).get("id")}
            ids_previos   = ids_acumulados - ids_nuevos
            if ids_previos:
                solapamiento = len(ids_nuevos & ids_previos) / len(ids_nuevos)
                if solapamiento >= 0.80:
                    if verbose:
                        print(f"  [LOOP it={intento}] Brecha de corpus detectada (solapamiento={solapamiento:.0%}) — saliendo del loop")
                    historial.append({
                        "intento":          intento,
                        "suficiente":       False,
                        "razon":            f"brecha_corpus: {solapamiento:.0%} solapamiento con iteraciones previas",
                        "segunda_busqueda": "",
                        "metodo_eval":      "heuristica_corpus_gap",
                        "chunks":           len(todos_chunks),
                        "query_dirigida":   query_dirigida,
                    })
                    break

        n_con_relacionados = sum(
            1 for r in todos_chunks
            if r.get("chunk", {}).get("articulos_relacionados")
        )
        if verbose and n_con_relacionados < len(todos_chunks) * 0.1:
            print(f"  [AVISO] Solo {n_con_relacionados}/{len(todos_chunks)} "
                  "chunks tienen 'articulos_relacionados'.")

        pool           = _expandir_con_relacionados(todos_chunks, registros, top_expansion=5)
        pool           = _inyectar_cruzados_obligatorios(pool, registros)

        # OPCION 2 — Inyeccion por categoria: antes de FIX-C, ampliar el pool
        # con los articulos obligatorios de la categoria detectada (velocidad,
        # alcohol, estacionamiento, etc.). Sin costo API, sin latencia.
        if _es_escudo:
            _cat_detectada = None
        else:
            pool, _cat_detectada = _inyectar_por_categoria(query, registros, pool)
        if verbose and _cat_detectada:
            _n_cat = sum(1 for i in pool if i.get("_categoria_directa"))
            print(f"  [OPT2] categoria='{_cat_detectada}' -> +{_n_cat} chunks obligatorios en pool")

        # INJECTOR CELULAR/AUDIFONOS — city-agnostic, por contenido de texto.
        # Garantiza que la prohibicion de dispositivos al conducir llegue al
        # generador aunque BM25 la pierda por plural y RRF la hunda. $0, UNION pura.
        _n_antes_cel = len(pool)
        if not _es_escudo:
            pool = _inyectar_celular(query, query_juridica_loop, registros, pool)
        if verbose:
            _n_cel = sum(1 for i in pool if i.get("_inyectado_keyword") == "celular")
            if _n_cel:
                print(f"  [INJ celular] +{len(pool) - _n_antes_cel} chunks nuevos (marcados _inyectado_keyword)")
        # LÉXICO ESCENARIO→CONCEPTO (OPCIÓN A, handoff CORPUS _6 §3.1): gateado
        # a escudo. Vial NO pasa por aquí (doble cerrojo: _es_escudo + la rama
        # no tiene diccionario en router/lexico_escenarios.py) → byte-idéntico.
        if _es_escudo:
            _n_antes_esc = len(pool)
            pool = _inyectar_escenarios(query, filtro_ciudad, registros, pool)
            if verbose and len(pool) > _n_antes_esc:
                _tags = {i.get("_inyectado_keyword") for i in pool if str(i.get("_inyectado_keyword", "")).startswith("escenario:")}
                print(f"  [INJ escenario] +{len(pool) - _n_antes_esc} chunks gold {_tags}")
        # Accion C: KEYWORDS_* hardcodeados eliminados.
        # El traductor juridico (TRADUCCION_SYSTEM_PROMPT) cubre todo el vocabulario
        # coloq->juridico. FAISS + BM25 recuperan los chunks correctos a partir de la
        # query traducida. No se necesitan parches por articulo individual.

        pool           = _inyectar_vecinos(pool, registros, ventana=1, top_n=60)
        pool_ensamblado = _ensamblar_contexto_articulo(pool, registros)

        # PALANCA 3 (handoff FISCAL #5 §5, causa raíz H-B PROBADA a $0 con
        # scripts/_diag_etapas_fiscal.py): las funciones de expansión/inyección
        # (_inyectar_cruzados_obligatorios score=0.9, _expandir_con_relacionados
        # 0.85*top, _inyectar_vecinos 0.9*item) estampan scores ABSOLUTOS fuera de
        # la escala RRF orgánica (máx ~0.033 = 1/(60+rank), ver _rrf_fusion_multi).
        # En el carril ESCUDO la membresía del top-MAX_CHUNKS_LLM la fija
        # sorted(-score) determinista (reranker_haiku _set_determinista). Efecto:
        # cada chunk inyectado @0.9 aplasta 27x a la ley recuperada orgánicamente
        # (~0.03) y satura los 8 slots -> el articulado-objetivo (que venía #1 del
        # RRF crudo) NO llega a Sonnet. Diag: 10/11 objetivos en #1 del pool crudo,
        # 0/11 en el top-8 final; los 8 slots = 100% CRUZADO@0.9. Esto explica el
        # 0/11 e2e del _5 SIN que el recall crudo (verde en _4) sea falso.
        #
        # FIX (gateado _es_escudo, reversible con PALANCA3_ESCUDO=False, NO toca
        # vial/CDMX ni el pool orgánico): re-escalar el score de los items INYECTADOS
        # para que queden estrictamente por debajo del mínimo score orgánico RRF,
        # preservando su orden relativo. Así la membresía determinista prioriza la
        # ley recuperada de verdad; los cruzados/expandidos entran solo como relleno
        # de contexto si sobran slots (su texto además ya se re-inyecta luego en
        # _agregar_contexto_relacionados_v2). El reranker Haiku sigue reordenando.
        if _es_escudo and PALANCA3_ESCUDO:
            _MARCAS_INY = ("_cruzado_desde", "_expandido_desde", "_hermano_art", "_vecino_de")
            def _es_inyectado(it):
                return any(it.get(m) is not None for m in _MARCAS_INY)
            def _score_de(it):
                try:
                    return float(it.get("score", 0.0) or 0.0)
                except (TypeError, ValueError):
                    return 0.0
            _organicos = [i for i in pool_ensamblado if not _es_inyectado(i)]
            _inyectados = [i for i in pool_ensamblado if _es_inyectado(i)]
            if _organicos and _inyectados:
                _min_org = min(_score_de(i) for i in _organicos)
                # Piso robusto: si el mínimo orgánico es 0, usar la escala RRF típica.
                _techo_iny = _min_org if _min_org > 0 else (1.0 / (60 + 1))
                # Ordenar inyectados por su score previo (desc) y comprimirlos al
                # rango (0, _techo_iny) preservando su ranking relativo.
                _iny_ord = sorted(_inyectados, key=lambda x: -_score_de(x))
                _n = len(_iny_ord)
                for _r, _it in enumerate(_iny_ord):
                    # factor en (0, 0.9]: el mejor inyectado queda en 0.9*_techo_iny,
                    # estrictamente por debajo de cualquier orgánico.
                    _factor = 0.9 - 0.8 * (_r / _n if _n > 1 else 0)
                    _it["score"] = _techo_iny * _factor
                if verbose:
                    print(f"  [PALANCA3] escudo: {_n} inyectados re-escalados < min_org={_min_org:.5f} "
                          f"(techo={_techo_iny:.5f}); {len(_organicos)} orgánicos intactos")

        # FASE 9.2 — Recorte del pool ANTES del reranker.
        # pool_ensamblado puede crecer a 40-80 items tras las expansiones
        # (_inyectar_vecinos top_n=60, cruzados, relacionados_v2).
        # Con 500 chars por chunk (cambio jitter session), enviar el pool
        # completo al reranker genera rafagas de 7,000-10,000 tokens INPUT
        # por llamada a Haiku. Con 5 iteraciones x 2 pasadas = hasta 100k
        # tokens/min -> saturacion TPM garantizada.
        # Solucion: acotar el pool a los 25 mejores candidatos RRF antes
        # de pasarlo al reranker. La "red amplia" (RERANKER_POOL=25) sigue
        # intacta en la primera busqueda; aqui solo se limita el pool expandido.
        POOL_RERANKER_CAP = 35

        # FIX-C PRE-RERANKER: inyectar TODOS los chunks de los articulos detectados
        # por el traductor juridico. Deduplicar por chunk_id (no por articulo) para
        # que el reranker vea y puntue todas las fracciones, no solo las que llegaron
        # organicamente. Esto corrige el bug donde un articulo con multiples fracciones
        # quedaba "cubierto" con un solo chunk de baja relevancia.
        if _arts_semilla_directa:
            ids_en_pool = {item.get("chunk", {}).get("id", "") for item in pool_ensamblado}
            semillas_pre = _inyectar_semillas_directas(_arts_semilla_directa, registros)
            added = 0
            for sem in semillas_pre:
                sid = sem.get("chunk", {}).get("id", "")
                if sid and sid not in ids_en_pool:
                    pool_ensamblado.append(sem)
                    ids_en_pool.add(sid)
                    added += 1
            if verbose and added:
                print(f"  [FIX-C pre-reranker] Arts={_arts_semilla_directa}: +{added} chunks nuevos en pool")

        # Separar chunks inyectados por keyword — deben sobrevivir al reranker
        # independientemente del score que Haiku les asigne (el reranker los ve
        # fuera de contexto y los elimina). Se reinsertan al final de chunks_finales.
        # Los _semilla_directa NO se separan: queremos que el reranker los puntue.
        #
        # TESIS RESERVADAS (bug tesis=0): mismo tratamiento que keyword. Su score RRF
        # (x PESO_TESIS ~= 0.02) es incomparable con el sentinela de la ley (~0.9), asi
        # que la membresia determinista del reranker escudo las eliminaba siempre. Se
        # apartan aqui las mejores CUOTA_TESIS y se reinsertan garantizadas post-reranker.
        # Solo hay tesis en el pool de ramas escudo con indice -JURISPRUDENCIA; vial/CDMX
        # nunca tienen -> tesis_reservadas=[] -> pipeline byte-identico.
        _es_tesis_item = lambda it: bool(
            it.get("_es_tesis")
            or str(it.get("chunk", {}).get("tipo", "")).strip().lower() == "tesis"
        )
        tesis_reservadas = sorted(
            [i for i in pool_ensamblado if _es_tesis_item(i)],
            key=lambda x: -float(x.get("score", 0.0) or 0.0),
        )[:CUOTA_TESIS]
        _ids_tesis_reserv = {t.get("chunk", {}).get("id", "") for t in tesis_reservadas}

        inyectados_keyword = [
            item for item in pool_ensamblado
            if item.get("_inyectado_keyword")
        ]
        pool_sin_inyectados = [
            item for item in pool_ensamblado
            if not item.get("_inyectado_keyword")
            and item.get("chunk", {}).get("id", "") not in _ids_tesis_reserv
        ]
        # Dar prioridad a semillas directas dentro del cap para garantizar que
        # entren al reranker aunque el pool sea grande.
        semillas_en_pool = [i for i in pool_sin_inyectados if i.get("_semilla_directa")]
        resto_pool       = [i for i in pool_sin_inyectados if not i.get("_semilla_directa")]
        pool_para_reranker = (semillas_en_pool + resto_pool)[:POOL_RERANKER_CAP]

        if verbose:
            _n_sem = len(semillas_en_pool)
            _n_rrf = len(pool_para_reranker) - _n_sem
            print(f"  [POOL pre-reranker] {len(pool_para_reranker)} candidatos ({_n_sem} semillas + {_n_rrf} RRF):")
            for _i, _it in enumerate(pool_para_reranker[:8]):
                _ch  = _it.get("chunk", {})
                _art = _ch.get("articulo", "?")
                _frac = _ch.get("fraccion", "")
                _sc   = _it.get("score", _it.get("rrf_score", 0))
                _seed = " [semilla]" if _it.get("_semilla_directa") else ""
                _txt  = _ch.get("texto", "")[:60].replace("\n", " ")
                try:
                    _sc_str = f"{float(_sc):.4f}"
                except Exception:
                    _sc_str = str(_sc)
                print(f"    [{_i+1}] art={_art!r} frac={_frac!r} score={_sc_str}{_seed} | {_txt}")

        bypass_str = ""
        if len(pool_para_reranker) >= 2:
            chunks_finales = reranker_haiku(
                query_juridica_loop, pool_para_reranker, MAX_CHUNKS_LLM, api_key,
                _system_prompt=(RR_SYSTEM_PROMPT_ESCUDO if _es_escudo else ""),
                _set_determinista=_es_escudo,
            )
        else:
            chunks_finales = pool_para_reranker[:MAX_CHUNKS_LLM]
            bypass_str = " [BYPASS reranker — pool < 2]"

        # Reinsertar inyectados al inicio (prioridad maxima) si no ya estan
        ids_ya_en_finales = {item.get("chunk", {}).get("id", "") for item in chunks_finales}
        for item in inyectados_keyword:
            rid = item.get("chunk", {}).get("id", "")
            if rid not in ids_ya_en_finales:
                chunks_finales.insert(0, item)
                ids_ya_en_finales.add(rid)

        # Reinsertar TESIS RESERVADAS al FINAL (bug tesis=0). Son CRITERIO interpretativo
        # (peso menor que ley) -> van despues de los chunks-ley, no al frente. No traen
        # rerank_score, asi que sobreviven al filtro rerank_score>0 de abajo (rama == "").
        # Gate: tesis_reservadas solo tiene items en ramas escudo con -JURISPRUDENCIA.
        for item in tesis_reservadas:
            rid = item.get("chunk", {}).get("id", "")
            if rid not in ids_ya_en_finales:
                chunks_finales.append(item)
                ids_ya_en_finales.add(rid)
        if verbose and tesis_reservadas:
            print(f"  [JURIS] {len(tesis_reservadas)} tesis reservadas reinsertadas en chunks_finales")

        # CAMBIO 2 — Filtrar chunks con rerank_score=0.0 que no fueron inyectados
        # por keyword. Un score 0/10 de Haiku significa "irrelevante confirmado";
        # dejar estos chunks ocupa slots utiles y puede confundir a Sonnet.
        # Los inyectados por keyword se preservan siempre (su score no es fiable
        # porque Haiku los ve fuera de contexto).
        #
        # FIX #27 (2026-08-11): GATEADO a `not _es_escudo`. En ESCUDO la membresia
        # del pool la fija el RRF determinista (top-8, _set_determinista); Haiku SOLO
        # reordena, jamas elimina. Sin este gate, un rerank_score=0/10 de Haiku sobre
        # una ley experta la borraba y el pool colapsaba a las 2 tesis reservadas ->
        # Sonnet declinaba (bug del demo, playbook #27). Alinea con el fix de
        # determinismo 2026-08-03 (AGENTS.md regla 1). Vial CONSERVA el filtro (carril
        # con evaluador y semantica de sancion propia; no esta en CORPUS_ESCUDO_LEGAL).
        chunks_finales = [
            item for item in chunks_finales
            if _es_escudo
            or item.get("_inyectado_keyword")
            or item.get("rerank_score", "") == ""
            or float(item.get("rerank_score", 1)) > 0.0
        ]

        chunks_finales = _agregar_contexto_relacionados_v2(chunks_finales, registros)

        # FIX-C post-reranker: ELIMINADO. La inyeccion ahora ocurre PRE-reranker
        # (ver bloque "FIX-C PRE-RERANKER" arriba). Deduplicar por chunk_id alli
        # garantiza que todas las fracciones de un articulo entren al reranker y
        # sean puntuadas por Haiku correctamente.

        # FASE 9.2 — El evaluador ve solo Top-5 para eficiencia de tokens.
        # El generador (Sonnet) recibe todos los chunks_finales completos.
        # Separamos ambas ventanas para no privar al generador de contexto.
        TOP_K_EVALUADOR = 5
        chunks_para_evaluar = chunks_finales[:TOP_K_EVALUADOR]

        # BYPASS del evaluador local si hay chunks inyectados por keyword.
        # Los chunks inyectados ya garantizan el articulo correcto; el evaluador
        # local fallaria porque el termino "metrobus" no aparece en el texto legal.
        # FIX C: igual para _semilla_directa.
        _hay_inyectados = any(
            item.get("_inyectado_keyword") or item.get("_semilla_directa")
            for item in pool_ensamblado
        )
        if _es_escudo:
            # HANDOFF _31 §3.1b: EVALUADOR NEUTRO ESCUDO (Haiku, sin vocabulario vial).
            # Sustituye al "escudo_neutral" a ciegas que declaraba suficiente=True SIEMPRE
            # y mataba el bucle (iteraciones=1 en 17/17 consultas de la auditoría 28-sep).
            # Fall-closed-controlado: si Haiku falla → suficiente=True (nunca 422 en escudo,
            # ver §3.1c bloqueado=False forzado).
            evaluacion = evaluar_contexto_escudo(query, chunks_para_evaluar, api_key)
        else:
            evaluacion = evaluar_contexto_haiku(
                query, chunks_para_evaluar, api_key,
                _bypass_local=_hay_inyectados,
            )

        paso = {
            "intento":          intento,
            "suficiente":       evaluacion.get("suficiente", True),
            "razon":            evaluacion.get("razon", ""),
            "segunda_busqueda": evaluacion.get("segunda_busqueda", ""),
            "metodo_eval":      evaluacion.get("metodo", ""),
            "chunks":           len(chunks_finales),
            "query_dirigida":   query_dirigida,
        }
        historial.append(paso)

        if verbose and not evaluacion.get("suficiente"):
            print(f"\n  [LOOP it={intento}] Insuficiente: {evaluacion.get('razon', '')}")

        if evaluacion.get("suficiente", True):
            break

        segunda = evaluacion.get("segunda_busqueda", "").strip()
        if not segunda:
            segunda = _normalizar_para_match(query)
        query_dirigida = segunda + " articulo fraccion sancion procedimiento"
        
        if verbose:
            print(f"  [LOOP it={intento}] Reintento -> \"{query_dirigida}\"")

    try:
        import datetime as _dt_log
        _suf_final = (historial[-1].get("suficiente", True) if historial else True)
        _corpus_gap_log = (historial[-1].get("metodo_eval", "") == "heuristica_corpus_gap"
                           if historial else False)
        _log_entry = {
            "ts":          _dt_log.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "query":       query[:200],
            "iteraciones": intento,
            "suficiente":  _suf_final,
            "bloqueado":   (not historial[-1].get("suficiente", True) and intento >= max_iteraciones
                            if historial else False),
            # A2 (#9): motivo categorizado del decline ($0, sin LLM). Solo cuando
            # NO fue suficiente; None si la respuesta se sirvio bien.
            "motivo_decline": (
                None if _suf_final
                else _clasificar_motivo_decline(
                    locals().get("chunks_finales", []), _corpus_gap_log)
            ),
            "historial":   [
                {
                    "intento":          p.get("intento"),
                    "suficiente":       p.get("suficiente"),
                    "razon":            p.get("razon", "")[:120],
                    "segunda_busqueda": p.get("segunda_busqueda", "")[:120],
                    "metodo_eval":      p.get("metodo_eval", ""),
                }
                for p in historial
            ],
            "degradacion": resumen_degradacion(),
        }
        # PROP 5: usar logger thread-safe en lugar de read+trim+write manual
        _escribir_audit_log(_log_entry)
    except Exception:
        pass

    ultima     = historial[-1] if historial else {}
    pool_final = chunks_finales if chunks_finales else todos_chunks[:MAX_CHUNKS_LLM]

    # bloqueado=True si: loop agotado por max_iteraciones, o salida temprana por brecha de corpus
    _corpus_gap = ultima.get("metodo_eval", "") == "heuristica_corpus_gap"
    # _cat_detectada puede no existir si el while salió sin ejecutar el cuerpo
    _cat_final = locals().get("_cat_detectada", None)
    meta = {
        "intento":          intento,
        "iteraciones":      intento,
        "ciudad":           filtro_ciudad,
        "suficiente":       ultima.get("suficiente", True),
        "razon":            ultima.get("razon", ""),
        "segunda_busqueda": ultima.get("segunda_busqueda", ""),
        "metodo_eval":      ultima.get("metodo_eval", ""),
        "historial":        historial,
        "bloqueado":        ((not _es_escudo)
                             and (not ultima.get("suficiente", True))
                             and (intento >= max_iteraciones or _corpus_gap)),
        # HANDOFF _31 §3.1c: escudo NUNCA bloquea. Si tras 3 iteraciones sigue
        # insuficiente, se genera igual y Sonnet declina con honestidad
        # (anti-alucinación intacto) en vez de HTTP 422 vacío.
        "degradacion":      resumen_degradacion(),
        "categoria":        _cat_final,  # OPCION 2/3: categoria detectada para self-check
    }

    return pool_final, meta

def _recortar_preservando_sancion(texto: str, limite: int = 1200) -> str:
    """Recorta un chunk a `limite` chars SIN perder la oracion de la sancion.

    Bug Q8 (alto en rojo): los chunks legales largos (Art.10 Frac.VI = 1868 chars)
    colocan la multa al FINAL ("...10, 15 o 20 veces la UMA..." en el char 1643).
    El corte ciego texto[:1200] DECAPITABA la multa antes de enviarla a Sonnet,
    que entonces respondia "el reglamento no contiene ese dato".

    Solucion: si la(s) oracion(es) de sancion caen despues del limite, se
    re-anexan al final del recorte. Solo afecta a ~8/180 chunks largos y suma
    ~250 chars (~65 tokens) UNICAMENTE cuando esos chunks se recuperan, por lo
    que el impacto en costo/query es despreciable.
    """
    if not texto or len(texto) <= limite:
        return texto or ""
    cabeza = texto[:limite]
    # Re-anexar las oraciones de sancion cuyos DIGITOS de multa caen despues del
    # corte. Filtramos por la posicion de los digitos (no del inicio de oracion):
    # algunos articulos (Art.33) tienen una oracion larguisima sin punto que
    # empieza antes del char 1200 pero cuya multa aparece despues.
    extras: List[str] = []
    for m in _PAT_SANCION_UMA.finditer(texto):
        num = _PAT_NUM_UMA.search(m.group(0))
        digit_pos = m.start() + (num.start() if num else 0)
        if digit_pos >= limite:
            clausula = m.group(0).strip()
            if clausula not in extras:
                extras.append(clausula)
    if extras:
        return cabeza.rstrip() + " […] " + " ".join(extras)
    return cabeza


_PAT_NUM_UMA = re.compile(
    r"\b\d{1,2}\s*,\s*\d{1,2}\s*o\s*\d{1,2}\s*veces?\s+la\s+Unidad",
    re.IGNORECASE,
)
_PAT_SANCION_UMA = re.compile(
    r"(?:multa\s+equivalente\s+a\s+)?\b\d{1,2}\s*,\s*\d{1,2}\s*o\s*\d{1,2}\s*veces?\s+la\s+Unidad[^.]*\.",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Fase B — Ensamblado de contexto BREADTH + profundidad decisiva.
# Antes: chunks[:8] cortaba por posicion del interleave y dejaba fuera
# fracciones legalmente decisivas del mismo articulo (Art.67 Frac.IV ordena la
# remision al deposito por no tener licencia, pero caia en la posicion 36).
# Ahora:
#   1) excluye articulos de RUIDO puro (definiciones, ej. Art.4) — perilla en
#      router/reglas_caso.json, editable por vertical sin tocar codigo.
#   2) BREADTH: round-robin, garantiza >=1 chunk de cada articulo prioritario.
#   3) PROFUNDIDAD DECISIVA: fuerza la inclusion de fracciones que mencionan
#      remision/deposito Y que cruzan con otro articulo prioritario (cross-ref
#      legal multi-hop), que el corte por posicion perdia.
# Funciona para AMBOS paths (router e hibrido): solo usa articulo + texto.
# ---------------------------------------------------------------------------
def _seleccionar_chunks_para_generador(chunks: list, ciudad: str = "") -> list:
    try:
        from router import verificador_caso as _vc
        noise = set(_vc.articulos_ruido(ciudad))
    except Exception:
        noise = set()

    def _art(it):
        return str(it.get("chunk", {}).get("articulo", "")).strip()

    def _txt(it):
        return _normalizar_para_match(it.get("chunk", {}).get("texto", ""))

    # 1) agrupar por articulo en orden de prioridad (primera aparicion), sin ruido
    orden: List[str] = []
    por_art: Dict[str, list] = {}
    for it in chunks:
        a = _art(it)
        if not a or a in noise:
            continue
        if a not in por_art:
            por_art[a] = []
            orden.append(a)
        por_art[a].append(it)

    if not orden:
        return chunks[:MAX_CHUNKS_LLM]  # fallback seguro: comportamiento previo

    prioritarios = set(orden)
    seleccion: List[dict] = []
    vistos: set = set()

    def _add(it) -> bool:
        k = id(it)
        if k in vistos:
            return False
        vistos.add(k)
        seleccion.append(it)
        return True

    # 2) BREADTH — round-robin: el mejor chunk de cada articulo, luego el 2o, etc.
    ronda = 0
    while len(seleccion) < MAX_CHUNKS_GEN:
        agrego = False
        for a in orden:
            lst = por_art.get(a, [])
            if ronda < len(lst):
                if _add(lst[ronda]):
                    agrego = True
                if len(seleccion) >= MAX_CHUNKS_GEN:
                    break
        if not agrego:
            break
        ronda += 1

    # 3) PROFUNDIDAD DECISIVA — fracciones de remision/deposito que cruzan con
    # OTRO articulo prioritario (cross-ref legal). Surge exactamente la fraccion
    # que ordena la remision por la infraccion concreta (ej. Art.67 Frac.IV ->
    # articulo 44/45). Acotado por MAX_DECISIVO_EXTRA para no inflar el costo.
    extras = 0
    for a in orden:
        for it in por_art.get(a, []):
            if extras >= MAX_DECISIVO_EXTRA:
                break
            if id(it) in vistos:
                continue
            t = _txt(it)
            if "remision" not in t and "deposito" not in t:
                continue
            refs = set(re.findall(r"art(?:iculo)?\.?\s*(\d+)", t))
            cruza = (refs & prioritarios) - {a}
            if cruza:
                if _add(it):
                    extras += 1
        if extras >= MAX_DECISIVO_EXTRA:
            break

    # 4) PISO DE SANCION — completitud del MONTO por articulo (bug sin_tarjeta_multa).
    # En el path router (structure_aware, 1 fraccion/chunk) la frase de la multa
    # queda pegada a UNA sola fraccion (ej. Art.45: '20,25 o 30 UMA' vive solo en la
    # Frac.V). Si el solape lexico elige otras fracciones, el generador nunca ve el
    # monto y responde 'no se especifica' -> guardrail veta / test flaky. Regla global
    # determinista $0: todo articulo YA en la seleccion debe aportar su frase de monto;
    # si sus chunks elegidos no la traen pero por_art[a] tiene uno que si, se anexa
    # (cap MAX_SANCION_FLOOR). El reorden anti-LIM de generar_respuesta lo pone al final.
    # Reconoce las DOS formas de monto del corpus:
    #   - CDMX (alternativas):  '20, 25 o 30 veces'
    #   - Federal (rango):      '50 a 60 veces la cuota diaria'
    # El corpus federal expresa TODAS sus multas en forma de rango, por lo que la
    # forma con coma jamas matcheaba en federal y el piso quedaba muerto (bug Q6:
    # Art.74 base #325 '50 a 60 veces' nunca se rescataba). El rango lo activa.
    _pat_monto = re.compile(
        r"\d{1,3}\s*,\s*\d{1,3}\s*o\s*\d{1,3}\s*veces"   # '20, 25 o 30 veces'
        r"|\d{1,3}\s*a\s*\d{1,3}\s*veces",               # '50 a 60 veces'
        re.I)
    def _tiene_monto(it) -> bool:
        return bool(_pat_monto.search(it.get("chunk", {}).get("texto", "")))
    _arts_sel = {_art(it) for it in seleccion}
    _arts_con_monto = {_art(it) for it in seleccion if _tiene_monto(it)}
    _piso = 0
    for a in orden:
        if _piso >= MAX_SANCION_FLOOR:
            break
        if a not in _arts_sel or a in _arts_con_monto:
            continue
        for it in por_art.get(a, []):
            if id(it) in vistos:
                continue
            if _tiene_monto(it):
                if _add(it):
                    _piso += 1
                break

    return seleccion


# ---------------------------------------------------------------------------
# Capa A — Regeneracion dirigida tras violacion del verificador determinista.
# Solo se invoca cuando router/verificador_caso.py detecta una afirmacion
# legalmente incorrecta. Reinyecta las correcciones exactas y pide a Sonnet
# rehacer la respuesta. Costo: 1 Sonnet extra UNICAMENTE si hubo violacion.
# ---------------------------------------------------------------------------
def _regenerar_con_correcciones(client, modelo_llm, user_message, correcciones, anthropic_mod):
    directiva = (
        "\n\nCORRECCION LEGAL OBLIGATORIA — tu borrador anterior contenia un error "
        "de derecho. Reescribe la respuesta COMPLETA incorporando, de forma natural "
        "y sin contradecirte, estos hechos juridicos que son INDISCUTIBLES:\n"
        + "\n".join(f"  - {c}" for c in correcciones)
        + "\nMantén el formato exacto (veredicto, detalle, FUENTE). No menciones que "
        "hubo una correccion. Una sola respuesta."
    )
    resp = client.messages.create(
        model=modelo_llm or "claude-sonnet-4-6",
        temperature=0.0,
        max_tokens=MAX_TOKENS_GENERADOR,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message + directiva}],
        timeout=45.0,
    )
    return resp


def _normalizar_a_vinetas(texto: str) -> str:
    """Fase D — Format-enforcer determinista ($0, sin API).

    Normaliza SOLO el cuerpo de la respuesta de Sonnet a un formato de vinetas
    consistente, sin perder ni reordenar contenido:
      - Linea VEREDICTO (primera linea con contenido): SIN vineta.
      - Lineas de DETALLE: exactamente una vineta "- " al inicio.
      - Linea FUENTE: SIN vineta (se respeta tal cual).
      - Notas entre [corchetes], "Informacion adicional:" y advertencias: intactas.

    Es puramente cosmetico: solo cambia el marcador inicial de cada linea de
    detalle. Nunca elimina, fusiona ni reordena texto. Trae una GARANTIA
    anti-perdida: si el texto normalizado pierde algun caracter de contenido
    respecto al original, se descarta la normalizacion y se devuelve el original.
    """
    if not texto or not texto.strip():
        return texto

    lineas = texto.split("\n")
    salida = []
    veredicto_emitido = False

    for linea in lineas:
        cruda = linea.rstrip()
        sin_espacios = cruda.strip()

        # Lineas vacias: preservar separacion visual.
        if not sin_espacios:
            salida.append("")
            continue

        # Quitar un eventual marcador inicial (-, *, •) para inspeccionar el texto.
        desnudo = re.sub(r"^[\-\*\u2022]\s+", "", sin_espacios)

        # FUENTE: nunca lleva vineta.
        if re.match(r"(?i)^fuente\s*:", desnudo):
            salida.append(desnudo)
            continue

        # Notas / advertencias / complemento: respetar tal cual (no son detalle).
        if sin_espacios.startswith("[") or desnudo.lower().startswith("informacion adicional"):
            salida.append(sin_espacios)
            continue

        # Primera linea de contenido = VEREDICTO -> sin vineta.
        if not veredicto_emitido:
            veredicto_emitido = True
            salida.append(desnudo)
            continue

        # Resto = DETALLE -> exactamente una vineta "- ".
        salida.append("- " + desnudo)

    resultado = "\n".join(salida)

    # GARANTIA ANTI-PERDIDA: el enforcer es cosmetico. Si el texto normalizado
    # pierde caracteres de contenido (alfanumericos) respecto al original, es
    # senal de un bug -> descartar normalizacion y devolver el original intacto.
    _a = re.sub(r"[^0-9a-záéíóúñü]", "", resultado.lower())
    _b = re.sub(r"[^0-9a-záéíóúñü]", "", texto.lower())
    if _a != _b:
        return texto
    return resultado


def _cosechar_fuente_decline(chunks_seguros: list) -> Tuple[list, list, str, str]:
    """DEFECTO A (HANDOFF_FIX_GLOBAL #19) — helper pura ($0) para el texto de decline.

    De los chunks recuperados cosecha por separado:
      - _arts_fuente: articulos de LEY (chunks NO tesis) -> "el/los Art. X".
      - _criterios_fuente: CLAVES de tesis (chunks tipo=='tesis') -> sufijo de
        criterios jurisprudenciales.
    En ramas con jurisprudencia el chunk-tesis guarda `articulo` == la CLAVE de la
    tesis (p.ej. "PR.A.C.CN. J/7 A (11a.)"); si se cosechaba en _arts_fuente producia
    el absurdo "verificalo en los Art. PR.A.C.CN. J/7 A ... de el CFF" (una clave de
    tesis NO es un articulo). Aqui se EXCLUYE del set numerico y se cita como criterio.
    Permit-only sobre el texto de salida; no toca corpus, indice ni guardrail. El
    carril vial no tiene tesis -> _criterios_fuente=[] -> _criterios_txt="" -> el
    texto es identico al anterior (probe tests/probe_decline_no_mezcla_tesis.py).

    Retorna (_arts_fuente, _criterios_fuente, _cita_fuente, _criterios_txt).
    """
    _arts_fuente: list = []
    _criterios_fuente: list = []
    for _it in (chunks_seguros or []):
        _ch = _it.get("chunk", {}) if isinstance(_it, dict) else {}
        _es_tesis_it = str(_ch.get("tipo", "")).strip().lower() == "tesis"
        if _es_tesis_it:
            _clave_it = str(_ch.get("clave", "") or _ch.get("articulo", "")).strip()
            if _clave_it and _clave_it not in _criterios_fuente:
                _criterios_fuente.append(_clave_it)
            continue
        _a = str(_ch.get("articulo", "")).strip()
        if _a and _a not in _arts_fuente:
            _arts_fuente.append(_a)

    if _arts_fuente:
        _arts_orden = sorted(_arts_fuente, key=lambda x: (not x.isdigit(), int(x) if x.isdigit() else 0, x))
        if len(_arts_orden) == 1:
            _cita_fuente = "el Art. " + _arts_orden[0]
        else:
            _cita_fuente = "los Art. " + ", ".join(_arts_orden[:-1]) + " y " + _arts_orden[-1]
    else:
        _cita_fuente = "el Reglamento de Tránsito vigente"

    if _criterios_fuente:
        _crit_orden = sorted(_criterios_fuente)
        if len(_crit_orden) == 1:
            _criterios_txt = (" Como criterio orientador puede apoyarte la tesis "
                              + _crit_orden[0] + ".")
        else:
            _criterios_txt = (" Como criterios orientadores pueden apoyarte las tesis "
                              + ", ".join(_crit_orden[:-1]) + " y " + _crit_orden[-1] + ".")
    else:
        _criterios_txt = ""

    return _arts_fuente, _criterios_fuente, _cita_fuente, _criterios_txt


def generar_respuesta(query: str, chunks: list, api_key: str = "", modelo_llm: str = "claude-sonnet-4-6", meta_loop: Optional[dict] = None, contexto_previo: str = "") -> Tuple[str, dict]:
    """ Genera la respuesta final con Claude Sonnet como abogado vial experto. Retorna (texto: str, uso: dict). """
    USO_VACIO = {"input_tokens": 0, "output_tokens": 0, "costo_usd": 0.0}
    # BLINDAJE ANTI-CACHE-ENVENENADO (Jul 2026): cualquier respuesta que NO sea
    # una generacion valida (sin API key, sin libreria, timeout, sin creditos,
    # rate-limit, error de red/servidor) debe llevar guardrail_interceptado=True
    # y es_error=True. api.py NUNCA cachea con esas marcas -> un mensaje de error
    # jamas se vuelve a guardar como si fuera respuesta buena (bug del "cache hit"
    # que devolvia "sin creditos en Anthropic"). NO toca calidad: solo evita cachear
    # fallos. costo_usd=0 porque no hubo generacion real que cobrar.
    USO_ERROR = {"input_tokens": 0, "output_tokens": 0, "costo_usd": 0.0,
                 "guardrail_interceptado": True, "es_error": True}

    if meta_loop is None:
        meta_loop = {}

    if not chunks:
        return "No se encontraron fragmentos relevantes del reglamento.", USO_VACIO
        
    _advertencia_loop = ""
    
    if meta_loop.get("bloqueado") and not meta_loop.get("suficiente", True):
        if not chunks:
            return respuesta_sin_evidencia(query, meta_loop), USO_VACIO
        _advertencia_loop = (
            "[Nota: el evaluador interno no encontro una respuesta combinada explicita "
            "en el reglamento, pero los articulos relevantes si fueron recuperados. "
            "La siguiente respuesta se basa en esos articulos.]\n\n"
        )

    degradacion = meta_loop.get("degradacion", {})
    _advertencia_degradacion = ""
    if degradacion.get("critico", False):
        componentes = ", ".join(degradacion.get("componentes", []))
        _advertencia_degradacion = (
            f"[Calidad reducida — componentes degradados: {componentes}. "
            "La respuesta se generó con contexto no optimizado. "
            "Verifica tu conexión y vuelve a intentar si el resultado no es preciso.]\n\n"
        )
        
    if not api_key:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")

    if not api_key:
        fragmentos_txt = "\n\n---\n".join(
            item.get("chunk", {}).get("texto", "")[:1200]
            for item in chunks[:MAX_CHUNKS_LLM]
        )
        return (
            "[Sin API key] Agrega tu ANTHROPIC_API_KEY en la configuracion lateral.\n\n"
            "Fragmentos recuperados:\n\n" + fragmentos_txt
        ), USO_ERROR

    try:
        import anthropic
    except ImportError:
        return "[ERROR] anthropic no instalado. pip install anthropic", USO_ERROR
        
    # Fase B — seleccion de contexto: breadth por articulo + fracciones decisivas
    # (cross-ref de remision/deposito). Reemplaza el corte ciego chunks[:8] que
    # decapitaba la fraccion que ordena la remision (Art.67 Frac.IV en pos 36).
    # MULTI-CIUDAD: la ciudad viaja en meta_loop["ciudad"] (la pone el router).
    # Sin ella -> ciudad por defecto (CDMX); 100% retrocompatible.
    _ciudad = (meta_loop or {}).get("ciudad", "") if meta_loop else ""
    # ESCUDO LEGAL (beta): corpus NO viales -> usar prompt/fallback dominio-neutro.
    # Determinista, $0. La ruta vial (CDMX y demas municipios de transito) queda
    # exactamente igual: _es_escudo solo es True para CONSUMIDOR/LABORAL/FISCAL-SAT.
    _es_escudo = str(_ciudad).strip().upper() in CORPUS_ESCUDO_LEGAL
    _system_activo = SYSTEM_PROMPT_ESCUDO if _es_escudo else SYSTEM_PROMPT
    chunks_seguros = _seleccionar_chunks_para_generador(chunks, _ciudad)
    if not chunks_seguros:
        chunks_seguros = chunks[:MAX_CHUNKS_LLM]

    # JURISPRUDENCIA (TAREA C): si el contexto trae tesis (tipo=tesis), añadir al
    # SYSTEM_PROMPT la instruccion de citarlas como CRITERIO interpretativo (no ley).
    # Solo aplica en Escudo Legal (COMEX/FISCAL-SAT); las tesis solo entran por esas
    # ramas via el gate de _recuperar_tesis_juris -> vial nunca ve esta rama.
    _hay_tesis = any(
        str(it.get("chunk", {}).get("tipo", "")).strip().lower() == "tesis"
        for it in chunks_seguros
    )
    if _hay_tesis:
        _system_activo = _system_activo + PROMPT_TESIS_CRITERIO

    # Accion E — Reordenamiento anti-Lost in the Middle.
    # Los Transformers atienden mejor la informacion al inicio y al final del contexto.
    # Estrategia: chunk con mayor rerank_score va primero; chunks que mencionan
    # sancion/multa/remision van al final (posicion de enfasis maximo); el resto al centro.
    TERMINOS_SANCION = ("multa", "sancion", "sancionara", "remision", "deposito",
                        "inmoviliz", "arrastre", "amonestacion", "penalidad")

    def _score_num(item):
        try:
            return float(item.get("rerank_score", 0) or 0)
        except (TypeError, ValueError):
            return 0.0

    def _menciona_sancion(item):
        texto = item.get("chunk", {}).get("texto", "").lower()
        return any(t in texto for t in TERMINOS_SANCION)

    chunks_alta_relevancia = [c for c in chunks_seguros if _score_num(c) >= MIN_RERANK_SCORE]
    chunks_sancion         = [c for c in chunks_seguros if _menciona_sancion(c) and c not in chunks_alta_relevancia]
    chunks_centro          = [c for c in chunks_seguros
                               if c not in chunks_alta_relevancia and c not in chunks_sancion]

    # Orden final: alta relevancia primero, relleno al centro, sancion al final
    chunks_reordenados = chunks_alta_relevancia + chunks_centro + chunks_sancion

    # Si el reordenamiento quedo vacio (todos en la misma lista), usar original
    if not chunks_reordenados:
        chunks_reordenados = chunks_seguros

    contexto_partes = []
    for i, item in enumerate(chunks_reordenados, start=1):
        reg     = item.get("chunk", {})
        ciudad  = reg.get("ciudad", "")
        doc     = reg.get("documento", "")
        texto   = _recortar_preservando_sancion(reg.get("texto", ""), 1200)
        rr_sc   = item.get("rerank_score", "")
        score_str = (f" | Relevancia={rr_sc:.1f}/10" if rr_sc != "" else "")
        # TAREA C: marcar visualmente las tesis para que el generador las trate como
        # CRITERIO (no ley). Un fragmento de tesis lleva clave/organo/epoca en metadata.
        if str(reg.get("tipo", "")).strip().lower() == "tesis":
            _clave = reg.get("clave", "") or reg.get("articulo", "")
            _org   = reg.get("organo", "")
            _ep    = reg.get("epoca", "")
            contexto_partes.append(
                f"[Fragmento {i} | TESIS/JURISPRUDENCIA | Clave: {_clave} | "
                f"Órgano: {_org} | Época: {_ep}{score_str}]\n{texto}"
            )
        else:
            contexto_partes.append(
                f"[Fragmento {i} | Ciudad: {ciudad} | Doc: {doc} | Art: {reg.get('articulo','?')}, Frac: {reg.get('fraccion','-')}{score_str}]\n{texto}"
            )
    contexto = "CONTEXTO DEL REGLAMENTO:\n\n" + "\n\n".join(contexto_partes)

    # PRIORIDAD 2 (#34) — continuidad conversacional: si viene contexto del turno
    # anterior, se antepone como NOTA para que la redaccion mantenga coherencia
    # ("como te mencione, el Art. 67..."). El GROUNDING NO se afecta: la cita
    # verbatim SIEMPRE sale de los chunks recuperados, nunca del historial.
    _nota_continuidad = ""
    if contexto_previo and contexto_previo.strip():
        _nota_continuidad = (
            "NOTA DE CONTINUIDAD (turno anterior de esta conversacion, solo para "
            "coherencia de redaccion; la cita textual debe venir SIEMPRE del "
            "CONTEXTO DEL REGLAMENTO de arriba, no de esta nota):\n"
            + contexto_previo.strip()[:1200] + "\n\n"
        )

    user_message = (
        contexto + "\n\n" + _nota_continuidad + "CONSULTA: " + query +
        "\n\nResponde en el formato EXACTO indicado en el sistema:\n"
        "Línea 1 — veredicto\nLíneas 2-4 — detalle (solo lo imprescindible)\n"
        "Última línea — FUENTE: Art. X[, Fracc. X]\n"
        "STOP. Una sola respuesta. No repitas."
    )

    try:
        client = anthropic.Anthropic(api_key=api_key, max_retries=0)
        
        def _llamar_sonnet():
            return client.messages.create(
                model=modelo_llm or "claude-sonnet-4-6",
                temperature=0.0,
                max_tokens=MAX_TOKENS_GENERADOR,
                system=_system_activo,
                messages=[{"role": "user", "content": user_message}],
                timeout=45.0,
            )
            
        response = _API_POOL.submit(_con_jitter_retry(_llamar_sonnet, max_reintentos=3, cap=30.0)).result(timeout=55.0)
        respuesta_texto = response.content[0].text.strip()

        # Capa A + Capa de GROUNDING — Verificacion determinista post-generacion ($0/query).
        #  (A) verificador_caso: razonamiento legal de CRUCE (reglas_caso.json) —
        #      ej. "sin licencia => SI procede remision".
        #  (G) verificador_grounding: cada cita Art.X/Frac.Y contra el MAPA estructural
        #      derivado del texto fuente — caza fracciones derogadas/inexistentes,
        #      articulos inexistentes y remision NO fundada en la lista taxativa del Art.67.
        # Las correcciones de ambas capas se fusionan y se inyectan en UNA sola
        # regeneracion dirigida. Costo: 1 Sonnet extra UNICAMENTE cuando hubo violacion.
        _tokens_correccion = {"inp": 0, "out": 0}
        _correccion_aplicada = False
        _vc = None
        _vg = None
        # ESCUDO LEGAL: verificador_caso y verificador_grounding son motores de
        # reglas de TRANSITO CDMX (remision Art.67, fracciones del reglamento vial).
        # No aplican a CONSUMIDOR/LABORAL/FISCAL-SAT; se saltan para no inyectar
        # correcciones viales en respuestas no viales. El grounding real de estos
        # corpus lo da validar_groundedness (namespace ajeno -> sin cross-check CDMX).
        if not _es_escudo:
            try:
                from router import verificador_caso as _vc
                _ver = _vc.verificar_respuesta(query, respuesta_texto, _ciudad)
            except Exception:
                _ver = {"ok": True, "correcciones": [], "violaciones": []}
            try:
                from router import verificador_grounding as _vg
                _verg = _vg.verificar_grounding(query, respuesta_texto, _ciudad)
            except Exception:
                _verg = {"ok": True, "correcciones": [], "violaciones": []}
        else:
            _ver  = {"ok": True, "correcciones": [], "violaciones": []}
            _verg = {"ok": True, "correcciones": [], "violaciones": []}

        _correcciones = list(_ver.get("correcciones", [])) + [
            c for c in _verg.get("correcciones", []) if c not in _ver.get("correcciones", [])
        ]
        _hay_violacion = (not _ver.get("ok", True)) or (not _verg.get("ok", True))

        if _hay_violacion and _correcciones:
            try:
                _resp2 = _regenerar_con_correcciones(
                    client, modelo_llm, user_message,
                    _correcciones, anthropic,
                )
                _texto2 = _resp2.content[0].text.strip()
                # Re-verificar con AMBAS capas: aceptar la regeneracion solo si ya
                # no viola ninguna (si aun viola, conservar el borrador original
                # para no empeorar; el guardrail final decide si bloquea).
                _ok_a = True
                _ok_g = True
                if _vc is not None:
                    _ok_a = _vc.verificar_respuesta(query, _texto2, _ciudad).get("ok", True)
                if _vg is not None:
                    _ok_g = _vg.verificar_grounding(query, _texto2, _ciudad).get("ok", True)
                if _ok_a and _ok_g:
                    respuesta_texto = _texto2
                    _correccion_aplicada = True
                    _tokens_correccion["inp"] = _resp2.usage.input_tokens
                    _tokens_correccion["out"] = _resp2.usage.output_tokens
            except Exception:
                pass  # si la regeneracion falla, conservar la respuesta original

        # Articulos garantizados por la correccion determinista aplicada: provienen
        # de reglas/mapa verificados contra la fuente, asi que el guardrail debe
        # tratarlos como grounded aunque la recuperacion no los haya traido (evita
        # que el guardrail vete una correccion legal correcta, ej. Art.44 para menor).
        _arts_garantizados: set = set()
        # (1) Articulos de reglas APLICABLES al caso (hechos detectados), aunque NO
        #     se haya disparado correccion: la recuperacion lexica no siempre trae
        #     el articulo del cruce multi-hop (ej. Art.44 'menor conduce VEMEPE').
        if _vc is not None:
            try:
                _arts_garantizados |= _vc.articulos_garantizados_por_hechos(query, _ciudad)
            except Exception:
                pass
        # (2) Articulos de las correcciones efectivamente aplicadas.
        if _correccion_aplicada:
            for _c in _correcciones:
                for _a in re.findall(r"art(?:[ií]culo)?\.?\s*(\d+)", _c, re.I):
                    _arts_garantizados.add(_a)

        guard = validar_groundedness(query, chunks_seguros, respuesta_texto, api_key, arts_garantizados=_arts_garantizados, ciudad=_ciudad)
        if not guard.get("grounded", True):
            # OPCION 2 (Jun 2026) — MENSAJE SEGURO PARA EL USUARIO FINAL ($0, sin LLM).
            # El usuario NUNCA debe ver jerga ("Guardrail interceptó..."). En su lugar:
            #   (a) ALCOHOL (metodo=anti_no_remision_alcohol_local): la respuesta de Sonnet
            #       contenia la salvedad PELIGROSA ("el copiloto sobrio se lleva el coche").
            #       NO se muestra ese texto crudo: se sustituye por la VERDAD legal fija.
            #   (b) Otros bloqueos: mensaje humano de "falta confirmar este punto, verificalo
            #       en el/los Art. X" usando los articulos REALES de los chunks recuperados.
            # Determinista, idempotente, no toca corpus ni SYSTEM_PROMPT. py_compile basta.
            _metodo_guard = guard.get("metodo", "")
            # DEFECTO A (HANDOFF_FIX_GLOBAL #19) — la cosecha de articulos/criterios
            # para el texto de decline vive en la helper pura _cosechar_fuente_decline
            # (testeable $0 sin Sonnet: tests/probe_decline_no_mezcla_tesis.py). Excluye
            # chunks tesis de `_arts_fuente` (una clave de tesis NO es un articulo) y
            # separa sus CLAVES en `_criterios_fuente`/`_criterios_txt`. Vial no tiene
            # tesis -> _criterios_txt vacio -> comportamiento identico.
            _arts_fuente, _criterios_fuente, _cita_fuente, _criterios_txt = \
                _cosechar_fuente_decline(chunks_seguros)

            if _es_escudo and str(_ciudad).strip().upper() != "COMEX":
                # ESCUDO LEGAL: fallback DOMINIO-NEUTRO (no vial). Nombra el marco legal
                # del corpus y la autoridad orientadora en vez del "Reglamento de Tránsito".
                # FIX B (#93): COMEX se EXCLUYE aqui para que caiga en su rama aduanera
                # dedicada (elif COMEX, abajo) con autoridad "SAT/ANAM, agente aduanal";
                # de lo contrario el `if _es_escudo` interceptaba COMEX (ahora en
                # CORPUS_ESCUDO_LEGAL desde #92) y usaba el tono consumidor/laboral
                # ("PROFECO / autoridad laboral / SAT-PRODECON"), MAL para un demo COMEX.
                _marco = _ESCUDO_MARCO.get(str(_ciudad).strip().upper(), "la ley aplicable")
                _cita_ley = (_cita_fuente + " de " + _marco) if _arts_fuente else _marco
                texto_bloqueado = (
                    "Sobre este punto me falta información para confirmártelo con total certeza "
                    "a partir de la fuente disponible, así que prefiero no afirmar algo que "
                    "pueda no ser exacto. Te recomiendo verificarlo directamente en "
                    + _cita_ley + ", o consultarlo con la autoridad correspondiente "
                    "(PROFECO, la autoridad laboral o el SAT/PRODECON según tu caso) antes de actuar."
                    + _criterios_txt
                )
            elif _metodo_guard == "anti_no_remision_alcohol_local" and _ciudad in ("", "CDMX"):
                texto_bloqueado = (
                    "Aunque tu acompañante esté sobrio y con licencia, el vehículo SÍ se remite "
                    "al depósito vehicular (corralón). La ley NO contempla la excepción de "
                    "\"copiloto sobrio\" para conducción bajo influencia del alcohol. Además, el "
                    "conductor recibe arresto administrativo inconmutable de 20 a 36 horas ante "
                    "el Juez Cívico, y 6 puntos de sanción en la licencia.\n\n"
                    "FUENTE: Art. 67 (remisión al depósito) y Art. 50 (límite de alcohol) — "
                    "Reglamento de Tránsito de la CDMX."
                )
            elif str(_ciudad).strip().upper() == "COMEX":
                # BUG 1 (#80) — COMEX NO es ruta escudo (conserva su pipeline agéntico
                # completo validado en #79 con 0 alucinación), pero su fallback NO debe
                # citar el "Reglamento de Tránsito". Fix aislado: marco legal aduanero,
                # sin tocar el ruteo de recuperación. Reversible.
                _marco_comex = "la Ley Aduanera / RGCE 2026 / T-MEC / IMMEX"
                _cita_comex = (
                    (_cita_fuente + " de " + _marco_comex)
                    if (_arts_fuente and _cita_fuente != "el Reglamento de Tránsito vigente")
                    else _marco_comex
                )
                texto_bloqueado = (
                    "Sobre este punto me falta información para confirmártelo con total certeza "
                    "a partir de la fuente disponible, así que prefiero no afirmar algo que "
                    "pueda no ser exacto. Te recomiendo verificarlo directamente en "
                    + _cita_comex + ", o consultarlo con la autoridad correspondiente "
                    "(SAT/ANAM, tu agente aduanal o un especialista en comercio exterior) antes de actuar."
                    + _criterios_txt
                )
            else:
                texto_bloqueado = (
                    "Sobre este punto me falta información para confirmártelo con total certeza "
                    "a partir de la fuente disponible, así que prefiero no afirmar algo que "
                    "pueda no ser exacto. Te recomiendo verificarlo directamente en "
                    + _cita_fuente + " del Reglamento de Tránsito, o consultarlo con la "
                    "autoridad correspondiente antes de actuar."
                )
            USO_GUARDRAIL = {
                "input_tokens":           0,
                "output_tokens":          0,
                "costo_usd":              0.0,
                "guardrail_interceptado": True,
                "guardrail_razon":        guard.get("razon", "sin cita valida"),
                "metodo":                 _metodo_guard,
                "respuesta_segura":       True,
                # DIAGNOSTICO DEFECTO B (HANDOFF_FIX_GLOBAL #19), $0 y aditivo: el
                # borrador de Sonnet SI se genero (por eso costo real de tokens > 0),
                # pero validar_groundedness lo bloqueo -> se descarta y NO se cobra
                # (blindaje anti-cache; api.py L521-532). Estos campos exponen el
                # borrador descartado y por que se bloqueo, para que la bateria pagada
                # sea diagnostica sin gasto extra. No afectan la cara al usuario ni el
                # cacheo (esas ramas leen guardrail_interceptado/respuesta_segura).
                "_diag_borrador_descartado": respuesta_texto,
                "_diag_arts_en_respuesta":   guard.get("arts_respuesta", []),
                "_diag_tokens_borrador":     {"inp": response.usage.input_tokens,
                                              "out": response.usage.output_tokens},
            }
            return texto_bloqueado, USO_GUARDRAIL

        # P1 FIX (HANDOFF FISCAL _10 §4.A) — si el guardrail aprobó por clave-aware
        # pero PODÓ una 'FUENTE: Art. N' huérfana, entregar la versión saneada (no
        # el borrador con la cita numérica mal-atribuida). $0, permit-only sobre texto.
        _saneada = guard.get("respuesta_saneada")
        if guard.get("fuente_podada") and _saneada:
            respuesta_texto = _saneada

        inp   = response.usage.input_tokens
        out   = response.usage.output_tokens
        # Capa A — sumar tokens de la regeneracion dirigida si se aplico (transparencia presupuesto B)
        inp  += _tokens_correccion["inp"]
        out  += _tokens_correccion["out"]
        costo = round((inp * 3.0 + out * 15.0) / 1_000_000, 6)

        # OPCION 3 — Self-Check Haiku: verificar cobertura y complementar si faltan elementos.
        # Solo se activa si hay categoria detectada (costo ~1 Haiku extra, solo si hay gaps).
        # Se lanza en paralelo con _API_POOL para no bloquear si la respuesta ya es completa.
        # ESCUDO LEGAL: el self-check busca los 4 elementos de una INFRACCION VIAL
        # (articulo, monto de multa, sancion accesoria, puntos de licencia). No aplica
        # a consumidor/laboral/fiscal -> se salta para no anexar complementos viales.
        _complemento = ""
        if not _es_escudo:
            _categoria_meta = meta_loop.get("categoria") if meta_loop else None
            _registros_meta = meta_loop.get("_registros") if meta_loop else None  # None ok
            # Necesitamos los registros — los recuperamos del indice cargado en cache
            try:
                _, _regs_sc, _ = cargar_indice(_ciudad)
            except Exception:
                _regs_sc = []
            _fut_sc = _API_POOL.submit(
                _self_check_haiku,
                query, respuesta_texto, chunks_seguros,
                _regs_sc, api_key, "", _categoria_meta,
            )
            try:
                _complemento = _fut_sc.result(timeout=22.0)
            except Exception:
                _complemento = ""

        # Fase D — Format-enforcer: normaliza el cuerpo de Sonnet a vinetas "- "
        # consistentes (cosmetico, $0, con garantia anti-perdida). No toca las
        # advertencias ni el complemento del self-check (se anexan sin alterar).
        respuesta_texto = _normalizar_a_vinetas(respuesta_texto)
        # Pendiente #2: anotar pesos SOLO en federal, determinista, DESPUES del guardrail
        # (asi los pesos no disparan validar_groundedness; no estan literales en el corpus).
        # CDMX intacto (FIX C: prohibicion de pesos en el SYSTEM_PROMPT sigue vigente).
        respuesta_texto = _anotar_pesos_federal(respuesta_texto, _ciudad)
        # HANDOFF #25 (Hallazgo A): traducir la autoridad federal a "Guardia Nacional"
        # en la cara visible (determinista, solo familia FEDERAL, CDMX intacto). Va
        # DESPUES del guardrail/anotacion de pesos: es post-proceso de salida, no toca
        # el corpus ni las citas de articulo. Idempotente.
        respuesta_texto = _normalizar_autoridad_federal(respuesta_texto, _ciudad)

        return _advertencia_loop + _advertencia_degradacion + respuesta_texto + _complemento, {
            "input_tokens":  inp,
            "output_tokens": out,
            "costo_usd":     costo,
            "guardrail_interceptado": False,
            "correccion_determinista": _correccion_aplicada,
        }
    except anthropic.APITimeoutError:
        return (
            "La consulta tardó demasiado y no obtuvo respuesta del modelo. "
            "Intenta reformular la pregunta de forma más específica o reduce el "
            "número de fragmentos en la configuración lateral."
        ), USO_ERROR
    except anthropic.AuthenticationError:
        return (
            "API Key de Anthropic inválida o expirada. "
            "Verifica tu clave en la sección de configuración lateral."
        ), USO_ERROR
    except anthropic.RateLimitError:
        return (
            "Se alcanzó el límite de solicitudes de Anthropic. "
            "Espera unos segundos y vuelve a intentarlo."
        ), USO_ERROR
    except anthropic.APIConnectionError:
        return (
            "No se pudo conectar con los servidores de Anthropic. "
            "Verifica tu conexión a internet e intenta de nuevo."
        ), USO_ERROR
    except anthropic.APIStatusError as e:
        codigo = getattr(e, "status_code", "?")
        return (
            f"Error del servidor Anthropic (HTTP {codigo}). "
            "Intenta de nuevo en unos momentos."
        ), USO_ERROR
    except Exception as e:
        return (
            f"Error inesperado al generar la respuesta: {type(e).__name__}: {e}"
        ), USO_ERROR


# ---------------------------------------------------------------------------
# OPCION 3 — Self-Check Haiku post-Sonnet
# Despues de que Sonnet genera la respuesta, Haiku evalua si contiene los
# 4 elementos obligatorios de una infraccion de transito:
#   (a) articulo infringido, (b) monto de multa, (c) sancion accesoria,
#   (d) puntos a matricula/licencia.
# Si faltan elementos, Haiku realiza una busqueda dirigida adicional y
# Sonnet genera un parrafo complementario que se anexa a la respuesta.
# Costo extra: ~1 llamada Haiku + 0-1 busqueda FAISS + 0-1 llamada Sonnet
# Latencia extra: +2-4 seg solo si faltan elementos (no siempre se activa)
# ---------------------------------------------------------------------------

_SELFCHECK_SYSTEM = """\
Eres un evaluador de respuestas legales de transito CDMX. 
Recibes una respuesta generada y evaluas si contiene EXACTAMENTE 4 elementos.
Responde SOLO con JSON valido, sin texto extra:
{"articulo": true/false, "monto_multa": true/false, "sancion_accesoria": true/false, "puntos_licencia": true/false, "faltantes": ["lista de nombres de elementos faltantes"]}
- articulo: la respuesta menciona un numero de articulo del reglamento
- monto_multa: la respuesta menciona UMA, pesos o monto economico de la multa
- sancion_accesoria: menciona retencion de placa, corralon, deposito, inmovilizacion, arresto o puntos
- puntos_licencia: menciona puntos a la licencia o matricula
Si un elemento no aplica al caso (ej. alcohol no tiene retencion de placa en todos los casos), marcarlo como true de todas formas."""

_SELFCHECK_USER = """\
CONSULTA ORIGINAL: {query}

RESPUESTA GENERADA:
{respuesta}

Evalua si la respuesta incluye los 4 elementos. Responde solo con JSON."""

_SELFCHECK_RETRY_SYSTEM = """\
Eres un complementador estricto de respuestas legales del Reglamento de Transito CDMX.
REGLA ABSOLUTA: Solo puedes escribir informacion que este TEXTUALMENTE en los FRAGMENTOS
DEL REGLAMENTO que se te proporcionan. Cero inferencias. Cero extrapolaciones. Cero datos
de memoria general. Si el dato faltante NO aparece en los fragmentos, responde con cadena
vacia "". No inventes montos, puntos, plazos ni articulos que no esten en los fragmentos.
Si incluyes informacion no presente en los fragmentos, el sistema falla gravemente.
Empieza con: "Informacion adicional:" solo si tienes datos textuales de los fragmentos."""

_SELFCHECK_RETRY_USER = """\
CONSULTA: {query}

RESPUESTA YA DADA AL USUARIO:
{respuesta}

ELEMENTOS FALTANTES A COMPLETAR: {faltantes}

FRAGMENTOS DEL REGLAMENTO (UNICA FUENTE PERMITIDA):
{contexto_extra}

INSTRUCCION: Si los elementos faltantes NO aparecen textualmente en los fragmentos de
arriba, responde con exactamente: ""
Si SI aparecen, agrega 1-2 lineas con "Informacion adicional:" citando el articulo.
No repitas lo que ya dijo la respuesta. No inventes nada que no este en los fragmentos."""


def _self_check_haiku(
    query: str,
    respuesta: str,
    chunks: list,
    registros: list,
    api_key: str,
    filtro_ciudad: str = "",
    categoria: Optional[str] = None,
) -> str:
    """OPCION 3 — Self-Check Haiku: verifica cobertura de la respuesta.
    Si detecta elementos faltantes, hace una busqueda dirigida y genera
    un parrafo complementario con Haiku. Retorna texto adicional o ''.
    """
    if not api_key:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        return ""

    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key, max_retries=0)

        # Paso A: evaluar cobertura
        def _llamar_check():
            return client.messages.create(
                model="claude-haiku-4-5",
                temperature=0.0,
                max_tokens=150,
                system=_SELFCHECK_SYSTEM,
                messages=[{"role": "user", "content": _fmt(
                    _SELFCHECK_USER, query=query[:300], respuesta=respuesta[:800]
                )}],
                timeout=12.0,
            )

        resp_check = _API_POOL.submit(_con_jitter_retry(_llamar_check)).result(timeout=18.0)
        txt_check  = resp_check.content[0].text.strip()

        _m = re.search(r"\{[\s\S]*?\}", txt_check)
        if not _m:
            return ""

        datos = json.loads(_m.group())
        faltantes = datos.get("faltantes", [])

        # Si no faltan elementos o la respuesta ya es completa, salir
        elementos_faltantes = [f for f in faltantes if f]
        if not elementos_faltantes:
            return ""

        # Paso B — conciencia de corpus (PROP 4):
        # Antes de tocar registros/FAISS, verificar si los datos faltantes ya
        # existen en el texto de los chunks YA recuperados por el pipeline.
        # Si estan ahi y Sonnet no los cito, generamos el complemento desde los
        # mismos chunks — cero busqueda extra.  Solo si NO estan en el texto
        # actual vamos al indice completo (FUENTE 2).
        _texto_chunks_actuales = " ".join(
            _normalizar_para_match(c.get("chunk", {}).get("texto", ""))
            for c in chunks
        )
        # Patrones basicos que indican presencia del dato en el corpus recuperado
        _PATRON_ARTICULO   = re.compile(r"\barticulo\s*\d+|\bart\.?\s*\d+", re.I)
        _PATRON_MULTA      = re.compile(r"\buma\b|\bmulta\b|\bsancion\b|\bimporte\b|\bpesos\b", re.I)
        _PATRON_PUNTOS     = re.compile(r"\bpunto[s]?\b.*\blicencia\b|\blicencia\b.*\bpunto[s]?\b", re.I)
        _PATRON_SANCION    = re.compile(r"\binmoviliz|\bremision\b|\bdeposito\b|\bcorralon\b", re.I)
        _FALTANTE_CUBIERTO = {
            "articulo":         bool(_PATRON_ARTICULO.search(_texto_chunks_actuales)),
            "multa":            bool(_PATRON_MULTA.search(_texto_chunks_actuales)),
            "puntos":           bool(_PATRON_PUNTOS.search(_texto_chunks_actuales)),
            "sancion accesoria": bool(_PATRON_SANCION.search(_texto_chunks_actuales)),
        }
        # Filtrar: solo mantener faltantes cuyo dato NO esta ya en los chunks
        elementos_faltantes = [
            f for f in elementos_faltantes
            if not any(_FALTANTE_CUBIERTO.get(clave, False)
                       for clave in _FALTANTE_CUBIERTO
                       if clave in _normalizar_para_match(f))
        ]
        if not elementos_faltantes:
            # El dato estaba en los chunks — generar complemento desde los mismos
            # chunks sin ninguna llamada FAISS ni Haiku de busqueda adicional.
            # Solo si el contexto actual lo soporta generamos el complemento.
            _ctx_solo_chunks = "\n\n".join(
                f"[Art.{c['chunk'].get('articulo','?')}] {c['chunk'].get('texto','')[:300]}"
                for c in chunks[:5]
            )
            def _llamar_complemento_directo():
                return client.messages.create(
                    model="claude-haiku-4-5",
                    temperature=0.0,
                    max_tokens=120,
                    system=_SELFCHECK_RETRY_SYSTEM,
                    messages=[{"role": "user", "content": _fmt(
                        _SELFCHECK_RETRY_USER,
                        query=query[:300],
                        respuesta=respuesta[:600],
                        faltantes=", ".join([f for f in faltantes if f]),
                        contexto_extra=_ctx_solo_chunks,
                    )}],
                    timeout=15.0,
                )
            resp_directo = _API_POOL.submit(_con_jitter_retry(_llamar_complemento_directo)).result(timeout=20.0)
            comp_directo = resp_directo.content[0].text.strip()
            if comp_directo in ('""', "''", "", '""') or not comp_directo.startswith("Informacion"):
                return ""
            return "\n\n" + comp_directo

        # Paso B2: construir contexto usando PRIMERO los chunks ya rescatados por el pipeline
        # (chunks = resultado del reranker, son la unica fuente autorizada).
        # El mapa de categoria se usa SOLO como fallback si los chunks rescatados no
        # contienen artículos de la categoria — y aun asi pasamos max_tokens corto
        # para que Haiku no pueda inventar nada que no este en el texto crudo.
        chunks_extra: list = []

        # FUENTE 1 — chunks que el pipeline ya rescato (max confianza, son los validados)
        for c in chunks:
            chunks_extra.append(c)
        ids_ya = {c.get("chunk", {}).get("id", "") for c in chunks_extra}

        # FUENTE 2 — articulos obligatorios de la categoria que NO llegaron al top-k
        # Solo se agregan si no saturamos ya con 5 chunks de fuente 1
        if len(chunks_extra) < 5 and categoria and categoria in _CATEGORIA_ARTICULOS:
            art_index: Dict[str, list] = {}
            for reg in registros:
                a = str(reg.get("articulo", "")).strip()
                if a:
                    art_index.setdefault(a, []).append(reg)

            for art in _CATEGORIA_ARTICULOS[categoria]:
                for reg in art_index.get(art, []):
                    rid = reg.get("id", "")
                    if rid and rid not in ids_ya:
                        chunks_extra.append({"chunk": reg})
                        ids_ya.add(rid)
                        if len(chunks_extra) >= 8:
                            break
                if len(chunks_extra) >= 8:
                    break

        if not chunks_extra:
            # Sin ningun chunk disponible: no hay base para complementar sin alucinar
            return ""

        _ctx_extra = "\n\n".join(
            f"[Art.{c['chunk'].get('articulo','?')}] {c['chunk'].get('texto','')[:300]}"
            for c in chunks_extra[:5]
        )

        # Paso C: generar complemento con Haiku (mas economico que Sonnet)
        def _llamar_retry():
            return client.messages.create(
                model="claude-haiku-4-5",
                temperature=0.0,
                max_tokens=120,  # reducido: menos tokens = menos espacio para alucinar
                system=_SELFCHECK_RETRY_SYSTEM,
                messages=[{"role": "user", "content": _fmt(
                    _SELFCHECK_RETRY_USER,
                    query=query[:300],
                    respuesta=respuesta[:600],
                    faltantes=", ".join(elementos_faltantes),
                    contexto_extra=_ctx_extra,
                )}],
                timeout=15.0,
            )

        resp_retry = _API_POOL.submit(_con_jitter_retry(_llamar_retry)).result(timeout=20.0)
        complemento = resp_retry.content[0].text.strip()
        # Filtrar respuesta vacia ("" literal) que Haiku emite cuando no hay datos textuales
        if complemento in ('""', "''", "", '""'):
            return ""
        # Filtrar si Haiku empezo con "" (sin datos) pero agrego texto igual
        if complemento.startswith('""') or not complemento.startswith("Informacion"):
            return ""
        if complemento:
            return "\n\n" + complemento
        return ""

    except Exception as _exc:
        # Self-check es opcional — si falla, la respuesta original se entrega igual
        import datetime as _dt_sc
        _ts = _dt_sc.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        print(f"[SELFCHECK_SKIP] {_ts} | {type(_exc).__name__}: {str(_exc)[:80]}")
        return ""


def _podar_fuente_huerfana(respuesta: str, arts_contexto_exp: set, claves_validas: set) -> tuple:
    """P1 FIX (opción B, HANDOFF FISCAL _10 §4.A) — poda de FUENTE numérica huérfana.

    Cuando el grounding se logró SÓLO por clave-aware (tesis del pool citada
    verbatim), la respuesta puede arrastrar una línea 'FUENTE: Art. N ... Ley ...'
    cuyo N NO está en el contexto recuperado (mal-atribución de fuente, no
    alucinación pura: el '80' del bug P1 existe solo como cita-cruzada dentro de
    OTRO documento). El guardrail binario a nivel-respuesta avalaba TODA la
    respuesta por la clave válida, incluida esa FUENTE numérica que nadie verificó.

    Aquí se PODA determinísticamente ($0) esa atribución numérica huérfana y se
    CONSERVA el criterio jurisprudencial (la clave de tesis real del pool). El
    abogado se queda con la tesis correcta, no con un artículo equivocado.

    Reglas de seguridad:
    - Solo actúa sobre líneas que contienen 'FUENTE' + 'art'.
    - Solo poda si TODOS los artículos afirmados en esa línea son huérfanos
      (si al menos uno está en el contexto, la línea tiene respaldo real → intacta).
    - Si la línea trae una clave de tesis válida, se reescribe a criterio-only;
      si no, se elimina la línea (el cuerpo ya discute el criterio).
    - Permit-only sobre el TEXTO: nunca agrega una cita nueva, solo quita una falsa.

    Devuelve (respuesta_posiblemente_podada, podado_bool).
    """
    from router.legal_ids import expandir_conjunto as _exp
    lineas = respuesta.split("\n")
    out = []
    cambiado = False
    for ln in lineas:
        if re.search(r"\bFUENTE\b", ln, re.I) and re.search(r"art", ln, re.I):
            arts_ln = set(re.findall(r"art(?:[ií]culo)?\.?\s*(\d+)", ln, re.I))
            if arts_ln:
                huerfanos = {a for a in arts_ln if not (_exp({a}) & arts_contexto_exp)}
                if huerfanos == arts_ln:  # TODA la atribución numérica es huérfana
                    claves_en_ln = {c for c in claves_validas if c and c in ln}
                    cambiado = True
                    if claves_en_ln:
                        out.append("FUENTE (criterio jurisprudencial): " + "; ".join(sorted(claves_en_ln)))
                    # si no hay clave en la línea, se elimina por completo
                    continue
        out.append(ln)
    return (("\n".join(out), True) if cambiado else (respuesta, False))


def validar_groundedness(query: str, chunks: list, respuesta: str, api_key: str, arts_garantizados: Optional[set] = None, ciudad: str = "") -> Dict:
    """ Guardrail final en dos capas (Cambio 1 — Fase 11.2).

    arts_garantizados: articulos cuya cita esta RESPALDADA por una correccion
    determinista ya aplicada (verificador_caso / verificador_grounding). Esos
    articulos provienen de reglas/mapa verificados contra la fuente, NO de la
    imaginacion del modelo, por lo que el guardrail debe tratarlos como grounded
    aunque no aparezcan en los chunks recuperados (evita que el guardrail vete una
    correccion legal correcta — ej. Art.44 inyectado para 'menor conduce VEMEPE'
    cuando la recuperacion no trajo el articulo de licencias).
    """
    if not respuesta.strip():
        return {"grounded": False, "razon": "respuesta vacia", "metodo": "local"}

    arts_garantizados = {str(a).strip() for a in (arts_garantizados or set()) if str(a).strip()}

    contexto = "\n".join(
        c.get("chunk", {}).get("texto", "") for c in chunks
    )[:5000]

    # --- CAPA 1: Heuristica local ---
    # FIX B: canonicalizar montos (N-M <-> N a M) en AMBOS lados antes de cualquier
    # comparacion para que el overlap de terminos no rechace una cita correcta por
    # formato de rango. No afecta la deteccion de exencion (regex sobre texto sin
    # digitos de rango) ni la extraccion de articulos.
    respuesta_n = _normalizar_montos(_normalizar_para_match(respuesta))
    contexto_n  = _normalizar_montos(_normalizar_para_match(contexto))

    # -----------------------------------------------------------------------
    # FIX #2 (Jun 2026) — GUARDRAIL ANTI-EXCEPCION INVENTADA. (Fase 11.2)
    # Bug raiz Q9 (la mas peligrosa): la respuesta afirmo "tu amigo sobrio SI puede
    # llevarse el carro — NO va al corralon, el Art.51 lo permite". Esa EXENCION no
    # existe en el texto; el modelo la invento y le pego un numero de articulo real.
    # El guardrail de articulo no la caza porque el Art.51 SI esta en el contexto
    # (solo que NO dice eso). Regla determinista, $0, GLOBAL (no por-caso):
    #   Si la RESPUESTA asevera que una consecuencia NO aplica (no remision / no
    #   corralon / "puede llevarse el vehiculo" / queda exento / Art.X lo permite)
    #   ENTONCES el CONTEXTO debe contener lenguaje literal de exencion (salvo,
    #   excepto, exento, "no sera remitido", para evitar, a menos que). Si NO hay
    #   respaldo textual de exencion en los fragmentos, se BLOQUEA: el modelo se
    #   esta inventando la salvedad. Vive en validar_groundedness, asi que protege
    #   AMBAS rutas (router en vivo + hibrido) sin tocar el bucle agentico.
    # Corre ANTES de la logica de articulo para que ninguna ruta lo evada.
    if _PAT_EXENCION_RESPUESTA.search(respuesta_n) and not _PAT_EXENCION_CONTEXTO.search(contexto_n):
        return {
            "grounded": False,
            "razon":    "la respuesta afirma una excepcion/exencion sin respaldo textual en el contexto (posible alucinacion de salvedad)",
            "accion":   "bloquear",
            "metodo":   "anti_excepcion_local",
            "arts_respuesta":   [],
            "arts_verificados": [],
        }

    # -----------------------------------------------------------------------
    # R3 (Jun 2026) — GUARD DEDICADO alucinacion de NO-REMISION por ALCOHOL.
    # Acotado al dominio alcohol (query+contexto) para NO re-romper Art.95 solo-multa
    # (el see-saw que FIX A intento evitar). Si el caso es de alcohol y la respuesta
    # niega la remision / afirma que un acompanante puede llevarse el vehiculo, exige
    # que el CONTEXTO contenga la exencion REAL del Art.68 (toxicas/peligrosas/
    # discapacidad). Sin ese respaldo textual, es la alucinacion de salvedad peligrosa
    # (Q5) y se bloquea. Vive en validar_groundedness => protege router + hibrido.
    _texto_dominio = respuesta_n + " " + contexto_n
    if (_PAT_DOMINIO_ALCOHOL.search(_texto_dominio)
            and _PAT_NEGACION_REMISION_ALCOHOL.search(respuesta_n)
            and not (_PAT_EXENCION_ALCOHOL_REAL.search(respuesta_n)
                     and _PAT_EXENCION_ALCOHOL_REAL.search(contexto_n))):
        return {
            "grounded": False,
            "razon":    "alcohol: la respuesta niega la remision del vehiculo sin la exencion real del Art.68 (toxicas/peligrosas/discapacidad) — alucinacion de salvedad peligrosa",
            "accion":   "bloquear",
            "metodo":   "anti_no_remision_alcohol_local",
            "arts_respuesta":   [],
            "arts_verificados": [],
        }

    # -----------------------------------------------------------------------
    # CAPA 2 (Jun 2026) — CITA NUMERADA DE LEY EXTERNA NO RESPALDADA. (Fase 11.2)
    # Bug raiz Q5-tractocamion: la respuesta cito "(Art. 178 CPF)" por desobediencia.
    # El corpus NO numera leyes externas (solo dice "a disposicion del Ministerio
    # Publico" / "conforme al Codigo Penal" sin numero), asi que ese 178 es invencion.
    # El guardrail de articulo NO lo caza porque el REGLAMENTO si tiene un Art.178
    # (peatones): colision de numero entre dos leyes. Corre ANTES de la logica de
    # articulo para que ninguna ruta lo evada. Determinista, $0, GLOBAL (router+hibrido).
    _ley_ext = _cita_ley_externa_no_respaldada(respuesta_n, contexto_n)
    if _ley_ext is not None:
        _num, _ley = _ley_ext
        return {
            "grounded": False,
            "razon":    (f"cita un numero de articulo (Art.{_num}) de una ley externa "
                         f"('{_ley}') que no aparece en el contexto; el reglamento no numera "
                         f"leyes externas (posible alucinacion por colision de numero)"),
            "accion":   "bloquear",
            "metodo":   "anti_cita_ley_externa_local",
            "arts_respuesta":   [],
            "arts_verificados": [],
        }

    menciona_fuente = bool(re.search(
        r"\barticulo\b|\bfraccion\b|\bfragmento\b|\bfuente\b",
        respuesta_n,
    ))
    terminos_resp = set(re.findall(r"\b[a-z0-9]{5,}\b", respuesta_n))
    terminos_ctx  = set(re.findall(r"\b[a-z0-9]{5,}\b", contexto_n))
    overlap = len(terminos_resp & terminos_ctx) / max(len(terminos_resp), 1)

    # R2 (Ago 2026, HANDOFF_FIX_GLOBAL #17) — PARSER ÚNICO reemplaza el regex roto.
    # Antes: re.findall(r"(?:art(?:iculo)?\.?\s*)(\d+)") exigía la palabra "art" y
    # solo capturaba \d+ (perdía "Regla 2.5.1", "numeral 5.3", "13-A", "6o"). Ahora
    # extraer_ids_de_texto cosecha las 5 familias de ID (auditoría §1) en prosa Y en
    # chunk, SIN gating por rama. Superset compatible: "art 62" sigue dando {"62"},
    # así que el carril vial ve el mismo comportamiento (probe tests/probe_parser_ids_global.py).
    from router.legal_ids import extraer_ids_de_texto as _extraer_ids
    arts_en_respuesta = _extraer_ids(respuesta_n)
    arts_en_contexto = set(
        str(item.get("chunk", {}).get("articulo", "")).strip()
        for item in chunks
        if item.get("chunk", {}).get("articulo", "")
    )
    # R1b (Jun 2026) — COSECHA DEL NUMERO DE ARTICULO DESDE EL TEXTO DEL CHUNK.
    # Bug raiz Q7/Q8 (Uber-aeropuerto): router/aeropuerto.py reescribe en runtime el
    # campo metadata 'articulo' a etiquetas NO numericas (AERO-AMPARO / AERO-SCJN /
    # AERO-DECRETO) para dar a cada columna del escudo su propio grupo en el agrupador
    # del generador. El strip de prefijo (R1) deja 'AMPARO'/'SCJN'/'DECRETO' -> el
    # numero REAL del articulo (ej. 67 'Improcedencia del cobro') se PIERDE de la
    # metadata. Cuando Sonnet cita correctamente 'Art. 67', el guardrail no lo halla
    # en arts_en_contexto y BLOQUEA una respuesta CORRECTA con costo $0 (sintoma
    # exacto del baseline). Se cosecha SOLO del ENCABEZADO ESTRUCTURAL '[Art. N ...]'
    # que el pipeline de chunking inyecta al inicio de cada fragmento. Ese corchete
    # NUNCA aparece en prosa: las referencias cruzadas del texto legal se escriben
    # 'el articulo 10' / 'articulo 44 de este reglamento' (sin corchete), por lo que
    # esta cosecha solo agrega el articulo PROPIO del chunk -> convierte un falso
    # bloqueo en permitir, jamas filtra una cita alucinada (verificado por la probe
    # tests/probe_noregresion_r1b.py: 0 fugas en 876 chunks CDMX, donde la variante
    # laxa 'Articulo N.' SI filtraba el cross-ref 'articulo 10.'). Simetrico a la
    # cosecha de FRACCIONES desde el texto (_PAT_FRAC_TEXTO, mas abajo). Global
    # (beneficia colecciones con prefijo AERO-/SA-/TABULADOR-).
    _PAT_ART_TEXTO = re.compile(r"\[\s*art\.?\s*(\d+)", re.I)
    for item in chunks:
        _txt_ch = item.get("chunk", {}).get("texto", "") or ""
        for _m in _PAT_ART_TEXTO.finditer(_txt_ch):
            if _m.group(1):
                arts_en_contexto.add(_m.group(1))
    # Los articulos garantizados por una correccion determinista cuentan como
    # presentes en el contexto (respaldo verificado contra la fuente).
    arts_en_contexto |= arts_garantizados
    art_verificado = bool(arts_en_respuesta and arts_en_respuesta & arts_en_contexto)

    arts_con_score_ok: set = set()
    scores_presentes = [
        item.get("rerank_score", "")
        for item in chunks
        if item.get("rerank_score", "") != ""
    ]
    hay_scores_reales = bool(scores_presentes and max(
        (float(s) for s in scores_presentes if s != ""), default=0.0
    ) > 0.0)
    
    if hay_scores_reales:
        for item in chunks:
            sc_raw = item.get("rerank_score", "")
            try:
                if float(sc_raw) >= MIN_RERANK_SCORE:
                    art_chunk = str(item.get("chunk", {}).get("articulo", "")).strip()
                    if art_chunk:
                        arts_con_score_ok.add(art_chunk)
            except (TypeError, ValueError):
                pass
    # FIX: chunks inyectados por keyword no pasan por el reranker y no tienen
    # rerank_score. El guardrail no los ve en arts_con_score_ok y bloquea la
    # respuesta aunque Art 30 este en el contexto. Solución: tratar chunks
    # inyectados como si tuvieran score maximo para el guardrail.
    for item in chunks:
        if item.get("_inyectado_keyword"):
            art_chunk = str(item.get("chunk", {}).get("articulo", "")).strip()
            if art_chunk:
                arts_con_score_ok.add(art_chunk)
                hay_scores_reales = True  # asegurar que la rama de scores se active

    # Articulos garantizados por una correccion determinista: respaldados contra
    # la fuente, cuentan como score-ok (no dependen de recuperacion/reranker).
    if arts_garantizados:
        arts_con_score_ok |= arts_garantizados
        hay_scores_reales = True

    # -----------------------------------------------------------------------
    # R1 (Jun 2026) — NORMALIZAR PREFIJO DE COLECCION antes de comparar articulos.
    # router/aeropuerto.py y router/servicios_auxiliares.py renombran en RUNTIME el
    # articulo de cada chunk a 'AERO-<n>' / 'SA-<n>' / 'TABULADOR-<x>' para evitar la
    # colision del Art.62 en el agrupador del generador (_seleccionar_chunks...). Pero
    # la RESPUESTA cita el numero pelado ("36", "62"), asi que la comparacion por
    # igualdad exacta fallaba ('36' != 'AERO-36') y bloqueaba respuestas correctas
    # (falsos positivos Q8/Q11). Aqui se quita el prefijo SOLO para la comparacion de
    # grounding; el prefijo sigue intacto en el chunk (no rompe el agrupador).
    _re_pref = re.compile(r"^(?:AERO|SA|TABULADOR)-", re.I)
    arts_en_contexto  = {_re_pref.sub("", a) for a in arts_en_contexto}
    arts_con_score_ok = {_re_pref.sub("", a) for a in arts_con_score_ok}

    # -----------------------------------------------------------------------
    # R1d (Jul 2026, HANDOFF #93) — NORMALIZACION AMPLIA DE FORMATO DE ID DE
    # ARTICULO para las ramas COMEX y FISCAL-SAT. Sustituye y generaliza a R1c
    # (#88), que solo cubria COMEX y el "entero lider" y era insuficiente.
    # DIAGNOSTICO (scripts/_probe_guardrail_veto_93.py): estas ramas guardan el
    # campo metadata 'articulo' en formatos que NO son el entero pelado que cosecha
    # el regex de la respuesta (r"art\.?\s*(\d+)" -> "15"/"167"):
    #   - reglas dotted con prefijo de coleccion: 'RGCE-7.1.2', 'RMF-2.7.7.2.1',
    #     'INSTRUCTIVOCOM-2.4.1.2', 'IMMEX-s19', 'IMMEX-s31'
    #   - sufijo alfabetico:  '15-B', '29-A', '288-A', '137 bis', '19-C'
    #   - punto final:        '167.', '275.', '29.', '100.'
    # La igualdad exacta fallaba ('15' != 'IMMEX-s19', '167' != '167.') y el
    # guardrail VETABA respuestas COMEX/FISCAL correctas con costo $0 (mismo sintoma
    # y misma clase que R1/R1b/R1c, distinta variante de formato). Aqui se AGREGAN
    # (nunca se reemplazan) TODAS las formas comparables de cada ID a AMBOS lados,
    # SOLO para COMEX/FISCAL (el dominio vial y las demas ramas quedan intactos).
    # Solo puede convertir un falso-bloqueo en permitir; los guards anti-alucinacion
    # (excepcion inventada, cita de ley externa, alcohol) ya corrieron ARRIBA y NO
    # se relajan. PITFALL cubierto: la normalizacion es "misma familia de ID", no
    # "cualquier numero" — un 'Art. 999' inventado sigue sin matchear porque 999 no
    # es forma comparable de ningun ID del contexto (verificado por la probe
    # tests/probe_noregresion_r1d.py sobre el corpus COMEX/FISCAL real).
    #
    # R2 (Ago 2026, HANDOFF_FIX_GLOBAL #17) — GATE ELIMINADO. Antes esta expansión
    # solo corría para COMEX/FISCAL-SAT; ese gating ERA el bug estructural: el
    # problema no es por rama sino por DOCUMENTO (cualquier rama puede traer un doc
    # punteado — NOM, tratado, regla). expandir_conjunto es permit-only y monotónico
    # (solo AGREGA formas de la misma familia; jamás inventa un número ajeno), así que
    # aplicarlo a TODAS las ramas es seguro: un 'Art. 999' inventado sigue sin matchear.
    # Para el carril vial (IDs enteros pelados) formas_comparables("62")=={"62"}, así
    # que es un no-op — el path vial no cambia (probe tests/probe_parser_ids_global.py).
    if True:  # universal — el parser único ya no gatea por rama (R2)
        # R1e (Jul 2026, HANDOFF #96) — AGREGA el prefijo T-MEC al normalizador de
        # ID. El corpus guarda los articulos del T-MEC como 'TMEC<cap>-<id punteado>'
        # ('TMEC4-4.5', 'TMEC4-4.19'). Sin este prefijo, R1d no reducia 'TMEC4-4.5' a
        # sus formas comparables ('4.5' / '4'), y como Sonnet cita 'Art. 4.5' cuyo
        # regex de entero lider extrae solo '4', la interseccion quedaba vacia y el
        # guardrail VETABA una cita CORRECTA (bug Q1-TMEC diagnosticado $0 en el #96:
        # doc TMEC_04 recuperado y en el top-8, pero declinado por este falso bloqueo).
        # Misma clase y mismo caracter permit-only que R1/R1b/R1c/R1d: solo convierte
        # bloqueo-falso en permitir; los guards anti-alucinacion corrieron ARRIBA. El
        # patron 'TMEC\d+-' es especifico de la familia (no matchea numeros ajenos).
        #
        # R1f (Ago 2026, HANDOFF #97) — AGREGA 6 prefijos de coleccion COMEX que
        # quedaban FUERA del normalizador y por tanto el guardrail aun podia VETAR
        # falsamente una cita correcta (misma clase que el bug Q1-TMEC del #96). La
        # auditoria $0 de la Seccion 4 midio ~2,744 chunks COMEX con estos prefijos
        # huerfanos en metadata.json: 'ANEXO1DELASRGC-…' (2022), 'ANEXO20GUIADEL-…'
        # (237), 'CARTAPORTE-…' (182, ¡producto C!), 'NOTASNACIONALE-…' (149),
        # 'DOFLIGIE-…' (86), 'ANEXO5DELASRGC-…' (68). El sufijo real tras el guion es
        # 's<N>' (p.ej. 'CARTAPORTE-s1') o 'preambulo'; al quitar el prefijo, la regla
        # 5 de _formas_art ('s19'->'19') ya cosecha el numero base. 'ANEXO\d+DELASRGC'
        # cubre ANEXO1 y ANEXO5 de un golpe. Permit-only, aislado a COMEX/FISCAL, NO
        # toca chunker ni indice ni el carril vial; matematicamente solo puede
        # convertir bloqueo-falso->permitir (los 3 guards anti-alucinacion corren
        # ARRIBA y no se relajan). FISCAL-SAT no tiene prefijos alfabeticos -> intacto.
        # R1d/e/f consolidados en router/legal_ids.py (SPEC §6, HANDOFF #8):
        # la logica permit-only vive en el modulo unico; los historicos R1a-R1f
        # quedan documentados en router/legal_ids.py (ver formas_comparables).
        from router.legal_ids import expandir_conjunto as _expandir_ids
        arts_en_contexto  = _expandir_ids(arts_en_contexto)
        arts_con_score_ok = _expandir_ids(arts_con_score_ok)
        arts_en_respuesta = _expandir_ids(arts_en_respuesta)
    # RECOMPUTAR art_verificado con el contexto YA normalizado. Se calculo arriba
    # (~3995) ANTES de quitar el prefijo, asi que para chunks AERO-/SA-/TABULADOR-
    # daba False ('62' != 'SA-62') aunque el articulo SI este en el contexto. Eso
    # forzaba par_verificado=False y una escalada INNECESARIA a Haiku (gasto real)
    # que ademas bloqueaba la respuesta correcta (bug Q11 tabulador federal). Con el
    # recalculo, el caso se resuelve en la heuristica local ($0) y queda grounded.
    art_verificado = bool(arts_en_respuesta and arts_en_respuesta & arts_en_contexto)

    if arts_en_respuesta:
        if hay_scores_reales and arts_con_score_ok:
            grounded_local = bool(arts_en_respuesta & arts_en_contexto)
        else:
            grounded_local = art_verificado
    else:
        # Sin citas de articulo explicitas: usar solo overlap de terminos.
        # Bug 5 fix: no exigir que mencione "articulo/fraccion" — el LLM puede
        # responder de forma directa sin citar formalmente y ser igualmente grounded.
        grounded_local = overlap >= 0.15

    # -----------------------------------------------------------------------
    # R1g (Ago 2026, HANDOFF EVAL #15) — RAMA CLAVE-AWARE PARA JURISPRUDENCIA.
    # Gated a COMEX/FISCAL-SAT (unicas ramas con indice -JURISPRUDENCIA). Si la
    # respuesta cita LITERALMENTE una CLAVE de tesis que esta en el pool recuperado,
    # cuenta como grounded-por-criterio: el valor de una tesis es el criterio
    # (clave/organo/epoca) que interpreta un precepto, no un entero de articulo, y el
    # guardrail numerico-centrico era estructuralmente ciego a ella (7 declinaciones
    # falsas medidas; 3 flips reales en la bateria #15). Permit-only y AIRTIGHT: el
    # match es verbatim contra la metadata REALMENTE recuperada -> imposible alucinar
    # una clave que no este en el pool (probado: 0 claves fuera de pool en 10 queries).
    # Los 3 guards anti-alucinacion (excepcion inventada, ley externa, alcohol) ya
    # corrieron ARRIBA y NO se relajan. Solo puede convertir bloqueo-falso->permitir.
    # R2 (Ago 2026, HANDOFF_FIX_GLOBAL #17) — GATE ELIMINADO también aquí. La
    # clave-aware es permit-only y AIRTIGHT (match verbatim contra el pool realmente
    # recuperado), y solo dispara si hay chunks tipo 'tesis' con 'clave' en el pool —
    # condición que solo se cumple en ramas con índice -JURISPRUDENCIA. Gatear por
    # (COMEX, FISCAL-SAT) era el mismo bug estructural que R2 elimina: cualquier rama
    # nueva con jurisprudencia (LABORAL, CONSUMIDOR...) quedaría ciega. Sin gate, el
    # guard es universal y sigue siendo imposible de alucinar (0 claves fuera de pool).
    _claves_por_criterio: set = set()
    if not grounded_local:
        _claves_pool = {
            str(item.get("chunk", {}).get("clave", "")).strip()
            for item in chunks
            if str(item.get("chunk", {}).get("tipo", "")).strip().lower() == "tesis"
            and str(item.get("chunk", {}).get("clave", "")).strip()
        }
        if _claves_pool:
            from router.legal_ids import claves_citadas_en_pool as _claves_aware
            _claves_por_criterio = _claves_aware(respuesta, _claves_pool)
            if _claves_por_criterio:
                grounded_local = True

    razon_local = "" if grounded_local else (
        f"articulos citados {sorted(arts_en_respuesta)} no encontrados en contexto "
        f"(contexto tiene: {sorted(arts_en_contexto) or 'ninguno'}) "
        + (f"| arts con score>={MIN_RERANK_SCORE}: {sorted(arts_con_score_ok) or 'ninguno'}"
           if hay_scores_reales else "")
    )

    if not grounded_local:
        return {
            "grounded": False,
            "razon":    razon_local,
            "accion":   "bloquear",
            "metodo":   "heuristica_local",
            "arts_respuesta":    sorted(arts_en_respuesta),
            "arts_verificados":  [],
        }

    # Grounded-por-criterio (R1g): si la unica base de grounding es la clave de tesis
    # citada verbatim del pool, se aprueba localmente sin escalar a Haiku (la clave YA
    # es evidencia verificada contra la metadata recuperada; escalar solo gastaria).
    if _claves_por_criterio and not (arts_en_respuesta and arts_en_respuesta & arts_en_contexto):
        # P1 FIX (HANDOFF FISCAL _10 §4.A) — la ÚNICA base de grounding es la clave
        # de tesis. Antes de aprobar, PODAR cualquier 'FUENTE: Art. N ... Ley ...'
        # cuyo N sea huérfano (no está en el contexto expandido): esa atribución
        # numérica nadie la verificó y el guardrail binario la avalaba por la clave.
        # $0, determinista, permit-only sobre el TEXTO (solo quita cita falsa; el
        # criterio jurisprudencial sobrevive). Se devuelve la respuesta podada en
        # 'respuesta_saneada' para que el generador entregue esa, no el borrador.
        _resp_podada, _podado = _podar_fuente_huerfana(
            respuesta, arts_en_contexto, _claves_por_criterio
        )
        return {
            "grounded": True,
            "razon":    f"grounded por criterio jurisprudencial: clave(s) de tesis del pool citadas {sorted(_claves_por_criterio)}"
                        + (" | FUENTE numérica huérfana podada (P1)" if _podado else ""),
            "accion":   "permitir",
            "metodo":   "clave_aware_local",
            "arts_respuesta":    sorted(arts_en_respuesta),
            "arts_verificados":  sorted(_claves_por_criterio),
            "respuesta_saneada": _resp_podada if _podado else None,
            "fuente_podada":     _podado,
        }

    # --- CAPA 2: Guardrail LLM (Haiku) ---
    # CAMBIO 3 — Verificacion art+fraccion.
    # Si la respuesta cita "Art.X, Fracc.Y", el guardrail verifica que ese par
    # exacto exista en los chunks del contexto, no solo el articulo.
    # Evita el caso: Sonnet cita "Art.11, Fracc.I" (incorrecto), el guardrail
    # lo aprueba porque Art.11 SI existe en el pool (en otro chunk diferente).
    #
    # Extrae pares (art, frac) de la respuesta. Fraccion puede ser romana o numerica.
    pares_resp = re.findall(
        r"art(?:iculo)?\.?\s*(\d+)[,\s]+(?:frac(?:cion)?\.?\s*)([IVXivx\d]+)",
        respuesta_n, re.I
    )
    # Pares (art, frac) disponibles en el contexto.
    # FUENTE PRIMARIA: texto real de cada chunk (no solo metadata).
    # Los chunks CCH contienen multiples fracciones en su cuerpo (el intro del
    # articulo se repite), pero la metadata solo registra la fraccion "primaria".
    # Usar metadata exclusivamente dejaba 45% de los chunks sin pares validos,
    # bloqueando respuestas correctas donde Sonnet citaba una fraccion visible
    # en el texto pero no en el campo metadata.fraccion.
    # Solucion global: escanear el texto del chunk con el mismo patron romano/numerico
    # que usamos en la respuesta. La metadata sigue como fuente secundaria de respaldo.
    pares_ctx: set = set()
    _PAT_FRAC_TEXTO = re.compile(
        r"(?:frac(?:cion)?\.\s*|(?<!\w))([IVXivx]{1,5})\.\s",
    )
    for item in chunks:
        ch = item.get("chunk", {})
        a  = str(ch.get("articulo", "")).strip()
        a  = _re_pref.sub("", a)   # R1: quitar prefijo de coleccion (AERO-/SA-/TABULADOR-)
        if not a:
            continue
        # 1) desde metadata (par primario confirmado)
        f_meta = str(ch.get("fraccion", "")).strip().upper()
        if f_meta:
            pares_ctx.add((a, f_meta))
        # 2) desde el texto real (fracciones visibles que Sonnet pudo citar)
        texto_chunk = ch.get("texto", "")
        for m in _PAT_FRAC_TEXTO.finditer(texto_chunk):
            f_txt = m.group(1).upper()
            pares_ctx.add((a, f_txt))

    if pares_resp:
        # Normalizar pares de la respuesta a mayusculas para comparar.
        pares_resp_norm = {(a, f.upper()) for a, f in pares_resp}
        par_verificado  = bool(pares_resp_norm & pares_ctx)
        # ESCUDO MULTI-HOP: un par (art,frac) cuyo ARTICULO esta garantizado por
        # una regla determinista (verificada contra el mapa-fuente) cuenta como
        # verificado aunque la recuperacion lexica no haya traido ese articulo
        # (ej. Art.44 'menor conduce VEMEPE': la query no tiene senal de licencia,
        # asi que el par (44,I) no esta en pares_ctx). Solo puede convertir un
        # bloqueo-falso en permitir; verificador_grounding caza aparte cualquier
        # fraccion derogada/inexistente del articulo.
        if not par_verificado and arts_garantizados:
            if any(a in arts_garantizados for a, _f in pares_resp_norm):
                par_verificado = True
    else:
        # La respuesta no cita fraccion explicita — la verificacion de articulo
        # sola es suficiente (comportamiento original).
        par_verificado = art_verificado

    # -----------------------------------------------------------------------
    # PROP 3 — Cross-check de ARTICULO contra el dominio esperado de la conducta.
    # Bug raiz Q4: Sonnet cito Art.7+48 (uso de claxon / sirenas), que SI estaban
    # en el pool por overlap lexico de "ruido", y par_verificado=True los aprobo
    # aunque NO tipifican la conducta del query (claxon MODIFICADO = Art.43 VI).
    # Solucion global: calcular deterministicamente los articulos esperados para
    # la conducta (categoria + semillas keyword/derivadas). Si la respuesta cita
    # un articulo de INFRACCION fuera de ese dominio, NO auto-aprobar por
    # par_verificado: escalar a la CAPA 2 (guardrail LLM) para escrutinio.
    # No es hard-block: el LLM decide, evitando falsos rechazos.
    # _ARTS_SANCION_GENERICOS no discriminan conducta (multa/puntos/remision/pago),
    # se excluyen del dominio para no enmascarar el articulo de infraccion.
    _ARTS_SANCION_GENERICOS = {"60", "61", "62", "64", "65", "66", "67"}
    _ARTS_DEBERES_CONDUCTOR = {"38"}  # Art.38 deberes del conductor: multiples conductas; exento del cross-check de dominio. par_verificado/verificador_grounding siguen filtrando citas 38 fabricadas.
    # NAMESPACE AJENO AL MAPA CDMX: el cross-check PROP3 se apoya en _CATEGORIA_ARTICULOS,
    # que es el mapa de conducta->articulo de CDMX. Ese mapa NO gobierna otros corpus:
    #   - colecciones con prefijo (AERO-/SA-/TABULADOR-): aeropuerto / servicios auxiliares,
    #     numeracion propia que ademas COLISIONA con CDMX (ej. AERO-47 vs Art.47 verificacion).
    #   - jurisdiccion federal (autotransporte/carretera federal): los articulos federales
    #     (ej. Art.93) no existen en el mapa CDMX.
    # En ambos casos el mapa marcaria como "fuera de dominio" una cita CORRECTA (falsos
    # bloqueos Q8 aeropuerto, Q11 tabulador, Q15 federal). El grounding real ya lo dan
    # el cross-check de articulo (arts_en_contexto, con prefijo normalizado) y par_verificado.
    # Cuando el contexto es de otro namespace, PROP3 NO debe disparar sospecha.
    # HANDOFF #63 (Q8 CVA cinturon) — CERRAR el namespace ajeno para COLECCIONES
    # MUNICIPALES no-CDMX. _CATEGORIA_ARTICULOS es el mapa conducta->articulo de CDMX
    # y NO gobierna Cuernavaca/Guadalajara/Monterrey/Zapopan: esos reglamentos usan su
    # propia numeracion (ej. CVA Art.86 remision, ausente del mapa CDMX). Sin esta guarda,
    # PROP3 marcaba 'fuera de dominio' una cita CVA correcta (Art.86) -> _sospecha_dominio
    # forzaba escalar al juez Haiku (CAPA 2), que vetaba de forma INTERMITENTE una respuesta
    # correcta con costo $0 (falso positivo Q8, mismo patron flaky que Q6). El cross-check
    # de dominio por-conducta SOLO aplica cuando la ciudad es CDMX (o vacia = layout legacy
    # CDMX). Para cualquier otra ciudad el mapa es ajeno y PROP3 no debe disparar sospecha.
    # El grounding real de esas ciudades ya lo dan arts_en_contexto (cosecha [Art.N]) y
    # par_verificado, que NO dependen del mapa CDMX. Determinista, $0, reversible.
    _ciudad_norm = (ciudad or "").strip().upper()
    _ciudad_ajena_a_mapa_cdmx = bool(_ciudad_norm) and _ciudad_norm != "CDMX"
    _namespace_ajeno = bool(
        any(_re_pref.search(str(item.get("chunk", {}).get("articulo", "")).strip())
            for item in chunks)
        or _PAT_JURISDICCION_FEDERAL.search(_texto_dominio)
        or _ciudad_ajena_a_mapa_cdmx
    )
    _sospecha_dominio = False
    try:
        _cats_esp = _detectar_categoria_infraccion(query)
        _arts_esperados: set = set()
        for _c in _cats_esp:
            _arts_esperados.update(_CATEGORIA_ARTICULOS.get(_c, []))
        _arts_esperados.update(_extraer_articulos_de_query_original(query))
        _dominio_infraccion = _arts_esperados - _ARTS_SANCION_GENERICOS
        if _dominio_infraccion and not _namespace_ajeno:
            _arts_infraccion_resp = arts_en_respuesta - _ARTS_SANCION_GENERICOS
            # Articulos de infraccion citados que NO pertenecen al dominio esperado.
            # Los garantizados por una regla determinista (verificados contra el
            # mapa-fuente) NO se consideran "fuera de dominio": codifican el cruce
            # multi-hop legitimo que la deteccion de conducta por keywords no ve
            # (ej. Art.44 para 'menor conduce VEMEPE', dominio detectado=velocidad).
            _fuera = _arts_infraccion_resp - _arts_esperados - arts_garantizados - _ARTS_DEBERES_CONDUCTOR
            if _arts_infraccion_resp and _fuera:
                _sospecha_dominio = True
    except Exception:
        _sospecha_dominio = False

    # TAREA A (jun2026) — PERMISO-ESCUDO UBER (determinista, $0).
    # Cuando el contexto trae el escudo legal Uber (chunks AERO-AMPARO/AERO-SCJN/
    # AERO-DECRETO o el marcador de aplicabilidad), las afirmaciones del escudo
    # (datos del amparo 1202/2025: juzgado, jueza, fecha de desacato; y las
    # consecuencias penal/civil/administrativa del escudo procedimental) ESTAN
    # respaldadas por esos chunks, pero a menudo NO se anclan a un par (art,frac)
    # verificable -> el juez Haiku (CAPA 2) las bloquea de forma INTERMITENTE
    # (flakiness Q6/Q7, costo $0). Este permiso corta ese falso-bloqueo SIN abrir
    # agujero de alucinacion: solo dispara si la respuesta NO cita ningun articulo
    # AUSENTE del contexto. Una cita de articulo inexistente (ej. Art.999) ya quedo
    # bloqueada arriba en la rama grounded_local (~4175) o aqui via _arts_no_verif.
    _escudo_uber_presente = any(
        str(_it.get("chunk", {}).get("articulo", "")).strip().upper()
            in ("AERO-AMPARO", "AERO-SCJN", "AERO-DECRETO")
        or "LEER ANTES DE CITAR" in (_it.get("chunk", {}).get("texto", "") or "")
        for _it in chunks
    )
    _arts_no_verif = arts_en_respuesta - arts_en_contexto
    if _escudo_uber_presente and not _arts_no_verif and not _sospecha_dominio:
        return {
            "grounded": True,
            "razon":    "escudo_uber: afirmaciones respaldadas por chunks del amparo (sin cita de articulo ausente)",
            "accion":   "permitir",
            "metodo":   "heuristica_escudo_uber",
            "arts_respuesta":   sorted(arts_en_respuesta),
            "arts_verificados": sorted(arts_en_respuesta & arts_en_contexto),
        }

    if par_verificado and not _sospecha_dominio:
        return {
            "grounded": True,
            "razon":    "heuristica_local: articulo citado verificado en contexto",
            "accion":   "permitir",
            "metodo":   "heuristica_local",
            "arts_respuesta":   sorted(arts_en_respuesta),
            "arts_verificados": sorted(arts_en_respuesta & arts_en_contexto),
        }

    _api = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
    if not _api:
        # PROP 3: sin API no podemos escalar a CAPA 2. Si hubo sospecha de dominio
        # (articulo de infraccion fuera de la conducta esperada), bloquear es lo
        # seguro por principio #1 (cero alucinacion) en vez de permitir a ciegas.
        if _sospecha_dominio:
            return {
                "grounded": False,
                "razon":    f"articulo de infraccion citado fuera del dominio esperado para la conducta (sin API para escalar)",
                "accion":   "bloquear",
                "metodo":   "heuristica_local_dominio",
                "arts_respuesta":   sorted(arts_en_respuesta),
                "arts_verificados": [],
            }
        return {
            "grounded": grounded_local,
            "razon":    razon_local or "heuristica ok",
            "accion":   "permitir",
            "metodo":   "heuristica_local_sin_api",
            "arts_respuesta":   sorted(arts_en_respuesta),
            "arts_verificados": sorted(arts_en_respuesta & arts_en_contexto),
        }

    try:
        import anthropic
        _client_guard = anthropic.Anthropic(api_key=_api, max_retries=0)

        # Art-aware (FIX B): prioriza los chunks de los articulos que la RESPUESTA
        # cita, para que el juez Haiku vea el monto/condicion decisivo aunque viva
        # mas alla de [:600] o en posicion >12. Recorta en frontera de oracion (no a
        # mata-caracter) para no decapitar el dato. arts_en_respuesta ya esta calculado
        # arriba en esta misma funcion (~3825).
        def _recorte_oracion(t: str, n: int) -> str:
            t = (t or "").replace("\n", " ")
            if len(t) <= n:
                return t
            corte = t[:n]
            pmax = max(corte.rfind(". "), corte.rfind("; "))
            return (corte[:pmax + 1] if pmax > int(n * 0.6) else corte) + " […]"

        _arts_citados = arts_en_respuesta if "arts_en_respuesta" in dir() else set()
        _prior = [c for c in chunks
                  if str(c.get("chunk", {}).get("articulo", "")).strip() in _arts_citados]
        _resto = [c for c in chunks if c not in _prior]
        _orden = (_prior + _resto)[:12]
        _ctx_resumen = "\n".join(
            f"[{i+1}] Art.{c.get('chunk', {}).get('articulo', '?')}: "
            + _recorte_oracion(c.get("chunk", {}).get("texto", ""), 900)
            for i, c in enumerate(_orden)
        )

        # PROP 3 — si hubo sospecha de dominio, avisar al guardrail LLM que verifique
        # explicitamente que el articulo citado tipifica la conducta del query, no que
        # solo comparta vocabulario (caso Art.7 "usar claxon" vs Art.43 "claxon modificado").
        _nota_dominio = ""
        if _sospecha_dominio:
            _nota_dominio = (
                "\n\nALERTA DE VERIFICACION: la respuesta cita uno o mas articulos que comparten "
                "vocabulario con la pregunta pero podrian NO tipificar la conducta exacta. "
                "Verifica que el articulo citado describa precisamente la infraccion del usuario, "
                "no solo un tema relacionado. Si el articulo regula una conducta distinta "
                "(aunque use palabras parecidas), responde grounded=false y accion=bloquear."
            )

        def _llamar_guardrail():
            return _client_guard.messages.create(
                model="claude-haiku-4-5",
                temperature=0.0,
                max_tokens=200,
                system=GUARDRAIL_SYSTEM_PROMPT,
                messages=[{
                    "role": "user",
                    "content": _fmt(
                        GUARDRAIL_USER_TEMPLATE,
                        query=query,
                        contexto=_ctx_resumen,
                        respuesta=respuesta[:800],
                    ) + _nota_dominio,
                }],
                timeout=15.0,
            )

        _resp_guard = _API_POOL.submit(_con_jitter_retry(_llamar_guardrail)).result(timeout=20.0)
        _txt_guard  = _resp_guard.content[0].text.strip()

        _match = re.search(r"\{[\s\S]*?\}", _txt_guard)
        if _match:
            try:
                _datos = json.loads(_match.group())
                _g     = bool(_datos.get("grounded", True))
                _razon = str(_datos.get("razon", ""))[:120]
                _accion = str(_datos.get("accion", "permitir"))
                _bloqueado = (_accion == "bloquear") or (not _g)
                return {
                    "grounded": not _bloqueado,
                    "razon":    _razon,
                    "accion":   "bloquear" if _bloqueado else "permitir",
                    "metodo":   "haiku_guardrail",
                    "arts_respuesta":   sorted(arts_en_respuesta),
                    "arts_verificados": sorted(arts_en_respuesta & arts_en_contexto),
                }
            except Exception:
                pass

        return {
            "grounded": True,
            "razon":    "guardrail_haiku_parse_parcial — confia en heuristica_local",
            "accion":   "permitir",
            "metodo":   "haiku_guardrail_heuristico",
            "arts_respuesta":   sorted(arts_en_respuesta),
            "arts_verificados": sorted(arts_en_respuesta & arts_en_contexto),
        }

    except Exception as _exc_guard:
        import datetime as _dt_g
        _ts_g = _dt_g.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        _tipo_exc = type(_exc_guard).__name__
        if _es_error_de_red(_exc_guard):
            print(
                f"[GUARDRAIL_FALLBACK] {_ts_g} | error_red={_tipo_exc}: "
                f"{str(_exc_guard)[:120]} | usando heuristica_local"
            )
        else:
            print(
                f"[GUARDRAIL_LOGIC_ERR] {_ts_g} | error_parsing={_tipo_exc}: "
                f"{str(_exc_guard)[:120]} | usando heuristica_local (API viva)"
            )
        return {
            "grounded": grounded_local,
            "razon":    razon_local or "heuristica ok (guardrail llm fallo)",
            "accion":   "permitir",
            "metodo":   "heuristica_local_fallback",
            "arts_respuesta":   sorted(arts_en_respuesta),
            "arts_verificados": sorted(arts_en_respuesta & arts_en_contexto),
        }


def listar_ciudades() -> List[str]:
    if not META_JSON.exists():
        return []
    try:
        with open(META_JSON, "r", encoding="utf-8") as f:
            registros = json.load(f)
        return sorted(set(
            r.get("ciudad", "").strip().upper()
            for r in registros
            if r.get("ciudad", "").strip()
        ))
    except Exception:
        return []

def borrar_ciudad(ciudad: str) -> Dict:
    """Elimina los chunks de una ciudad del indice.

    Modelo B (carpeta dedicada 07-index/<CIUDAD>/): la carpeta pertenece a UNA
    sola ciudad -> se elimina la carpeta entera (faiss+metadata+info+los JSON del
    router de esa ciudad). CDMX (layout legacy embeddings/ compartido): se filtra
    por campo 'ciudad' y se reconstruye el FAISS con los restantes (comportamiento
    previo intacto, byte-identico).
    """
    from router import ciudades as _ciudades
    ciudad_norm = _ciudades.normalizar(ciudad)
    rutas = _ciudades.paths_ciudad(ciudad_norm)
    index_dir = Path(str(rutas["index_dir"]))
    meta_path = Path(str(rutas["metadata"]))
    faiss_path = index_dir / "faiss_index.bin"
    info_path = index_dir / "index_info.json"

    legacy_embeddings = BASE_DIR / "07-index" / "embeddings"
    es_dedicada = index_dir.resolve() != legacy_embeddings.resolve()

    if not meta_path.exists():
        return {"ok": False, "chunks_eliminados": 0, "mensaje": "No existe el indice."}

    # Modelo B: carpeta dedicada -> toda la carpeta es de esta ciudad, se borra entera.
    if es_dedicada:
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                n = len(json.load(f))
        except Exception:
            n = 0
        import shutil
        shutil.rmtree(index_dir, ignore_errors=True)
        return {
            "ok": True,
            "chunks_eliminados": n,
            "mensaje": (
                f"Reglamento '{ciudad_norm}' eliminado ({n} chunks). "
                f"Carpeta 07-index/{ciudad_norm}/ borrada."
            ),
        }

    # CDMX (layout legacy compartido): filtrar por campo ciudad + reconstruir.
    try:
        with open(meta_path, "r", encoding="utf-8") as f:
            registros = json.load(f)

        ciudad_upper = ciudad.strip().upper()
        antes     = len(registros)
        restantes = [r for r in registros
                     if r.get("ciudad", "").strip().upper() != ciudad_upper]
        eliminados = antes - len(restantes)

        if eliminados == 0:
            return {
                "ok": False,
                "chunks_eliminados": 0,
                "mensaje": f"No se encontro la ciudad '{ciudad}' en el indice.",
            }

        # Borrar archivos si el indice queda vacio
        if not restantes:
            for p in (meta_path, faiss_path, info_path):
                if p.exists():
                    p.unlink()
            return {
                "ok": True,
                "chunks_eliminados": eliminados,
                "mensaje": f"Ciudad '{ciudad}' eliminada. Indice vacio.",
            }

        # Reconstruir indice FAISS con los restantes
        import faiss
        from sentence_transformers import SentenceTransformer

        def _te(r):
            tags  = r.get("tags_contextuales", [])
            texto = r.get("texto", "")
            if tags:
                return texto + "\n\n[Conceptos: " + ", ".join(tags) + "]"
            return texto

        _MODEL  = "paraphrase-multilingual-MiniLM-L12-v2"
        _DIM    = 384
        modelo  = SentenceTransformer(_MODEL)
        textos  = [_te(r) for r in restantes]
        vectores = modelo.encode(
            textos,
            batch_size=32,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        ).astype("float32")

        index = faiss.IndexFlatIP(_DIM)
        index.add(vectores)
        faiss.write_index(index, str(faiss_path))

        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(restantes, f, ensure_ascii=False, indent=2)

        ciudades_rest = sorted(set(
            r.get("ciudad", "") for r in restantes
        ))
        with open(info_path, "w", encoding="utf-8") as f:
            json.dump({
                "modelo_embedding": _MODEL,
                "dimension":        _DIM,
                "tipo_indice":      "IndexFlatIP",
                "total_vectores":   index.ntotal,
                "ciudades":         ciudades_rest,
            }, f, ensure_ascii=False, indent=2)

        return {
            "ok": True,
            "chunks_eliminados": eliminados,
            "mensaje": (
                f"Ciudad '{ciudad}' eliminada ({eliminados} chunks). "
                f"Indice reconstruido con {len(restantes)} chunks."
            ),
        }
    except Exception as e:
        return {"ok": False, "chunks_eliminados": 0, "mensaje": f"Error: {e}"}

def main():
    parser = argparse.ArgumentParser(
        description="Busqueda semantica RAG Paso Cero - Pipeline agéntico",
    )
    parser.add_argument("--query", "-q", type=str, default=CONSULTA_PRUEBA)
    parser.add_argument("--filtro", "-c", type=str, default="")
    parser.add_argument("--top", "-k", type=int, default=TOP_K_DEFAULT)
    parser.add_argument("--full", "-f", action="store_true", default=False)
    parser.add_argument("--ciudades", action="store_true", default=False)
    parser.add_argument("--no-loop", action="store_true", default=False, help="Deshabilitar el loop agéntico (solo busqueda simple)")
    args = parser.parse_args()

    if args.ciudades:
        print("Ciudades en el indice: " + str(listar_ciudades()))
        return

    api_key = os.environ.get("ANTHROPIC_API_KEY", "")

    if args.no_loop:
        resultados = buscar(
            query=args.query,
            top_k=args.top,
            filtro_ciudad=args.filtro,
            texto_completo=args.full,
            verbose=True,
            api_key=api_key,
        )
        meta = {"intento": 1, "suficiente": True}
    else:
        resultados, meta = buscar_con_evaluacion(
            query=args.query,
            top_k=args.top,
            filtro_ciudad=args.filtro,
            verbose=True,
            api_key=api_key,
        )

    print(f"\n  Loop: intento={meta.get('intento', 1)}  "
          f"suficiente={meta.get('suficiente', True)}")
    if meta.get("razon"):
        print(f"  Razon: {meta['razon']}\n")

    sep = "=" * ANCHO_TEXTO
    print(sep)
    print("  RESPUESTA DEL ABOGADO VIAL")
    print(sep)
    respuesta, uso = generar_respuesta(
        query=args.query, chunks=resultados, api_key=api_key,
    )
    print(respuesta)
    print(f"\n  Tokens: {uso.get('input_tokens', 0)} in / "
          f"{uso.get('output_tokens', 0)} out | "
          f"${uso.get('costo_usd', 0):.6f} USD")

if __name__ == "__main__":
    main()

# ---------------------------------------------------------------------------
# Carga automatica del cache semantico desde disco al importar el modulo.
# Si populate_cache_faq.py ya fue ejecutado, las FAQs estaran disponibles
# desde el primer request sin necesidad de llamar a la API.
# Se ejecuta silenciosamente: si el archivo no existe, no hace nada.
# Se envuelve en try/except para que un error aqui nunca rompa el import.
# ---------------------------------------------------------------------------
try:
    cache_cargar_desde_disco()
except Exception:
    pass

# ---------------------------------------------------------------------------
# Precalentamiento: carga FAISS + modelo embeddings en RAM para que el primer
# request no choque con el timeout de 30s de Railway.
# Llamar desde api.py en el evento startup.
# ---------------------------------------------------------------------------
def precalentar(ciudad: str = "cdmx") -> None:
    """Carga el indice FAISS y el modelo de embeddings en RAM.
    Si falla silenciosamente el primer request lo cargara igual.
    """
    try:
        _get_modelo(EMBEDDING_MODEL)
        cargar_indice(ciudad)
        print(f"[search] precalentar: FAISS + modelo listos para ciudad={ciudad}")
    except Exception as e:
        print(f"[search] precalentar: {e}")