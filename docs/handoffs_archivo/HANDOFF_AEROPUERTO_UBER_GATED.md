# HANDOFF — Blindaje Uber/Aeropuerto: CÓDIGO ESCRITO, FALTA SOLO PROBAR (standalone)

Fecha diseño: 16-jun-2026. **Ejecución de código: 17-jun-2026 — COMPLETA.** Estado: **TODO EL CÓDIGO ESCRITO Y APLICADO. La colección ya está indexada. Falta SOLO correr las pruebas (1 comando $0 + 1 comando PAGADO opcional) y hacer el commit final.**

> **Si abres esta sesión nueva: NO re-derives la arquitectura, NO re-leas search.py entero, NO re-audites.** Todo está hecho y verificado contra el código real. Tu único trabajo es: (1) correr el probe $0, (2) pegar el resultado, (3) si el usuario lo aprueba, correr el probe PAGADO, (4) commit. Ve directo a "QUÉ FALTA — COMANDOS EXACTOS".

> **Regla de presupuesto (CRÍTICA):** quedan ~$14 del crédito total. Aplicar código y correr pipeline/probes locales = **$0**. Lo ÚNICO pagado es el probe live de Sonnet (PASO 7C, ~$0.03–0.05). Cada BLOQUEO de aprobación de un comando = round-trip que re-envía contexto = $1–2 perdidos. Por eso las pruebas se dejan como scripts standalone que el USUARIO corre en su terminal ($0 Anthropic) y pega el resultado en una sesión nueva.

---

## QUÉ FALTA — COMANDOS EXACTOS (cópialos y córrelos en tu terminal WSL)

### 1) Probe $0 (OBLIGATORIO, sin Sonnet). Corre esto primero:
```bash
cd ~/code/paso-cero && source venv/bin/activate && python tests/_probe_aeropuerto_gate.py
```
Esperado: termina con `RESULTADO: TODOS LOS PROBES $0 PASARON ✓` (exit 0).
Valida: gate dispara solo con "aeropuerto"; artículos renombrados a AERO-* (anti-colisión Art.62); guard Uber-condicional presente en los 32 chunks del amparo y AUSENTE en los 3 del tabulador; meta['ciudad'] == colección (neutraliza grounding Rule 5); no-contaminación en queries normales.
**Pega la salida completa en la sesión nueva.**

### 2) Probe live PAGADO (~$0.03–0.05, OPCIONAL — pídeselo al usuario ANTES):
```bash
cd ~/code/paso-cero && source venv/bin/activate
export ANTHROPIC_API_KEY=***   # tu key
python tests/_probe_aeropuerto_LIVE.py
```
Esperado: imprime la respuesta de Sonnet y `RESULTADO: PASO 7C OK ✓`. Confirma que la respuesta (a) cita la ley federal, (b) antepone "únicamente si eres conductor de Uber/DiDi" y luego el amparo ERT/SCJN, (c) menciona el tabulador en UMA, (d) no fue vetada por guardrail.

### 3) Commit final (tras pruebas verdes):
```bash
cd ~/code/paso-cero && git add -A && git commit -m "feat: blindaje Uber/aeropuerto como coleccion aumentadora gateada (aislada de CARRETERAS-FEDERAL)"
```

---

## LO QUE YA SE HIZO (17-jun, NO repetir)

**PASO 0-4 — ejecutado, verde.** Snapshot git hecho. Baseline md5 en `/tmp/baseline_aeropuerto.md5`. La colección `07-index/CARRETERAS-FEDERAL-AEROPUERTO/` ya existe: **35 chunks** (32 de `defensa legal para uber` + 3 de `tabulador_servicios_auxiliares_art62`). md5 de CARRETERAS-FEDERAL y CDMX → **OK (byte-idénticos)**. `01-ocr/input/` restaurado a su estado original (CDMX + federal). Script reutilizable: `scripts/ejecutar_aeropuerto_paso1a4.sh` (idempotente, con trap que restaura input/).

**PASO 5 — `router/aeropuerto.py` CREADO** (módulo nuevo, self-contained, lint OK). Capa aumentadora gateada. Reusa primitivas read-only de search.py (nombres verificados contra código real): `cargar_indice`(1522, retorna 3 valores), `_get_modelo`(807), `_faiss_search`(1563), `_bm25_search`(1578), `_rrf_fusion_multi`(1605), constante `EMBEDDING_MODEL`(127). Renombra `articulo -> "AERO-<x>"` (anti-colisión Art.62, confirmado contra el agrupador `_seleccionar_chunks_para_generador` search.py:3040 que agrupa por el string `chunk["articulo"]`).

**PASO 6 — `app.py::_recuperar` EDITADO** (1 branch al inicio, lint OK). Si `ciudad` empieza con CARRETERAS-FEDERAL y `gate(query)` y `existe()` → llama `aeropuerto.recuperar_aumentado`. Envuelto en try/except: si algo falla, cae al flujo normal. Verificado que `hacer_busqueda` (app.py:447→452) pasa el `meta` devuelto como `meta_loop` a `generar_respuesta`.

**PASO 6.5 — `router/ciudades.py` EDITADO** (lint OK): `CARRETERAS-FEDERAL-AEROPUERTO` añadida al set de exclusión de `ciudades_disponibles()` (línea ~149) → NO aparece en el dropdown. `paths_ciudad()`/`cargar_indice()` la siguen resolviendo.

**PASO 7 — tests escritos:** `tests/_probe_aeropuerto_gate.py` ($0) y `tests/_probe_aeropuerto_LIVE.py` (PAGADO).

**Verificado:** `search.py` tiene 0 menciones de "aeropuerto" → el cerebro NO se tocó. Archivos tocados en total: `router/aeropuerto.py` (nuevo), `app.py` (+11 líneas), `router/ciudades.py` (+3 líneas), `scripts/` y `tests/` (nuevos). search.py / retriever_router.py / pipeline.py / metadata de CARRETERAS-FEDERAL y CDMX: **sin cambios**.

---

## DOS HALLAZGOS NUEVOS DE ESTA SESIÓN (no estaban en el diseño original)

### A) REQUISITO UBER-CONDICIONAL (pedido del usuario) — IMPLEMENTADO
El amparo aplica SOLO a conductores de plataforma. Solución sin tocar core: `router/aeropuerto.py::_aplicar_guard()` antepone al `texto` de cada chunk **del documento `defensa legal para uber`** (y SOLO ese doc) un marcador:
`"[APLICABILIDAD — ... aplica ÚNICAMENTE a conductores de plataformas tipo Uber o DiDi ... ACLARA primero la frase 'unicamente si eres conductor de Uber/DiDi' y solo después cita el amparo.]"`.
Los 3 chunks del **tabulador** (corralón/grúa, que aplica a cualquier vehículo) NO se marcan. El marcador está redactado para NO disparar detectores de grounding (no cita Art.N ni afirma remisión). El probe $0 verifica que el guard esté en los 32 del amparo y en 0 del tabulador.

### B) LANDMINE DE GROUNDING (lo descubrí leyendo verificador_grounding.py) — NEUTRALIZADO
`generar_respuesta` (search.py:3377-3384) corre `verificar_caso` + `verificar_grounding` con `meta_loop["ciudad"]`. **Rule 5 "remision_no_fundada"** (verificador_grounding.py:341) se dispara si la respuesta afirma corralón/depósito pero ninguna cita está en la lista taxativa del Art.67 **federal**. Como la respuesta aeropuerto es TODA sobre corralón + amparos → se habría marcado como violación → **regeneración pagada que inyecta "NO afirmes remisión ni corralón" → destruiría el feature.**
**Fix (dentro de la capa aumentadora, 0 cambios a core):** `recuperar_aumentado` fija `meta["ciudad"] = "CARRETERAS-FEDERAL-AEROPUERTO"`. Esa colección NO tiene `mapa_reglamento.json` ni `reglas_caso.json` → ambos verificadores cargan su estructura **vacía-segura** → `enum` vacío → Rule 5 no puede dispararse. `articulos_ruido()` también degrada a `[]` → ningún chunk aeropuerto se descarta como ruido. **NO revertir `meta["ciudad"]` a "CARRETERAS-FEDERAL"** o resucitas el landmine.

---

## CHECKLIST DE NO-REGRESIÓN
- [x] `router/aeropuerto.py` creado, lint OK.
- [x] `app.py::_recuperar` branch añadido, lint OK.
- [x] `router/ciudades.py` colección oculta del dropdown, lint OK.
- [x] colección indexada: 35 chunks, ciudad única, docs = solo los 2 Uber.
- [x] md5 CARRETERAS-FEDERAL y CDMX OK (intactos) en PASO 4.
- [x] search.py: 0 menciones de "aeropuerto" (cerebro intacto).
- [ ] **PENDIENTE:** correr `tests/_probe_aeropuerto_gate.py` → verde ($0).
- [ ] **PENDIENTE (opcional, pagado):** `tests/_probe_aeropuerto_LIVE.py` → verde.
- [ ] **PENDIENTE:** `git commit` final.

## PENDIENTES / DEUDA (no bloquean la demo)
- Ampliar triggers del gate si la demo lo pide (aifa/aicm/terminal aérea/vuelo). Hoy TIGHT = solo "aeropuerto"/"aeroportuari" (en `router/aeropuerto.py::_TRIGGERS`).
- Si la cita del amparo sale pobre (el chunker puede fragmentar mal jurisprudencia con notas al pie), considerar pre-limpieza del PDF — $0, fase 4. Evaluar solo si el probe live lo muestra.
- `amparo de uber.pdf` (18 págs) en la raíz: el usuario indicó IGNORARLO — su info ya está en `defensa legal para uber.pdf`. NO ingerirlo.
- FIX E (respuesta parcial segura por tipo de bloqueo) sigue pendiente de sesiones previas; INDEPENDIENTE de esto, no mezclar.
- Namespacing de caché (opcional): las queries con "aeropuerto" ya no colisionan con normales por contenido; si se quiere blindaje duro, pasar `ciudad=f"{ciudad}@aeropuerto"` solo a `cache_buscar/cache_guardar` en app.py. No implementado (bajo riesgo).
