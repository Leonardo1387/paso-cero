# HANDOFF — Parametrización de los 2 builders por ciudad (Bloque B cero-edición)

> **Si ya leíste esto, NO re-derives.** Aplica lo que dice. Trabajo cerrado, $0, sin tocar
> evals ni Sonnet. Hecho en sesión del 14-jun-2026.

## Qué se hizo (y por qué era seguro)
Se parametrizaron por `--ciudad` los DOS builders deterministas que tenían rutas de CDMX
hard-codeadas, para que el Bloque B del checklist v2 sea de verdad cero-edición-manual:

- `router/construir_catalogo.py`  → `--ciudad <X>` (+ `--cajon-sastre`)
- `router/construir_mapa_reglamento.py` → `--ciudad <X>` (+ `--fuente`)

**Decisión clave de arquitectura:** ambos resuelven sus rutas vía
`router.ciudades.paths_ciudad(ciudad)` — la MISMA fuente de verdad que ya usan
`search.py`, `retriever_router`, `verificador_grounding` y `verificador_caso`. No se
inventó convención nueva: el builder escribe exactamente donde el resto del sistema lee.

## Garantía de no-regresión (verificado, no asumido)
- **CDMX byte-idéntico.** Sin `--ciudad` (o `--ciudad CDMX`) la salida es BYTE-POR-BYTE
  igual a la del código viejo. Verificado 2 formas: `diff` contra baseline del código
  viejo + `git diff` vacío sobre los JSON committeados.
- El código viejo es determinista (re-correrlo reproduce el JSON committeado byte a byte),
  por eso el diff es una prueba válida.
- `py_compile` + `ast.parse` OK en ambos.
- Imports intactos: `from router import construir_catalogo, construir_mapa_reglamento` y los
  4 consumidores (`retriever_router`, `verificador_grounding`, `verificador_caso`,
  `ciudades`) importan sin error.
- Probe `tests/_probe_bloque_e2e_multiciudad.py` → `RESULTADO: OK` (aislamiento multi-ciudad
  intacto, cero contaminación cruzada).
- Resolución de rutas para ciudad nueva confirmada read-only (sin escribir disco):
  GUADALAJARA/MONTERREY → `07-index/<CIUDAD>/{catalogo,mapa}_reglamento.json` y fuente
  `07-index/<CIUDAD>/fuente_norm.txt`.

## Comportamiento para una CIUDAD NUEVA
- `construir_catalogo.py --ciudad GDL`: lee `07-index/GDL/metadata.json`, escribe
  `07-index/GDL/catalogo_articulos.json`. `_meta.ciudad` = nombre normalizado (la etiqueta
  `_meta` no la lee ningún consumidor; es informativa). Cajón de sastre default = "70";
  override con `--cajon-sastre "<n>"` o `""`.
- `construir_mapa_reglamento.py --ciudad GDL`: necesita el `.txt` normalizado en
  `07-index/GDL/fuente_norm.txt` (o `--fuente <ruta>`). Deriva solo la mitad AUTO
  (articulos/fracciones/derogados). **`remision_enumeracion` sale VACÍA** con aviso en
  `_doc`, y **NO** corre la validación de anclas Art.67 (esas frases son de la ley de CDMX;
  validarlas contra otra ciudad fallaría con razón). El experto legal local debe curar la
  enumeración taxativa de remisión de SU ciudad usando `_REMISION_CURADA`/`_ANCLAS_ART67`
  de CDMX como plantilla. Hasta entonces, el verificador de grounding no veta remisiones
  inventadas en esa ciudad (gap conocido y documentado, no silencioso).

## Rollback (doble red)
1. Backup manual: `_cuarentena_limpieza/dot-backups/builders_param_20260614_105700/`
   (copias de ambos .py ANTES del cambio).
2. Git: `git checkout router/construir_catalogo.py router/construir_mapa_reglamento.py`
   (ambos estaban tracked y limpios al empezar).

## ✅ TRAMPA RESUELTA (sesión 14-jun-2026, $0) — derivar_keywords alineado
`derivar_keywords.py::_resolver_index_dir` YA usa `router.ciudades.paths_ciudad(ciudad)["index_dir"]`
como los otros dos builders. Los 3 builders quedan 100% consistentes con la fuente de verdad.

- CDMX byte-idéntico: `derivar_keywords.py --ciudad CDMX --dry-run` produce salida IDÉNTICA al
  baseline previo (diff vacío). Para CDMX resuelve a `07-index/embeddings/` igual que antes.
- Ciudad nueva: GDL/MTY resuelven a `07-index/<CIUDAD>/` PLANO (no el `embeddings/` anidado
  que nadie leía). Asserts verdes + probe E2E multi-ciudad OK + todos los imports OK.
- Backup: `_cuarentena_limpieza/dot-backups/derivar_keywords_param_20260614_111413/`.
  Rollback git: `git checkout derivar_keywords.py`.

> El bloque B (3 builders + 2 verificadores) es ahora cero-edición de punta a punta.
> ⚠️ PERO la INGESTA (pipeline.py fase 7) y la UI (app.py) NO están alineadas al mismo
> modelo de disco — ver `DIAGNOSTICO_dos_modelos_disco.md`. Cargar un 2º reglamento real
> por la UI todavía NO funciona sin un fix coordinado. Leer ese diagnóstico antes de cargar.

## ⚠️ TRAMPA PENDIENTE descubierta (NO tocada — requiere tu OK)
`derivar_keywords.py::_resolver_index_dir` (línea ~66) resuelve una ciudad nueva a
`07-index/<ciudad>/embeddings/` (ANIDADO), pero `ciudades.paths_ciudad` — la fuente de
verdad — usa `07-index/<CIUDAD>/` PLANO. Es decir: para una ciudad nueva, `derivar_keywords`
busca `metadata.json` y escribe `rag_config.json` en una subcarpeta `embeddings/` que el
resto del sistema NO lee. Para CDMX funciona (ambos apuntan a `07-index/embeddings/`), pero
para GDL/MTY apuntaría al lugar equivocado.

**Fix sugerido ($0, 1 función):** que `derivar_keywords._resolver_index_dir` también use
`ciudades.paths_ciudad(ciudad)["index_dir"]` en vez de su convención propia. Es el tercer
builder; con esto los 3 quedan consistentes. NO lo apliqué porque es otro archivo del flujo
y la regla es no tocar .py sin tu visto bueno. Te lo presento aparte con impacto/riesgo.

## Archivos tocados en esta sesión
- `router/construir_catalogo.py` (parametrizado)
- `router/construir_mapa_reglamento.py` (parametrizado)
- `PASO_CERO_V2_CHECKLIST_CIUDAD.md` (§2.4, §2.5, §3 Bloque B actualizados)
- `HANDOFF_BUILDERS_PARAMETRIZADOS.md` (este archivo)
