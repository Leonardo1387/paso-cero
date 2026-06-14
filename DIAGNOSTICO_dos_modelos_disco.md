# DIAGNOSTICO — Dos modelos de disco multi-ciudad en conflicto

> ⚠️ **RESUELTO / OBSOLETO (14-jun-2026).** La Opción 1 recomendada abajo YA SE APLICÓ
> (commit 5ffd13e): pipeline.py:1656 escribe por `paths_ciudad(ciudad)["index_dir"]`,
> app.py:87 pasa `ciudad` al router, app.py:294 lista por `ciudades_disponibles()`.
> La carga real de un 2º reglamento (CARRETERAS-FEDERAL, 669 chunks) se completó y
> verificó SIN contaminar CDMX. Ver **HANDOFF_CARGA_CARRETERAS_FEDERAL.md** (incluye la
> receta segura de ingesta + el caveat de carpetas intermedias compartidas). Este archivo
> se conserva solo como registro histórico de la causa raíz. **NO re-derives desde aquí.**

---

> Hallazgo $0 (solo grep/lectura del código, CERO core tocado, CERO evals). Sesión 14-jun-2026.
> **Si ya leíste esto, NO re-derives.** Aquí está la causa raíz con líneas exactas + las opciones.

## TL;DR
El refactor multi-ciudad (Pasos 1–8) eligió **Modelo B: una carpeta dedicada por ciudad**
(`07-index/<CIUDAD>/` con su propio FAISS). Lo probó con corpus SINTÉTICO inyectado
(`_registros_precargados`), que **salta `cargar_indice()` y el disco**. Pero la INGESTA real
(`pipeline.py`) y la UI (`app.py`) siguen en **Modelo A: un índice único** (`07-index/embeddings/`
con todas las ciudades mezcladas, separadas por el campo `ciudad`). CDMX funciona en AMBOS porque
sus dos rutas convergen en `embeddings/` y ahí vive UNA sola ciudad (sin contaminación posible).
**Para un 2º reglamento real, los dos modelos chocan y la consulta sale mal o crashea.**

## Evidencia (líneas exactas)

### Modelo A (índice único) — lo que hace la INGESTA y la UI hoy
- `pipeline.py:111` → `"index_out": BASE_DIR / "07-index/embeddings"` (FIJO, no por ciudad).
- `pipeline.py:1652` fase 7 lee/escribe `embeddings/metadata.json` y es **append-aware**:
  conserva otras ciudades y mezcla todo en UN metadata.json + UN faiss_index.bin.
- `app.py:283-287` `listar_ciudades()` lee SOLO `07-index/{faiss_v3,faiss_v2,embeddings}/metadata.json`
  y saca las ciudades del campo `ciudad`. (El selector de la UI sale de aquí.)
- `app.py:588-593` el borrado filtra `embeddings/metadata.json` por campo `ciudad`.

### Modelo B (carpeta dedicada) — lo que asume el refactor / el router / search
- `router/ciudades.py:91-118` `paths_ciudad("CARRETERAS")` → `07-index/CARRETERAS/` (carpeta propia).
- `search.py:1510` `cargar_indice(ciudad)` resuelve `paths_ciudad(ciudad)["index_dir"]` y exige
  `faiss_index.bin`+`metadata.json`+`index_info.json` EN ESA carpeta; si faltan → `sys.exit(1)` (1518-1520).
- `router/retriever_router.py:103-104` `_construir_estado` carga `paths_ciudad(ciudad)["metadata"]`
  y **NO filtra por campo `ciudad`**: asume que la carpeta de la ciudad contiene SOLO esa ciudad.

### Dos bugs independientes que rompen el path ROUTER (el que la UI corre por defecto)
La UI corre `ESTRATEGIA_RAG=router` por defecto (`app.py:72`). En ese path:
1. **`app.py:86` no pasa `ciudad`**: `buscar_con_router(query, api_key=api_key)` → el router corre
   SIEMPRE como CDMX (default `ciudad=""` → `normalizar` → "CDMX"), ignora el selector. Fix = 1 línea.
2. **`_construir_estado` no filtra por campo ciudad** (Modelo B asumido): aunque le pasaras la ciudad,
   cargaría `07-index/CARRETERAS/metadata.json` — que el pipeline NUNCA creó (escribió a `embeddings/`).

### Síntoma observable al cargar Carreteras por la UI HOY
- Subes el PDF → `pipeline.py --ciudad CARRETERAS` mete los chunks en `embeddings/` mezclados con CDMX.
- `listar_ciudades()` SÍ muestra `['CARRETERAS','CDMX']` (lee el campo ciudad de embeddings/). El selector
  funciona — **pero engaña**: la búsqueda no se aísla.
- Seleccionas CARRETERAS → router corre como CDMX sobre el corpus mezclado → responde con normativa de
  CDMX (o mezcla), nunca solo Carreteras. Si se forzara el path híbrido, `cargar_indice("CARRETERAS")`
  busca `07-index/CARRETERAS/` (inexistente) → `sys.exit(1)` → la consulta muere.

## Por qué los probes $0 estaban verdes pese a esto
`tests/_probe_bloque_e2e_multiciudad.py` inyecta `_registros_precargados=(index, registros, info)` y usa
`_query_override`+`_skip_reranker`. Eso ejercita el FILTRO en memoria por ciudad, pero **salta la carga
de disco** (`cargar_indice`) y el path router de la UI. Por eso prueba el aislamiento lógico pero nunca
la carga real de una 2ª ciudad. (Es el caso de libro "probe $0 verde ≠ funciona en prod".)

## Opciones para desbloquear (todas $0 de LLM; son cambios de CÓDIGO core → requieren tu OK)

**OPCIÓN 1 (recomendada) — Alinear ingesta + UI al Modelo B (el destino que el refactor ya eligió).**
Cada ciudad su propio FAISS = imposible cruce aunque el filtro fallara (la garantía que buscaba el refactor).
Cambios (mismo patrón `paths_ciudad` ya usado en builders, byte-idéntico para CDMX):
- `pipeline.py` fase 7: escribir a `paths_ciudad(ciudad)["index_dir"]` en vez de `DIRS["index_out"]` fijo,
  y dejar de mezclar (cada ciudad su metadata/faiss). CDMX sin `--ciudad` → sigue en `embeddings/` idéntico.
- `app.py:listar_ciudades()`: usar `router.ciudades.ciudades_disponibles()` (escanea carpetas dedicadas).
- `app.py:86`: pasar `ciudad=ciudad` a `buscar_con_router`.
- `app.py` borrado (sección D): borrar la carpeta `07-index/<CIUDAD>/` en vez de filtrar `embeddings/`.
Riesgo: medio-bajo (4 puntos de edición). Mitigación: backup + git + probe $0 + CDMX byte-idéntico.

**OPCIÓN 2 — Alinear todo al Modelo A (índice único + filtro por campo ciudad).**
- `app.py:86`: pasar `ciudad`.
- `retriever_router._construir_estado`: cargar `embeddings/` y FILTRAR `r["ciudad"]==ciudad`.
- `search.cargar_indice`: resolver siempre `embeddings/` y filtrar por campo.
Riesgo: reintroduce el riesgo de contaminación cruzada que el refactor eliminó a propósito (FAISS
compartido). Menos código pero arquitectónicamente inferior para N ciudades concurrentes.

**OPCIÓN 3 — Workaround manual sin tocar core (solo para una demo rápida).**
Correr el pipeline, luego post-procesar a mano: separar de `embeddings/metadata.json` los chunks de
CARRETERAS, construir su faiss propio y dejarlos en `07-index/CARRETERAS/`. Frágil, manual, no escala.
No recomendado salvo para una prueba única y desechable.

## Estado por lado (importante para dimensionar el fix)
- **Lado LECTURA: YA es Modelo B y está CERRADO.** `search.py::cargar_indice(ciudad)` resuelve por
  carpeta dedicada (ver `HANDOFF_CARGAR_INDICE_POR_CIUDAD.md`, 4 cambios DONE + suite $0 verde). Ese
  handoff incluso advierte en RIESGOS CONOCIDOS: "cada ciudad nueva necesita SUS 3 archivos en
  `07-index/<CIUDAD>/`: faiss_index.bin + metadata.json + index_info.json" — justo lo que la ingesta NO
  produce hoy. El router (`_construir_estado`) también lee Modelo B.
- **Lado ESCRITURA (ingesta) + UI: siguen en Modelo A.** `pipeline.py` fase 7 escribe a `embeddings/`
  fijo; `app.py` lista/borra desde `embeddings/` y no pasa `ciudad` al router.
- **Conclusión:** el destino (Modelo B) ya está medio construido. Falta alinear SOLO la escritura
  (pipeline) y 2-3 líneas de la UI. Por eso la Opción 1 es la natural y de bajo riesgo.

## Recomendación
Opción 1. Es el cierre natural de lo que el refactor empezó, es $0, mantiene CDMX byte-idéntico, y deja
"cargar un reglamento = subir PDF en la UI" funcionando de verdad. Son 4 ediciones con el patrón
`paths_ciudad` ya probado. **No se aplica sin tu visto bueno** (regla dura: no tocar core sin aprobación).
