# DIAGNÓSTICO + PLAYBOOK — Ingeniería de Data para Agencia Aduanal (COMEX)
> Fecha: 2026-07-17. Autor: Hermes (Fase Paso Cero 1-4 del NUEVO dominio).
> Estado: **BORRADOR PARA APROBACIÓN**. $0 gastado (solo lectura + escritura de este .md).
> NO se ha tocado código ni corrido harness/evals/Sonnet. Nada se ejecuta hasta tu OK.

---

## 0) TL;DR (lo esencial en 6 líneas)

- Corpus nuevo entregado: **93 PDFs, 111 MB, 6,458 páginas** en
  `C:\Users\Admin\Documents\leyes para genera carta porte`.
- **Buena noticia #1:** CERO documentos escaneados. Todos traen capa de texto nativa
  → casi no hay OCR pesado (Fase 3 se simplifica ~90%).
- **Buena noticia #2:** ya tienes un pipeline maduro de 7 fases (01-ocr → 07-index) y
  el patrón "structured-data → JSON lookup determinista, NO FAISS" ya probado en el B2B vial.
- **Hallazgo clave:** este corpus NO es homogéneo. Se parte en **3 naturalezas** que van a
  **3 destinos distintos**. Meter todo a FAISS sería el error #1. (Detalle en §3.)
- Este dominio (COMEX / aduanas) es **independiente** del dominio vial. Debe vivir en su
  propio árbol de índices, sin contaminar los índices viales ni el harness vial.
- Playbook propuesto abajo (§5): 6 pasos, todos $0 salvo el paso de indexar embeddings.

---

## 1) QUÉ PIDES (los 7 puntos → traducidos a data que hay que tener lista)

Tu meta es un motor que genere **Pedimentos, Carta Porte, MVE, Certificados de Origen**
y controle **Anexo 24 + clasificación arancelaria**. Para que eso funcione, la data se
divide por FUNCIÓN, no por archivo:

| # | Entregable del programa | Qué data necesita | De dónde sale (en tu corpus) |
|---|---|---|---|
| 1 | Ingesta de insumos (CFDI, BL, MVE, RRNAs) | Reglas de validación + catálogos de claves | CFF (29-A), Ley Aduanera, Anexo 22, Apéndices |
| 2 | Estructura pedimento (Anexo 22) | **Campos, bloques, longitudes, apéndices de claves** | `Anexo22delasRGCEpara2026.pdf` (133 pp) + su 1ra modif. |
| 3 | Transmisión SEA (firma, M3/SAAI, prevalidación) | Reglas sintácticas M3, CR/LF, Art.16-A | RGCE 2026, Anexo 22 (layout), CFF |
| 4 | Blindaje 2026 (IMMEX/A24, consolidados, DODA) | Reglas RGCE + Anexo 24 (control inventarios) | `Anexo24delasRGCEpara2026`, RGCE, RFA2026 |
| 5 | Carta Porte (traslado nacional) | Reglas RMF cap. Carta Porte, límite 30km, Art.29-A CFF | RMF 2026 + Anexos RMF, CFF |
| 6 | Certificados de origen (T-MEC, ALADI) | Reglas de origen, NALADINA vs SA | RGCE, tratados (¿faltan? ver §6 GAPS) |
| 7 | Clasificación arancelaria / merciología | TIGIE, Reglas Generales, Notas Explicativas | **NO está el archivo TIGIE completo** (ver §6 GAPS) |

**Conclusión de §1:** el corpus cubre bien pedimento/RGCE/RMF/CFF, pero hay **huecos**
(TIGIE completa, tratados de origen, layout M3/SAAI oficial). Listados en §6.

---

## 2) QUÉ HAY (inventario clasificado del corpus nuevo)

Los 93 PDFs se agrupan así (por peso/páginas reales medidas hoy):

**A. Núcleo normativo (texto denso → candidato RAG):**
- `CFF.pdf` (377 pp) — Código Fiscal (Art. 29-A carta porte, 19-A firma).
- `ReglasGeneralesComercioExteriorpara2026.pdf` (414 pp) + `1raRMRGCEpara2026` (478 pp)
  + modificaciones 2a RM.
- `RMF_2026-DOF-28122025.pdf` (666 pp) + 16 versiones anticipadas de la 1a RM RMF.
- `Reg_LAdua.pdf` (90 pp) — Reglamento Ley Aduanera. `LCPAF.pdf`, `RFA2026`.

**B. Catálogos / tablas / claves (structured-data → JSON lookup, NO FAISS):**
- `Anexo22delasRGCEpara2026.pdf` (133 pp) = **el formato del pedimento + apéndices de
  claves** (país, moneda, incrementables, etc.). ESTE es el corazón del punto 2.
- `Anexo_22_RMF2026` (catálogos RMF), Anexos 1-30 RGCE y 1-30 RMF: en su mayoría son
  tablas de claves, formatos, catálogos → lookup determinista.

**C. Ruido / versionado (hay que elegir cuál manda):**
- 16 "versiones anticipadas" de la 1a RM RMF 2026 (Segunda…DécimaQuinta). Son
  BORRADORES progresivos. **Solo la más reciente + la publicada en DOF mandan.**
- Duplicados con `(1)` en el nombre y `Anexo22...2025` vs `2026` (el 2025 es histórico).

**Métrica de deduplicación esperada:** de 93 PDFs, ~20-25 son versiones anticipadas o
duplicados que se archivan, no se indexan. Corpus efectivo ≈ 68-73 documentos.

---

## 3) EL HALLAZGO CENTRAL — 3 naturalezas, 3 destinos

Esta es la decisión de arquitectura más importante y por la que pido tu aprobación ANTES
de mover nada. Repetimos la lección ya probada en el B2B vial (memoria:
`structured-data-lookup-pattern`): **no todo va a FAISS.**

```
                        CORPUS COMEX (93 PDFs)
                               │
        ┌──────────────────────┼───────────────────────┐
        ▼                      ▼                        ▼
  (1) TEXTO NORMATIVO    (2) CATÁLOGOS/TABLAS      (3) PLANTILLAS DE SALIDA
  "¿qué dice la ley?"    "¿cuál es la clave X?"    "genera el documento"
        │                      │                        │
   RAG semántico          JSON lookup                Motor de plantillas
   (FAISS + BM25)         DETERMINISTA               (mapeo campo→valor)
        │                 (0% alucinación,               │
        ▼                  0 costo LLM)                  ▼
  Índice COMEX-NORMAS         │                    DOCX/PDF/XML M3-SAAI
  (RGCE, RMF, CFF,           ▼                     (Fase 12 futura)
   Reg.Aduanera)      Índice COMEX-CATALOGOS
                      (Anexo 22 apéndices,
                       claves país/moneda/
                       fracción, NICO)
```

**Por qué importa:** una fracción arancelaria mal declarada = infracción grave Art.184-A,
multa hasta $106,970 MXN (tú mismo lo señalaste). Eso **NUNCA** puede salir de un LLM que
"recuerda" una clave — tiene que salir de un catálogo determinista con la clave exacta.
FAISS es para "¿qué regla aplica?"; el catálogo es para "¿cuál es el código exacto?".

---

## 4) DÓNDE VA CADA COSA (estructura propuesta)

Reutilizamos el pipeline existente (01-ocr → 07-index) pero con un **árbol de índices COMEX
separado**, para no tocar los índices viales ni su harness.

```
paso-cero/
├── 01-ocr/input/comex/          ← PDFs fuente COMEX (copiados desde Windows)
├── 07-index/
│   ├── COMEX-NORMAS/            ← RAG: CFF, RGCE, RMF, Reg.Aduanera (texto denso)
│   ├── COMEX-CATALOGOS/         ← JSON lookup: Anexo 22 apéndices, claves
│   ├── COMEX-CARTA-PORTE/       ← RAG dirigido: cap. Carta Porte RMF + Art.29-A CFF
│   └── (índices viales EXISTENTES intactos: CARRETERAS-FEDERAL, etc.)
├── data/comex/
│   ├── catalogos/              ← JSON deterministas (pais.json, moneda.json, ...)
│   ├── plantillas/             ← DOCX/XML de pedimento, carta porte (Fase 12)
│   └── _archivo_versiones/     ← versiones anticipadas RMF que NO se indexan
└── docs/handoffs_comex/         ← handoffs numerados del dominio COMEX (separados)
```

**Regla de aislamiento (igual que CONSTITUCION va sola):** el dominio COMEX NUNCA se fusiona
con los índices viales. Son negocios distintos (agencia aduanal ≠ defensa vial).

---

## 5) PLAYBOOK PROPUESTO (6 pasos — pido OK para ejecutar)

Cada paso marca su costo. Los $0 los puedo hacer de corrido; el único que gasta es el
paso 5 (embeddings, y es barato/local, no Sonnet). El harness vial NO se toca.

| Paso | Qué hace | Costo | Fase Paso Cero |
|---|---|---|---|
| **P1** | Copiar 93 PDFs a `01-ocr/input/comex/` + `_archivo_versiones/` para las anticipadas. Generar manifiesto CSV (nombre, páginas, sha256, naturaleza A/B/C, versión-manda sí/no). | $0 | 1-2 |
| **P2** | Extraer texto nativo (PyPDF2/pdfplumber, ya en venv — sin OCR pesado). Consolidar a .md/.json en `02-consolidate`. | $0 | 3 |
| **P3** | Deduplicar versiones anticipadas RMF (dejar la vigente), normalizar encoding, unificar nomenclatura. Reporte de qué se archivó y por qué. | $0 | 4 |
| **P4** | **Extraer catálogos del Anexo 22** (apéndices de claves país/moneda/incrementables) a JSON deterministas en `data/comex/catalogos/`. Este es el activo más valioso del punto 2. | $0 | 5 (structured) |
| **P5** | Chunking legal de la parte NORMATIVA (CFF/RGCE/RMF) + generar embeddings → `07-index/COMEX-NORMAS`. Reusa `chunking_legal_semantico_v2`. | ~$0 (embeddings locales) | 5-7 |
| **P6** | Quality gate COMEX propio (cobertura de los 7 puntos, catálogos completos) + handoff #1 COMEX + red de seguridad separada. | $0 | 6 |

**Lo que NO incluye este playbook (fases posteriores, con su propio OK):**
- Motor de generación de documentos (Fase 12: DOCX/XML M3-SAAI, firma e.firma).
- Conexión a VUCEM/BUSEM/prevalidadores (integración externa, no data engineering).
- Perito merciológico / clasificación TIGIE (requiere conseguir la TIGIE, ver §6).

---

## 6) GAPS — data que te FALTA para triunfar en los 7 puntos

Antes de que el programa pueda funcionar completo, faltan estas fuentes (no están en los 93 PDFs):

1. **TIGIE completa** (Tarifa de la Ley de los Impuestos Generales de Importación y
   Exportación) — indispensable para clasificación arancelaria (punto 7). Es un documento
   enorme aparte. **Sin esto el "perito merciológico" no puede clasificar.**
2. **Notas Explicativas de la TIGIE** — para las Reglas Generales de clasificación.
3. **Textos de tratados de origen** (T-MEC, ALADI) con sus reglas de origen — para punto 6.
4. **Layout oficial M3/SAAI** (manual técnico del SAT) — para el punto 3 (sintaxis de
   transmisión, CR/LF por campo). El Anexo 22 da el formato del pedimento pero el manual
   M3 de intercambio es un documento técnico separado.
5. **Apéndice 4 (claves de país)** y demás apéndices — confirmar que vienen COMPLETOS
   dentro del Anexo 22 (P4 lo verificará; si no, hay que conseguirlos).
6. **CFDI/BL/factura de ejemplo reales** — para entrenar/validar la extracción de insumos
   (punto 1). Aunque sea 2-3 ejemplos anonimizados.

Recomendación: podemos arrancar P1-P6 YA con lo que hay (cubre pedimento + carta porte +
RGCE + RMF), y en paralelo tú consigues TIGIE + tratados para la fase de clasificación.

---

## 7) RED DE SEGURIDAD (no-regresión para el dominio nuevo)

El harness vial (`tests/harness_produccion.py`) **NO cubre COMEX y no debe modificarse**.
Propongo, cuando lleguemos a P5-P6, un guardián separado `tests/harness_comex.py` con
casos GOLD del nuevo dominio (ej: "¿qué es el bloque general del pedimento?", "clave de
incrementable X", "¿aplica límite 30km carta porte?"). Mientras solo hacemos ingesta
(P1-P4, sin generación), el riesgo de regresión es nulo porque no tocamos search.py ni los
índices viales.

---

## 8) DECISIONES QUE NECESITO DE TI (para aprobar)

1. **¿Apruebas la separación en 3 naturalezas y el árbol `07-index/COMEX-*`?** (§3-§4)
2. **¿Arrancamos P1-P4 ($0, sin gastar nada) ya, y dejamos P5 (embeddings) para cuando
   P1-P4 estén verdes?**
3. **¿Los GAPS de §6 (TIGIE, tratados, M3) los consigues tú** mientras yo hago la ingesta
   de lo que ya hay?
4. **¿Confirmas que COMEX vive aislado del dominio vial** (índices, handoffs y harness
   separados)?

Sin tu OK no ejecuto nada. Dime "adelante con P1-P4" (o ajusta lo que quieras) y arranco
solo con los pasos $0.
