# PLAN — Integracion GUADALAJARA + Ley de Jalisco (piloto) al tabulador

> Documento de DISEÑO (referencia). La ejecucion arranca desde
> `HANDOFF_2026-07-02_37.md`. Este plan explica el POR QUE; el handoff da el COMO
> paso a paso. Fecha: 2026-07-02. Autor: sesion de diagnostico (Opus).

================================================================================
## 1. DECISION DE ARQUITECTURA (confirmada por el usuario)
================================================================================

Hallazgo de negocio (investigacion del usuario, jun/jul 2026):
- La **Ley de Movilidad y Transporte del Estado de Jalisco** rige ~90% de multas y
  extorsiones: velocidad, alcoholimetro, licencias, placas, grua/corralon,
  retencion de documentos, Policia Vial estatal, preferencias de paso, permisos
  provisionales, responsabilidad de menores.
- El **Reglamento municipal de Guadalajara** es NICHE: parquimetros, valet parking
  / acomodadores, arañas (inmovilizadores), estacionamiento en calle local,
  velocidades municipales especificas, zonas escolares municipales.

Por lo tanto (INVERSION respecto a la idea inicial de "Jalisco como overlay"):

  **Ley de Jalisco = CORPUS BASE de la ciudad, con grounding COMPLETO.**
  **Reglamento GDL = OVERLAY interno gateado por vocabulario, renombrado GDL-.**

Esto reusa EXACTAMENTE tres patrones ya en verde en produccion:
- `CDMX` (base grounded) + `DERECHOS-CIUDADANOS` (overlay renombrado `CPEUM-`).
- `CARRETERAS-FEDERAL` (base grounded) + `CARRETERAS-FEDERAL-AEROPUERTO`
  (overlay renombrado `AERO-`).
- `CARRETERAS-FEDERAL` + `servicios_auxiliares` (overlay `SA-`).

No se toca NADA del core (`search.py`, `pipeline.py`, chunker). Cero cambio a las
reglas de chunking inteligente. El unico "choque" real (mismo numero de articulo,
contenido distinto) ocurre SOLO en el agrupador del generador
(`search.py:3355`, agrupa por el string del numero de articulo) y se neutraliza
con el rename de prefijo, idéntico a AERO-/CPEUM-/SA-.

================================================================================
## 2. COLECCIONES QUE RESULTAN (piloto = solo Guadalajara)
================================================================================

| Coleccion en disco               | Contenido                    | Rol                          | Grounding | Seleccionable por usuario |
|----------------------------------|------------------------------|------------------------------|-----------|---------------------------|
| `07-index/GUADALAJARA/`          | Ley de Jalisco (corpus base) | Base de la ciudad (90%)      | SI (mapa completo) | SI (menu ciudad)   |
| `07-index/GUADALAJARA-MUNICIPAL/`| Reglamento municipal GDL     | Overlay gateado por vocab.   | NO (rename GDL-)   | NO (interna)       |
| `07-index/DERECHOS-CIUDADANOS/`  | (ya existe)                  | Overlay constitucional       | NO (rename CPEUM-) | NO (ya auto-aplica)|

- `DERECHOS-CIUDADANOS` YA se auto-aplica a GUADALAJARA: no esta en
  `router/derechos._EXCLUIDAS`. Cero trabajo.
- La "ciudad" GUADALAJARA tiene como corpus base el texto de la Ley de Jalisco
  PORQUE es lo que rige el 90%. Semanticamente correcto: "lo que aplica al
  conductor en Guadalajara" = Ley estatal (base) + reglamento municipal (nicho).
- ZAPOPAN (fase posterior) = otra copia de Ley de Jalisco como base +
  `ZAPOPAN-MUNICIPAL` overlay. Duplicar Jalisco cuesta **$0** (embeddings locales
  MiniLM) y unos MB de disco; a cambio cada FAISS queda 100% aislado.

================================================================================
## 3. COSTOS — AUDITADO (grep dirigido, $0)
================================================================================

TODO el build es **$0**. Verificado contra el codigo real:
- **OCR**: `pipeline.py` usa `pdfplumber` / `PyPDF2` / `pytesseract` LOCALES. Sin AWS
  Textract, sin API de pago.
- **Embeddings**: modelo local `paraphrase-multilingual-MiniLM-L12-v2` (cacheado).
- **Enrich estandar (fase 5)**: `inferir_tags_contextuales()` es un diccionario
  DETERMINISTA (`TAGS_CONTEXTUALES` en pipeline.py). NO llama LLM.
- **`enriquecedor_contextual.py` (Haiku)**: es OPCIONAL y NO se corrio en ninguna
  coleccion de referencia (verificado: `articulos_relacionados` = 0 chunks tanto en
  CDMX como en CARRETERAS-FEDERAL). NO se usa en este build.
- **Artefactos de blindaje**: `construir_catalogo.py` (tf-idf determinista,
  `metodo=deterministico_verbatim_tfidf`), `construir_mapa_reglamento.py`
  (regex sobre fuente), `derivar_keywords.py` (tf determinista). Ninguno gasta.

El unico gasto del proyecto llega en el **Handoff 2**: correr
`tests/harness_produccion.py --si` + las 15 consultas de prueba. Eso se hace en
sesion nueva y con OK explicito del usuario (regla #3 de AGENTS.md).

================================================================================
## 4. LOS "6 ARCHIVOS DE BLINDAJE" POR COLECCION
================================================================================

Una coleccion queda lista para produccion con estos artefactos en
`07-index/<COLECCION>/`:

1. `metadata.json`         — corpus/chunks. Lo escribe `pipeline.py --fase 7`.
2. `faiss_index.bin`       — indice vectorial. Lo escribe `pipeline.py --fase 7`.
3. `index_info.json`       — metadatos del indice. Lo escribe `pipeline.py --fase 7`.
4. `catalogo_articulos.json` — `router/construir_catalogo.py --ciudad <C>` ($0).
5. `mapa_reglamento.json`  — `router/construir_mapa_reglamento.py --ciudad <C>`
                             (requiere `fuente_norm.txt` en la carpeta) ($0).
6. `lexico_coloquial.json` — CURACION MANUAL determinista (regex concepto->arts).
                             Degrada seguro si falta (retriever_router try/except).
7. `reglas_caso.json`      — CURACION MANUAL (tabla de reglas multi-hop). Degrada
                             seguro si falta (verificador_caso estructura vacia).
8. `rag_config.json` (opc) — `derivar_keywords.py --ciudad <C>` agrega
                             `keywords_articulo_derivadas` ($0).

Notas:
- 4, 5, 7 aplican a la BASE grounded (GUADALAJARA=Ley de Jalisco). El mapa (5) es
  el que da el escudo anti-alucinacion.
- El OVERLAY (`GUADALAJARA-MUNICIPAL`) solo necesita 1-3 (corpus+faiss+info),
  igual que `CARRETERAS-FEDERAL-AEROPUERTO` (que solo tiene esos 3). NO lleva mapa
  a proposito: el rename `GDL-` exime al grounding (identico a AERO-).
- `lexico_coloquial.json` (6) y `reglas_caso.json` (7) son CURACION: se escriben a
  mano copiando el patron de `07-index/CARRETERAS-FEDERAL/`. Arrancan opcionales
  (el sistema degrada seguro) y se rellenan con las 5 Reglas de Blindaje DESPUES
  de tener corpus (para grep-confirmar que el termino esta en la fuente).

================================================================================
## 5. PITFALL CRITICO DEL PIPELINE (aislamiento de input)
================================================================================

`pipeline.py` hace `glob("*.pdf")` sobre `01-ocr/input/` y `glob("*_norm.txt")`
sobre los intermedios. Si dos PDFs conviven en el input, sus chunks se MEZCLAN en
UNA sola coleccion. Para construir colecciones SEPARADAS hay que procesar **un PDF
a la vez de punta a punta**, limpiando los directorios intermedios entre builds.

Directorios intermedios a limpiar entre colecciones:
- `01-ocr/output/extracted/`
- `02-consolidate/**`
- `03-clean-normalize/**`
- `04-chunk-enrich/output/chunks/` y `04-chunk-enrich/metadata/`
- `05-quality-gates/output/validated/`

Los PDFs YA PROCESADOS de otras colecciones (`reglamento-de-transito-cdmx.pdf`,
`reglamento-de-transito-en-carreteras-y-puentes-de-jurisdiccion-federal.pdf`) y el
de Zapopan (`Gaceta_Vol_XXXII_No_168...pdf`) se sacan del input durante el piloto
y se restauran al final. NUNCA se re-procesan (romperia CDMX/Federal en verde).

================================================================================
## 6. CABLEADO DEL OVERLAY MUNICIPAL (router/guadalajara.py)
================================================================================

Se crea `router/guadalajara.py` clonando el patron de `router/aeropuerto.py`:
- `COLECCION = "GUADALAJARA-MUNICIPAL"`.
- `gate(query)`: regex de vocabulario municipal (parquimetro, valet, acomodador,
  araña, inmovilizador, estacionar en calle, zona escolar municipal, etc.).
- `_fetch()`: FAISS+BM25 sobre la coleccion municipal, renombra
  `articulo -> "GDL-<n>"` (evita choque con el Art.<n> de Jalisco y exime
  grounding), score alto para sobrevivir el agrupador.
- `recuperar_aumentado()` / `aumentar()`: fusiona municipal DESPUES de la base
  Jalisco. Salida compatible `(chunks, meta)`.
- Call-site: en `api.py._recuperar_base()` y su paridad en `app.py` + harness,
  con guarda `ciudad.startswith("GUADALAJARA")`. Aislado: si la coleccion no existe
  es no-op.

Este archivo se ESCRIBE en el Handoff 1 (es $0), pero su AFINACION de triggers y
las 5 Reglas de Blindaje se validan en el Handoff 2 contra el corpus real.

================================================================================
## 7. LAS 5 REGLAS DE BLINDAJE — FASE 2 (Handoff 2), NO ahora
================================================================================

Reglas de negocio deterministas (patron `reglas_caso.json` + `_anotar_pesos`):
- A. Araña solo por reincidencia (Reglamento GDL Art.158-I / Art.165).
- B. Grua se detiene si llegas antes de que arranque (Ley Jalisco Art.170-IV).
- C. Prohibido retener documentos de particular (Ley Jalisco Art.173).
- D. Alcohol doble vara: 0.25 particular vs 0 plataformas (Ley Jalisco Art.72 / 67-XIII).
- E. Valet responsable directo (Reglamento GDL Art.120 / Art.124-VII-e).

REGLA DE ORO (memoria del usuario): antes de codificar CUALQUIER regla, hacer
`grep` al corpus para confirmar que el articulo/termino existe en la fuente
(grounded, no inventado). El corpus no existe hasta terminar el Handoff 1, por eso
estas reglas son Handoff 2. Los numeros de articulo de arriba vienen de NotebookLM
y DEBEN verificarse contra el OCR real antes de escribirse.
