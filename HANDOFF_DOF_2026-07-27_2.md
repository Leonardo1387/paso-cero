# HANDOFF DOF #2 — Construir E4 (integración al cerebro RAG) desde cero.

> Fecha: 2026-07-27. Dominio: DOF-pipeline. Continúa HANDOFF_DOF_2026-07-27_1.md.
> Estado al cerrar esta sesión: **E1, E2, E2b, E3 funcionando y validados con contenido COMEX real**.
> Esta sesión NO tocó E4 (cuesta embeddings → requiere tu OK explícito). Este documento es el plan.
> Regla del proyecto: $0 primero. Embeddings SÍ gastan (local, CPU/RAM) → PEDIR OK antes de correr E4.

═══════════════════════════════════════════════════════════════════════
## RESPUESTAS A LAS 2 PREGUNTAS QUE MOTIVARON ESTE HANDOFF
═══════════════════════════════════════════════════════════════════════

### ¿Hace falta afinar las reglas antes de E4?  → NO, no bloquea E4.
- La capa determinista (E2) YA quedó correcta tras el fix de word-boundary (regex `\b`):
  los keywords cortos (`igi`/`ige`/`arancel`) ya no matchean como subcadena dentro de
  `digital`/`dirigidas`/etc. Validado en 2 fechas reales (2026-07-27 y 2026-07-08).
- Lo que NO cae en firme por E2 lo resuelve E2b (Haiku), que ya juzgó bien tanto falsos
  positivos (asignación de inmuebles → descartada) como verdaderos (antidumping → COMEX).
- **Recomendación**: NO gatees E4 en “afinar reglas”. En vez de tunear a ciegas, deja correr
  el pipeline unos días y **tunea desde evidencia real**: revisa `data/dof/descartado/*.json`
  (falsos negativos: algo COMEX que se descartó) y el `comex[]` (falsos positivos). Ajustas
  `config/reglas_comex.json` cuando los logs muestren un patrón, no antes. Es $0 y sin adivinar.
- Único “afinado” barato que sí conviene tener presente (no urgente): SHCP/SAT casi siempre
  caen a DUDOSA→Haiku (gasto pequeño por nota). Si con el tiempo ves que ciertas frases SHCP
  son siempre COMEX (p.ej. “Reglas Generales de Comercio Exterior”, “Anexo 22”), súbelas a
  keyword firme para ahorrarte esas llamadas Haiku. Otra vez: desde los logs, no a priori.

### ¿E4 integra al cerebro “lo que sea necesario” del DOF?  → Sí, pero SOLO lo COMEX-competente, y por dos carriles.
- E4 **NO** mete todo el DOF. Mete únicamente lo que pasó el filtro: las notas en
  `data/dof/clasificado/YYYY-MM-DD.json → comex[]`, ya con su texto extraído por E3 en
  `data/dof/texto/YYYY-MM-DD/<codigo>.md`. Lo descartado ya se fue (con log auditable).
- Dos carriles, según el tipo de contenido de la nota (decisión ya tomada en Handoff #1):
  1. **Texto narrativo** (resoluciones, acuerdos, decretos: p.ej. resolución antidumping) →
     chunk → embeddings (paraphrase-multilingual-MiniLM-L12-v2) → FAISS. Esto es E4-A.
  2. **Datos tabulares** (nuevas fracciones arancelarias / cuotas compensatorias / aranceles
     publicados como tabla) → JSON de lookup determinista, **NUNCA FAISS**. Esto es E4-B.
     (Mismo patrón que los catálogos comex existentes; ver skill structured-data-lookup.)
- En el primer prototipo E4, arranca **solo E4-A (texto→FAISS)**. E4-B (tabular→JSON) se hace
  cuando aparezca una nota con tabla arancelaria real que valga la pena parsear; hoy las 2
  notas de muestra (antidumping cartoncillo) son narrativas.

═══════════════════════════════════════════════════════════════════════
## ARQUITECTURA REAL DEL CEREBRO (VERIFICADA ESTA SESIÓN — no re-descubrir)
═══════════════════════════════════════════════════════════════════════
Leído de `paso-cero/pipeline.py` (fase_7_indexar, líneas ~1618-1804) y `search.py`.

**El eje del sistema actual es CIUDAD**, no materia. Cada ciudad tiene su PROPIO índice físico:
  - Ruta: `07-index/<CIUDAD>/` con 3 archivos: `faiss_index.bin`, `metadata.json`, `index_info.json`.
  - CDMX usa layout legacy `07-index/embeddings/` (salvo que exista `07-index/CDMX/`).
  - Fuente de verdad de rutas: `router.ciudades.paths_ciudad(ciudad)["index_dir"]`.

**Parámetros de embedding (EXACTOS, deben coincidir o el índice queda inconsistente):**
  - `EMBEDDING_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"`  (cacheado localmente)
  - `EMBEDDING_DIM   = 384`
  - Índice: `faiss.IndexFlatIP(384)`  (producto interno)
  - `modelo.encode(textos, batch_size=32, convert_to_numpy=True, normalize_embeddings=True).astype("float32")`
    → normalize_embeddings=True + IndexFlatIP = similitud coseno. NO cambiar.

**Formato de metadata.json** (lista de dicts; campos que search.py espera por registro):
  `id, documento, tipo_documento, source_path, ciudad, num_chunk, total_chunks,
   offset_inicio, offset_fin, chars, chunking_strategy, capitulo, articulo, fraccion,
   contexto_global, owner, version, sensitivity, tags, tags_contextuales, language,
   fecha_creacion, texto` (texto = original, NUNCA con tags mezclados).

**Carga y CACHE (crítico para no reintroducir la latencia-fantasma):**
  - `search.py: cargar_indice(ciudad)` → `_INDICE_CACHE` (dict) protegido por `_INDICE_CACHE_LOCK`,
    keyed por ciudad. Lee `faiss.read_index` + `metadata.json` UNA vez y cachea.
  - Ref histórica: skill `rag-pipeline-local` (references/latency-diagnosis-index-cache-and-plumbing.md).
  - **NO** recrear el índice entero en cada corrida DOF; y **NO** invalidar el cache de las
    ciudades viales existentes.

═══════════════════════════════════════════════════════════════════════
## DECISIÓN DE DISEÑO RECOMENDADA PARA E4-A (elegir al empezar)
═══════════════════════════════════════════════════════════════════════
El DOF-COMEX es una **materia**, no una ciudad. El sistema no tiene eje de materia todavía.
La vía de MENOR riesgo y CERO refactor es **tratar “COMEX” como un slot propio tipo pseudo-ciudad**:

  → Índice dedicado en `07-index/COMEX/` con sus propios `faiss_index.bin` + `metadata.json`
    + `index_info.json`, MISMO modelo/dim/tipo de índice.
  → Así `search.py: cargar_indice("COMEX")` lo carga GRATIS con la maquinaria existente
    (cache-aware, con lock), y **NO toca** los índices viales ni CDMX. Aislamiento físico total.
  → En `metadata.json` de COMEX, reutiliza los campos pero mapea lo del DOF:
      `ciudad="COMEX"` (o añade `materia="COMEX"`), `documento=<codigo_dof>`,
      `source_path=<url nota>`, `tipo_documento="dof_nota"`, y añade extras DOF:
      `codigo_dof, dependencia, fecha_pub, fecha_dof`. Guarda `texto`=chunk original.

Ventaja: reversible, auditable, y no pone en riesgo la red de seguridad vial.
Alternativa (más trabajo, NO recomendada para el 1er prototipo): añadir un eje `materia`
transversal a search.py. Dejarlo para después si el producto lo pide.

**Chunking**: reutiliza la lógica de `pipeline.py` (CHUNK_SIZE=1400, CHUNK_OVERLAP=160,
MIN_CHUNK_CHARS=80). Para texto DOF narrativo, un chunker por artículos/“RESULTANDOS/
CONSIDERANDOS/RESUELVE” + fallback por longitud es ideal (las resoluciones SE tienen esa
estructura). No re-inventar: extraer/adaptar las funciones de Fase 5 de pipeline.py.

═══════════════════════════════════════════════════════════════════════
## SIGUIENTE PASO CONCRETO (arrancar E4-A aquí)
═══════════════════════════════════════════════════════════════════════
Entregable: `scripts/dof_e4_integra.py` (venv dof-pipeline). TODO local.

1. **Cargar OK del usuario** antes de encodear (embeddings gastan CPU/RAM local). Confirmar.
2. Leer `data/dof/clasificado/<fecha>.json → comex[]`; para cada nota, cargar su `.md` de
   `data/dof/texto/<fecha>/<codigo>.md` (front-matter + cuerpo). Saltar si no existe.
3. **Chunking**: dividir el cuerpo por secciones legales (RESULTANDOS/CONSIDERANDOS/artículos)
   con fallback a CHUNK_SIZE=1400/overlap=160. Reutilizar helpers de pipeline.py Fase 5.
4. **Embeddings**: `SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")`,
   `.encode(..., batch_size=32, normalize_embeddings=True, convert_to_numpy=True).astype("float32")`.
   El modelo ya está cacheado en el sistema/venv de paso-cero.
5. **Índice incremental sobre 07-index/COMEX/**:
   - Si existe `07-index/COMEX/faiss_index.bin`: `faiss.read_index`, y cargar `metadata.json`.
   - **Idempotencia por codigo_dof**: quitar de metadata los registros cuyo `codigo_dof` ya
     esté (re-indexado limpio) ANTES de añadir los nuevos; así reprocesar un día no duplica.
   - Añadir vectores nuevos, `faiss.write_index`, reescribir `metadata.json` + `index_info.json`.
   - Patrón append-aware idéntico al de `fase_7_indexar` (que conserva otras ciudades).
6. **Registro del día**: `data/dof/integrado/<fecha>.json` con {codigo, chunks_generados,
   vectores_añadidos, ts}. Log auditable en `logs/`.
7. **Verificación real (obligatoria, no declarar éxito sin esto):**
   - Tras indexar, correr una búsqueda de prueba contra el slot COMEX (p.ej. “cuota
     compensatoria cartoncillo China”) y confirmar que devuelve el chunk correcto de la nota
     5793022. Puede ser un mini-script que llame a `cargar_indice("COMEX")` + query.
   - Confirmar que los índices VIALES existentes siguen intactos (no se tocó su carpeta;
     `search.py` sigue cargando CDMX/otras ciudades sin cambios). NO correr el harness vial
     (gasta) salvo que el usuario lo pida; basta verificar que 07-index/<ciudades>/ no cambió.

**E4-B (tabular→JSON)**: NO en el primer prototipo. Documentar el gancho: si una nota trae
tabla de fracciones/cuotas, va a un JSON de lookup determinista (patrón catálogos comex),
jamás a FAISS. Implementar cuando aparezca la primera tabla real que lo amerite.

═══════════════════════════════════════════════════════════════════════
## DATOS TÉCNICOS / UBICACIONES (verificados; no re-descubrir)
═══════════════════════════════════════════════════════════════════════
- Pipeline DOF:        `~/code/dof-pipeline/`
    - venv:            `~/code/dof-pipeline/venv` (creado con `--system-site-packages` + anthropic)
      → correr con `venv/bin/python scripts/<x>.py`. Tiene fitz, requests, lxml, dotenv, anthropic,
        y (por system-site) acceso a lo del python del sistema. **OJO**: sentence-transformers y
        faiss viven en el **venv de paso-cero**, NO en el del sistema. Para E4 decide:
        (a) correr E4 con `~/code/paso-cero/venv/bin/python` (tiene ST+faiss+anthropic), o
        (b) `pip install sentence-transformers faiss-cpu` en el venv dof-pipeline.
        RECOMENDADO (a): usar el venv de paso-cero para E4, así el modelo cacheado y faiss ya están.
    - Scripts hechos:  dof_e1_indice.py, dof_e2_clasifica.py, dof_e2b_haiku.py, dof_e3_extrae.py
    - Config:          config/reglas_comex.json
    - Salidas:         data/dof/{crudo,texto,clasificado,descartado,integrado}/, logs/
- Cerebro destino:     `~/code/paso-cero/07-index/` (crear subcarpeta `COMEX/` para E4-A)
- Ingestor de ref:     `~/code/paso-cero/pipeline.py` (fase_7_indexar ~L1618; chunking Fase 5)
- Buscador:            `~/code/paso-cero/search.py` (cargar_indice ~L2140; _INDICE_CACHE ~L368)
- Rutas por slot:      `~/code/paso-cero/router/ciudades.py` (paths_ciudad)
- API key:             `~/code/paso-cero/.env` (ANTHROPIC_API_KEY). NUNCA imprimir/hardcodear.
- Modelo embeddings:   paraphrase-multilingual-MiniLM-L12-v2 (384 dim, cacheado)
- Modelos Anthropic OK: claude-sonnet-4-6, claude-haiku-4-5 (NO sufijo ...-20250514 = 404).
- Fechas de prueba COMEX: 2026-07-08 (2 notas antidumping cartoncillo China, ya extraídas en
  data/dof/texto/2026-07-08/). 2026-07-27 = 0 COMEX (día válido sin Economía).

═══════════════════════════════════════════════════════════════════════
## SKILL Y MEMORIA
═══════════════════════════════════════════════════════════════════════
- Skill `dof-monitor-pipeline` (software-development/) documenta E1-E3 con todos los pitfalls:
  emisor en td.subtitle_azul (tras comentario HTML), SSL verify=False, word-boundary en keywords,
  texto nativo en div#DivDetalleNota (pymupdf solo fallback). CÁRGALO al arrancar E4.
- Al terminar E4, **actualiza ese skill** con lo aprendido de la integración FAISS (slot COMEX,
  idempotencia por codigo_dof, cómo verificar sin romper índices viales).

═══════════════════════════════════════════════════════════════════════
## PITFALLS DE ENTORNO (heredados — no tropezar)
═══════════════════════════════════════════════════════════════════════
- CLI Hermes: comandos shell con `;` / `#` / paréntesis / regex crudo se ROMPEN o disparan el
  blocklist. Usar archivos .py y UN comando por vez. Verificar imports en un script, no con
  `python -c "a; b"`. Para grep usar el tool search_files, no shell con paréntesis.
- Idempotencia por `codigo` del DOF en TODAS las etapas: nunca reprocesar/duplicar.
- $0 primero: editar archivos/memoria/skills NO gasta. Embeddings (E4) y Haiku SÍ → E4 pide OK.
- NO refactorizar search.py/pipeline.py sin baseline verde. E4 debe ser ADITIVO (slot nuevo),
  no invasivo. La red de seguridad vial (tests/harness_produccion.py) no debe verse afectada.
