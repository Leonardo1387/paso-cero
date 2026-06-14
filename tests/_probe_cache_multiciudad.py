#!/usr/bin/env python3
"""
PROBE $0 — Paso 6: el cache semantico AISLA por ciudad (RAM + SQLite).
=============================================================================
Verifica el fix de la fase 7.3 multi-ciudad: una misma pregunta en dos ciudades
NO debe devolver la respuesta de la otra ciudad, ni en la capa RAM (busqueda por
similitud coseno en _CACHE_SEMANTICO) ni en la capa SQLite (PRIMARY KEY = id).

Costo: CERO. Solo usa el embedding local (cacheado) + SQLite en memoria. Sin LLM.

Modela el mundo de produccion (FastAPI, requests concurrentes intercaladas):
  - Se guarda la MISMA pregunta para CDMX y para GDL con respuestas DISTINTAS.
  - cache_buscar(query, "CDMX") debe traer la respuesta de CDMX.
  - cache_buscar(query, "GDL")  debe traer la respuesta de GDL.
  - cache_buscar(query, "MTY")  (ciudad sin entradas) debe ser MISS (None).
  - En SQLite, _entry_id difiere por ciudad => sin colision de PRIMARY KEY.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import search as s
import cache_db as cdb

FALLOS = 0

def check(nombre, cond):
    global FALLOS
    estado = "OK  " if cond else "FAIL"
    if not cond:
        FALLOS += 1
    print(f"  [{estado}] {nombre}")
    return cond

print("=" * 78)
print("PROBE $0 — Paso 6: cache semantico aislado por ciudad (RAM + SQLite)")
print("=" * 78)

# Aislar el estado del cache RAM para esta prueba.
s.cache_limpiar()

PREGUNTA = "me pasé un alto y no traigo licencia, cuanto es la multa"
RESP_CDMX = "En CDMX (Art.10 frac.X): multa de 5 a 10 UMA por no portar licencia."
RESP_GDL  = "En Guadalajara (Art.77): multa equivalente a 12 UMA por conducir sin licencia."

# --- 1) CAPA RAM: guardar la misma pregunta en dos ciudades -----------------
print("\n[1] Capa RAM (_CACHE_SEMANTICO, busqueda por similitud coseno)")
s.cache_guardar(PREGUNTA, [], {"art": "10"}, RESP_CDMX, {}, ciudad="CDMX")
s.cache_guardar(PREGUNTA, [], {"art": "77"}, RESP_GDL,  {}, ciudad="GDL")

# Consulta casi identica (sim > CACHE_THRESHOLD=0.95). Ambas ciudades tienen una
# entrada que matchea por similitud ~1.0; el filtro por ciudad es lo UNICO que
# decide cual gana. Es la prueba mas estricta de aislamiento: sin el filtro, el
# empate de similitud devolveria cualquiera de las dos (contaminacion cruzada).
CONSULTA = PREGUNTA

hit_cdmx = s.cache_buscar(CONSULTA, "CDMX")
hit_gdl  = s.cache_buscar(CONSULTA, "GDL")
hit_mty  = s.cache_buscar(CONSULTA, "MTY")   # ciudad sin entradas
hit_def  = s.cache_buscar(CONSULTA)          # sin ciudad -> CDMX (retrocompat)

check("CDMX devuelve respuesta de CDMX",
      hit_cdmx is not None and hit_cdmx["entrada"]["respuesta"] == RESP_CDMX)
check("GDL devuelve respuesta de GDL",
      hit_gdl is not None and hit_gdl["entrada"]["respuesta"] == RESP_GDL)
check("CDMX NO fuga la respuesta de GDL",
      hit_cdmx is not None and hit_cdmx["entrada"]["respuesta"] != RESP_GDL)
check("GDL NO fuga la respuesta de CDMX",
      hit_gdl is not None and hit_gdl["entrada"]["respuesta"] != RESP_CDMX)
check("MTY (ciudad sin datos) -> MISS (None)", hit_mty is None)
check("sin ciudad -> CDMX por defecto (retrocompat)",
      hit_def is not None and hit_def["entrada"]["respuesta"] == RESP_CDMX)

# --- 2) CAPA SQLite: el id incluye la ciudad (sin colision PRIMARY KEY) ------
print("\n[2] Capa SQLite (_entry_id / PRIMARY KEY)")
qn = cdb._normalizar(PREGUNTA)
id_cdmx = cdb._entry_id(qn, "CDMX")
id_gdl  = cdb._entry_id(qn, "GDL")
id_def  = cdb._entry_id(qn)        # sin ciudad
id_cdmx2 = cdb._entry_id(qn, "cdmx")  # case-insensitive

check("id(CDMX) != id(GDL) -> sin colision de PRIMARY KEY", id_cdmx != id_gdl)
check("id sin ciudad == id(CDMX) (retrocompat: default CDMX)", id_def == id_cdmx)
check("id('cdmx') == id('CDMX') (normalizacion canonica)", id_cdmx2 == id_cdmx)

# --- 3) Normalizador de ciudad coherente entre ambos modulos ----------------
print("\n[3] Normalizador de ciudad (misma clave en search.py y cache_db.py)")
for raw in ["", None, "cdmx", " CDMX ", "gdl", "GDL"]:
    a = s._norm_ciudad(raw)
    b = cdb._norm_ciudad(raw)
    check(f"_norm_ciudad({raw!r}): search={a} == cache_db={b}", a == b)

# --- 4) INTEGRACION Paso 7: api._procesar_query CABLEA la ciudad al lookup ---
# Antes del Paso 7, _procesar_query llamaba cache_buscar(query) SIN ciudad, asi que
# el lookup filtraba SIEMPRE contra CDMX (default) y una consulta de otra ciudad
# nunca hallaba su propio cache. Aqui interceptamos cache_buscar con un espia que
# registra la ciudad recibida y devuelve un hit sintetico (corta el pipeline pesado;
# $0, sin red, sin LLM, sin TTS). Confirmamos que la ciudad del request llega tal cual.
print("\n[4] Integracion Paso 7 (api._procesar_query pasa ciudad a cache_buscar)")
try:
    import api as _api
    from router import ciudades as _ci

    _capturado = {}

    def _spy_cache_buscar(query, ciudad=""):
        _capturado["ciudad"] = ciudad
        # hit sintetico con mp3_path no vacio -> evita la rama de generacion TTS ($0)
        return {
            "entrada": {"respuesta": "ok", "mp3_path": "/tmp/_probe_no_existe.mp3",
                        "meta": {}, "uso": {}},
            "similitud": 0.99,
        }

    _orig = _api.search_mod.cache_buscar
    _api.search_mod.cache_buscar = _spy_cache_buscar
    try:
        _resp_gdl = _api._procesar_query("consulta de prueba", "GDL")
        check("_procesar_query('GDL') -> cache_buscar recibe 'GDL'",
              _capturado.get("ciudad") == "GDL")
        check("hit del cache corta el pipeline (cache_hit=True, costo 0)",
              _resp_gdl.cache_hit is True and _resp_gdl.costo_usd == 0.0)

        _capturado.clear()
        _api._procesar_query("consulta de prueba", "cdmx")
        check("_procesar_query('cdmx') -> cache_buscar recibe 'CDMX' canonico",
              _capturado.get("ciudad") == _ci.normalizar("cdmx") == "CDMX")
    finally:
        _api.search_mod.cache_buscar = _orig
except Exception as _e:
    check(f"integracion api._procesar_query disponible ({type(_e).__name__}: {_e})", False)

# Limpieza
s.cache_limpiar()

print("\n" + "=" * 78)
if FALLOS == 0:
    print("RESULTADO: SIN CONTAMINACION  [PASO 6 CORRECTO]")
    print("  Cache aislado por ciudad en ambas capas. Seguro multi-ciudad concurrente.")
else:
    print(f"RESULTADO: {FALLOS} FALLO(S)  [REVISAR]")
print("=" * 78)
sys.exit(1 if FALLOS else 0)
