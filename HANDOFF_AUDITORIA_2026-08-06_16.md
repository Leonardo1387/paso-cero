# HANDOFF_AUDITORIA_2026-08-06_16 — PARAR DE PARCHAR. Auditar estructura del corpus raw + FAISS ANTES de tocar nada. El problema no es el guardrail: es que indexamos IDs heterogéneos (romanos / numerales / punteados) sin un modelo de datos común.

> Para retomar: abre sesión NUEVA desde cero y di **"lee HANDOFF_AUDITORIA_2026-08-06_16 y ejecuta la FASE 0 de auditoría, SIN gastar y SIN tocar código"**.
> Este documento es autocontenido y es una ORDEN DE CAMBIO DE RUMBO dada explícitamente por el usuario el 2026-08-06.

---

## 0. LEE ESTO PRIMERO (contexto humano — no es opcional)

El usuario está **decepcionado y molesto**, con razón. Lo que exige, en sus palabras:

1. **"Un sistema que de 10 queries 5 falle es un sistema completamente reprobado."** No celebrar "7/10 veredicto" como victoria. El estándar es que el sistema responda fundado, no que decline honestamente. Declinar bien es piso, no techo.
2. **"Lo de los IDs punteados… ya habíamos pasado por ahí."** Que un mismo problema estructural reaparezca sesión tras sesión es la prueba de que hay **"una porquería de cantidad de textos, archivos y notas que no sirven para nada"** y que NO estamos atacando la raíz. Ya pidió esta auditoría en sesiones anteriores y no se hizo.
3. **La raíz que él ya diagnosticó (y que hay que respetar):** hay que **crear un plan con base en la ESTRUCTURA DEL DOCUMENTO RAW.** Algunos artículos vienen en **números romanos**, otros en **numerales**, otros en **IDs punteados** (ej. "Regla 2.5.1", "RGCE-7.1.2", "RMF-2.7.7.2.1"). No existe un modelo de datos común → cada rama/formato genera un parche nuevo (la familia R1, R1b…R1g es exactamente esa deuda acumulada). El guardrail clave-aware, el R1d/e/f, todo eso son curitas sobre la misma herida.
4. **COSTO:** la ventana de contexto es enorme y cada acción (incluso una respuesta) cuesta ~200k tokens. **Las sesiones largas con muchas herramientas le salen carísimas.** Por eso: la próxima sesión debe ser **de auditoría pura, $0, sin exploración a lo bruto.** Leer lo mínimo indispensable, con objetivo quirúrgico.
5. **NO guardar en memoria** — está llena y desperdicia turnos en loops de "no se pudo guardar".
6. Este handoff se generó **sin revisar ni verificar nada** por orden explícita del usuario, para no gastar más en esta sesión. Cualquier dato aquí que dependa de rutas/números exactos debe **confirmarse en la FASE 0**, no asumirse.

**Regla de oro para la próxima sesión:** diagnóstico primero, en papel, $0. NADA de reindexar, NADA de correr baterías, NADA de editar código hasta que el usuario apruebe un PLAN escrito basado en la auditoría. El pecado de esta sesión fue actuar (gastar ~$0.46 en 3 corridas Sonnet) antes de entender la estructura.

---

## 1. QUÉ SE HIZO EN ESTA SESIÓN (para no repetirlo ni deshacerlo por error)

Se ejecutó el HANDOFF_EVAL_2026-08-06_15 (guardrail ciego a jurisprudencia). Resultado:

- **Diagnóstico confirmado:** `validar_groundedness` (search.py ~L5013) es 100% numérico-céntrico: cosecha `art N` (enteros) de la respuesta y exige intersección con artículos numéricos del contexto. Las tesis guardan su identidad en el campo `clave` (ej. `1a./J. 174/2025 (11a.)`), nunca un entero → ceguera estructural.
- **Fix aplicado (R1g, permit-only), YA COMMITEADO en `860e736`:**
  - `router/legal_ids.py`: nueva función `claves_citadas_en_pool(respuesta, claves_pool)` — match verbatim normalizado de claves de tesis del pool citadas en la respuesta. + 3 casos de autotest.
  - `search.py::validar_groundedness` (~L5278): rama gated a `ciudad in (COMEX, FISCAL-SAT)` que marca grounded-por-criterio (`metodo="clave_aware_local"`) cuando la respuesta cita una clave del pool.
  - `docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md`: sección "R1g" documentando el bug/causa/fix.
  - El commit también arrastró el fix #14 (CUOTA_TESIS) que estaba sin commitear.
- **Resultado de la batería E2E (scripts/_spotcheck_tesis_10.py, ~$0.11):** 7/10 veredicto real vs 3/10 baseline. 0 alucinaciones de clave. **PERO** el usuario considera esto REPROBADO (§0.1).
- **Scripts nuevos:** `scripts/_paso1_hipotesis_claveaware.py` (commiteado) captura el texto CRUDO de Sonnet vía monkeypatch de `validar_groundedness` — útil como patrón para futuras auditorías del guardrail sin re-generar a ciegas.
- **Hallazgo que el handoff #15 tenía MAL:** las respuestas crudas de Sonnet NO estaban en `_diag_tesis_10_out.json` (el guardrail sustituye el texto por el mensaje canned ANTES de guardar). Por eso el "PASO 1 a $0 puro" del #15 no era ejecutable como estaba escrito.

**El commit 860e736 NO se revierte** — el clave-aware es correcto en su alcance y no hace daño (gated, permit-only, 0 alucinaciones). Simplemente NO es la solución al problema de fondo. Se queda como está.

---

## 2. EL PROBLEMA REAL (lo que la auditoría debe resolver)

### 2.1. Síntoma inmediato que destapó el enojo
En C5-regularizacion-maquinaria, Sonnet citó **"Regla 2.5.1"** (que en metadata vive como `RGCE-2.5.1`). El guardrail sólo cosecha enteros `art N` del lado-RESPUESTA, así que no ve "2.5.1" → puede vetar en falso. Esto es un **ID punteado en el lado respuesta**, distinto del lado-contexto que R1d/e/f ya normaliza. **Y el usuario dice que este mismo tipo de problema YA se había tratado antes** → señal de parcheo circular.

### 2.2. La raíz estructural (diagnóstico del usuario, a respetar)
El corpus mezcla al menos TRES esquemas de identificación de "unidad citable":
- **Numerales enteros:** `Art. 59`, `Art. 167` (Ley Aduanera, CFF, leyes federales clásicas).
- **Números romanos:** fracciones (`Fracc. IV`), y probablemente algunos ordenamientos/anexos.
- **IDs punteados / jerárquicos:** `2.5.1`, `7.1.2`, `2.7.7.2.1` (RGCE, RMF, reglas misceláneas) + prefijos de colección (`RGCE-`, `RMF-`, `IMMEX-s19`, `TMEC4-4.5`, `ANEXO1DELASRGC-…`, `CARTAPORTE-…`).
- **Claves de tesis:** `1a./J. 174/2025 (11a.)`, `I.4o.A.10 A (11a.)` (jurisprudencia — otro esquema más).

Cada vez que una rama nueva trae un formato no contemplado, aparece un parche R1x. **Eso no escala.** El usuario quiere un **modelo de datos único de "identificador legal"** derivado de la estructura del RAW, decidido ANTES de indexar, no después con curitas en el guardrail.

### 2.3. Preguntas que la auditoría DEBE contestar (en papel, $0)
1. ¿Qué formatos de ID existen REALMENTE en los documentos raw, por rama? (inventario, no impresión).
2. ¿Cómo llega cada formato desde el PDF/raw → chunker → metadata (`articulo`, `clave`, `fraccion`) → FAISS? ¿Dónde se pierde/deforma?
3. ¿Cuál es la CLAVE única de indexación que sirva para TODOS los formatos sin parche por-rama? (¿un campo canónico `id_legal` + un campo `tipo_id` ∈ {numeral, romano, punteado, clave_tesis}?)
4. ¿El guardrail debe comparar sobre ese `id_legal` canónico en AMBOS lados (respuesta y contexto) con UN solo normalizador, retirando la familia R1x?
5. ¿Cuánto del 5/10 es guardrail (falso bloqueo) vs retrieval (no trajo la ley de respaldo) vs Sonnet declinando honesto? — hay que separar los ejes, porque cada uno tiene dueño distinto.

---

## 3. PLAN PROPUESTO PARA LA PRÓXIMA SESIÓN (auditoría, $0, sin tocar nada)

**FASE 0 — AUDITORÍA DE ESTRUCTURA (todo $0, sin API, sin FAISS build, sin editar código):**

Entregable único: un documento `docs/AUDITORIA_ESTRUCTURA_CORPUS.md` con:

- **A) Inventario de formatos de ID por rama.** Recorrer los raw / metadata.json de cada rama y clasificar cómo se identifica cada unidad (muestreo, no volcado completo — barato en tokens). Tabla: rama × {numeral, romano, punteado, clave_tesis} × ejemplo real × campo donde vive.
- **B) Mapa del pipeline de indexación.** De raw → chunker → metadata → FAISS: qué script hace cada paso, qué campos escribe, dónde se normaliza (o no) el ID. Identificar el punto exacto donde un `2.5.1` se convierte en `RGCE-2.5.1` y por qué el guardrail no lo revierte del lado respuesta.
- **C) Cómo funciona el FAISS aquí.** Un índice por rama (IndexFlatIP), metadata.json paralelo (LIST o DICT según rama — ¡ojo!, COMEX/FISCAL LEY vs -JURISPRUDENCIA difieren). Confirmar: ¿append incremental vs rebuild? (memoria dice: rebuild de rama BORRA+reconstruye → peligroso).
- **D) Propuesta de modelo de datos único `id_legal`.** Un solo esquema canónico + `tipo_id`, con UN normalizador (retirar/absorber R1..R1g). Diseño en papel, con el diff conceptual, SIN implementar.
- **E) Separación de ejes del 5/10.** De las 10 queries, clasificar cada fallo: (i) guardrail vetó en falso, (ii) retrieval no trajo la ley, (iii) Sonnet declinó honesto por falta de fuente. Esto dice DÓNDE está el trabajo real (probablemente retrieval, no guardrail).

**REGLA:** FASE 0 termina con el documento y una recomendación. NO se implementa nada hasta que el usuario lea y apruebe. NO correr baterías (gastan). NO reindexar.

**Presupuesto de tokens de la sesión de auditoría:** leer SÓLO lo indispensable. Sugerido: muestrear metadata (primeros N registros por rama, no cargar 560k líneas), leer los scripts de chunking/pipeline por secciones, no archivos enteros. Objetivo: máxima señal, mínimo gasto.

---

## 4. ARCHIVOS CLAVE (referencia — CONFIRMAR rutas/líneas en FASE 0, pueden haber cambiado)

- `search.py::validar_groundedness` (~L5013–5520): guardrail. Familia R1..R1g de normalización de ID vive dispersa aquí y en `router/legal_ids.py`.
- `router/legal_ids.py`: parser único (aspiracional) de IDs — `normalizar_id_articulo`, `formas_comparables`, `expandir_conjunto`, y ahora `claves_citadas_en_pool`. ESTE módulo debería ser el hogar del futuro `id_legal` canónico. Autotest: `venv/bin/python router/legal_ids.py`.
- `07-index/<RAMA>/` (LEY) y `07-index/<RAMA>-JURISPRUDENCIA/` (tesis): FAISS + metadata.json. Ramas: COMEX, FISCAL-SAT (+ vial CDMX/GDL/MTY, CONSUMIDOR, LABORAL, CARRETERAS-FEDERAL). metadata de LEY vs JURISPRUDENCIA tienen forma distinta (LIST de tesis atómicas en -JURISPRUDENCIA).
- `pipeline.py` (fases 5/7 chunking+index — CUIDADO: rebuild por rama BORRA+reconstruye), `scripts/` (chunkers, scrapers, `_spotcheck_tesis_10.py` = batería que GASTA).
- `docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md`: bitácora de fixes (incluye R1g nuevo). `AGENTS.md`: reglas de la casa ($0 primero, no-regresión por rama, harness vial sólo si tocas vial).
- `HANDOFF_EVAL_2026-08-06_15.md`: el handoff que se ejecutó esta sesión (jurisprudencia). `HANDOFF_EVAL_2026-08-06_14`: fix CUOTA_TESIS.

---

## 5. ESTADO GIT / GASTO

- Commit de esta sesión: **`860e736`** "R1g: guardrail clave-aware para jurisprudencia (+ fix #14 CUOTA_TESIS)". 4 archivos: search.py, router/legal_ids.py, docs/PLAYBOOK…, scripts/_paso1_hipotesis_claveaware.py. **NO se coló data/metadata/faiss/backups** (se verificó `git diff --cached --name-only` antes de commitear).
- El árbol sigue siendo campo minado de DATA sin trackear (metadata.json enormes, backups ~460M, decenas de HANDOFF_* sueltos en raíz). **NUNCA `git add -A`.** Esa acumulación de archivos/notas es parte de la "porquería" que el usuario quiere limpiar — considerar en la auditoría un inventario de qué archivos/notas son basura y proponer limpieza.
- Gasto de esta sesión: ~$0.46 (2 corridas de captura Sonnet + 1 batería E2E). El usuario lo considera gasto "al aventón". La próxima sesión: **$0**.

---

## 6. NO-HACER en la próxima sesión (explícito)
- ❌ NO reindexar ninguna rama.
- ❌ NO correr `_spotcheck_tesis_10.py` ni ninguna batería con Sonnet/Haiku (gastan).
- ❌ NO editar código hasta tener el doc de auditoría aprobado por el usuario.
- ❌ NO guardar en memoria (llena).
- ❌ NO celebrar métricas parciales (7/10) como éxito.
- ❌ NO leer archivos enteros de 560k líneas — muestrear.
- ✅ SÍ entregar `docs/AUDITORIA_ESTRUCTURA_CORPUS.md` con las secciones A–E de §3, en papel, $0, y PARAR ahí para que el usuario decida el rumbo.
