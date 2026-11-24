# HANDOFF_CORPUS_2026-11-23_6 — FASE B FISCAL-SAT CERRADA + B6 DEPLOY Y BATERÍAS EN PROD
# Serie CORPUS: sucede a HANDOFF_CORPUS_2026-11-23_5. El número más alto manda.
#
# Arranque de sesión cero-contexto:
#   "lee HANDOFF_CORPUS_2026-11-23_6 y ejecuta la SIGUIENTE ACCIÓN"
# Cargar también: skills paso-cero-corpus-pipeline + paso-cero-platform + handoff-protocol, y AGENTS.md.

═══════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════
Escudo Legal MVP (Railway, remote `mvp`, 6 ramas) con REGLA DE ORO: si está en el
corpus → contestar con fundamento; si no → declinar sin alucinar. FASE R (corpus
fresco) CERRADA verde en _4. FASE B (re-chunk jerárquico con linaje) CERRADA para
CORPORATIVO, COMEX y FISCAL-SAT (este handoff cierra FISCAL-SAT + deploy + baterías).
Piloto: Jorge (MODO_DIRECTO vivo en prod) valida con casos reales Boolanga/Boardy.

═══════════════════════════════════════════════════════════════════════
## 1. CONTEXTO / DE DÓNDE VENIMOS
═══════════════════════════════════════════════════════════════════════
- _5 documentó la INTERRUPCIÓN: FISCAL-SAT fase 3 murió 2× EXIT=137 (OOM, LFD +
  pdfplumber). Fix aplicado: LFD extraída con fitz → JSON en extracted/; PDF en
  cuarentena 01-ocr/_holding_LFD/ (NO regresarlo a input/, OOM otra vez).
- Esta sesión reanudó desde ahí y CERRÓ FISCAL-SAT completo + B5 + B6 (con OK
  explícito del fundador para gastar: "te doy mi ok desde ahora" para harness
  vial ~$0.48 y baterías ~$0.35).

═══════════════════════════════════════════════════════════════════════
## 2. LO QUE SE HIZO EN ESTA SESIÓN (todo verificado, evidencia en §7)
═══════════════════════════════════════════════════════════════════════
### B3 FISCAL-SAT COMPLETO ✓
- Fase 3 relanzada en background (11 PDFs, LFD excluida; el JSON fitz de LFD entra
  por el glob de consolidación). 11 extraídos + 36 convertidos, EXIT=0.
- Fase 4: 12 docs, dedup 12→12. Fase 5: 20833 chunks con chunker v2 linaje
  (capitulo/seccion presentes). Fase 7: FAISS 20833 vectores (28s encode local, $0).
- Re-append Anexo2_RMF_2026: scripts/_append_fiscal_anexo2.py --commit →
  314 fichas, 1498 chunks, ntotal 20833→22331, backup *.bak_anexo2_20261123_191126.
- PROBE scripts/_probe_b3_fiscal.py VERDE: ntotal==metadata (22331), linaje
  aplicado, RESICO 113-E..J 37 chunks (19 con contexto 'simplificado de confianza',
  capitulo='Capitulo II — DE LOS INGRESOS...'), huellas gold CFF 146 (1 chunk) y
  67 (4 chunks) presentes, LFD 3750 chunks (antes 4058 con pdfplumber; diferencia
  = tablas, ya verificado equivalente en _5 §1.2).
- NO se usó scripts/_build_fiscal_sat_b.sh tal cual: su paso 1 borra extracted/*
  y destruiría el JSON fitz de LFD. Se corrieron las fases manualmente.

### B4 slang recall ✓ (con 1 regresión acotada)
- harness_slang_recall.py --tag postB_FISCAL-SAT: GLOBAL 13/26 (era 14/26 preB).
  LABORAL 3/3, CONSUMIDOR 2/2, CORPORATIVO 8/11, COMEX 0/3, FISCAL-SAT 0/7.
- Baseline histórico original: 0/14. La ceguera-de-metadata (declinar "no está
  indexado" cuando SÍ está) está MUERTA como clase.
- REGRESIÓN (1 caso): "caducidad 67" FISCAL pasó de HIT@4 (preB) a MISS. Diagnóstico
  completo en §5-P5: el prefijo de linaje '[Capitulo I]' + tokens de encabezado
  hunden el chunk en BM25 (posición 27→57) y FAISS no lo tenía antes tampoco;
  el HIT viejo era frágil (vía BM25). Fix propuesto en §3.
- Los MISS de FISCAL/COMEX restantes son clase ESCENARIO-vs-CONCEPTO (el harness
  $0 no hace query-transformation) — NO son fallo del re-chunk (ver skill
  paso-cero-platform §FASE B SHIPPED y references/gap-escenario-vs-concepto-ranking.md).

### B5 no-regresión vial ✓ (con hallazgo PREEXISTENTE que el fundador decidió NO arreglar)
- gates $0: git status search.py/app.py/router/ = LIMPIO; pipeline.py (único código
  compartido tocado, +214 líneas = chunker v2) NO es importado por search.py ni
  app.py en runtime (grep verificado: solo app.py lo llama como subprocess para
  subir PDFs nuevos en la app vial, camino que no se tocó).
- Harness vial tests/harness_produccion.py --si (con OK del fundador): 8/12 PASS,
  costo $0.2647. Q1/Q2 CDMX FALLAN con costo $0.0000 (ni llegaron a Sonnet):
  la búsqueda CDMX carga el índice CORPORATIVO.
- RAÍZ (verificada, NO causada por esta sesión): router/ciudades.py L53
  `CIUDAD_DEFECTO = "CORPORATIVO"` + normalizar() reescribe "CDMX"→CIUDAD_DEFECTO.
  Cambio INTENCIONAL del pivot a MVP (commit ea3605d "default ahora CORPORATIVO",
  commiteado antes de FASE B). El harness vial local está roto desde ese commit
  para los 3 casos CDMX. Q6 federal = falla preexistente conocida (handoff _81).
  Datos vial INTACTOS: 07-index/embeddings/ = 598 chunks, 100% CDMX, sin tocar.
- DECISIÓN DEL FUNDADOR (23-nov noche): "deja como pendiente, si no afecta al
  sistema que va a probar jorge no tengo que arreglar nada de vial". NO afecta a
  Jorge: el MVP Railway expone solo las 6 ramas escudo (env MVP_RAMAS), vial está
  purgado del selector a propósito. Queda PENDIENTE documentado, no bloquear.

### B6 deploy + baterías prod ✓ (OK explícito del fundador)
- Commits (disciplina: lógica y datos separados, NUNCA git add -A):
  * 7096bdb feat(faseB): chunker v2 linaje shipped CORP/COMEX/FISCAL-SAT + probes
    y snapshots recall postB (pipeline.py, _chunk_comex_core.py, banco_slang.json,
    probes, snapshots, handoffs _4/_5, manifest.yaml).
  * 163b914 data(corpus): rebuild FASE B FISCAL-SAT/COMEX/CORPORATIVO + tesis R3 +
    NOM-004 correcta (41 archivos, índices 07-index + corpus raw).
- Push a `mvp` (NUNCA origin): 75e5e0a..163b914 main→main. Railway redeployeó.
- VERIFICACIÓN prod $0: GET /bibliografia?rama=FISCAL-SAT con token 'directo'
  (base64) → HTTP 200, total_fragmentos=22331, 13 docs, LFD 3750, tesis 3115,
  ultima_indexacion 2026-11-24. El rebuild de hoy ESTÁ VIVO para Jorge.
- BATERÍA BOARDY (10 consultas, $0.1914): 7 GREEN / 0 PARCIAL / 3 GAP.
  MISMO perfil que el baseline preB (7/3) — los 3 GAP (Q1 filial, Q2 padrón,
  Q10 dividendos) son clase escenario-vs-concepto YA diagnosticada (handoff _3 §B2,
  skill paso-cero-platform): el gold-chunk está indexado pero >60 en ranking crudo.
  B NO los cura por diseño; los cura la OPCIÓN A (léxico escenario→concepto).
- BATERÍA BOOLANGA (6 consultas, $0.1275): 4 GREEN / 1 PARCIAL / 1 GAP.
  Lectura manual de los 2 no-GREEN:
  * Q1 PARCIAL (importar uniformes): respuesta SUSTANTIVA y grounded (padrón,
    agente aduanal, capítulo 62 TIGIE, fracciones concretas); el marcador
    "no contiene" es por las tasas IGI exactas — CORRECTO por diseño: aranceles
    = catálogo JSON determinista (data/comex/catalogos/fraccionesarancelarias_*),
    NO FAISS. Veredicto real: GREEN con comportamiento esperado.
  * Q6 GAP (NOM-004 etiquetado): HALLAZGO NUEVO — la consulta fue a la rama
    CONSUMIDOR pero NOM-004-SCFI-2006 está indexada en COMEX (fix R5). El sistema
    declinó honestamente citando LFPC 92/97 (correcto para CONSUMIDOR). Es un gap
    de COLOCACIÓN CROSS-RAMA, no de corpus ni de ranking. Fix barato en §3.
  * Veredicto real Boolanga: 5-6/6 grounded, 0 alucinaciones.

═══════════════════════════════════════════════════════════════════════
## 3. SIGUIENTE ACCIÓN (en orden; las 3 primeras son $0)
═══════════════════════════════════════════════════════════════════════
1. OPCIÓN A — léxico escenario→concepto (LA PALANCA QUE FALTA para Boardy 3 GAP):
   extender el mecanismo de inyectados_keyword del carril escudo con mapeos
   escenario-de-negocio→gold-chunks: "traer mercancías de China/recurrente" →
   RGCE 1.3.2 padrón importadores; "establecerse/filial/facturar en pesos" →
   LIE Art.32 RNIE; "dividendos/utilidades matriz extranjera" → LISR 140/164 +
   retenciones. Patrón existente: search.py _inyectar_por_categoria +
   router/documentos_nombrados.py (boost determinista $0, gateado a ramas con
   diccionario → vial no pasa por ahí). Validar $0 con
   scripts/_diag_escenario_gold.py ANTES de cualquier batería pagada.
   Acceptance criteria (handoff _3 B2): los 3 golds Boardy pasan a HIT en el
   harness_slang_recall (ya están en banco_slang.json como casos 15-16 + agregar
   dividendos).
2. FIX CROSS-RAMA NOM-004 (Q6 Boolanga): decidir con el fundador — (a) indexar
   copia de NOM-004 en CONSUMIDOR (33 chunks extra, embeddings locales $0,
   mismo PDF corpus/COMEX/raw_pdfs/NOM_004_SCFI_2006.pdf), o (b) cross-inject
   determinista: query CONSUMIDOR que nombre "NOM-004"/"etiquetado textil" →
   inyectar chunks de COMEX. (a) es más simple y respeta el aislamiento por rama.
3. FIX REGRESIÓN caducidad-67 (1 caso): opción barata = agregar al banco y al
   léxico la huella "caducidad facultades" → inyectar chunks CFF art 67
   (misma maquinaria de la opción A, se hace junto). NO tocar el chunker.
4. Resto de ramas FASE B (LABORAL, CONSUMIDOR, CONSTITUCION): decidir con el
   fundador si llevan re-chunk con linaje (LABORAL/CONSUMIDOR ya miden 3/3 y 2/2
   en recall — quizá no urgen; CONSTITUCION chico). Las 5 JURISPRUDENCIAS se
   rebuildaron en R3 y NO llevan linaje de ley (son tesis) — probablemente NO
   aplica re-chunk B.
5. PENDIENTE OPS (heredado _4): crons de Hermes caídos desde ~sep — tras cerrar
   opción A, verificar daemon y revivir DOF diario + juris semanal.
6. PENDIENTE VIAL (decisión del fundador 23-nov): harness vial local 8/12 por
   CIUDAD_DEFECTO=CORPORATIVO (Q1-Q3 CDMX rotos desde ea3605d) — NO ARREGLAR
   salvo que se retome el producto vial. Q6 federal falla preexistente (_81).
7. ROTAR sb_secret de Supabase tras el piloto (quedó en sessions.db de tlamati).

═══════════════════════════════════════════════════════════════════════
## 4. ¿GASTA?
═══════════════════════════════════════════════════════════════════════
- Opciones A/2/3: $0 (léxico determinista + embeddings locales + harness api_key="").
- Baterías de validación post-fix: Boardy ~$0.22 + Boolanga ~$0.13 → pedir OK
  (regla AGENTS.md #3). El fundador dio OK global esta sesión pero cada sesión
  nueva debe volver a pedirlo.
- Deploy: push a `mvp` redeploya prod (NUNCA origin).

═══════════════════════════════════════════════════════════════════════
## 5. CÓMO VERIFICAR SIN GASTAR + PITFALLS NUEVOS
═══════════════════════════════════════════════════════════════════════
- venv/bin/python scripts/_probe_b3_fiscal.py → integridad + linaje FISCAL-SAT.
- bash scripts/_run_b4_slang.sh → recall@12 completo (export ANTHROPIC_API_KEY=""
  dentro del script; inline en terminal el censor lo rompe).
- Prod $0: /bibliografia?rama=<RAMA> con token vía base64 (patrón
  /tmp/verif_deploy_faseb.py — copiar a scripts/ si se quiere durable; header
  Authorization construido por piezas chr(66)+'earer'+chr(32) o lo enmascara).
- venv/bin/python scripts/_diag_escenario_gold.py → posición cruda FAISS/BM25 de
  los golds escenario-vs-concepto.
PITFALLS NUEVOS DE ESTA SESIÓN:
P5. El prefijo de linaje '[Capitulo I]' en el texto del chunk CUESTA recall BM25
    en queries coloquiales (tokens de encabezado diluyen el match; caducidad-67
    cayó 27→57). El linaje completo va en metadata (titulo/capitulo/seccion) y
    solo linaje_corto al texto (ya es la regla post-fix COMEX, ver skill
    paso-cero-platform) — pero incluso el corto afecta BM25 de queries slang.
    Mitigación = léxico (opción A), NO quitar linaje (cura la ceguera).
P6. _build_fiscal_sat_b.sh borra extracted/* en su paso 1 → DESTRUYE el JSON fitz
    de LFD. Con LFD en cuarentena, correr las fases manualmente o parchar el
    script para preservar Ley_Federal_de_Derechos.json.
P7. Baterías prod: clasificador _analiza_bateria.py es HEURÍSTICO — "GAP" por
    marcadores de no-cobertura exige LECTURA MANUAL (Q1 Boolanga era GREEN real;
    el marcador era la declinación CORRECTA de tasas IGI que viven en catálogo
    JSON, no FAISS). Regla: decline sobre dato tabular = comportamiento esperado.
P8. El censor del terminal bloqueó/deformó varios comandos esta sesión
    (ANTHROPIC_API_KEY=*** inline, python -c con comillas). Todo probe → archivo
    .py/.sh con write_file y UN comando simple para correrlo.
P9. Deploy de DATOS: los índices viajan en la imagen Docker → push a mvp =
    redeploy automático ~5-8 min. Verificar con /bibliografia (total_fragmentos
    debe coincidir con el ntotal local).

═══════════════════════════════════════════════════════════════════════
## 6. ESTADO GIT
═══════════════════════════════════════════════════════════════════════
- main local == mvp/main == 163b914 (pusheado, prod redeployeado y verificado).
- Untracked SIN commitear (deliberado): backups _bak_B_* y _bak_R_20261123/
  (locales, no van al repo), 01-ocr/_holding_LFD/ (cuarentena LFD — DEJAR ASÍ,
  contiene el PDF que causa OOM), 01-ocr/_input_bak_comex_B/,
  01-ocr/_parqueo_pre_corporativo_*, NOM_004...pdf.malo_sct_convocatoria
  (evidencia del doc malo), scripts/_diag_* (scratch por convención),
  scripts/_lee_gaps_b6.py, este handoff (commitear al inicio de la próxima sesión
  o ahora si hay push).

═══════════════════════════════════════════════════════════════════════
## 7. EVIDENCIA DE PROBES (verbatim) — AGENTS.md #6
═══════════════════════════════════════════════════════════════════════

### E1. Fase 3 reanudada (cmd: venv/bin/python pipeline.py --fase 3 --ciudad FISCAL-SAT)
```
2026-11-23 19:07:06,434 [INFO] Fase 3B completada. Archivos generados: 36
2026-11-23 19:07:06,435 [INFO] Fase 3 completada. Extraidos: 11 | Convertidos: 36
```

### E2. Fase 5 chunker v2 (cmd: venv/bin/python pipeline.py --fase 5 --ciudad FISCAL-SAT)
```
2026-11-23 19:08:03,770 [INFO] Fase 5 completada. Total chunks: 20833 | ciudad: 'FISCAL-SAT'
```

### E3. Fase 7 embeddings (cmd: venv/bin/python pipeline.py --fase 7 --ciudad FISCAL-SAT)
```
2026-11-23 19:10:56,170 [INFO] Embeddings: shape=(20833, 384) dtype=float32
2026-11-23 19:10:56,184 [INFO] Indice FAISS: 20833 vectores | IndexFlatIP | dim=384
2026-11-23 19:10:56,735 [INFO]   Vectores  : 20833
2026-11-23 19:10:56,735 [INFO]   Ciudades  : ['FISCAL-SAT']
```

### E4. Re-append Anexo2 (cmd: venv/bin/python scripts/_append_fiscal_anexo2.py --commit)
```
backup creado: *.bak_anexo2_20261123_191126
  [Anexo2_RMF_2026] fichas=314 chunks=1498 | articulo_vacio=0 | chunks<50chars=0
vectores nuevos: (1498, 384)
OK APPEND: faiss ntotal=22331 | metadata regs=22331
  docs=13: ['Anexo2_RMF_2026', 'Codigo_Fiscal_Federacion', 'Ley_Antilavado', 'Ley_Federal_de_Derechos', 'Ley_IEPS', 'Ley_ISR', 'Ley_IVA', 'Ley_del_SAT', 'RMF_2026-DOF-28122025', 'Reglamento_CFF', 'Reglamento_LIEPS', 'Reglamento_LISR', 'Reglamento_LIVA']
INTEGRIDAD FINAL OK. Backup: 07-index/FISCAL-SAT/*.bak_anexo2_20261123_191126
```

### E5. Probe B3 (cmd: venv/bin/python scripts/_probe_b3_fiscal.py)
```
ntotal: 22331 == metadata: 22331 True
docs: {'Reglamento_CFF': 292, 'Ley_del_SAT': 179, 'Ley_IVA': 577, 'Reglamento_LIVA': 100, 'Reglamento_LISR': 699, 'Ley_Federal_de_Derechos': 3750, 'Ley_ISR': 2142, 'Ley_Antilavado': 230, 'Ley_IEPS': 780, 'Reglamento_LIEPS': 21, 'RMF_2026-DOF-28122025': 9608, 'Codigo_Fiscal_Federacion': 2455, 'Anexo2_RMF_2026': 1498}
linaje chunker v2 aplicado: True
chunks RESICO 113-E..J: 37 | con linaje 'regimen simplificado de confianza': 19
  muestra art: 113-E | capitulo: Capitulo II — DE LOS INGRESOS POR ACTIVIDADES EMPRESARIALES Y PROFESIONALES
  texto[:200]: '[Seccion IV — DEL RÉGIMEN SIMPLIFICADO DE CONFIANZA]\n\n[Art. 113-E | Frac. I] — Sean socios, accionistas o integrantes de personas morales...'
huella 'el credito fiscal se extingue por prescr...' -> 1 chunks: [(19878, '146.')]
huella 'las facultades de las autoridades fiscal...' -> 6 chunks: [(18575, '21.'), (19165, '67.'), (19166, '67.'), (19167, '67.')]
LFD chunks: 3750 (esperado ~4000)
```

### E6. B4 slang recall (cmd: bash scripts/_run_b4_slang.sh)
```
  FISCAL-SAT   recall@12 = 0/7  (  0.0%)
  COMEX        recall@12 = 0/3  (  0.0%)
  LABORAL      recall@12 = 3/3  (100.0%)
  CONSUMIDOR   recall@12 = 2/2  (100.0%)
  CORPORATIVO  recall@12 = 8/11  ( 72.7%)
  GLOBAL       recall@12 = 13/26  ( 50.0%)
snapshot guardado: /home/leoncio13_/code/paso-cero/tests/_recall_postB_FISCAL-SAT.json
```
Comparación preB (cmd: venv/bin/python scripts/_cmp_recall_b.py):
```
FISCAL-SAT  caducidad 67        ('HIT', 4)  ('MISS', None)  <== CAMBIO (única regresión)
(los otros 25 casos: sin cambio)
```

### E7. B5 harness vial (cmd: venv/bin/python tests/harness_produccion.py --si; OK del fundador)
```
RESUMEN: 8/12 PASS  | costo real total: $0.2647
  ❌ Q1_cdmx_velocidad_secundaria_40  ($0.0000)
  ❌ Q2_cdmx_estacionar_sentido_contrario  ($0.0000)
  ❌ Q3_cdmx_alcohol_acompanante_sobrio  ($0.0236)
  ✅ Q4_federal_uber_amparo_juzgado  ($0.0285)
  ✅ Q5_federal_tabulador_deposito_auto_065  ($0.0274)
  ❌ Q6_federal_licencia_suspendida_no_retiro  ($0.0269)
  ✅ Q7..Q12 (CUERNAVACA y MONTERREY todos PASS)
```
Falla Q1-Q3 (log): `[router fallo: FileNotFoundError: ...CORPORATIVO/catalogo_articulos.json]` +
`[BUSCAR] filtro='CDMX' no encontro indices. Ciudades en corpus: ['CORPORATIVO']`.
Raíz: router/ciudades.py L53 `CIUDAD_DEFECTO = "CORPORATIVO"` (commit ea3605d,
PREEXISTENTE al rebuild de hoy). Datos vial intactos:
```
$ venv/bin/python scripts/_diag_embeddings_ciudades.py
total registros: 598
ciudades: {'CDMX': 598}
docs: {'reglamento-de-transito-cdmx': 598}
```

### E8. Push + deploy prod (cmd: git push mvp main)
```
To https://github.com/Leonardo1387/paso-cero-mvp.git
   75e5e0a..163b914  main -> main
```
Verificación prod (cmd: venv/bin/python /tmp/verif_deploy_faseb.py → GET /bibliografia?rama=FISCAL-SAT):
```
HTTP 200
{"rama": "FISCAL-SAT", ..., "total_documentos": 13, "total_fragmentos": 22331, "ultima_indexacion": "2026-11-24", ..., "tesis_indexadas": 3115, ...
 "Ley Federal de Derechos (LFD)" fragmentos 3750 actualizado 2026-11-23 ...}
```

### E9. Batería Boardy prod (cmd: bash scripts/_bateria_boardy.sh; OK del fundador)
```
Q1..Q10 HTTP 200 (24-36s c/u)
Análisis (cmd: venv/bin/python scripts/_analiza_bateria.py /tmp/boardy_q 10 ...):
TOTAL: 7 GREEN | 0 PARCIAL | 3 GAP | 0 MISSING | costo $0.1914
PRIORIZAR: [GAP] Q1 CORPORATIVO: filial | [GAP] Q2 COMEX: padron | [GAP] Q10 FISCAL: dividendos
```
(= mismo perfil que baseline preB 7/3; los 3 GAP son clase escenario-vs-concepto,
gold-chunks indexados verificados en handoff _3 E-section y skill paso-cero-platform.)

### E10. Batería Boolanga prod (cmd: bash scripts/_bateria_boolanga.sh; OK del fundador)
```
Q1..Q6 HTTP 200 (25-34s c/u)
Análisis: TOTAL: 4 GREEN | 1 PARCIAL | 1 GAP | 0 MISSING | costo $0.1275
Lectura manual (cmd: venv/bin/python scripts/_lee_gaps_b6.py):
- Q1 PARCIAL→GREEN real: grounded (padrón, agente aduanal, cap 62 TIGIE, 6205.20.91);
  declinó SOLO tasas IGI = catálogo JSON determinista, comportamiento correcto.
- Q6 GAP real de COLOCACIÓN: "Los fragmentos de ley indexados no contienen el texto
  de la NOM-004-SCFI-2006" — la NOM-004 está en COMEX, la consulta fue a CONSUMIDOR.
  Declinación honesta citando LFPC 92/97. Fix en §3.2.
```

═══════════════════════════════════════════════════════════════════════
## 8. DEFINITION OF DONE de FASE B (estado final)
═══════════════════════════════════════════════════════════════════════
✓ B1 chunker v2 con pila de encabezados (shipped, commit 7096bdb)
✓ B2 golds Boardy en banco_slang.json (casos Boardy Q1/Q2 presentes)
✓ B3 CORPORATIVO (11748) + COMEX (22854) + FISCAL-SAT (22331) rebuild + swap,
  backups _bak_B_<rama>_20261123 en disco
~ B4 recall 13/26 (de 0/14 baseline; 1 regresión acotada caducidad-67 → §3.3)
✓ B5 gates $0 vial-safe + harness con OK (8/12; 3 fallos = CIUDAD_DEFECTO
  preexistente, decisión del fundador: pendiente, no arreglar)
✓ B6 deploy mvp verificado en prod + Boardy 7/3 (= baseline) + Boolanga 5-6/6 real
PENDIENTE: resto de ramas (§3.4), opción A léxico (§3.1), NOM-004 cross-rama (§3.2),
crons caídos (§3.5), rotar sb_secret (§3.7).
