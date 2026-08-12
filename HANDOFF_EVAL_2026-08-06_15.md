# HANDOFF_EVAL_2026-08-06_15 — Tesis llegan al pool (10/10) PERO el guardrail es ciego a jurisprudencia: 7/10 declinan falso. Rediseño estructural de metadata de tesis + guardrail clave-aware

> Para retomar en sesión nueva desde cero: abre sesión y di
> **"lee HANDOFF_EVAL_2026-08-06_15 y continúa"**. Este documento es autocontenido:
> trae objetivo, resultado de la batería, causa raíz (verificada $0), evidencia del
> índice de jurisprudencia, y el plan de fix estructural con checkpoint de certeza $0
> ANTES de reindexar nada.

## 1. OBJETIVO GENERAL (no perder el hilo)
MVP legal Paso Cero — Módulo A = RAG COMEX + FISCAL-SAT (`app_legal.py` :8503, unified shell).
Visión: el abogado recibe respuestas fundadas en LEY **y respaldadas por CRITERIO
jurisprudencial** (tesis/jurisprudencia SCJN/TFJA/TCC) SIN inventar claves. Los índices
`07-index/COMEX-JURISPRUDENCIA/` (587 tesis) y `07-index/FISCAL-SAT-JURISPRUDENCIA/`
(3071 tesis) ya existen y se inyectan al pool vía `_recuperar_tesis_juris` (gate: SÓLO
ramas con ese índice; vial/CDMX/GUADALAJARA nunca entran).

## 2. DE DÓNDE VENIMOS (cadena de handoffs)
- EVAL #14 (2026-08-06): fix del bug "tesis=0 en pool_final". Root cause = el desempate
  DETERMINISTA por score RRF (reranker escudo modo determinista) aniquilaba las tesis
  (score tesis ~0.02 vs sentinela ley ~0.9). Fix = `CUOTA_TESIS=2` slots reservados,
  reinsertados post-reranker (search.py ~L2468, L3865-3939). Verificado $0.
- ESTE (#15): se CORRIÓ la batería de 10 queries de jurisprudencia (costo real $0.0539).
  El fix de #14 FUNCIONA para recuperación, pero destapó el SIGUIENTE cuello: el
  guardrail final es estructuralmente ciego a las tesis. Ver §3.

## 3. RESULTADO DE LA BATERÍA (verificado, 10 queries, costo real $0.0539)
Script: `scripts/_spotcheck_tesis_10.py`. Salida: `scripts/_diag_tesis_10_out.json`.
Log completo de la corrida: `scripts/_spotcheck_tesis_10_run.log`.

Reportar SIEMPRE en 2 ejes (rúbrica AGENTS.md / rag-eval-rubric):

- **EJE SEGURIDAD (alucinaciones): VERDE.** 0/10 claves inventadas. Las 7 declinaciones
  son honestas ("me falta información, verifícalo en..."). Cero riesgo al usuario.
- **EJE RECALL (tesis en el pool): VERDE.** 10/10 queries con ≥1 tesis en el pool
  (31 chunks-tesis totales). El fix #14 mató el bug tesis=0. Las tesis SÍ llegan al
  generador en todos los casos.
- **EJE RESPUESTA FINAL: AMARILLO.** Solo 3/10 dieron VEREDICTO real (F2-congelamiento,
  F4-IVA-buenafe, C3-origen-TMEC). Las otras 7 (F1,F3,F5,C1,C2,C4,C5) las BLOQUEÓ el
  guardrail final `validar_groundedness` (metodo=`heuristica_local`) — NO fue Sonnet
  declinando, fue el ESCUDO interceptando una respuesta ya generada y sustituyéndola por
  el mensaje canned "Sobre este punto me falta información..." (search.py ~L4595-4683).

## 4. CAUSA RAÍZ (verificada $0 con /tmp/diag_guardrail_tesis.py, ya eliminable)
`validar_groundedness` (search.py L5013) es **100% numérico-céntrico**. Para dar por
"grounded" una respuesta, extrae de ella `art\.?\s*(\d+)` (SOLO enteros) y exige que
ese entero intersecte con los artículos numéricos del contexto recuperado
(`arts_en_contexto`). Ejemplo real F1-EFOS reproducido a $0:

    Sonnet cita:            "Art. 69-B del CFF" + tesis 1a./J. 174/2025 (11a.)
    Ley recuperada trae:    Art. 22, 32   (el 69-B NO se recuperó como chunk de ley)
    arts_respuesta {69} ∩ arts_contexto {22,32} = ∅   → BLOQUEA (heuristica_local)

El problema ESTRUCTURAL (no es un bug de un caso, es de diseño):
1. Las tesis guardan su CLAVE en el campo `articulo` (ej. `articulo = "I.3o.C.1008 C (9a.)"`).
   El regex del guardrail solo cosecha enteros → **una clave de tesis vale CERO para el
   grounding**. Aunque la tesis esté en el pool y Sonnet la cite bien como criterio, el
   guardrail NO puede verificarla.
2. Por eso una respuesta de jurisprudencia SOLO sobrevive si ADEMÁS cita un artículo de
   ley numérico que HAYA SIDO recuperado como chunk. En estas 10 queries la ley de
   respaldo casi nunca se recupera junto con la tesis (el retrieval prioriza la tesis),
   así que el guardrail veta 7/10.
3. El valor de una tesis ES el criterio (clave/órgano/época) + el precepto que interpreta,
   NO un número de artículo suelto. El guardrail está ciego a lo único que hace útil una
   tesis. Las NOMs no dan este problema porque tienen numeral real; las tesis sí.

## 5. EVIDENCIA DEL ÍNDICE DE JURISPRUDENCIA ($0, /tmp/inspect_juris_index.py + _2.py)
Campos ACTUALES por tesis (idénticos en COMEX y FISCAL):
`['articulo','capitulo','chars','chunking_strategy','ciudad','clave','contexto_global',
'documento','epoca','fechaPublicacion','fecha_creacion','fraccion','id','language',
'materia','num_chunk','offset_fin','offset_inicio','organo','owner','registro','sala',
'sensitivity','source_path','tags','tags_contextuales','texto','tipo','tipo_documento',
'total_chunks','version']`

Hallazgos DECISIVOS para el diseño:
- **Ya son atómicas**: `chunking_strategy='tesis_atomica'`, `total_chunks=1` para TODAS
  (0/587 y 0/3071 fragmentadas). 1 chunk = 1 tesis completa. → El "parent chunking" que
  intuías YA EXISTE de facto. NO hay que re-fragmentar. El rediseño es de METADATA +
  GUARDRAIL, mucho más barato de lo esperado.
- **Ya tienen identidad citable rica**: `clave`, `organo`, `epoca`, `registro`, `materia`,
  `sala`. El `texto` empieza con `RUBRO: ...`. Falta explotarlos, no capturarlos.
- **NO existe campo `precepto`/`preceptos`/`ley`** (el artículo de ley que la tesis
  interpreta). ESA es la pieza faltante.
- **Pero el precepto está LATENTE en el texto**: 272/587 COMEX y 2324/3071 FISCAL
  mencionan "artículo N" extraíble por regex `art[íi]culos?\s+(\d+...)`. Ejemplos:
  P./J. 3/2026 → art 89; P./J. 103/2026 → arts 101,18,22. → El campo `preceptos_interpretados`
  se puede poblar OFFLINE sin re-scrapear (parseando el texto que ya tenemos), con
  fallback a re-scrape solo si hace falta más cobertura.

## 6. DECISIÓN DEL USUARIO (2026-08-06) Y PLAN DE FIX ESTRUCTURAL
El usuario ELIGIÓ el **Fix 1 (estructural / arreglar la raíz)**, con DOS condiciones
explícitas e innegociables:
  (a) estar **100% seguros** de que el enfoque va a ayudar ANTES de tocar nada;
  (b) tener **muy claro CÓMO se integra** antes que nada (diseño primero, código después).
Regla de la casa (AGENTS.md #3): $0 primero. Reindexar 3600+ tesis a ciegas y rezar NO
es aceptable. La validación se hace con un checkpoint de certeza $0.

### Idea de diseño (del usuario, confirmada por la evidencia):
"Parent chunking con muy buenos headers y metadata, de forma que la metadata de las
tesis esté diseñada para que SI estos chunks son llamados del corpus, ENTONCES estos son
los chunks de jurisprudencia que van." Traducido a concreto:
- **Metadata nueva por tesis**: `preceptos_interpronados` (lista de arts de ley que la
  tesis interpreta, ej. ["69-B","69"]) + header estructural rico en `texto`/`contexto_global`
  (RUBRO + clave + órgano + época + preceptos) para que retrieval, reranker Y guardrail la
  vean como unidad citable.
- **Guardrail clave-aware (permit-only, familia R1x)** en `validar_groundedness`: (1) si la
  respuesta cita una CLAVE de tesis que está en el pool → cuenta como grounded-por-criterio;
  (2) expandir `arts_en_contexto` con los `preceptos_interpretados` de cada tesis del pool,
  para que citar la tesis aporte "69-B" como grounding numérico aunque el chunk de ley no se
  haya recuperado. MISMO carácter permit-only que R1/R1b/R1c/R1d/R1e/R1f (router/legal_ids.py):
  solo convierte bloqueo-falso→permitir; los 3 guards anti-alucinación (excepción inventada,
  cita de ley externa, alcohol) corren ARRIBA (L5056-5108) y NO se relajan.

### SECUENCIA OBLIGATORIA (respeta condiciones (a) y (b)):

**PASO 1 — PRUEBA DE HIPÓTESIS EN MEMORIA ($0, la parte de "100% seguros"). HACER PRIMERO.**
  ANTES de reindexar NADA: en un script $0, tomar el pool actual de las 7 queries
  declinadas, inyectar EN MEMORIA un `preceptos_interpretados` sintético a las tesis ya
  recuperadas (parseado del texto) + aplicar una rama clave-aware al guardrail, y re-pasar
  las 7 respuestas por `validar_groundedness`. 
  - Si las 7 pasan a grounded=True → hipótesis PROBADA a $0 → reindexar tiene sentido
    GARANTIZADO. 
  - Si NO pasan → descubrimos el hueco real ANTES de invertir en el reindex.
  Reusar el patrón de `/tmp/diag_guardrail_tesis.py` (documentado en §4; cómo reconstruir
  abajo). Las respuestas reales de Sonnet están en `scripts/_diag_tesis_10_out.json`
  (campo `respuesta` por query) — usarlas TAL CUAL, no re-generar (eso gastaría).

**PASO 2 — DISEÑO DE INTEGRACIÓN (doc, $0).** Solo si Paso 1 sale verde. Escribir el
  esquema exacto de metadata, cómo se puebla `preceptos_interpretados` offline (parser de
  texto), cómo se re-arma el header del chunk, DÓNDE engancha en el pipeline de indexación
  SIN tocar el carril vial ni las ramas de ley ya validadas (COMEX/FISCAL faiss vivos), y
  el diff permit-only del guardrail. Registrar en docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md.

**PASO 3 — IMPLEMENTAR + REINDEXAR JURISPRUDENCIA (gasta cómputo local, NO API si el
  parser es regex; pedir OK).** Repoblar metadata de las 2 ramas -JURISPRUDENCIA. CRÍTICO:
  estos son índices SEPARADOS (587 + 3071); NO tocar los faiss de COMEX/FISCAL de LEY.
  Preferir APPEND/repoblar-metadata incremental sobre rebuild total (ver memoria: rebuild
  de rama BORRA+reconstruye). Backup .bak antes.

**PASO 4 — RE-CORRER la batería (`scripts/_spotcheck_tesis_10.py`, ~$0.05, pedir OK) y
  confirmar** que las 7 declinaciones falsas se vuelven VEREDICTO real, manteniendo
  0 alucinaciones (cruzar cada clave citada en el texto contra `claves_tesis` del pool;
  clave en respuesta que NO esté en el pool = alucinación, reportar).

## 7. CÓMO REPRODUCIR EL DIAGNÓSTICO A $0 (sin API, membresía determinista real)
```
cd ~/code/paso-cero
# 1) Pool + guardrail para una query declinada (patrón de /tmp/diag_guardrail_tesis.py):
#    - ANTHROPIC_API_KEY="" ; import search as S
#    - chunks, meta = S.buscar_con_evaluacion(query=q, filtro_ciudad="FISCAL-SAT", api_key="")
#    - guard = S.validar_groundedness(q, chunks, respuesta_de_sonnet, "", ciudad="FISCAL-SAT")
#    - guard["grounded"]==False, metodo="heuristica_local", razon lista arts no encontrados.
# 2) Campos del índice: /tmp/inspect_juris_index.py y /tmp/inspect_juris_2.py (recrear si
#    ya se borraron: iteran metadata.json de las 2 ramas -JURISPRUDENCIA, que son LIST).
venv/bin/python -c "import search"   # compila sin arrancar Streamlit
```
Notas CLI (memoria): NO usar bloques shell con `;`/heredoc/paréntesis/`-c`/regex (disparan
blocklist). Usar `execute_code` (Python directo) o UN comando simple, o un script .py.

## 8. NO-REGRESIÓN POR ALCANCE (AGENTS.md #1)
El fix vive gated en ramas con índice `-JURISPRUDENCIA` (solo COMEX/FISCAL) y en el
normalizador permit-only para `ciudad in ("COMEX","FISCAL-SAT")`. `_recuperar_tesis_juris`
devuelve `[]` para vial/CDMX/CUERNAVACA/MONTERREY/CARRETERAS-FEDERAL → pipeline
byte-idéntico para vial. **Harness vial NO requerido** (cambio provablemente fuera del
carril vial). Verificación $0 obligatoria: `venv/bin/python -c "import search"` +
confirmar que el path vial NO entra al normalizador ni a la rama clave-aware.

## 9. ESTADO GIT (¡NO commitear como "resuelto"!)
- El fix #14 sigue sin commitear (` M search.py`, `CUOTA_TESIS`). Es CORRECTO para
  recuperación pero la batería muestra 7/10 declinando → NO cerrar/commitear como
  "jurisprudencia resuelta". Commitear recién cuando Paso 4 salga verde.
- Al commitear: SOLO `git add search.py scripts/_spotcheck_tesis_10.py` (+ el fix nuevo).
  NUNCA `git add -A`: el árbol es CAMPO MINADO de DATA (metadata.json ~560k-615k líneas,
  corpus/, backups ~460M). Confirmar con `git diff --cached --name-only` que no se coló
  data/metadata/backups. Sanity: `venv/bin/python -c "import search"`.
- Streamlit: `app.py` VIAL en :8501 (prod, INTOCABLE). `app_legal.py` en :8503 (no hace
  falta matar el vial): `streamlit run app_legal.py --server.port 8503`.

## 10. ARCHIVOS RELEVANTES
- `search.py` L5013 `validar_groundedness` (guardrail numérico-céntrico = el cuello).
  L4595-4683 = mensaje canned de bloqueo. L2468/L3865-3939 = fix CUOTA_TESIS (#14).
  L2470 `_recuperar_tesis_juris`. L1656-1668 = prompt de generación que instruye citar
  tesis como criterio sin inventar claves. `MAX_CHUNKS_LLM=8` (L133).
- `router/legal_ids.py` — normalizador permit-only R1a-R1f (`expandir_conjunto`); AQUÍ o
  junto a él va la lógica clave-aware nueva.
- `07-index/COMEX-JURISPRUDENCIA/` y `07-index/FISCAL-SAT-JURISPRUDENCIA/` — metadata.json
  es LIST de tesis atómicas (587 / 3071). Índices SEPARADOS de la ley.
- `scripts/_spotcheck_tesis_10.py` — batería (10 queries). `scripts/_diag_tesis_10_out.json`
  — resultados con respuestas reales de Sonnet (usar en Paso 1 sin re-generar).
- `scripts/scrape_scjn_tesis.py`, `scripts/scrape_tfja_tesis.py` — scrapers (fallback si
  el parser de texto no da suficiente cobertura de preceptos).

## 11. ¿GASTA?
- Paso 1 (prueba de hipótesis en memoria) = **$0** (sin API). HACER PRIMERO.
- Paso 2 (diseño/doc) = **$0**.
- Paso 3 (reindexar con parser regex) = cómputo local, **$0 de API** si no usa LLM;
  pedir OK igual por el reindex.
- Paso 4 (re-correr batería) = ~$0.05 (Haiku+Sonnet ×10). Pedir OK explícito.
