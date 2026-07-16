"""
cache_db.py — Persistencia SQLite para el cache semantico de Paso Cero
========================================================================
Envuelve las funciones cache_buscar / cache_guardar de search.py
agregando una capa de persistencia en SQLite.

Arquitectura:
  - search.py sigue siendo la fuente de verdad en RAM (sin cambios).
  - Este modulo agrega escritura a SQLite en cada MISS (cache_guardar_persistente)
    y carga todas las entradas al arrancar el proceso (inicializar).
  - api.py y app.py llaman a las funciones de ESTE modulo en vez de las de search.py.
  - Streamlit puede seguir usando search.py directamente (compatibilidad total).

Schema:
  tabla cache_entries:
    id           TEXT PRIMARY KEY      -- SHA-256[:20] del query normalizado
    ciudad       TEXT NOT NULL         -- 'cdmx', 'gdl', etc.
    reg_version  TEXT NOT NULL         -- version del indice (para invalidacion)
    query_norm   TEXT NOT NULL         -- query normalizado (lowercase, sin acentos)
    query_orig   TEXT NOT NULL         -- query original del usuario
    respuesta    TEXT NOT NULL
    mp3_path     TEXT                  -- ruta absoluta al MP3, o NULL
    meta_json    TEXT                  -- JSON de meta_loop
    uso_json     TEXT                  -- JSON de uso/tokens
    hits         INTEGER DEFAULT 0
    ts           INTEGER               -- unix timestamp de creacion
    version      INTEGER DEFAULT 1     -- version de este registro

Invalidacion:
  Al cambiar el indice, incrementar REG_VERSION en .env o en config.
  Las entradas con reg_version distinta se ignoran en el lookup.
"""

import hashlib
import json
import os
import re
import sqlite3
import threading
import time
import unicodedata
from pathlib import Path
from typing import Optional, Dict, Any

# ---------------------------------------------------------------------------
# Configuracion
# ---------------------------------------------------------------------------

_BASE        = Path(__file__).parent
_DB_PATH     = _BASE / "data" / "cache.db"
_DB_PATH.parent.mkdir(parents=True, exist_ok=True)

REG_VERSION  = os.environ.get("REG_VERSION", "v1")   # cambiar al reindexa

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _normalizar(texto: str) -> str:
    """Minusculas + sin acentos + colapsar espacios."""
    nfkd = unicodedata.normalize("NFKD", texto)
    sin_acentos = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sin_acentos.lower().strip())


def _norm_ciudad(ciudad: str) -> str:
    """Clave canonica de ciudad. Delega en router.ciudades.normalizar (unica fuente
    de verdad: "", None, "cdmx" -> "CDMX"). Fallback local si el import fallara."""
    try:
        from router import ciudades as _ci
        return _ci.normalizar(ciudad)
    except Exception:
        c = (ciudad or "").strip().upper()
        return c if (c and c != "CDMX") else "CDMX"


def _entry_id(query_norm: str, ciudad: str = "") -> str:
    """ID de cache. MULTI-CIUDAD (Paso 6): la ciudad entra en el hash. Sin esto,
    la misma pregunta en dos ciudades produce el MISMO id y el INSERT OR REPLACE
    (PRIMARY KEY) hace que una ciudad SOBREESCRIBA la respuesta de la otra en disco.
    Clave = '<CIUDAD>|<query_norm>'. Ciudad omitida -> CDMX (retrocompatible)."""
    clave = f"{_norm_ciudad(ciudad)}|{query_norm}"
    return hashlib.sha256(clave.encode()).hexdigest()[:20]


# ---------------------------------------------------------------------------
# Conexion y schema
# ---------------------------------------------------------------------------

def _conectar() -> sqlite3.Connection:
    conn = sqlite3.connect(str(_DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _crear_tabla(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS cache_entries (
            id          TEXT PRIMARY KEY,
            ciudad      TEXT NOT NULL,
            reg_version TEXT NOT NULL,
            query_norm  TEXT NOT NULL,
            query_orig  TEXT NOT NULL,
            respuesta   TEXT NOT NULL,
            mp3_path    TEXT,
            meta_json   TEXT,
            uso_json    TEXT,
            hits        INTEGER DEFAULT 0,
            ts          INTEGER NOT NULL,
            version     INTEGER DEFAULT 1
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_ciudad_ver ON cache_entries(ciudad, reg_version)")
    conn.commit()


# Conexion y schema al importar
_conn = _conectar()
_crear_tabla(_conn)

# FIX-LATENCIA #2: guardar() ahora se llama desde threads daemon (async). El
# objeto sqlite3.Connection se abre con check_same_thread=False, pero escrituras
# concurrentes sobre la MISMA conexion pueden colisionar ("recursive use of
# cursors" / "database is locked"). Serializamos toda escritura con este lock;
# los writes son <10ms, asi que no crea cuello de botella.
_WRITE_LOCK = threading.Lock()


# ---------------------------------------------------------------------------
# Escritura
# ---------------------------------------------------------------------------

def guardar(
    query:     str,
    ciudad:    str,
    chunks:    list,
    meta:      dict,
    respuesta: str,
    uso:       dict,
    mp3_path:  Optional[str] = None,
) -> None:
    """
    Persiste una entrada en SQLite Y llama a search.cache_guardar para
    mantener la RAM en sync.
    Solo se llama en el path MISS, despues de pasar el blindaje.
    """
    import search as _s
    ciudad = _norm_ciudad(ciudad)
    # 1 — RAM (comportamiento existente intacto + aislamiento por ciudad, Paso 6)
    _s.cache_guardar(query, chunks, meta, respuesta, uso, mp3_path=mp3_path, ciudad=ciudad)

    # 2 — SQLite
    query_norm = _normalizar(query)
    entry_id   = _entry_id(query_norm, ciudad)
    try:
        with _WRITE_LOCK:
            _conn.execute("""
                INSERT OR REPLACE INTO cache_entries
                  (id, ciudad, reg_version, query_norm, query_orig, respuesta,
                   mp3_path, meta_json, uso_json, hits, ts, version)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 1)
            """, (
                entry_id,
                ciudad,
                REG_VERSION,
                query_norm,
                query,
                respuesta,
                mp3_path,
                json.dumps(meta,  ensure_ascii=False),
                json.dumps(uso,   ensure_ascii=False),
                int(time.time()),
            ))
            _conn.commit()
        print(f"[CACHE_DB] Guardado: {entry_id} | ciudad={ciudad}")
    except Exception as e:
        print(f"[CACHE_DB] Error guardando: {e}")


def actualizar_mp3(query: str, mp3_path: str, ciudad: str = "") -> None:
    """
    Actualiza mp3_path de una entrada existente (util cuando el audio
    se genera de forma diferida despues de guardar el texto).
    ciudad: necesaria para apuntar al id correcto en multi-ciudad (Paso 6).
    """
    ciudad = _norm_ciudad(ciudad)
    query_norm = _normalizar(query)
    entry_id   = _entry_id(query_norm, ciudad)
    try:
        _conn.execute(
            "UPDATE cache_entries SET mp3_path=? WHERE id=?",
            (mp3_path, entry_id)
        )
        _conn.commit()
        # Actualizar tambien en RAM si existe (misma ciudad)
        import search as _s
        for entrada in _s._CACHE_SEMANTICO:
            if (_normalizar(entrada.get("query", "")) == query_norm
                    and _norm_ciudad(entrada.get("ciudad", "")) == ciudad):
                entrada["mp3_path"] = mp3_path
                break
    except Exception as e:
        print(f"[CACHE_DB] Error actualizando mp3: {e}")


def incrementar_hit(entry_id: str) -> None:
    """Incrementa el contador de hits para metricas."""
    try:
        _conn.execute(
            "UPDATE cache_entries SET hits = hits + 1 WHERE id=?",
            (entry_id,)
        )
        _conn.commit()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Carga al arrancar
# ---------------------------------------------------------------------------

def inicializar(ciudad: Optional[str] = None) -> int:
    """
    Carga entradas de SQLite a RAM al arrancar el proceso.
    Llama a search.cache_guardar para poblar _CACHE_SEMANTICO.
    Filtra por ciudad y reg_version activa.
    Retorna el numero de entradas cargadas.
    """
    import search as _s

    # Limpiar RAM antes de cargar para evitar duplicados en hot-reload
    _s.cache_limpiar()

    try:
        query_sql = """
            SELECT ciudad, query_orig, respuesta, mp3_path, meta_json, uso_json, hits
            FROM cache_entries
            WHERE reg_version = ?
        """
        params: list = [REG_VERSION]
        if ciudad:
            query_sql += " AND ciudad = ?"
            params.append(_norm_ciudad(ciudad))
        query_sql += " ORDER BY hits DESC, ts DESC LIMIT ?"
        params.append(_s.CACHE_MAX_ENTRADAS)

        rows = _conn.execute(query_sql, params).fetchall()
        cargadas = 0
        for row in rows:
            try:
                meta = json.loads(row["meta_json"] or "{}")
                uso  = json.loads(row["uso_json"]  or "{}")
                _s.cache_guardar(
                    row["query_orig"],
                    [],            # chunks no se persisten (solo para display)
                    meta,
                    row["respuesta"],
                    uso,
                    mp3_path=row["mp3_path"],
                    ciudad=row["ciudad"],   # Paso 6: preserva aislamiento por ciudad en RAM
                )
                cargadas += 1
            except Exception as e:
                print(f"[CACHE_DB] Error cargando entrada: {e}")
        print(f"[CACHE_DB] {cargadas} entradas cargadas desde SQLite (version={REG_VERSION})")
        return cargadas
    except Exception as e:
        print(f"[CACHE_DB] Error en inicializar: {e}")
        return 0


# ---------------------------------------------------------------------------
# Estadisticas y mantenimiento
# ---------------------------------------------------------------------------

def stats() -> Dict[str, Any]:
    """Stats del cache en disco para el dashboard."""
    try:
        row = _conn.execute("""
            SELECT
                COUNT(*)        AS total,
                SUM(hits)       AS total_hits,
                COUNT(DISTINCT ciudad) AS ciudades,
                MAX(ts)         AS ultimo_ts
            FROM cache_entries
            WHERE reg_version = ?
        """, (REG_VERSION,)).fetchone()
        return {
            "total_disco":  row["total"]      or 0,
            "total_hits":   row["total_hits"] or 0,
            "ciudades":     row["ciudades"]   or 0,
            "reg_version":  REG_VERSION,
            "db_path":      str(_DB_PATH),
            "ultimo_ts":    row["ultimo_ts"],
        }
    except Exception as e:
        return {"error": str(e)}


def purgar_version(version: str) -> int:
    """Elimina todas las entradas de una version obsoleta del reglamento."""
    try:
        cur = _conn.execute("DELETE FROM cache_entries WHERE reg_version=?", (version,))
        _conn.commit()
        n = cur.rowcount
        print(f"[CACHE_DB] Purgadas {n} entradas de version={version}")
        return n
    except Exception as e:
        print(f"[CACHE_DB] Error en purgar_version: {e}")
        return 0


# ---------------------------------------------------------------------------
# Seed del cache (FASE C) — siembra respuestas YA BLINDADAS desde disco
# ---------------------------------------------------------------------------

_SEED_PATH = _BASE / "data" / "cache_seed.json"


def sembrar_seed(path: Optional[Path] = None) -> int:
    """
    Siembra el cache SQLite con respuestas VERIFICADAS/BLINDADAS leidas de
    data/cache_seed.json (generado a mano con _build_seed.py a partir de la
    salida del harness — $0, NO llama a Sonnet).

    DISENO (ver HANDOFF FASE C, peligro central H2):
      - SOLO se siembran respuestas que pasaron el blindaje del CEREBRO. El JSON
        de seed nunca debe contener la salida cruda del /consulta/stream.
      - Escribe DIRECTO a SQLite (no toca RAM ni necesita el modelo de embeddings).
        Debe llamarse ANTES de inicializar(); inicializar() recalcula los vectores
        y carga estas entradas a RAM como cualquier otra.
      - INSERT OR REPLACE por la clave (ciudad|query_norm): garantiza que estas
        preguntas SIEMPRE tengan la version blindada, aunque un MISS previo del
        stream las hubiera poblado con texto crudo (H2). Es idempotente: el mismo
        JSON produce siempre el mismo contenido (solo se resetea hits a 0).
      - uso={"costo_usd":0,"guardrail_interceptado":False,"origen":"seed"} ->
        un cache_hit sobre estas entradas devuelve costo 0 y guardrail False
        (no veta) tal como espera api.py (_procesar_query :318, stream :616).

    El JSON viaja en la imagen Docker (data/cache_seed.json NO esta en
    .dockerignore), asi que sobrevive cada rebuild de Railway aunque data/cache.db
    este gitignored y nazca vacio. Retorna el numero de entradas sembradas.
    """
    p = Path(path) if path else _SEED_PATH
    if not p.exists():
        print(f"[CACHE_DB] seed: no existe {p.name}, nada que sembrar")
        return 0
    try:
        seed = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[CACHE_DB] seed: error leyendo {p.name}: {e}")
        return 0
    if not isinstance(seed, list) or not seed:
        print(f"[CACHE_DB] seed: {p.name} vacio o invalido")
        return 0

    sembradas = 0
    for item in seed:
        try:
            query     = (item.get("query") or "").strip()
            respuesta = (item.get("respuesta") or "").strip()
            ciudad    = _norm_ciudad(item.get("ciudad", ""))
            if not query or not respuesta:
                continue
            query_norm = _normalizar(query)
            entry_id   = _entry_id(query_norm, ciudad)
            meta = {
                "iteraciones": 1,
                "origen": "seed",
                "seed_id": item.get("id", ""),
            }
            uso = {
                "costo_usd": 0,
                "guardrail_interceptado": False,
                "origen": "seed",
            }
            _conn.execute("""
                INSERT OR REPLACE INTO cache_entries
                  (id, ciudad, reg_version, query_norm, query_orig, respuesta,
                   mp3_path, meta_json, uso_json, hits, ts, version)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 1)
            """, (
                entry_id,
                ciudad,
                REG_VERSION,
                query_norm,
                query,
                respuesta,
                None,
                json.dumps(meta, ensure_ascii=False),
                json.dumps(uso,  ensure_ascii=False),
                int(time.time()),
            ))
            sembradas += 1
        except Exception as e:
            print(f"[CACHE_DB] seed: error en entrada {item.get('id','?')}: {e}")
    _conn.commit()
    print(f"[CACHE_DB] seed: {sembradas}/{len(seed)} entradas sembradas (version={REG_VERSION})")
    return sembradas
