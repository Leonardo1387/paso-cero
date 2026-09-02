# HANDOFF FISCAL 2026-08-12_10 — MASTER NEXT-SESSION: P1-fix / P2-slang / LABORAL-corpus

Fecha: 2026-08-12
Track: RETRIEVAL escudo (multi-rama). Este handoff es el PUNTO DE ARRANQUE para la sesión nueva.
Cadena: _7 (PALANCA 3) → _8 (auditoría e2e 13 logs + 3 patrones + roadmap LABORAL) →
  _9 (probe $0 de P1 EJECUTADO → CORRIGE el diagnóstico de P1) →
  **_10 (este: consolida las 3 vías ejecutables + corpus objetivo LABORAL con la lista del asesor)**
Modelo: Sonnet basta. Regla AGENTS.md #6: afirmación verde/roja lleva comando + salida verbatim.

⚠️ ANTES DE NADA (arranque de sesión):
- Cargar skills `paso-cero-corpus-pipeline` + `paso-cero-handoff-protocol`.
- La MEMORIA está ~99%/~96% llena → NO hacer memory(add) (dispara loop). Escribir hechos nuevos AQUÍ.
- El HANDOFF manda. Este (_10) es el N más alto de la serie FISCAL, dated hoy → arranca por aquí.
- CLI/terminal: bloques shell con `;` `#` paréntesis o regex/grep disparan la blocklist o los deniega
  el usuario. Usar tools nativas (search_files/read_file/patch/write_file) y para scripts UN `.py`
  con UN solo comando `./venv/bin/python tests/<x>.py`. Modelos Anthropic (sonnet-4-6, haiku-4-5) OK.

═══════════════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════════════
MVP escudo legal (FISCAL-SAT/COMEX/LABORAL/CONSUMIDOR) apto para demo/piloto Citibanamex (meta 2
meses): retrieval grounded, 0 alucinaciones, citas de fuente CORRECTAS. Dos frentes vivos:
(1) endurecer precisión de cita en las ramas ya vivas (P1/P2 de FISCAL, transferibles); (2) dejar
LABORAL "que funcione bien" = corpus completo + medición $0 + batería.

═══════════════════════════════════════════════════════════════════════════════
## 1. ESTADO ACTUAL VERIFICADO (2026-08-12)
═══════════════════════════════════════════════════════════════════════════════
- FISCAL-SAT: FAISS 21141 vec/12 docs + -JURISPRUDENCIA 3071 tesis. PALANCA 3 ON en prod.
  Auditoría _8: 7/8 fiscales fundadas, 0 alucinaciones. LISTO para demo/piloto.
- COMEX: FAISS 19264 vec/128 docs + -JURISPRUDENCIA. 5/5 sanas en la auditoría.
- LABORAL: FAISS 4604 vec, articulo poblado 4604/4604, **3 docs indexados**: LFT (3081) ·
  LSS=Ley del Seguro Social/IMSS (1102) · LIFNVT=INFONAVIT (421). SIN índice -JURISPRUDENCIA
  (tesis laborales = 0, gate por existencia del índice → _recuperar_tesis_juris devuelve []).
  LABORAL YA está en CORPUS_ESCUDO_LEGAL → PALANCA 2/3 y los fixes P1/P2/P3 lo cubren por _es_escudo.
- raw_pdfs LABORAL disponibles NO indexados (verificado _8): LFTSE.pdf · LISSSTE.pdf · NOM-035-STPS-2018.pdf.
- Índices/FAISS INTOCADOS. Carril vial/CDMX INTOCADO. PALANCA 2 y 3 en True.
- git: rama con M docs/PLAYBOOK, untracked HANDOFF_*_8/_9/_10 y tests/probe_p1_replay_consulta5.py (sin commit).

═══════════════════════════════════════════════════════════════════════════════
## 2. TRES VÍAS EJECUTABLES (elegir; pedir OK donde GASTA — AGENTS.md #3)
═══════════════════════════════════════════════════════════════════════════════

### 4.A — FIX de PATRÓN 1 (cita de FUENTE numérica huérfana). PRIORIDAD ALTA (mayor riesgo legal).
CONTEXTO CORREGIDO (ver _9 y PLAYBOOK "CORRECCIÓN _9"): el diagnóstico del _8 estaba MAL. El "80"
de "FUENTE: Art. 80 Ley ISR" NO entra al contexto por ningún camino (intersección respuesta∩contexto
= VACÍA). La respuesta pasó por la rama CLAVE-AWARE R1g (search.py L5521-5532): cita verbatim la
tesis '1a./J. 75/2025 (11a.)' del pool → grounded_local=True. RAÍZ REAL = el guardrail es
GROUNDED A NIVEL-RESPUESTA BINARIO: un solo ancla válida (la clave) avala TODA la respuesta, incluida
una FUENTE numérica que nadie verificó.
FIX DISEÑADO ($0 el código; gated escudo): en validar_groundedness, tras la rama clave_aware_local
(L5524), si grounded_local se logró SÓLO por clave-aware (o sólo por overlap, sin art verificado) y la
respuesta afirma un patrón "FUENTE: Art. N … Ley …" / "Art. N Ley del …" cuyo N ∉
expandir_conjunto(arts_en_contexto) → opción B recomendada: PODAR esa línea FUENTE numérica dejando
el criterio jurisprudencial (el abogado se queda con la tesis real, no con un artículo equivocado);
opción A: escalar a Haiku. NO es permit-only (es lo contrario: hay que DETECTAR algo que hoy pasa).
Gate: sólo entra si es escudo (hay tesis en pool / _es_escudo); vial (ciudad CDMX/vacía, sin tesis)
pasa por el código viejo — verificar con grep antes de mergear.
¿GASTA? El código $0, pero VALIDAR exige batería pagada de no-regresión escudo (~8 queries fiscales)
para confirmar que NO re-bloquea las 7/8 fundadas → **PEDIR OK antes de la batería**.
VERIFICAR SIN GASTAR primero: re-correr `./venv/bin/python tests/probe_p1_replay_consulta5.py`
(debe seguir mostrando intersección VACÍA + clave-aware=1a./J.75/2025) y `./venv/bin/python
router/legal_ids.py` (AUTOTEST OK). Escribir un probe nuevo que replay la respuesta CON el fix y
confirme que la FUENTE '80' se poda pero la tesis sobrevive.

### 4.B — FIX de PATRÓN 2 (recall por slang/acrónimo, ej. RESICO). $0 hasta la batería.
Caso A/B del mismo log: "que debo hacer para ser RESICO" → DECLINA; "…régimen simplificado de
confianza" → responde perfecto (113-E/113-G ISR). El chunk existe; falla el matching léxico de la
query corta. FIX ($0, gated escudo): diccionario acrónimos→forma-canónica aplicado en el carril
escudo ANTES de FAISS/BM25 (resico→régimen simplificado de confianza; EFOS/EDOS→69-B; DIOT; etc.).
NO tocar traducción vial. Medir con tests/harness_slang_recall.py (extender tests/banco_slang.json
con la variante-acrónimo; gold anclado a HUELLA DE TEXTO, no a label articulo).
¿GASTA? Diccionario + harness recall@12 = $0. Sólo la batería e2e final GASTA → pedir OK.

### 4.C — ABRIR LABORAL ($0-first). Ver §3 (corpus objetivo) para el "qué va".
Secuencia $0-first (del _8, sigue vigente):
  1. [$0] Diag recall por TEXTO: `./venv/bin/python tests/harness_slang_recall.py` sobre las 3
     queries LABORAL de banco_slang.json → baseline. Ver si LFT/LSS/INFONAVIT ya responden.
  2. [$0] Confirmar qué preguntas laborales típicas caen fuera por falta de LFTSE/LISSSTE/NOM-035.
  3. [GASTA poco, OK] APPEND incremental de los PDFs faltantes a la rama viva (faiss IndexFlatIP.add
     + append metadata + backup _bak_NN). NUNCA rebuild fase5/fase7 (borra los 3 docs vivos).
  4. [$0] Re-correr harness recall → medir delta.
  5. [GASTA, OK] Batería pagada e2e ~8 queries laborales (patrón _bateria_palanca2_fiscal), lectura
     MANUAL contra tabla objetivo, reportar en 2 ejes (seguridad/recall).
  6. Fase 2: índice LABORAL-JURISPRUDENCIA (§3.D).

═══════════════════════════════════════════════════════════════════════════════
## 3. CORPUS OBJETIVO LABORAL — "qué debe tener" (lista asesor externo × estado real)
═══════════════════════════════════════════════════════════════════════════════
Leyenda de estado:
  [✓IDX]   ya indexado en 07-index/LABORAL/  (no tocar salvo reforma DOF)
  [RAW]    PDF disponible en disco, FALTA indexar (APPEND incremental)
  [X-RAMA] ya vive en OTRA rama FAISS — decidir retrieval cruzado, NO duplicar
  [FALTA]  conseguir la fuente (browser/diputados/DOF)
  [NO-FAISS] doc-por-caso o tabular → no va al FAISS base

### A. MARCO CONSTITUCIONAL Y TRATADOS (jerarquía suprema; post-reforma DH 2011 = rango constitucional)
- [FALTA] Constitución (CPEUM): Art. 1º (derechos humanos) y Art. 123 — Apartado A (privado) y
  Apartado B (servidores públicos). Distinguir A vs B en metadata (gobiernan LFT vs LFTSE).
- [FALTA] 8 Convenios FUNDAMENTALES OIT ratificados por México: C87 y C98 (libertad sindical),
  C29 y C105 (trabajo forzoso), C100 y C111 (igualdad/no discriminación), C138 y C182 (trabajo
  infantil). Fuente: OIT NORMLEX + DOF de ratificación. Clasificar como TRATADO (rango constitucional).
- [FALTA, fase 2] Convenios técnicos OIT relevantes: C155/C187 (seguridad y salud), C131 (salario
  mínimo), C132 (vacaciones). Opcional.
- [RAW/X-RAMA] T-MEC Capítulo 23 (obligaciones laborales). OJO MEMORIA: el PDF del Cap.23 está en
  Downloads y es LABORAL del tratado, NO COMEX → va con rama LABORAL. Verificar si ya se indexó en
  COMEX por error; si no, APPEND a LABORAL con documento="T-MEC_Cap23_Laboral".
- [FALTA] Pacto Internacional de Derechos Económicos, Sociales y Culturales (PIDESC).

### B. LEGISLACIÓN FEDERAL PRIMARIA (núcleo operativo)
- [✓IDX] Ley Federal del Trabajo (LFT) — sector privado (3081 vec).
- [RAW]  Ley Federal de los Trabajadores al Servicio del Estado (LFTSE) — apartado B. → APPEND.
- [✓IDX] Ley del Seguro Social (LSS/IMSS) — riesgos, enfermedad, maternidad, pensiones privado (1102).
- [RAW]  Ley del ISSSTE (LISSSTE) — seguridad social servidores públicos. → APPEND.
- [✓IDX] Ley del INFONAVIT (LIFNVT) — vivienda (421).
- [FALTA] Ley Federal de Protección de Datos Personales en Posesión de los Particulares (expedientes
  de empleados). ¿rama LABORAL o transversal? decidir dueña.
- [FALTA] Ley Federal para Prevenir y Eliminar la Discriminación.

### C. FISCAL/ADMINISTRATIVA COMPLEMENTARIA (nómina, sanciones, obligaciones patronales)
- [X-RAMA] Código Fiscal de la Federación (CFF) + Ley del ISR (LISR): tratamiento fiscal de salarios,
  indemnizaciones, PTU. YA indexados en rama FISCAL-SAT. DECISIÓN: NO duplicar en LABORAL; evaluar
  retrieval cruzado FISCAL↔LABORAL para preguntas de nómina, o aceptar que esas caen en la rama FISCAL.
- [SKIP] LIETU — derogada 2014; sólo casos históricos. No indexar salvo pedido explícito.
- [FALTA] Reglamento Interior de la STPS.
- [RAW]  NOM-035-STPS-2018 (factores de riesgo psicosocial). → APPEND. PITFALL: las NOMs tienen
  preprocess especial `_preprocess_noms.py`/`_chunk_numeral_core` que es de VIALES (NOM_IDS
  012/014/015/068/087 SCT) — NO reutilizar ese path para NOMs laborales sin adaptarlo.
- [FALTA, fase 2] Resto de NOMs STPS de seguridad e higiene (serie NOM-0xx-STPS). Fuente: DOF/
  economía (sinec) vía browser (requests bloqueado, DOF TLS expirado → browser_navigate).

### D. JURISPRUDENCIA Y CRITERIOS (interpretación vinculante) — FASE 2, índice SEPARADO
- [FALTA] Jurisprudencia SCJN + Tesis aisladas de Tribunales Colegiados en materia LABORAL (despido
  injustificado, prima de antigüedad, outsourcing, salario integrado). Fuente: Semanario Judicial
  (SCJN sjf2, browser). Crear 07-index/LABORAL-JURISPRUDENCIA/ replicando patrón COMEX/FISCAL
  -JURISPRUDENCIA + agregar la rama a RAMAS_JURIS_FAISS en app_legal.py. La rama clave-aware R1g
  ya es universal (sin gate) → la absorbe automáticamente.
  PITFALL DURO: metadata DEBE marcar tipo="tesis" y clave≠ley, o contamina el guardrail de
  groundedness (una tesis que menciona "art. 47" avalaría una cita alucinada de Art.47).
- [FALTA, opcional] Criterios normativos IMSS/INFONAVIT (afiliación, cálculo de cuotas).

### E. FUENTES CONTRACTUALES Y ESPECIALES — NO van al FAISS base (doc-por-caso)
- [NO-FAISS] Contratos Colectivos de Trabajo (CCT), Contratos-Ley, Reglamentos Interiores de Trabajo,
  Convenios de conciliación: son per-empresa/sindicato/caso, NO norma general. Recomendación: corpus
  de referencia aparte o documento que el abogado sube por asunto; NO mezclar con la ley general
  (meterlos al FAISS base envenena recall con cláusulas de un solo sindicato). El agente debe SABER
  responder "depende del contrato" cuando aplique.

### F. DOCTRINA Y COSTUMBRE
- [FALTA, fase 3 opcional] Doctrina (libros/comentarios de expertos): interpretación de conceptos
  ambiguos. OJO derechos de autor → sólo material con licencia.
- [N/A] Costumbre laboral (ej. bono pagado 5 años = salario integrado / derecho adquirido): NO es un
  documento, es un principio; se cubre vía jurisprudencia (§D). Anotar en el prompt del generador.

═══════════════════════════════════════════════════════════════════════════════
## 4. PITFALLS TRANSVERSALES (la preocupación "lo mismo que con todos: la librería, qué va…")
═══════════════════════════════════════════════════════════════════════════════
1. LIBRERÍA/EMBEDDING: modelo paraphrase-multilingual-MiniLM-L12-v2 (cacheado local). FAISS =
   IndexFlatIP. Embeddings locales $0 (sin API). NO cambiar de modelo entre docs de una misma rama.
2. APPEND, NO REBUILD: añadir docs a rama viva = faiss IndexFlatIP.add + append metadata + backup
   previo (_bak_NN). El pipeline fase5/fase7 BORRA y reconstruye la rama entera (riesgo perder los
   3 docs LABORAL vivos). NUNCA correrlo sobre LABORAL para "agregar".
3. VERSIÓN DEL PDF: verificar SIEMPRE el header "Última Reforma DOF DD-MM-AAAA" del PDF antes de
   confiar en el filename. Reglamentos son decretos del Ejecutivo; la LEY ≠ su Reglamento.
4. FUENTE DEL TEXTO CONSOLIDADO: leyes federales = diputados.gob.mx/LeyesBiblio (texto consolidado,
   lag de días-semanas tras el decreto DOF). NOMs/tesis/OIT = browser (DOF TLS expirado → requests
   SSLError; usar browser_navigate o curl -k SÓLO como último recurso, no como fuente legal primaria).
5. STRUCTURED/TABULAR → JSON lookup determinista, NO FAISS (catálogos, tabuladores). Igual que COMEX
   carta-porte/hexágono servicios (router/*.py + JSON), NO FAISS.
6. JURISPRUDENCIA → índice -JURISPRUDENCIA SEPARADO, metadata tipo="tesis"/clave, nunca mezclada con
   ley (contamina groundedness).
7. TRATADOS = rango constitucional (post-2011): clasificarlos explícito en metadata; NO tratarlos como
   ley secundaria. T-MEC Cap.23 = LABORAL (no COMEX).
8. CROSS-RAMA: CFF/LISR ya en FISCAL-SAT; no duplicar. Decidir política de retrieval cruzado.
9. CHUNKER: fase 5 structure_aware arregla el campo metadata `articulo`. El confound FIX #28 (label
   `articulo` ralo/inestable: dice 63-A pero el cuerpo es Art.65) aplica a TODA rama → auditar por
   HUELLA DE TEXTO del chunk, nunca por el label. NOMs tienen preprocess propio (viales) que NO se
   reutiliza tal cual.
10. MEDIR $0 ANTES DE GASTAR: harness_slang_recall.py con gold anclado a texto. No gastar en batería
    hasta tener baseline de recall.
11. NO-REGRESIÓN POR ALCANCE (AGENTS.md #1): cambios gated escudo NO corren el harness vial (12
    casos). Verificación $0 obligatoria antes: grep que confirme que el path vial pasa por el código
    viejo (default del flag). La no-regresión se valida con el probe de la rama afectada.

═══════════════════════════════════════════════════════════════════════════════
## 5. EVIDENCIA VIGENTE (verbatim, de _9 — re-ejecutable $0)
═══════════════════════════════════════════════════════════════════════════════
COMANDO: cd /home/leoncio13_/code/paso-cero && ./venv/bin/python tests/probe_p1_replay_consulta5.py
SALIDA (esencial):
  IDs citados por la respuesta (extraer_ids_de_texto): ['80']
  arts_en_contexto (labels+[artN], SIN documento): ['137','145','153','209','26','28','32','48']
  interseccion respuesta∩contexto (expandida): []          ← el '80' NO está en contexto
  '80' es LABEL articulo de algun chunk recuperado: False
  '80' aparece como CITA-CRUZADA … chunk 11f8bd74 doc=Reglamento_LISR art=137
COMANDO: ./venv/bin/python router/legal_ids.py
SALIDA: AUTOTEST legal_ids: OK (norm + formas + anti-leak + R2 extractor + clave-aware)
Confirmación ruta clave-aware: claves_pool={'1a./J. 75/2025 (11a.)','VI.1o.A.46 A (10a.)'};
  claves citadas verbatim en respuesta: {'1a./J. 75/2025 (11a.)'} → grounded por R1g.

═══════════════════════════════════════════════════════════════════════════════
## 6. PUNTEROS / ARCHIVOS
═══════════════════════════════════════════════════════════════════════════════
- search.py L5192 validar_groundedness · L5521-5532 rama clave_aware_local (R1g, donde entra 4.A)
  · L5289+ heurística local · router/legal_ids.py = parser único (extraer_ids/formas/clave-aware).
- tests/probe_p1_replay_consulta5.py = evidencia P1 ($0, re-ejecutable). tests/harness_slang_recall.py
  + tests/banco_slang.json = recall $0 (P2 y LABORAL paso 1).
- 07-index/LABORAL/metadata.json = verdad del corpus laboral (campo `documento`). raw pdfs:
  LFTSE.pdf, LISSSTE.pdf, NOM-035-STPS-2018.pdf (verificar ruta exacta con search_files al arrancar).
- corpus/manifest.yaml = fuente única (DICT {_meta, documentos}; iterar data["documentos"]).
  scripts/corpus_dedup.py --manifest ANTES de bajar/indexar (evita el falso "GAP").
- app_legal.py: RAMAS_JURIS_FAISS (agregar LABORAL-JURISPRUDENCIA en fase 2).
- PLAYBOOK docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md: FIX #29 + "CORRECCIÓN _9" (P1) + sección RAMA LABORAL.

FIN _10. Sesión nueva: leer §0-§1, elegir 4.A (fix P1, pedir OK batería) / 4.B (P2 slang $0) / 4.C
(LABORAL: §3 dice QUÉ va, §2.4.C la secuencia, §4 los pitfalls). Nada gastó al escribir esto.
