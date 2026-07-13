"""
logger_consultas.py - Documento auditable de TODAS las consultas (Paso Cero)
============================================================================
ETAPA 1 del "Modo Pruebas" (HANDOFF #12). Registra CADA consulta (hit o miss,
texto o voz, bloqueada o respondida) en un JSONL revisable y procesable por
comando, para luego verificar las respuestas contra los reglamentos (Etapa 2).

POR QUE EXISTE  (y por que NO duplica telemetria_cobertura.py)
  telemetria_cobertura.py registra SOLO la cobertura determinista (n_hechos,
  cobertura_vacia) para cazar puntos ciegos del blindaje. NO guarda la respuesta
  generada, ni las fuentes, ni los chunks recuperados. Este modulo es el
  "documento auditable" completo: query + respuesta + fuentes citadas + ids de
  los chunks recuperados + metadatos, todo lo necesario para que un humano (o
  Claude Haiku en la Etapa 2) juzgue si la respuesta fue fiel al reglamento.

QUE REGISTRA  (data/logs_consultas/consultas_AAAA-MM-DD.jsonl, 1 linea/consulta)
  ts, id, ciudad, query, via (texto|voz),
  reglamento, reglamento_id, reglamento_fuentes  -> jurisdiccion documental:
    * reglamento / reglamento_id : el reglamento que ELIGIO el usuario (CDMX vs
      Carreteras y Puentes Federales). Presente SIEMPRE (incluso en cache hit).
    * reglamento_fuentes : GROUND TRUTH — el/los reglamento(s) a los que
      pertenecen los chunks REALMENTE recuperados. Hace TRIVIAL la auditoria:
      confirma que la respuesta se anclo en el corpus correcto y delata cuando
      un augmentador (p.ej. aeropuerto/Uber) inyecta corpus federal cruzado.
  respuesta, fuentes_citadas (regex sobre el texto), chunks_ids,
  articulos_recuperados, cache_hit, guardrail, bloqueado, confianza,
  iteraciones, costo_usd, modelo,
  veredicto / veredicto_nota / verificado_ts  -> null al crear; se llenan en Etapa 2.

GARANTIAS
  - NUNCA rompe el flujo: todo va envuelto en try/except; ante cualquier fallo
    devuelve {} en silencio (igual que telemetria_cobertura).
  - NO toca el cerebro: solo LEE la query, el objeto de respuesta y los chunks.
  - $0: solo I/O local, sin llamadas al LLM.
  - Interruptor: env LOG_CONSULTAS = "on" (default) | "off" para desactivarlo.
"""

import hashlib
import json
import math
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

_BASE    = Path(__file__).parent
_LOG_DIR = _BASE / "data" / "logs_consultas"

# Modelo por defecto (solo informativo para el audit; el uso real no lo expone).
_MODELO_DEFAULT = os.environ.get("LLM_MODELO", "claude-sonnet-4-6")

# Citas del estilo "Art. 30", "Articulo 67 Fraccion II", "Art.9 Frac. VII".
# Captura el articulo y, opcionalmente, la fraccion contigua (romano o numero).
_RE_FUENTE = re.compile(
    r"[Aa]rt(?:[íi]culo)?\.?\s*\d+"
    r"(?:\s*(?:,|y)?\s*[Ff]rac(?:ci[óo]n|c)?\.?\s*[IVXLCDM\d]+)?"
)


def _activo() -> bool:
    """Lee el interruptor cada llamada (permite cambiarlo sin reiniciar si el
    server no cachea el env). Default 'on'."""
    return os.environ.get("LOG_CONSULTAS", "on").strip().lower() != "off"


def _campo(obj, nombre, default=None):
    """Lee un campo tanto de un dict como de un objeto Pydantic (ConsultaResponse)."""
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(nombre, default)
    return getattr(obj, nombre, default)


def _id_corto(query: str, ciudad: str) -> str:
    """Hash corto y estable de la consulta (sirve para agrupar repeticiones)."""
    clave = f"{(ciudad or '').strip().upper()}|{(query or '').strip().lower()}"
    return hashlib.sha256(clave.encode("utf-8")).hexdigest()[:12]


def _redondear(x, ndig: int = 2):
    """Redondea un numero a ndig decimales para el log de latencia. Si el valor
    es None o no es numerico, devuelve None (degradacion segura: el campo queda
    null y nunca rompe el registro)."""
    try:
        if x is None:
            return None
        return round(float(x), ndig)
    except Exception:
        return None


def _extraer_fuentes(texto: str):
    """Extrae las citas 'Art. X (Frac. Y)' del texto de la respuesta, sin duplicar
    y preservando el orden de aparicion. Devuelve lista de strings normalizados."""
    if not texto:
        return []
    vistos = []
    seen = set()
    for m in _RE_FUENTE.finditer(texto):
        cita = re.sub(r"\s+", " ", m.group(0)).strip(" ,.")
        clave = cita.lower().replace(".", "").replace(" ", "")
        if clave and clave not in seen:
            seen.add(clave)
            vistos.append(cita)
    return vistos


def _ids_y_articulos(chunks):
    """De la lista de items {'chunk': {...}} extrae (chunks_ids, articulos)."""
    ids = []
    arts = []
    try:
        for item in (chunks or []):
            ch = item.get("chunk", {}) if isinstance(item, dict) else {}
            cid = str(ch.get("id", "")).strip()
            if cid:
                ids.append(cid)
            art = str(ch.get("articulo", "")).strip()
            if art and art not in arts:
                arts.append(art)
    except Exception:
        pass
    return ids, arts


# ---------------------------------------------------------------------------
# REGLAMENTO (jurisdiccion documental) — para auditar "¿en que reglamento se
# respondio?" de un vistazo. Pedido por el usuario (jun2026): saber por cada
# consulta si la respuesta salio del Reglamento de CDMX o del de Carreteras y
# Puentes Federales hace TRIVIAL verificar la fuente correcta en la auditoria.
# La clave canonica es el campo `ciudad` (que selecciona el corpus metadata.json).
# `_REGLAMENTO_NOMBRE` traduce esa clave al nombre oficial legible por humano.
# ---------------------------------------------------------------------------
_REGLAMENTO_NOMBRE = {
    "CDMX": "Reglamento de Tránsito de la Ciudad de México",
    "CARRETERAS-FEDERAL":
        "Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal",
    # Coleccion interna que el augmentador gateado (aeropuerto/Uber) inyecta sobre
    # el corpus federal. Verla en `reglamento_fuentes` avisa al auditor que la
    # respuesta uso el anexo federal de aeropuerto, no solo el reglamento base.
    "CARRETERAS-FEDERAL-AEROPUERTO":
        "Reglamento de Tránsito en Carreteras y Puentes Federales (anexo aeropuerto/Uber)",
}

# FAMILIA de jurisdiccion (para auditar cruces REALES). CDMX y lo federal son
# familias distintas; el anexo de aeropuerto/Uber pertenece a la familia FEDERAL
# (es un sub-corpus federal, NO un reglamento ajeno). El cruce que el sistema
# garantiza que NUNCA ocurre es entre FAMILIAS (CDMX <-> FEDERAL): las capas
# aumentadoras estan gateadas por ciudad.startswith("CARRETERAS-FEDERAL") en
# api.py/_recuperar, asi que una consulta CDMX jamas toca corpus federal y
# viceversa. Que un chunk federal y su anexo federal convivan SI es esperado.
_REGLAMENTO_FAMILIA = {
    "CDMX": "CDMX",
    "CARRETERAS-FEDERAL": "FEDERAL",
    "CARRETERAS-FEDERAL-AEROPUERTO": "FEDERAL",
}


def _norm_ciudad(ciudad: Optional[str]) -> str:
    """Normaliza la clave de ciudad a la forma canonica MAYUSCULA, igual que
    router.ciudades.normalizar ("", None, "cdmx" -> "CDMX"). Replicado local para
    que el logger no dependa de imports del cerebro y nunca rompa el flujo."""
    c = (str(ciudad or "").strip().upper())
    if not c or c == "CDMX":
        return "CDMX"
    return c


def _nombre_reglamento(clave: str) -> str:
    """Nombre oficial del reglamento para una clave de ciudad/corpus. Si la clave
    no esta en el mapa, devuelve la clave tal cual (degradacion segura)."""
    clave = _norm_ciudad(clave)
    return _REGLAMENTO_NOMBRE.get(clave, clave)


def _familia_reglamento(clave: str) -> str:
    """Familia de jurisdiccion (CDMX | FEDERAL) de una clave de corpus. El anexo
    de aeropuerto/Uber cae en FEDERAL. Default a la clave si es desconocida."""
    clave = _norm_ciudad(clave)
    return _REGLAMENTO_FAMILIA.get(clave, clave)


def _reglamentos_de_chunks(chunks):
    """GROUND TRUTH de la auditoria: lista distinta de reglamentos a los que
    pertenecen REALMENTE los chunks recuperados (campo `ciudad` de cada chunk),
    preservando el orden de aparicion. Para una consulta CDMX limpia da
    [CDMX]; una consulta federal con gate Uber da [FEDERAL base, anexo federal]
    (misma familia FEDERAL, esperado). Un chunk de OTRA familia que la elegida
    seria un bug real -> el verificador lo marca como tripwire. Devuelve lista de
    dicts {clave, nombre, familia}. Vacia en cache hit (no hay chunks)."""
    out = []
    seen = set()
    try:
        for item in (chunks or []):
            ch = item.get("chunk", {}) if isinstance(item, dict) else {}
            clave = _norm_ciudad(ch.get("ciudad", ""))
            if clave and clave not in seen:
                seen.add(clave)
                out.append({
                    "clave": clave,
                    "nombre": _nombre_reglamento(clave),
                    "familia": _familia_reglamento(clave),
                })
    except Exception:
        pass
    return out


def registrar(
    query: str,
    ciudad: str = "",
    via: str = "texto",
    respuesta_obj=None,
    chunks=None,
    meta_loop=None,
    uso=None,
    cache_hit: bool = False,
    bloqueado: bool = False,
    latencia_seg: Optional[float] = None,
    latencia_recuperacion: Optional[float] = None,
    latencia_generacion: Optional[float] = None,
) -> dict:
    """
    Escribe una linea JSON auditable. Devuelve el registro (util en tests).
    Nunca lanza: ante error de I/O o de extraccion devuelve {} en silencio.

    Parametros:
      respuesta_obj : ConsultaResponse (o dict) ya producido; None si fue bloqueada.
      chunks        : lista de items {'chunk': {...}} recuperados (vacia en cache hit).
      meta_loop     : meta del pipeline (iteraciones, etc.).
      uso           : dict de uso/tokens del generador (costo_usd, guardrail...).
      latencia_seg  : tiempo TOTAL de la consulta en segundos (perf_counter), o None.
      latencia_recuperacion : segundos solo de _recuperar (retrieval+rerank+eval), o None.
      latencia_generacion   : segundos solo de la generacion Sonnet (stream), o None.
        AUDITOR DE LATENCIA (HANDOFF #17 §2.3): estos 3 campos dan visibilidad
        permanente e historica del tiempo de respuesta por consulta. Opcionales:
        si no se pasan quedan null y el registro funciona igual que antes.
    """
    if not _activo():
        return {}
    try:
        respuesta_txt = _campo(respuesta_obj, "respuesta", "") or ""
        chunks_ids, articulos = _ids_y_articulos(chunks)
        meta_loop = meta_loop or {}
        uso = uso or {}

        # REGLAMENTO de la consulta (auditoria, $0). Dos angulos:
        #  - reglamento / reglamento_id / reglamento_familia: la jurisdiccion que
        #    ELIGIO el usuario (arg `ciudad`, ya normalizado por api). Es la fuente
        #    autoritativa de "que reglamento pidio el ciudadano". NO se usa
        #    meta_loop["ciudad"] porque el augmentador de aeropuerto lo reescribe a
        #    la coleccion del anexo (hack de grounding), lo que falsearia el id.
        #  - reglamento_fuentes: el GROUND TRUTH — el/los reglamento(s) a los que
        #    pertenecen los chunks REALMENTE recuperados, con su familia. Confirma
        #    que la respuesta se anclo en el corpus correcto. Si apareciera una
        #    familia distinta a la elegida (CDMX en federal o viceversa) seria un
        #    cruce imposible-por-diseno = bug; el verificador lo marca como tripwire.
        reglamento_id = _norm_ciudad(ciudad or meta_loop.get("ciudad"))
        reglamento_fuentes = _reglamentos_de_chunks(chunks)

        registro = {
            "ts":                     datetime.now().isoformat(timespec="seconds"),
            "id":                     _id_corto(query, ciudad),
            "ciudad":                 ciudad or "",
            "query":                  query or "",
            "via":                    via,
            "reglamento":             _nombre_reglamento(reglamento_id),
            "reglamento_id":          reglamento_id,
            "reglamento_familia":     _familia_reglamento(reglamento_id),
            "reglamento_fuentes":     reglamento_fuentes,
            "respuesta":              respuesta_txt,
            "fuentes_citadas":        _extraer_fuentes(respuesta_txt),
            "chunks_ids":             chunks_ids,
            "articulos_recuperados":  articulos,
            "cache_hit":              bool(cache_hit or _campo(respuesta_obj, "cache_hit", False)),
            "guardrail":              bool(_campo(respuesta_obj, "guardrail", uso.get("guardrail_interceptado", False))),
            "bloqueado":              bool(bloqueado or meta_loop.get("bloqueado", False)),
            "confianza":              _campo(respuesta_obj, "confianza", None),
            "iteraciones":            _campo(respuesta_obj, "iteraciones",
                                             meta_loop.get("iteraciones", meta_loop.get("intento", None))),
            "costo_usd":              _campo(respuesta_obj, "costo_usd", uso.get("costo_usd", None)),
            "modelo":                 _MODELO_DEFAULT,
            # AUDITOR DE LATENCIA ($0, HANDOFF #17 §2.3): tiempo de respuesta por
            # consulta. null cuando el call site no cronometro (degradacion segura).
            "latencia_seg":           _redondear(latencia_seg),
            "latencia_recuperacion":  _redondear(latencia_recuperacion),
            "latencia_generacion":    _redondear(latencia_generacion),
            # Campos que se llenan en la Etapa 2 (verificacion):
            "veredicto":              None,   # "correcta" | "incorrecta" | "dudosa"
            "veredicto_nota":         None,
            "verificado_ts":          None,
        }

        _LOG_DIR.mkdir(parents=True, exist_ok=True)
        ruta = _LOG_DIR / f"consultas_{datetime.now():%Y-%m-%d}.jsonl"
        with ruta.open("a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")

        # Persistencia en Supabase (sobrevive redeployments en Railway).
        # Silencioso: si falla Supabase el log local ya esta escrito y el flujo
        # principal no se rompe. Usa la misma service_role key que auth.py.
        _guardar_en_supabase(registro)

        return registro
    except Exception:
        return {}  # el logger nunca debe romper el flujo principal


def _guardar_en_supabase(registro: dict) -> None:
    """Inserta el registro en la tabla consultas_log de Supabase.
    Silencioso ante cualquier error (Supabase no configurado, red, etc.).
    Usa upsert por id para que reruns de Streamlit no dupliquen filas."""
    try:
        url  = os.environ.get("SUPABASE_URL", "")
        key  = os.environ.get("SUPABASE_SERVICE_KEY", "")
        if not url or not key:
            return  # modo desarrollo sin Supabase — no hacer nada

        import urllib.request as _ur

        # Mapear el registro local a los campos de la tabla Supabase.
        # JSONB: listas/dicts se serializan a JSON string via json.dumps.
        fila = {
            "id":                     registro["id"],
            "ts":                     registro["ts"],
            "ciudad":                 registro.get("ciudad", ""),
            "reglamento":             registro.get("reglamento", ""),
            "via":                    registro.get("via", "texto"),
            "query":                  registro.get("query", ""),
            "respuesta":              registro.get("respuesta", ""),
            "fuentes_citadas":        registro.get("fuentes_citadas", []),
            "articulos_recuperados":  registro.get("articulos_recuperados", []),
            "chunks_ids":             registro.get("chunks_ids", []),
            "cache_hit":              bool(registro.get("cache_hit", False)),
            "guardrail":              bool(registro.get("guardrail", False)),
            "bloqueado":              bool(registro.get("bloqueado", False)),
            "iteraciones":            registro.get("iteraciones"),
            "costo_usd":              registro.get("costo_usd"),
            "latencia_seg":           registro.get("latencia_seg"),
            "latencia_recuperacion":  registro.get("latencia_recuperacion"),
            "latencia_generacion":    registro.get("latencia_generacion"),
            "modelo":                 registro.get("modelo", ""),
            "veredicto":              registro.get("veredicto"),
            "veredicto_nota":         registro.get("veredicto_nota"),
            "verificado_ts":          registro.get("verificado_ts"),
        }

        payload = json.dumps(fila, ensure_ascii=False, default=str).encode("utf-8")
        endpoint = f"{url.rstrip('/')}/rest/v1/consultas_log"
        req = _ur.Request(
            endpoint,
            data=payload,
            headers={
                "apikey":        key,
                "Authorization": f"Bearer {key}",
                "Content-Type":  "application/json",
                "Prefer":        "resolution=merge-duplicates",  # upsert por id
            },
            method="POST",
        )
        with _ur.urlopen(req, timeout=4) as resp:
            resp.read()  # consumir para liberar la conexion
    except Exception:
        pass  # nunca romper el flujo principal


def _percentil(valores, p: float):
    """Percentil p (0-100) de una lista de numeros, por interpolacion lineal.
    Devuelve None si la lista esta vacia. Replicado local (sin numpy) para que el
    logger no dependa de imports pesados y nunca rompa."""
    try:
        xs = sorted(float(v) for v in valores if v is not None)
        if not xs:
            return None
        if len(xs) == 1:
            return round(xs[0], 2)
        k = (len(xs) - 1) * (p / 100.0)
        lo = math.floor(k)
        hi = math.ceil(k)
        if lo == hi:
            return round(xs[int(k)], 2)
        return round(xs[lo] + (xs[hi] - xs[lo]) * (k - lo), 2)
    except Exception:
        return None


def resumen(dia: Optional[str] = None) -> dict:
    """
    Lee el JSONL del dia (o de hoy) y devuelve metricas rapidas ($0): total,
    via, cache_hit, bloqueadas, verificadas, y conteo por veredicto. Util para
    saber cuanto hay pendiente de revisar sin abrir el archivo a mano.
    """
    dia = dia or f"{datetime.now():%Y-%m-%d}"
    ruta = _LOG_DIR / f"consultas_{dia}.jsonl"
    out = {
        "dia": dia, "ruta": str(ruta), "total": 0,
        "texto": 0, "voz": 0, "cache_hit": 0, "bloqueadas": 0,
        "verificadas": 0, "pendientes": 0,
        "veredictos": {"correcta": 0, "incorrecta": 0, "dudosa": 0, "null": 0},
        "por_reglamento": {},
        # AUDITOR DE LATENCIA (HANDOFF #17 §2.3): p50/p95/max del tiempo total de
        # respuesta del dia, y el desglose hit vs miss (un hit es ~0s, un miss paga
        # el pipeline completo: separarlos evita que el cache "disfrace" la latencia).
        "latencia": {
            "muestras": 0, "p50": None, "p95": None, "max": None,
            "p50_miss": None, "p95_miss": None, "max_miss": None,
            "p50_hit": None, "max_hit": None,
        },
    }
    _lat_all, _lat_miss, _lat_hit = [], [], []
    try:
        if not ruta.exists():
            return out
        with ruta.open(encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    r = json.loads(ln)
                except Exception:
                    continue
                out["total"] += 1
                if r.get("via") == "voz":
                    out["voz"] += 1
                else:
                    out["texto"] += 1
                if r.get("cache_hit"):
                    out["cache_hit"] += 1
                if r.get("bloqueado"):
                    out["bloqueadas"] += 1
                # Desglose por reglamento (jurisdiccion elegida). Robusto ante
                # registros viejos que aun no tengan el campo (cae a la ciudad).
                reg = r.get("reglamento") or _nombre_reglamento(r.get("ciudad", ""))
                out["por_reglamento"][reg] = out["por_reglamento"].get(reg, 0) + 1
                v = r.get("veredicto")
                if v in ("correcta", "incorrecta", "dudosa"):
                    out["veredictos"][v] += 1
                    out["verificadas"] += 1
                else:
                    out["veredictos"]["null"] += 1
                    out["pendientes"] += 1
                # Latencia total de la consulta (si el registro la trae). Se separa
                # en hit vs miss para no mezclar ~0s de cache con el pipeline completo.
                lat = r.get("latencia_seg")
                if isinstance(lat, (int, float)):
                    _lat_all.append(lat)
                    if r.get("cache_hit"):
                        _lat_hit.append(lat)
                    else:
                        _lat_miss.append(lat)
    except Exception:
        pass
    # Agregados de latencia ($0, en memoria). p50/p95/max global + desglose hit/miss.
    try:
        L = out["latencia"]
        L["muestras"] = len(_lat_all)
        if _lat_all:
            L["p50"] = _percentil(_lat_all, 50)
            L["p95"] = _percentil(_lat_all, 95)
            L["max"] = round(max(_lat_all), 2)
        if _lat_miss:
            L["p50_miss"] = _percentil(_lat_miss, 50)
            L["p95_miss"] = _percentil(_lat_miss, 95)
            L["max_miss"] = round(max(_lat_miss), 2)
        if _lat_hit:
            L["p50_hit"] = _percentil(_lat_hit, 50)
            L["max_hit"] = round(max(_lat_hit), 2)
    except Exception:
        pass
    return out


if __name__ == "__main__":
    import sys
    print(json.dumps(resumen(), ensure_ascii=False, indent=2))
    sys.exit(0)
