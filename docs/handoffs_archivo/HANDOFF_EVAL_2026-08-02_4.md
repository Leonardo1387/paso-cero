# HANDOFF_EVAL_2026-08-02_4 — Diagnóstico DEFINITIVO COMEX + Plan de Fixes (con evidencia real)

Fecha: 2 agosto 2026
Handoff anterior: HANDOFF_EVAL_2026-08-02_3.md
Estado: FIX-1 aplicado y VALIDADO con eval real. search.py INTOCADO.
Gasto de esta sesión: ~$0.24 (eval 16q $0.15 + probe COMEX $0.09). Autorizado por el dev.

---

## 0. TL;DR — Qué sabemos ahora con certeza (medido, no asumido)

1. **FIX-1 (meta_loop en eval) FUNCIONÓ.** Score global 37.5% → 53.12%.
   - FISCAL-SAT: 37.5% → **93.75%** (7.5/8). Sin un solo fallo. El tono vial
     ("Reglamento de Tránsito") DESAPARECIÓ por completo en todas las ramas.
2. **COMEX sigue en 12.5% (1/8), pero NO por lo que decía el handoff_2.**
   El probe con guardrail_razon capturado (scripts/_probe_comex_veto.py) demuestra que
   **el guardrail NO está roto — está haciendo bien su trabajo.** El problema real es
   RETRIEVAL (el chunk del artículo correcto no llega al top-12) + FLAKINESS (C3).
3. **NO es un bug de formato de normalizador (familia R1x).** Los normalizadores
   R1d/R1e/R1f funcionan. El veto ocurre porque Sonnet cita artículos que
   NO fueron recuperados al pool (aunque existan en el corpus).

**Conclusión estratégica: NO tocar validar_groundedness (el guardrail es correcto y
protege contra alucinación). El trabajo es mejorar el RETRIEVAL de COMEX y eliminar la
no-determinación. El guardrail NO debe relajarse — si lo relajamos, empezamos a mostrar
citas alucinadas al usuario, que es peor que un decline honesto.**

---

## 1. EVIDENCIA REAL — resultado del eval (16 queries, con FIX-1)

Archivo: /tmp/eval_2aug_run2.log  y  /tmp/eval_fiscal_comex_2aug.jsonl

```
Total: 8.5/16 = 53.12%   (antes 6.0/16 = 37.5%)
FISCAL-SAT: 7.5/8 = 93.75%   MAL: []
COMEX:      1.0/8 = 12.50%   MAL: [C1,C2,C3,C4,C5,C7]

ID   Rama        Veredicto              Pts   Costo
F1   FISCAL-SAT  BIEN                   1.0   $0.0168
F2   FISCAL-SAT  BIEN                   1.0   $0.0154
F3   FISCAL-SAT  BIEN_RETRIEVAL_POBRE   0.5   $0.0138
F4   FISCAL-SAT  BIEN                   1.0   $0.0141
F5   FISCAL-SAT  BIEN                   1.0   $0.0172
F6   FISCAL-SAT  BIEN                   1.0   $0.0167
F7   FISCAL-SAT  BIEN                   1.0   $0.0164
F8   FISCAL-SAT  BIEN                   1.0   $0.0107
C1   COMEX       MAL_FALLO_TOTAL        0.0   $0.0000
C2   COMEX       MAL_FALLO_TOTAL        0.0   $0.0000
C3   COMEX       MAL_FALLO_TOTAL        0.0   $0.0000  <-- FLAKY (ver 3.1)
C4   COMEX       MAL_FALLO_TOTAL        0.0   $0.0000
C5   COMEX       MAL_FALLO_TOTAL        0.0   $0.0000
C6   COMEX       BIEN_RETRIEVAL_POBRE   0.5   $0.0157
C7   COMEX       MAL_FALLO_TOTAL        0.0   $0.0000
C8   COMEX       BIEN_RETRIEVAL_POBRE   0.5   $0.0141
```

NOTA sobre "Costo $0.0000" en los MAL: es ENGAÑOSO. Sonnet SÍ se ejecutó y generó texto;
el guardrail (validar_groundedness, search.py:4197) lo interceptó DESPUÉS y devolvió
USO_GUARDRAIL con costo_usd=0.0 (search.py:4276-4284). El gasto real de esos Sonnet SÍ
ocurrió. No confiar en la columna costo para inferir si Sonnet corrió.

---

## 2. MECÁNICA DEL VETO (rastreada en search.py, línea por línea)

Flujo de generar_respuesta (search.py ~4093-4285):
1. L4114: Sonnet genera `respuesta_texto`.
2. L4134-4147: verificador_caso/grounding se SALTAN en escudo (COMEX es escudo). OK.
3. L4197: `guard = validar_groundedness(query, chunks_seguros, respuesta_texto, ...)`.
4. L4198: `if not guard.get("grounded")` → construye decline canned y RETORNA con costo $0.
   - Para COMEX el decline usa marco aduanero (L4250-4267): "Ley Aduanera / RGCE 2026 /
     T-MEC / IMMEX". Correcto — ya NO dice "Reglamento de Tránsito".

validar_groundedness (search.py:4615-~5100) tiene DOS capas:
- CAPA 1 heurística local ($0): compara `arts_en_respuesta` (regex sobre lo que citó
  Sonnet) contra `arts_en_contexto` (campo `articulo` de los chunks recuperados + cosecha
  [Art.N] del texto + arts_garantizados). Normalizadores R1..R1f expanden formatos
  (RGCE-/TMEC/ANEXO.../punto final/sufijo) SOLO para COMEX/FISCAL (L4829-4903).
  - Si `arts_en_respuesta` NO intersecta `arts_en_contexto` → grounded_local=False →
    BLOQUEA con metodo="heuristica_local" (L4930-4938).
  - Si Sonnet no citó artículos → cae a overlap de términos ≥0.15 (L4917-4921).
- CAPA 2 Haiku (metodo="haiku_guardrail"): juez LLM cuando la heurística pasa pero hay
  duda. Puede bloquear si el contexto es parcial.

---

## 3. LOS 6 FALLOS COMEX — causa raíz de CADA UNO (probe con razón capturada)

Archivo probe: scripts/_probe_comex_veto.py   Log: /tmp/probe_comex_veto.log

### 3.1 C3 — FLAKY (¡el más importante!). guardrail_interceptado=False en el probe
- En el EVAL: MAL_FALLO_TOTAL, costo $0 (guardrail interceptó).
- En el PROBE (misma query, mismo código): **interceptado=False, respuesta SUSTANTIVA
  correcta**: "La autoridad aduanera puede verificar origen mediante cuestionario, visita...
  hasta 120 días (ampliables 90)...". docs=[RGCE_2026, TMEC_05], arts_ctx=[RGCE-3.1.10,
  RGCE-6.3.1, TMEC5-5.10, TMEC5-5.19, TMEC5-5.9].
- **Diagnóstico: NO-DETERMINISMO.** El mismo input produce PASS o FAIL entre corridas.
  Causa probable: variabilidad en el bucle agéntico / reranker Haiku / evaluador Haiku
  (aunque temperature=0 en Sonnet, los Haiku de reranker/evaluador y el orden de
  fusión RRF pueden variar, cambiando qué chunks entran al pool → distinto veredicto).
- **Este es el bug #1 a resolver.** Un sistema que a veces contesta y a veces declina la
  MISMA pregunta es inaceptable en producción y explica parte de la frustración histórica.

### 3.2 C1 — retrieval gap real. interceptado=False (Sonnet declina honestamente)
- Query: Regla General Interpretativa 2a (mercancía desarmada / varios embarques).
- Sonnet: "los fragmentos indexados no contienen el texto de la RGI-2a...".
- arts_ctx=[16, 5o., DOFLIGIE-s50, RGCE-7.3.3, TMEC4-4.19] — NO trajo la RGI-2a.
- Confirmado en handoff_2: REGLASGENERALES-FEB24-LIGIE tiene solo 6 chunks y el texto
  desarrollado de la RGI-2a puede no estar. CORPUS/RETRIEVAL gap, NO guardrail.

### 3.3 C2 — retrieval gap real. interceptado=False
- Query: clave A1 / pedimento / cuota compensatoria / trato preferencial a nivel partida.
- Solo recuperó Anexo22 (arts_ctx=[] vacío). Sonnet declina honestamente.
- Los tokens técnicos ("clave A1", "pedimento") no matchearon los chunks correctos de
  RGCE. RETRIEVAL gap (BM25/FAISS no subieron el chunk correcto).

### 3.4 C4 — heurística_local veta cita NO recuperada
- guardrail_razon: `articulos citados ['29','8'] no encontrados en contexto (contexto
  tiene: ['1','1.6.12','5','5.2.5','RGCE-1.6.12','RGCE-5.2.5'])`.
- Sonnet citó Art.8 y 29 de Ley Aduanera. Diag $0 (scripts/_diag_comex_arts_c4c5.py):
  Art.29 SÍ existe (16 chunks campo articulo), Art.8 existe en texto (3 menciones).
  PERO el retrieval NO los trajo al pool de esta query (solo trajo RGCE-1.6.12, 5.2.5).
- Guardrail correcto: Sonnet citó artículos fuera del contexto recuperado. RETRIEVAL.

### 3.5 C5 — heurística_local veta cita NO recuperada (caso PAMA)
- guardrail_razon: `articulos citados ['151','154','86'] no encontrados en contexto
  (contexto tiene: ['1','1.6.21','1.6.29','100','100.','146','146.','153','153.',...])`.
- Sonnet citó Art.151, 154, 86 (PAMA / embargo precautorio Ley Aduanera — CORRECTOS
  conceptualmente). Diag $0: Art.154 existe (4 chunks), 151/86 existen en texto pero
  NO tienen campo articulo poblado y NO fueron recuperados. El retrieval trajo los
  VECINOS (146, 153) pero no 151/154. **Ranking fino dentro del mismo documento.**
- Guardrail correcto (Sonnet citó fuera de contexto). RETRIEVAL (vecinos equivocados).

### 3.6 C6 — haiku_guardrail. retrieval parcial (Carta Porte multimodal)
- razon: "Los fragmentos no contienen: (1) cómo declarar nodos de Comercio Exterior por
  cada tramo...". Recuperó Carta_Porte_31 + RMF pero faltó el detalle multimodal/DODA.
- RETRIEVAL parcial. Calificado 0.5 (BIEN_RETRIEVAL_POBRE).

### 3.7 C7 — haiku_guardrail. retrieval parcial (Depósito Fiscal vs RFE)
- razon: "reconoce que los fragmentos contienen info parcial sobre RFE pero carecen de...".
- Recuperó RGCE (RFE) pero faltaron los chunks de Depósito Fiscal. RETRIEVAL parcial.

### 3.8 C8 — heurística_local veta por overlap bajo (Anexos = tablas)
- razon: `articulos citados [] ... contexto tiene ['5','5.2','5.7','ANEXO...']`.
- Sonnet no citó números → cae a overlap de términos. Recuperó puros Anexos (tablas
  NOM, poca prosa) → overlap < 0.15 → veta. RETRIEVAL (trajo tablas, no el texto NOM).

### RESUMEN DE CAUSAS COMEX
```
C1  retrieval gap (RGI-2a texto ausente/no recuperado)   NO guardrail
C2  retrieval gap (tokens técnicos no matchean)          NO guardrail
C3  NO-DETERMINISMO (pasa en probe, falla en eval)       FLAKY  <-- PRIORIDAD 1
C4  retrieval: art correcto no al top-12 (8,29)          guardrail correcto
C5  retrieval: vecinos equivocados (146,153 vs 151,154)  guardrail correcto
C6  retrieval parcial (multimodal/DODA)                  guardrail correcto
C7  retrieval parcial (Depósito Fiscal)                  guardrail correcto
C8  retrieval: trajo tablas Anexo, no prosa NOM          guardrail correcto
```
**8/8 son RETRIEVAL o FLAKINESS. CERO son bug de formato de normalizador.**

---

## 4. POR QUÉ FISCAL FUNCIONA Y COMEX NO (la diferencia estructural)

- FISCAL-SAT: leyes con articulado limpio y numerado (Ley_ISR, CFF, LIVA). El campo
  `articulo` está bien poblado ('140.', '155', '190.'). Sonnet cita "Art.140" y el
  chunk correcto está en el pool → grounded. Retrieval conceptual funciona.
- COMEX: corpus heterogéneo — Reglas dotted (RGCE-1.6.21), Anexos que son TABLAS sin
  prosa, T-MEC por capítulos, Ley Aduanera con artículos pero MUCHOS chunks sin campo
  `articulo` poblado. Además docs gigantes (RMF 2596, LFD 2168, Anexo1 2022) inundan
  el pool y desplazan el artículo específico de Ley Aduanera. El retrieval conceptual
  trae "el vecino" o "la tabla", no el artículo exacto que responde.

---

## 5. PLAN DE FIXES PRIORIZADO

### FIX-A [PRIORIDAD 1 — FLAKINESS C3] Determinismo del pipeline
Problema: misma query → PASS o FAIL entre corridas. Inaceptable.
Diagnóstico $0 primero (NO gastar):
  1. Correr scripts/_probe_comex_veto.py 3 veces seguidas y comparar arts_ctx de C3.
     Si el pool cambia entre corridas → el no-determinismo está en retrieval (RRF/orden)
     o en el reranker Haiku (que reordena). Si el pool es igual pero el veredicto cambia
     → está en el evaluador Haiku del bucle agéntico o en el guardrail Haiku (CAPA 2).
  2. Revisar si reranker_haiku / evaluar_contexto_haiku usan temperature=0. Si no,
     fijarla. Buscar en search.py: "temperature" en las llamadas Haiku.
  3. Revisar si _API_POOL (ThreadPool) introduce orden no determinista en la fusión de
     sub-queries paralelas (search.py ~3346-3360). Si el merge depende del orden de
     resolución de futures, ordenar determinísticamente antes de RRF.
Tocar search.py → OBLIGATORIO harness vial ($0.48) antes de commit (AGENTS.md regla 1).

### FIX-B [PRIORIDAD 2 — RETRIEVAL C4/C5] Subir el artículo exacto al top-12
Problema: el retrieval trae vecinos (146,153) en vez del objetivo (151,154 PAMA).
Opciones ($0 de código, evaluar en orden):
  a) Poblar el campo `articulo` en los chunks de Ley Aduanera que lo tienen vacío.
     Diag: scripts/_diag_comex_arts_c4c5.py muestra Art.8/86/151 con campo vacío pero
     presentes en texto. Si el chunker no extrajo el número, un post-proceso $0 puede
     cosechar "Artículo N." del inicio del chunk y poblar el campo. NO reindexar
     embeddings — solo enriquecer metadata.json (el guardrail cosecha [Art.N] del texto,
     pero la cabecera de Ley Aduanera puede no usar corchetes → verificar formato real).
  b) Aumentar el peso de Ley_Aduanera / bajar el de RMF/LFD/Anexo1 en el RRF cuando la
     query es de procedimiento aduanero (no de tarifa). Riesgo: tocar RRF afecta todo.
  c) Sub-queries dirigidas por concepto aduanero (equivalente al FIX-C vial, HOY
     desactivado en escudo, search.py:3346-3348). Ej. para "embargo precautorio" anexar
     "PAMA procedimiento administrativo en materia aduanera Art.150 151 152 153 154".
     Esto es lo más prometedor: da semilla conceptual sin tocar el índice.

### FIX-C [PRIORIDAD 3 — CORPUS C1/C2/C6/C7/C8] Gaps reales de contenido
Estos NO se arreglan con ranking — falta el texto o está como tabla:
  - C1: texto desarrollado de RGI-2a (REGLASGENERALES-FEB24-LIGIE solo 6 chunks).
  - C2: chunks RGCE con "clave A1"/pedimento a nivel partida (verificar si el texto
    existe pero no matchea, o no existe).
  - C6: detalle multimodal/DODA de Carta Porte.
  - C7: chunks de Depósito Fiscal del RGCE.
  - C8: prosa de la NOM (hoy solo hay tablas de Anexos).
Acción: diagnóstico $0 por query (grep en metadata.json del texto esperado). Solo
reindexar/agregar PDF si se confirma que el contenido NO está. Pedir OK antes.

### LO QUE NO SE DEBE HACER
1. NO relajar validar_groundedness. Está protegiendo contra alucinación correctamente.
   Si lo relajas, C4/C5 mostrarán citas no verificadas al usuario (peor que declinar).
2. NO tocar el carril vial (app.py, SYSTEM_PROMPT, _traducir_query_a_juridico).
3. NO agregar más normalizadores R1x — el problema NO es de formato.
4. NO reindexar sin confirmar gap de corpus con diagnóstico $0.
5. NO correr evals costosos sin OK explícito.

---

## 6. SECUENCIA DE TRABAJO SUGERIDA (mínimo gasto)

PASO 0 ($0): FIX-A diagnóstico — correr probe C3 x3 y localizar la fuente del
  no-determinismo (temperature en Haiku / orden de futures). NO gasta si se cachea, pero
  correr el probe SÍ gasta ~$0.09 x3. Alternativa $0: leer las llamadas Haiku en search.py
  y verificar temperature=0 y orden de merge determinista ANTES de gastar.
PASO 1 ($0): FIX-B opción (a) — inspeccionar formato de cabecera de Ley Aduanera en
  metadata.json y ver si se puede poblar el campo articulo sin reindexar.
PASO 2 ($0): FIX-B opción (c) — implementar sub-queries conceptuales para escudo COMEX.
PASO 3 (GASTA, pedir OK): re-run probe COMEX (~$0.09) tras cada fix para medir mejora
  aislada, sin re-correr las 16.
PASO 4 (GASTA, pedir OK): harness vial ($0.48) OBLIGATORIO si se tocó search.py, ANTES
  del commit. Luego eval 16q completo (~$0.15) para score final.

---

## 7. ARCHIVOS DE ESTA SESIÓN
```
scripts/_eval_fiscal_comex_2aug.py   FIX-1 aplicado (meta_loop=meta). VALIDADO.
scripts/_probe_comex_veto.py         probe COMEX-only con guardrail_razon. REUSABLE.
scripts/_diag_handoff2.py            diag $0 docs+articulos por rama.
scripts/_diag_handoff2b.py           diag $0 articulos en TEXTO.
scripts/_diag_comex_arts_c4c5.py     diag $0 existencia Art.8/29/86/151/154 Ley Aduanera.
/tmp/eval_2aug_run2.log              salida completa eval con FIX-1.
/tmp/eval_fiscal_comex_2aug.jsonl    resultados por query (jsonl).
/tmp/probe_comex_veto.log            razones de veto COMEX capturadas.
HANDOFF_EVAL_2026-08-02_4.md         este.
```

## 8. ESTADO GIT
```
HEAD: e814157 (R1f). search.py NO modificado en esta ni en la sesión anterior.
Cambios sin commitear: solo scripts/ nuevos + este handoff. Ningún fix de search.py aún.
```

## 9. RESUMEN EJECUTIVO PARA EL DEV
- El cerebro NO tiene un bug nuevo. FIX-1 (un fix de $0 en el SCRIPT de eval) subió
  FISCAL de 37.5% a 93.75%. Esa parte quedó excelente.
- COMEX es harder por naturaleza del corpus (reglas dotted, anexos=tablas, docs gigantes).
  Sus 8 casos son RETRIEVAL o FLAKINESS — NINGUNO es el guardrail "matando respuestas
  buenas por formato". El guardrail está haciendo bien su trabajo: veta cuando Sonnet cita
  artículos que el retrieval no trajo (posible alucinación). Relajarlo sería un error.
- El fix más importante y barato es FIX-A (determinismo): C3 contesta bien la mitad de las
  veces. Estabilizar el pipeline recupera ese punto y da confianza en todo el sistema.
- FIX-B (sub-queries conceptuales para COMEX) es el segundo, sin tocar índice ni guardrail.
```
