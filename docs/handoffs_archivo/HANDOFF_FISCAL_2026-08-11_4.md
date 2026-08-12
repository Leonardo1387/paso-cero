# HANDOFF FISCAL — EJECUCIÓN DEL PLAN $0 DEL _3: #27 PROBADO + EL DIAG REVELA QUE EL RECALL YA ESTÁ

Fecha: 2026-08-11 (4ª continuación del día)
Track: RETRIEVAL escudo · rama FISCAL-SAT
Sucede a: HANDOFF_FISCAL_2026-08-11_3.md (ejecuta su plan §4-7; NO lo contradice)
Estado: TAREA 0 (§5 del _3) CERRADA EN VERDE. Diag de 11 consultas (§6) CORRIDO. Hallazgo
nuevo que RE-ENCUADRA la clasificación del _3. NINGÚN gasto pagado. NINGÚN fix de producción
aplicado todavía (decisión pendiente del usuario — ver §5).
Regla AGENTS.md #6: toda afirmación "verde/rojo" abajo lleva comando + salida verbatim embebidos.

═══════════════════════════════════════════════════════════════════════════════
## 0. TL;DR — 60 SEGUNDOS
═══════════════════════════════════════════════════════════════════════════════

- TAREA 0 del _3 (el probe $0 que faltaba, §5) YA EXISTE y da VERDE: con FIX #27 el pool
  escudo conserva 8 ley + 2 tesis; sin el gate colapsaría a 0. El agujero metodológico que
  dejó pasar el bug del demo QUEDA CERRADO a costo cero. Evidencia verbatim en §2.
- El diag $0 de las 11 consultas (§6 del _3) descubrió un CONFOUND que invalidaba la lectura
  ingenua: el campo metadata `articulo` está MAL en muchos chunks-ley. Ej. el texto literal
  "Artículo 5o.-A. Los actos jurídicos que carezcan de una razón de negocios..." está
  guardado con `articulo=46`. Clasificar por metadata daba 6/11 "AUSENTE" — FALSO.
- Reclasificando por TEXTO (firma regex del artículo-objetivo, no metadata), el resultado
  real es: 11/11 consultas tienen el material correcto DENTRO del top-8 RRF crudo. Evidencia
  verbatim en §3. => El recall con query cruda YA es suficiente en las 11. No hay corpus-ciego
  ni cobertura faltante en este set (RESICO incluido: su ley SÍ está en top-8 por texto).
- CONSECUENCIA: el cuello de botella real de los declines NO es el recall (RRF), es
  AGUAS ABAJO — el filtro #27 (ya resuelto en código) y/o la traducción Haiku en producción.
  El $0 no puede ver el efecto de la traducción de producción; para eso está el probe
  simulado (que ya prueba que #27 salva el pool) y, al final, UNA batería pagada.
- DECISIÓN PENDIENTE (§5): (a) aplicar Palanca 2 (traducción-off ley escudo, $0, reversible)
  y/o (b) autorizar la batería pagada Sonnet e2e sobre las 11. Ambas requieren OK del usuario
  por criterio (a cambia producción, b gasta). NO se hizo ninguna esta sesión.

═══════════════════════════════════════════════════════════════════════════════
## 1. QUÉ SE EJECUTÓ ESTA SESIÓN (todo $0)
═══════════════════════════════════════════════════════════════════════════════

1. Se CONSTRUYÓ el probe faltante `scripts/_probe_prod_simulada.py` (TAREA 0 del _3 §5):
   monkeypatchea search.reranker_haiku por una versión determinista que SIMULA los
   rerank_score de producción (0.0 a la LEY densa, 8.0 a las TESIS) SIN llamar a la API, y
   corre el pipeline escudo real (buscar_con_evaluacion). Verifica (i) que con #27 la ley
   sobrevive y (ii) contrafactual: que el filtro viejo la habría borrado.
2. Se EXTENDIÓ `scripts/_diag_ranking_fiscal.py` con las 11 consultas del _3 §6.
3. Se corrió el diag $0 y se detectó el confound de metadata `articulo`.
4. Se CONSTRUYERON dos diags nuevos $0 para aislar el confound:
   - `scripts/_diag_metadata_articulo_fiscal.py`: prueba que el texto-objetivo existe en el
     índice aunque su metadata `articulo` esté mal.
   - `scripts/_diag_recall_por_texto_fiscal.py`: reclasifica el recall por FIRMA DE TEXTO
     (regex sobre el texto del chunk), no por metadata. Éste es el veredicto confiable.

═══════════════════════════════════════════════════════════════════════════════
## 2. EVIDENCIA VERBATIM — TAREA 0 (probe prod-simulada) = VERDE
═══════════════════════════════════════════════════════════════════════════════

COMANDO ($0, key blanqueada):
  ANTHROPIC_API_KEY="" ./venv/bin/python scripts/_probe_prod_simulada.py

SALIDA VERBATIM (extracto — resumen final; corrida completa en la sesión):
```
[estatico] gate FIX #27 (`_es_escudo`) presente en buscar(): SI
[setup] search.reranker_haiku := reranker_simulado (sin API)
----------------------------------------------------------------------------------------------------
Q: Estoy redactando un amparo indirecto contra un embargo precautorio del SAT
   SALIDA DEL RERANKER SIMULADO (antes de filtros): 8 ley + 0 tesis = 8 chunks
   (i)  POOL FINAL con FIX #27 [gate escudo]  -> 8 ley + 2 tesis = 10 chunks a Sonnet
   (ii) CONTRAFACTUAL filtro VIEJO (sin gate)  -> 0 ley + 0 tesis = 0 chunks (lo que veia el demo roto)
   >>> VERDE: #27 preserva 8 ley; el filtro viejo la habria reducido a 0 (0 ley).
====================================================================================================
RESUMEN
  amparo embargo (V1)                        -> VERDE   | ley_final=8  viejo_total=0 (ley=0)
  recurso revocacion (V3 control: RESPONDE)  -> VERDE   | ley_final=8  viejo_total=0 (ley=0)
  esquemas reportables (N7)                  -> VERDE   | ley_final=8  viejo_total=0 (ley=0)
```
LECTURA: en las 3 queries densas probadas, con rerank_score=0.0 simulado a TODA la ley (peor
caso real), FIX #27 deja pasar 8 chunks-ley + 2 tesis al generador; el filtro pre-#27 los
habría reducido a 0. Prueba a costo cero que #27 evita el colapso del pool en escudo. Cierra
la lección dura del playbook (§5 del _3): ya existe el probe $0 que simula rerank_score.

═══════════════════════════════════════════════════════════════════════════════
## 3. EVIDENCIA VERBATIM — DIAG 11 CONSULTAS + RECLASIFICACIÓN POR TEXTO
═══════════════════════════════════════════════════════════════════════════════

### 3.1 Diag por METADATA (engañoso) — comando y resumen verbatim
COMANDO: ANTHROPIC_API_KEY="" ./venv/bin/python scripts/_diag_ranking_fiscal.py
RESUMEN VERBATIM (juzga por campo `articulo`, que está MAL en muchos chunks):
```
  V1 amparo embargo            -> rank 2 -> DENTRO del top-8
  V2 RESICO                    -> AUSENTE del pool RRF (top-60)
  V3 recurso revocacion        -> rank 5 -> DENTRO del top-8
  N1 amortizacion perdidas     -> rank 1 -> DENTRO del top-8
  N2 IVA preoperativo          -> AUSENTE del pool RRF (top-60)
  N3 responsabilidad solidaria -> rank 5 -> DENTRO del top-8
  N4 creditos incobrables      -> AUSENTE del pool RRF (top-60)
  N5 razon de negocios 5-A     -> AUSENTE del pool RRF (top-60)
  N6 asistencia tecnica ext.   -> AUSENTE del pool RRF (top-60)
  N7 esquemas reportables      -> rank 2 -> DENTRO del top-8
  N8 REPSE                     -> AUSENTE del pool RRF (top-60)
```

### 3.2 PRUEBA del confound de metadata
COMANDO: ANTHROPIC_API_KEY="" ./venv/bin/python scripts/_diag_metadata_articulo_fiscal.py
HALLAZGO VERBATIM (N5): el texto del 5o.-A está etiquetado como art 46:
```
=== N5: CFF texto 'Articulo 5o.-A' -> con que articulo-metadata? ===
  art_meta='46'       | Artículo 5o.-A.  Los actos jurídicos que carezcan de una razón de nego
  art_meta='46'       | Se considera que existe un beneficio económico razonablemente esperado
```
(RESICO SÍ tiene 57 chunks Ley_ISR con metadata 113-x correcta; el problema de V2 no era
cobertura sino que el top-8 lo ocupan reglas RMF que citan 113-E — que también es material
válido. Ver 3.3.)

### 3.3 VEREDICTO CONFIABLE — recall por TEXTO (no metadata)
COMANDO: ANTHROPIC_API_KEY="" ./venv/bin/python scripts/_diag_recall_por_texto_fiscal.py
SALIDA VERBATIM (primer hit por firma de texto del artículo-objetivo):
```
V2 RESICO             -> material presente: SI | primer hit rank 1 -> TOP-8 | total hits=22
N2 IVA preoperativo   -> material presente: SI | primer hit rank 1 -> TOP-8 | total hits=13
N4 incobrables        -> material presente: SI | primer hit rank 2 -> TOP-8 | total hits=4
N5 razon de negocios  -> material presente: SI | primer hit rank 1 -> TOP-8 | total hits=7
   [ 1] *TOP8* Codigo_Fiscal_Federaci art=46 | Artículo 5o.-A.  Los actos jurídicos que carezcan de un
N6 asistencia tecnica -> material presente: SI | primer hit rank 1 -> TOP-8 | total hits=17
N8 REPSE              -> material presente: SI | primer hit rank 2 -> TOP-8 | total hits=5
```
Sumado a las 5 que el diag por-metadata ya daba DENTRO (V1,V3,N1,N3,N7):
=> 11/11 consultas tienen material correcto EN el top-8 RRF con QUERY CRUDA. Recall suficiente.

NOTA N8 (matiz honesto): el objetivo hipotético Ley_IVA 1o.-A frac IV está DEROGADO en el
corpus ("[Art. 1o.-A | Frac. IV] — (Se deroga)"). El material sustantivo de REPSE/servicios
especializados aparece como Ley_IVA 32 (retención/comprobantes) en top-8 y Ley_ISR/CFF 15-D
(servicios especializados) en rank 23-24. La LFT NO está indexada (cobertura), pero el eje
fiscal SÍ está cubierto. La hipótesis de objetivo del _3 era imperfecta, no el recall.

═══════════════════════════════════════════════════════════════════════════════
## 4. RE-ENCUADRE DE LA CLASIFICACIÓN DEL _3
═══════════════════════════════════════════════════════════════════════════════

El _3 §4 anticipaba 3 clases: PALANCA (recuperable), CORPUS-CIEGO (RESICO), COBERTURA. Con
la evidencia $0 real:

- CORPUS-CIEGO: NO confirmado en este set. RESICO (V2), que el _2 creía ausente del top-200,
  aparece en el top-8 por texto (22 hits). La "ceguera" reportada en el _2 se midió por
  metadata `articulo`, el mismo confound. => No hay que re-enriquecer+re-embeber RESICO por
  ahora. (El fix candidato (a) del _3 §4 queda EN SUSPENSO, no descartado: revisar si el
  fraseo del USUARIO real difiere.)
- COBERTURA: solo N8 toca un doc ausente (LFT), y de forma parcial (el eje fiscal está
  cubierto). LFPCA no aparece en las 11 finales (era del set viejo). => No hay indexación
  urgente pendiente para este set.
- PALANCA / AGUAS ABAJO: es la clase dominante. El recall crudo mete el material al top-8 en
  11/11; lo que rompía el demo vive DESPUÉS del RRF: el filtro #27 (ya gateado) y/o la
  traducción Haiku de producción (que el $0 no ejercita).

CONCLUSIÓN CENTRAL: con #27 ya en código y probado ($0), y el recall crudo ya suficiente, la
hipótesis más fuerte es que el sistema HOY responde bien las 11 en producción — o que si aún
declina, la causa restante es la TRADUCCIÓN de producción desplazando el match. Esto SOLO se
confirma con la Palanca 2 + una batería pagada. Ver §5.

═══════════════════════════════════════════════════════════════════════════════
## 5. DECISIÓN PENDIENTE DEL USUARIO (nada aplicado aún)
═══════════════════════════════════════════════════════════════════════════════

Dos acciones, ninguna ejecutada (respetan AGENTS.md #3: pedir OK antes de gastar / de tocar
producción):

### OPCIÓN A — Palanca 2: traducción-off para LEY en escudo  ($0 aplicar, reversible)
  Qué: en el path escudo usar la query CRUDA para el retrieval de ley (no la traducida por
  Haiku), extendiendo el criterio del FIX #25 (ya vigente para tesis).
  Punto de edit: search.py L3657 `query_juridica_loop = _traducir_query_a_juridico_escudo(...)`
  -> pasar a query cruda (o gatear el traductor a devolver cruda en ley). Gateado por escudo.
  POR QUÉ NO SE APLICÓ YA: su efecto es INVISIBLE al $0 (el path $0 YA usa cruda), así que
  aplicarla a ciegas y "validar" a $0 no aporta señal nueva; su beneficio real solo se ve
  contra producción (Haiku activo). Aplicarla cambia el comportamiento de producción sin
  poder medirlo sin gasto. Requiere criterio del usuario: es consistencia con #25, pero el
  usuario debe confirmar que quiere tocar el path vivo antes de la validación pagada.
  Riesgo/mitigación: incluir V3 (recurso de revocación, hoy RESPONDE) como no-regresión.

### OPCIÓN B — Batería pagada Sonnet e2e sobre las 11  (GASTA — pedir OK explícito)
  Qué: correr las 11 consultas contra el generador real (key de producción) y verificar que
  Sonnet RESPONDE sustantivo citando ley (no declina). Estimado grosso modo: 11 queries ×
  (traducción + reranker + generación + groundedness) ≈ costo del orden de $0.10-0.30.
  Es el ÚNICO modo de saber si #27 + recall-crudo ya bastan en producción, y si la Palanca 2
  mueve la aguja. Sin esto, "verde en producción" sigue siendo hipótesis.

RECOMENDACIÓN DEL AGENTE: pedir OK para correr B PRIMERO tal como está el código HOY (#27
aplicado, traducción ON) como BASELINE pagado. Si el baseline ya responde 11/11 → no tocar
nada (Palanca 2 innecesaria). Si declina algunas → aplicar A ($0) y re-correr solo esas para
aislar el efecto de la traducción. Esto minimiza gasto y evita tocar producción sin necesidad.

═══════════════════════════════════════════════════════════════════════════════
## 6. ARCHIVOS TOCADOS / NUEVOS (esta sesión, todo $0)
═══════════════════════════════════════════════════════════════════════════════

NUEVOS:
  scripts/_probe_prod_simulada.py            (TAREA 0 del _3 §5 — cierra el agujero metodológico)
  scripts/_diag_metadata_articulo_fiscal.py  (prueba el confound de metadata `articulo`)
  scripts/_diag_recall_por_texto_fiscal.py   (recall por firma de texto — veredicto confiable)
MODIFICADOS:
  scripts/_diag_ranking_fiscal.py            (QUERIES := las 11 del _3 §6)
CÓDIGO DE PRODUCCIÓN: SIN CAMBIOS. faiss/índices INTOCADOS.

PUNTEROS (heredados del _3, vigentes):
  search.py L3655-3659  escudo: _traducir_query_a_juridico_escudo (caller ley) — punto de Palanca 2
  search.py L3992-3998  FIX #27: filtro rerank_score gateado a `not _es_escudo` (aplicado)
  search.py L2654-2677  reranker _set_determinista (membresía = RRF, Haiku solo reordena)
  search.py L1562-1603  _traducir_query_a_juridico_escudo (devuelve cruda si api_key="")
  docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md  (bitácora; entrada de esta sesión añadida)

═══════════════════════════════════════════════════════════════════════════════
## 7. HALLAZGO TRANSFERIBLE (para el playbook y otras ramas)
═══════════════════════════════════════════════════════════════════════════════

El campo metadata `articulo` NO es confiable como criterio de "objetivo encontrado" en los
diags de recall: varios chunks-ley traen el número de artículo equivocado (p.ej. el texto de
CFF 5o.-A guardado como art 46). TODO diag de recall por rama debe juzgar por FIRMA DE TEXTO
del artículo-objetivo, no por el campo `articulo`. De lo contrario se declara falso
"corpus-ciego/ausente" y se dispara re-enriquecimiento innecesario. Esto probablemente
explica parte del diagnóstico "RESICO FAISS-ciego" del handoff _2 (medido por metadata).

FIN. Plan $0 del _3 ejecutado. #27 probado en verde a costo cero. El recall crudo ya es
suficiente en las 11 (medido por texto). El bug de fondo era aguas abajo, no recall. Falta la
decisión del usuario sobre Palanca 2 ($0) y/o la batería pagada (§5). Ningún gasto, ningún
cambio de producción esta sesión.
