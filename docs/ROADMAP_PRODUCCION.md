# ROADMAP DE PRODUCCION — Paso Cero (WEB APP / PWA)

> Generado en FASE E (2026-06-19, $0 — solo lectura dirigida de codigo + escritura de doc).
> CIERRA el plan de limpieza estructural A-E. A partir de aqui, los handoffs son de
> CONSTRUCCION DE PRODUCTO, no de limpieza.
>
> Insumos verificados para este roadmap: `docs/ARQUITECTURA.md` (mapa del codigo, Fase D),
> `api.py` (backend real, leido linea por linea), `docs/RED_DE_SEGURIDAD.md` (guardian).
>
> REGLA DE ORO permanente (AGENTS.md): ningun fix de codigo del cerebro es valido sin
> `tests/harness_produccion.py --si` VERDE antes y despues. El roadmap de producto NO
> deberia tocar `search.py`/`router/` salvo el pendiente Q7/Q8 (ver seccion FINAL).

---

## 0) META DE PRODUCTO (de memoria — GIRO jun2026, NO re-discutir)

- **WEB APP primero**: PWA instalable desde el celular ("Add to Home Screen"), no solo un link.
  Debe tener TODAS las funciones de la app movil, incluido el agente de voz (STT + TTS).
- App movil nativa = DESPUES.
- **Pagos WEB** (NO compras in-app por ahora).
- PRIORIDAD declarada: **app perfecta > costo por query > ahorro en dev**.
- Negocio (tiers):
  - Plan gratis de entrada (para llegar a la meta de adopcion).
  - Basico: $50 MXN / 20 queries.
  - Pro: $175 MXN / 80 queries.
  - Meta: 5,000 usuarios en 3 meses.

---

## 1) DECISIONES DE ARQUITECTURA (cerradas)

| Capa | Decision | Estado en el codigo |
|---|---|---|
| Backend API | FastAPI (`api.py`) | EXISTE: `/salud`, `/consulta`, `/consulta/voz`. |
| Recuperacion | ROUTER por defecto (`ESTRATEGIA_RAG=router`), hibrido como fallback | EXISTE (`_recuperar` en `api.py:113`). |
| Embedding | Local $0 (paraphrase-multilingual-MiniLM-L12-v2, cacheado) | EXISTE. |
| Generador | Anthropic Sonnet (claude-sonnet-4-6); Haiku para QE/rerank/evaluador | EXISTE. |
| Auth | Supabase JWT + cuota (`auth.py`), modo BYPASS en dev | EXISTE (BYPASS activo si no hay `SUPABASE_*`). |
| Cache | Semantico en RAM + persistencia SQLite (`cache_db.py`) + mp3 (`tts_client.py`) | EXISTE (HIT = $0, no descuenta cuota). |
| Voz | STT Whisper local + TTS OpenAI TTS-1 | EXISTE (cableado en `/consulta/voz`). |
| Deploy | Railway | NO existe (sin Dockerfile/Procfile aun). |
| Pagos | WEB — pasarela por DECIDIR (Stripe vs MercadoPago MX) | NO existe. |

### DECISION ABIERTA #1 — Frontend (se resuelve en Paso 2, NO antes)
- Opcion A: seguir con **Streamlit** (`app.py`, ya existe). Rapido, $0 de dev, pero
  NO es buen candidato para PWA instalable ni para grabar audio en el navegador con buena UX.
- Opcion B (RECOMENDADA para PWA/movil): **SPA ligera (React + Vite)** que consuma `api.py`.
  Permite manifest + service worker + "Add to Home Screen" reales, grabacion de audio nativa
  del navegador (MediaRecorder), y se despliega como estatico barato.
- Recomendacion fuerte del handoff: **SPA**. La decision final se documenta en el Paso 2.

### DECISION ABIERTA #2 — Pasarela de pago (se resuelve en Paso 5)
- **MercadoPago**: nativo MX, OXXO/SPEI/tarjeta, mejor conversion local. Recomendado para el mercado.
- **Stripe**: mejor DX/docs/webhooks, pero MX con friccion (requiere entidad, menos metodos locales).
- Criterio de decision: cobertura de metodos de pago MX y comisiones. Documentar en el Paso 5.

---

## 2) ESTADO REAL DEL BACKEND (verificado leyendo api.py)

YA FUNCIONA:
- `GET /salud` — healthcheck: modelo, estrategia, `auth_bypass`, stats de cache RAM + disco.
- `POST /consulta` — `{query, ciudad, user_id?}` + `Authorization: Bearer <jwt>`.
  Flujo: identificar usuario (JWT) -> cache (HIT = $0, no descuenta) -> MISS: verificar cuota
  (402 si agotado) + recuperar + generar + guardar + descontar 1. Telemetria de cobertura registrada.
- `POST /consulta/voz` — audio multipart -> Whisper local STT -> mismo flujo.
- Sirve mp3 del cache como estaticos en `/audio/<hash>.mp3`.
- CORS abierto (`*`) — solo dev.
- Startup: `cache_db.inicializar()` carga SQLite -> RAM.

FALTA (= los pasos de este roadmap):
- Frontend web + PWA (manifest, service worker, instalacion en celular).
- Endpoints de pagos web + webhook que actualice plan/cuota en Supabase.
- Endpoints de gestion de usuario/plan (signup, estado de cuota) mas alla del JWT.
- Deploy Railway (Dockerfile, env vars, persistencia durable de SQLite + mp3).
- Endurecer CORS, rate-limiting, audio en storage durable (no disco efimero de Railway).

DEUDA TECNICA CONCRETA DETECTADA (no en el handoff, vista al leer el codigo):
- **`api.py:341` recarga el modelo Whisper (`load_model("base")`) en CADA request `/consulta/voz`.**
  En local pasa desapercibido; en Railway = +segundos de latencia y picos de RAM por consulta.
  FIX (Paso 7): cargar Whisper una sola vez (lazy singleton al startup o primer uso) y reutilizar.
  Tambien define el piso de RAM del contenedor (Whisper "base" ~150 MB + embeddings + FAISS).

---

## 3) PASOS ORDENADOS (por dependencia y riesgo)

Cada paso lleva criterio de aceptacion. Los pasos $0 los corre el USUARIO en su terminal y
pega la salida (no gasta Anthropic). Lo que gaste (harness/Sonnet) requiere OK explicito.

### PASO 1 — Verificar y endurecer el API (BASE de todo) · riesgo BAJO · $0 local · **[COMPLETO 2026-06-19 #8]**
Objetivo: confirmar que `api.py` levanta y responde en local, y endurecer lo minimo para exponerlo.
- Subpaso 1a ($0): `uvicorn api:app --port 8000` y `curl localhost:8000/salud`. **VERDE: 200, estado ok, router, auth_bypass true.**
- Subpaso 1b ($0): probar `/consulta` con BYPASS de auth activo -> **VERDE: respuesta grounded Art. 10 Fracc. VI CDMX, guardrail false, $0.023.**
- Subpaso 1c (codigo, $0): endurecer **APLICADO:**
  - CORS por env (`CORS_ORIGINS`, default localhost:5173+8501 en dev). **VERDE.**
  - Rate-limit 30 req/min por IP (middleware puro sin deps, configurable `RATE_LIMIT_PER_MIN`). **VERDE.**
  - Limite de tamano de audio 10 MB (configurable `AUDIO_MAX_MB`, 413 si excede). **VERDE.**
- CRITERIO DE ACEPTACION: **CUMPLIDO.** `/salud` 200; `/consulta` grounded; CORS y rate-limit por env.

### PASO 2 — Decidir y montar el frontend · riesgo MEDIO · $0 dev · **[COMPLETO 2026-06-19 #9]**
Objetivo: resolver DECISION ABIERTA #1 y dejar un frontend que consuma `api.py`.
- DECISION: **SPA React+Vite** (Node 22, Vite 8). Streamlit descartado — no es PWA instalable.
- Scaffold: `frontend/` con proxy a localhost:8000, paleta oscura, responsive movil.
- Archivos creados: `vite.config.js` (proxy), `src/api.js`, `src/App.jsx`, `src/App.css`.
- CRITERIO DE ACEPTACION: **CUMPLIDO.** Consulta real: "me pase un alto..." -> respuesta grounded
  Art. 10 Fracc. VI CDMX, Cache MISS, Guardrail OK, Pasos 1, $0.0289. Badges visibles.
  Manejo de errores 401/402/422/429 implementado en codigo.

### PASO 3 — Convertir el frontend en PWA instalable · riesgo MEDIO · $0 dev
Objetivo: "Add to Home Screen" real en el celular.
- `manifest.json`: nombre, icono(s) (192/512), `theme_color`, `display: standalone`, `start_url`.
- Service worker: cache del app-shell + offline basico (la consulta requiere red; cachear UI).
- Prompt de instalacion (`beforeinstallprompt`).
- CRITERIO DE ACEPTACION: instalable desde Chrome Android (icono en home screen, abre standalone
  sin barra de URL); Lighthouse PWA en verde para installability.

### PASO 4 — Auth Supabase end-to-end · riesgo MEDIO · $0 dev (probar con cuenta real)
Objetivo: signup/login web real; el frontend manda `Bearer <jwt>` a `api.py`.
- Signup/login en el frontend (Supabase JS). Tras login, guardar sesion y mandar el JWT.
- Backend: quitar dependencia de BYPASS para prod (BYPASS solo si `SUPABASE_*` ausente = dev).
- Tabla de usuarios con plan + cuota (queries_limite, queries_usadas) — base de los tiers.
- CRITERIO DE ACEPTACION: usuario nuevo se registra, hace login, consulta con JWT real;
  un usuario sin cuota recibe 402; BYPASS NO se activa cuando hay `SUPABASE_*`.

### PASO 5 — Pagos web · riesgo ALTO · $0 dev (sandbox), requiere cuenta de pasarela
Objetivo: resolver DECISION ABIERTA #2 y cobrar los tiers.
- Elegir pasarela (MercadoPago recomendado MX). Documentar la decision.
- Endpoint de checkout (crea preferencia/sesion) mapeado a Basico ($50/20q) y Pro ($175/80q).
- Webhook que, al confirmarse el pago, actualice plan + recargue cuota en Supabase.
  IMPORTANTE: el webhook debe ser idempotente (un pago no debe recargar dos veces) y verificar
  la firma de la pasarela (no confiar en el body sin validar).
- CRITERIO DE ACEPTACION: pago de prueba en sandbox -> webhook actualiza el plan/cuota del
  usuario en Supabase -> el usuario puede volver a consultar; reintento del webhook NO duplica cuota.

### PASO 6 — Deploy en Railway · riesgo ALTO · GASTA infra (no Anthropic)
Objetivo: el backend corriendo en Railway con persistencia durable.
- Dockerfile/Procfile, `uvicorn api:app --host 0.0.0.0 --port $PORT`.
- Env vars: `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`,
  `ESTRATEGIA_RAG=router`, `LLM_MODELO=claude-sonnet-4-6`, `CORS_ORIGINS`.
- PERSISTENCIA (critico): el disco de Railway es efimero. El SQLite del cache (`cache_db.py`) y
  los mp3 (`/audio`) se PIERDEN en cada redeploy. Opciones: volumen persistente de Railway, o
  mover cache/audio a storage externo (Supabase Storage / S3). Documentar la decision aqui.
- Healthcheck a `/salud`. Indexes (FAISS/BM25) + modelo de embeddings deben estar en la imagen
  o descargarse al startup (cuidar cold start y tamano de imagen).
- CRITERIO DE ACEPTACION: `https://<app>.railway.app/salud` = 200; una consulta real responde;
  tras un redeploy, el cache persistente NO se pierde (entradas de SQLite sobreviven).

### PASO 7 — Voz STT+TTS en la web app · riesgo MEDIO-ALTO · $0 dev (gasta TTS por uso)
Objetivo: el agente de voz funcionando en la PWA.
- Frontend: grabar audio (MediaRecorder) -> POST a `/consulta/voz` -> reproducir `audio_url`.
- FIX OBLIGATORIO de la deuda tecnica: cargar Whisper UNA vez (singleton), no por request
  (`api.py:341`). Medir RAM y cold start en Railway con el modelo cargado.
- Evaluar si Whisper "base" cabe en el plan de Railway; si no, alternativas: tier mayor, o
  STT gestionado. Documentar el riesgo de recursos.
- CRITERIO DE ACEPTACION: el usuario graba en el celular, recibe respuesta + audio reproducible;
  la segunda consulta de voz NO recarga el modelo (latencia estable); RAM dentro del plan.

---

## 4) CRITERIOS DE "LISTO PARA LANZAR" (gate global, antes de abrir al publico)

- [ ] `tests/harness_produccion.py --si` VERDE (no peor que el baseline 13/15) en el commit de release.
- [ ] `/salud` 200 en Railway; consulta texto y voz funcionando contra el dominio publico.
- [ ] PWA instalable en Android real (Add to Home Screen, abre standalone).
- [ ] Auth real (sin BYPASS); 401/402/422 manejados en el frontend.
- [ ] Pagos: ciclo completo en sandbox (checkout -> webhook idempotente -> cuota recargada).
- [ ] CORS restringido al dominio de la app; rate-limit activo.
- [ ] Persistencia durable de cache SQLite + mp3 sobrevive a un redeploy.
- [ ] Whisper cargado una sola vez; RAM y cold start medidos y dentro del plan.
- [ ] Secrets solo en env vars de Railway (nunca en el repo).
- [ ] Observabilidad minima: logs de errores API + telemetria de cobertura accesibles.

---

## 5) PENDIENTE DE CALIDAD ABIERTO (NO bloquea el roadmap, pero cerrar antes de lanzar)

**[CERRADO 2026-06-19, baseline #3 — 15/15 PASS]** ~~Q7/Q8 — guardrail Uber (falso positivo probable).~~
RESUELTO en HANDOFF #7: el escudo Uber (Q6/Q7/Q8) ahora PASA estable con dos fixes deterministas $0
(TAREA A: permiso-escudo `heuristica_escudo_uber` en `search.py:validar_groundedness`; TAREA B: gate
por identidad `\buber\b` en `router/aeropuerto.py`). Ver `docs/RED_DE_SEGURIDAD.md` baseline #3.
YA NO hay deuda de calidad del cerebro que bloquee el lanzamiento.

---

## 6) ORDEN RECOMENDADO Y ARRANQUE

Secuencia: **1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7**, con Q7/Q8 en cualquier ventana con harness verde
disponible (idealmente antes del gate de lanzamiento).

ARRANQUE INMEDIATO sugerido: **PASO 1, subpaso 1a/1b ($0)** — el usuario corre `uvicorn api:app`
en su terminal y pega la salida de `/salud` + una consulta. Eso confirma la base sin gastar nada.
NO avanzar a pasos que gasten (Railway, pasarela, harness) sin OK explicito.

Una sola fase/paso por sesion para no inflar la ventana de contexto (AGENTS.md).
