"""
ciudades.py — Resolver de RUTAS por ciudad (multi-ciudad, $0, sin estado mutable global).
=============================================================================

POR QUE EXISTE (la leccion / decision de arquitectura)
  Produccion es FastAPI (api.py) con requests CONCURRENTES en un threadpool.
  En ese mundo, "recargar globales del modulo al cambiar de ciudad"
  (el viejo recargar_rag_config) es una CONDICION DE CARRERA: si el usuario A
  consulta CDMX y el B consulta otra ciudad en el mismo instante, la global se
  pisa entre threads y B contamina a A (es la version concurrente del BUG #1 de
  contaminacion cruzada del verificador de grounding).

  La solucion correcta es: `ciudad` viaja como PARAMETRO POR-REQUEST y cada modulo
  guarda un REGISTRO de ciudades CALIENTES en memoria (un dict por ciudad). Nada de
  estado "ciudad activa". El "cambio con un click" es del cliente (manda
  ciudad="..." en el body); el switch es instantaneo porque ambas ciudades estan
  cargadas en paralelo. Soporta N usuarios en CDMX + M usuarios en otra ciudad
  simultaneamente, sin que una request afecte a otra.

QUE HACE ESTE MODULO
  - Normaliza el identificador de ciudad ("", None, "cdmx" -> "CDMX").
  - Resuelve TODAS las rutas de archivos de una ciudad en un solo lugar.
  - Da una reg_version por-ciudad para que el cache semantico no mezcle ciudades.
  - Lista las ciudades disponibles en disco.

LAYOUT EN DISCO (decision Q1)
  Ciudad NUEVA  ->  07-index/<CIUDAD>/  con:
      metadata.json            (corpus / chunks structure_aware)
      catalogo_articulos.json  (catalogo para el router Haiku + BM25 a nivel art)
      lexico_coloquial.json    (red coloquial concepto->articulos)
      mapa_reglamento.json     (mapa estructural para verificador_grounding)
      reglas_caso.json         (reglas multi-hop para verificador_caso)
      rag_config.json          (mapas de categoria/keywords; opcional)
  CDMX (ciudad por defecto, ya en produccion y afinada) CONSERVA su layout actual
  disperso (07-index/embeddings/ + router/*.json). Cero migracion, cero riesgo de
  romper la ciudad que ya funciona. Si algun dia se decide migrar CDMX a
  07-index/CDMX/, basta crear esa carpeta: el resolver la prefiere si EXISTE.

  Asi, agregar una ciudad = soltar 6 JSON en 07-index/<CIUDAD>/. CERO codigo.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List

# Raiz del repo (este archivo vive en router/)
BASE_DIR = Path(__file__).resolve().parent.parent
INDEX_ROOT = BASE_DIR / "07-index"
ROUTER_DIR = Path(__file__).resolve().parent

# Ciudad por defecto: rama de Escudo Legal (CDMX y las de transito se quitan del MVP).
CIUDAD_DEFECTO = "CORPORATIVO"

# Version global del corpus para invalidacion de cache (espejo de cache_db.REG_VERSION).
_REG_VERSION_GLOBAL = os.environ.get("REG_VERSION", "v1")


def normalizar(ciudad: str | None) -> str:
    """Normaliza el identificador de ciudad a una clave canonica MAYUSCULA.

    "", None, "cdmx", " CDMX " -> "CDMX". Cualquier otro -> upper().strip().
    Es la UNICA funcion que decide como se escribe una ciudad internamente, para
    que cache, registros y rutas usen exactamente la misma clave.
    """
    if not ciudad:
        return CIUDAD_DEFECTO
    c = str(ciudad).strip().upper()
    if not c or c == "CDMX":
        return CIUDAD_DEFECTO
    return c


def _carpeta_dedicada(ciudad_norm: str) -> Path:
    """07-index/<CIUDAD>/ — donde viven los JSON de una ciudad con layout dedicado."""
    return INDEX_ROOT / ciudad_norm


def paths_ciudad(ciudad: str | None) -> Dict[str, object]:
    """Devuelve TODAS las rutas de archivos de una ciudad.

    Reglas de resolucion:
      - CDMX: usa el layout legacy disperso (07-index/embeddings + router/*.json),
        SALVO que exista 07-index/CDMX/ (futura migracion opcional), en cuyo caso
        se prefiere la carpeta dedicada.
      - Otra ciudad: 07-index/<CIUDAD>/ con los 6 archivos estandar.

    No verifica existencia (los consumidores ya degradan a estructura vacia segura
    cuando un archivo falta). Solo CALCULA las rutas, deterministico y $0.
    """
    ciudad_norm = normalizar(ciudad)
    dedic = _carpeta_dedicada(ciudad_norm)

    # CDMX con layout legacy (a menos que exista la carpeta dedicada)
    if ciudad_norm == CIUDAD_DEFECTO and not dedic.exists():
        emb = INDEX_ROOT / "embeddings"
        return {
            "ciudad":     ciudad_norm,
            "index_dir":  emb,
            "metadata":   emb / "metadata.json",
            "rag_config": emb / "rag_config.json",
            "catalogo":   ROUTER_DIR / "catalogo_articulos.json",
            "lexico":     ROUTER_DIR / "lexico_coloquial.json",
            "mapa":       ROUTER_DIR / "mapa_reglamento.json",
            "reglas":     ROUTER_DIR / "reglas_caso.json",
        }

    # Ciudad con carpeta dedicada (incluye CDMX si algun dia se migra)
    return {
        "ciudad":     ciudad_norm,
        "index_dir":  dedic,
        "metadata":   dedic / "metadata.json",
        "rag_config": dedic / "rag_config.json",
        "catalogo":   dedic / "catalogo_articulos.json",
        "lexico":     dedic / "lexico_coloquial.json",
        "mapa":       dedic / "mapa_reglamento.json",
        "reglas":     dedic / "reglas_caso.json",
    }


def reg_version(ciudad: str | None) -> str:
    """Version de cache POR CIUDAD. Garantiza que una misma pregunta NO devuelva la
    respuesta de otra ciudad desde el cache: la clave de version difiere por ciudad."""
    return f"{_REG_VERSION_GLOBAL}:{normalizar(ciudad)}"


def existe(ciudad: str | None) -> bool:
    """True si la ciudad tiene al menos su corpus (metadata.json) en disco."""
    meta = paths_ciudad(ciudad)["metadata"]
    return Path(str(meta)).exists()


def ciudades_disponibles(es_b2b: bool = False, es_admin: bool = False) -> List[str]:
    """Lista las ciudades con corpus en disco. CDMX siempre primero si existe.

    Escanea 07-index/<X>/metadata.json y agrega CDMX (layout legacy) si su corpus
    existe. Salida ordenada y deterministica para poblar el selector del cliente.

    es_b2b=True: incluye colecciones gateadas por entitlement (CARRETERAS-FEDERAL-B2B).
    es_b2b=False (default): solo colecciones publicas.
    es_admin=True: ademas incluye colecciones beta de Escudo Legal (CONSUMIDOR, LABORAL, FISCAL-SAT).

    MVP_RAMAS (env, solo en el servicio Railway del MVP): lista CSV de ramas que el
    selector EXPONE. Si esta definida, se devuelve SOLO esa lista (filtrada a las
    que existen en disco), ignorando el resto (purga vial del MVP). La app vial
    (:8501) no define el env -> camino viejo byte-identico.
    """
    _solo = os.environ.get("MVP_RAMAS", "").strip()
    if _solo:
        claves = [c.strip().upper() for c in _solo.split(",") if c.strip()]
        out = []
        for c in claves:
            if c == CIUDAD_DEFECTO or existe(c):
                if c not in out:
                    out.append(c)
        return out
    # Colecciones siempre excluidas del selector (internas del pipeline o no listas)
    SIEMPRE_EXCLUIDAS = {"EMBEDDINGS", "INPUT", "HYBRID-SEARCH",
                         "CARRETERAS-FEDERAL-AEROPUERTO",
                         "DERECHOS-CIUDADANOS",
                         "GUADALAJARA-MUNICIPAL", "ZAPOPAN-MUNICIPAL",
                                                 # Ramas de TRANSITO (abogado vial) — fuera del selector de Escudo Legal
                        "CDMX", "CARRETERAS-FEDERAL", "CUERNAVACA",
                        # Ramas MUNICIPALES (civil local) — fuera del selector de Escudo Legal
                        "GUADALAJARA", "MONTERREY", "ZAPOPAN",
                         # Indices de jurisprudencia: NO son ramas consultables por si
                         # solas; el retriever gated de search.py los inyecta como CRITERIO
                         # dentro de su rama-ley. Fuera del selector.
                         "COMEX-JURISPRUDENCIA", "FISCAL-SAT-JURISPRUDENCIA",
                         "CORPORATIVO-JURISPRUDENCIA", "LABORAL-JURISPRUDENCIA",
                         "CONSUMIDOR-JURISPRUDENCIA"}
    # Colecciones gateadas por entitlement B2B
    SOLO_B2B = {"CARRETERAS-FEDERAL-B2B"}
    # Colecciones solo visibles para el admin (escudo legal — en beta, sin abrir al publico aun)
    # Rama de Escudo Legal: visibles SIN login para Jorge (modo directo).
    # CONSTITUCION ya no estaba en SOLO_ADMIN. Las 5 demas se sacan para que
    # aparezcan en el selector sin necesidad de es_admin. Reversible: volverlas
    # a agregar al set si se quiere restringir de nuevo.
    SOLO_ADMIN = set()

    out: List[str] = []
    # CDMX (layout legacy o dedicado)
    if existe(CIUDAD_DEFECTO):
        out.append(CIUDAD_DEFECTO)
    # Carpetas dedicadas 07-index/<CIUDAD>/
    if INDEX_ROOT.exists():
        for sub in sorted(INDEX_ROOT.iterdir()):
            if not sub.is_dir():
                continue
            nombre = sub.name.upper()
            if nombre.startswith("_"):
                continue  # carpetas internas/backups (_FISCAL-SAT_bak_74, etc.): nunca en selector
            if nombre in SIEMPRE_EXCLUIDAS:
                continue
            if nombre in SOLO_B2B and not es_b2b:
                continue  # coleccion B2B de pago: solo visible con entitlement
            if nombre in SOLO_ADMIN and not es_admin:
                continue  # coleccion beta admin: solo visible para leonardo@convrsations.ai
            if nombre in out:
                continue
            if (sub / "metadata.json").exists():
                out.append(nombre)
    return out or [CIUDAD_DEFECTO]
