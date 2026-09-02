# HANDOFF LABORAL/MVP 2026-09-02_24 — Higiene git pre-deploy + FIX leak selector -JURISPRUDENCIA (committeado y verificado $0)

Fecha: 2026-09-02
Track: UI/UX MVP — continúa _23 (plan MVP 3 pestañas por túnel)
Cadena: _23 (plan MVP) → **_24 (este: commits pendientes cerrados + fix selector + decisiones Railway pendientes)**

⚠️ ARRANQUE DE SESIÓN:
- Cargar skills `paso-cero-corpus-pipeline` + `paso-cero-handoff-protocol`.
- Este (_24) es el N más alto. Todo lo verificado aquí tiene evidencia verbatim en §3; no re-correr.
- CLI: bloques shell con `;`/`#`/paréntesis/regex disparan blocklist → script .py + UN comando.
- PITFALL aprendido: comillas DOBLES en mensajes de commit → el shell expande `$0`. Usar comillas simples.

═══════════════════════════════════════════════════════════════════════════════
## 0. OBJETIVO DE ESTA SESIÓN (lo pidió el usuario)
═══════════════════════════════════════════════════════════════════════════════
"Revisar los commits que no se han hecho, qué se debe commitear sin afectar en nada
lo ya construido." Además el usuario decidió: Railway (NO túnel) para tener URL estable
sin compu prendida; Supabase propia OK; congelar/borrar vial OK si no interfiere.
El MVP será despliegue SEPARADO del vial: repo nuevo + servicio Railway nuevo.
Los 19 commits locales NO se empujan a abogado-vial (vial queda congelado en su deploy).

═══════════════════════════════════════════════════════════════════════════════
## 1. LO QUE SE HIZO
═══════════════════════════════════════════════════════════════════════════════
### 1.1 Tres commits nuevos (master local, ya eran 16 sin empujar → ahora 19):
- 416cf55 fix fiscal P1: poda de FUENTE numérica huérfana en grounding clave-aware
  (search.py + 2 probes P1). Era el único código de runtime sin committear. Probe
  re-corrido EN ESTA SESIÓN antes de commitear (§3.1).
- 4dfdff1 docs fiscal: handoffs _8.._12 + batería palanca2 + reporte (track FISCAL cerrado).
- 198863a fix(selector): leak de *-JURISPRUDENCIA en /ciudades anónimo (§2).

### 1.2 FIX descubierto esta sesión: leak de jurisprudencia en el selector público
- SÍNTOMA: GET /ciudades anónimo devolvía CONSUMIDOR-JURISPRUDENCIA y
  CORPORATIVO-JURISPRUDENCIA como ramas seleccionables.
- CAUSA: router/ciudades.py::SIEMPRE_EXCLUIDAS solo tenía COMEX/FISCAL-SAT-JURISPRUDENCIA;
  las 3 jurisprudencias del track _21 (CORPORATIVO/LABORAL/CONSUMIDOR) se montaron SIN
  agregarse ahí. El handoff _23 asumía que estaban excluidas (§1.2 del _23 — INCORRECTO).
- FIX: agregar las 3 a SIEMPRE_EXCLUIDAS (mismo régimen, 3 líneas).
- IMPACTO EN VIAL DESPLEGADO: NINGUNO — esas carpetas no existen en el deploy de vial
  (solo existen en los commits locales). El leak solo se habría materializado en el MVP.
- Pitfall registrado en skill paso-cero-corpus-pipeline.

### 1.3 Inventario Railway (pre-deploy, solo lectura)
- Ya existe Dockerfile funcional (python:3.12-slim, torch CPU, modelo pre-descargado en
  build, CMD uvicorn api:app port $PORT). requirements-prod.txt completo (faiss-cpu,
  rank-bm25 incluidos). .dockerignore excluye venv/tests/docs/md.
- Peso total trackeado git: 0.6 GB. Archivo más grande: 37 MB (< límite GitHub 100 MB).
- frontend/dist YA está trackeado (9 archivos) → el frontend se sirve desde el mismo FastAPI.
- railway CLI instalado pero NO autenticado (`railway whoami` → Unauthorized).
- gh CLI autenticado como Leonardo1387 (scopes: repo, workflow).
- NO existe Dockerfile/railway.json/Procfile aparte: Railway usa el Dockerfile de la raíz.

═══════════════════════════════════════════════════════════════════════════════
## 2. ESTADO GIT
═══════════════════════════════════════════════════════════════════════════════
master local: 19 commits AHEAD de origin/master (abogado-vial), NINGUNO empujado.
Últimos 3: 416cf55, 4dfdff1, 198863a (mensajes completos con `git log -3 --format=%B`).
Untracked restante: 01-ocr/_parqueo_pre_corporativo_20260901_124412/ (105 MB, parking
temporal pre-indexación; NO commitear, NO es código ni runtime).
Árbol de trabajo limpio salvo ese parking.

PLAN DE PUSH (pendiente de OK del usuario):
- Crear repo PRIVADO nuevo (gh repo create paso-cero-mvp --private --source=. --push)
  → Railway servicio nuevo desde ese repo → URL estable propia.
- NO tocar abogado-vial en GitHub → vial congelado byte-idéntico en Railway.
- Supabase: misma cuenta/proyecto; tester se registra con su email; gate por env
  MVP_BETA_EMAILS (patrón propuesto en _23 PASO 1, aún NO implementado).

═══════════════════════════════════════════════════════════════════════════════
## 3. EVIDENCIA DE PROBES (VERBATIM) — AGENTS.md #6
═══════════════════════════════════════════════════════════════════════════════
### 3.1 [$0] Fix P1 re-validado EN ESTA SESIÓN antes de commitear
COMANDO: ./venv/bin/python tests/probe_p1_fix_poda_fuente.py
SALIDA (esencial):
  chunks reconstruidos: 10/10
  tesis en pool: 2 | claves: ['1a./J. 75/2025 (11a.)', 'VI.1o.A.46 A (10a.)']
  grounded: True | metodo: clave_aware_local | fuente_podada: True
  razon: grounded por criterio jurisprudencial: clave(s) de tesis del pool citadas
         ['1a./J. 75/2025 (11a.)'] | FUENTE numérica huérfana podada (P1)
  --- LÍNEAS FUENTE tras poda ---
  FUENTE (criterio jurisprudencial): 1a./J. 75/2025 (11a.)
  C) '80' fuera de la línea FUENTE : True
  D) tesis 1a./J. 75/2025 sobrevive: True
  A) grounded=True (no re-bloquea)         : True
  B) fuente_podada=True + saneada!=None    : True
  E) FUENTE con art en-contexto NO se poda : True
  F) respuesta sin FUENTE intacta          : True
  VEREDICTO: TODO OK — fix P1 valida

### 3.2 [$0] Gate vial intacto tras los commits
COMANDO: ./venv/bin/python tests/probe_juris_retrieval.py
SALIDA (esencial):
  [OK] CDMX/GUADALAJARA/MONTERREY: _recuperar_tesis_juris -> 0 (esperado 0)
  [OK] COMEX: ley=True (8 chunks) | tesis=True (6 tesis)
  [OK] FISCAL-SAT: ley=True (8 chunks) | tesis=True (6 tesis)
  [OK] CONSUMIDOR: ley=True (8 chunks) | tesis=True (6 tesis)
  GATE vial intacto : OK | Retrieval mixto : OK | >>> TODO OK

### 3.3 [$0] FIX del leak verificado AD-HOC (script /tmp/hermes-verify_ciudades_leak.py,
NO es la suite; verificación enfocada al cambio, corrida 2 veces — pre y post limpieza
del comentario; salida del estado final committeado):
COMANDO: ./venv/bin/python /tmp/hermes-verify_ciudades_leak.py
SALIDA (verbatim):
  anon : ['CDMX', 'CARRETERAS-FEDERAL', 'CONSTITUCION', 'CUERNAVACA', 'FISCAL-SAT-POC', 'GUADALAJARA', 'MONTERREY', 'ZAPOPAN']
  admin: ['CDMX', 'CARRETERAS-FEDERAL', 'COMEX', 'CONSTITUCION', 'CONSUMIDOR', 'CORPORATIVO', 'CUERNAVACA', 'FISCAL-SAT', 'FISCAL-SAT-POC', 'GUADALAJARA', 'LABORAL', 'MONTERREY', 'ZAPOPAN']
    [OK] anon: sin *-JURISPRUDENCIA
    [OK] anon: sin ramas SOLO_ADMIN
    [OK] anon: CDMX presente
    [OK] anon: CONSTITUCION presente (no-regresion vial)
    [OK] anon: CARRETERAS-FEDERAL presente (no-regresion vial)
    [OK] admin: 5 ramas escudo visibles
    [OK] admin: sin *-JURISPRUDENCIA
  VEREDICTO: TODO OK — fix valida, vial intacto

### 3.4 [$0] API arranca limpia con lo committeado
COMANDO: ./venv/bin/uvicorn api:app --host 127.0.0.1 --port 8000 (luego curl)
SALIDA (esencial):
  [api] startup: modelo de embeddings precargado OK
  [api] startup: precalentado CARRETERAS-FEDERAL-B2B (817 regs) / CARRETERAS-FEDERAL (672) / CDMX (598)
  GET /healthz → {"status":"ok"} (HTTP 200)
  GET /ciudades → 200 (pre-fix mostraba el leak; post-fix el probe 3.3 confirma cierre)

═══════════════════════════════════════════════════════════════════════════════
## 4. SIGUIENTE ACCIÓN (decisiones pendientes del usuario)
═══════════════════════════════════════════════════════════════════════════════
1. Railway login: `railway login` en terminal del usuario, o token desde
   railway.com → Account Settings → Tokens → pasarlo al agente.
2. OK para crear repo PRIVADO paso-cero-mvp y empujar los 19 commits (0.6 GB).
3. Vars de entorno del servicio nuevo: ANTHROPIC_API_KEY (vía OpenRouter,
   ANTHROPIC_BASE_URL=https://openrouter.ai/api — ver memoria), SUPABASE_URL/KEY,
   MVP_BETA_EMAILS. MercadoPago/OpenAI NO son necesarias para el MVP (herencia vial).
Después del deploy: PASO 1 del _23 (pestaña 1: gate MVP_BETA_EMAILS en ciudades.py +
App.jsx 3 pestañas). El gate requiere probe $0 de no-regresión ANTES de commitear
(ciudades.py es código compartido — regla AGENTS.md #1).

¿GASTA? Esta sesión: $0 (probes sin API, commits, inventario).

FIN _24.
