# HANDOFF — Tabulador federal + montos en pesos. (PEGAR EN SESIÓN NUEVA DESDE CERO)

Fecha: 17-jun-2026. Autocontenido. **NO re-derives lo marcado DONE; NO re-leas search.py entero.**
Este handoff tiene DOS partes:
  1. **YA HECHO esta sesión** (4 fixes 13q) — verificado $0. NO re-revisar.
  2. **PENDIENTES a DISEÑAR + EJECUTAR en sesión nueva** (2 acciones). Aquí van los HECHOS
     recogidos ($0), NO el diseño del fix. El diagnóstico y los fixes se diseñan en esa sesión.

> LEER PRIMERO (no re-derivar): `HANDOFF_FIXES_13q_streamlit.md`, `DIAGNOSTICO_13q_streamlit.md`,
> `HANDOFF_AEROPUERTO_UBER_GATED.md`, `HANDOFF_FIX_C_uma_pesos.md`. Convención del repo: si un
> handoff YA existe, LEER+APLICAR, no re-diseñar en Opus (quema crédito).

## REGLAS DE SESIÓN (presupuesto crítico)
- Aplicar código/JSON = **$0**. Sólo Sonnet/evals cuestan (~$0.02–0.05/caso). Pedir OK antes de pagar.
- Editar por **ancla de texto** (NO nº de línea). Tras cada edición: `./venv/bin/python -m py_compile`
  o AST-parse ($0). `python` no existe en este WSL → usar `./venv/bin/python`.
- Pasos locales (probes/pipeline/ingesta) córrelos en TU terminal = $0 Anthropic; pega la salida.
- NO romper las 7 que pasan (Q3,Q4,Q5,Q6,Q10,Q12,Q13) ni los 4 fixes de abajo.

---

## PARTE 1 — YA HECHO ESTA SESIÓN (DONE, NO RE-REVISAR)

Las 4 fallas del lote "13 queries Streamlit" quedaron aplicadas y verificadas $0 (py_compile + AST +
JSON + probes regex verdes). Backup git/archivo no creado aparte; los cambios van en el commit
`fix(13q)` de esta sesión.

### FIX A — TONO (search.py, SYSTEM_PROMPT) — DONE
- A.1: encabezado `"Sé brutal y directo."` → `"Sé claro, directo y sereno."` (ancla
  `"Tienes 15 segundos para darle la respuesta. ..."`).
- A.2: insertada REGLA DE TONO inquebrantable justo después de
  `"- PROHIBIDO repetir la respuesta ni añadir aclaraciones después de la FUENTE.\n"`.
  **Ajuste del usuario (importante):** grabar/documentar la situación SÍ está permitido y se
  recomienda como herramienta de defensa ("puedes registrar/grabar los datos con calma"). Lo
  PROHIBIDO es faltarle el respeto al oficial: confrontar, retar, gritar, "díselo en voz alta",
  humillar, amenazar o desafiar. Calma + respeto SIEMPRE, aunque el oficial no tenga razón.

### FIX D — léxico cinturón → Art.37 (router/lexico_coloquial.json) — DONE
- Nuevo concepto `cinturon_uso` → `["37"]` (deber de USAR el cinturón; NO Art.40 = equipamiento).
- Triggers en MINÚSCULAS y SIN acentos (la query se normaliza antes; "cinturón" con acento NUNCA
  matchearía). Probe: 4 frases de cinturón matchean; licencia/placas/corralón NO (sin regresión).

### FIX C — gate Uber, CONSERVADOR por decisión del usuario (router/aeropuerto.py) — DONE
- **C.1 DESCARTADO a propósito:** NO se ampliaron los `_TRIGGERS`. El gate sigue disparando SOLO con
  "aeropuerto"/"aeroportuari". Decisión del usuario: mantenerlo cerrado y EDUCAR a los conductores
  de Uber a mencionar el contexto del viaje (aeropuerto) en su consulta para activar el escudo.
- **"didi" eliminado** del detector de señal Uber (el amparo es EXCLUSIVO de Uber).
- **C.2 aplicado:** en `recuperar_aumentado`, cuando ya disparó el gate Y hay señal Uber
  (`re.search(r"uber|amparo|desacato|permiso federal", _norm(query))`), se recorta el ruido federal
  a top-4 (`_fed = (fed_chunks or [])[:4]`) para que el grueso del contexto sea AERO y Sonnet no cite
  un artículo federal de ruido (causa del bloqueo Q9, que citaba Art.33 federal). Sin señal Uber, el
  merge queda como antes.
- CONSECUENCIA ESPERADA (no es bug): Q8 ("Uber desacato" SIN "aeropuerto") seguirá yendo a federal
  puro y bloqueándose. Es intencional según la decisión conservadora.

### FIX B — ventana art-aware del juez Haiku (search.py, validar_groundedness) — DONE
- `_ctx_resumen` ahora prioriza los chunks de los artículos que la RESPUESTA cita y recorta en
  frontera de oración (~900 chars) en vez de `[:600]` a mata-carácter. Helper `_recorte_oracion`
  anidado. `arts_en_respuesta` ya está en scope (se calcula ~3825, AST lo confirma). Mata los falsos
  positivos Q1/Q2 (el dato decisivo vivía después del char 600).
- NO-REGRESIÓN: Q9 sigue bloqueada por Capa 1 (Art.33 ∉ contexto) antes de llegar al juez. OK.

NO re-derivar ni re-editar A/D/C/B. Están aplicados y verdes $0.

---

## PARTE 2 — PENDIENTES (DISEÑAR + EJECUTAR EN SESIÓN NUEVA). NO diseñar el fix aquí.

> Abajo SOLO hechos recogidos $0 contra el corpus real. El diagnóstico de "cómo ejecutar" y las
> ediciones se diseñan en la sesión nueva. NO escribir código de estos dos pendientes todavía.

### PENDIENTE #1 — Tabulador de corralón: sacarlo de "solo Uber" y darlo a TODO el federal

OBJETIVO DE NEGOCIO: el documento `tabulador_servicios_auxiliares_art62` (costos de arrastre/grúa/
depósito cuando la Guardia Nacional remite un vehículo al corralón) aplica a CUALQUIER vehículo del
reglamento federal, no solo a conductores de Uber. Hoy es INALCANZABLE salvo que la consulta dispare
el gate "aeropuerto".

HECHOS VERIFICADOS ($0):
- El doc tiene **3 chunks**, source PDF:
  `/home/leoncio13_/code/paso-cero/01-ocr/input/tabulador_servicios_auxiliares_art62.pdf`
- Vive SOLO en la colección oculta `07-index/CARRETERAS-FEDERAL-AEROPUERTO/` (gateada por "aeropuerto").
  **NO está** en `07-index/CARRETERAS-FEDERAL/`.
- Su campo `articulo` en metadata YA está **vacío (`''`)**. El "Artículo 62" sólo aparece en el TEXTO
  (`# Artículo 62. Tabuladores de los servicios auxiliares.`) y en el nombre del archivo. `capitulo`
  y `fraccion` también vacíos. `tags=['reglamento','transito']`.
- Contenido: tabla de cuotas por hora de arrastre (UMA), salvamento con grúa, tarifas por tipo de
  vehículo (automóviles 0.65, camionetas 1.15, camiones 1.25, tractocamiones 1.30, etc.).
- **COLISIÓN REAL si se re-etiqueta a "62":** el federal YA tiene su Art.62 propio (1 chunk):
  "Artículo 62.- La aplicación de las multas establecidas por este Reglamento, no excluye la denuncia
  …" — contenido totalmente distinto. Dos "Art.62" en el mismo cerebro = colisión en el agrupador
  `_seleccionar_chunks_para_generador` (search.py:3040, agrupa por el string `chunk["articulo"]`).
- Cableado relevante existente: `router/aeropuerto.py::_fetch_aeropuerto` renombra `articulo→"AERO-<x>"`
  (para el tabulador con art='' queda "AERO"). El léxico tiene `corralon_grua`→Art.67 y el Art.67
  federal es el de remisión/depósito.

PREFERENCIA DEL USUARIO (a respetar en el diseño):
- Como es UN solo documento, se le puede **quitar la referencia a "Art.62" y darle un tag propio**
  tipo "artículo remisión de vehículo" (p.ej. `REMISION-VEHICULO`) para NO ensuciar el cerebro con
  dos Art.62.

DECISIONES A TOMAR EN LA SESIÓN NUEVA (no resolver ahora):
- ¿Re-ingerir el tabulador en la colección `CARRETERAS-FEDERAL` con un identificador propio
  (`REMISION-VEHICULO` o similar), o exponerlo a consultas federales desde donde está sin gate?
- ¿Se deja también la copia en AERO (para Uber) o se centraliza?
- ¿Cómo se conecta con `corralon_grua`→Art.67 del léxico para que una consulta de corralón traiga
  tanto la base legal (Art.67) como el tabulador de costos?
- Asegurar que el identificador nuevo NO colisione con ningún artículo federal existente.

### PENDIENTE #2 — Mostrar el monto en PESOS también en carreteras federal

OBJETIVO DE NEGOCIO: hoy el federal expresa multas en "cuota diaria" y no se muestran pesos. El
usuario confirma la equivalencia: **1 "cuota diaria" (federal) = 1 UMA = $117 MXN**. Con ese factor
fijo, ya se puede incluir el monto en pesos en las respuestas federales.

HECHOS / TENSIÓN A RECONCILIAR ($0):
- La regla ACTUAL del prompt PROHÍBE convertir a pesos (search.py, SYSTEM_PROMPT, sección "REGLAS
  DURAS", ancla `"- NUNCA conviertas UMA, valor diario de la UMA ni 'veces la cuota diaria' a pesos a "`).
  Esa regla se añadió A PROPÓSITO (ver `HANDOFF_FIX_C_uma_pesos.md`) para matar la alucinación de
  pesos de Q12 CDMX, donde el modelo inventó cifras ($535/$749/$1,070) sin respaldo literal.
- Por eso el pendiente #2 NO es un bug: es **relajar esa prohibición SOLO para federal** usando el
  factor determinista ($117/cuota diaria), SIN reintroducir conversiones inventadas en CDMX.
- NOTA: el valor de la UMA se actualiza cada año (en febrero). $117 es el valor que dio el usuario;
  confirmar el vigente antes de hornearlo. (Referencia: UMA diaria 2025 ≈ $113.14.)

DECISIONES A TOMAR EN LA SESIÓN NUEVA (no resolver ahora):
- ¿La conversión la hace el modelo (riesgo de aritmética errónea, lo que FIX C trató de evitar) o se
  calcula DETERMINISTICAMENTE en post-proceso (multiplicar cuota diaria × $117) y se inyecta? El
  camino determinista es el seguro.
- ¿El factor se mete como dato en el prompt SOLO para federal, o se centraliza una constante
  (p.ej. `VALOR_CUOTA_DIARIA_MXN = 117`)?
- ¿CDMX (que usa UMA, no cuota diaria) también muestra pesos, o se mantiene la prohibición de FIX C
  ahí? Definir el alcance para no resucitar la alucinación de Q12.
- Verificar que mostrar pesos no dispare el guardrail de groundedness (la cifra en pesos no estará
  "literal" en el corpus; hay que tratar la conversión determinista como dato garantizado).

---

## ARCHIVOS / RUTAS CLAVE
- Cerebro generador + guardrail: `search.py` (SYSTEM_PROMPT ~973; validar_groundedness ~3764).
- Léxico CDMX/default: `router/lexico_coloquial.json`.
- Capa Uber/aeropuerto: `router/aeropuerto.py` (gate, recuperar_aumentado, _fetch_aeropuerto).
- Despachador del gate: `app.py::_recuperar`.
- Colección federal: `07-index/CARRETERAS-FEDERAL/` (669 chunks).
- Colección CDMX: `07-index/embeddings/` (876 chunks, layout legacy, ciudad default).
- Colección Uber oculta: `07-index/CARRETERAS-FEDERAL-AEROPUERTO/` (35 chunks = 32 amparo + 3 tabulador).
- PDF tabulador: `01-ocr/input/tabulador_servicios_auxiliares_art62.pdf`.

## NO TOCAR (verdades verificadas)
- Q3,Q4,Q5,Q6,Q10,Q12,Q13 PASAN. Los 4 fixes A/D/C/B de esta sesión están DONE.
- NO revertir `meta["ciudad"]="CARRETERAS-FEDERAL-AEROPUERTO"` en aeropuerto.py (neutraliza grounding
  Rule 5; revertirlo resucita una regeneración pagada que borra el escudo Uber).
- El gate sigue CONSERVADOR (solo "aeropuerto"). NO ampliar triggers sin pedido explícito del usuario.
