# HANDOFF_CORPUS_2026-08-05_1 — Pipeline de completado de librerías (COMEX + FISCAL-SAT) y clasificador multi-rama

Fecha: 5 agosto 2026
Handoff anterior relacionado: HANDOFF_EVAL_2026-08-04_11.md (Boost por Documento Nombrado — YA IMPLEMENTADO, ver §0).
Docs base: docs/AUDITORIA_LIBRERIA_JURIDICA_2026-07-28.md, docs/GAP_CORPUS_COMEX_2026-07-30.json,
           docs/INVENTARIO_CORPUS_POR_FAISS.md, docs/DEDUP_LEYES_COMPARTIDAS_2026-07-29.md
Estado: **EJECUTABLE DESDE CERO. Este handoff es autocontenido — no requiere el contexto de la sesión que lo generó.**

---

## 0. QUÉ YA ESTÁ HECHO (no rehacer)

En la sesión del 2026-08-04/05 se implementó y verificó ($0) el **Boost por Documento Nombrado**
(handoff #11 Opción 1). NO forma parte de este handoff pero se menciona para que no lo toques:

- `router/documentos_nombrados.py` (NUEVO): dicc POR RAMA nombre-de-ley→campo `documento`.
- `search.py` en `buscar()` (~L2916): detecta docs nombrados → FAISS+BM25 restringido a esos
  chunks → suma listas al mismo `_rrf_fusion_multi`. Gate: solo FISCAL-SAT/COMEX tienen mapa →
  vial intacto. Verificado $0 (`scripts/_probe_boost_doc.py`, `scripts/_probe_boost_efecto_rrf.py`:
  Ley_IVA 3→12 chunks en top-12; Ley_Aduanera rank 5→1). Harness `scripts/_eval_fiscal_comex_handoff11.py`.
- **Nada commiteado** (working tree sucio de semanas — ver §8 del handoff #11). No commitear sin
  gate vial si tocas código compartido (AGENTS.md #1).

**El resultado del harness #11 (boost end-to-end) queda en `/tmp/harness_h11_out.txt` y
`/tmp/eval_fiscal_comex_handoff11.jsonl`.** Si vas a decidir sobre corpus, léelo primero: te dice
qué queries siguen fallando por RANKING (no por ausencia de PDF).

---

## 1. OBJETIVO DE ESTE HANDOFF

Completar las librerías **COMEX** y **FISCAL-SAT** con TODOS los documentos que les faltan, de
forma organizada por área del derecho, sin duplicar lo ya indexado, y dejar un pipeline reutilizable
para montar ramas futuras (CORPORATIVO, LABORAL+, AMPARO, etc.).

El dev propuso: (a) un asistente Haiku que evalúe partes de cada documento y lo clasifique por área
del derecho, y (b) un agente que descargue cada documento. Este handoff evalúa ese enfoque y define
el camino más conveniente (spoiler: descarga determinista + clasificación Haiku SOLO donde haga
falta; el 90% no necesita LLM).

Fuentes que dio el dev:
- Órdenes jurídicos federal: http://www.ordenjuridico.gob.mx/ambfed.php
- Cámara de Diputados (biblioteca de leyes, PDFs directos): https://www.diputados.gob.mx/LeyesBiblio/index.htm
- Catálogo Mexicano de Normas (NOMs, economía): https://platiica.economia.gob.mx/normalizacion/catalogo-mexicano-de-normaswd_asp-id29/
- Jurisprudencias / tesis SCJN: https://sjf2.scjn.gob.mx/busqueda-principal-tesis

---

## 2. DECISIÓN DE ARQUITECTURA (el "camino más conveniente")

### 2.1 NO clasificar con LLM lo que ya sabemos de antemano
La mayoría de los documentos federales tienen **clave y rama conocidas** (LISR=fiscal, LGSM=corporativo,
Ley Aduanera=comex...). Clasificar eso con Haiku es quemar dinero sin ganancia. La AUDITORIA_LIBRERIA_JURIDICA
ya tiene el mapeo ley→rama hecho a mano (§3 de ese doc). **Regla: descarga determinista por
manifiesto curado; Haiku SOLO para el residuo ambiguo.**

### 2.2 Pipeline en 4 etapas (cada una $0 salvo la E3 opcional)

```
E1  MANIFIESTO CURADO (manifest.yaml)        $0   — humano+auditoría define url→archivo→rama(s)
E2  DESCARGADOR DETERMINISTA (script)        $0   — wget/requests con validación tamaño+MIME+hash
E3  CLASIFICADOR HAIKU (solo residuo)      ~$0.01/doc — SOLO docs sin rama en el manifiesto
E4  INGESTA→FAISS (pipeline.py existente)   local — reindex por rama con el chunker v2
```

- **E1 Manifiesto** `corpus/manifest.yaml`: la FUENTE ÚNICA DE LA VERDAD. Un registro por documento:
  ```yaml
  - clave: LISR
    nombre: "Ley del Impuesto Sobre la Renta"
    url: "https://www.diputados.gob.mx/LeyesBiblio/pdf/LISR.pdf"
    ramas: [FISCAL-SAT]          # DUEÑA primero; añadir consumidoras si aplica
    documento: "Ley_ISR"          # EXACTO como debe quedar el campo `documento` en metadata
    sha256: ""                    # se llena tras primera descarga (para detectar cambios DOF)
    estado: indexado|pendiente|descargado
  ```
  Arrancar copiando el mapeo YA hecho: AUDITORIA_LIBRERIA_JURIDICA §3 (URLs diputados) +
  GAP_CORPUS_COMEX_2026-07-30.json (188 docs carta porte/RGCE/anexos con nombres exactos).

- **E2 Descargador** `scripts/corpus_descargar.py`: lee manifest.yaml, descarga solo `estado: pendiente`,
  valida (size>50KB, MIME=pdf/docx/xlsx, no HTML de error), calcula sha256, actualiza estado→descargado.
  Idempotente: no re-descarga lo ya bajado salvo `--forzar`. Guarda en `corpus/<RAMA>/raw_pdfs/`.
  Fuentes con PDF directo (diputados) → trivial. Fuentes sin PDF directo (SCJN tesis, catálogo NOM)
  → ver §4 (requieren navegador/API, tratarlas aparte, NO bloquear el 90% fácil).

- **E3 Clasificador Haiku** `scripts/corpus_clasificar.py` (OPCIONAL, solo residuo): para un doc SIN
  `ramas` en el manifiesto, extrae las primeras ~3 páginas de texto + título, y pregunta a Haiku
  "¿a qué rama(s) del derecho pertenece de esta lista fija: [FISCAL-SAT, COMEX, CORPORATIVO, LABORAL,
  CONST-AMPARO, CIVIL-MERCANTIL, ADMINISTRATIVO, SEG-SOCIAL]?". Devuelve rama(s) + confianza. El humano
  revisa y confirma en el manifiesto. NO clasificar en automático sin revisión (un PDF mal clasificado
  contamina un FAISS entero).

- **E4 Ingesta** = pipeline YA existente. Patrón probado en `scripts/_build_fiscal_sat.sh`:
  copiar PDFs a `01-ocr/input/` con NOMBRE DESCRIPTIVO (= campo `documento`), luego
  `venv/bin/python pipeline.py --fase {1,3,4,5,7} --ciudad <RAMA>`. Fase 5 usa el chunker v2
  (structure_aware) — NO el numeral. Fase 7 = embeddings locales + FAISS ($0, sin API).

### 2.3 Por qué este camino y no "dos agentes autónomos"
- Determinista = reproducible, auditable, sin costo por corrida, sin alucinación de clasificación.
- El manifiesto es un artefacto que sobrevive sesiones y sirve para el monitor DOF futuro (una ley
  nueva = una línea nueva; el sha256 detecta reformas).
- Haiku queda como herramienta de borde, no como pieza crítica del pipeline.

---

## 3. DEDUP — QUÉ YA TENEMOS (no volver a indexar)

**Antes de descargar/indexar cualquier cosa, correr el inventario $0** para no duplicar. La verdad
vive en `07-index/<RAMA>/metadata.json` (campo `documento`). Estado a 2026-08-04:

FISCAL-SAT (21,141 chunks, 12 docs) YA INDEXADOS:
  Codigo_Fiscal_Federacion, RMF_2026-DOF-28122025, Ley_ISR, Reglamento_LISR, Ley_IVA,
  Reglamento_LIVA, Ley_IEPS, Reglamento_LIEPS, Ley_Federal_de_Derechos, Ley_Antilavado,
  Ley_del_SAT, Reglamento_CFF.
  → FISCAL-SAT está prácticamente COMPLETA para su núcleo. Falta confirmar 1a RM RMF 2026
    (versión DOF final) si el negocio la requiere. NO re-descargar los 12 de arriba.

COMEX (19,003 chunks, 122 docs) YA INDEXADOS: núcleo aduanero + fiscal-aduanero + LIGIE + T-MEC
  completo + Carta Porte. Ver lista completa en docs/INVENTARIO_CORPUS_POR_FAISS.md §1.
  GAPS REALES de COMEX (de GAP_CORPUS_COMEX_2026-07-30.json, 179 archivos "faltantes"): OJO — la
  auditoría del INVENTARIO §2 DEMOSTRÓ que los 6 declines COMEX del handoff #5 NO eran falta de PDF
  sino metadata rota + ranking. **Antes de indexar los 179, verificar con grep cuáles YA están por
  texto** (muchos anexos RGCE ya están). Candidatos reales a faltar: catálogos .xls (grupo B),
  aranceles tabulares .xlsx (grupo D), manuales VUCEM (grupo F), algunas NOMs (grupo I).

Script de dedup $0 (correr primero, escupe qué del manifiesto ya está):
```python
# scripts/corpus_dedup.py  — pseudocódigo
import json
for rama in ["FISCAL-SAT", "COMEX"]:
    meta = json.load(open(f"07-index/{rama}/metadata.json"))
    ya = set(c.get("documento","") for c in (meta if isinstance(meta,list) else meta))
    # comparar contra manifest.yaml[ramas==rama][documento]; imprimir faltantes reales
```

---

## 4. FUENTES DIFÍCILES (no bloquean el 90% fácil)

- **diputados.gob.mx/LeyesBiblio**: PDF directo, patrón `/pdf/<CLAVE>.pdf`. FÁCIL (wget). Cubre casi
  todo FISCAL/CORPORATIVO/LABORAL/AMPARO/CIVIL. Empezar por aquí.
- **ordenjuridico.gob.mx/ambfed.php**: catálogo federal; enlaces a PDFs pero estructura de listado.
  Requiere scrapear el índice (browser o requests+parseo HTML). Útil como respaldo/segunda fuente.
- **platiica.economia.gob.mx (catálogo NOMs)**: NOMs no están en diputados. Portal con buscador;
  probablemente requiera navegador (browser_navigate) o su API si existe. Grupo I del GAP_CORPUS
  (NOM-050, 051, 141, 004, 015, 024). Tratar como lote aparte.
- **sjf2.scjn.gob.mx (tesis/jurisprudencia)**: SPA con API JSON detrás (busqueda-principal-tesis).
  Inspeccionar llamadas XHR con browser_console. Las tesis son un CORPUS NUEVO (no ley), decidir con
  el dev si van a un FAISS "JURISPRUDENCIA" separado o como apoyo por rama. NO mezclar con leyes sin
  metadata que distinga tesis vs ley (afecta al guardrail de groundedness).

---

## 5. ESTRUCTURA DE CARPETAS (por área del derecho)

Ya definida en AUDITORIA_LIBRERIA_JURIDICA §4. Resumen operativo:
```
corpus/
  manifest.yaml                 <-- E1, fuente única de la verdad
  FISCAL-SAT/raw_pdfs/          (dueña: CFF, RMF, LISR+R, LIVA+R, LIEPS+R, LFD, Antilavado, LSAT, RCFF)
  COMEX/raw_pdfs/               (dueña: Aduanera+R, RGCE+Anexos, LIGIE/TIGIE, T-MEC, IMMEX, LCE, CartaPorte)
  CORPORATIVO/raw_pdfs/         (NUEVO: LGSM, CCom, LMV, LIE, LFPPI, LFCE, LCM, LGSC, LGTOC, LIC, CFPC)
  LABORAL/raw_pdfs/             (LFT, LSS, INFONAVIT, +LISSSTE, +LFTSE, +NOM-035)
  CONSTITUCION_AMPARO/raw_pdfs/ (CPEUM, +LA, +LFPCA, +LOPJF, +LFPA)
  CIVIL_MERCANTIL/, ADMINISTRATIVO/, SEGURIDAD_SOCIAL/, JURISPRUDENCIA/ (futuras)
```
Regla de duplicación INTENCIONAL: un doc puede vivir en varias carpetas/ramas si esa ley aplica a la
materia (CFF en FISCAL y COMEX). Cada FAISS debe ser autosuficiente. Ver INVENTARIO §3 (matriz de cruce).

---

## 6. PLAN DE EJECUCIÓN (orden recomendado, todo verificable)

1. **($0) Dedup real**: `scripts/corpus_dedup.py` sobre FISCAL-SAT y COMEX → lista de faltantes reales.
   Cruzar con GAP_CORPUS_COMEX (verificar por grep que "faltante" no está ya por texto).
2. **($0) Manifiesto**: crear `corpus/manifest.yaml` con lo faltante real. Reusar URLs de
   AUDITORIA §3/§5. Marcar `ramas` a mano (determinista); dejar sin `ramas` solo lo genuinamente ambiguo.
3. **($0) Descargador** `scripts/corpus_descargar.py`: bajar `estado: pendiente` de diputados (fácil).
   Validar tamaño/MIME/sha256. Reportar fallos (URLs muertas → buscar en ordenjuridico).
4. **(~$0.01/doc, opcional) Haiku** solo para el residuo sin `ramas`. Humano confirma.
5. **(local, ~1-3h) Ingesta** por rama con `pipeline.py --fase {1,3,4,5,7} --ciudad <RAMA>` (patrón
   `_build_fiscal_sat.sh`). Empezar por completar COMEX gaps reales, luego arrancar CORPORATIVO.
6. **($0) Spot check** post-ingesta: grep de artículos clave + probe de retrieval de 3-4 queries por
   rama. Añadir la rama nueva al dicc `router/documentos_nombrados.py` (boost) y a INVENTARIO/manifest.
7. **PITFALL metadata**: el chunker viejo de COMEX/FISCAL dejó el campo `articulo` roto (52-95% de
   desajuste, INVENTARIO §0). El chunker v2 (fase 5 actual) lo hace bien. Si reindexas COMEX/FISCAL
   completo con v2, se arregla de paso. Verificar con el script de auditoría de AUDITORIA §6.

---

## 7. CRITERIO DE ÉXITO
- Manifiesto cubre 100% de los docs objetivo por rama, con sha256 y estado.
- Descarga reproducible ($0, idempotente), sin PDFs corruptos/HTML.
- Cada rama nueva: FAISS construido + entrada en `router/documentos_nombrados.py` + spot check verde.
- Sin duplicados no intencionales (dedup previo).
- COMEX/FISCAL con `articulo` sano tras reindex v2 (cierra la deuda FIX-B del INVENTARIO §0).

## 8. ARCHIVOS CLAVE
```
docs/AUDITORIA_LIBRERIA_JURIDICA_2026-07-28.md   mapeo ley→rama→URL YA hecho (base del manifiesto)
docs/GAP_CORPUS_COMEX_2026-07-30.json            188 docs carta porte/RGCE con nombres exactos
docs/INVENTARIO_CORPUS_POR_FAISS.md              qué hay indexado HOY (dedup) + deuda metadata §0
docs/DEDUP_LEYES_COMPARTIDAS_2026-07-29.md        reglas de duplicación entre ramas
scripts/_build_fiscal_sat.sh                     PLANTILLA de ingesta rama (copiar patrón)
pipeline.py --fase {1,3,4,5,7} --ciudad <RAMA>   motor de ingesta (fase 5=chunker v2, fase 7=FAISS local)
07-index/<RAMA>/metadata.json                    verdad del corpus indexado (campo `documento`)
router/documentos_nombrados.py                   añadir rama nueva aquí para que el boost la cubra
```
```
scripts a CREAR:  corpus_dedup.py, corpus_descargar.py, corpus_clasificar.py (Haiku, opcional)
artefacto a CREAR: corpus/manifest.yaml
```
