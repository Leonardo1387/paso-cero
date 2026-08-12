# HANDOFF FISCAL 2026-08-12_5 — PALANCA 2 APLICADA + BATERÍA PAGADA e2e: EL RESULTADO REFUTA LA HIPÓTESIS DEL _4

Fecha: 2026-08-12
Track: RETRIEVAL escudo · rama FISCAL-SAT
Sucede a: HANDOFF_FISCAL_2026-08-11_4.md (ejecuta su §5 OPCIÓN A + OPCIÓN B, autorizadas por el usuario A+B)
Modelo: Sonnet basta (diagnóstico + código). NO requiere Opus.
Regla AGENTS.md #6: toda afirmación verde/rojo abajo lleva comando + salida verbatim. Reporte
completo verbatim en `tests/reporte_palanca2_fiscal.txt` (11 respuestas íntegras).

═══════════════════════════════════════════════════════════════════════════════
## 0. TL;DR — 60 SEGUNDOS (LEER ANTES DE TOCAR NADA)
═══════════════════════════════════════════════════════════════════════════════

- Se aplicó PALANCA 2 (OPCIÓN A del _4): en el path escudo, el retrieval de LEY usa la query
  CRUDA (no la traducida por Haiku). Gateada, reversible (flag `PALANCA2_LEY_CRUDA_ESCUDO`).
- Se corrió la BATERÍA PAGADA e2e (OPCIÓN B del _4): 11 consultas FISCAL-SAT por el path de
  producción escudo EXACTO (buscar_con_evaluacion + generar_respuesta Sonnet, key producción).
  Costo real total: **$0.1662 USD**.
- RESULTADO HONESTO (lectura manual del verbatim, NO el conteo automático): **0/11 responden
  con fundamento de ley correcto.** Las 11 DECLINAN, todas con la misma causa raíz:
  el articulado-ley objetivo NO llega en el top que ve Sonnet. 10/11 respuestas dicen
  literalmente *"los fragmentos indexados NO contienen el artículo X"*.
- ⚠️ OJO: el script contó "1 VERDE (N5)" — es un FALSO POSITIVO del clasificador (el regex vio
  "artículo 5-A" en el texto, pero N5 en realidad DICE "los fragmentos no contienen el 5-A").
  NO confíes en el conteo VERDE/AMARILLO del script; vale la lectura manual (§3). Veredicto real: 0/11.
- ESTO REFUTA la hipótesis central del _4 ("el recall crudo ya es suficiente 11/11; el bug es
  solo la traducción Haiku aguas abajo"). Con Palanca 2 la traducción de ley YA está neutralizada
  y AUN ASÍ el articulado correcto no llega a Sonnet. => El cuello de botella NO es la traducción.
  Está MÁS abajo: entre el pool RRF crudo (que el _4 midió verde con `_skip_reranker=True`) y el
  pool final de 12 que ve Sonnet (reranker Haiku escudo + expansión + inyección cruzados).
- SEÑAL FUERTE nueva: `Ley_Antilavado` contamina el top-6 de CASI TODAS las 11 queries (RESICO,
  fusiones, IVA preoperativo, REPSE, etc.). Un doc que casi nunca es el objetivo está ganando
  ranking sistemáticamente. Sospechoso #1 a diagnosticar.
- NADA se revirtió. Palanca 2 sigue ACTIVA en código (flag=True). El siguiente agente decide si
  la deja, la apaga, o corre el baseline comparativo (§5). Ningún índice tocado.

═══════════════════════════════════════════════════════════════════════════════
## 1. QUÉ SE EJECUTÓ ESTA SESIÓN
═══════════════════════════════════════════════════════════════════════════════

### 1.1 PALANCA 2 aplicada (OPCIÓN A del _4 §5) — $0, reversible, GATEADA
Tres ediciones en `search.py`, todas gateadas por `_es_escudo` (NO tocan vial/CDMX):

1. Nueva constante (junto a CORPUS_ESCUDO_LEGAL, ~L1527):
   `PALANCA2_LEY_CRUDA_ESCUDO = True`  ← poner False revierte al comportamiento previo.

2. En `buscar_con_evaluacion()` (~L3661), tras calcular `query_juridica_loop`:
   ```python
   if _es_escudo and PALANCA2_LEY_CRUDA_ESCUDO:
       query_retrieval_ley = query            # CRUDA para el retrieval de ley
   else:
       query_retrieval_ley = query_juridica_loop
   ```
   El reranker sigue usando `query_juridica_loop` (traducida). Solo el RETRIEVAL de ley cambia.

3. En el submit del retrieval principal (~L3750): se pasa `query_retrieval_ley` (antes
   `query_juridica_loop`) como `_query_juridica_precalculada` a `buscar()`.

Verificación estática: `venv/bin/python -c "import ast; ast.parse(open('search.py').read())"` → AST OK.
El carril vial/CDMX conserva `query_juridica_loop` (flag no aplica) — no-regresión estructural $0.

### 1.2 Batería pagada e2e (OPCIÓN B del _4 §5) — $0.1662
Script nuevo: `scripts/_bateria_palanca2_fiscal.py`. Replica VERBATIM el path producción escudo de
`app_legal.consultar_rag`: `buscar_con_evaluacion(top_k=12, api_key=PROD)` → si no hay
`respuesta_directa`, `generar_respuesta(modelo="claude-sonnet-4-6")`. Las 11 queries = las del
_4 §6 (mismas de `scripts/_diag_ranking_fiscal.py`). Clasificador automático (heurística, NO fiable).

═══════════════════════════════════════════════════════════════════════════════
## 2. EVIDENCIA VERBATIM — COMANDO + RESUMEN
═══════════════════════════════════════════════════════════════════════════════

COMANDO (key de producción cargada de .env, GASTA):
  cd ~/code/paso-cero && venv/bin/python scripts/_bateria_palanca2_fiscal.py

SALIDA VERBATIM (resumen final tal cual lo imprimió):
```
BATERIA PALANCA 2 — FISCAL-SAT e2e (Sonnet, key produccion). PALANCA2_LEY_CRUDA_ESCUDO=True
  V1   -> AMARILLO(sin-cita-ley) $0.0198
  V2   -> AMARILLO(sin-cita-ley) $0.0199
  V3   -> AMARILLO(sin-cita-ley) $0.0209
  N1   -> AMARILLO(sin-cita-ley) $0.0000
  N2   -> AMARILLO(sin-cita-ley) $0.0211
  N3   -> AMARILLO(sin-cita-ley) $0.0212
  N4   -> AMARILLO(sin-cita-ley) $0.0000
  N5   -> VERDE                  $0.0202     <-- FALSO POSITIVO (ver §0 y §3)
  N6   -> AMARILLO(sin-cita-ley) $0.0202
  N7   -> AMARILLO(sin-cita-ley) $0.0000
  N8   -> AMARILLO(sin-cita-ley) $0.0230
  VERDES: 1/11  |  COSTO TOTAL: $0.1662
```
Respuestas ÍNTEGRAS (verbatim, 11) + top-chunks por query → `tests/reporte_palanca2_fiscal.txt`.
stdout crudo con tiempos → `tests/_bateria_palanca2_stdout.txt`.

═══════════════════════════════════════════════════════════════════════════════
## 3. LECTURA MANUAL — EL VEREDICTO REAL ES 0/11 (no 1/11)
═══════════════════════════════════════════════════════════════════════════════

Cada respuesta trae, entre corchetes, los TOP CHUNKS (documento:articulo) que llegaron a Sonnet.
La causa raíz es idéntica en las 11: **el articulado-ley objetivo no está en ese top.**

| Q  | objetivo (ley)              | top chunks (producción, Palanca 2 ON)                | qué respondió |
|----|-----------------------------|------------------------------------------------------|---------------|
| V1 | CFF 40-A/145/156-Bis        | CFF:148, RCFF:84, CFF:84, RLISR:144, ISR:144         | genérico; cita solo Ley de Amparo 135, NO CFF embargo |
| V2 | Ley_ISR 113-E..J (RESICO)   | **Antilavado:65**, RLISR:27, ISR:10, Antilavado:10   | "los fragmentos NO contienen el detalle del RESICO" |
| V3 | CFF 116/117/121             | CFF:5, IEPS:5, IEPS:22, RCFF:5, SAT:5, ISR:5         | genérico; "no especifican el plazo" |
| N1 | Ley_ISR 57/58               | CFF:5, IEPS:5, **Antilavado:53**, RCFF:5, RLIVA:62   | $0.0000 = DECLINE determinista (respuesta_directa) |
| N2 | Ley_IVA 5/5-B (preoperativo)| RLIEPS:2, RMF:11, SAT:2, RMF:2, ISR:2                | "NO contienen los artículos de IVA del preoperativo" |
| N3 | CFF 26/26-A (resp. solidaria)| CFF:49, RMF:183, IEPS:89, **Antilavado:89**, ISR:183 | "NO contiene el % exacto"; remite a CFF 26-X |
| N4 | Ley_ISR 27 + RMF            | ISR:27, **Antilavado:31**, ISR:31, RLISR:27          | $0.0000 = DECLINE determinista |
| N5 | CFF 5-A (razón de negocios) | RLIVA:24, LFD:24, IVA:24, **Antilavado:53**, RCFF:5  | "NO contienen el 5-A del CFF" (FALSO POSITIVO del script) |
| N6 | Ley_ISR 153/167             | ISR:2, SAT:2, RMF:2, RLIEPS:2, RLIVA:25              | "NO contienen los artículos de asistencia técnica" |
| N7 | CFF 197-202 (esq. reportables)| RMF:30, **Antilavado:31**, ISR:31, ISR:30           | $0.0000 = DECLINE determinista |
| N8 | Ley_IVA 1-A (REPSE)         | ISR:31, **Antilavado:31**, IEPS:89, LFD:31           | "NO contienen artículos de IVA en subcontratación" |

Dos observaciones duras:
1. **`Ley_Antilavado` aparece en el top-6 de 6/11 queries** (V2,N1,N3,N4,N5,N7,N8) y en NINGUNA
   es el objetivo. Está robando slots de ranking de forma sistemática. Sospechoso #1.
2. **3 queries (N1, N4, N7) devolvieron $0.0000 tok=0+0** → NO llamaron a Sonnet: el pipeline
   entregó una `respuesta_directa` (decline determinista con plantilla "Sobre este punto me falta
   información... verifícalo en los Art. X, Y, Z de..."). Es un guardrail/fallback, no generación.

═══════════════════════════════════════════════════════════════════════════════
## 4. POR QUÉ ESTO CONTRADICE AL _4 (y dónde está realmente el bug)
═══════════════════════════════════════════════════════════════════════════════

El _4 §3.3 afirmó "11/11 tienen el material en el top-8 RRF con query cruda" y concluyó "el recall
ya es suficiente; el bug es la traducción Haiku aguas abajo". Esta batería lo refuta:

- El diag $0 del _4 (`_diag_recall_por_texto_fiscal.py`) midió el pool con **`_skip_reranker=True`,
  top_k=60**, e inspeccionó el top-8 del RRF CRUDO por firma de texto. Ahí el material salía.
- La batería mide el pool FINAL que ve Sonnet: `buscar_con_evaluacion` completo = RRF **+
  `_expandir_con_relacionados` + `_inyectar_cruzados_obligatorios` + reranker Haiku escudo
  (`_set_determinista`) + evaluador**, recortado a top_k=12. Ahí el material NO está.
- Con Palanca 2 la traducción de ley ya es cruda (idéntica al diag $0). Si el recall crudo fuera
  suficiente end-to-end, las 11 responderían. No lo hacen. => **El material se cae ENTRE el pool
  RRF crudo y el pool final.** El culpable está en la capa de expansión/inyección/reranker escudo,
  NO en la traducción.

HIPÓTESIS PRIORIZADAS para la próxima sesión (todas verificables $0):
- H-A (fuerte): el **reranker Haiku escudo `_set_determinista`** reordena y hunde el articulado-ley
  correcto por debajo del corte top_k=12, subiendo Antilavado/reglamentos genéricos. Verificar:
  comparar el rank del objetivo ANTES del reranker (pool RRF) vs DESPUÉS (pool final) en las 11.
- H-B: `_expandir_con_relacionados` / `_inyectar_cruzados_obligatorios` INFLA el pool con chunks
  vecinos (Antilavado, reglamentos) que desplazan al objetivo del top-12. Verificar: contar cuántos
  de los 12 finales provienen de expansión/inyección vs del RRF base.
- H-C: `Ley_Antilavado` tiene chunks con embeddings genéricos/densos que ganan FAISS-coseno en
  queries fiscales largas. Verificar: correr solo-FAISS vs solo-BM25 sobre Antilavado (DIAG_SPLIT).
- H-D: el gate de `respuesta_directa` (N1/N4/N7) dispara decline determinista demasiado pronto.
  Localizar qué condición del meta lo activa (¿evaluador de suficiencia? ¿score bajo?).

═══════════════════════════════════════════════════════════════════════════════
## 5. PRÓXIMOS PASOS RECOMENDADOS (orden; casi todo $0)
═══════════════════════════════════════════════════════════════════════════════

1. **DIAG $0 — pool crudo vs pool final (aísla H-A/H-B).** Extender un script que, para las 11,
   imprima el rank del articulado-objetivo (por FIRMA DE TEXTO, no metadata — ver lección _4 §7)
   en: (a) pool RRF crudo `_skip_reranker=True`, (b) tras expansión+inyección, (c) tras reranker
   escudo. El punto donde el objetivo cruza fuera del top-12 = el bug. NO gasta (api_key="").
2. **DIAG $0 — Antilavado.** ¿Por qué gana ranking? Solo-FAISS vs solo-BM25; ver si es coseno denso
   o BM25. Si es contaminación, evaluar despriorizar Ley_Antilavado en escudo fiscal (gateado).
3. **BASELINE comparativo (decide si Palanca 2 sirvió).** Correr `_bateria_palanca2_fiscal.py`
   con `PALANCA2_LEY_CRUDA_ESCUDO=False` (una línea) para ver si SIN Palanca 2 es igual/peor. Como
   A+B se corrieron juntos, hoy NO sabemos el efecto aislado de Palanca 2. GASTA ~$0.17 → pedir OK.
   Recomendación: hacer los pasos 1-2 ($0) PRIMERO; quizá el diag hace innecesario re-gastar.
4. Según diag: si el reranker escudo hunde la ley (H-A), ajustar su prompt/pesos o subir top_k del
   pool pre-reranker en escudo. Si es expansión (H-B), gatearla en escudo. Todo gateado, con la
   batería como validación final (pedir OK para el re-gasto).
5. Registrar hallazgos en `docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md`.

DECISIÓN ABIERTA para el usuario: ¿dejar Palanca 2 activa (flag=True) mientras se diagnostica, o
revertir a False? Argumento para dejarla: es consistente con el carril neutro y no empeoró (hay que
confirmar con el baseline paso 3). Argumento para revertir: no demostró beneficio aún. Por defecto
se dejó ACTIVA; cambiar es 1 línea.

═══════════════════════════════════════════════════════════════════════════════
## 6. ARCHIVOS TOCADOS / NUEVOS
═══════════════════════════════════════════════════════════════════════════════

MODIFICADOS (producción, gateados por _es_escudo + flag):
  search.py  ~L1527  + PALANCA2_LEY_CRUDA_ESCUDO = True (constante + comentario)
  search.py  ~L3661  + bloque query_retrieval_ley (cruda en escudo si flag)
  search.py  ~L3750    submit retrieval principal: query_juridica_loop -> query_retrieval_ley
NUEVOS:
  scripts/_bateria_palanca2_fiscal.py       batería pagada e2e escudo (11 queries FISCAL-SAT)
  tests/reporte_palanca2_fiscal.txt         reporte VERBATIM (11 respuestas íntegras + top-chunks)
  tests/_bateria_palanca2_stdout.txt        stdout crudo con tiempos
ÍNDICES/FAISS: INTOCADOS. Carril vial/CDMX: INTOCADO.

PUNTEROS (vigentes, heredados del _4):
  search.py L3642   buscar_con_evaluacion() = entry point escudo
  search.py L2886   buscar() — retrieval; rama _es_escudo en L2946 (escudo_directo, sin step-back)
  search.py L4459   generar_respuesta() (Sonnet) — firma (query, chunks, api_key, modelo_llm, meta_loop, contexto_previo)
  search.py ~L3949  reranker_haiku escudo con _set_determinista=True (H-A: sospechoso principal)
  scripts/_diag_ranking_fiscal.py            11 queries + medición por metadata (recordar confound)
  scripts/_diag_recall_por_texto_fiscal.py   recall por firma de texto (medición confiable, pool crudo)
  app_legal.py L356 consultar_rag() — path producción escudo que la batería replica
  docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md        bitácora

═══════════════════════════════════════════════════════════════════════════════
## 7. HALLAZGO TRANSFERIBLE (para el playbook)
═══════════════════════════════════════════════════════════════════════════════

Un diag de recall $0 con `_skip_reranker=True` mide el POOL RRF CRUDO, NO lo que ve el generador.
El pipeline escudo mete DESPUÉS: expansión + inyección de cruzados + reranker Haiku determinista +
recorte a top_k. Un "recall verde" en el pool crudo puede volverse "decline rojo" end-to-end si esas
capas reordenan/desplazan el objetivo. TODO diag de recall que pretenda predecir la respuesta de
producción DEBE medir el pool FINAL (post-reranker/expansión, top_k real), no solo el RRF crudo.
Esto explica el gap entre el _4 (verde por texto en pool crudo) y esta batería (0/11 e2e).

FIN _5. Palanca 2 aplicada + batería pagada corrida ($0.1662). Veredicto real 0/11 (no 1/11: el
script tiene un falso positivo). La traducción NO era el cuello de botella — el bug vive en la capa
expansión/reranker escudo entre el pool RRF crudo y el top-12 que ve Sonnet. Antilavado contamina el
ranking. Empezar por los diags $0 del §5 (pasos 1-2) ANTES de re-gastar. Ventana de contexto de la
sesión previa agotada: por eso este handoff lleva todo embebido para arrancar en frío.
