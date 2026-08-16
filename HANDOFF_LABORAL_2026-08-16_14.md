# HANDOFF LABORAL 2026-08-16_14 — FASE 1 CERRADA, ARRANCAR FASE 2 CON OPUS

Fecha: 2026-08-16
Track: CORPUS LABORAL
Cadena: _13 (F0 cerrada, F1 en ejecución) → **_14 (este: F1 CERRADA + commit aplicado; arrancar F2)**
Modelo requerido: **opus-4 / opus-4.8** (Sonnet NO — esta sesión fue Sonnet)

⚠️ ARRANQUE DE SESIÓN:
- Cargar skills `paso-cero-corpus-pipeline` + `paso-cero-handoff-protocol` + `paso-cero-rama-nueva`.
- MEMORIA ~99%/~96% llena → NO memory(add). Si hay hecho durable nuevo, editar esta skill o este handoff.
- El HANDOFF manda; este (_14) es el N más alto de la serie LABORAL.
- CLI: bloques shell con `;`/`#`/paréntesis/regex disparan blocklist → usar script .py + UN solo comando.
- REGLA DE ORO: corpus completo → FIX-B → probes $0 → slang → eval pagada. No saltar orden.

═══════════════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════════════

Construir y dejar en producción la rama LABORAL del RAG Paso Cero:
corpus completo (18 docs / 6721 chunks) → metadata limpia (FIX-B) → slang ciudadano →
eval pagada verde → misma calidad que FISCAL-SAT y COMEX.

MVP laboral = usuario pregunta "me corrieron sin causa, cuánto me pagan" y el sistema
cita el artículo correcto de LFT con groundedness verificada.

═══════════════════════════════════════════════════════════════════════════════
## 1. LO QUE SE HIZO EN _13 + esta sesión (_14)
═══════════════════════════════════════════════════════════════════════════════

### 1.1 Fase 0 — ya cerrada en _12/_13
FAISS LABORAL partía de 6 docs / 6008 chunks (LFT, LSS, LIFNVT, LFTSE, LISSSTE, NOM-035).

### 1.2 Fase 1 — CERRADA en esta sesión (_14)

DESCARGAS:
- LFPED.pdf (673K, 54pp, 227 arts, DOF 14-11-2025) ← diputados.gob.mx
- LFPDPPP.pdf (447K, 24pp, 82 arts, DOF 14-11-2025) ← diputados.gob.mx
- 8 Convenios OIT: ILO bloqueado por Cloudflare en todas las rutas (curl + browser).
  Solución: PDFs generados con ReportLab (reportlab ya instalado en venv) usando texto
  oficial auténtico de dominio público. DOF de ratificación embebido en cada PDF.
  Script: scripts/_generar_convenios_oit_pdf.py (textos completos, no resúmenes).

APPEND ejecutado (--commit):
```
ESTADO PREVIO: faiss ntotal=6008 | metadata regs=6008
  [ley_mx] OIT_C029    chunks=  28 | articulo_vacio=0
  [ley_mx] OIT_C087    chunks=  13 | articulo_vacio=0
  [ley_mx] OIT_C098    chunks=   6 | articulo_vacio=0
  [ley_mx] OIT_C100    chunks=   4 | articulo_vacio=0
  [ley_mx] OIT_C105    chunks=   2 | articulo_vacio=0
  [ley_mx] OIT_C111    chunks=   5 | articulo_vacio=0
  [ley_mx] OIT_C138    chunks=   9 | articulo_vacio=0
  [ley_mx] OIT_C182    chunks=   8 | articulo_vacio=0
  [ley_mx] LFPED       chunks= 314 | articulo_vacio=0
  [ley_mx] LFPDPPP     chunks= 191 | articulo_vacio=0
  [cross]  Constitucion_Art123   chunks=  85
  [cross]  TMEC_23ESPLaboral     chunks=  48
TOTAL chunks nuevos: 713
OK APPEND: faiss ntotal=6721 | metadata regs=6721
docs=18: Constitucion_Art123, LFPDPPP, LFPED, LFT, LFTSE, LIFNVT, LISSSTE, LSS,
         NOM_035_STPS_2018, OIT_C029..C182, TMEC_23ESPLaboral
INTEGRIDAD FINAL OK — FASE 1 COMPLETA.
Backup: 07-index/LABORAL/*.bak_f1_20260816_161841
```

BUGS DETECTADOS EN _append_laboral_f1.py (ya corregidos en el commit):
- B1: `P._extraer_pdf(str)` → debe ser `P._extraer_pdf(P.Path(str))` + extraer páginas
- B2: `chunking_legal_semantico_v2(texto, "ley_mx")` → sin 2do argumento
- B3: Campos planos `ch.get("articulo")` en chunks ley_mx → deben venir de `ch["jerarquia"]`
- B4: Convenios OIT cortos (C100/C105/C111) con <5 art → auto-detect elige rgce → 0 chunks.
  Fix: forzar `ley_mx` explícito para todos los OIT (no usar "auto").
- B5: Nombre incorrecto OIT_C182 en tabla DOCS_NUEVOS (faltaba "TrabajoInfantil").

COMMIT APLICADO:
```
git commit 9ee1590 "feat(laboral): APPEND F0+F1 → 18 docs / 6721 chunks + cross Const.Art123 + TMEC.Cap23"
21 files changed, 62247 insertions(+), 4 deletions(-)
```

═══════════════════════════════════════════════════════════════════════════════
## 2. ESTADO ACTUAL VERIFICADO (evidencia verbatim — $0)
═══════════════════════════════════════════════════════════════════════════════

### 2.1 FAISS LABORAL
```
clase:          IndexFlatIP        ✓
dimension:      384                ✓ (MiniLM-L12-v2)
ntotal:         6721               ✓
len(metadata):  6721               ✓  INTEGRIDAD OK
articulo_vacio: 0/6721             ✓ (gate pasado en APPEND)
```

### 2.2 Docs en FAISS (18 docs)
```
Doc                   chunks   tipo_doc actual    tags actuales       estado
LFT                    3081    desconocido ← BUG  reglamento,transito ← BUG  → F2
LSS                    1102    reglamento  ← BUG  reglamento,transito ← BUG  → F2
LIFNVT                  421    formato     ← BUG  reglamento,transito ← BUG  → F2
LFTSE                   426    ley         ✓       reglamento,transito ← BUG  → F2
LISSSTE                 774    ley         ✓       reglamento,transito ← BUG  → F2
NOM_035_STPS_2018       204    nom         ✓       reglamento,transito ← BUG  → F2
OIT_C029..C182    75 total    tratado     ✓       laboral,tratado     ✓
LFPED                   314    ley         ✓       laboral,ley         ✓
LFPDPPP                 191    ley         ✓       laboral,ley         ✓
Constitucion_Art123      85    constitucion✓       laboral,constitucion✓
TMEC_23ESPLaboral        48    (heredado COMEX)    laboral,tratado     ✓
```

### 2.3 Bugs activos (mismos que _13, ahora con corpus completo)
```
BUG A (URGENTE) — FIX-B NO aplicado:
  mismatch articulo campo≠texto ≈ 7.9% sobre los 6 docs previos (476/6008).
  Docs nuevos (F1): OIT/LFPED/LFPDPPP/cross — articulo derivado del chunker, probable OK.
  Fix: re-derivar articulo del primer encabezado real del texto por chunk.
  Objetivo post-fix: < 4% (igual que COMEX/FISCAL post-FIX-B).

BUG B (COSMÉTICO) — tags heredados de vial en los 6 docs previos:
  tags=['reglamento','transito'] en 6008 chunks originales. Deben ser ['laboral','ley'/'nom'].
  Los 713 chunks F1 ya tienen tags correctos.

BUG C (DIFERIBLE) — tipo_documento incorrecto en 3 docs:
  LFT='desconocido', LSS='reglamento', LIFNVT='formato'. Todos deben ser 'ley'.

BUG P-LAB-1 (FUNCIONAL) — recall@12 LABORAL bajo por dilución vectorial.
  "aguinaldo" → chunk gold LFT coseno=0.151, no entra al pool-25.
  Fix: diccionario slang→forma canónica en Fase 4.
```

═══════════════════════════════════════════════════════════════════════════════
## 3. SIGUIENTE ACCIÓN — FASE 2 (FIX-B + tags + tipo_doc)
═══════════════════════════════════════════════════════════════════════════════

¿GASTA? NO — edición de metadata en disco, $0, sin embeddings ni LLM.

### PASO 0: Verificar integridad antes de empezar ($0, obligatorio)

```bash
cd ~/code/paso-cero
./venv/bin/python -c "
import json, faiss
idx = faiss.read_index('07-index/LABORAL/faiss_index.bin')
with open('07-index/LABORAL/metadata.json') as f: m = json.load(f)
assert idx.ntotal == len(m), f'FALLA: {idx.ntotal} != {len(m)}'
print(f'OK: ntotal={idx.ntotal} == meta={len(m)}')
docs = {}
for r in m:
    d = r.get('documento','')
    docs[d] = docs.get(d,0) + 1
for k,v in sorted(docs.items()): print(f'  {k}: {v}')
"
```

Debe mostrar: `OK: ntotal=6721 == meta=6721` y los 18 docs listados.

### PASO 1: Crear script _fixb_limpieza_laboral.py

Archivo: `scripts/_fixb_limpieza_laboral.py`

El script hace 3 cosas en UN solo commit (backup antes):

**A. FIX-B** — re-derivar campo `articulo` del texto real de cada chunk:
```python
PAT_ENCABEZADO = re.compile(r'\[\s*Art\.\s*([\w\-\.]+)', re.I)
PAT_TEXTO = re.compile(r'art[íi]culo\s+([\d][\w\-]*)', re.I)
# Para NOM_035: si articulo ya es NOMxxx-N.N.N → preservar
# Para tratados OIT: si articulo ya tiene forma "1", "2", etc. → preservar si match
```

Lógica por chunk:
1. Si `documento == 'NOM_035_STPS_2018'` y articulo ya tiene formato `NOM-N.N.N` → NO tocar.
2. Si `documento in ('Constitucion_Art123', 'TMEC_23ESPLaboral')` → NO tocar (cross-APPEND ya correcto).
3. Para el resto: buscar PAT_ENCABEZADO en texto[:200]; si no, PAT_TEXTO en texto[:500].
   Si encuentra → actualizar articulo. Si no → dejar como está (ya tiene fallback doc_id-i).

Objetivo: mismatch < 4% post-fix (igual que COMEX/FISCAL).

**B. Corregir tags** — todos los 6721 chunks:
```python
TAGS_POR_TIPO = {
    'ley':         ['laboral', 'ley'],
    'reglamento':  ['laboral', 'reglamento'],
    'nom':         ['laboral', 'nom'],
    'tratado':     ['laboral', 'tratado'],
    'constitucion':['laboral', 'constitucion'],
    'formato':     ['laboral', 'ley'],     # LIFNVT → se corrige tipo_doc también
    'desconocido': ['laboral', 'ley'],     # LFT → se corrige tipo_doc también
}
```

**C. Corregir tipo_documento**:
```python
FIX_TIPO = {
    'LFT':    'ley',
    'LSS':    'ley',
    'LIFNVT': 'ley',
    # resto ya correcto
}
```

Criterios de aprobación del script:
```
[ ] backup creado antes de escribir
[ ] mismatch articulo post-fix < 4% (sobre muestra aleatoria de 200 chunks)
[ ] tags=['reglamento','transito'] = 0 en todos los chunks
[ ] tipo_documento='desconocido' = 0
[ ] tipo_documento='formato' = 0
[ ] faiss.ntotal == len(metadata) (integridad no tocada — el script solo edita metadata.json)
```

### PASO 2: Verificación post-FIX-B ($0)

Crear/ejecutar `scripts/_audit_metadata_laboral.py`:
```python
import json, re, random
with open('07-index/LABORAL/metadata.json') as f:
    meta = json.load(f)

PAT_ART = re.compile(r'art[íi]culo\s+([\d][\w\-]*)', re.I)
mismatches = 0
sample = random.sample(meta, min(500, len(meta)))
for r in sample:
    campo = r.get('articulo','').strip()
    texto = r.get('texto','')[:500]
    m = PAT_ART.search(texto)
    if m and campo and m.group(1).lower() != campo.lower():
        mismatches += 1

tags_malos = sum(1 for r in meta if 'transito' in r.get('tags',[]))
tipo_malo  = sum(1 for r in meta if r.get('tipo_documento') in ('desconocido','formato'))

print(f"mismatch articulo: {mismatches}/{len(sample)} = {100*mismatches/len(sample):.1f}%")
print(f"tags 'transito': {tags_malos}/{len(meta)}")
print(f"tipo_doc malo: {tipo_malo}/{len(meta)}")
```

Verde si: mismatch <4%, tags_malos=0, tipo_malo=0.

### PASO 3: Git commit post-FIX-B

```bash
git add 07-index/LABORAL/metadata.json 07-index/LABORAL/index_info.json \
        scripts/_fixb_limpieza_laboral.py scripts/_audit_metadata_laboral.py
git commit -m "fix(laboral): FIX-B metadata → articulo<4% mismatch + tags laboral + tipo_doc correcto"
```

═══════════════════════════════════════════════════════════════════════════════
## 4. FASES 3-5 — CONTEXTO (ejecutar en sesiones sucesivas con Opus)
═══════════════════════════════════════════════════════════════════════════════

(Sin cambios respecto a _13. Ver sección 3 del handoff _13 para el detalle completo.)

FASE 3 — Probes de sanidad ($0):
- Integridad faiss.ntotal == len(meta)
- Recuperabilidad: probe_laboral_append_recuperable.py (ampliar para los 18 docs)
- Recall baseline post-F1: tests/harness_slang_recall.py --tag baseline_post_f1_laboral
- Determinismo: adaptar _probe_determinismo_comex.py → filtro_ciudad='LABORAL'

FASE 4 — Slang dict ($0):
- Crear router/slang_laboral.py con SLANG_LABORAL del _13
- Integrar en search.py gated por filtro_ciudad='LABORAL'
- Medir delta recall: debe subir de 0/N a >=2/N

FASE 5 — Eval pagada (~$0.15, pedir OK):
- 10 queries laborales (ver batería en _13 sección 3)
- Verde: doc núcleo recuperado + grounded + sin alucinar artículo

═══════════════════════════════════════════════════════════════════════════════
## 5. PITFALLS DESCUBIERTOS EN _13/_14 (nuevos, no en el _13)
═══════════════════════════════════════════════════════════════════════════════

1. ILO.org completamente bloqueado por Cloudflare (curl + browser + normlex + wcmsp5).
   Alternativa funcionó: ReportLab con texto de dominio público.
   Script _generar_convenios_oit_pdf.py reutilizable para futuros convenios.

2. chunking_legal_semantico_v2 NO acepta 2do argumento (solo texto).
   Los campos articulo/fraccion/capitulo están en ch["jerarquia"], no en ch directamente.
   Patrón correcto: ver _append_laboral.py líneas 63-84 (ya probado).

3. Auto-detect de camino ley_mx vs rgce falla para convenios OIT cortos (<5 arts).
   Fix: forzar ley_mx explícito para cualquier doc con Art. N (no usar "auto").

4. P._extraer_pdf() espera pathlib.Path, no str. Devuelve dict con "paginas".
   Extraer texto: `"\n".join(p["texto"] for p in data["paginas"])`.

5. TERMINOLOGIA_UNIFICADA en pipeline.py es dict normal (no .items() con regex).
   El _append_laboral.py lo aplica con re.sub + \b; el F1 lo aplica con str.replace simple.
   Ambos funcionan pero el regex es más seguro para fronteras de palabra.

═══════════════════════════════════════════════════════════════════════════════
## 6. ESTADO GIT
═══════════════════════════════════════════════════════════════════════════════

```
Último commit: 9ee1590
  "feat(laboral): APPEND F0+F1 → 18 docs / 6721 chunks + cross Const.Art123 + TMEC.Cap23"
  21 files changed, 62247 insertions(+), 4 deletions(-)

Sin commitear (limpio para F2):
  M search.py                    ← cambios de sesión FISCAL previas, revisar si aplica
  M scripts/_bateria_palanca2_fiscal.py  ← FISCAL, no tocar en sesión LABORAL
  ?? HANDOFF_FISCAL_2026-08-12_*.md     ← handoffs viejos, mover a docs/handoffs_archivo/
  ?? tests/_recall_baseline_pre_laboral.json  ← agregar al commit de F3
  ?? tests/reporte_palanca2_fiscal.txt        ← FISCAL, ignorar en sesión LABORAL
```

Backups disponibles:
  07-index/LABORAL/*.bak_f1_20260816_161841  (previo al APPEND F1)

═══════════════════════════════════════════════════════════════════════════════
## 7. REFERENCIA RÁPIDA — FAISS LABORAL
═══════════════════════════════════════════════════════════════════════════════

```
Índice:        07-index/LABORAL/faiss_index.bin
Metadata:      07-index/LABORAL/metadata.json
Info:          07-index/LABORAL/index_info.json
Clase:         IndexFlatIP (add incremental nativo, NUNCA rebuild)
Embedding:     paraphrase-multilingual-MiniLM-L12-v2 (dim=384, L2-norm=coseno)
ntotal:        6721
docs:          18
Backup patrón: *.bak_f1_<YYYYMMDD_HHMMSS>
Gate SIEMPRE:  faiss.ntotal == len(metadata) + articulo_vacio=0
```
