"""
api.py — FastAPI para Paso Cero
================================
Expone el cerebro RAG (search.py) como API REST.
El cerebro no se toca: este archivo solo lo llama.

Endpoints:
  GET  /salud         healthcheck
  POST /consulta      query texto -> respuesta + audio_url opcional
  POST /consulta/voz  audio (multipart) -> STT -> query -> respuesta + audio_url

Levantar:
  source venv/bin/activate
  uvicorn api:app --reload --port 8000

Variables de entorno requeridas (mismo .env que Streamlit):
  ANTHROPIC_API_KEY
  OPENAI_API_KEY  (opcional; sin creditos el audio no se genera pero la app funciona)
"""

import os
import sys
import tempfile
from pathlib import Path

from dotenv import load_dotenv

# Cargar .env igual que app.py — antes de cualquier import que necesite keys
_BASE = Path(__file__).parent
load_dotenv(dotenv_path=_BASE / ".env", override=False)  # Railway env vars tienen prioridad

# Asegurar que los modulos del proyecto sean importables
if str(_BASE) not in sys.path:
    sys.path.insert(0, str(_BASE))

os.environ.setdefault("TQDM_DISABLE", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")

import asyncio
import time
import json
import hmac
import hashlib
from collections import defaultdict

from fastapi import FastAPI, HTTPException, Request, UploadFile, File, Form, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.middleware.base import BaseHTTPMiddleware
from typing import List, Optional

import search as search_mod
import followup as followup_mod
import cache_db
import auth
import threading
from tts_client import generar_audio
import tts_client
import telemetria_cobertura  # capa 4: telemetria de cobertura ($0, aditiva, no toca el cerebro)
import logger_consultas       # Etapa 1 (modo pruebas): documento auditable de TODAS las consultas ($0)
import costos_meter           # Medidor REAL de costo LLM (Sonnet + Haiku) por llamada. $0, a prueba de fallos.

# Activar el medidor de costo ANTES de servir: parchea Messages.create una sola
# vez para anotar modelo+tokens+costo de TODAS las llamadas Anthropic (Sonnet Y
# Haiku) en data/logs_consultas/llm_meter_*.jsonl. El wrapper llama primero a la
# funcion original (cero superficie nueva de fallo) y registra despues en un
# try/except aislado. Interruptor: METER_LLM=off en el .env. Revertir: borrar
# estas 2 lineas. NO toca el cerebro ni el router.
costos_meter.activar()

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Paso Cero API",
    description="Abogado vial RAG para Mexico. Consulta reglamentos de transito.",
    version="0.1.0",
)

# CORS configurable por env. Default: puertos dev locales (Vite + Streamlit).
# En Railway setear CORS_ORIGINS=https://tupwa.com,https://www.tupwa.com
_CORS_ORIGINS_RAW = os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://localhost:8501")
_CORS_ORIGINS = [o.strip() for o in _CORS_ORIGINS_RAW.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate-limit basico anti-abuso por IP (sin dependencias extra).
# Configurable: RATE_LIMIT_PER_MIN (default 30). En Railway subir a 60+ si hace falta.
_RL_MAX = int(os.environ.get("RATE_LIMIT_PER_MIN", "30"))
_rl_counts: dict = defaultdict(list)  # ip -> [unix timestamps ultimos 60s]

class _RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        ip = request.client.host if request.client else "unknown"
        now = time.time()
        _rl_counts[ip] = [t for t in _rl_counts[ip] if now - t < 60]
        if len(_rl_counts[ip]) >= _RL_MAX:
            return JSONResponse(
                status_code=429,
                content={"detail": f"Demasiadas solicitudes. Limite: {_RL_MAX}/min por IP."},
            )
        _rl_counts[ip].append(now)
        return await call_next(request)

app.add_middleware(_RateLimitMiddleware)

# Headers de seguridad (FASE D.4). Se agregan a TODAS las respuestas. $0, sin deps.
# Se usa setdefault para NO pisar ningun header que ya venga de otra capa.
# Revertir: borrar esta clase + su add_middleware.
_HSTS_MAX_AGE = os.environ.get("HSTS_MAX_AGE", "31536000")  # 1 anio en segundos

class _SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        # Forzar HTTPS en el navegador (incl. subdominios) durante 1 anio.
        response.headers.setdefault(
            "Strict-Transport-Security", f"max-age={_HSTS_MAX_AGE}; includeSubDomains"
        )
        # No adivinar el content-type (evita MIME-sniffing).
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        # No permitir embeber la pagina en iframes (anti-clickjacking).
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Content-Security-Policy", "frame-ancestors 'none'")
        # No filtrar la URL completa como referer hacia terceros.
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

app.add_middleware(_SecurityHeadersMiddleware)

# Servir los MP3 del cache como archivos estaticos
_AUDIO_DIR = _BASE / "data" / "cache_audio"
_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/audio", StaticFiles(directory=str(_AUDIO_DIR)), name="audio")

# ---------------------------------------------------------------------------
# Servir el frontend React (dist/) como SPA
# DEBE ir DESPUES de todos los endpoints de la API
# Se registra al final del archivo para no bloquear rutas /consulta /usuario etc.
# ---------------------------------------------------------------------------
_FRONTEND_DIST = _BASE / "frontend" / "dist"

def _montar_frontend():
    """Monta el frontend si el dist existe (prod). En dev Vite corre aparte."""
    if _FRONTEND_DIST.exists():
        # Archivos estaticos (JS, CSS, iconos)
        app.mount("/assets", StaticFiles(directory=str(_FRONTEND_DIST / "assets")), name="assets")

        @app.get("/manifest.json")
        def _manifest():
            return FileResponse(str(_FRONTEND_DIST / "manifest.json"))

        @app.get("/sw.js")
        def _sw():
            return FileResponse(str(_FRONTEND_DIST / "sw.js"), media_type="application/javascript")

        # SPA catch-all: cualquier ruta no-API devuelve index.html
        @app.get("/{full_path:path}", include_in_schema=False)
        def _spa_fallback(full_path: str):
            index = _FRONTEND_DIST / "index.html"
            if index.exists():
                return FileResponse(str(index))
            return JSONResponse({"detail": "Frontend no disponible"}, status_code=404)

# NOTA: _montar_frontend() se llama al final del archivo para que el catch-all
# /{full_path:path} no bloquee los endpoints de API registrados despues.


@app.on_event("startup")
def _startup():
    """Carga cache SQLite al arrancar y precarga el modelo de embeddings
    para eliminar el cold-start (~10s) en la primera consulta."""
    # FASE C — Seed del cache: sembrar respuestas BLINDADAS desde data/cache_seed.json
    # ANTES de inicializar(), para que inicializar las cargue a RAM (recalculando
    # vectores) junto con el resto. Idempotente ($0, no llama a Sonnet). Se salta
    # si el cache esta apagado (CACHE_MODO=off) para no contaminar el modo pruebas.
    if os.environ.get("CACHE_MODO", "on").strip().lower() != "off":
        try:
            ns = cache_db.sembrar_seed()
            print(f"[api] startup: {ns} entradas de seed sembradas", flush=True)
        except Exception as _e:
            print(f"[api] startup: seed fallo (no critico): {_e}", flush=True)
    n = cache_db.inicializar()
    print(f"[api] startup: {n} entradas de cache cargadas")
    # Reducir footprint de torch cuando se cargue
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    # Precargar modelo de embeddings: el Dockerfile ya lo descarga en build time,
    # aqui solo lo carga en RAM para que la 1a query no pague el cold-start.
    # Viable en Railway Hobby (8 GB RAM; el modelo ocupa ~600 MB-1 GB).
    try:
        import search as _s
        _s._get_modelo(_s.EMBEDDING_MODEL)
        print("[api] startup: modelo de embeddings precargado OK", flush=True)
    except Exception as _e:
        print(f"[api] startup: no se pudo precargar modelo: {_e}", flush=True)

    # FIX-LATENCIA (handoff #66): precalentar indice FAISS + BM25 de las colecciones
    # activas para que la PRIMERA consulta real no pague el cold-start (indice B2B
    # ~9s de lectura de disco + construccion de BM25Okapi sobre 817 docs). Sin esto,
    # el primer usuario tras cada redeploy/reciclaje de contenedor sufre ~15-20s extra.
    # Es el patron que ya se usa para el modelo de embeddings, extendido al indice.
    # Controlable por env (PRECALENTAR_INDICES=off para saltarlo en tests). Tolerante
    # a fallos: si una coleccion no existe, se ignora y sigue con las demas. $0 (solo
    # lecturas de disco locales, cero llamadas a API).
    if os.environ.get("PRECALENTAR_INDICES", "on").strip().lower() != "off":
        _cols_precalentar = [
            c.strip() for c in os.environ.get(
                "PRECALENTAR_COLECCIONES",
                "CARRETERAS-FEDERAL-B2B,CARRETERAS-FEDERAL,CDMX",
            ).split(",") if c.strip()
        ]
        try:
            import search as _s2
            import time as _t
            for _col in _cols_precalentar:
                try:
                    _t0 = _t.perf_counter()
                    _idx, _regs, _info = _s2.cargar_indice(_col)
                    # Construir BM25 (se cachea por tuple(indices_validos)); una query
                    # dummy fuerza la construccion sin costo de API.
                    _validos = list(range(len(_regs)))
                    _s2._bm25_search("precalentamiento", _regs, _validos, 1)
                    print(f"[api] startup: precalentado {_col} "
                          f"({len(_regs)} regs) en {_t.perf_counter()-_t0:.2f}s", flush=True)
                except SystemExit:
                    # cargar_indice hace sys.exit si faltan archivos; no queremos matar
                    # el server por una coleccion opcional inexistente.
                    print(f"[api] startup: {_col} sin corpus en disco, se omite", flush=True)
                except Exception as _ec:
                    print(f"[api] startup: precalentar {_col} fallo ({type(_ec).__name__}: {_ec})", flush=True)
        except Exception as _e2:
            print(f"[api] startup: precalentamiento global fallo: {_e2}", flush=True)


@app.get("/healthz", include_in_schema=False)
def _healthz():
    """Healthcheck ligero — solo verifica que el servidor responde."""
    return {"status": "ok"}

# ---------------------------------------------------------------------------
# Keys (se leen una sola vez al arrancar)
# ---------------------------------------------------------------------------

_ANTHROPIC_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
_OPENAI_KEY    = os.environ.get("OPENAI_API_KEY", "")
_LLM_MODELO    = os.environ.get("LLM_MODELO", "claude-sonnet-4-6")
_ESTRATEGIA    = os.environ.get("ESTRATEGIA_RAG", "router").strip().lower()

# Etapa 1 (modo pruebas, HANDOFF #12): interruptor de cache por entorno.
# "on"  (default) -> comportamiento normal: lee y escribe cache.
# "off"            -> NO lee cache (cada query va en vivo) y NO escribe cache
#                     (una respuesta equivocada no queda servida desde cache).
#                     El TTS se sigue generando para que la app hable.
# Se revierte sin tocar codigo: basta cambiar CACHE_MODO en el .env y reiniciar.
_CACHE_MODO    = os.environ.get("CACHE_MODO", "on").strip().lower()

# ---------------------------------------------------------------------------
# Modelos Pydantic
# ---------------------------------------------------------------------------

class ConsultaRequest(BaseModel):
    query:   str   = Field(..., min_length=3, max_length=600, description="Pregunta del usuario en lenguaje natural")
    ciudad:  str   = Field(default="cdmx", description="Identificador del reglamento: 'cdmx' (unico por ahora)")
    user_id: Optional[str] = Field(default=None, description="ID de usuario (para conteo futuro en Supabase)")
    # HANDOFF_MVP_2026-09-29_33 §3.1a — OPCIÓN A: el historial viaja en el request
    # (backend stateless). Ultimos N mensajes [{rol:'user'|'bot', contenido:str}].
    # El backend lo sanea (máx 10 entradas, contenido ≤2000 chars) en followup.py.
    historial: Optional[List[dict]] = Field(
        default=None,
        description="Ultimos N mensajes [{rol:'user'|'bot', contenido:str}] para memoria conversacional (max 10)",
    )

class ConsultaResponse(BaseModel):
    respuesta:   str
    audio_url:   Optional[str]   = None   # URL relativa: /audio/<hash>.mp3
    cache_hit:   bool            = False
    cache_sim:   Optional[float] = None
    confianza:   Optional[str]   = None   # "alta" | "media" | "baja" | None
    guardrail:   bool            = False  # True si la respuesta fue interceptada
    costo_usd:   Optional[float] = None
    iteraciones: Optional[int]   = None

# ---------------------------------------------------------------------------
# Helpers internos
# ---------------------------------------------------------------------------

def _recuperar(query: str, ciudad: str, es_b2b: bool = False):
    """Recuperacion base + respaldo constitucional (derechos_ciudadanos) gateado.
    Paridad EXACTA con app.py._recuperar(): el respaldo DERECHOS-CIUDADANOS se
    fusiona con TODOS los reglamentos de transito menos la Constitucion y las
    colecciones internas (router/derechos._EXCLUIDAS). NO se aplica si ya disparo
    aeropuerto/servicios (flujos Uber/corralon ya afinados) para no perturbarlos.
    Aislado: si el modulo o la coleccion no existen, retorna la base sin tocar nada."""
    chunks, meta = _recuperar_base(query, ciudad, es_b2b=es_b2b)
    try:
        from router import derechos as _der
        ya_aumentado = bool(meta.get("aeropuerto_gate")) or \
                       ("servicios" in str(meta.get("estrategia", "")) or
                        "servaux" in str(meta.get("estrategia", "")))
        if (not ya_aumentado and _der.aplica(ciudad) and _der.existe()
                and _der.gate(query)):
            chunks, meta = _der.aumentar(query, chunks, meta,
                                         api_key=_ANTHROPIC_KEY, ciudad=ciudad)
    except Exception as e:
        print(f"[api] derechos fallo ({type(e).__name__}: {e}); sigo sin aumentar")
    return chunks, meta


def _recuperar_base(query: str, ciudad: str, es_b2b: bool = False):
    """Despacha recuperacion igual que app.py._recuperar_base()."""
    # --- Gate federal B2B (NOMs + SICT) — DOBLE CANDADO: ciudad federal AND es_b2b ---
    # A diferencia de aeropuerto, el gate NO evalua vocabulario (federal_b2b.gate() es
    # SIEMPRE True): si el cliente B2B tiene CARRETERAS-FEDERAL seleccionado, las
    # NOMs+SICT van IMPLICITAS. El UNICO candado es el entitlement es_b2b. Sin es_b2b,
    # el usuario nunca ve el overlay (flujo federal normal). Va ANTES de aeropuerto por
    # ser el producto premium; como aeropuerto solo dispara con 'uber'/'aeropuerto' y
    # B2B con es_b2b, rara vez colisionan. Aislado: si modulo/coleccion no existen,
    # sigue flujo normal.
    try:
        from router import federal_b2b as _b2b
        if es_b2b and ciudad and ciudad.strip().upper().startswith("CARRETERAS-FEDERAL") \
           and _b2b.gate(query) and _b2b.existe():
            return _b2b.recuperar_aumentado(query, api_key=_ANTHROPIC_KEY, ciudad=ciudad, top_k=16)
    except Exception as e:
        print(f"[api] federal_b2b fallo ({type(e).__name__}: {e}); sigo flujo normal")
    # --- Gate aeropuerto (escudo legal Uber) — paridad con app.py + harness ---
    # Sin esto, una consulta federal "soy conductor de uber..." NUNCA consultaba la
    # coleccion del amparo. Aislado: si modulo/coleccion no existen, sigue flujo normal.
    try:
        from router import aeropuerto as _aero
        if ciudad and ciudad.strip().upper().startswith("CARRETERAS-FEDERAL") \
           and _aero.gate(query) and _aero.existe():
            return _aero.recuperar_aumentado(query, api_key=_ANTHROPIC_KEY, ciudad=ciudad, top_k=12)
    except Exception as e:
        print(f"[api] aeropuerto fallo ({type(e).__name__}: {e}); sigo flujo normal")
    # --- Gate Guadalajara municipal (overlay nicho: parquimetro/valet/araña/etc.) ---
    # La ciudad GUADALAJARA cae por defecto en la Ley de Jalisco (base grounded); el
    # overlay municipal SOLO se activa cuando el gate de vocabulario dispara. Aislado:
    # si modulo/coleccion no existen, sigue flujo normal.
    try:
        from router import guadalajara as _gdl
        if ciudad and ciudad.strip().upper().startswith("GUADALAJARA") \
           and _gdl.gate(query) and _gdl.existe():
            return _gdl.recuperar_aumentado(query, api_key=_ANTHROPIC_KEY, ciudad=ciudad, top_k=12)
    except Exception as e:
        print(f"[api] guadalajara fallo ({type(e).__name__}: {e}); sigo flujo normal")
    # --- Gate Zapopan municipal (overlay nicho: guardianes viales/inmovilizador/etc.) ---
    # La ciudad ZAPOPAN cae por defecto en la Ley de Jalisco (base grounded); el
    # overlay municipal SOLO se activa cuando el gate de vocabulario dispara. Aislado:
    # si modulo/coleccion no existen, sigue flujo normal.
    try:
        from router import zapopan as _zap
        if ciudad and ciudad.strip().upper().startswith("ZAPOPAN") \
           and _zap.gate(query) and _zap.existe():
            return _zap.recuperar_aumentado(query, api_key=_ANTHROPIC_KEY, ciudad=ciudad, top_k=12)
    except Exception as e:
        print(f"[api] zapopan fallo ({type(e).__name__}: {e}); sigo flujo normal")
    # --- Gate servicios auxiliares (costos corralon/grua/deposito federales) ---
    try:
        from router import servicios_auxiliares as _sa
        if ciudad and ciudad.strip().upper().startswith("CARRETERAS-FEDERAL") \
           and _sa.gate(query) and _sa.existe():
            return _sa.recuperar_aumentado(query, api_key=_ANTHROPIC_KEY, ciudad=ciudad, top_k=12)
    except Exception as e:
        print(f"[api] servicios_auxiliares fallo ({type(e).__name__}: {e}); sigo flujo normal")
    # --- Gate autoridad_multa (Acuerdo 30/2026 SSC CDMX): lookup determinista $0 ---
    # SOLO CDMX. Paridad con app.py._recuperar_base(). recuperar_directo() devuelve
    # (chunks, meta) con meta["respuesta_directa"] ya redactada ($0): el call site la
    # entrega SIN Sonnet. Aislado: no-op si modulo/JSON no existen o el gate no dispara.
    try:
        from router import autoridad_multa as _am
        if _am.aplica(ciudad) and _am.existe() and _am.es_query_autoridad(query):
            return _am.recuperar_directo(query, api_key=_ANTHROPIC_KEY, ciudad=ciudad, top_k=12)
    except Exception as e:
        print(f"[api] autoridad_multa fallo ({type(e).__name__}: {e}); sigo flujo normal")

    # --- Corpus beta Escudo Legal (6 ramas canónicas de search.CORPUS_ESCUDO_LEGAL) ---
    # HANDOFF _31 §3.2 (RAÍZ 3): el set LOCAL viejo solo tenía 3 ramas; COMEX y
    # CORPORATIVO caían al router vial (excepción→fallback) y CONSTITUCION corría
    # router_A con léxico vial. Ahora se usa el set canónico de search.py.
    # Sin router especializado: van directo al retriever hibrido generico.
    if ciudad and ciudad.strip().upper() in search_mod.CORPUS_ESCUDO_LEGAL:
        return search_mod.buscar_con_evaluacion(
            query=query, top_k=12, filtro_ciudad=ciudad,
            verbose=False, api_key=_ANTHROPIC_KEY,
        )
    # --- fin gate Escudo Legal ---

    if _ESTRATEGIA == "router":
        try:
            from router import retriever_router
            chunks, meta = retriever_router.buscar_con_router(query, api_key=_ANTHROPIC_KEY, ciudad=ciudad)
            if chunks:
                return chunks, meta
        except Exception as e:
            print(f"[api] router fallo ({type(e).__name__}: {e}); fallback a hibrido")
    return search_mod.buscar_con_evaluacion(
        query=query,
        top_k=12,
        filtro_ciudad=ciudad,
        verbose=False,
        api_key=_ANTHROPIC_KEY,
    )


def _audio_url(mp3_path: Optional[str]) -> Optional[str]:
    """Convierte ruta absoluta a URL relativa servible.
    No verifica p.exists(): el TTS se genera en background y el frontend
    hace polling con esperarAudio() hasta que el archivo este listo."""
    if not mp3_path:
        return None
    p = Path(mp3_path)
    return f"/audio/{p.name}"


def _confianza(meta: dict) -> Optional[str]:
    """Extrae nivel de confianza del meta del pipeline."""
    score = meta.get("confianza_score", meta.get("score_final", None))
    if score is None:
        return None
    if score >= 0.75:
        return "alta"
    if score >= 0.45:
        return "media"
    return "baja"


def _procesar_query(query: str, ciudad: str, via: str = "texto", es_b2b: bool = False,
                    historial: Optional[list] = None) -> ConsultaResponse:
    """
    Logica central compartida entre /consulta (texto) y /consulta/voz.
    1. Check cache semantico ($0)  -- se SALTA si CACHE_MODO == "off" (modo pruebas)
    2. Si miss: pipeline RAG completo
    3. Si respuesta valida: generar TTS y guardar en cache (cache write se SALTA si "off")
    En TODOS los caminos (hit / miss / bloqueado) se registra la consulta en el
    documento auditable via logger_consultas (Etapa 1, $0).

    _33 (memoria conversacional, OPCIÓN A): `historial` opcional con los últimos N
    mensajes del hilo. Si la query es follow-up → se reescribe con Haiku en query
    autónoma, se SALTA el cache (leer y escribir) y se pasa contexto_previo al
    generador. Default None = comportamiento anterior byte-idéntico.
    """
    # Multi-ciudad (Paso 7): normalizar la ciudad UNA sola vez al entrar para que
    # cache_buscar + _recuperar + cache_db.guardar usen exactamente la misma clave
    # canonica. Sin esto el lookup filtraba siempre contra CDMX (default) y una
    # consulta de otra ciudad nunca hallaba su propio cache (MISS -> pago LLM).
    from router import ciudades as _ci
    ciudad = _ci.normalizar(ciudad)
    # AUDITOR DE LATENCIA (HANDOFF #17 §2.3): cronometro total de la consulta.
    _t0 = time.perf_counter()

    # _33: memoria conversacional (clasificador $0; reescritura Haiku solo si dispara)
    _hist = followup_mod.sanear_historial(historial)
    _es_fu = followup_mod._es_followup(query, _hist)
    _ctx_prev = followup_mod._contexto_turno_anterior(_hist) if _es_fu else ""
    query_original = query
    query_efectiva = query
    if _es_fu:
        _es_escudo_fu = str(ciudad).strip().upper() in search_mod.CORPUS_ESCUDO_LEGAL
        query_efectiva = search_mod.reescribir_query_con_contexto(
            query_original, _ctx_prev, _ANTHROPIC_KEY, neutro=_es_escudo_fu)

    # 1 — Cache hit?  (solo si el cache esta ACTIVO; en modo pruebas se salta).
    #     SALTO extra: consultas de autoridad de oficial (Acuerdo 30/2026) nunca
    #     usan cache (cada oficial/placa es distinto; frases parecidas se cruzarian).
    #     SALTO (_33): los follow-ups nunca usan cache.
    try:
        from router import autoridad_multa as _am_c
        _saltar_cache = _am_c.saltar_cache(ciudad, query)
    except Exception:
        _saltar_cache = False
    # CACHE_MODO: "on" = hit+write | "seed" = hit-only (no escribe MISS) | "off" = desactivado
    _t_cache0 = time.perf_counter()
    hit = search_mod.cache_buscar(query_efectiva, ciudad) if (_CACHE_MODO in ("on", "seed") and not _saltar_cache and not _es_fu) else None
    _lat_cache = time.perf_counter() - _t_cache0
    if hit:
        entrada  = hit["entrada"]
        mp3_path = entrada.get("mp3_path")
        # Si el HIT no tiene audio aun (entradas anteriores al TTS), generarlo ahora
        if not mp3_path and _OPENAI_KEY:
            mp3_path = tts_client.ruta_mp3_esperada(entrada["respuesta"])
            if mp3_path:
                entrada["mp3_path"] = mp3_path
                threading.Thread(
                    target=generar_audio, args=(entrada["respuesta"], _OPENAI_KEY), daemon=True
                ).start()
        resp_hit = ConsultaResponse(
            respuesta  = entrada["respuesta"],
            audio_url  = _audio_url(mp3_path),
            cache_hit  = True,
            cache_sim  = round(hit["similitud"], 4),
            confianza  = _confianza(entrada.get("meta", {})),
            guardrail  = entrada.get("uso", {}).get("guardrail_interceptado", False),
            costo_usd  = 0.0,
            iteraciones= entrada.get("meta", {}).get("iteraciones", 1),
        )
        logger_consultas.registrar(
            query, ciudad, via, respuesta_obj=resp_hit, chunks=[],
            meta_loop=entrada.get("meta", {}), uso=entrada.get("uso", {}),
            cache_hit=True,
            latencia_seg=time.perf_counter() - _t0,
        )
        return resp_hit

    # 2 — Miss: pipeline completo
    _t_recup0 = time.perf_counter()
    resultados, meta_loop = _recuperar(query_efectiva, ciudad, es_b2b=es_b2b)
    _lat_recup = time.perf_counter() - _t_recup0
    # _33: anotar la memoria conversacional en el meta (auditoría)
    if isinstance(meta_loop, dict):
        meta_loop["followup"] = _es_fu
        if query_efectiva != query_original:
            meta_loop["query_reescrita"] = query_efectiva

    if meta_loop.get("bloqueado"):
        # Registrar la consulta bloqueada en el documento auditable ANTES de salir,
        # para tener traza completa (el guardrail/blindaje tambien es dato valioso).
        logger_consultas.registrar(
            query_original, ciudad, via, respuesta_obj=None, chunks=resultados,
            meta_loop=meta_loop, uso={}, bloqueado=True,
            latencia_seg=time.perf_counter() - _t0,
            latencia_recuperacion=_lat_recup,
        )
        raise HTTPException(
            status_code=422,
            detail="Sin evidencia suficiente en el reglamento para responder esta consulta."
        )

    _t_gen0 = time.perf_counter()
    if meta_loop.get("respuesta_directa"):
        # BYPASS $0: fast-path determinista (autoridad_multa) ya redacto la respuesta.
        respuesta = meta_loop["respuesta_directa"]
        uso = {"costo_usd": 0.0, "input_tokens": 0, "output_tokens": 0}
    else:
        respuesta, uso = search_mod.generar_respuesta(
            query      = query_efectiva,
            chunks     = resultados,
            api_key    = _ANTHROPIC_KEY,
            modelo_llm = _LLM_MODELO,
            meta_loop  = meta_loop,
            contexto_previo = _ctx_prev,  # _33: continuidad del hilo
        )
    _lat_gen = time.perf_counter() - _t_gen0

    guardrail = uso.get("guardrail_interceptado", False)
    # FIX-B ANTI-CACHE-ENVENENADO: nunca cachear una respuesta de error de API
    # (sin creditos, timeout, rate-limit, etc.). generar_respuesta marca esos
    # fallos con es_error=True (y guardrail_interceptado=True). Sin este veto,
    # el mensaje "Error del servidor Anthropic" se guardaba como respuesta buena
    # y reaparecia como "cache hit". Determinista, $0, no toca calidad.
    es_error = uso.get("es_error", False)

    # 3 — Guardar en cache solo si paso el blindaje Y el cache esta ACTIVO.
    #     El TTS se genera SIEMPRE (para que la app hable), incluso en modo pruebas.
    _t_post0 = time.perf_counter()
    mp3_path = None
    _lat_tts_spawn = 0.0
    _lat_cache_guardar = 0.0
    if not guardrail and not es_error and not meta_loop.get("bloqueado"):
        if _OPENAI_KEY:
            # Predecir la ruta (idempotente por hash) y devolverla YA; generar en 2do plano.
            _t_tts0 = time.perf_counter()
            mp3_path = tts_client.ruta_mp3_esperada(respuesta)
            threading.Thread(
                target=generar_audio, args=(respuesta, _OPENAI_KEY), daemon=True
            ).start()
            _lat_tts_spawn = time.perf_counter() - _t_tts0
        if _CACHE_MODO == "on" and not meta_loop.get("respuesta_directa") and not _es_fu:
            _t_cg0 = time.perf_counter()
            # FIX-LATENCIA #2: guardar en cache en segundo plano. No bloquea el
            # HTTP 200 con el commit SQLite. El encode del query ya esta memoizado
            # (fue calculado en cache_buscar al inicio), asi que este thread es
            # barato; aun asi lo sacamos del camino critico del usuario.
            threading.Thread(
                target=cache_db.guardar,
                args=(query, ciudad, resultados, meta_loop, respuesta, uso),
                kwargs={"mp3_path": mp3_path},
                daemon=True,
            ).start()
            _lat_cache_guardar = time.perf_counter() - _t_cg0

    resp_miss = ConsultaResponse(
        respuesta  = respuesta,
        audio_url  = _audio_url(mp3_path),
        cache_hit  = False,
        confianza  = _confianza(meta_loop),
        guardrail  = guardrail,
        costo_usd  = uso.get("costo_usd"),
        iteraciones= meta_loop.get("iteraciones", meta_loop.get("intento", 1)),
    )
    _t_log0 = time.perf_counter()
    logger_consultas.registrar(
        query_original, ciudad, via, respuesta_obj=resp_miss, chunks=resultados,
        meta_loop=meta_loop, uso=uso, cache_hit=False,
        latencia_seg=time.perf_counter() - _t0,
        latencia_recuperacion=_lat_recup,
        latencia_generacion=_lat_gen,
    )
    _lat_log = time.perf_counter() - _t_log0
    # INSTRUMENTACION $0 (diagnostico fantasma): desglose de sub-fases DENTRO de
    # _procesar_query. Puros perf_counter + print, cero cambio de logica. El
    # FANTASMA es lo que queda del total tras restar cada bucket medido.
    _total = time.perf_counter() - _t0
    _post = time.perf_counter() - _t_post0
    _fantasma = _total - _lat_cache - _lat_recup - _lat_gen - _post
    print(
        f"[LATENCIA_BREAKDOWN] via={via} ciudad={ciudad} | total={_total:.2f}s | "
        f"cache_buscar={_lat_cache:.2f}s | recuperacion={_lat_recup:.2f}s | "
        f"generacion={_lat_gen:.2f}s | post={_post:.2f}s "
        f"(tts_spawn={_lat_tts_spawn:.2f}s cache_guardar={_lat_cache_guardar:.2f}s log={_lat_log:.2f}s) "
        f"| FANTASMA={_fantasma:.2f}s",
        flush=True,
    )
    return resp_miss

# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

def _autorizar_identidad(authorization: Optional[str]) -> auth.Usuario:
    """
    Solo verifica QUIEN es el usuario (JWT valido + existe en DB).
    NO checa el limite de queries — eso se hace despues de saber
    si es cache hit (los hits son gratis aunque el limite este agotado).
    """
    token = ""
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()

    user_id, err = auth.verificar_token(token)
    if err or not user_id:
        raise HTTPException(status_code=401, detail=err or "Token invalido.")

    usuario = auth.obtener_usuario(user_id)
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")

    return usuario


def _moderar_query(query: str) -> None:
    """
    Llama a la API de moderacion de OpenAI (GRATUITA, no consume creditos).
    Si el texto viola politicas REALMENTE peligrosas, lanza 400 antes de gastar
    tokens de Anthropic.
    Falla silenciosa: si OpenAI no responde o la key no esta configurada, deja pasar.

    OJO (dominio vial-legal): describir accidentes de transito —atropellar a un
    ciclista, chocar, lesiones, homicidio culposo— dispara la categoria 'violence'
    de OpenAI como FALSO POSITIVO. Esas categorias son inherentes al dominio y NO
    deben bloquear. Solo bloqueamos categorias genuinamente fuera de dominio y
    peligrosas. 'violence', 'violence_graphic', 'harassment' e 'illicit' (a secas)
    se EXCLUYEN a proposito.
    """
    if not _OPENAI_KEY:
        return
    # Lista blanca de BLOQUEO: solo estas categorias ameritan rechazar la consulta.
    # Nombres con guion bajo = claves que devuelve vars(categories) del SDK de OpenAI.
    _CATS_BLOQUEO = {
        "sexual", "sexual_minors",
        "self_harm", "self_harm_intent", "self_harm_instructions",
        "hate", "hate_threatening",
        "harassment_threatening",
        "illicit_violent",
    }
    try:
        import openai as _oai
        client = _oai.OpenAI(api_key=_OPENAI_KEY)
        result = client.moderations.create(input=query, model="omni-moderation-latest")
        if result.results and result.results[0].flagged:
            cats = result.results[0].categories
            flagged = {k for k, v in vars(cats).items() if v}
            peligrosas = flagged & _CATS_BLOQUEO
            if peligrosas:
                raise HTTPException(
                    status_code=400,
                    detail="Consulta bloqueada por moderacion de contenido."
                )
    except HTTPException:
        raise
    except Exception:
        pass  # falla silenciosa: no bloquear la app si OpenAI no responde


def _verificar_cuota(usuario: auth.Usuario) -> None:
    """
    Lanza 402 si el usuario no tiene queries disponibles.
    Solo se llama cuando sabemos que NO es un cache hit.
    """
    if not usuario.tiene_queries:
        if usuario.plan_vencido:
            raise HTTPException(
                status_code=402,
                detail=(
                    f"Tu plan {usuario.plan} ha expirado. "
                    f"Renueva tu plan para continuar."
                )
            )
        raise HTTPException(
            status_code=402,
            detail=(
                f"Limite de queries alcanzado "
                f"({usuario.queries_limite} en plan {usuario.plan}). "
                f"Actualiza tu plan para continuar."
            )
        )


@app.get("/usuario/estado", tags=["usuario"])
def usuario_estado(
    authorization: Optional[str] = Header(default=None),
):
    """Devuelve el estado de cuota del usuario autenticado."""
    usuario = _autorizar_identidad(authorization)
    return {
        "plan":              usuario.plan,
        "queries_usadas":    usuario.queries_usadas,
        "queries_limite":    usuario.queries_limite,
        "queries_restantes": usuario.queries_restantes,
        "plan_vencido":      usuario.plan_vencido,
        "plan_expira":       usuario.plan_expira.isoformat() if usuario.plan_expira else None,
    }


@app.get("/salud", tags=["infra"])
def salud():
    """Healthcheck. Retorna 200 si el servidor esta vivo."""
    return {
        "estado":      "ok",
        "modelo":      _LLM_MODELO,
        "estrategia":  _ESTRATEGIA,
        "auth_bypass": auth.MODO_BYPASS,
        "cache_ram":   search_mod.cache_stats(),
        "cache_disco": cache_db.stats(),
    }


# ---------------------------------------------------------------------------
# Ciudades disponibles (endpoint dinamico — el frontend NO tiene lista estatica)
# ---------------------------------------------------------------------------
_LABELS: dict[str, str] = {
    "CDMX":               "🏙️ Ciudad de México (CDMX)",
    "CARRETERAS-FEDERAL": "🛣️ Carreteras y Puentes Federales",
    "CONSTITUCION":       "📜 Constitución Política (CPEUM)",
    "CUERNAVACA":         "🌺 Cuernavaca (Morelos)",
    "GUADALAJARA":        "🏛️ Guadalajara (Jalisco)",
    "MONTERREY":          "⛰️ Monterrey (Nuevo León)",
    "ZAPOPAN":            "🏘️ Zapopan (Jalisco)",
    # Escudo Legal — beta admin
    "CONSUMIDOR":         "⚖️ Consumidor / Código Civil (LFPC + CCF)",
    "LABORAL":            "👷 Laboral (LFT + LSS + LIFNVT)",
    "FISCAL-SAT":         "🧾 Fiscal / SAT (CFF + IVA + IEPS + RMF)",
    "COMEX":              "🚢 Comercio Exterior (Ley Aduanera + RGCE + T-MEC)",
    "CORPORATIVO":        "🏢 Corporativo / Mercantil (Código de Comercio + LGSM)",
}

# MVP (handoff _25): con MVP_RAMAS_ABIERTAS=on cualquier usuario AUTENTICADO ve las
# 5 ramas SOLO_ADMIN (gate = autenticado vs anonimo). Default vacio = vial byte-identico
# (solo el admin las ve). El env solo vive en el servicio Railway del MVP.
_MVP_RAMAS_ABIERTAS = os.environ.get("MVP_RAMAS_ABIERTAS", "").strip().lower() in ("1", "on", "true", "si", "sí")

def _label_ciudad(clave: str) -> str:
    """Devuelve label legible; si la ciudad es nueva y no tiene entry, fabrica uno."""
    if clave in _LABELS:
        return _LABELS[clave]
    # Fallback para ciudades que se agreguen en el futuro sin tocar el codigo
    return f"📍 {clave.replace('-', ' ').title()}"


@app.get("/ciudades", tags=["infra"])
def ciudades(authorization: Optional[str] = Header(default=None)):
    """Lista de ciudades con corpus en disco.

    Respuesta: [{"value": "CDMX", "label": "🏙️ Ciudad de México (CDMX)"}, ...]
    El frontend usa este endpoint para poblar el selector dinamicamente;
    al agregar una ciudad nueva (soltando archivos en 07-index/<CIUDAD>/)
    aparece en el selector sin ningun cambio de codigo ni rebuild del frontend.

    Si el token indica es_b2b=True, incluye colecciones gateadas (CARRETERAS-FEDERAL-B2B).
    Sin token (o usuario sin es_b2b) devuelve solo las colecciones publicas.
    """
    from router.ciudades import ciudades_disponibles
    # Resolver entitlement B2B y admin sin lanzar excepcion (anonimo = sin acceso extra)
    es_b2b   = False
    es_admin = False
    _uid = None
    _ADMIN_EMAILS = {"leonardo@convrsations.ai"}
    if authorization:
        try:
            # 1. Obtener email directamente de auth.get_user (mas fiable que pasar
            #    por _autorizar_identidad que puede fallar por cuota u otros motivos).
            token = authorization[7:].strip() if authorization.lower().startswith("bearer ") else authorization
            _sb = auth._cliente()
            _resp = _sb.auth.get_user(token) if _sb else None
            _email_auth = ""
            _uid = None
            if _resp and _resp.user:
                _uid   = _resp.user.id
                _email_auth = (getattr(_resp.user, "email", "") or "").strip().lower()

            # 2. Intentar tambien via public.usuarios para es_b2b y como fallback de email
            if _uid:
                try:
                    _u = auth.obtener_usuario(_uid)
                    if _u:
                        es_b2b  = bool(_u.es_b2b)
                        if not _email_auth:
                            _email_auth = _u.email.strip().lower()
                except Exception:
                    pass

            es_admin = _email_auth in _ADMIN_EMAILS or (_MVP_RAMAS_ABIERTAS and _uid is not None)
            print(f"[ciudades] uid={_uid} email={_email_auth!r} es_b2b={es_b2b} es_admin={es_admin} mvp_abiertas={_MVP_RAMAS_ABIERTAS}")
        except Exception as _exc:
            print(f"[ciudades] error resolviendo entitlement: {type(_exc).__name__}: {_exc}")
    claves = ciudades_disponibles(es_b2b=es_b2b, es_admin=es_admin)
    return [{"value": c, "label": _label_ciudad(c)} for c in claves]


# ---------------------------------------------------------------------------
# MVP (handoff _25) — Buscador de tesis jurisprudenciales por rama
# ---------------------------------------------------------------------------
_RAMAS_CON_JURIS = {"CONSUMIDOR", "LABORAL", "FISCAL-SAT", "COMEX", "CORPORATIVO"}

@app.get("/tesis", tags=["mvp"])
def tesis(rama: str, q: str, authorization: Optional[str] = Header(default=None)):
    """Buscador de tesis de jurisprudencia para una rama del Escudo Legal.

    GET /tesis?rama=LABORAL&q=aguinaldo
    Requiere token valido (auth.verificar_token — get_user local, $0, NO toca cuota).
    Busqueda 100% local (embeddings + BM25 en indices <RAMA>-JURISPRUDENCIA) = $0.
    Devuelve lista de tarjetas: {clave, organo, epoca, sala, registro,
    fecha_publicacion, rubro, texto}.
    """
    # 1. Auth (sin token = 401; token invalido/expirado = 401)
    token = authorization[7:].strip() if authorization and authorization.lower().startswith("bearer ") else (authorization or "")
    uid, err = auth.verificar_token(token)
    if err or not uid:
        raise HTTPException(status_code=401, detail="Inicia sesion para buscar tesis.")

    # 2. Validar rama
    rama_n = (rama or "").strip().upper()
    if rama_n not in _RAMAS_CON_JURIS:
        raise HTTPException(status_code=404, detail=f"Rama sin jurisprudencia: {rama_n or '(vacía)'}")

    q_txt = (q or "").strip()
    if len(q_txt) < 2:
        raise HTTPException(status_code=422, detail="Escribe al menos 2 caracteres para buscar.")

    # 3. Buscar ($0: embeddings locales + BM25, sin LLM)
    try:
        hits = search_mod._recuperar_tesis_juris(rama_n, q_txt, k=10)
    except Exception as _exc:
        print(f"[tesis] error en _recuperar_tesis_juris({rama_n}): {type(_exc).__name__}: {_exc}")
        hits = []

    tarjetas = []
    for h in hits:
        reg = h.get("chunk") or {}
        texto = reg.get("texto", "") or ""
        # El chunk atomico de tesis empieza con "RUBRO: ..." hasta la primera linea en blanco
        rubro = texto.split("\n\n")[0]
        if rubro.upper().startswith("RUBRO:"):
            rubro = rubro[len("RUBRO:"):].strip()
        tarjetas.append({
            "clave":             reg.get("clave", "") or reg.get("documento", ""),
            "organo":            reg.get("organo", ""),
            "epoca":             reg.get("epoca", ""),
            "sala":              reg.get("sala", ""),
            "registro":          reg.get("registro", ""),
            "fecha_publicacion": reg.get("fechaPublicacion", ""),
            "rubro":             rubro,
            "texto":             texto,
            "score":             round(float(h.get("score", 0.0)), 4),
        })
    print(f"[tesis] rama={rama_n} q={q_txt!r} hits={len(tarjetas)}")
    return {"rama": rama_n, "query": q_txt, "tesis": tarjetas}


# ---------------------------------------------------------------------------
# MVP — Bibliografía por rama (qué contiene cada cerebro FAISS y cuándo se
# actualizó). $0: lee metadata.json del índice en disco, sin LLM ni embeddings.
# ---------------------------------------------------------------------------
_CADENCIA_ACTUALIZACION = (
    "Se actualiza manualmente con cada reforma publicada en el Diario Oficial "
    "de la Federación (DOF)."
)
_cache_biblio: dict = {}  # {str(path): (mtime, resumen)} — invalida por mtime


def _resumen_bibliografia(meta_path: Path) -> dict:
    """Resume un metadata.json de índice: documentos, fragmentos, fechas.

    Cacheado por (ruta, mtime): parsear 37MB (COMEX) cuesta ~1-2s la primera
    vez; después es memoria. La caché se invalida sola al reindexar (cambia
    el mtime del archivo).
    """
    import datetime as _dt
    mtime = meta_path.stat().st_mtime
    clave = str(meta_path)
    hit = _cache_biblio.get(clave)
    if hit and hit[0] == mtime:
        return hit[1]

    with open(meta_path, "r", encoding="utf-8") as f:
        regs = json.load(f)

    docs: dict = {}
    for r in regs:
        nombre = str(r.get("documento", "") or "(sin nombre)")
        d = docs.setdefault(nombre, {
            "nombre": nombre,
            "tipo": str(r.get("tipo_documento", "") or ""),
            "fragmentos": 0,
            "actualizado": "",
        })
        d["fragmentos"] += 1
        fc = str(r.get("fecha_creacion", "") or "")[:10]
        if fc and fc > d["actualizado"]:
            d["actualizado"] = fc

    lista = sorted(docs.values(), key=lambda d: (-d["fragmentos"], d["nombre"]))
    # Nombres legales para abogados + agregación de grupos masivos (T-MEC,
    # Notas TIGIE, Anexos RGCE, Carta Porte, OIT). $0, sin LLM.
    from bibliografia_nombres import renombrar
    lista = renombrar(lista)
    resumen = {
        "total_documentos": len(lista),
        "total_fragmentos": len(regs),
        "documentos": lista,
        "ultima_indexacion": _dt.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d"),
    }
    _cache_biblio[clave] = (mtime, resumen)
    return resumen


@app.get("/bibliografia", tags=["mvp"])
def bibliografia(rama: str, authorization: str = Header(default=None)):
    """Bibliografía indexada de una rama/ciudad (qué contiene y cuándo se actualizó).

    GET /bibliografia?rama=LABORAL
    Requiere token valido. $0: lectura directa de 07-index/<RAMA>/metadata.json
    (sin FAISS, sin embeddings, sin LLM). Respuesta:
      {rama, label, total_documentos, total_fragmentos, ultima_indexacion,
       cadencia, tesis_indexadas, documentos: [{nombre, tipo, fragmentos, actualizado}]}
    """
    from router.ciudades import ciudades_disponibles, paths_ciudad, normalizar

    # 1. Auth (mismo patrón que /tesis: $0, NO toca cuota)
    token = authorization[7:].strip() if authorization and authorization.lower().startswith("bearer ") else (authorization or "")
    uid, err = auth.verificar_token(token)
    if err or not uid:
        raise HTTPException(status_code=401, detail="Inicia sesion para ver la bibliografia.")

    # 2. Validar rama contra las disponibles PARA ESTE usuario (respeta gating B2B/admin)
    rama_n = normalizar(rama)
    es_b2b = False
    es_admin = False
    _ADMIN_EMAILS = {"leonardo@convrsations.ai"}
    try:
        _sb = auth._cliente()
        _resp = _sb.auth.get_user(token) if _sb else None
        _email_auth = ""
        if _resp and _resp.user:
            _email_auth = (getattr(_resp.user, "email", "") or "").strip().lower()
        try:
            _u = auth.obtener_usuario(uid)
            if _u:
                es_b2b = bool(_u.es_b2b)
                if not _email_auth:
                    _email_auth = (_u.email or "").strip().lower()
        except Exception:
            pass
        es_admin = _email_auth in _ADMIN_EMAILS or (_MVP_RAMAS_ABIERTAS and uid is not None)
    except Exception as _exc:
        print(f"[bibliografia] error resolviendo entitlement: {type(_exc).__name__}: {_exc}")

    disponibles = set(ciudades_disponibles(es_b2b=es_b2b, es_admin=es_admin))
    if rama_n not in disponibles:
        raise HTTPException(status_code=404, detail=f"Rama no disponible: {rama_n or '(vacía)'}")

    # 3. Resumen del índice ($0, cacheado por mtime)
    meta = Path(str(paths_ciudad(rama_n)["metadata"]))
    if not meta.exists():
        raise HTTPException(status_code=404, detail=f"La rama {rama_n} aún no tiene corpus indexado.")
    try:
        resumen = _resumen_bibliografia(meta)
    except Exception as _exc:
        print(f"[bibliografia] error leyendo {meta}: {type(_exc).__name__}: {_exc}")
        raise HTTPException(status_code=500, detail="No se pudo leer la bibliografia de la rama.")

    # 4. Tesis de jurisprudencia (si la rama tiene índice -JURISPRUDENCIA)
    tesis_indexadas = None
    meta_juris = meta.parent.parent / f"{rama_n}-JURISPRUDENCIA" / "metadata.json"
    if meta_juris.exists():
        try:
            resumen_j = _resumen_bibliografia(meta_juris)
            tesis_indexadas = resumen_j["total_fragmentos"]
        except Exception:
            tesis_indexadas = None

    respuesta = {
        "rama": rama_n,
        "label": _label_ciudad(rama_n),
        "total_documentos": resumen["total_documentos"],
        "total_fragmentos": resumen["total_fragmentos"],
        "ultima_indexacion": resumen["ultima_indexacion"],
        "cadencia": _CADENCIA_ACTUALIZACION,
        "tesis_indexadas": tesis_indexadas,
        "documentos": resumen["documentos"],
    }
    print(f"[bibliografia] rama={rama_n} docs={respuesta['total_documentos']} frags={respuesta['total_fragmentos']} tesis={tesis_indexadas}")
    return respuesta


# ---------------------------------------------------------------------------
# MVP — DOF diario (publicaciones COMEX-competentes extraídas por el pipeline
# ~/code/dof-pipeline, datos copiados a data/dof/ del repo para el deploy).
# $0: lectura directa de JSON/MD en disco, sin FAISS ni LLM.
# ---------------------------------------------------------------------------
_DOF_DIR = Path(__file__).resolve().parent / "data" / "dof"
_cache_dof: dict = {}  # {clave: (firma, datos)} — invalida por firma de archivos


def _parse_frontmatter_dof(texto_md: str):
    """Separa front-matter YAML simple (--- ... ---) del cuerpo de un .md del DOF."""
    meta = {}
    cuerpo = texto_md
    if texto_md.lstrip().startswith("---"):
        partes = texto_md.split("---", 2)
        if len(partes) >= 3:
            bloque, cuerpo = partes[1], partes[2]
            for line in bloque.splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip().strip('"')
    return meta, cuerpo.strip()


def _cargar_publicaciones_dof() -> list:
    """Escanea data/dof/clasificado/*.json y une con texto íntegro en
    data/dof/texto/<fecha>/<codigo>.md. Cacheado por firma (n+mtime)."""
    clasif_dir = _DOF_DIR / "clasificado"
    if not clasif_dir.is_dir():
        return []
    archivos = sorted(clasif_dir.glob("*.json"))
    firma = tuple((str(p), p.stat().st_mtime) for p in archivos)
    hit = _cache_dof.get("pubs")
    if hit and hit[0] == firma:
        return hit[1]

    pubs = []
    for jpath in reversed(archivos):  # más reciente primero
        try:
            data = json.loads(jpath.read_text(encoding="utf-8"))
        except Exception:
            continue
        fecha = data.get("fecha", jpath.stem)
        # MULTI-RAMA (2026-09-18): formato v2 trae notas[] (todas las ramas + dudosas
        # etiquetadas). Legacy v1 solo traía comex[].
        notas_json = data.get("notas")
        if notas_json is None:
            notas_json = data.get("comex", [])
        for nota in notas_json:
            codigo = nota.get("codigo", "")
            md_path = _DOF_DIR / "texto" / fecha / f"{codigo}.md"
            cuerpo, caracteres, tiene_texto = "", 0, False
            if md_path.exists():
                fm, cuerpo = _parse_frontmatter_dof(md_path.read_text(encoding="utf-8"))
                try:
                    caracteres = int(fm.get("caracteres", len(cuerpo) or 0) or 0)
                except (TypeError, ValueError):
                    caracteres = len(cuerpo)
                tiene_texto = True
            cl = nota.get("clasificacion", {}) or {}
            hk = cl.get("haiku", {}) or {}
            ramas = nota.get("ramas") or hk.get("ramas") or hk.get("materias") or ["COMEX"]
            dudosa = bool(cl.get("dudosa", False))
            pubs.append({
                "fecha": fecha,
                "codigo": codigo,
                "titulo": nota.get("titulo", ""),
                "dependencia": nota.get("dependencia", ""),
                "materias": ramas,
                "ramas": ramas,
                "dudosa": dudosa,
                "url": nota.get("url", f"https://www.dof.gob.mx/nota_detalle.php?codigo={codigo}"),
                "caracteres": caracteres,
                "tiene_texto": tiene_texto,
                "cuerpo": cuerpo,
            })
    _cache_dof["pubs"] = (firma, pubs)
    return pubs


@app.get("/dof", tags=["mvp"])
def dof(q: str = "", fecha: str = "", rama: str = "", limit: int = 30, incluir_texto: bool = False,
        authorization: str = Header(default=None)):
    """Publicaciones del DOF por rama del derecho (pipeline diario multi-rama).

    GET /dof                       -> últimas 30 notas, todas las ramas (sin cuerpo)
    GET /dof?q=antidumping         -> búsqueda full-text en título+cuerpo
    GET /dof?fecha=2026-09-17      -> notas de ese día
    GET /dof?rama=COMEX            -> solo notas de esa rama (COMEX/LABORAL/FISCAL-SAT/CONSUMIDOR/CORPORATIVO)
    GET /dof?codigo=5798900        (usar q=<codigo> o fecha) con incluir_texto=true -> texto íntegro
    Las notas con dudosa=true van etiquetadas "⚠️ Por confirmar" (podrían pertenecer a otra rama).
    $0: no toca cuota, no usa LLM. Requiere sesión (mismo patrón que /tesis).
    """
    token = authorization[7:].strip() if authorization and authorization.lower().startswith("bearer ") else (authorization or "")
    uid, err = auth.verificar_token(token)
    if err or not uid:
        raise HTTPException(status_code=401, detail="Inicia sesion para ver el DOF.")

    pubs = _cargar_publicaciones_dof()
    if fecha:
        pubs = [p for p in pubs if p["fecha"] == fecha]
    if rama:
        rama_up = rama.strip().upper()
        pubs = [p for p in pubs if rama_up in [str(r).upper() for r in (p.get("ramas") or [])]]
    if q:
        import unicodedata
        def _norm(s: str) -> str:
            s = unicodedata.normalize("NFKD", s or "")
            s = "".join(c for c in s if not unicodedata.combining(c))
            return s.lower()
        qn = _norm(q)
        terminos = [t for t in qn.split() if t]
        pubs = [p for p in pubs
                if all(t in _norm(p["titulo"]) + " " + _norm(p["cuerpo"]) for t in terminos)]

    total = len(pubs)
    limit = max(1, min(int(limit or 30), 100))
    recorte = pubs[:limit]
    tarjetas = []
    for p in recorte:
        item = {k: v for k, v in p.items() if k != "cuerpo"}
        if incluir_texto:
            item["cuerpo"] = p["cuerpo"]
        else:
            # extracto para la card (primeros 300 chars del cuerpo)
            item["extracto"] = (p["cuerpo"] or "")[:300]
        tarjetas.append(item)
    print(f"[dof] q={q!r} fecha={fecha!r} total={total} devueltos={len(tarjetas)}")
    return {"total": total, "notas": tarjetas}


@app.get("/metricas", tags=["infra"])
def metricas(dia: Optional[str] = None):
    """AUDITOR DE LATENCIA (HANDOFF #17 §2.3): resumen del documento auditable del
    dia ($0, solo lee el JSONL local). Incluye total, via, cache_hit, bloqueadas,
    desglose por reglamento y los percentiles de latencia (p50/p95/max, global y
    separados hit vs miss). Param opcional ?dia=AAAA-MM-DD (default: hoy)."""
    return logger_consultas.resumen(dia)


@app.get("/admin/logs", tags=["infra"])
def admin_logs(
    limit:    int = 50,
    offset:   int = 0,
    ciudad:   Optional[str] = None,
    veredicto: Optional[str] = None,
):
    """
    Lee las ultimas consultas desde Supabase (persistente entre redeployments).
    Devuelve query + respuesta + articulos + costo + latencia de cada consulta.
    Params opcionales: ?ciudad=CDMX  ?veredicto=incorrecta  ?limit=50  ?offset=0
    Requiere SUPABASE_URL y SUPABASE_SERVICE_KEY configurados en Railway.
    """
    import urllib.request as _ur
    import urllib.parse as _up

    url = os.environ.get("SUPABASE_URL", "")
    key = os.environ.get("SUPABASE_SERVICE_KEY", "")
    if not url or not key:
        raise HTTPException(status_code=503, detail="Supabase no configurado en este entorno.")

    params = {
        "select": "id,ts,ciudad,reglamento,via,query,respuesta,fuentes_citadas,articulos_recuperados,cache_hit,guardrail,bloqueado,iteraciones,costo_usd,latencia_seg,latencia_recuperacion,latencia_generacion,modelo,veredicto,veredicto_nota",
        "order":  "ts.desc",
        "limit":  str(limit),
        "offset": str(offset),
    }
    if ciudad:
        params["ciudad"] = f"eq.{ciudad}"
    if veredicto:
        if veredicto == "null":
            params["veredicto"] = "is.null"
        else:
            params["veredicto"] = f"eq.{veredicto}"

    endpoint = f"{url.rstrip('/')}/rest/v1/consultas_log?{_up.urlencode(params)}"
    req = _ur.Request(
        endpoint,
        headers={
            "apikey":        key,
            "Authorization": f"Bearer {key}",
            "Accept":        "application/json",
        },
        method="GET",
    )
    try:
        with _ur.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return {"total_devueltos": len(data), "offset": offset, "registros": data}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Error leyendo Supabase: {e}")


@app.delete("/admin/cache", tags=["infra"])
def admin_cache_borrar(
    query:  str,
    ciudad: str,
):
    """
    Borra una entrada del cache semantico (RAM + SQLite) por query exacta + ciudad.
    Util para eliminar respuestas incorrectas antes de que pasen por revision.
    Params: ?query=<texto exacto>  ?ciudad=CARRETERAS-FEDERAL-B2B
    """
    from cache_db import _normalizar, _entry_id, _norm_ciudad, _conn, _DB_PATH
    ciudad_norm = _norm_ciudad(ciudad)
    query_norm  = _normalizar(query)
    entry_id    = _entry_id(query_norm, ciudad_norm)

    # 1 - Borrar de SQLite
    try:
        cur = _conn.execute("DELETE FROM cache_entries WHERE id=?", (entry_id,))
        _conn.commit()
        borradas_disco = cur.rowcount
    except Exception as e:
        borradas_disco = -1

    # 2 - Borrar de RAM (_CACHE_SEMANTICO)
    import search as _s
    import unicodedata, re
    antes = len(_s._CACHE_SEMANTICO)
    _s._CACHE_SEMANTICO = [
        e for e in _s._CACHE_SEMANTICO
        if not (
            _norm_ciudad(e.get("ciudad", "")) == ciudad_norm
            and _normalizar(e.get("query", "")) == query_norm
        )
    ]
    borradas_ram = antes - len(_s._CACHE_SEMANTICO)

    return {
        "entry_id":      entry_id,
        "ciudad":        ciudad_norm,
        "query_norm":    query_norm[:80],
        "borradas_disco": borradas_disco,
        "borradas_ram":   borradas_ram,
        "estado":        "ok" if (borradas_disco >= 0) else "error_disco",
    }


@app.post("/consulta", response_model=ConsultaResponse, tags=["rag"])
def consulta(
    req: ConsultaRequest,
    authorization: Optional[str] = Header(default=None),
):
    """
    Recibe query en texto, retorna respuesta legal + audio_url opcional.
    Header: Authorization: Bearer <supabase_jwt>

    Logica de cuota:
      cache hit  -> gratis, no descuenta (aunque el limite este agotado)
      cache miss -> verifica cuota, descuenta 1 si pasa
    """
    if not _ANTHROPIC_KEY:
        raise HTTPException(status_code=500, detail="ANTHROPIC_API_KEY no configurada en el servidor.")

    # 1 — Identificar usuario (JWT)
    usuario = _autorizar_identidad(authorization)

    # 1b — Moderacion de contenido (gratuita, ~100ms, escudo contra uso indebido)
    _moderar_query(req.query)

    # 2 — Intentar cache ANTES de verificar cuota
    respuesta_obj = _procesar_query(req.query, req.ciudad, via="texto", es_b2b=usuario.es_b2b,
                                    historial=req.historial)
    telemetria_cobertura.registrar(req.query, respuesta_obj, req.ciudad)

    # 3 — Solo si es MISS y NO fue vetado por guardrail: verificar cuota y descontar.
    #     B-1 (FASE B): el usuario solo paga por una respuesta legal valida. Si el
    #     guardrail intercepto/veto la respuesta (guardrail_interceptado=True) NO se
    #     verifica cuota NI se descuenta. Cache hit y 422 ya no cobran (correcto).
    #     Una correccion exitosa del cerebro SI cobra (guardrail=False => respuesta valida).
    if not respuesta_obj.cache_hit and not respuesta_obj.guardrail:
        _verificar_cuota(usuario)
        auth.descontar_query(usuario.id)

    return respuesta_obj


@app.post("/consulta/stream", tags=["rag"])
async def consulta_stream(
    req: ConsultaRequest,
    authorization: Optional[str] = Header(default=None),
):
    """
    Streaming SSE de la respuesta RAG.
    Primero corre todo el pipeline de recuperacion (retrieval, reranking, evaluacion),
    luego streama los tokens de Sonnet en tiempo real via Server-Sent Events.

    Eventos SSE emitidos:
      data: {"type": "meta",  "cache_hit": bool, "confianza": str, ...}
      data: {"type": "stage", "text": "📚 Buscando entre los artículos…"}
      data: {"type": "delta", "text": "trozo..."}
      data: {"type": "done",  "audio_url": str|null, "costo_usd": float}
      data: {"type": "error", "detail": "mensaje"}

    El frontend dibuja el texto a medida que llegan los deltas.
    """
    if not _ANTHROPIC_KEY:
        raise HTTPException(status_code=500, detail="ANTHROPIC_API_KEY no configurada.")

    usuario = _autorizar_identidad(authorization)
    _moderar_query(req.query)

    from router import ciudades as _ci
    ciudad = _ci.normalizar(req.ciudad)

    # Helper para serializar un evento SSE
    def _sse(data: dict) -> str:
        return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

    # _33: la reescritura (Haiku) es sincrona → correrla en un thread para no
    # bloquear el event loop del SSE. Envoltorio async con fallback seguro:
    # si reescribir falla o no hay key, retorna la query original.
    async def _reescribir_async(query, ctx_prev, api_key, neutro):
        _loop = asyncio.get_event_loop()
        return await _loop.run_in_executor(
            None,
            lambda: search_mod.reescribir_query_con_contexto(
                query, ctx_prev, api_key, neutro=neutro)
        )

    async def _generar():
        # AUDITOR DE LATENCIA (HANDOFF #17 §2.3): cronometro total del stream.
        _t0 = time.perf_counter()
        # Flujo visible inicial (NO gasta tokens): primer mensaje del "escribiendo".
        yield _sse({"type": "stage", "text": "🔍 Analizando tu consulta…"})

        # -----------------------------------------------------------------
        # MEMORIA CONVERSACIONAL (HANDOFF_MVP_2026-09-29_33 §3.1c, OPCIÓN A):
        # el historial viaja en el request. Clasificador DETERMINISTA ($0):
        # si la query es follow-up → reescribir con Haiku (~$0.0005) en query
        # autónoma, SALTAR el cache (igual que app.py:1230 del carril vial) y
        # anotar continuidad en la generación. Si falla → query original
        # (fallback seguro, nunca error). No-follow-ups: camino byte-idéntico.
        # -----------------------------------------------------------------
        _hist = followup_mod.sanear_historial(req.historial)
        _es_fu = followup_mod._es_followup(req.query, _hist)
        _ctx_prev = followup_mod._contexto_turno_anterior(_hist) if _es_fu else ""
        _es_escudo_fu = str(ciudad).strip().upper() in search_mod.CORPUS_ESCUDO_LEGAL
        query_efectiva = req.query
        if _es_fu:
            yield _sse({"type": "stage", "text": "🔗 Relacionando con tu consulta anterior…"})
            query_efectiva = await _reescribir_async(
                req.query, _ctx_prev, _ANTHROPIC_KEY, _es_escudo_fu)

        # 1 — Cache hit: streamear directamente el texto guardado.
        #     SALTO: consultas de autoridad de oficial (Acuerdo 30/2026) no cachean.
        #     SALTO (_33): los follow-ups NUNCA usan cache (la query genérica del
        #     usuario contaminaría el cache semántico entre casos).
        try:
            from router import autoridad_multa as _am_c
            _saltar_cache = _am_c.saltar_cache(ciudad, req.query)
        except Exception:
            _saltar_cache = False
        hit = search_mod.cache_buscar(query_efectiva, ciudad) if (_CACHE_MODO in ("on", "seed") and not _saltar_cache and not _es_fu) else None
        if hit:
            entrada  = hit["entrada"]
            mp3_path = entrada.get("mp3_path")
            if not mp3_path and _OPENAI_KEY:
                mp3_path = tts_client.ruta_mp3_esperada(entrada["respuesta"])
                if mp3_path:
                    threading.Thread(
                        target=generar_audio, args=(entrada["respuesta"], _OPENAI_KEY), daemon=True
                    ).start()
            respuesta_cache = entrada["respuesta"]
            yield _sse({"type": "stage", "text": "  ↳ Encontré una respuesta lista para tu caso"})
            yield _sse({"type": "meta", "cache_hit": True, "cache_sim": round(hit["similitud"], 4),
                        "confianza": _confianza(entrada.get("meta", {}))})
            # Streamear el texto del cache en trozos para que el frontend lo vea aparecer
            chunk_size = 40
            for i in range(0, len(respuesta_cache), chunk_size):
                yield _sse({"type": "delta", "text": respuesta_cache[i:i+chunk_size]})
            yield _sse({"type": "done", "audio_url": _audio_url(mp3_path), "costo_usd": 0.0})
            logger_consultas.registrar(
                req.query, ciudad, "texto_stream", respuesta_obj=None, chunks=[],
                meta_loop=entrada.get("meta", {}), uso=entrada.get("uso", {}), cache_hit=True,
                latencia_seg=time.perf_counter() - _t0,
            )
            return

        # 2 — Miss: verificar cuota ANTES de gastar tokens
        try:
            _verificar_cuota(usuario)
        except HTTPException as e:
            yield _sse({"type": "error", "detail": e.detail, "status": e.status_code})
            return

        # 3 — Recuperacion (retrieval + reranking + evaluacion agéntica — sin LLM generador)
        yield _sse({"type": "meta", "cache_hit": False, "confianza": None})
        # Flujo visible para el usuario (mismo lenguaje humano que el panel interno).
        # Son eventos puramente informativos: el frontend los muestra en la burbuja
        # de "escribiendo" en lugar de los 3 puntos estaticos. NO gastan tokens.
        yield _sse({"type": "stage", "text": "📚 Buscando en el reglamento…"})
        _t_recup0 = time.perf_counter()
        # run_in_executor: _recuperar es sincrona y bloquea el event loop.
        # Correrla en un thread libera el loop para que uvicorn pueda enviar
        # los eventos SSE al browser mientras la busqueda ocurre en paralelo.
        loop = asyncio.get_event_loop()
        resultados, meta_loop = await loop.run_in_executor(
            None,
            lambda: _recuperar(query_efectiva, ciudad, es_b2b=usuario.es_b2b)
        )
        _lat_recup = time.perf_counter() - _t_recup0
        # _33: anotar la memoria conversacional en el meta (auditoría; el log
        # sigue registrando req.query ORIGINAL abajo).
        if isinstance(meta_loop, dict):
            meta_loop["followup"] = _es_fu
            if query_efectiva != req.query:
                meta_loop["query_reescrita"] = query_efectiva

        if meta_loop.get("bloqueado"):
            # Registrar la consulta bloqueada en el auditor (antes NO se registraba
            # en el stream: el auditor quedaba ciego a los bloqueos por esta ruta).
            logger_consultas.registrar(
                req.query, ciudad, "texto_stream", respuesta_obj=None, chunks=resultados,
                meta_loop=meta_loop, uso={}, bloqueado=True,
                latencia_seg=time.perf_counter() - _t0,
                latencia_recuperacion=_lat_recup,
            )
            yield _sse({"type": "error", "detail": "Sin evidencia suficiente en el reglamento.", "status": 422})
            return

        # Flujo visible: resultado de la recuperacion + transicion a la redaccion.
        _iter = (meta_loop or {}).get("iteraciones", (meta_loop or {}).get("intento", 1))
        if _iter and _iter > 1:
            yield _sse({"type": "stage", "text": "🔁 Afinando la búsqueda…"})
        else:
            yield _sse({"type": "stage", "text": "⚖️ Preparando tu respuesta legal…"})
        yield _sse({"type": "stage", "text": "✍️ Redactando tu defensa…"})

        # BYPASS $0: si un fast-path determinista (autoridad_multa) ya redacto la
        # respuesta, se streamea el texto tal cual SIN llamar a Sonnet.
        if meta_loop.get("respuesta_directa"):
            respuesta = meta_loop["respuesta_directa"]
            _lat_gen = 0.0
            auth.descontar_query(usuario.id)
            mp3_path = None
            if _OPENAI_KEY and respuesta:
                mp3_path = tts_client.ruta_mp3_esperada(respuesta)
                threading.Thread(
                    target=generar_audio, args=(respuesta, _OPENAI_KEY), daemon=True
                ).start()
            chunk_size = 40
            for i in range(0, len(respuesta), chunk_size):
                yield _sse({"type": "delta", "text": respuesta[i:i+chunk_size]})
            uso = {"input_tokens": 0, "output_tokens": 0, "costo_usd": 0.0,
                   "guardrail_interceptado": False}
            # NO se cachea: cada oficial/placa es una consulta distinta; el cache
            # semantico podria cruzar respuestas entre oficiales con frase parecida.
            yield _sse({"type": "done", "audio_url": _audio_url(mp3_path), "costo_usd": 0.0,
                        "confianza": _confianza(meta_loop), "iteraciones": meta_loop.get("iteraciones", 1)})
            logger_consultas.registrar(
                req.query, ciudad, "texto_stream",
                respuesta_obj=ConsultaResponse(
                    respuesta=respuesta, audio_url=_audio_url(mp3_path),
                    cache_hit=False, confianza=_confianza(meta_loop),
                    guardrail=False, costo_usd=0.0,
                    iteraciones=meta_loop.get("iteraciones", 1)),
                chunks=resultados, meta_loop=meta_loop, uso=uso, cache_hit=False,
                latencia_seg=time.perf_counter() - _t0,
                latencia_recuperacion=_lat_recup,
                latencia_generacion=_lat_gen,
            )
            return

        # 4 — Streaming de Sonnet: preparar el mismo contexto que generar_respuesta()
        #    pero llamar a client.messages.create(..., stream=True) directamente.
        import anthropic as _ant
        from router import ciudades as _ci2
        _ciudad_gen = (meta_loop or {}).get("ciudad", ciudad)
        chunks_gen = search_mod._seleccionar_chunks_para_generador(resultados, _ciudad_gen)
        if not chunks_gen:
            chunks_gen = resultados[:search_mod.MAX_CHUNKS_LLM]

        # Reordenamiento anti-Lost in the Middle (mismo que generar_respuesta)
        TERMINOS_SANCION = ("multa", "sancion", "sancionara", "remision", "deposito",
                            "inmoviliz", "arrastre", "amonestacion", "penalidad")
        def _sc(item):
            try: return float(item.get("rerank_score", 0) or 0)
            except: return 0.0
        def _san(item):
            return any(t in item.get("chunk", {}).get("texto", "").lower() for t in TERMINOS_SANCION)
        c_alta = [c for c in chunks_gen if _sc(c) >= search_mod.MIN_RERANK_SCORE]
        c_san  = [c for c in chunks_gen if _san(c) and c not in c_alta]
        c_mid  = [c for c in chunks_gen if c not in c_alta and c not in c_san]
        chunks_ord = (c_alta + c_mid + c_san) or chunks_gen

        partes = []
        for i, item in enumerate(chunks_ord, 1):
            reg = item.get("chunk", {})
            rr  = item.get("rerank_score", "")
            sc_str = (f" | Relevancia={rr:.1f}/10" if rr != "" else "")
            partes.append(
                f"[Fragmento {i} | Ciudad: {reg.get('ciudad','')} | Doc: {reg.get('documento','')} "
                f"| Art: {reg.get('articulo','?')}, Frac: {reg.get('fraccion','-')}{sc_str}]\n"
                f"{search_mod._recortar_preservando_sancion(reg.get('texto',''), 1200)}"
            )
        contexto = "CONTEXTO DEL REGLAMENTO:\n\n" + "\n\n".join(partes)
        # _33 §3.1c: nota de continuidad para follow-ups (replica de
        # generar_respuesta search.py:4833-4838 — el grounding NO se afecta:
        # la cita verbatim sale SIEMPRE del CONTEXTO DEL REGLAMENTO).
        _nota_continuidad = ""
        if _ctx_prev and _ctx_prev.strip():
            _nota_continuidad = (
                "\n\nNOTA DE CONTINUIDAD (turno anterior de esta conversacion, solo para "
                "coherencia de redaccion; la cita textual debe venir SIEMPRE del "
                "CONTEXTO DEL REGLAMENTO de arriba, no de esta nota):\n"
                + _ctx_prev.strip()[:1200] + "\n"
            )
        user_message = (
            contexto + _nota_continuidad + "\n\nCONSULTA: " + query_efectiva +
            "\n\nResponde en el formato EXACTO indicado en el sistema:\n"
            "Línea 1 — veredicto\nLíneas 2-4 — detalle (solo lo imprescindible)\n"
            "Última línea — FUENTE: Art. X[, Fracc. X]\n"
            "STOP. Una sola respuesta. No repitas."
        )

        # HANDOFF _31 §3.3 (RAÍZ 4): el stream hardcodeaba SYSTEM_PROMPT vial para
        # TODAS las ramas. Replicar la selección de generar_respuesta (search.py
        # _system_activo = SYSTEM_PROMPT_ESCUDO if _es_escudo) + cláusula de tesis.
        _es_escudo_stream = str(_ciudad_gen).strip().upper() in search_mod.CORPUS_ESCUDO_LEGAL
        _system_stream = search_mod.SYSTEM_PROMPT_ESCUDO if _es_escudo_stream else search_mod.SYSTEM_PROMPT
        _hay_tesis_stream = any(
            str(it.get("chunk", {}).get("tipo", "")).strip().lower() == "tesis"
            for it in chunks_ord
        )
        if _hay_tesis_stream:
            _system_stream += search_mod.PROMPT_TESIS_CRITERIO

        client_ant = _ant.Anthropic(api_key=_ANTHROPIC_KEY, max_retries=0)
        texto_completo = []
        inp_tokens = out_tokens = 0
        _t_gen0 = time.perf_counter()

        try:
            with client_ant.messages.stream(
                model=_LLM_MODELO or "claude-sonnet-4-6",
                temperature=0.0,
                max_tokens=search_mod.MAX_TOKENS_GENERADOR,
                system=_system_stream,
                messages=[{"role": "user", "content": user_message}],
                timeout=55.0,
            ) as stream:
                for delta_text in stream.text_stream:
                    texto_completo.append(delta_text)
                    yield _sse({"type": "delta", "text": delta_text})
                msg = stream.get_final_message()
                inp_tokens = msg.usage.input_tokens
                out_tokens = msg.usage.output_tokens
        except Exception as e:
            yield _sse({"type": "error", "detail": f"Error en generacion: {e}", "status": 500})
            return

        respuesta = "".join(texto_completo).strip()
        _lat_gen = time.perf_counter() - _t_gen0
        costo = (inp_tokens * 3 + out_tokens * 15) / 1_000_000

        # Descontar query
        auth.descontar_query(usuario.id)

        # TTS en background
        mp3_path = None
        guardrail = False
        if _OPENAI_KEY and respuesta:
            mp3_path = tts_client.ruta_mp3_esperada(respuesta)
            threading.Thread(
                target=generar_audio, args=(respuesta, _OPENAI_KEY), daemon=True
            ).start()

        # Guardar en cache
        uso = {"input_tokens": inp_tokens, "output_tokens": out_tokens, "costo_usd": costo,
               "guardrail_interceptado": False}
        # _33: los follow-ups NO se cachean (igual que app.py:1297 del carril vial):
        # la query original es genérica ("¿y si se niega…?") y contaminaría el
        # cache semántico entre casos distintos.
        if _CACHE_MODO == "on" and not _es_fu:
            # FIX-LATENCIA #2: guardar en cache en 2do plano (no bloquea el SSE done).
            threading.Thread(
                target=cache_db.guardar,
                args=(req.query, ciudad, resultados, meta_loop, respuesta, uso),
                kwargs={"mp3_path": mp3_path},
                daemon=True,
            ).start()

        yield _sse({"type": "done", "audio_url": _audio_url(mp3_path), "costo_usd": costo,
                    "confianza": _confianza(meta_loop), "iteraciones": meta_loop.get("iteraciones", 1)})

        telemetria_cobertura.registrar(
            req.query,
            ConsultaResponse(respuesta=respuesta, audio_url=_audio_url(mp3_path),
                             cache_hit=False, confianza=_confianza(meta_loop),
                             guardrail=False, costo_usd=costo,
                             iteraciones=meta_loop.get("iteraciones", 1)),
            ciudad,
        )

        # AUDITOR: registrar el MISS del stream en el documento auditable. Antes esta
        # ruta (la principal de texto en produccion) NO se registraba en miss: el
        # auditor solo veia cache hits. Ahora cada consulta real queda con su latencia.
        logger_consultas.registrar(
            req.query, ciudad, "texto_stream",
            respuesta_obj=ConsultaResponse(
                respuesta=respuesta, audio_url=_audio_url(mp3_path),
                cache_hit=False, confianza=_confianza(meta_loop),
                guardrail=False, costo_usd=costo,
                iteraciones=meta_loop.get("iteraciones", 1)),
            chunks=resultados, meta_loop=meta_loop, uso=uso, cache_hit=False,
            latencia_seg=time.perf_counter() - _t0,
            latencia_recuperacion=_lat_recup,
            latencia_generacion=_lat_gen,
        )

    return StreamingResponse(_generar(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/consulta/voz", response_model=ConsultaResponse, tags=["rag"])
async def consulta_voz(
    audio: UploadFile = File(..., description="Archivo de audio WAV/MP3/M4A del usuario"),
    ciudad: str = Form("cdmx", description="Identificador del reglamento (form field, NO query param)"),
    authorization: Optional[str] = Header(default=None),
):
    """
    Recibe audio (multipart/form-data), lo transcribe con Whisper local,
    y retorna respuesta legal + audio_url opcional.
    Header: Authorization: Bearer <supabase_jwt>
    """
    if not _ANTHROPIC_KEY:
        raise HTTPException(status_code=500, detail="ANTHROPIC_API_KEY no configurada en el servidor.")

    # 1 — Identificar usuario (JWT)
    usuario = _autorizar_identidad(authorization)

    # 2 — STT con Whisper local
    audio_bytes = await audio.read()

    # Limite de tamano: max 10 MB (configurable por env AUDIO_MAX_MB)
    _MAX_BYTES = int(os.environ.get("AUDIO_MAX_MB", "10")) * 1024 * 1024
    if len(audio_bytes) > _MAX_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Audio demasiado grande ({len(audio_bytes)//1024} KB). Maximo: {_MAX_BYTES//1024//1024} MB.",
        )

    # 2 — STT con OpenAI (whisper-1): sin modelo local, sin torch extra, sin OOM
    suffix = Path(audio.filename or "audio.wav").suffix or ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name
    try:
        import openai as _oai
        _stt_client = _oai.OpenAI(api_key=_OPENAI_KEY)
        with open(tmp_path, "rb") as _fh:
            _tr = _stt_client.audio.transcriptions.create(
                model="whisper-1", file=_fh, language="es",
            )
        query_texto = (_tr.text or "").strip()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en STT: {e}")
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    if not query_texto:
        raise HTTPException(status_code=400, detail="No se pudo transcribir el audio.")

    # 2b — Moderacion del texto transcrito (misma proteccion que /consulta)
    _moderar_query(query_texto)

    # 3 — Intentar cache ANTES de verificar cuota
    respuesta_obj = _procesar_query(query_texto, ciudad, via="voz", es_b2b=usuario.es_b2b)
    telemetria_cobertura.registrar(query_texto, respuesta_obj, ciudad)

    # 4 — Solo si es MISS y NO fue vetado por guardrail: verificar cuota y descontar.
    #     B-1 (FASE B): mismo criterio que /consulta. Si el guardrail veto la respuesta
    #     (guardrail_interceptado=True) NO se cobra. Correccion exitosa SI cobra.
    if not respuesta_obj.cache_hit and not respuesta_obj.guardrail:
        _verificar_cuota(usuario)
        auth.descontar_query(usuario.id)

    return respuesta_obj

# ---------------------------------------------------------------------------
# PAGOS â MercadoPago
# ---------------------------------------------------------------------------

_MP_ACCESS_TOKEN = os.environ.get("MP_ACCESS_TOKEN", "")
_MP_WEBHOOK_SECRET = os.environ.get("MP_WEBHOOK_SECRET", "")


# FASE D.3 — validacion de firma del webhook de MercadoPago.
# MP firma cada notificacion con HMAC-SHA256 sobre el "manifest":
#     id:<data.id>;request-id:<x-request-id>;ts:<ts>;
# y manda el header  x-signature: ts=<ts>,v1=<hash_hex>
# Se recalcula el HMAC con el secret (panel MP > la app > Webhooks > clave secreta)
# y se compara contra v1 en tiempo constante.
# NUCLEO PURO (sin Request) para poder testearlo $0 sin red.
def _firma_mp_valida(x_signature: str, x_request_id: str, data_id: str, secret: str) -> Optional[bool]:
    """Retorna:
       None  -> secret no configurado: NO se valida (fail-open controlado; el caller decide).
       True  -> firma valida.
       False -> firma invalida o ausente (el caller debe rechazar).
    """
    if not secret:
        return None  # sin secret en el entorno: no se exige firma todavia
    ts = ""
    v1 = ""
    for parte in (x_signature or "").split(","):
        parte = parte.strip()
        if parte.startswith("ts="):
            ts = parte[3:]
        elif parte.startswith("v1="):
            v1 = parte[3:]
    if not ts or not v1:
        return False
    did = data_id or ""
    # MP indica pasar el id a minusculas si es alfanumerico.
    if did and did.isalnum():
        did = did.lower()
    # MP permite omitir las partes opcionales ausentes (id / request-id).
    partes = []
    if did:
        partes.append(f"id:{did};")
    if x_request_id:
        partes.append(f"request-id:{x_request_id};")
    partes.append(f"ts:{ts};")
    manifest = "".join(partes)
    calculado = hmac.new(secret.encode(), manifest.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(calculado, v1)


def _verificar_firma_mp(request: Request, data_id: str) -> Optional[bool]:
    """Wrapper que extrae los datos del Request. data.id se toma de la query string
    (lo que MP usa para firmar) y, si falta, del data_id ya parseado del body."""
    did_query = request.query_params.get("data.id")
    return _firma_mp_valida(
        request.headers.get("x-signature", ""),
        request.headers.get("x-request-id", ""),
        did_query or data_id or "",
        _MP_WEBHOOK_SECRET,
    )

_CUPOS_TOTAL = 333  # primeros compradores de basico_3m y basico_6m

_PRECIOS = {
    "basico_1m": {"monto":  89.00, "consultas":   7, "duracion_meses": 1, "titulo": "Plan Basico - 7 consultas (valido 1 mes)",   "familia": "basico", "has_cupos": True},
    "basico_3m": {"monto": 169.00, "consultas":  25, "duracion_meses": 3, "titulo": "Plan Basico - 25 consultas (valido 3 meses)","familia": "basico", "has_cupos": True},
    "basico_6m": {"monto": 245.00, "consultas":  45, "duracion_meses": 6, "titulo": "Plan Basico - 45 consultas (valido 6 meses)","familia": "basico", "has_cupos": True},
    "pro_3m":    {"monto": 550.00, "consultas": 150, "duracion_meses": 3, "titulo": "Plan Pro - 150 consultas (valido 3 meses)",   "familia": "pro",    "has_cupos": False},
}


class PreferenciaRequest(BaseModel):
    plan: str = Field(..., description="basico_1m | basico_3m | basico_6m | pro_3m")


@app.get("/pagos/cupos/{plan_id}", tags=["pagos"])
def cupos_disponibles(plan_id: str):
    if plan_id not in _PRECIOS or not _PRECIOS[plan_id].get("has_cupos"):
        raise HTTPException(status_code=404, detail="Plan sin cupos o no existe.")
    try:
        sb = auth._cliente()
        resp = sb.table("plan_cupos").select("vendidos").eq("plan_id", plan_id).single().execute()
        vendidos = resp.data["vendidos"] if resp.data else 0
        return {"plan_id": plan_id, "total": _CUPOS_TOTAL, "restantes": max(0, _CUPOS_TOTAL - vendidos), "vendidos": vendidos}
    except Exception:
        return {"plan_id": plan_id, "total": _CUPOS_TOTAL, "restantes": _CUPOS_TOTAL, "vendidos": 0}


@app.post("/pagos/mercadopago/preferencia", tags=["pagos"])
def crear_preferencia(
    body: PreferenciaRequest,
    authorization: Optional[str] = Header(default=None),
):
    if not _MP_ACCESS_TOKEN:
        raise HTTPException(status_code=503, detail="Pasarela de pagos no configurada.")
    if body.plan not in _PRECIOS:
        raise HTTPException(status_code=400, detail=f"Plan invalido: {body.plan}")
    usuario = _autorizar_identidad(authorization)
    import mercadopago as _mp
    sdk = _mp.SDK(_MP_ACCESS_TOKEN)
    precio = _PRECIOS[body.plan]
    result = sdk.preference().create({
        "items": [{"title": precio["titulo"], "quantity": 1, "unit_price": precio["monto"], "currency_id": "MXN"}],
        "metadata": {"user_id": str(usuario.id), "plan_id": body.plan, "familia": precio["familia"], "consultas": precio["consultas"], "duracion_meses": precio["duracion_meses"]},
        "back_urls": {"success": os.environ.get("MP_BACK_SUCCESS", "https://www.abogadovial.app/?pago=ok"), "failure": os.environ.get("MP_BACK_FAILURE", "https://www.abogadovial.app/?pago=fail"), "pending": os.environ.get("MP_BACK_PENDING", "https://www.abogadovial.app/?pago=pending")},
        "auto_return": "approved",
        "notification_url": os.environ.get("MP_WEBHOOK_URL", "https://abogado-vial-production.up.railway.app/pagos/mercadopago/webhook"),
    })
    pref = result.get("response", {})
    if result.get("status", 0) not in (200, 201) or "id" not in pref:
        raise HTTPException(status_code=502, detail=f"Error MP: {pref.get('message', pref)}")
    return {"init_point": pref.get("init_point"), "preference_id": pref["id"]}


@app.get("/pagos/mercadopago/webhook", tags=["pagos"])
async def webhook_mercadopago_verify():
    """MP manda un GET para validar la URL — responder 200 es suficiente."""
    return {"ok": True}


@app.post("/pagos/mercadopago/webhook", tags=["pagos"])
async def webhook_mercadopago(request: Request):
    if not _MP_ACCESS_TOKEN:
        raise HTTPException(status_code=503, detail="Pasarela no configurada.")
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    tipo     = payload.get("type") or payload.get("action", "")
    data_id  = payload.get("data", {}).get("id") or payload.get("id")
    if tipo not in ("payment", "payment.updated"):
        return {"ok": True, "ignorado": tipo}
    if not data_id:
        return {"ok": True, "ignorado": "sin data.id"}
    # FASE D.3: validar firma HMAC de MP. Si MP_WEBHOOK_SECRET esta seteado y la
    # firma no cuadra (o falta), rechazar 401 ANTES de consultar el pago. Si el
    # secret NO esta seteado (_verificar_firma_mp -> None) se mantiene el
    # comportamiento actual (no se exige firma) para no romper prod en caliente.
    firma_ok = _verificar_firma_mp(request, data_id)
    if firma_ok is False:
        raise HTTPException(status_code=401, detail="Firma de webhook invalida.")
    import mercadopago as _mp
    sdk     = _mp.SDK(_MP_ACCESS_TOKEN)
    pago    = sdk.payment().get(data_id).get("response", {})
    if pago.get("status") != "approved":
        return {"ok": True, "estado": pago.get("status"), "ignorado": True}
    meta           = pago.get("metadata", {})
    user_id        = meta.get("user_id")
    plan_id        = meta.get("plan_id")
    if not user_id or plan_id not in _PRECIOS:
        raise HTTPException(status_code=400, detail=f"Metadata invalida: user_id={user_id} plan_id={plan_id}")
    try:     consultas      = int(meta.get("consultas"))
    except:  consultas      = _PRECIOS[plan_id]["consultas"]
    try:     duracion_meses = int(meta.get("duracion_meses"))
    except:  duracion_meses = _PRECIOS[plan_id]["duracion_meses"]
    exito = auth.activar_plan(user_id, _PRECIOS[plan_id]["familia"], consultas, duracion_meses)
    if not exito:
        raise HTTPException(status_code=500, detail="Error activando plan.")
    return {"ok": True, "user_id": user_id, "plan_id": plan_id, "consultas": consultas}


# ---------------------------------------------------------------------------
# SPA catch-all: DEBE ir AL FINAL para no bloquear los endpoints de API.
# El catch-all /{full_path:path} atrapa cualquier ruta no registrada antes.
# ---------------------------------------------------------------------------
_montar_frontend()
