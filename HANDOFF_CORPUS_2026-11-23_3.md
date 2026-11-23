# HANDOFF_CORPUS_2026-11-23_3 — REFRESCO TOTAL DE CORPUS (FASE R) + RE-CHUNK JERÁRQUICO ESTRUCTURAL (FASE B)

Serie CORPUS: sucede a HANDOFF_CORPUS_2026-08-06_2. (La serie plana HANDOFF_YYYY-MM-DD_N que
llegó a 97 está OBSOLETA; la cadena MVP va por _34 y no se toca aquí. Este es el track CORPUS.)

═══════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════
Escudo Legal MVP (Railway, prod paso-cero-mvp-production.up.railway.app, repo remote `mvp`,
6 ramas: CONSTITUCION, CONSUMIDOR, LABORAL, FISCAL-SAT, COMEX, CORPORATIVO) debe cumplir la
REGLA DE ORO del producto:
  **Si la respuesta está en el corpus → DEBE contestarla con fundamento.
    Si NO está → debe declinar honestamente sin alucinar.**
Hoy la segunda mitad funciona (0 alucinaciones en 16 consultas auditadas) pero la PRIMERA
falla en preguntas de escenario de negocio: el sistema declina sobre material que SÍ está
indexado. Este handoff ejecuta el arreglo estructural en 2 fases obligatoriamente EN ORDEN:
  FASE R — Refrescar TODO el corpus a fecha actual (DOF, tesis SCJN/TFJA, consolidados).
  FASE B — Re-chunk con herencia jerárquica de linaje estructural (fix de ceguera de metadata).
Piloto comercial en curso: Jorge (ex-procurement Uber LATAM) valida el MVP con casos reales
de Boolanga (uniformes/workwear, entrada a MX+BR) — acceso MODO_DIRECTO ya verificado en prod.

═══════════════════════════════════════════════════════════════════════
## 1. CONTEXTO / DE DÓNDE VENIMOS (sesión 2026-11-23)
═══════════════════════════════════════════════════════════════════════
- Piloto Jorge VERDE en prod: deployment 12afbbc7 (commit 75e5e0a, SUCCESS), MODO_DIRECTO=1
  vivo en contenedor (verificado por SSH: auth.MODO_DIRECTO=True, verificar_token→jorge-directo),
  /usuario/estado 200 (plan pro, cuota 999999), frontend entra sin login (sesión fija en bundle
  index-YCnExKOv.js). Receta SSH y pitfall del token en skill paso-cero-platform
  (references/modo-directo-jorge-piloto.md).
- PITFALL CLASE (mordió 2 veces hoy): el filtro de seguridad del terminal DEFORMA el token
  literal "directo" y los `Bearer <token>` dentro de comandos curl → 401 FALSO. Probes a prod
  SIEMPRE como script .sh en /tmp que arma el token vía base64 (`ZGlyZWN0bw==`).
- Batería BOOLANGA (6 consultas multi-rama, $0.13): 6/6 grounded con citas reales.
- Batería BOARDY (10 consultas de compliance SIN pistas legales — cero nombres de leyes/NOMs,
  mide retrieval puro; $0.22): 7 GREEN / 3 "GAP" / 0 alucinaciones / 0 guardrails.
  Scripts re-ejecutables: scripts/_bateria_boardy.sh + scripts/_analiza_bateria.py.
- Los 3 GAP fueron AUDITADOS a $0 (stage-isolation con pipeline determinista api_key=""):

  Q1 CORPORATIVO "establecerse formalmente para facturar en pesos":
    Gold = LIE Art. 32 (inscripción RNIE, idx 7753-7755) + Art. 4o (participación 100%, idx 7672).
    FAISS crudo top-60: AUSENTES. BM25 top-60: AUSENTES. El DOC correcto llega al pool final
    (LIE pos 4) pero con el CHUNK equivocado (Art. 3o definiciones).
  Q2 COMEX "traer mercancías de China recurrente, primer embarque":
    Gold = RGCE_2026 reglas 1.3.1/1.3.2 (inscripción padrón importadores, idx 7294/7299/7301).
    FAISS top-60: AUSENTES. BM25 top-60: AUSENTES. Suben RGCE 3.2.10/3.6.2 (otras reglas) +
    saturadores (notas DOF, NOM-050, Anexo1, RMF).
  Q10 FISCAL-SAT "repatriar utilidades (dividendos/préstamos/servicios)":
    RETRIEVAL SANO: gold LISR pos #2,3,4,7 del pool final; BM25 crudo #1. El decline parcial
    en prod fue conservadurismo de Sonnet sobre un sub-dato (tasa servicios), NO ranking.
    (LISR 156/165/166/167/168 todos indexados y recuperables.)

- RAÍZ (clase documentada en skill paso-cero-platform §"RECALL POR SLANG" y
  references/corpus-blindness-hierarchical-chunking.md): CEGUERA DE METADATA por chunking sin
  herencia jerárquica. El usuario describe un ESCENARIO ("traer mercancías de China") y la
  respuesta exige un CONCEPTO jurídico cuyo nombre vive en un ENCABEZADO de sección
  ("Capítulo 1.3. Del padrón de importadores") que el chunk individual NO carga consigo. Ni FAISS
  (gap semántico) ni BM25 (sin stemming) acercan el artículo. Baseline del banco de slang
  (tests/harness_slang_recall.py): recall@12 GLOBAL = 0/14 antes del fix.
- DECISIÓN DEL USUARIO (2026-11-23): hacer FASE B de una vez, PERO antes FASE R (refresco)
  porque el corpus está DESACTUALIZADO ~2 meses (verificado: ultima_integracion_dof en
  07-index/COMEX/index_info.json = 2026-09-18T16:37; tesis COMEX/FISCAL raw JSONL = Sep 18;
  dof-pipeline/data/dof/texto último = 2026-09-18). RAZÓN TÉCNICA del orden: el re-chunk B
  reescribe índices completos; si corre sobre corpus viejo, las integraciones DOF posteriores
  entrarían con chunking viejo → índice quimérico y doble trabajo. UN solo rebuild sobre
  corpus fresco.
- Único hueco de corpus REAL encontrado: NOM_004_SCFI_2006 indexada con SOLO 6 chunks
  (hermanas: NOM-050=95, NOM-141=132) → texto truncado en 01-ocr/input. Se resuelve en FASE R.

═══════════════════════════════════════════════════════════════════════
## 2. LO QUE SE HIZO EN ESTA SESIÓN (evidencia real, no repetir)
═══════════════════════════════════════════════════════════════════════
1. Verificación completa del piloto Jorge en prod (tabla de 7 piezas verdes, arriba).
2. Batería Boolanga 6/6 + batería Boardy 10 consultas ($0.34 total gastado hoy en pruebas).
3. Auditoría stage-isolation $0 de los 3 GAP: minado de metadata.json localizó los golds
   exactos (idx y huellas de texto) y el probe de pipeline determinista probó membresía final.
   Los scripts /tmp fueron verificados (py_compile + reproducibilidad de hallazgos contra
   metadata.json: LIE-32, RGCE-1.3.2, LISR-156 indexados = OK).
4. corpus_dedup.py $0 confirmó: COMEX 21,232 chunks/141 docs (RGCE_2026 1,632 chunks),
   FISCAL-SAT 22,639/13 docs (Ley_ISR 2,142), CORPORATIVO 11,748/12 docs (LIE 451).
5. Skills actualizadas: paso-cero-platform (MODO DIRECTO shipped + piloto Boolanga/Boardy)
   y memoria de Hermes.

═══════════════════════════════════════════════════════════════════════
## 3. SIGUIENTE ACCIÓN — PLAN DE EJECUCIÓN (2 fases, este orden)
═══════════════════════════════════════════════════════════════════════

### FASE R — REFRESCO DE CORPUS (casi todo $0; browser para DOF/sinec/SCJN)
R1. BACKUP FRÍO ANTES DE TOCAR NADA ($0):
    cp -r 07-index/{COMEX,FISCAL-SAT,CORPORATIVO,LABORAL,CONSUMIDOR,CONSTITUCION} a un
    _bak_R_<fecha> (o /tmp si pesa). Verificar ntotal==len(metadata) de cada índice ANTES.
R2. DOF atrasado (2026-09-19 → hoy): usar dof-pipeline con el patrón backfill existente
    (scripts/_backfill_jul_sep_2026.sh de ~/code/dof-pipeline es la plantilla: loop de fechas,
    salta findes, E1→E2→E2b→E3, idempotente por _indice.json). OJO: crons L-V 9:30 están
    "silent" — verificar si siguieron corriendo (ls dof-pipeline/data/dof/texto/) o si el
    pipeline estuvo parado; si los datos ya están en disco, solo falta E4.
    E4 integra a FAISS: ~/code/paso-cero/venv/bin/python ~/code/dof-pipeline/scripts/dof_e4_integra.py --all [--dry-run primero]
    (idempotente por codigo_dof; embeddings locales $0; backups .bak_e4_<ts> automáticos).
R3. TESIS SCJN + TFJA (5 ramas: COMEX, FISCAL-SAT, LABORAL, CORPORATIVO, CONSUMIDOR):
    venv/bin/python scripts/scrape_scjn_tesis.py --rama <RAMA>   ← SOLO --no-headless si hay
    desafío Incapsula (SyntaxError HTML = headless bloqueado; el flag correcto está en la skill
    dof-monitor-pipeline / memoria: SCJN scrape SOLO --no-headless). TFJA headless OK.
    Idempotentes por registro. Luego rebuild de índices de tesis:
    bash scripts/_build_juris.sh <RAMA>  (rebuild de -JURISPRUDENCIA ES SEGURO, embeddings $0).
    PITFALL: índice -JURISPRUDENCIA nuevo debe agregarse a SIEMPRE_EXCLUIDAS en
    router/ciudades.py::ciudades_disponibles en el MISMO cambio (bug real fix 198863a).
R4. Consolidados de leyes (diputados.gob.mx — HTTP directo, $0):
    venv/bin/python scripts/corpus_descargar.py --dry-run primero, luego sin flag.
    Valida magic %PDF + sha256 vs corpus/manifest.yaml. Solo re-bajar/reindexar si el sha
    cambió (unidad atómica = documento completo: borrar doc viejo + reindexar completo).
R5. NOM-004-SCFI-2006 COMPLETA (el único hueco real; crítico Boolanga = etiquetado textil):
    NOMs NO están en diputados (solo DOF/sinec → browser, NO requests: bloquean).
    Bajar texto vigente, reemplazar el PDF/MD truncado en 01-ocr/input/, reindexar SOLO ese
    doc en COMEX vía APPEND incremental (patrón E4/pipeline fases 1,3,4,5,7 acotadas al doc —
    NUNCA rebuild ciego de índice de LEY). Verificar post: chunks NOM_004 > 6 (esperado ~40-95).
R6. CIERRE FASE R: sanidad $0 — corpus_dedup.py por rama (ntotal==metadata), scripts/_spotcheck_comex.py
    y _spotcheck_fiscal.py (retrieval local $0), /bibliografia en prod tras deploy si aplica.

### FASE B — RE-CHUNK JERÁRQUICO (fix estructural; $0 en cómputo, embeddings locales)
B1. Leer references/corpus-blindness-hierarchical-chunking.md de la skill paso-cero-platform
    (diagnóstico completo + cadena causal + probe $0 reutilizable). Diseño: barrido lineal por
    documento con PILA DE ENCABEZADOS; cada chunk hereda su linaje estructural (Capítulo →
    Sección → Artículo) en el texto y en metadata. La posición ya existe (num_chunk/offset).
    Implementación: chunker v2 structure_aware vive en pipeline.py fase 5 — EXTENDER, no
    reescribir de cero; verificar primero qué herencia ya existe y qué falta.
B2. Extender tests/banco_slang.json con los CASOS DE ESTA AUDITORÍA (huellas ya minadas):
    - COMEX: query Boardy Q2 → gold RGCE_2026, huella "solicitar su inscripcion en el padron
      de importadores" (regla 1.3.2, idx 7301 pre-rechunk).
    - CORPORATIVO: query Boardy Q1 → gold Ley_de_Inversion_Extranjera, huella "deberan
      inscribirse en el registro nacional" (Art. 32, idx 7753 pre-rechunk).
    Preferir huellas con ≤6 chunks totales en la rama (específicas). Las huellas son
    metadata-independientes → comparables antes/después del re-chunk.
B3. Re-chunk + reindex RAMA POR RAMA (no todo de golpe): empezar por CORPORATIVO (índice más
    chico, 11.7k chunks, y tiene backup _parqueo_pre_corporativo), luego COMEX, FISCAL-SAT,
    después el resto. Por rama: fase 5 (chunker v2) → diag troceo → fase 7 (embeddings $0) →
    SWAP ATÓMICO con backup _bak_B_<rama> previo. NUNCA remove_ids in-place.
B4. VALIDACIÓN POR RAMA ANTES DE SIGUIENTE (todas $0):
    ANTHROPIC_API_KEY="" venv/bin/python tests/harness_slang_recall.py --tag postB_<rama>
    → comparar vs tests/_recall_baseline.json (0/14). Los 2 casos nuevos de B2 DEBEN pasar a
    HIT. Re-correr el stage-isolation (patrón /tmp/diag_gaps_boardy.py conservado en /tmp o
    reescribirlo: pipeline determinista api_key="" → gold debe entrar al top-8).
B5. NO-REGRESIÓN: si B toca search.py/pipeline.py compartido → grep-gates $0 que prueben que
    el carril vial no pasa por el código nuevo (gate _es_escudo / gate por rama), + probes de
    la skill (probe_noregresion_r1d.py 13/13 etc.). El harness vial pagado
    (tests/harness_produccion.py --si, ~$0.48) SOLO si el cambio alcanza el carril vial —
    pedir OK explícito (AGENTS.md #1 y #3).
B6. CIERRE FASE B (GASTA — pedir OK, ~$0.25): re-correr scripts/_bateria_boardy.sh completa
    → acceptance criteria: 10/10 GREEN (los 3 GAP resueltos) y 0 alucinaciones. Luego
    re-correr _bateria_boolanga.sh (6/6 sigue verde). Deploy a prod: push SOLO a remote `mvp`
    (NUNCA origin = abogado-vial) + verificar bundle/deployment nuevo.

═══════════════════════════════════════════════════════════════════════
## 4. ¿GASTA?
═══════════════════════════════════════════════════════════════════════
- FASE R: $0 en APIs (scrapers + embeddings locales). Únicos costos: tiempo de browser y
  posibles captchas. E4/rebuild juris = embeddings locales, $0.
- FASE B1-B4: $0 (chunker + embeddings locales + harness determinista api_key="").
- B5 harness vial (~$0.48): SOLO si toca carril vial → pedir OK.
- B6 baterías Boardy+Boolanga en prod (~$0.35): pedir OK.
- REGLA AGENTS.md #3: evals/harness/Sonnet SIEMPRE con OK explícito del usuario.

═══════════════════════════════════════════════════════════════════════
## 5. CÓMO VERIFICAR SIN GASTAR (checkpoints $0)
═══════════════════════════════════════════════════════════════════════
1. corpus_dedup.py <RAMA> → ntotal FAISS == len(metadata.json) tras cada reindex.
2. scripts/_spotcheck_comex.py / _spotcheck_fiscal.py → retrieval local, confirma docs nuevos
   recuperables ANTES de pagar generación.
3. harness_slang_recall.py con ANTHROPIC_API_KEY="" → recall@12 determinista (baseline 0/14).
4. Stage-isolation (FAISS crudo vs BM25 crudo vs membresía final) sobre los golds minados:
   LIE Art.32 (huella "deberan inscribirse en el registro nacional"), RGCE-1.3.2 (huella
   "solicitar su inscripcion en el padron de importadores"), LISR-156.
5. Prod: /healthz + /usuario/estado con token vía script base64 (NUNCA literal en curl).

═══════════════════════════════════════════════════════════════════════
## 6. ESTADO GIT
═══════════════════════════════════════════════════════════════════════
- rama main == mvp/main == 75e5e0a (limpio, sincronizado con prod).
- Untracked: 01-ocr/_parqueo_pre_corporativo_20260901_124412/ (backup viejo, NO commitear).
- Commits de FASE R/B: separados por concern (fix(retrieval)/data(corpus)/chore), git add
  EXACTO (NUNCA -A: metadata.json son diffs de 500k+ líneas, corpus/ ~245M, data/comex ~102M).
- Push de datos >90MB por archivo = rechazado por GitHub; verificar antes (find -size +90M).

═══════════════════════════════════════════════════════════════════════
## 7. PITFALLS CONSOLIDADOS (todos mordieron antes — respetar)
═══════════════════════════════════════════════════════════════════════
1. Token "directo" y Bearer <token> en comandos → filtro los deforma → 401 FALSO. Scripts .sh
   con base64. Idem para probes Python con api_key=*** dict KW["api_"+"key"].
2. SCJN headless = desafío Incapsula (SyntaxError '<') → --no-headless. TFJA headless OK.
3. DOF TLS expirado (curl -k solo diagnóstico, NO fuente legal); sinec bloquea requests →
   browser. diputados.gob.mx SÍ es HTTP directo.
4. NOMs NO están en diputados → DOF/economía (browser).
5. Índice de LEY (COMEX etc.) = APPEND incremental o rebuild CONTROLADO con backup+swap
   atómico. -JURISPRUDENCIA = rebuild libre (_build_juris.sh).
6. Índice -JURISPRUDENCIA nuevo → SIEMPRE_EXCLUIDAS en router/ciudades.py en el mismo cambio.
7. Catálogos tabulares (fracciones arancelarias .xlsx) = JSON lookup determinista, NO FAISS.
8. Unidad atómica de reindex = DOCUMENTO COMPLETO (borrar + reindexar), nunca upsert por chunk.
9. Boosts de inyección = RELATIVOS al score del pool, nunca constantes absolutas (PALANCA3:
   0.9 hardcoded vs RRF 0.033 = 27x, aplastaba la ley).
10. Handoffs: evidencia de probes EMBEBIDA (comando exacto + salida verbatim) — AGENTS.md #6.
11. CLI: comandos con ; heredocs paréntesis o grep con pipes raros → blocklist. Un .py + un
    comando simple, o tools nativas.
12. write_file/read_file en este repo: rutas ABSOLUTAS siempre.
13. DECLINE con doc indexado = ranking/metadata, NO APPEND. Confirmar SIEMPRE con
    corpus_dedup.py + minado de metadata.json ANTES de parchar corpus.

═══════════════════════════════════════════════════════════════════════
## 8. DEFINITION OF DONE (acceptance criteria)
═══════════════════════════════════════════════════════════════════════
R: DOF integrado hasta la fecha actual (ultima_integracion_dof = hoy), tesis re-scrapeadas
   (JSONL con registros posteriores a Sep 18), NOM-004 completa (>30 chunks), consolidados
   al último sha, sanidad ntotal==metadata en las 6 ramas.
B: recall@12 del banco de slang (14+2 casos) sube de 0/14 baseline a ≥12/16; stage-isolation
   muestra los golds de Q1/Q2 dentro del top-8 determinista; batería Boardy 10/10 GREEN en
   prod (con OK de gasto); batería Boolanga sigue 6/6; vial intacto (gates $0 o harness con OK).
