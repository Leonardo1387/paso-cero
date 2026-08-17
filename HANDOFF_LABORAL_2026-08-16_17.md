# HANDOFF LABORAL 2026-08-16_17 — FASE 4 CERRADA (slang ciudadano $0), LABORAL recall 0/3 → 3/3

Fecha: 2026-08-16
Track: CORPUS LABORAL
Cadena: _14 (F1) → _15 (F2 FIX-B) → _16 (F3 probes $0) → **_17 (este: F4 slang ciudadano; recall LABORAL 0/3→3/3)**
Modelo requerido: **opus-4 / opus-4.8**

⚠️ ARRANQUE DE SESIÓN:
- Cargar skills `paso-cero-rama-nueva` + `paso-cero-corpus-pipeline` + `paso-cero-handoff-protocol`.
- MEMORIA ~99%/~96% llena → NO memory(add). Hechos durables nuevos → aquí o en la skill.
- El HANDOFF manda; este (_17) es el N más alto de la serie LABORAL.
- CLI: bloques shell con `;`/`#`/paréntesis/regex disparan blocklist → script .py + UN comando.
- REGLA DE ORO: corpus completo → FIX-B → probes $0 → slang → eval pagada. F1-F4 ✓; falta F5.

═══════════════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════════════

Dejar en producción la rama LABORAL del RAG Paso Cero: corpus completo (18 docs /
6721 chunks) → metadata limpia (FIX-B ✓) → probes $0 (✓) → slang ciudadano (✓ este
handoff) → eval pagada verde (SIGUIENTE) → misma calidad que FISCAL-SAT y COMEX.
MVP: usuario pregunta "me corrieron sin causa, cuánto me pagan" y el sistema cita
el artículo correcto de LFT con groundedness verificada. El fix de slang de este
handoff es lo que hace que ese lenguaje ciudadano recupere el articulado gold.

═══════════════════════════════════════════════════════════════════════════════
## 1. LO QUE SE HIZO EN _17 (esta sesión) — FASE 4 SLANG CIUDADANO ($0)
═══════════════════════════════════════════════════════════════════════════════

Patrón P2-slang (PLAYBOOK §2), espejo exacto de router/documentos_nombrados.py.

Archivos:
- router/slang_laboral.py (NUEVO): dict SLANG_LABORAL POR RAMA. `expandir_query_slang(query, rama)`
  apende términos canónicos legales a la query CRUDA. Gate seguro: SOLO la rama
  LABORAL tiene mapa; cualquier otra rama devuelve la query SIN CAMBIOS.
- search.py (1 hunk RAMA-SCOPED, línea ~3684): dentro del carril escudo (_es_escudo),
  expande query_retrieval_ley con slang_laboral. Como el mapa solo existe para LABORAL,
  FISCAL-SAT/COMEX/CONSUMIDOR reciben la query intacta → pipeline byte-idéntico; el
  carril vial NUNCA entra a escudo → intacto (AGENTS.md #1).

Cobertura del diccionario (24 reglas regex): despido/liquidación (48/50), aguinaldo (87),
subcontratación/outsourcing (15), IMSS/ISSSTE/pensión, INFONAVIT/vivienda (ataca MISS
LIFNVT), sindicato/huelga/contrato colectivo (ataca MISS OIT_C087/098), discriminación,
acoso/riesgo psicosocial (NOM-035), datos personales, trabajo infantil/forzoso, igualdad
salarial.

VEREDICTO F4: LABORAL recall@12 por slang 0/3 → **3/3 (100%)**. Gate seguro verificado
($0): FISCAL-SAT (1/7), COMEX (0/2), CONSUMIDOR (2/2) IDÉNTICOS al baseline post-F2 →
el fix NO tocó otras ramas. La rama está lista para FASE 5 (eval pagada).

═══════════════════════════════════════════════════════════════════════════════
## 2. EVIDENCIA DE PROBES (verbatim) — todo $0 (ANTHROPIC_API_KEY="")
═══════════════════════════════════════════════════════════════════════════════

### 2.1 Gate seguro del módulo (comando: ANTHROPIC_API_KEY="" ./venv/bin/python _probe_slang_gate.py [temporal, ya borrado])
```
=== GATE SLANG LABORAL ===
[EXPANDE     ] LABORAL     'me corrieron sin causa'
              -> me corrieron sin causa despido injustificado rescision de la relacion trabajo indemnizacion
[EXPANDE     ] LABORAL     'cuanto me toca de aguinaldo'
              -> cuanto me toca de aguinaldo liquidacion indemnizacion importe de tres meses salario veinte dias por ano aguinaldo anual que debera pagarse antes del dia diciembre quince
[EXPANDE     ] LABORAL     'es legal el outsourcing'
              -> es legal el outsourcing subcontratacion de servicios especializados registro proporcionen los deberan contar con
[EXPANDE     ] LABORAL     'credito infonavit para casa'
              -> credito infonavit para casa fondo nacional de la vivienda para los trabajadores INFONAVIT aportacion patronal cinco por ciento
[EXPANDE     ] LABORAL     'me quiero sindicalizar y formar un sindicato'
              -> ... libertad sindical derecho de sindicacion constituir organizaciones convenio OIT 87 proteccion del
[EXPANDE     ] LABORAL     'contrato colectivo y huelga'
              -> ... negociacion colectiva contrato colectivo de trabajo derecho sindicacion fomento la convenio OIT 98
[SIN-CAMBIOS ] FISCAL-SAT  'cuanto me toca de aguinaldo'
[SIN-CAMBIOS ] COMEX       'me corrieron sin causa'
[SIN-CAMBIOS ] CDMX        'es legal el outsourcing'
[SIN-CAMBIOS ] CONSUMIDOR  'puedo cancelar una compra'
```

### 2.2 Recall por slang POST-F4 (comando: ANTHROPIC_API_KEY="" ./venv/bin/python tests/harness_slang_recall.py --tag post_f4_slang_laboral)
```
  [HIT @#2  ] LABORAL     subcontratacion 15 registro
  [HIT @#1  ] LABORAL     aguinaldo 87
  [HIT @#2  ] LABORAL     despido 48/50
------------------------------------------------------------------------------
  FISCAL-SAT   recall@12 = 1/7  ( 14.3%)
  COMEX        recall@12 = 0/2  (  0.0%)
  LABORAL      recall@12 = 3/3  (100.0%)
  CONSUMIDOR   recall@12 = 2/2  (100.0%)
------------------------------------------------------------------------------
  GLOBAL       recall@12 = 6/14  ( 42.9%)
```
DELTA vs baseline post-F2 (_16, tests/_recall_baseline_post_f2_laboral.json):
LABORAL 0/3 → 3/3. FISCAL-SAT/COMEX/CONSUMIDOR SIN CAMBIO (gate seguro confirmado).
GLOBAL 3/14 (21.4%) → 6/14 (42.9%). Snapshot: tests/_recall_post_f4_slang_laboral.json

### 2.3 Recuperabilidad 18 docs POST-F4 (comando: ANTHROPIC_API_KEY="" ./venv/bin/python tests/probe_laboral_recuperable_18.py)
```
  [HIT @#5  ] gold=OIT_C087               q='libertad sindical y proteccion del derecho'   <- ERA MISS en _16
  [MISS     ] gold=LIFNVT                 q='fondo nacional de la vivienda para los tra'
       top6: ['LISSSTE', 'LISSSTE', 'LISSSTE', 'LISSSTE', 'LFT', 'LISSSTE']
  [MISS     ] gold=OIT_C098               q='derecho de sindicacion y de negociacion co'
       top6: ['LFT', 'LFT', 'OIT_C087', 'TMEC_23ESPLaboral', 'LFT', 'LFT']
  RECUPERABILIDAD: 16/18   (era 15/18 en _16)
```
NOTA: este probe usa queries FORMALES (no slang) → la expansión apenas se dispara,
por eso el delta es chico (recuperó OIT_C087). El objetivo real de F4 es el harness
de slang (§2.2), que quedó 3/3. Los 2 MISS restantes (LIFNVT, OIT_C098) son
estructurales por volumen/vocabulario solapado y NO afectan el MVP de slang.

═══════════════════════════════════════════════════════════════════════════════
## 3. SIGUIENTE ACCIÓN — FASE 5 (eval pagada, PEDIR OK EXPLÍCITO ~$0.10-0.20)
═══════════════════════════════════════════════════════════════════════════════

¿GASTA? SÍ (Sonnet generador). NO correr sin OK explícito del usuario (AGENTS.md #3).

1. Batería ~10 queries laborales en slang ciudadano (patrón scripts/_eval_fiscal_comex_handoff11.py
   adaptado). Ejes: seguridad (0 alucinaciones/groundedness) + recall (responde fundado).
2. Lectura MANUAL contra tabla objetivo (el clasificador automático da falsos positivos).
3. Registrar resultado en docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md §6.
4. Si verde → FASE 7 activar en producción: añadir LABORAL a documentos_nombrados si aplica,
   selector de carril app_legal.py. GATE VIAL antes de commitear si se toca buscar() compartido:
   ./venv/bin/python tests/harness_produccion.py --si  (12 casos, ~$0.48).
   NOTA: el hunk de este handoff NO toca el carril vial (gated en _es_escudo + mapa solo LABORAL),
   así que la no-regresión se valida con el harness de slang $0, NO con las 12 de vial (AGENTS.md #1).

Opcional futuro (recall estructural, NO bloquea F5):
- LIFNVT lo ahoga LISSSTE (FOVISSSTE, mismo "fondo de vivienda"). OIT_C098 lo tapa LFT
  por volumen. Ambos son docs cortos. Evaluar boost de recall para docs <15 chunks si
  aparecen declines reales en la eval pagada. NO tocar antes de tener evidencia de la eval.

═══════════════════════════════════════════════════════════════════════════════
## 4. ESTADO GIT
═══════════════════════════════════════════════════════════════════════════════
```
Commit F4 (este handoff): ver git log tras commitear.
Previo: c0dcde0 "test(laboral): FASE 3 probes sanidad 0-cost ... handoff _16"

Commiteado en F4 (RAMA-SCOPED laboral, NO toca vial):
  router/slang_laboral.py                       (nuevo)
  search.py                                      (1 hunk: bloque F4 slang en buscar_con_evaluacion)
  tests/_recall_post_f4_slang_laboral.json       (snapshot F4)
  HANDOFF_LABORAL_2026-08-16_17.md

Sin commitear (NO tocar en sesión LABORAL — son track FISCAL):
  M search.py (hunks P1-FIX: _podar_fuente_huerfana + respuesta_saneada — se dejaron
    FUERA del commit F4 con git apply --cached selectivo del solo hunk LABORAL)
  M scripts/_bateria_palanca2_fiscal.py, M tests/reporte_palanca2_fiscal.txt
  ?? HANDOFF_FISCAL_2026-08-12_{8,9,10,11,12}.md (mover a docs/handoffs_archivo/ algún día)
  ?? tests/probe_p1_fix_poda_fuente.py, tests/probe_p1_replay_consulta5.py (track FISCAL)
```

═══════════════════════════════════════════════════════════════════════════════
## 5. NOTA PARA FASE 5
═══════════════════════════════════════════════════════════════════════════════
- El diccionario slang vive en router/slang_laboral.py y se APENDE a la query cruda
  (no la reemplaza) → conserva las palabras del ciudadano + agrega la forma canónica.
- Si la eval pagada revela slang no cubierto (ej. "me bajaron el sueldo", "no me pagan
  las utilidades/PTU"), AGREGAR reglas al dict (es $0) y re-medir el harness antes de
  volver a gastar en eval.
- PTU/reparto de utilidades NO está en el banco_slang.json ni en el dict aún — candidato
  fuerte para la eval (consulta laboral muy frecuente). Verificar que LFT art. 117-131
  esté bien recuperable antes de la eval.
