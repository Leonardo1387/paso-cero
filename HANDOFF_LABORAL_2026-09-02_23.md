# HANDOFF LABORAL/MVP 2026-09-02_23 — Track NUEVO: plataforma MVP 3 pestañas (RAG + DOF + jurisprudencia) por túnel, sin dominio

Fecha: 2026-09-02
Track: UI/UX MVP — nace del cierre de _22 (eval jurisprudencia 9/9 verde)
Cadena: _21 (3 índices JURISPRUDENCIA) → _22 (F5 9/9 verde, track cerrado) → **_23 (este: plan MVP)**

⚠️ ARRANQUE DE SESIÓN:
- Cargar skills `paso-cero-corpus-pipeline` + `paso-cero-handoff-protocol`.
- Este (_23) es el N más alto. Lo técnico del _22 está VERIFICADO (evidencia en _22 §4); no re-correr.
- CLI: bloques shell con `;`/`#`/paréntesis/regex disparan blocklist → script .py + UN comando.
- search.py ACUMULA 3 hunks sin committear del track FISCAL (P1-FIX): NO tocar; verificar git diff antes de commitear.

═══════════════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════════════
NUEVO MVP (distinto de abogado vial; NO comparten aplicación): plataforma legal
multi-rama en línea para 10-12 testers durante 1-2 meses, sin invertir en dominio,
desplegada por TÚNEL desde la máquina del usuario (opción B elegida por el usuario).
Tres pestañas:
  1. Agente RAG: cuadro de consulta + selector (tabulador) de rama del derecho.
  2. DOF diario: dashboard con recuadros por rama → click → publicaciones del DOF
     de esa rama, con link directo a la publicación y resumen en bullets.
  3. Buscador de jurisprudencia: dashboard por rama → click → buscador de tesis.
Mientras tanto se siguen agregando índices FAISS de más ramas.
El agente RAG y la integración de jurisprudencia YA EXISTEN (backend listo); el
trabajo es UI/UX + exponer ramas + 2 endpoints nuevos + túnel.

Estado del sistema de fondo (evidencia _22): FISCAL 10/10, LABORAL 10/10, COMEX
verde (1 miss conocido CMX2), JURISPRUDENCIA 3 ramas 9/9 ($0.1884). VIAL intacto.

═══════════════════════════════════════════════════════════════════════════════
## 1. LO QUE SE VERIFICÓ ESTA SESIÓN (inventario $0 para dimensionar el MVP)
═══════════════════════════════════════════════════════════════════════════════
1.1 API actual (api.py FastAPI, ya corre en Railway para abogado vial):
  - POST /consulta y /consulta/stream (el agente RAG completo con filtro_ciudad).
  - GET /ciudades: puebla el selector dinámicamente desde 07-index/ (rama nueva
    = soltar carpeta, cero código). /healthz /salud /metricas /admin/logs, auth
    Supabase, pagos MercadoPago (herencia vial).
  - Frontend: frontend/src tiene SOLO App.jsx + main.jsx + PlanesModal.jsx (build
    en frontend/dist, servido por el mismo FastAPI). Rediseño = tocar App.jsx.

1.2 router/ciudades.py::ciudades_disponibles (LEER ANTES DE PROGRAMAR PESTAÑA 1):
  - Las 5 ramas nuevas están en SOLO_ADMIN = {"CONSUMIDOR","LABORAL","FISCAL-SAT",
    "COMEX","CORPORATIVO"} → solo las ve leonardo@convrsations.ai. Para el MVP hay
    que exponerlas a testers (ver §2 PASO 1).
  - SIEMPRE_EXCLUIDAS incluye los índices -JURISPRUDENCIA (bien: se inyectan
    automático en su rama-ley; NO van al selector del agente). Para la pestaña 3
    se usa otra vía: search._recuperar_tesis_juris(rama, query) directo.

1.3 dof-pipeline (~/code/dof-pipeline): E1-E3 funcionando SOLO para COMEX.
  data/dof/clasificado tiene 2 archivos (2026-07-08, 2026-07-27); config/ tiene
  solo reglas_comex.json. Falta: taxonomía+reglas para las otras 4 ramas, E4
  embeddings y E6 newsletter (ver skill dof-monitor-pipeline).

1.4 Tamaños (para hosting/túnel): 07-index activos ~513 MB; repo 8.4 GB sin .git
  (OCR/corpus); .git 452 MB. Con túnel desde la máquina esto NO importa (disco local).
  requirements-prod.txt YA incluye faiss-cpu==1.13.2 y rank-bm25.

1.5 TÚNEL (decisión del usuario: "si cualquier persona entra con 1-2 clicks"):
  SÍ entra con 1 click: es una URL https pública; el navegador del tester no
  instala nada. Opciones $0:
  - cloudflared quick tunnel: `cloudflared tunnel --url http://localhost:8000`
    → URL aleatoria *.trycloudflare.com. CERO setup. DEFECTO: la URL cambia cada
    vez que se reinicia el túnel (link roto para testers).
  - Para link ESTABLE sin dominio (recomendado para 1-2 meses de prueba):
    · ngrok free: 1 dominio estático gratis por cuenta (signup obligatorio).
    · Tailscale Funnel: URL estable *.ts.net gratis (cuenta gratis), público sin
      que el tester instale nada.
  Arrancar en quick tunnel para probar HOY y elegir el estable para los testers.
  WSL: el túnel corre dentro de WSL apuntando a localhost:8000 (uvicorn api:app).

═══════════════════════════════════════════════════════════════════════════════
## 2. SIGUIENTE ACCIÓN — orden de construcción (lo pidió el usuario)
═══════════════════════════════════════════════════════════════════════════════
ORDEN ELEGIDO: PESTAÑA 1 → PESTAÑA 3 → PESTAÑA 2.
Razón: la 1 es lo que los testers usarán 80% del tiempo y su backend ya existe;
la 3 es chica (índices y función de búsqueda ya existen, solo falta endpoint+UI)
y tiene alto impacto para abogados; la 2 es la más grande (hay que extender el
clasificador del DOF a 5 ramas + dashboard + resúmenes) y su valor depende de la
frescura de los datos diarios.

### PASO 0 — Arranque local + túnel ($0)
1. En ~/code/paso-cero: `venv/bin/uvicorn api:app --host 0.0.0.0 --port 8000`
   (carga .env con la key Anthropic vía OpenRouter).
2. Verificar en navegador local: http://localhost:8000 (frontend) y /healthz.
3. Instalar cloudflared en WSL (binario suelto, no apt) y quick tunnel.
4. Una consulta real por el navegador vía URL pública → smoke test 1 click.

### PASO 1 — PESTAÑA 1: agente RAG + selector de rama (backend casi listo)
- BACKEND: router/ciudades.py — exponer las 5 ramas a beta-testers. Patrón
  propuesto (gateado, vial byte-idéntico): env `MVP_BETA_EMAILS` (lista de emails
  Supabase de los 10-12 testers); en ciudades_disponibles: si email en la lista,
  tratar SOLO_ADMIN como visibles. Sin env = comportamiento actual exacto.
  OJO: ciudades.py es código COMPARTIDO con vial; el cambio gateado es seguro
  (default = lista vacía), pero verificar con probe $0 antes de commitear.
- AUTH: decidir UX de testers — (a) signup Supabase normal (más fricción), o
  (b) modo beta con código de acceso simple en el frontend. Revisar App.jsx primero.
- FRONTEND (App.jsx): layout de 3 pestañas (tabs): "Consultas" | "DOF" |
  "Jurisprudencia". Pestaña 1 = cuadro de consulta + tabulador de rama (poblar
  desde /ciudades) + render de respuesta (ya existe en el App actual, refinar
  diseño/UX: tipografía, espaciado, dark/light, mobile-friendly).
- Streamlit app.py (:8501) sigue existiendo como referencia de funcionalidad;
  el MVP online es FastAPI+React, NO Streamlit.

### PASO 2 — PESTAÑA 3: buscador de jurisprudencia (el más chico)
- BACKEND: endpoint nuevo GET /tesis?rama=X&q=... en api.py que llame
  search._recuperar_tesis_juris(rama, q) (YA EXISTE, embeddings locales $0, sin
  API). Devolver: clave, órgano, época, rubro, texto/criterio.
- FRONTEND: dashboard de recuadros (5 ramas con jurisprudencia: COMEX, FISCAL-SAT,
  CORPORATIVO, LABORAL, CONSUMIDOR) → click → buscador con cards de tesis.

### PASO 3 — PESTAÑA 2: DOF por rama (el más grande)
- dof-pipeline: extender clasificador de COMEX a las 5 ramas (config/reglas_<rama>.json
  con keywords/taxonomía por rama; Haiku solo para dudosos — ya aprobado).
- Almacenar clasificado por rama+fecha en JSON legible por la API de paso-cero
  (endpoint nuevo GET /dof?rama=X → publicaciones con título, fecha, link DOF).
- Resumen bullets: Haiku por publicación relevante (costo ~céntimos/día).
- FRONTEND: dashboard de recuadros por rama → click → lista de publicaciones
  con botones: "Ver en DOF" (link) y "Resumen" (bullets).

### PASO 4 — Gates de calidad ANTES de abrir a los 12 testers (pedir OK, gastan)
- tests/harness_produccion.py --si (12 viales, ~$0.48): obligatorio si el cambio
  toca código compartido (ciudades.py LO es) — AGENTS.md #1.
- F5 base pendientes: CORPORATIVO (script ya existe, ~$0.15) y CONSUMIDOR base
  (~$0.15-0.20). Opcionales para el MVP de testers; necesarias para "producción"
  formal.

¿GASTA? PASO 0-3: $0 (código local, retrieval local; Haiku del DOF solo cuando la
pestaña 2 opere, céntimos/día). PASO 4: ~$0.75 total, pedir OK.

═══════════════════════════════════════════════════════════════════════════════
## 3. CÓMO VERIFICAR SIN GASTAR (heredado del _22, sigue verde)
═══════════════════════════════════════════════════════════════════════════════
./venv/bin/python tests/probe_casos_20260901.py        # 11 HIT / 1 MISS (CMX2 preexistente)
./venv/bin/python tests/probe_juris_ramas_nuevas.py    # TODO OK
./venv/bin/python tests/probe_juris_retrieval.py       # gate vial intacto + mixto OK
./venv/bin/python tests/probe_juris_filtro_laboral.py  # FIX #25 sin regresión
./venv/bin/python tests/probe_corporativo_sanidad.py   # 15/15
El eval pagado (_eval_juris_3ramas_f5.py, 9/9 verde) NO se re-corre sin OK.
Para el PASO 1: probe $0 nuevo que llame ciudades_disponibles(es_admin=False) con
y sin MVP_BETA_EMAILS y verifique que la lista anónima NO cambia (no-regresión vial).

═══════════════════════════════════════════════════════════════════════════════
## 4. EVIDENCIA
═══════════════════════════════════════════════════════════════════════════════
Este handoff es de PLAN (no ejecuta nada que requiera evidencia verbatim nueva).
La evidencia del estado del sistema (eval 9/9, probes) está embebida en
HANDOFF_LABORAL_2026-09-02_22.md §4 (regla AGENTS.md #6 cumplida allá).
Verificaciones $0 de esta sesión (inventario): git ls-files 07-index (108 archivos
trackeados incl. los 15 de las 3 JURISPRUDENCIA), du -sh 07-index (~513M activos),
grep de SOLO_ADMIN en router/ciudades.py, ls frontend/src (3 archivos), ls de
data/dof/clasificado (2 archivos, solo COMEX).

═══════════════════════════════════════════════════════════════════════════════
## 5. ESTADO GIT
═══════════════════════════════════════════════════════════════════════════════
Commits de la sesión 2026-09-02 (master, 16 commits locales SIN empujar a origin):
  ea3fa40 feat(juris): eval F5 jurisprudencia 3 ramas 9/9 verde ($0.1884)
  0ae8e40 docs(juris): handoff _22
  (este _23 se commitea aparte)
Sin committear (track FISCAL, NO tocar): M scripts/_bateria_palanca2_fiscal.py,
  M tests/reporte_palanca2_fiscal.txt, M search.py (3 hunks P1-FIX),
  ?? HANDOFF_FISCAL_2026-08-12_{8..12}.md, ?? tests/probe_p1_*.py
NOTA DEPLOY: producción Railway se construye desde GitHub (Leonardo1387/abogado-vial);
los 16 commits locales no están allá. Para el MVP por túnel esto NO importa (corre
local), pero si algún día se quiere el MVP en Railway, hay push pendiente.

═══════════════════════════════════════════════════════════════════════════════
## 6. PITFALLS PARA EL MVP (aprendidos/verificados esta sesión)
═══════════════════════════════════════════════════════════════════════════════
1. Las ramas nuevas NO aparecen en el selector público por diseño (SOLO_ADMIN):
   la pestaña 1 requiere el gate de testers, no es un bug.
2. Los índices -JURISPRUDENCIA NO deben ir al selector del agente (ya están en
   SIEMPRE_EXCLUIDAS): la pestaña 3 usa _recuperar_tesis_juris directo.
3. Quick tunnel = URL efímera: para 1-2 meses de testers conviene ngrok static o
   Tailscale Funnel (ambos $0, link estable, sin dominio).
4. ciudades.py es código compartido con el carril vial: cualquier cambio necesita
   el probe $0 de no-regresión (lista anónima byte-idéntica) + eventual harness vial.
5. El frontend es un solo App.jsx: el rediseño de las 3 pestañas es un refactor
   de UN archivo (+ componentes nuevos si se desea), sin router complejo.
6. Auth de testers: decidir ANTES de programar (signup Supabase vs código beta);
   afecta el flujo de es_admin/es_b2b en /ciudades.
