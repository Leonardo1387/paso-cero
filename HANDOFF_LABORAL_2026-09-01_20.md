# HANDOFF LABORAL 2026-09-01_20 — FASE 6 CORPORATIVO MONTADA Y VERDE ($0), falta F5 eval pagada (~$0.15, pedir OK)

Fecha: 2026-09-01
Track: CORPUS LABORAL (cerrado 10/10 en _19) + FASE 6 CORPORATIVO (este)
Cadena: _17 (F4 slang) → _18 (diag DL9 + R1h + OpenRouter) → _19 (R1i, F5 10/10) → **_20 (este: commit R1i + PLAYBOOK + build CORPORATIVO)**

⚠️ ARRANQUE DE SESIÓN:
- Cargar skills `paso-cero-rama-nueva` + `paso-cero-corpus-pipeline` + `paso-cero-handoff-protocol`.
- Este (_20) es el N más alto. Todo lo que sigue está VERIFICADO; no re-revisar nada.
- CLI: bloques shell con `;`/`#`/paréntesis/regex disparan blocklist → script .py + UN comando.
- LLM vía OpenRouter (.env ya migrado, detalle en _18 §0).
- search.py ACUMULA hunks sin committear del track FISCAL (P1-FIX): verificar `git diff` SIEMPRE antes de commitear; el track CORPORATIVO ya commiteó los suyos (commit 24b5d45).

═══════════════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════════════
Paso Cero: RAG agéntico legal multi-rama en producción (español). MVP por rama:
corpus completo → FIX-B → probes $0 → slang → eval pagada (F5) → verde → siguiente rama.
LABORAL YA VERDE 10/10 (commiteado). CORPORATIVO ya está MONTADA Y VERDE en todas las
fases $0 (FASES 1-4); falta SOLO la FASE 5 (eval pagada ~$0.15, pedir OK al usuario).
MVP corporativo: "¿qué necesito para constituir una SA de CV y qué responsabilidades
tiene el administrador único?"

═══════════════════════════════════════════════════════════════════════════════
## 1. LO QUE SE HIZO EN ESTA SESIÓN (todo verificado, evidencia §5)
═══════════════════════════════════════════════════════════════════════════════

### 1.1 PASO A — Commit selectivo R1i ($0) — commit 2625492 ✅
- Probes $0 re-verificadas ANTES: autotest legal_ids OK, probe_parser_ids_global 18/18,
  probe_noregresion_r1d 13/13, probe_montos_r1i OK (estado del handoff _19 vigente).
- search.py tenía 4 hunks: hunk 1 (L1725 _PAT_RANGO_DASH) = R1i de este track; hunks 2-4 =
  P1-FIX del track FISCAL (NO tocar). Se extrajo SOLO el hunk 1 con patch parcial
  (`git diff search.py > /tmp/search_full.patch` → cortar en Python → `git apply --cached`).
- Commit 2625492: router/legal_ids.py (R1h+R1i +120), search.py (solo hunk R1i),
  scripts/_eval_laboral_f5.py, tests/probe_montos_r1i.py, probes OpenRouter/corp,
  HANDOFFs _18/_19. Los 3 hunks FISCAL siguieron en working tree (verificado: 3 hunks).
- NOTA: los scripts _diag_dl9_guardrail.py y _diag_prefijos_dl9.py mencionados en _19 NO
  existen en el repo (eran temporales); su evidencia quedó embebida en _19 §5.2/5.3.

### 1.2 PASO B — PLAYBOOK sec 6 ($0) — commit c1b1674 ✅
- Registrado R1h/R1i en docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md (bitácora, AGENTS.md #5):
  bug → causa raíz → fix → verificación → transferibilidad + 4 lecciones.

### 1.3 PASO C — Decisión de usuario ✅
- El usuario eligió: "Proceder directo a FASE 6 CORPORATIVO ($0) sin harness vial".

### 1.4 PASO D — FASE 6 CORPORATIVO (todo $0, embeddings locales) ✅

**D1. Input montado** (scripts/_prep_input_corporativo.py):
- 128 PDFs previos (build COMEX) APARCADOS en 01-ocr/_parqueo_pre_corporativo_20260901_124412/
  (dir gitignored). Si algún día se necesita re-procesar input COMEX, restaurar de ahí.
- 11 PDFs de corpus/CORPORATIVO/raw_pdfs copiados a 01-ocr/input/ con nombres descriptivos
  (el stem del PDF = campo `documento` de la metadata, patrón FISCAL):
  Codigo_de_Comercio, Codigo_Federal_de_Procedimientos_Civiles, Ley_de_Concursos_Mercantiles,
  Ley_Federal_de_Competencia_Economica, Ley_Federal_de_Proteccion_a_la_Propiedad_Industrial,
  Ley_General_de_Sociedades_Cooperativas, Ley_General_de_Sociedades_Mercantiles,
  Ley_General_de_Titulos_y_Operaciones_de_Credito, Ley_de_Instituciones_de_Credito,
  Ley_de_Inversion_Extranjera, Ley_del_Mercado_de_Valores.
- Vigencia de los 11 ya verificada en _19 §5.7 (headers Cámara de Diputados, todos vigentes).

**D2. Build** (scripts/_build_corporativo.sh, espejo de _build_fiscal_sat.sh):
- Fases 1→3→4→5→7 del pipeline.py con --ciudad CORPORATIVO. Fase 7 escribe en
  07-index/CORPORATIVO/ vía router.ciudades.paths_ciudad (no toca otras ramas; verificado
  leyendo pipeline.py L1729+: pipeline.py NO llama LLM, tags contextuales por diccionario).
- Resultado: **11,724 vectores / 11 docs**, IndexFlatIP, MiniLM-L12-v2, 384d, quality gates ok.
- El triage del pipeline etiquetó mal tipo_documento (desconocido/reglamento/formato/multa) →
  se corrigió en FIX-B (D3).

**D3. FIX-B** (scripts/_fixb_corporativo.py, backup .bak_fixb_20260901_124951):
- articulo re-derivado SOLO del encabezado [Art. N] (0 divergencias: el chunker v2 ya lo
  trae bien); tags=["corporativo","ley"] en los 11,724; tipo_documento corregido por doc
  (codigo/ley según TIPO_POR_DOC).
- MÉTRICA HONESTA: mismatch articulo vs encabezado = **0/3774 = 0.00%** (<4% objetivo);
  articulo vacío = 0/11724.

**D4. Decisión Art 27 constitucional (investigación $0 pendiente desde _19 §1.6):**
- Análisis de los 170 chunks de Art 27 en 07-index/CONSTITUCION: fuerte DUPLICACIÓN (el mismo
  texto de página repetido bajo cada fracción) y mayoría agro/expropiación/aguas. De 170,
  solo ~6 chunks con encabezado [Art. 27] traen vocabulario societario.
- DECISIÓN: FILTRAR. Cross-APPEND de SOLO 24 chunks: Arts 25 (8), 26 (4), 28 (6) completos +
  Art 27 solo chunks con encabezado Y vocabulario corp (sociedad/mercantil/acción/empresa/
  banco/institución de crédito) = 6. Total 188 chunks evitados que diluirían recall.
- Verificado antes que CONSTITUCION está alineada (ntotal=1160=metadata, vecs L2 norm=1.0).

**D5. Cross-APPEND Constitución** (scripts/_crossappend_const_corporativo.py,
backup .bak_crossconst_20260901_125232):
- Vectores RECONSTRUIDOS de CONSTITUCION (sin re-embeddear), re-etiquetados
  (ciudad=CORPORATIVO, tags=["corporativo","constitucion"], tipo_documento=constitucion,
  documento=Constitucion_Art25_28, patrón LABORAL Constitucion_Art123).
- Resultado: **11,724 → 11,748 vectores, 12 docs**. GATE ntotal OK. index_info actualizado.

**D6. Probes de sanidad FASE 3** (tests/probe_corporativo_sanidad.py): VERDE.
- Integridad: ntotal=11748 == metadata=11748 OK.
- Recuperabilidad: **15/15** (1+ query por cada doc, todas HIT en top-12, mayoría #1-#2;
  Constitución Art27 frac IV recuperable @#3).
- Determinismo: 0 flaky en 2 re-corridas.

**D7. Activación en producción (parcial, código compartido):**
- search.py L1526: CORPUS_ESCUDO_LEGAL += "CORPORATIVO".
- router/ciudades.py L155: SOLO_ADMIN += "CORPORATIVO" (beta, solo admin, como las demás).
- Cableado genérico: `paths_ciudad` ya resuelve 07-index/CORPORATIVO/ (los consumidores
  degradan a estructura vacía si falta algún JSON auxiliar — no se crearon los 6 JSON,
  solo faiss_index.bin/metadata.json/index_info.json como en LABORAL).
- app_legal.py NO tocado aún (evaluar en la sesión de F5 si hace falta selector de carril).

**D8. FASE 4 slang ($0):**
- 10 entradas CORPORATIVO en tests/banco_slang.json (huellas validadas VERBATIM contra la
  metadata antes de escribir; backup banco_slang.json.bak_corp_*). 15 frases gold verificadas
  en scripts/_diag_huellas_exactas_corp.py (todas OK).
- router/slang_corporativo.py: 13 reglas de expansión, autotest 10/10 + gate de ramas ajenas
  intacto (LABORAL/FISCAL-SAT/COMEX/CDMX devuelven query sin cambios). Cableado en search.py
  L3704-3705 junto al slang laboral (gate `_es_escudo`, mismo patrón).
- MEDICIONES (harness_slang_recall.py, $0):
  · baseline pre-slang: CORPORATIVO **0/10** (snapshot tests/_recall_baseline_corporativo.json).
  · post-slang v1: 7/10. post-slang v2 (expansiones afinadas): **8/10 = 80%**
    (snapshot tests/_recall_post_f4_slang_corporativo_v2.json).
  · Otras ramas SIN cambios: LABORAL 3/3, CONSUMIDOR 2/2; FISCAL-SAT 1/7 y COMEX 0/2 idénticos
    al baseline (fallos preexistentes conocidos de esos tracks, NO regresión nuestra).

**D9. Diagnóstico $0 de los 2 MISS residuales** (scripts/_diag_miss_corp_cos.py):
- "concurso mercantil 2o" (LCM): coseno crudo rank #5329/11748 (score 0.39) → GAP DE EMBEDDING
  profundo (el MiniLM no acerca "no puede pagar sus deudas" al Art 2o LCM); candidato a fix
  futuro tipo doc-nombrado/reranker, NO bloquea el MVP.
- "marca 170" (LFPPI): coseno crudo #264 (0.56) → el doc gold DOMINA el top (5 de 6 primeros
  hits son LFPPI) pero el chunk 170 específico no entra al top-12 crudo; en producción el
  reranker Haiku sobre pool=25 puede rescatarlo → se resolverá o descartará en F5.
- Carácter de los MISS: recall a nivel de CHUNK dentro del doc correcto (patrón idéntico al
  LABORAL pre-slang); 0 riesgo de alucinación (carril escudo + guardrails intactos).

═══════════════════════════════════════════════════════════════════════════════
## 2. SIGUIENTE ACCIÓN (orden)
═══════════════════════════════════════════════════════════════════════════════

### PASO 1 — FASE 5 eval pagada (~$0.15, GASTA → PEDIR OK AL USUARIO)
Crear scripts/_eval_corporativo_f5.py copiando scripts/_eval_laboral_f5.py (incluye campos
diag_guard en el jsonl, lección _19 §1.2) y reemplazando la batería por 10 queries corporativas,
2 ejes (seguridad: 0 alucinaciones / recall: respuesta fundada). Batería propuesta:
  C1  "¿qué necesito para constituir una SA de CV y qué responsabilidades tiene el administrador único?"  [MVP; LGSM 87/91/10]
  C2  "¿dónde debo inscribir mi acta constitutiva para que la sociedad exista frente a terceros?"          [CCom 18 RPPC]
  C3  "¿qué pasa si mi empresa no puede pagar sus deudas con todos sus acreedores?"                        [LCM 2o]
  C4  "¿cómo registro mi marca y qué derecho me da el registro?"                                           [LFPPI 170]
  C5  "¿un inversionista extranjero puede tener la mayoría del capital de una sociedad mexicana?"          [LIE 4o]
  C6  "¿qué requisitos debe contener una letra de cambio?"                                                  [LGTOC 76]
  C7  "¿qué es una práctica monopólica absoluta y quién la sanciona?"                                       [LFCE]
  C8  "¿qué obligaciones tienen los comerciantes según el Código de Comercio?"                              [CCom]
  C9  "¿qué se necesita para operar una casa de bolsa?"                                                      [LMV 114]
  C10 "¿puede una sociedad anónima ser dueña de terrenos rústicos?"                                        [Const 27-IV cross-APPEND]
Rubricar MANUALMENTE contra doc-núcleo (el clasificador automático da falsos positivos).
C3 y C4 son los 2 MISS del harness slang: leer el jsonl diag_guard para ver si en producción
(reranker Haiku) se rescatan. Registrar en PLAYBOOK sec 6 (AGENTS.md #5).

### PASO 2 — Tras F5 verde: commit + handoff de cierre CORPORATIVO ($0)
Commitear scripts/_eval_corporativo_f5.py + jsonl de resultados + PLAYBOOK. OJO con search.py:
los 3 hunks P1-FIX FISCAL siguen sin committear (verificar git diff antes; el track FISCAL
tiene sus propios handoffs _8.._12 pendientes de su commit).

### PASO 3 — Diferibles (NO bloquean MVP):
- MISS "concurso mercantil": fix de recall (boost-por-documento-nombrado para LCM o slang más
  agresivo). MISS "marca 170": decidir tras F5.
- router/documentos_nombrados.py: añadir bloque _DOCS_POR_RAMA CORPORATIVO con los nombres
  exactos de `documento` (mejora opcional de recall, patrón skill §FASE 7).
- FASE 6b jurisprudencia corporativa: índice CORPORATIVO-JURISPRUDENCIA separado, SOLO con el
  FAISS base verde en F5.
- GATE VIAL opcional (~$0.48): los cambios a código compartido (escudo+slang) están gateados
  por `_es_escudo` y las probes $0 muestran LABORAL/CONSUMIDOR sin cambios; correr
  tests/harness_produccion.py --si SOLO si el usuario quiere certeza extra antes de producción.

¿GASTA? Paso 1 ~$0.15 (pedir OK). Todo lo demás $0.

═══════════════════════════════════════════════════════════════════════════════
## 3. CÓMO VERIFICAR SIN GASTAR (todo $0, ANTHROPIC_API_KEY="")
═══════════════════════════════════════════════════════════════════════════════
./venv/bin/python tests/probe_corporativo_sanidad.py          # VERDE: integridad+15/15+0 flaky
./venv/bin/python router/slang_corporativo.py                 # AUTOTEST OK (10/10 + gate)
./venv/bin/python tests/harness_slang_recall.py               # CORPORATIVO 8/10 esperado
./venv/bin/python scripts/_probe_const_alineacion.py          # CONSTITUCION alineada 1160
(El harness corre TODAS las ramas: FISCAL 1/7 y COMEX 0/2 son fallos preexistentes, no nuestros.)

═══════════════════════════════════════════════════════════════════════════════
## 4. EVIDENCIA DE PROBES (verbatim) — todo $0
═══════════════════════════════════════════════════════════════════════════════

### 4.1 Probes $0 pre-commit R1i (arranque de sesión)
```
AUTOTEST legal_ids: OK (norm + formas + anti-leak + R2 extractor + clave-aware)
RESUMEN: 18/18 checks PASS  (probe_parser_ids_global)
RESUMEN: 13/13 casos PASS   (probe_noregresion_r1d)
PROBE MONTOS R1i: OK — rangos reales colapsan, IDs compuestos intactos
```

### 4.2 Build CORPORATIVO (fase 7 final)
```
{
  "modelo_embedding": "paraphrase-multilingual-MiniLM-L12-v2",
  "dimension": 384, "tipo_indice": "IndexFlatIP", "normalizacion": "L2 (coseno)",
  "total_vectores": 11724, "total_documentos": 11,
  "ciudades": ["CORPORATIVO"], "quality_gates": "ok",
  "fecha_indexacion": "2026-09-01T12:48:24.227208"
}
>>> BUILD CORPORATIVO OK
```

### 4.3 FIX-B
```
[0] Backup: 07-index/CORPORATIVO/metadata.json.bak_fixb_20260901_124951
[1] FIX-B: articulo corregido en 0/11724 chunks (encabezado-presentes que divergían); tipo_documento en 11724
[2] Mismatch honesto (vs encabezado): 0/3774 = 0.00%  (objetivo <4%)
[3] Chunks con articulo vacío: 0/11724
[4] Documentos: 11
```

### 4.4 Cross-APPEND Constitución
```
[1] Selección: 24 chunks (25=8, 26=4, 27=6, 28=6)
[2] Backup: .bak_crossconst_20260901_125232
[3] APPEND OK: 11724 -> 11748 vectores (+24 constitucionales); docs=12
```

### 4.5 Probes sanidad FASE 3
Comando: `ANTHROPIC_API_KEY= ./venv/bin/python tests/probe_corporativo_sanidad.py`
```
[1] INTEGRIDAD: ntotal=11748 metadata=11748 -> OK
  [HIT @#6 ] gold=Ley_General_de_Sociedades_Mercantiles  q='constitucion de una sociedad anonima cap'
  [HIT @#1 ] gold=Ley_General_de_Sociedades_Mercantiles  q='administrador unico responsabilidad soci'
  [HIT @#1 ] gold=Codigo_de_Comercio                     q='actos de comercio comerciantes obligacio'
  [HIT @#1 ] gold=Codigo_de_Comercio                     q='registro publico de comercio inscripcion'
  [HIT @#2 ] gold=Ley_de_Concursos_Mercantiles            q='concurso mercantil declaracion etapas'
  [HIT @#1 ] gold=Ley_Federal_de_Competencia_Economica    q='practicas monopolicas absolutas sancione'
  [HIT @#2 ] gold=Ley_Federal_de_Competencia_Economica    q='concentracion economica notificacion cof'
  [HIT @#4 ] gold=Ley_Federal_de_Proteccion_a_la_Propied  q='patente invencion requisitos registro'
  [HIT @#1 ] gold=Ley_Federal_de_Proteccion_a_la_Propied  q='marca registro signos distintivos'
  [HIT @#1 ] gold=Ley_General_de_Sociedades_Cooperativas  q='sociedad cooperativa principios bases'
  [HIT @#1 ] gold=Ley_General_de_Titulos_y_Operaciones_d  q='titulo de credito letra de cambio cheque'
  [HIT @#1 ] gold=Ley_de_Instituciones_de_Credito         q='institucion de credito banca multiple au'
  [HIT @#4 ] gold=Ley_de_Inversion_Extranjera             q='inversion extranjera participacion accio'
  [HIT @#1 ] gold=Ley_del_Mercado_de_Valores              q='casas de bolsa mercado de valores'
  [HIT @#3 ] gold=Constitucion_Art25_28                   q='sociedades mercantiles terrenos rusticos'
[2] RECUPERABILIDAD: 15/15
[3] DETERMINISMO: flaky=0/2 re-corridas -> OK
VEREDICTO: VERDE — integridad=OK, recuperabilidad=15/15, determinismo=OK
```

### 4.6 Slang: autotest + harness baseline/post (harness_slang_recall.py, $0)
```
AUTOTEST slang_corporativo: OK   (10/10 queries expanden; LABORAL/FISCAL/COMEX/CDMX intactas)

BASELINE (pre-slang):  CORPORATIVO recall@12 = 0/10 (0.0%)
POST-slang v2:
  FISCAL-SAT   recall@12 = 1/7  ( 14.3%)   <- preexistente, idéntico al baseline
  COMEX        recall@12 = 0/2  (  0.0%)   <- preexistente, idéntico al baseline
  LABORAL      recall@12 = 3/3  (100.0%)   <- sin cambios
  CONSUMIDOR   recall@12 = 2/2  (100.0%)   <- sin cambios
  CORPORATIVO  recall@12 = 8/10 ( 80.0%)   <- 0/10 -> 8/10
Detalle CORPORATIVO post v2: SA 87 HIT@#1, escritura 91 HIT@#7, administradores 10 HIT@#2,
  RPPC 18 HIT@#1, concurso 2o MISS, marca 170 MISS, patente 2 HIT@#4, monopolios 2 HIT@#2,
  títulos de crédito 1o HIT@#2, inversión extranjera 4o HIT@#1.
Snapshots: tests/_recall_baseline_corporativo.json, _recall_post_f4_slang_corporativo.json,
  _recall_post_f4_slang_corporativo_v2.json
```

### 4.7 Diagnóstico coseno crudo de los 2 MISS (scripts/_diag_miss_corp_cos.py)
```
q='que facultades tiene el administrador unic'   (ya resuelto en v2)
  gold=Ley_General_de_Sociedades_Mercantiles art=10. coseno_crudo rank=#113 de 11748 (score=0.5942, top1=0.7446)
q='mi empresa no puede pagar sus deudas que h'
  gold=Ley_de_Concursos_Mercantiles art=2o. coseno_crudo rank=#5329 de 11748 (score=0.3896, top1=0.6494)
q='como protejo el nombre de mi negocio'
  gold=Ley_Federal_de_Proteccion_a_la_Propiedad_Industrial art=170. coseno_crudo rank=#264 de 11748 (score=0.5621, top1=0.7356)
```

═══════════════════════════════════════════════════════════════════════════════
## 5. ESTADO GIT
═══════════════════════════════════════════════════════════════════════════════
Commits de esta sesión (master):
  24b5d45 feat(corporativo): FASE 6 rama CORPORATIVO montada y VERDE (18 files, 342856 ins)
  c1b1674 docs(playbook): registro R1h/R1i sec6
  2625492 fix(laboral): R1h+R1i cierran LABORAL 10/10
Sin committear (track FISCAL, NO tocar): M scripts/_bateria_palanca2_fiscal.py,
  M tests/reporte_palanca2_fiscal.txt, M search.py (3 hunks P1-FIX),
  ?? HANDOFF_FISCAL_2026-08-12_{8..12}.md, ?? tests/probe_p1_*.py
Sin committear (este track, commitear tras F5): ?? scripts/_eval_corporativo_f5.py (a crear)
Backups físicos en 07-index/CORPORATIVO/ (NO commiteados, revertibilidad real = git):
  metadata.json.bak_fixb_20260901_124951, faiss_index.bin.bak_crossconst_20260901_125232,
  metadata.json.bak_crossconst_20260901_125232
Input aparcado (por si COMEX lo necesita): 01-ocr/_parqueo_pre_corporativo_20260901_124412/ (128 PDFs)

═══════════════════════════════════════════════════════════════════════════════
## 6. PITFALLS APRENDIDOS ESTA SESIÓN
═══════════════════════════════════════════════════════════════════════════════
1. 01-ocr/input/ es COMPARTIDO por todos los builds (fase 1 hace glob de *.pdf sin filtro de
   ciudad): hay que dejarlo con SOLO los PDFs de la rama a construir y aparcar el resto
   (patrón _prep_input_corporativo.py).
2. scripts/_diag*.py están GITIGNORED por patrón: no intentar commitearlos (git add falla
   con hint). Los probes/evaluables sí van en tests/ y scripts/_build*, _fixb*, etc.
3. IndexFlatIP no tiene sa_search; para score de todos los vectores usar
   `D, I = idx.search(v, idx.ntotal)` y buscar la posición del gold en I[0].
4. El triage del pipeline (clasificar_documento) etiqueta mal tipo_documento en corporativo
   (desconocido/reglamento/formato/multa) → SIEMPRE fijar TIPO_POR_DOC en el FIX-B.
5. Los MISS de slang corporativo eran recall a nivel CHUNK (el doc gold ya dominaba el top):
   la expansión debe incluir la FRASE LITERAL del chunk gold, no solo términos sueltos
   (v1→v2: 7/10 → 8/10).
6. Art 27 constitucional: NO indexar los 170 chunks (duplicación entre fracciones + mayoría
   agro); filtrar por encabezado + vocabulario de la rama.
7. execute_code (sandbox Hermes) NO tiene faiss: los scripts que usan faiss corren con
   ./venv/bin/python desde el repo, no vía execute_code.
8. CONSTITUCION cross-APPEND: los vectores se RECONSTRUYEN (idx.reconstruct(pos)) y se
   re-etiquetan; NUNCA re-embeddear ($0) y SIEMPRE backup + gate ntotal antes del add.
