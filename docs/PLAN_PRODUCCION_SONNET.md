# PLAN DE PRODUCCIÓN — Sesión nueva con Sonnet (Supabase + Pagos MercadoPago + Railway)

> **Documento maestro autocontenido.** Generado 2026-06-22. Pégalo/ábrelo al iniciar la
> sesión nueva. Está escrito para que el agente (Sonnet) lo lea PRIMERO y sepa exactamente
> qué hacer, en qué orden, y qué pedirte a ti. NO asume contexto de la conversación previa.
>
> **CÓMO ARRANCAR LA SESIÓN NUEVA (díselo a Sonnet en el primer mensaje):**
> "Lee `docs/PLAN_PRODUCCION_SONNET.md` completo y `AGENTS.md`. Vamos a ejecutar ese plan
> de producción paso a paso. El cerebro está CONGELADO (certificado 30/30). Empieza por la
> FASE 0 y no avances de fase sin mi OK."

---

## 0. REGLAS DE ORO DE ESTA FASE (NO NEGOCIABLES)

1. **EL CEREBRO ESTÁ CONGELADO.** Certificado 30/30 PASS ($1.0224) el 2026-06-21, baseline
   VIGENTE en `docs/RED_DE_SEGURIDAD.md`. PROHIBIDO tocar: `search.py`, `router/`, `07-index/`
   (FAISS), `reglas_caso.json`, el SYSTEM_PROMPT, la lógica de recuperación. Todo el trabajo
   de esta fase es **ADITIVO** (frontend, auth UI, pagos, deploy). Si algo "requiere" tocar el
   cerebro, ESTÁS EQUIVOCADO: detente y pregunta.
2. **$0 PRIMERO.** Editar archivos/escribir código NO gasta. Lo que gasta y requiere OK
   explícito: correr el harness, llamadas a Sonnet/Haiku, evals. El deploy/infra (Railway,
   MercadoPago) gasta DINERO DE INFRA, no de Anthropic — también pedir OK antes.
3. **NO se re-corre el harness en esta fase** salvo que, por error, se toque el cerebro. La
   capa web no lo necesita.
4. **COMANDOS A PRUEBA DE COPY-PASTE.** El usuario NO es técnico y pega en bash. NUNCA des
   bloques con comentarios `#`, ni `1)`/paréntesis sueltos, ni varias líneas que se rompan.
   Escribe un script `.sh`/`.py` ($0) y dale UN comando de UNA línea: `bash scripts/X.sh`.
   Minimiza rondas: junta lo que puedas en un solo script = una sola aprobación.
5. **PASOS DEL USUARIO vs PASOS DE SONNET.** Cada paso dice claramente quién lo hace. Los
   pasos del usuario (crear cuentas, pegar llaves, hacer clic) van marcados **[TÚ]**. Los de
   código van marcados **[SONNET]**. El usuario solo interrumpe con Ctrl+C.
6. **SECRETOS:** las llaves nuevas (Supabase, MercadoPago) van SOLO en `.env` local (ignorado
   por git) y en las env vars del panel de Railway. NUNCA en código, NUNCA en el repo. El
   `.gitignore` ya bloquea `.env`, `.env.*`, `secrets.toml`, `*.key`.

---

## 1. ESTADO REAL VERIFICADO (lo que YA existe — no rehacer)

Verificado leyendo el código el 2026-06-22:

| Componente | Estado | Archivo |
|---|---|---|
| Backend API FastAPI | ✅ EXISTE: `/salud`, `/consulta`, `/consulta/voz` | `api.py` |
| Cerebro RAG (router+híbrido) | ✅ CONGELADO, certificado 30/30 | `search.py`, `router/` |
| Auth Supabase (JWT + cuota) | ⚠️ CÓDIGO EXISTE pero en modo BYPASS (sin llaves) | `auth.py` |
| Schema SQL Supabase | ✅ EXISTE, listo para pegar | `supabase_schema.sql` |
| Frontend PWA React+Vite | ✅ EXISTE (chat, voz, typewriter, autoplay móvil) | `frontend/` |
| Service Worker + manifest | ✅ EXISTE y registrado en `main.jsx` | `frontend/public/` |
| Cache semántico + SQLite + mp3 | ✅ EXISTE (HIT = $0, no descuenta cuota) | `cache_db.py`, `tts_client.py` |
| Observabilidad ($0) | ✅ EXISTE (costos, logger, telemetría) | `costos_meter.py`, etc. |
| Repo privado en GitHub | ✅ `Leonardo1387/abogado-vial` (privado, sin secretos) | — |
| **Login/signup UI (frontend)** | ❌ NO existe — hay que construir | a crear |
| **supabase-js en frontend** | ❌ NO instalado | a instalar |
| **Endpoint de estado de cuota** | ❌ NO existe (frontend no sabe cuántas quedan) | a crear en `api.py` |
| **Pagos (MercadoPago)** | ❌ NADA — ni endpoints ni SDK | a construir |
| **Deploy Railway** | ❌ NADA — sin Dockerfile/Procfile | a construir |
| **Aviso legal en frontend** | ⚠️ Existe en Streamlit, NO en React | a portar + agregar "la IA se puede equivocar" |

**DECISIÓN DE PAGOS YA TOMADA: MercadoPago** (no Stripe). El usuario tiene banco MX + RFC
persona física. La cuenta vieja de Stripe (Atlas/C-corp cerrada) NO se usa.

---

## 2. DEUDA TÉCNICA CRÍTICA A RESOLVER ANTES DE DEPLOY (detectada en el código)

1. **Whisper se recarga en CADA request de voz** (`api.py:436` → `_whisper.load_model("base")`
   dentro del handler). En local no se nota; en Railway = +segundos de latencia y picos de RAM
   por consulta. **FIX (Fase 5):** cargar Whisper UNA vez (singleton lazy) y reutilizar.
2. **Imagen Docker gigante por torch+CUDA.** El venv pesa 5.9 GB: `torch` 1.2 GB + paquetes
   `nvidia/cuda` 2.7 GB. **Railway no tiene GPU** → esos 2.7 GB de CUDA son peso muerto que
   infla la imagen, encarece y ralentiza el cold start. **FIX (Fase 5):** instalar **torch CPU**
   (`torch` desde el índice CPU de PyTorch) y un `requirements.txt` de producción SIN los
   paquetes `nvidia-*`. Esto baja la imagen de ~6 GB a ~1.5 GB.
3. **Persistencia efímera en Railway.** El disco de Railway se borra en cada redeploy. El
   `cache.db` (SQLite) y los `.mp3` de `data/cache_audio/` se PERDERÍAN. **FIX (Fase 5):**
   usar un **volumen persistente de Railway** montado en `data/` (la opción más simple), o
   mover audio a Supabase Storage. Documentar la decisión al ejecutar.
4. **CORS abierto a `*` solo en dev.** En producción debe restringirse al dominio real de la
   PWA vía `CORS_ORIGINS`. Ya es configurable por env (`api.py:78`).
5. **Modelo de embeddings (~547 MB en `~/.cache/huggingface`).** Debe estar disponible en el
   contenedor: o se descarga al primer arranque (cold start lento) o se hornea en la imagen.
   Decidir en Fase 5.

---

## 3. FASES ORDENADAS (por dependencia y riesgo)

Orden: **0 → 1 → 2 → 3 → 4 → 5 → 6**. Una fase por sesión idealmente, para no inflar contexto.
Cada fase termina con un **handoff numerado** (regla de AGENTS.md).

---

### FASE 0 — Preparación y verificación de base · riesgo BAJO · $0 · [SONNET + TÚ]

Objetivo: confirmar que la base levanta antes de construir encima.

- **[SONNET]** Verificar que `api.py` levanta y `/salud` responde 200 (script $0 que arranca
  uvicorn, hace `curl /salud`, y lo apaga). NO gasta Anthropic.
- **[SONNET]** Verificar que el frontend compila (`npm run build` en `frontend/`). $0.
- **[TÚ]** Correr el comando único que te dé Sonnet y pegar la salida.
- **CRITERIO:** `/salud` = 200 con `auth_bypass: true`; `npm run build` sin errores.

---

### FASE 1 — Cuenta Supabase + base de datos · riesgo MEDIO · $0 (plan free) · [TÚ guiado por SONNET]

Objetivo: tener el proyecto Supabase real con la tabla de usuarios y cuotas.

**[TÚ] — pasos en la web (Sonnet te da el detalle exacto cuando llegues):**
1. Crear cuenta en https://supabase.com (gratis, login con GitHub que ya tienes).
2. "New Project" → nombre `abogado-vial`, contraseña de base de datos (guárdala en tu gestor
   de contraseñas, NO en el .env), región la más cercana (US East).
3. Ir a SQL Editor → New Query → pegar TODO el contenido de `supabase_schema.sql` → Run.
   (Crea tabla `usuarios`, RLS, trigger de alta automática, funciones `activar_plan` e
   `incrementar_query`.)
4. Ir a Project Settings → API → copiar 3 valores y pasárselos a Sonnet para el `.env`:
   - `Project URL` → `SUPABASE_URL`
   - `anon public key` → para el FRONTEND (`VITE_SUPABASE_ANON_KEY`)
   - `service_role key` → para el BACKEND (`SUPABASE_SERVICE_KEY`) — **esta es secreta, nunca
     va al frontend ni al repo**.

**[SONNET]:**
- Escribir esas 3 llaves al `.env` local (script $0 que las agrega sin romper el archivo).
- Verificar que `auth.py` sale de modo BYPASS al detectar las llaves (`/salud` debe mostrar
  `auth_bypass: false`).
- **CRITERIO:** `/salud` muestra `auth_bypass: false`; la tabla `usuarios` existe en Supabase.

---

### FASE 2 — Login/Signup en el frontend (auth end-to-end) · riesgo MEDIO · $0 · [SONNET]

Objetivo: que un usuario real se registre, inicie sesión, y el frontend mande el JWT al backend.

**[SONNET]:**
- Instalar `@supabase/supabase-js` en `frontend/`.
- Crear `frontend/src/auth.js` (cliente Supabase con la `anon key` vía `VITE_SUPABASE_ANON_KEY`).
- Crear pantalla de login/signup (email + password) que aparezca si no hay sesión.
- Modificar `frontend/src/api.js` para mandar el JWT real en `Authorization: Bearer <token>`
  (hoy manda `'dev'` hardcodeado).
- Crear en `api.py` un endpoint **`GET /usuario/estado`** que devuelva plan + queries usadas/límite
  (lo necesita el frontend para mostrar "te quedan N consultas"). Aditivo, no toca el cerebro.
- Mostrar en el header del frontend las consultas restantes y un botón de "cerrar sesión".

**[TÚ]:** Probar en local: registrarte con un email real, ver que entras, hacer una consulta.
- **CRITERIO:** usuario nuevo se registra → login → consulta con JWT real funciona; un usuario
  sin cuota recibe 402; el frontend muestra las consultas restantes.

---

### FASE 3 — Aviso legal + pulido de PWA · riesgo BAJO · $0 · [SONNET]

Objetivo: cumplir lo legal y dejar la PWA presentable.

**[SONNET]:**
- Portar el aviso legal de Streamlit al frontend React, AMPLIADO con la frase que pidió el
  usuario. Texto base (de `componentes_ui.py`):
  > "⚠️ Esta aplicación proporciona orientación informativa basada en el Reglamento de Tránsito
  > cargado en el sistema. **No constituye asesoría jurídica profesional** ni reemplaza la
  > consulta con un especialista para casos concretos. **La inteligencia artificial puede
  > cometer errores: verifica siempre la información crítica antes de actuar.**"
  - Mostrarlo de forma visible (footer permanente + un modal de aceptación la primera vez).
- Verificar instalabilidad PWA (manifest, iconos 192/512, service worker). Si Sonnet puede,
  correr Lighthouse o al menos validar el manifest.
- **CRITERIO:** aviso legal visible en la app; PWA instalable en Android (Add to Home Screen).

---

### FASE 4 — Pagos con MercadoPago · riesgo ALTO · $0 dev (sandbox) · [TÚ + SONNET]

Objetivo: cobrar los planes. Tiers (de memoria): Gratis 5 q · Básico $50 MXN/20 q · Pro $175 MXN/80 q.
(El schema SQL ya tiene estos límites en `activar_plan`: básico=20, pro=80.)

**[TÚ] — crear cuenta MercadoPago (Sonnet te da el detalle al llegar):**
1. Crear cuenta en https://www.mercadopago.com.mx (gratis). Datos: email, teléfono MX, CURP/RFC.
2. Ligar tu cuenta de banco MX (CLABE) para recibir retiros.
3. Ir a https://www.mercadopago.com.mx/developers → "Tus integraciones" → crear una aplicación
   `abogado-vial`.
4. Copiar las credenciales de **PRUEBA (sandbox/TEST)** primero: `Access Token` y `Public Key`.
   Dárselas a Sonnet (el Access Token es secreto → `.env`/Railway; la Public Key va al frontend).
5. Más tarte, cuando todo funcione en sandbox, repetir con las credenciales de **PRODUCCIÓN**.

**[SONNET]:**
- Instalar el SDK de MercadoPago (`pip install mercadopago`) y agregarlo a requirements.
- Crear endpoint **`POST /pago/crear`**: recibe el plan elegido (`basico`/`pro`), crea una
  "preferencia" de Checkout Pro de MercadoPago y devuelve el link de pago.
- Crear endpoint **`POST /pago/webhook`**: MercadoPago lo llama al confirmarse el pago. DEBE:
  - **Verificar la firma** del webhook (no confiar en el body sin validar).
  - Ser **idempotente** (un pago no debe recargar cuota dos veces — guardar el `payment_id`
    procesado).
  - Al confirmar pago aprobado → llamar `auth.activar_plan(user_id, plan)` (ya existe en `auth.py`
    y en el schema SQL → actualiza plan, sube `queries_limite`, resetea `queries_usadas`).
- Frontend: botón "Mejorar plan" en la pantalla de 402 → llama `/pago/crear` → redirige al
  checkout de MercadoPago.
- **CRITERIO:** pago de prueba en sandbox → webhook actualiza plan/cuota en Supabase → el usuario
  puede volver a consultar; reintento del webhook NO duplica la cuota.

---

### FASE 5 — Preparar para Railway (Docker + torch CPU + persistencia) · riesgo ALTO · $0 dev · [SONNET]

Objetivo: dejar todo listo para que Railway lo corra barato y estable. Aquí se paga la deuda
técnica de la Sección 2.

**[SONNET]:**
- Crear `requirements-prod.txt` SIN los paquetes `nvidia-*`/`cuda`/`triton`, con **torch CPU**.
- Crear `Dockerfile`:
  - Base `python:3.12-slim`.
  - Instalar `ffmpeg` (lo necesita Whisper) vía apt.
  - Instalar `requirements-prod.txt`.
  - Hornear o pre-descargar el modelo de embeddings (~547 MB) para evitar cold start lento.
  - `CMD uvicorn api:app --host 0.0.0.0 --port $PORT`.
- **FIX deuda técnica:** refactor de `api.py` para cargar Whisper UNA sola vez (singleton lazy),
  NO por request. (Esto es backend de la API, NO el cerebro RAG — permitido.)
- Crear `.dockerignore` (excluir `venv/`, `node_modules/`, `data/cache_audio/`, `_cuarentena_*`,
  docs, etc. → imagen chica).
- Decidir persistencia: volumen de Railway montado en `data/` (recomendado) vs Supabase Storage
  para audio. Documentar.
- Probar el build de Docker en LOCAL antes de subir a Railway (script $0 si Docker está instalado;
  si no, documentarlo como paso del usuario).
- **CRITERIO:** `docker build` local exitoso; imagen < 2 GB; el contenedor responde `/salud` 200
  en local.

---

### FASE 6 — Deploy en Railway + frontend en producción · riesgo ALTO · GASTA infra · [TÚ + SONNET]

Objetivo: backend y PWA corriendo en internet, con dominio real.

**[TÚ] — Railway (Sonnet te guía):**
1. Crear cuenta en https://railway.app (login con GitHub).
2. "New Project" → "Deploy from GitHub repo" → elegir `abogado-vial`.
3. En Variables, pegar TODAS las env vars (Sonnet te da la lista exacta): `ANTHROPIC_API_KEY`,
   `OPENAI_API_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `ESTRATEGIA_RAG=router`,
   `LLM_MODELO=claude-sonnet-4-6`, `CORS_ORIGINS=<dominio del frontend>`, credenciales
   MercadoPago de PRODUCCIÓN.
4. Agregar el volumen persistente montado en `/app/data`.
5. Configurar el healthcheck a `/salud`.

**[SONNET]:**
- Guiar el deploy. Decidir dónde vive el FRONTEND (estático): puede ser otro servicio en Railway,
  o gratis en Vercel/Netlify/Cloudflare Pages. Setear `VITE_API_URL` apuntando a la URL del
  backend de Railway, y `VITE_SUPABASE_ANON_KEY`.
- Verificar TODO el ciclo en producción: `/salud` 200, una consulta real responde grounded,
  login real, pago sandbox→producción, PWA instalable desde el dominio público.
- Endurecer: CORS al dominio real, rate-limit activo, secrets solo en Railway.
- **CRITERIO (gate de lanzamiento):** ver checklist Sección 4.

---

### (OPCIONAL, POST-LANZAMIENTO) — Landing page para pagos web

El usuario quiere una landing donde la gente descargue/abra la app y **pague desde web** (para
evitar la comisión de App Store / Play Store del 15-30%). Como la PWA y los pagos ya son 100% web
(MercadoPago), esto ya está cubierto a nivel arquitectura: el cobro NUNCA pasa por las tiendas.
La landing es marketing (explicar el producto + botón "Abrir app" + "Ver planes"). Se puede hacer
después del lanzamiento. Sketches existentes en `sketches/001-escudo-oscuro` y `002-claro-minimalista`.

---

## 4. CHECKLIST "LISTO PARA LANZAR" (gate global)

- [ ] `/salud` 200 en Railway; consulta texto y voz funcionando contra el dominio público.
- [ ] Auth real (sin BYPASS); 401/402/422/429 manejados en el frontend.
- [ ] Frontend muestra consultas restantes; login/signup/logout funcionan.
- [ ] Aviso legal visible (incluye "la IA puede cometer errores").
- [ ] PWA instalable en Android real (Add to Home Screen, abre standalone).
- [ ] Pagos: ciclo completo en sandbox Y producción (checkout → webhook idempotente → cuota recargada).
- [ ] Webhook de pago verifica firma y es idempotente (no duplica cuota en reintento).
- [ ] CORS restringido al dominio de la app; rate-limit activo.
- [ ] Persistencia durable: cache SQLite + mp3 sobreviven a un redeploy.
- [ ] Whisper cargado una sola vez; RAM y cold start dentro del plan de Railway.
- [ ] Imagen Docker con torch CPU (sin CUDA), < 2 GB.
- [ ] Secrets solo en env vars de Railway (nunca en el repo). Re-correr escaneo de secretos.
- [ ] `git push` del trabajo de cada fase al repo privado.

---

## 5. PRESUPUESTO Y COSTOS (contexto para Sonnet)

- El usuario tiene **10 días y ~$100 USD** de presupuesto total (este es el número del giro de
  producción; el saldo Anthropic puede ser menor — PREGUNTAR el saldo real al inicio).
- Esta fase es **casi todo $0 de Anthropic** (es código, no llamadas al LLM). Los costos reales:
  - Supabase: **gratis** (plan free alcanza de sobra para empezar).
  - MercadoPago: gratis crear; cobra **comisión por venta** (~3.5-4% + IVA, verificar tarifa
    vigente). No cobra hasta que haya ventas.
  - Railway: tiene plan con crédito inicial; el costo mensual depende del uso (RAM/CPU). Estimar
    al desplegar. **Esto sí gasta dinero de infra → pedir OK antes del deploy.**
- **Anthropic en producción:** cada consulta MISS cuesta ~$0.02-0.06 (Sonnet+Haiku). El cache
  HIT es $0. Por eso el cache importa. Modelo de dev = Sonnet (ya cambiado), no Opus.

---

## 6. ARCHIVOS CLAVE (mapa rápido para Sonnet)

- `api.py` — FastAPI. Endpoints actuales + donde agregar `/usuario/estado`, `/pago/*`.
- `auth.py` — auth Supabase + cuota. Ya tiene `activar_plan`, `descontar_query`, `obtener_usuario`.
  Modo BYPASS si faltan `SUPABASE_*`.
- `supabase_schema.sql` — pegar en Supabase SQL Editor. Tabla `usuarios` + funciones.
- `frontend/src/App.jsx` — UI principal (chat, voz). Aquí va el aviso legal y el header de cuota.
- `frontend/src/api.js` — cliente del backend. Aquí va el JWT real (hoy `'dev'`).
- `frontend/src/main.jsx` — entry. SW ya registrado.
- `frontend/public/manifest.json` + `sw.js` — PWA.
- `tts_client.py` — genera mp3 en `data/cache_audio/`. Relevante para persistencia en Railway.
- `cache_db.py` — SQLite del cache. Relevante para persistencia en Railway.
- `docs/RED_DE_SEGURIDAD.md` — guardián del cerebro (CONGELADO 30/30).
- `docs/ROADMAP_PRODUCCION.md` — roadmap previo (este documento lo actualiza/reemplaza para la
  fase de integración).
- `.env` — secretos LOCALES (ignorado por git). Aquí van las llaves de Supabase/MercadoPago en dev.

---

## 7. PRIMER MENSAJE SUGERIDO PARA LA SESIÓN NUEVA (cópialo tal cual)

> Lee `docs/PLAN_PRODUCCION_SONNET.md` y `AGENTS.md` completos antes de actuar. Vamos a ejecutar
> ese plan de producción. El cerebro RAG está CONGELADO (certificado 30/30, no se toca). Eres
> Sonnet, cuidamos presupuesto. Empieza por la FASE 0 (verificar que la base levanta, $0) y dame
> UN comando de una línea para correr. No avances de fase sin mi OK. Recuerda: nada de bloques
> shell con comentarios; siempre script + un comando.
