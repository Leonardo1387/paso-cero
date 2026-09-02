# HANDOFF LABORAL/JURIS 2026-09-01_21 — JURISPRUDENCIA CORPORATIVO/LABORAL/CONSUMIDOR MONTADA Y VERDE ($0), falta F5 corporativo pagada (~$0.15-0.20, pedir OK)

Fecha: 2026-09-01
Track: CORPUS JURISPRUDENCIA (ramas nuevas) — continuación de _20 (CORPORATIVO base 10/10 verde en probes $0)
Cadena: _19 (LABORAL 10/10) → _20 (CORPORATIVO FASE 6 montada) → **_21 (este: +3 índices JURISPRUDENCIA)**

⚠️ ARRANQUE DE SESIÓN:
- Cargar skills `paso-cero-corpus-pipeline` + `paso-cero-handoff-protocol`.
- Este (_21) es el N más alto. Todo lo que sigue está VERIFICADO; no re-revisar nada.
- CLI: bloques shell con `;`/`#`/paréntesis/regex disparan blocklist → script .py + UN comando.
- search.py ACUMULA 3 hunks sin committear del track FISCAL (P1-FIX): verificar `git diff` SIEMPRE
  antes de commitear; este track ya commiteó lo suyo (commits 708f072 + a80e6be, patch parcial).

═══════════════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════════════
Paso Cero: RAG agéntico legal multi-rama en producción (español). MVP por rama:
corpus completo → FIX-B → probes $0 → slang → eval pagada (F5) → verde → siguiente rama.
Estado: LABORAL verde 10/10 (F5 pagada). CORPORATIVO base montada y verde en probes $0
(_20); este handoff añade las 3 ramas de JURISPRUDENCIA faltantes (pregunta del usuario:
"¿falta integrar las jurisprudencias de laboral y corporativo? Por lo menos de corporativo sí")
→ RESUELTO: CORPORATIVO-JURISPRUDENCIA, LABORAL-JURISPRUDENCIA y CONSUMIDOR-JURISPRUDENCIA
montados y verdes ($0). Falta SOLO la FASE 5 eval pagada de CORPORATIVO (~$0.15-0.20, pedir OK).

═══════════════════════════════════════════════════════════════════════════════
## 1. LO QUE SE HIZO EN ESTA SESIÓN (todo verificado, evidencia §4)
═══════════════════════════════════════════════════════════════════════════════

### 1.1 Triage de los 12 casos reales del usuario (batería 2026-09-01)
- 3 consumo (precio glitch/renovaciones/acción colectiva): CONSUMIDOR tiene LFPC+CCF → HIT;
  faltaba jurisprudencia (tesis sobre oferta pública, cláusulas abusivas, acciones colectivas).
- 3 fiscal (CSD restringido/materialidad/IVA con 69-B): FISCAL-SAT cubre CFF/RMF/LISR/LIVA y ya
  tenía jurisprudencia → HIT sin cambios.
- 3 COMEX (IMMEX faltantes/verificación origen T-MEC/valoración vinculadas): cubierto; CMX2 es
  el MISS preexistente conocido del track COMEX (ranking del capítulo de origen, no ausencia).
- 3 corporativo (voto restringido/fideicomiso zona restringida/fusión con pasivos fiscales):
  rama CORPORATIVO del _20 los cubre (LGSM/LIE/CCom/CFPC).
- Probe nuevo tests/probe_casos_20260901.py (12 casos, $0): **11 HIT / 1 MISS (CMX2)**.

### 1.2 Fixes de código (commit 708f072)
- **MISS COR1 → HIT**: faltaba el bloque CORPORATIVO en router/documentos_nombrados.py →
  añadido con 12 reglas regex→matchers (nombres `documento` verbatim del índice). El gate del
  boost es genérico ("la rama tiene mapa") → vial/CDMX byte-identicos.
- **Bug latente descubierto**: `_es_tesis_solo_laboral` (FIX #25-TAREA2) en _recuperar_tesis_juris
  excluye tesis de materia exclusivamente laboral del pool (correcto en COMEX/FISCAL), pero al
  montar LABORAL-JURISPRUDENCIA TODAS las tesis son laborales → iv=[] → índice inutilizable.
  FIX: `if filtro == "LABORAL": iv = list(range(len(registros_j)))` (search.py ~L2546). Gated por
  existencia del índice: sin 07-index/LABORAL-JURISPRUDENCIA el branch es inalcanzable →
  COMEX/FISCAL/vial byte-identicos.
- **Retry SCJN**: api_post devolvía cuerpo vacío ("Unexpected end of JSON input") en ~2/14
  términos → retry x3 con backoff 1.5s·(n+1).
- Commit selectivo: search.py tenía 4 hunks; el hunk 1 (L2543) es de ESTE track, hunks 2-4 son
  P1-FIX del track FISCAL → patch parcial (`git apply --cached /tmp/search_hunk1_juris.patch`).
  Verificado: 1 hunk en index, 3 quedan en working tree.

### 1.3 Scrapes SCJN + TFJA ($0, solo red pública)
- RAMA_CONFIG extendido en scrape_scjn_tesis.py + scrape_tfja_tesis.py (+ jsonl_to_pipeline_input.py).
- Épocas por criterio de vigencia: CORPORATIVO/CONSUMIDOR 10a+11a+12a SCJN + VII..IX TFJA;
  LABORAL solo 11a+12a SCJN (reforma 2019 rompe criterios previos) + VIII/IX TFJA.
- 6 corridas (SCJN secuencial bg + TFJA en paralelo): **SCJN CORPORATIVO 1,978 / LABORAL 1,858 /
  CONSUMIDOR 365; TFJA CORPORATIVO 181 / LABORAL 41 / CONSUMIDOR 55. TOTAL 4,478 tesis.**
- Integridad JSONL verificada (scripts/_diag_verifica_jsonl.py): 0 bad_json, 0 sin_rubro.

### 1.4 Build de los 3 índices (commit a80e6be, embeddings locales $0)
- `bash scripts/_build_juris.sh <RAMA>` (patrón establecido) → índices NUEVOS y AISLADOS:
  · 07-index/CORPORATIVO-JURISPRUDENCIA: **2,159 vectores** (T.C.C. 1443, SCJN 386, Plenos Circ. 109, Plenos Reg. 40, TFJA 181)
  · 07-index/LABORAL-JURISPRUDENCIA: **1,899 vectores** (T.C.C. 1286, Plenos Reg. 277, SCJN 236, Plenos Circ. 59, TFJA 41)
  · 07-index/CONSUMIDOR-JURISPRUDENCIA: **420 vectores** (T.C.C. 236, SCJN 103, TFJA 55, Plenos Circ. 17, Plenos Reg. 9)
- Sanidad (scripts/_diag_sanidad_juris_nuevas.py): los 3 ntotal==metadata, L2 norm OK.
- Activación en producción: AUTOMÁTICA. La inyección de tesis está gateada por existencia del
  índice en _recuperar_tesis_juris; R2 hizo el guardrail clave-aware universal. Sin código extra.
- tests/probe_juris_retrieval.py actualizado: CONSUMIDOR movido de la lista "sin jurisprudencia"
  a la lista mixta (ya tiene índice).

### 1.5 PLAYBOOK sec 6 (AGENTS.md #5) — commit 708f072
Registrados: boost docs-nombrados CORPORATIVO (bug/fix/verificación), gate LABORAL-juris,
retry SCJN + patrón transferible (rama escudo nueva ⇒ bloque en documentos_nombrados.py +
filtro de ruido nunca aplica a la rama dueña de esa materia).

═══════════════════════════════════════════════════════════════════════════════
## 2. SIGUIENTE ACCIÓN (orden)
═══════════════════════════════════════════════════════════════════════════════

### PASO 1 — FASE 5 eval pagada CORPORATIVO (~$0.15-0.20, GASTA → PEDIR OK AL USUARIO)
Ya existe scripts/_eval_corporativo_f5.py (batería C1..C10 del _20, rubrica honesta,
diag_guard en jsonl). Comando: `venv/bin/python scripts/_eval_corporativo_f5.py`
Salida: /tmp/eval_corporativo_f5.jsonl. C3 (concurso mercantil) y C4 (marca 170) son los 2 MISS
del harness slang del _20: leer diag_guard del jsonl para ver si el reranker Haiku los rescata.
Registrar en PLAYBOOK sec 6.

### PASO 2 — Tras F5 verde: commit + handoff de cierre ($0)
Commitear jsonl de resultados + PLAYBOOK. OJO con search.py: los 3 hunks P1-FIX FISCAL siguen
sin committear (verificar git diff antes).

### PASO 3 — Diferibles (NO bloquean MVP):
- CMX2 (verificación de origen T-MEC): MISS preexistente del track COMEX — candidato a boost
  por capítulo (TMEC_04) en documentos_nombrados.py o slang.
- Eval F5 LABORAL-JURISPRUDENCIA y CONSUMIDOR-JURISPRUDENCIA (opcional): hoy no hay batería
  pagada para ellas; sus probes $0 están verdes y la inyección es automática.
- GATE VIAL opcional (~$0.48): el cambio a search.py está gateado (rama LABORAL + gate de
  existencia del índice); probe_juris_retrieval + probe_juris_filtro_laboral verdes post-cambio.

¿GASTA? Paso 1 ~$0.15-0.20 (pedir OK). Todo lo demás $0.

═══════════════════════════════════════════════════════════════════════════════
## 3. CÓMO VERIFICAR SIN GASTAR (todo $0, ANTHROPIC_API_KEY="")
═══════════════════════════════════════════════════════════════════════════════
./venv/bin/python tests/probe_casos_20260901.py        # 11 HIT / 1 MISS (CMX2 preexistente)
./venv/bin/python tests/probe_juris_ramas_nuevas.py    # TODO OK (3 ramas x 2 queries)
./venv/bin/python tests/probe_juris_retrieval.py       # gate vial intacto + mixto OK
./venv/bin/python tests/probe_juris_filtro_laboral.py  # FIX #25 sin regresión
./venv/bin/python tests/probe_corporativo_sanidad.py   # 15/15, 0 flaky (rama base _20)
./venv/bin/python scripts/_diag_sanidad_juris_nuevas.py # 3 índices alineados

═══════════════════════════════════════════════════════════════════════════════
## 4. EVIDENCIA DE PROBES (verbatim) — todo $0
═══════════════════════════════════════════════════════════════════════════════

### 4.1 Probe 12 casos reales (post-fix boost CORPORATIVO)
Comando: `ANTHROPIC_API_KEY= timeout 500 ./venv/bin/python tests/probe_casos_20260901.py`
```
  [HIT ] CON1 (CONSUMIDOR): nucleo=['LFPC'] encontrados=['LFPC']
         docs_top: ['LFPC', 'CCF']
  [HIT ] CON2 (CONSUMIDOR): nucleo=['LFPC'] encontrados=['LFPC']
         docs_top: ['LFPC', 'CCF']
  [HIT ] CON3 (CONSUMIDOR): nucleo=['LFPC', 'Codigo_Federal_de_Procedimientos_Civiles'] encontrados=['LFPC']
         docs_top: ['LFPC', 'CCF']
  [HIT ] FIS1 (FISCAL-SAT): nucleo=['Codigo_Fiscal_Federacion'] encontrados=['Codigo_Fiscal_Federacion']
         docs_top: ['Codigo_Fiscal_Federacion', 'RMF_2026-DOF-28122025', 'Ley_IVA']
  [HIT ] FIS2 (FISCAL-SAT): nucleo=['Ley_ISR', 'Codigo_Fiscal_Federacion'] encontrados=['Codigo_Fiscal_Federacion']
         docs_top: ['Codigo_Fiscal_Federacion', 'RMF_2026-DOF-28122025', 'Reglamento_LIVA', 'Ley_IVA']
  [HIT ] FIS3 (FISCAL-SAT): nucleo=['Codigo_Fiscal_Federacion', 'Ley_IVA'] encontrados=['Ley_IVA']
         docs_top: ['RMF_2026-DOF-28122025', 'Ley_IVA']
  [HIT ] CMX1 (COMEX): nucleo=['Ley_Aduanera', 'Decreto_IMMEX_reforma_2020'] encontrados=['Decreto_IMMEX_reforma_2020']
         docs_top: ['IMMEX', 'Decreto_IMMEX_reforma_2020', 'RGCE_2026']
  [MISS] CMX2 (COMEX): nucleo=['TMEC_04_ESP_Reglas_de_Origen_CLEAN_Junio_2020'] encontrados=[]
         docs_top: ['TMEC_7CartaMXUSPriorUsers', 'TMEC_6CartaMXUSDistilledSpirits', 'TMEC_10ESPRemediosComerciales', 'TMEC_01ESPDisposicionesInicialesyDefinicionesGenerales']
  [HIT ] CMX3 (COMEX): nucleo=['Ley_Aduanera'] encontrados=['Ley_Aduanera']
         docs_top: ['Ley_Aduanera', 'Reglamento_Ley_Aduanera', 'TMEC_04_ESP_Reglas_de_Origen_CLEAN_Junio_2020', 'Anexo1delasRGCEpara2026']
  [HIT ] COR1 (CORPORATIVO): nucleo=['Ley_General_de_Sociedades_Mercantiles', 'Ley_de_Inversion_Extranjera'] encontrados=['Ley_General_de_Sociedades_Mercantiles', 'Ley_de_Inversion_Extranjera']
         docs_top: ['Ley_General_de_Sociedades_Mercantiles', 'Ley_de_Inversion_Extranjera', 'Ley_del_Mercado_de_Valores']
  [HIT ] COR2 (CORPORATIVO): nucleo=['Ley_de_Inversion_Extranjera'] encontrados=['Ley_de_Inversion_Extranjera']
         docs_top: ['Ley_de_Inversion_Extranjera']
  [HIT ] COR3 (CORPORATIVO): nucleo=['Ley_General_de_Sociedades_Mercantiles'] encontrados=['Ley_General_de_Sociedades_Mercantiles']
         docs_top: ['Ley_General_de_Sociedades_Mercantiles']
------------------------------------------------------------------------------
RESUMEN: 11 HIT / 1 MISS de 12
```

### 4.2 Probes jurisprudencia nueva ($0)
Comando: `ANTHROPIC_API_KEY= timeout 400 ./venv/bin/python tests/probe_juris_ramas_nuevas.py`
```
  [OK  ] CORPORATIVO | n=6 tesis | q='voto restringido accionistas control sociedad anonim...'
        top: clave='1a. IV/2017 (10a.)' organo='S.C.J.N.' epoca='10a. Época'
  [OK  ] CORPORATIVO | n=6 tesis | q='acta constitutiva inscripcion registro publico de co...'
        top: clave='VII.2o.(IV Región) 3 C (10a.)' organo='T.C.C.' epoca='10a. Época'
  [OK  ] LABORAL | n=6 tesis | q='despido injustificado indemnizacion ley federal del ...'
        top: clave='X.2o.T.1 L (11a.)' organo='T.C.C.' epoca='11a. Época'
  [OK  ] LABORAL | n=6 tesis | q='subcontratacion registro REPSE obligaciones patronal...'
        top: clave='IX-J-SS-156' organo='TFJA' epoca='IX/VIII'
  [OK  ] CONSUMIDOR | n=6 tesis | q='contrato de adhesion clausulas abusivas PROFECO...'
        top: clave='PC.I.C. J/8 C (11a.)' organo='Plenos de Circuito' epoca='11a. Época'
  [OK  ] CONSUMIDOR | n=6 tesis | q='error en el precio oferta publica comercio electroni...'
        top: clave='I.10o.A.47 A (11a.)' organo='T.C.C.' epoca='11a. Época'
--------------------------------------------------------------------------
RESUMEN: {'CORPORATIVO': 'OK', 'LABORAL': 'OK', 'CONSUMIDOR': 'OK'}
>>> TODO OK
```

### 4.3 No-regresión ramas existentes (post-fix search.py)
```
probe_juris_retrieval.py:
  GATE vial intacto : OK
  Retrieval mixto   : OK   (COMEX, FISCAL-SAT, CONSUMIDOR: ley=True, tesis=True)
  >>> TODO OK
probe_juris_filtro_laboral.py:
  OK  ninguna tesis laboral-pura en el pool FISCAL
  OK  tesis laboral 'separacion de juicios' (PR.P.T.CS. J/22 L) NO en pool COMEX
  OK  Anexo-24 (PR.A.C.CN. J/24 A) en top-2 cuota
  RESULTADO: OK TODO VERDE ($0). Fix #25 (T1+T2) sin regresion.
probe_corporativo_sanidad.py:
  VEREDICTO: VERDE — integridad=OK, recuperabilidad=15/15, determinismo=OK
```

### 4.4 Sanidad de los 3 índices nuevos
Comando: `./venv/bin/python scripts/_diag_sanidad_juris_nuevas.py`
```
[OK] CORPORATIVO-JURISPRUDENCIA: ntotal=2159 metadata=2159 norm_ok=True organos={'T.C.C.': 1443, 'S.C.J.N.': 386, 'Plenos Regionales': 40, 'Plenos de Circuito': 109, 'TFJA': 181}
[OK] LABORAL-JURISPRUDENCIA: ntotal=1899 metadata=1899 norm_ok=True organos={'Plenos Regionales': 277, 'T.C.C.': 1286, 'S.C.J.N.': 236, 'Plenos de Circuito': 59, 'TFJA': 41}
[OK] CONSUMIDOR-JURISPRUDENCIA: ntotal=420 metadata=420 norm_ok=True organos={'T.C.C.': 236, 'S.C.J.N.': 103, 'Plenos Regionales': 9, 'Plenos de Circuito': 17, 'TFJA': 55}
```

### 4.5 Integridad JSONL (scripts/_diag_verifica_jsonl.py)
```
CORPORATIVO_JURIS/tesis_scjn_corporativo.jsonl: 1978 lineas, bad_json=0, sin_rubro=0, con_texto=1970, claves_unicas=1966
CORPORATIVO_JURIS/tesis_tfja_corporativo.jsonl: 181 lineas, bad_json=0, sin_rubro=0, con_texto=0, claves_unicas=181
LABORAL_JURIS/tesis_scjn_laboral.jsonl: 1858 lineas, bad_json=0, sin_rubro=0, con_texto=1838, claves_unicas=1855
LABORAL_JURIS/tesis_tfja_laboral.jsonl: 41 lineas, bad_json=0, sin_rubro=0, con_texto=0, claves_unicas=41
CONSUMIDOR_JURIS/tesis_scjn_consumidor.jsonl: 365 lineas, bad_json=0, sin_rubro=0, con_texto=360, claves_unicas=365
CONSUMIDOR_JURIS/tesis_tfja_consumidor.jsonl: 55 lineas, bad_json=0, sin_rubro=0, con_texto=0, claves_unicas=55
```
(NOTA: TFJA con_texto=0 es el patrón conocido del _build_juris: el rubro ES el criterio y la
clave permite ubicar la tesis completa — igual que en COMEX/FISCAL.)

═══════════════════════════════════════════════════════════════════════════════
## 5. ESTADO GIT
═══════════════════════════════════════════════════════════════════════════════
Commits de esta sesión (master):
  708f072 feat(juris): scrapers extendidos + fix gate LABORAL + boost CORPORATIVO + retry SCJN
          + probe 12 casos (11/12 HIT) + eval F5 corporativo + PLAYBOOK sec6 (10 files)
  a80e6be feat(juris): corpus+indices CORPORATIVO/LABORAL/CONSUMIDOR-JURISPRUDENCIA
          (4,478 tesis: 2159/1899/420 vectores; 23 files, 169,616 ins)
Sin committear (track FISCAL, NO tocar): M scripts/_bateria_palanca2_fiscal.py,
  M tests/reporte_palanca2_fiscal.txt, M search.py (3 hunks P1-FIX),
  ?? HANDOFF_FISCAL_2026-08-12_{8..12}.md, ?? tests/probe_p1_*.py
Untracked sin committear: ?? 01-ocr/_parqueo_pre_corporativo_20260901_124412/ (128 PDFs COMEX
  aparcados), ?? corpus/*_JURIS no aplica (commiteados), scripts/_diag*.py (gitignored by design)

═══════════════════════════════════════════════════════════════════════════════
## 6. PITFALLS APRENDIDOS ESTA SESIÓN
═══════════════════════════════════════════════════════════════════════════════
1. SCJN api_post devuelve cuerpo vacío en el primer request de ~15% de los términos (Incapsula):
   SIEMPRE retry con backoff dentro del fetch del browser.
2. Filtros de ruido por materia (FIX #25) NO deben aplicar a la rama DUEÑA de esa materia:
   al montar <RAMA>-JURISPRUDENCIA, verificar que ningún filtro global vacíe el pool.
3. TFJA scraping en PARALELO con SCJN es seguro (servidores distintos, scripts idempotentes
   por vistos-set) — acorta el wall-time de ~1/3.
4. Rama escudo nueva ⇒ SIEMPRE añadir bloque en router/documentos_nombrados.py con nombres
   `documento` VERBATIM de metadata.json, o los docs saturadores aplastan la ley objetivo.
5. El probe gate (probe_juris_retrieval.py) lista ramas "sin jurisprudencia": al montar un
   índice nuevo, MOVER esa rama a la sección mixta o el probe falla con razón.
6. Contar hunks de git diff con `.count("@@")` sobre el texto da falsos positivos (contexto
   de código contiene @@); usar `grep -c "^@@"`.
