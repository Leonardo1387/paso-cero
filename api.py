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

import time
from collections import defaultdict

from fastapi import FastAPI, HTTPException, Request, UploadFile, File, Form, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.middleware.base import BaseHTTPMiddleware
from typing import Optional

import search as search_mod
import cache_db
import auth
from tts_client import generar_audio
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

def _debug_env():
    """Diagnostico temporal — borrar despues."""
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    return {
        "key_len": len(key),
        "key_prefix": key[:7] if key else "VACIA",
        "port": os.environ.get("PORT", "no-set"),
        "supabase_url_set": bool(os.environ.get("SUPABASE_URL", "")),
        "mp_token_set": bool(os.environ.get("MP_ACCESS_TOKEN", "")),
        "openai_set": bool(os.environ.get("OPENAI_API_KEY", "")),
    }


import threading as _threading
_warmup_done = _threading.Event()

@app.on_event("startup")
def _startup():
    """Carga cache SQLite y lanza warmup de FAISS+modelo en hilo de fondo."""
    n = cache_db.inicializar()
    print(f"[api] startup: {n} entradas de cache cargadas")

    def _warmup():
        try:
            print("[api] warmup: cargando FAISS + modelo embeddings...")
            search_mod.precalentar()
            print("[api] warmup: listo")
        except Exception as e:
            print(f"[api] warmup fallo (no critico): {e}")
        finally:
            _warmup_done.set()

    _threading.Thread(target=_warmup, daemon=True).start()


@app.get("/healthz", include_in_schema=False)
def _healthz():
    """Healthcheck real: solo devuelve 200 cuando FAISS+modelo estan en RAM.
    Railway Settings -> Healthcheck Path -> /healthz
    Asi el container solo se marca online cuando el primer request puede responder.
    """
    if _warmup_done.wait(timeout=0):
        return {"status": "ok"}
    from fastapi import HTTPException
    raise HTTPException(status_code=503, detail="warmup en progreso")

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

def _recuperar(query: str, ciudad: str):
    """Despacha recuperacion igual que app.py._recuperar()."""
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
    # --- Gate servicios auxiliares (costos corralon/grua/deposito federales) ---
    try:
        from router import servicios_auxiliares as _sa
        if ciudad and ciudad.strip().upper().startswith("CARRETERAS-FEDERAL") \
           and _sa.gate(query) and _sa.existe():
            return _sa.recuperar_aumentado(query, api_key=_ANTHROPIC_KEY, ciudad=ciudad, top_k=12)
    except Exception as e:
        print(f"[api] servicios_auxiliares fallo ({type(e).__name__}: {e}); sigo flujo normal")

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
    """Convierte ruta absoluta a URL relativa servible."""
    if not mp3_path:
        return None
    p = Path(mp3_path)
    if p.exists():
        return f"/audio/{p.name}"
    return None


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


def _procesar_query(query: str, ciudad: str, via: str = "texto") -> ConsultaResponse:
    """
    Logica central compartida entre /consulta (texto) y /consulta/voz.
    1. Check cache semantico ($0)  -- se SALTA si CACHE_MODO == "off" (modo pruebas)
    2. Si miss: pipeline RAG completo
    3. Si respuesta valida: generar TTS y guardar en cache (cache write se SALTA si "off")
    En TODOS los caminos (hit / miss / bloqueado) se registra la consulta en el
    documento auditable via logger_consultas (Etapa 1, $0).
    """
    # Multi-ciudad (Paso 7): normalizar la ciudad UNA sola vez al entrar para que
    # cache_buscar + _recuperar + cache_db.guardar usen exactamente la misma clave
    # canonica. Sin esto el lookup filtraba siempre contra CDMX (default) y una
    # consulta de otra ciudad nunca hallaba su propio cache (MISS -> pago LLM).
    from router import ciudades as _ci
    ciudad = _ci.normalizar(ciudad)
    # 1 — Cache hit?  (solo si el cache esta ACTIVO; en modo pruebas se salta)
    hit = search_mod.cache_buscar(query, ciudad) if _CACHE_MODO != "off" else None
    if hit:
        entrada  = hit["entrada"]
        mp3_path = entrada.get("mp3_path")
        # Si el HIT no tiene audio aun (entradas anteriores al TTS), generarlo ahora
        if not mp3_path and _OPENAI_KEY:
            mp3_path = generar_audio(entrada["respuesta"], _OPENAI_KEY)
            if mp3_path:
                entrada["mp3_path"] = mp3_path  # actualizar entrada en RAM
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
        )
        return resp_hit

    # 2 — Miss: pipeline completo
    resultados, meta_loop = _recuperar(query, ciudad)

    if meta_loop.get("bloqueado"):
        # Registrar la consulta bloqueada en el documento auditable ANTES de salir,
        # para tener traza completa (el guardrail/blindaje tambien es dato valioso).
        logger_consultas.registrar(
            query, ciudad, via, respuesta_obj=None, chunks=resultados,
            meta_loop=meta_loop, uso={}, bloqueado=True,
        )
        raise HTTPException(
            status_code=422,
            detail="Sin evidencia suficiente en el reglamento para responder esta consulta."
        )

    respuesta, uso = search_mod.generar_respuesta(
        query      = query,
        chunks     = resultados,
        api_key    = _ANTHROPIC_KEY,
        modelo_llm = _LLM_MODELO,
        meta_loop  = meta_loop,
    )

    guardrail = uso.get("guardrail_interceptado", False)

    # 3 — Guardar en cache solo si paso el blindaje Y el cache esta ACTIVO.
    #     El TTS se genera SIEMPRE (para que la app hable), incluso en modo pruebas.
    mp3_path = None
    if not guardrail and not meta_loop.get("bloqueado"):
        if _OPENAI_KEY:
            mp3_path = generar_audio(respuesta, _OPENAI_KEY)
        if _CACHE_MODO != "off":
            cache_db.guardar(
                query, ciudad, resultados, meta_loop, respuesta, uso, mp3_path=mp3_path
            )

    resp_miss = ConsultaResponse(
        respuesta  = respuesta,
        audio_url  = _audio_url(mp3_path),
        cache_hit  = False,
        confianza  = _confianza(meta_loop),
        guardrail  = guardrail,
        costo_usd  = uso.get("costo_usd"),
        iteraciones= meta_loop.get("iteraciones", meta_loop.get("intento", 1)),
    )
    logger_consultas.registrar(
        query, ciudad, via, respuesta_obj=resp_miss, chunks=resultados,
        meta_loop=meta_loop, uso=uso, cache_hit=False,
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
    Si el texto viola las politicas, lanza 400 antes de gastar tokens de Anthropic.
    Falla silenciosa: si OpenAI no responde o la key no esta configurada, deja pasar
    (el sistema RAG jamas respondera contenido peligroso de todas formas).
    """
    if not _OPENAI_KEY:
        return
    try:
        import openai as _oai
        client = _oai.OpenAI(api_key=_OPENAI_KEY)
        result = client.moderations.create(input=query, model="omni-moderation-latest")
        if result.results and result.results[0].flagged:
            cats = result.results[0].categories
            flagged = [k for k, v in vars(cats).items() if v]
            raise HTTPException(
                status_code=400,
                detail="Consulta bloqueada: el contenido no esta relacionado con dudas viales."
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
    respuesta_obj = _procesar_query(req.query, req.ciudad, via="texto")
    telemetria_cobertura.registrar(req.query, respuesta_obj, req.ciudad)

    # 3 — Solo si es MISS: verificar cuota y descontar
    if not respuesta_obj.cache_hit:
        _verificar_cuota(usuario)
        auth.descontar_query(usuario.id)

    return respuesta_obj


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

    try:
        import whisper as _whisper
    except ImportError:
        raise HTTPException(status_code=500, detail="Whisper no instalado. Ejecuta: pip install openai-whisper")

    suffix = Path(audio.filename or "audio.wav").suffix or ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        modelo_whisper = _whisper.load_model("base")
        resultado_stt  = modelo_whisper.transcribe(tmp_path, language="es")
        query_texto    = resultado_stt.get("text", "").strip()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en STT: {e}")
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    if not query_texto:
        raise HTTPException(status_code=400, detail="No se pudo transcribir el audio.")

    # 2b — Moderacion del texto transcrito (misma proteccion que /consulta)
    _moderar_query(query_texto)

    # 3 — Intentar cache ANTES de verificar cuota
    respuesta_obj = _procesar_query(query_texto, ciudad, via="voz")
    telemetria_cobertura.registrar(query_texto, respuesta_obj, ciudad)

    # 4 — Solo si es MISS: verificar cuota y descontar
    if not respuesta_obj.cache_hit:
        _verificar_cuota(usuario)
        auth.descontar_query(usuario.id)

    return respuesta_obj

# ---------------------------------------------------------------------------
# PAGOS â MercadoPago
# ---------------------------------------------------------------------------

_MP_ACCESS_TOKEN = os.environ.get("MP_ACCESS_TOKEN", "")
_MP_WEBHOOK_SECRET = os.environ.get("MP_WEBHOOK_SECRET", "")

_CUPOS_TOTAL = 333  # primeros compradores de basico_3m y basico_6m

_PRECIOS = {
    "basico_1m": {"monto": 150.00, "consultas":  20, "duracion_meses": 1, "titulo": "Plan Basico - 20 consultas (valido 1 mes)",   "familia": "basico", "has_cupos": False},
    "basico_3m": {"monto": 300.00, "consultas":  60, "duracion_meses": 3, "titulo": "Plan Basico - 60 consultas (valido 3 meses)", "familia": "basico", "has_cupos": True},
    "basico_6m": {"monto": 420.00, "consultas": 120, "duracion_meses": 6, "titulo": "Plan Basico - 120 consultas (valido 6 meses)","familia": "basico", "has_cupos": True},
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
        "back_urls": {"success": os.environ.get("MP_BACK_SUCCESS", "http://localhost:5173/?pago=ok"), "failure": os.environ.get("MP_BACK_FAILURE", "http://localhost:5173/?pago=fail"), "pending": os.environ.get("MP_BACK_PENDING", "http://localhost:5173/?pago=pending")},
        "auto_return": "approved",
        "notification_url": os.environ.get("MP_WEBHOOK_URL", ""),
    })
    pref = result.get("response", {})
    if result.get("status", 0) not in (200, 201) or "id" not in pref:
        raise HTTPException(status_code=502, detail=f"Error MP: {pref.get('message', pref)}")
    return {"init_point": pref.get("init_point"), "preference_id": pref["id"]}


@app.post("/pagos/mercadopago/webhook", tags=["pagos"])
async def webhook_mercadopago(request: Request):
    if not _MP_ACCESS_TOKEN:
        raise HTTPException(status_code=503, detail="Pasarela no configurada.")
    payload  = await request.json()
    tipo     = payload.get("type") or payload.get("action", "")
    data_id  = payload.get("data", {}).get("id") or payload.get("id")
    if tipo not in ("payment", "payment.updated"):
        return {"ok": True, "ignorado": tipo}
    if not data_id:
        return {"ok": True, "ignorado": "sin data.id"}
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
