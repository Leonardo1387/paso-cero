# HANDOFF — Sesion Backend (continuacion manana)

> Documento de traspaso. Self-contained: asume que el agente del dia
> siguiente NO vio esta sesion.

---

## 0. CONTEXTO MINIMO DEL PROYECTO

**Paso Cero** = app de abogado vial para Mexico (CDMX primero). El usuario
habla ("me paro un policia, no traigo licencia"), el sistema responde en
segundos con veredicto legal + monto + fuente. Va a ser agente de voz
(STT entrada + TTS salida). Hoy corre como demo en Streamlit (:8501).

**Stack cerebro (SAGRADO — no tocar):**
- search.py: pipeline RAG completo. Entry point `buscar_con_evaluacion`.
- router/: retriever_router.py, verificador_caso.py, verificador_grounding.py
- 876 chunks CDMX indexados (FAISS + BM25)
- Blindaje anti-alucinacion: CapaA (verificador determinista) + CapaG (grounding)
- LLM: Anthropic claude-sonnet-4-6 (libreria anthropic, NO openai)
- Embeddings: paraphrase-multilingual-MiniLM-L12-v2 (local, $0/query)

---

## 1. LO QUE SE CONSTRUYO EN ESTA SESION

### Archivos NUEVOS creados hoy:

**tts_client.py**
- Wrapper de OpenAI tts-1. Funcion: `generar_audio(respuesta, api_key) -> str | None`
- Genera MP3 en data/cache_audio/<hash20>.mp3
- Idempotente: si el archivo ya existe lo devuelve sin llamar la API ($0)
- Limpia FUENTE: y [Nota:] antes de TTS (pantalla los sigue mostrando)
- OPENAI_API_KEY ya esta en .env pero sin creditos hasta que el usuario cargue $5

**cache_db.py**
- Persistencia SQLite para el cache semantico
- DB en data/cache.db (ya existe con 1 entrada de prueba)
- Funciones: `guardar()`, `inicializar()`, `actualizar_mp3()`, `stats()`, `purgar_version()`
- `inicializar()` se llama en startup de FastAPI: carga SQLite -> RAM
- Cache sobrevive reinicios del servidor (verificado en test)
- Variable REG_VERSION en .env (default "v1") para invalidacion cuando se reindexa

**api.py**
- FastAPI completo. Levantar: `venv/bin/uvicorn api:app --port 8000`
- GET  /salud        -> healthcheck con stats de cache RAM + disco + auth_bypass
- POST /consulta     -> query texto -> respuesta + audio_url
- POST /consulta/voz -> audio multipart -> STT Whisper -> respuesta + audio_url
- Sirve MP3s estaticos en /audio/<hash>.mp3
- auth_bypass=True mientras no haya SUPABASE_URL en .env (seguro para dev)

**auth.py**
- Capa de autenticacion y conteo de queries
- Modo BYPASS activo (sin Supabase configurado): todas las requests pasan
- En produccion: verifica JWT Supabase, checa limite, descuenta queries
- Logica critica: cache hit = GRATIS aunque el limite este agotado
  (identidad -> cache check -> cuota solo si es MISS -> descontar)

**supabase_schema.sql**
- Schema completo listo para pegar en Supabase SQL Editor
- Tabla: public.usuarios (id, email, plan, queries_usadas, queries_limite)
- Trigger: crea fila en usuarios automaticamente al registrarse
- Funciones SQL: activar_plan(), incrementar_query() (atomica)
- Row Level Security habilitado

### Archivos MODIFICADOS hoy:

**search.py** — UNA sola linea:
- cache_guardar() acepta mp3_path=None como parametro opcional

**app.py** — 4 cambios minimos:
- openai_api_key en session_state (viene de .env OPENAI_API_KEY)
- Path MISS: llama generar_audio() antes de cache_guardar()
- Path HIT modo voz: reproduce mp3 con st.audio() si existe
- Nota: Streamlit NO usa cache_db (solo RAM). Solo api.py usa SQLite.

---

## 2. ESTADO ACTUAL DEL .env

```
ANTHROPIC_API_KEY=sk-ant-...   <- funcional
OPENAI_API_KEY=sk-...          <- presente, sin creditos aun ($5 pendientes)
# SUPABASE_URL=                <- pendiente crear cuenta
# SUPABASE_SERVICE_KEY=        <- pendiente crear cuenta
# REG_VERSION=v1               <- default, agregar al reindexa
```

---

## 3. LOGICA DE CUOTA (importante — bug corregido esta sesion)

Orden correcto en cada request:
```
1. _autorizar_identidad()   <- quien eres (JWT) — siempre
2. _procesar_query()        <- intentar cache ($0) — siempre
3. si cache_hit=True        <- retornar GRATIS, no descontar
4. si cache_hit=False       <- _verificar_cuota() -> si ok, descontar 1
```

El bug original chequeaba la cuota ANTES del cache, bloqueando usuarios
con limite agotado aunque la respuesta estuviera cacheada (gratis).

---

## 4. PROXIMOS PASOS EN ORDEN

### INMEDIATO (proxima sesion):

**Paso A — Railway deploy (30 min)**
1. railway.app -> crear cuenta -> New Project -> Deploy from GitHub
2. Agregar variables de entorno en Railway (las mismas del .env)
3. Crear Procfile o railway.toml con el comando de inicio
4. git push = deploy automatico

**Paso B — Supabase (20 min)**
1. supabase.com -> New project
2. SQL Editor -> pegar contenido de supabase_schema.sql -> Run
3. Settings -> API -> copiar SUPABASE_URL y service_role key
4. Agregar al .env local Y a las variables de Railway
5. auth_bypass pasa a False automaticamente

### DESPUES:

**Paso C — Expo mobile app** (ver seccion siguiente en este handoff)
**Paso D — IAP Apple/Google** (cuando la app este lista)

---

## 5. COMANDOS UTILES

```bash
# Levantar API local
cd /home/leoncio13_/code/paso-cero
source venv/bin/activate
uvicorn api:app --reload --port 8000

# Probar healthcheck
curl http://localhost:8000/salud

# Probar consulta (modo bypass, sin token)
curl -X POST http://localhost:8000/consulta \
  -H "Content-Type: application/json" \
  -d '{"query": "no traigo licencia me paro la policia", "ciudad": "cdmx"}'

# Streamlit (cerebro demo)
streamlit run app.py

# Ver cache en SQLite
python3 -c "
import sqlite3
conn = sqlite3.connect('data/cache.db')
rows = conn.execute('SELECT id, ciudad, query_orig[:50], hits FROM cache_entries').fetchall()
for r in rows: print(r)
"
```

---

## 6. REGLAS DEL USUARIO (criticas)

- NUNCA tocar archivos .py del core sin aprobacion explicita
- Proponer arquitectura global, no micro-parches palabra por palabra
- Salida en espanol
- No ejecutar cambios a .py del core sin OK del usuario
- Validar barato: cambios deterministas offline ($0), suite GEN solo antes de commit
- Costo/query importa para unit economics (2.2c MISS, $0 HIT)
- Cache hit = gratis, no descuenta cuota del usuario
