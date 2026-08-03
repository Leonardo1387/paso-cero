# HANDOFF_EVAL_2026-08-03_5 — Determinismo RESUELTO + Plan FIX-C (gaps de corpus COMEX)

Fecha: 3 agosto 2026
Handoff anterior: HANDOFF_EVAL_2026-08-02_4.md
Estado: **FIX-A (determinismo) APLICADO y VALIDADO.** search.py TOCADO (escudo-scoped).
        Vial 12/12 PASS. Determinismo COMEX 0/8 flaky (antes 7/8). Falta FIX-C (corpus).
Gasto de esta sesión: harness vial $0.3854 + probe determinismo (rerankers Haiku, ~$0.05)
        + probe COMEX Sonnet ~$0.09. Autorizado por el dev.

---

## 0. TL;DR

1. **El handoff #4 subestimó el problema.** No era solo C3 flaky: eran **7 de 8**
   queries COMEX no-deterministas. Esa era LA razón de "el FAISS no queda".
2. **FIX-A (determinismo) resuelto.** Dos causas raíz, ambas Haiku:
   - Traducción jurídica escudo (Haiku) alimentaba todo el retrieval con salida variable.
   - Reranker Haiku decidía la membresía del top-8.
   Fix escudo-scoped en search.py. Probe: **0/8 flaky** (antes 7/8). Vial intacto (12/12).
3. **El determinismo NO era suficiente (importante para el dev):** montar vial verde NO
   daba "FAISS gratis" para COMEX. El pipeline ahora es REPRODUCIBLE, pero la calidad
   COMEX sigue limitada por **GAPS DE CORPUS** (texto ausente o como tabla). Eso es FIX-C.
4. Todo lo aprendido quedó en **docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md** (memoria acumulativa
   para no re-empezar de cero en laboral/corporativo/etc).

---

## 1. QUÉ SE CAMBIÓ EN search.py (FIX-A, escudo-scoped)

Todo gated por `_es_escudo` / funciones escudo -> el carril vial pasa por el código viejo.

1. `_TRAD_ESCUDO_CACHE` (dict módulo, ~L416) + memoización en
   `_traducir_query_a_juridico_escudo` (~L1421): misma query -> misma traducción -> mismo
   retrieval. Mata la fuente #1 de no-determinismo. Bonus: −1 Haiku latencia/costo.
2. `reranker_haiku(..., _set_determinista=False)` nuevo param (~L2302). Cuando True:
   - membresía del top_k la fija el score RRF (determinista), NO Haiku;
   - Haiku solo reordena DENTRO del set fijo;
   - desempates `(-rrf_score, chunk_id)`;
   - rutas de fallo (sin key / excepción) ordenan por RRF+id.
3. Activación en el loop (~L3616): `_set_determinista=_es_escudo`.

Verificación $0: `grep _set_determinista` -> única activación es `=_es_escudo`.
`grep _TRAD_ESCUDO_CACHE` -> solo dentro de la función escudo. Vial = default False.

---

## 2. EVIDENCIA

### 2.1 Determinismo (scripts/_probe_determinismo_comex.py, N=3, solo Haiku, SIN Sonnet)
```
ANTES del fix:  7/8 COMEX flaky (C2: 0/18 chunks estables; C5: 1/12)
DESPUÉS:        0/8 flaky — 8/8 ESTABLE (mismo set de 8 chunks las 3 corridas)
```

### 2.2 Vial no-regresión (tests/harness_produccion.py --si)
```
12/12 PASS | costo real $0.3854
```

### 2.3 Probe COMEX con Sonnet POST-fix (scripts/_probe_comex_veto.py, /tmp/probe_comex_postfix.log)
Ahora estable y clasificable. Estado real por query:
```
C3  RESPONDE sustantivo (verificación origen T-MEC, 120+90 días)          BIEN
C8  RESPONDE sustantivo (NOM-050 verificación en territorio nacional)      BIEN
C1  decline honesto  — heuristica_local — Sonnet no citó art (RGI-2a ausente)  GAP CORPUS
C2  decline          — haiku_guardrail  — contexto solo parcial (clave/pedimento) RETRIEVAL/CORPUS
C4  decline          — haiku_guardrail  — solo clave V1 IMMEX, falta detalle     RETRIEVAL/CORPUS
C5  decline honesto  — Sonnet: faltan causales/umbrales embargo precautorio      GAP CORPUS
C6  decline          — haiku_guardrail  — falta detalle multimodal/DODA          GAP CORPUS
C7  decline          — haiku_guardrail  — falta Depósito Fiscal (trajo RFE)      RETRIEVAL/CORPUS
```
Conclusión: los 6 declines restantes son CORPUS/RETRIEVAL, NINGUNO es guardrail matando
respuesta buena ni no-determinismo. El guardrail hace bien su trabajo.

---

## 3. PLAN FIX-C — GAPS DE CORPUS (lo que falta)

Prioridad: primero DIAGNÓSTICO $0 (grep en metadata.json) para confirmar si el texto
EXISTE y no se recupera (=FIX-B, ranking) o NO existe / es tabla (=FIX-C, agregar PDF).

### PASO 0 ($0) — clasificar cada decline con grep
Para C1,C2,C4,C5,C6,C7: grep del texto esperado en el metadata.json del índice COMEX
(07-index/COMEX o donde viva). Preguntas por query:
  - C1 RGI-2a: ¿existe el texto desarrollado de la Regla General Interpretativa 2a?
    (handoff #2 dijo que REGLASGENERALES-FEB24-LIGIE tiene solo 6 chunks). Si NO -> FIX-C.
  - C2 "clave A1"/pedimento a nivel partida: ¿el chunk con esa prosa existe en RGCE?
  - C4 clave V1 IMMEX/ECEX detalle: ¿existe más allá del Anexo22 tabla?
  - C5 embargo precautorio subvaluación (causales/umbrales, Art.151/152 Ley Aduanera):
    ¿el texto de esos artículos está indexado con campo `articulo` poblado?
  - C6 multimodal/DODA Carta Porte: ¿existe la prosa del detalle o solo el instructivo?
  - C7 Depósito Fiscal (vs RFE): ¿hay chunks de Depósito Fiscal en RGCE?

### PASO 1 (FIX-B, $0 de código) — para los que el texto SÍ existe pero no llega al top-8
  a) Poblar campo `articulo` vacío en chunks de Ley Aduanera (post-proceso metadata, NO
     reindexar embeddings). Diag base: scripts/_diag_comex_arts_c4c5.py.
  b) Sub-queries dirigidas por concepto aduanero (equivalente al FIX-C vial, hoy OFF en
     escudo). Ej. C5: anexar "PAMA embargo precautorio subvaluación Art.150 151 152 153".
     Esto da semilla conceptual SIN tocar índice ni guardrail. Lo más prometedor.

### PASO 2 (FIX-C, GASTA reindex, pedir OK) — para gaps de corpus REALES
  Agregar/reprocesar los PDFs cuyo texto NO está o está como tabla (probable C1 RGI-2a,
  C6 detalle multimodal). Usar skill rag-pipeline-local. Confirmar gap con PASO 0 ANTES.

### VERIFICACIÓN (regla nueva AGENTS.md #1) — NO correr las 12 de vial
  FIX-C/FIX-B son escudo-scoped -> validar con probe COMEX (retrieval $0 + Sonnet acotado),
  NO con harness vial. Solo correr vial si se toca RRF global o código compartido.

---

## 4. ARCHIVOS DE ESTA SESIÓN
```
search.py                              FIX-A determinismo (escudo-scoped). COMMITEADO.
scripts/_probe_determinismo_comex.py   probe $bajo determinismo (solo Haiku). REUSABLE por rama.
docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md    memoria acumulativa de ingeniería de retrieval. NUEVO.
AGENTS.md                              regla #1 cambiada (no correr vial siempre) + regla #5 (bitácora).
/tmp/probe_comex_postfix.log           probe COMEX con Sonnet post-fix.
HANDOFF_EVAL_2026-08-03_5.md           este.
```

## 5. PRÓXIMO PASO CONCRETO
Ejecutar PASO 0 del FIX-C ($0): grep en metadata.json COMEX para C1,C2,C4,C5,C6,C7 y
clasificar cada uno en FIX-B (ranking) vs FIX-C (agregar corpus). De ahí decidir gasto.
