# PASO CERO v2 — Receta de Ciudad (checklist de producción)

> **Qué es este documento.** La versión 2 del "Paso Cero". No es teoría: es la receta
> EXACTA, anclada al código real, de los **8 archivos** que debe producir cada ciudad
> nueva para que el cerebro responda al mismo nivel que CDMX. Las 12 fases de
> `AGENTS.md` son el *por qué*; este checklist es el *qué archivo, qué campos y qué
> criterio de calidad*. Si una ciudad nueva no trae estos 8 archivos con esta calidad,
> el cerebro funciona pero responde PEOR.
>
> **Origen de la verdad** (no inventar): `router/ciudades.py` (layout + resolución de
> rutas), `pipeline.py` (fases 5-7), `search.py::cargar_indice/buscar` (carga y filtro),
> y los builders deterministas en `router/`. Toda esta receta sale de leer ESOS archivos.
>
> **Costo de seguir este checklist:** $0 de LLM salvo los pasos marcados `[PAGADO]`
> (generación de tags coloquiales en chunking, y las 2 evals finales). Aplicar archivos
> y correr probes es $0.

---

## 0. Regla de oro multi-ciudad (leer ANTES de empezar)

1. **Una ciudad nueva = soltar 8 archivos en `07-index/<CIUDAD>/`. CERO código nuevo.**
   No se toca `search.py`, `cache_db.py`, `api.py` ni `app.py`. El selector del cliente
   la detecta sola vía `router.ciudades.ciudades_disponibles()`.

2. **El nombre de la carpeta MANDA.** `07-index/GUADALAJARA/` ⇒ la clave canónica es
   `normalizar("GUADALAJARA") = "GUADALAJARA"` (ver `router/ciudades.py::normalizar`,
   que hace `upper().strip()`). Esa clave se usa para rutas, caché y filtro.

3. **🔴 TRAMPA #1 — el campo `ciudad` de CADA chunk DEBE ser EXACTAMENTE igual al
   nombre de la carpeta normalizado.** El filtro en memoria
   (`search.py` ~línea 1919) es una comparación EXACTA en mayúsculas:
   `chunk["ciudad"].strip().upper() == filtro`. No hay fuzzy, no hay alias para ciudades
   nuevas (el mapa `_ALIAS_CIUDAD` solo rescata a CDMX por su historia: su corpus mezcla
   `"CDMX"` y `"CIUDAD DE MEXICO"`). Si Guadalajara etiqueta unos chunks como
   `"GUADALAJARA"` y otros como `"GDL"` o `"GUADALAJARA, JAL"`, los segundos quedan
   **INVISIBLES** a la búsqueda. → **Un solo valor canónico, idéntico a la carpeta, en
   todos los chunks.**

4. **CDMX NO se migra.** Conserva su layout legacy disperso (`07-index/embeddings/` +
   `router/*.json`). Cero riesgo sobre la ciudad que ya funciona. Las ciudades nuevas usan
   el layout dedicado limpio (los 8 archivos juntos en una sola carpeta).

5. **`ciudad` viaja como PARÁMETRO POR-REQUEST, nunca "ciudad activa" global.** Eso ya
   está resuelto en el core (refactor strangler-fig cerrado, ver
   `HANDOFF_MULTICIUDAD_CIERRE.md`). No es trabajo de la ciudad nueva.

---

## 1. Los 8 archivos de `07-index/<CIUDAD>/`

| # | Archivo                    | Lo produce                                   | Tipo            | Fase v1 |
|---|----------------------------|----------------------------------------------|-----------------|---------|
| 1 | `metadata.json`            | `pipeline.py --fase 5/6/7 --ciudad <X>`      | AUTO            | 3-7     |
| 2 | `faiss_index.bin`          | `pipeline.py --fase 7 --ciudad <X>`          | AUTO (binario)  | 7       |
| 3 | `index_info.json`          | `pipeline.py --fase 7 --ciudad <X>`          | AUTO            | 7       |
| 4 | `catalogo_articulos.json`  | `router/construir_catalogo.py`               | AUTO (determ.)  | 5-6     |
| 5 | `mapa_reglamento.json`     | `router/construir_mapa_reglamento.py`        | AUTO + CURADO   | 6 / 9-10|
| 6 | `rag_config.json`          | categorías CURADAS + `derivar_keywords.py`   | CURADO + AUTO   | 7-9     |
| 7 | `lexico_coloquial.json`    | **EXPERTO LEGAL** (curado a mano)            | CURADO          | 8       |
| 8 | `reglas_caso.json`         | **EXPERTO LEGAL** (curado a mano)            | CURADO          | 10-11   |

Los 6 JSON que `router/ciudades.py::paths_ciudad` resuelve para una ciudad nueva son
#1, #4, #5, #6, #7, #8 (todos en `07-index/<CIUDAD>/`). Los 3 "binarios del índice"
que carga `search.py::cargar_indice` son #1, #2, #3. `metadata.json` cuenta en ambos
grupos → por eso son 8 archivos físicos, no 11.

> **Nota de portabilidad:** `index_info.json` guarda rutas ABSOLUTAS en `faiss_bin` y
> `metadata_json`, pero `cargar_indice` las IGNORA: resuelve el directorio vía
> `paths_ciudad(ciudad)["index_dir"]` y lee `faiss_index.bin`/`metadata.json` de ahí.
> Esas rutas absolutas son informativas. No son una trampa de portabilidad.

---

## 2. Archivo por archivo — campos obligatorios + criterio de calidad CDMX

### 1) `metadata.json` — el corpus (chunks structure-aware)
**Produce:** `pipeline.py --fase 5 --ciudad <X>` (chunk+enrich) → `--fase 6` (quality
gates) → `--fase 7` (indexa y persiste). Estructura: **lista** de chunks.

**Campos OBLIGATORIOS por chunk** (gate `REQUIRED_CHUNK_FIELDS` en `pipeline.py:116`;
rechaza el chunk si falta o viene vacío `"" / None / []`):
`id`, `documento`, `tipo_documento`, `ciudad`, `num_chunk`, `total_chunks`,
`source_path`, `hash_contenido`, `texto`. Además `len(texto) >= 80` (`MIN_CHUNK_CHARS`).

**Campos completos que emite el chunker CDMX** (replicar todos):
`id, documento, tipo_documento, source_path, ciudad, num_chunk, total_chunks,
offset_inicio, offset_fin, chars, chunking_strategy, capitulo, articulo, fraccion,
contexto_global, owner, version, sensitivity, tags, tags_contextuales, language,
fecha_creacion, texto, articulos_relacionados, hash_contenido`.

**Criterio de calidad que CDMX cumple:**
- `chunking_strategy = "structure_aware"` (o `"articulo"`): se divide por estructura
  lógica (artículo/sección), **NO** por corte ciego de caracteres → no destruye semántica
  (Fase 5.1/5.2).
- `contexto_global`: cada chunk lleva inyectado su contexto (documento, tipo, ciudad,
  título/jerarquía) → Contextual RAG (Fase 5.3).
- `tags_contextuales`: vocabulario coloquial ciudadano por chunk (corralón, grúa…) que
  cierra el "vocabulary mismatch" en lo que FAISS vectoriza. `[PAGADO]` (Haiku genera
  los tags durante chunking) — único costo LLM de la ingesta.
- `articulos_relacionados`: enlaces cruzados artículo↔artículo (Fase 5.4).
- `sensitivity`: nivel RBAC (`publico/interno/restringido/confidencial`) → el filtro de
  `buscar` ya respeta `usuario_nivel`.
- **`ciudad` = nombre de carpeta normalizado, idéntico en TODOS los chunks** (Regla de
  oro #3). Para una ciudad nueva NO repitas el desliz de CDMX (que mezcla dos valores).

**Verificación $0:** `python router/ciudades.py` no aplica; usar
`python -c "from router import ciudades; print(ciudades.existe('GUADALAJARA'))"` → `True`.

---

### 2) `faiss_index.bin` + 3) `index_info.json` — el índice vectorial
**Produce:** `pipeline.py --fase 7 --ciudad <X>` (modo append-aware: conserva chunks de
otras ciudades ya indexadas; re-indexa solo la ciudad pasada).

**`index_info.json` — campos:** `modelo_embedding`, `dimension`, `tipo_indice`,
`normalizacion`, `total_vectores`, `total_documentos`, `ciudades` (lista; **debe incluir
la ciudad nueva**), `chunk_size_config`, `overlap_config`, `quality_gates`,
`busqueda_hibrida`, `cache_semantico`, `faiss_bin`, `metadata_json`, `fecha_indexacion`.

**Criterio de calidad CDMX (no cambiar el modelo):**
- `modelo_embedding = "paraphrase-multilingual-MiniLM-L12-v2"` (cacheado local, $0).
- `dimension = 384`, `tipo_indice = "IndexFlatIP"`, `normalizacion = "L2 (coseno)"`.
- `quality_gates = "ok"` (la Fase 7 ABORTA si la Fase 6 falló).
- Cada reglamento vive en un FAISS **físicamente separado** → imposible cruce entre
  ciudades aunque hubiera un bug en el filtro en memoria.

---

### 4) `catalogo_articulos.json` — catálogo para el Router + BM25 a nivel artículo
**Produce:** `python router/construir_catalogo.py --ciudad <X>` (lee `metadata.json` de
esa ciudad vía `ciudades.paths_ciudad`, escribe el JSON en la carpeta de la ciudad).
Ya **parametrizado**: sin `--ciudad` → CDMX (layout legacy, salida byte-idéntica a antes).
Si el artículo "cajón de sastre" de la ciudad nueva no es el 70, pásalo con
`--cajon-sastre "<num>"` (o `--cajon-sastre ""` si no hay).

**Estructura:** `{ _meta, articulos: [...] }`. Cada artículo:
`articulo, capitulo, titulo_verbatim, terminos_clave[], n_chunks, total_chars,
es_cajon_sastre, chunk_ids[]`. `_meta`: `fuente, ciudad, total_articulos, total_chunks,
metodo`.

**Criterio de calidad CDMX:**
- **100 % determinístico y VERBATIM** del reglamento — nada inventado por un LLM.
- `titulo_verbatim`: frase literal del artículo (auditable contra la ley).
- `terminos_clave`: minados por TF-IDF inverso (frecuentes en ESTE artículo, raros en los
  demás) → discriminan de verdad.
- `es_cajon_sastre = True` para artículos basurero del chunker (no contaminan el router).
- `_meta.ciudad` correcto.

---

### 5) `mapa_reglamento.json` — mapa estructural anti-cita-inventada (verificador_grounding)
**Produce:** `python router/construir_mapa_reglamento.py --ciudad <X>`. Ya **parametrizado**:
sin `--ciudad` → CDMX (salida byte-idéntica, conserva la tabla curada del Art.67 + la
validación de anclas). Para ciudad nueva: coloca su `.txt` normalizado en
`07-index/<CIUDAD>/fuente_norm.txt` (o pásalo con `--fuente <ruta>`) y corre el builder.
La mitad AUTO (artículos/fracciones/derogados) se deriva sola. La tabla CURADA de remisión
(`remision_enumeracion`) sale **VACÍA con aviso en `_doc`**: la validación de anclas Art.67
es **CDMX-only** (son frases de la ley de CDMX; aplicarlas a otra ciudad fallaría con razón).
El experto legal local cura la enumeración taxativa de su ciudad usando
`_REMISION_CURADA`/`_ANCLAS_ART67` de CDMX como plantilla, y la ancla a su propia fuente.

**Campos:** `_doc, vertical, fuente, articulos_existentes[], articulos_derogados[],
fracciones_por_articulo{}, fracciones_derogadas{}, remision_enumeracion{},
remision_excepciones_art68[]` (renombrar al artículo de remisión que aplique a la ciudad).

**Criterio de calidad CDMX:**
- Mitad AUTO-derivada del `.txt` (artículos/fracciones, parse fiable de encabezados).
- Mitad CURADA y **anclada a la fuente**: la enumeración taxativa de remisión al corralón
  (en CDMX, Art.67) vive en prosa multi-salto frágil para regex → se codifica una tabla
  verificada por humano leyendo el texto.
- **El build VALIDA que frases literales clave SIGAN presentes** en el bloque fuente; si
  una reforma del reglamento las cambia, **falla RUIDOSAMENTE** en vez de producir un mapa
  silenciosamente erróneo. (Defiende contra el modo de falla #1: la cita inventada.)

---

### 6) `rag_config.json` — mapas de categoría/keywords (opcional pero recomendado)
**Produce:** categorías CURADAS a mano + `python derivar_keywords.py --ciudad <X>` (capa
aditiva de respaldo, TF-IDF df==1 desde el corpus; usar `--dry-run` para revisar antes).

**Estructura:** `{ _meta, categoria_articulos{}, categoria_keywords{}, arcos_estaticos{},
arts_prioritarios[], keywords_articulo_derivadas{} }`.

**Criterio de calidad CDMX:**
- `categoria_articulos` / `categoria_keywords`: ~17 categorías (velocidad, alcohol,
  estacionamiento, placas, licencia, motocicleta, menores…) mapeadas a artículos y a
  vocabulario ciudadano. CURADO por el experto.
- `keywords_articulo_derivadas`: capa ADITIVA y de respaldo; corre DESPUÉS del mapa curado
  y solo AGREGA semillas, nunca borra. Elimina la ceguera estructural caso-por-caso.
- `_meta.ciudad` correcto. El cap del pool (35) + seed priority + reranker mitigan el ruido.

---

### 7) `lexico_coloquial.json` — red coloquial concepto→artículos (CURADO, experto legal)
**Produce:** **a mano, el experto legal de la ciudad.** No hay builder automático: es
conocimiento local. (`_meta.como_editar` lo dice: "Eres el experto legal: agrega/ajusta
'triggers' en MINÚSCULAS…".)

**Estructura:** `{ _meta, conceptos: [...] }`. Cada concepto:
`concepto, triggers[] (regex en minúsculas), articulos[]`. `_meta` debe incluir
`evidencia_verbatim{}` que ancla cada mapeo a la cita literal del artículo.

**Criterio de calidad CDMX:**
- Red **DETERMINISTA** concepto-coloquial → artículos canónicos. Cierra el hueco donde
  FAISS no conecta jerga local con el artículo (placas foráneas→Art.62, corralón→Art.67…).
- Cada concepto trae `evidencia_verbatim`: por qué ese coloquialismo mapea a ese artículo,
  citando el texto. Auditable.
- **Es el archivo más dependiente de la ciudad** — la jerga de Guadalajara/Monterrey
  difiere de CDMX. Es donde el experto local aporta más valor.

---

### 8) `reglas_caso.json` — Capa A, verificación determinista post-generación (verificador_caso)
**Produce:** **a mano, el experto legal.** Es la "perilla" del blueprint anti-alucinación.

**Estructura:** `{ _doc, vertical, articulos_ruido[], _doc_ruido, hechos{}, reglas[] }`.
- `hechos{}`: por cada hecho (`sin_licencia`, `placas_foraneas`, `conduce_con_alcohol`,
  `accidente_con_lesionados`…) → `{ patrones[], excluir[], patrones_regex[] }` (detectores
  de hecho en la consulta del usuario).
- `reglas[]`: cada regla `{ id, si_hechos[], debe_contener{any:[]}, afirmacion_correcta,
  prohibido_afirmar[{patron}] }` (reglas multi-hop que FUERZAN o VETAN afirmaciones).
- `articulos_ruido[]`: artículos puramente definitorios (glosario) excluidos del contexto.

**Criterio de calidad CDMX:**
- Detectores de hecho robustos: combinan `patrones` (vocabulario amplio) + `patrones_regex`
  (p.ej. `\bmoto\b`) para no depender de frases literales exactas → FIX GLOBAL, no parche
  por-palabra.
- `excluir[]` por hecho evita falsos positivos (p.ej. "una cerveza" no dispara
  ebriedad manifiesta).
- `prohibido_afirmar` con regex caza la cita inventada ("no procede la remisión…").
- **Lección dura (ver memoria):** una regla que DETECTA/VETA no basta — si el caso exige
  que un artículo aparezca SÍ o SÍ, la Capa A debe FORZARLO vía `reglas_caso.json`, no solo
  vetarlo. Triaje de fallos: COSMÉTICO (cita truncada por max_tokens → fix global) vs
  GAP REAL (regla no fuerza el artículo).

---

## 3. Orden de ejecución para una ciudad nueva (Guadalajara, Monterrey…)

```bash
cd /home/leoncio13_/code/paso-cero && source venv/bin/activate

# A. INGESTA (Fases 3-7). Coloca el PDF del reglamento en 01-ocr/input/ primero.
#    Garantiza que CADA chunk lleve ciudad="GUADALAJARA" (= carpeta normalizada).
python pipeline.py --fase 3 --ciudad GUADALAJARA   # triage + OCR/parsing -> texto
python pipeline.py --fase 5 --ciudad GUADALAJARA   # chunk structure-aware + enrich [PAGADO: tags]
python pipeline.py --fase 6 --ciudad GUADALAJARA   # quality gates (campos + texto minimo)
python pipeline.py --fase 7 --ciudad GUADALAJARA   # embeddings + FAISS -> 3 binarios
#    => produce metadata.json, faiss_index.bin, index_info.json en 07-index/GUADALAJARA/

# B. BUILDERS DETERMINISTAS ($0). Ya PARAMETRIZADOS por --ciudad: cero edición manual.
#    Antes: coloca el .txt normalizado del reglamento en 07-index/GUADALAJARA/fuente_norm.txt
python router/construir_catalogo.py --ciudad GUADALAJARA        # -> 07-index/GUADALAJARA/catalogo_articulos.json
python router/construir_mapa_reglamento.py --ciudad GUADALAJARA # -> 07-index/GUADALAJARA/mapa_reglamento.json (remision queda PENDIENTE de curar)
python derivar_keywords.py --ciudad GUADALAJARA --dry-run   # revisar
python derivar_keywords.py --ciudad GUADALAJARA            # -> rag_config.json (capa derivada)

# C. CURADO MANUAL (experto legal local). Sin estos dos, responde peor.
#    Editar a mano en 07-index/GUADALAJARA/:
#      - lexico_coloquial.json   (jerga local -> articulos, con evidencia_verbatim)
#      - reglas_caso.json        (hechos + reglas multi-hop + prohibido_afirmar)
#    + categorias curadas en rag_config.json

# D. VERIFICACION $0 (toda debe pasar ANTES de cualquier eval pagada)
python -c "from router import ciudades; print(ciudades.ciudades_disponibles())"  # incluye GUADALAJARA
python -c "from router import ciudades as c; import json; p=c.paths_ciudad('GUADALAJARA'); \
print({k:(str(v) if not hasattr(v,'exists') else (str(v), v.exists())) for k,v in p.items()})"
python tests/_probe_bloque_e2e_multiciudad.py | grep RESULTADO   # aislamiento E2E OK ($0)
```

---

## 4. Quality gate de la ciudad nueva — semáforo final (todo $0 salvo el último bloque)

**Estructura / archivos**
- [ ] Existen los **8 archivos** en `07-index/<CIUDAD>/`.
- [ ] `ciudades.ciudades_disponibles()` lista la ciudad.
- [ ] `ciudades.existe('<CIUDAD>')` → `True`.

**Corpus (`metadata.json`)**
- [ ] **TODOS** los chunks: `ciudad == "<CIUDAD>"` exacto (= carpeta normalizada). 🔴 crítico.
- [ ] `chunking_strategy = structure_aware`; ningún chunk < 80 chars.
- [ ] Campos `REQUIRED_CHUNK_FIELDS` completos; `contexto_global`, `tags_contextuales`,
      `articulos_relacionados`, `sensitivity` presentes.

**Índice (`faiss_index.bin` / `index_info.json`)**
- [ ] `index_info.ciudades` incluye la ciudad; `modelo_embedding` = MiniLM-L12-v2; `dim 384`.
- [ ] `cargar_indice('<CIUDAD>')` carga sin error.

**Router / verificadores**
- [ ] `catalogo_articulos.json`: verbatim, `terminos_clave` por TF-IDF, `_meta.ciudad` ok.
- [ ] `mapa_reglamento.json`: build pasó la validación de anclas (no falló ruidosamente).
- [ ] `lexico_coloquial.json`: cada concepto con `triggers` regex + `evidencia_verbatim`.
- [ ] `reglas_caso.json`: hechos con `patrones`+`patrones_regex`+`excluir`; reglas con
      `debe_contener`/`prohibido_afirmar`; FUERZA artículos donde el caso lo exige.
- [ ] `rag_config.json`: categorías curadas + `keywords_articulo_derivadas` (capa aditiva).

**Aislamiento (regresión multi-ciudad)**
- [ ] `tests/_probe_bloque_e2e_multiciudad.py` → `RESULTADO OK` (sin contaminación cruzada).

**Solo ANTES de producir (PAGADO — pedir OK explícito, ver presupuesto):**
- [ ] `run_eval.py` (recuperación) verde para esta ciudad.
- [ ] `run_eval_generacion.py` (generación real con Sonnet, ~$0.027/caso) verde.
  > Recordatorio: un probe $0 verde **NO** garantiza que la generación pase. Correr AMBAS
  > evals. Append al `.jsonl` con guard (JSON+regex+no-dup+count) ANTES de pagar.

---

## 5. Mapa "fase v1 → artefacto v2" (para no perder ninguna mejora)

| Fase AGENTS.md                     | Artefacto v2 que la materializa                          |
|------------------------------------|----------------------------------------------------------|
| 3 Extracción/Triage/OCR            | `metadata.json` (texto limpio, structure-aware)          |
| 4 Limpieza/normalización           | dedup + hash_contenido + glosario (articulos_ruido)      |
| 5 Chunking + Enriquecimiento       | `chunking_strategy`, `contexto_global`, `tags_contextuales`, `articulos_relacionados` |
| 6 Quality gates + Gobernanza       | gate `REQUIRED_CHUNK_FIELDS` + `sensitivity` (RBAC)      |
| 7 Índice híbrido + caché           | `faiss_index.bin` + `index_info.json` + BM25 (`catalogo`)|
| 8 Query transformation (Step-back/HyDE) | runtime en `search.py` (no es archivo) + `lexico_coloquial.json` |
| 9 Retrieval + Reranking            | `catalogo_articulos.json` (BM25 art-level) + `rag_config.json` |
| 10 Bucle agéntico                  | `mapa_reglamento.json` + `reglas_caso.json` (suficiencia/grounding) |
| 11 Guardrails runtime + despliegue | `reglas_caso.json` (`prohibido_afirmar`) + evals          |
| 12 Generación de documentos        | fuera de la receta de corpus (capa de salida)            |

---

*Este documento es el estándar v2. Si al integrar una ciudad descubres un paso faltante o
un criterio nuevo, ACTUALIZA este checklist (es $0) en vez de re-derivarlo en otra sesión.*
