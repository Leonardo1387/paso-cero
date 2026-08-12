# FIX GLOBAL #27 — GATEAR EL FILTRO `rerank_score>0` A `not _es_escudo`

Estado: **PROPUESTO — NO APLICADO**. Requiere OK del dueño (toca search.py compartido).
Fecha: 2026-08-11
Ramas objetivo: FISCAL-SAT (foco actual). COMEX en pausa (librería demasiado extensa).
Vial/CDMX/GUADALAJARA: NO afectadas (conservan el filtro; no son escudo).

---
## QUÉ HACE

En `search.py`, el bloque "CAMBIO 2" (L3984-3989) elimina del pool los chunks con
`rerank_score == 0.0`. En las ramas ESCUDO (FISCAL-SAT, COMEX, CONSUMIDOR, LABORAL) la
membresía del pool YA la fija el RRF determinista (top-8) dentro de `reranker_haiku`
(`_set_determinista=_es_escudo`, L3953). Haiku solo debe REORDENAR, jamás ELIMINAR.
Pero este filtro deja que Haiku elimine por la puerta de atrás: cuando puntúa 0/10 a
una ley experta (frecuente en queries jurídicas densas), el chunk-ley se borra y el
pool colapsa a las 2 tesis reservadas → Sonnet declina. Contradice frontalmente el fix
de determinismo 2026-08-03 (AGENTS.md regla 1).

El fix añade `not _es_escudo` a la condición de supervivencia: en escudo TODO chunk
sobrevive (la membresía ya la fijó el RRF); en vial el filtro sigue idéntico.

---
## DIFF EXACTO (aplicar sólo tras OK)

Archivo: search.py  (bloque L3984-3989)

ANTES:
```python
        chunks_finales = [
            item for item in chunks_finales
            if item.get("_inyectado_keyword")
            or item.get("rerank_score", "") == ""
            or float(item.get("rerank_score", 1)) > 0.0
        ]
```

DESPUÉS:
```python
        # FIX #27 (2026-08-11): en ESCUDO la membresia del pool la fija el RRF
        # determinista (top-8); Haiku SOLO reordena, no elimina. Sin este gate,
        # un rerank_score=0/10 de Haiku sobre una ley experta la borraba y el pool
        # colapsaba a las 2 tesis reservadas -> Sonnet declinaba (bug del demo).
        # Alinea con el fix de determinismo 2026-08-03 (AGENTS.md regla 1).
        # Vial conserva el filtro (carril con evaluador y semantica de sancion propia).
        chunks_finales = [
            item for item in chunks_finales
            if _es_escudo
            or item.get("_inyectado_keyword")
            or item.get("rerank_score", "") == ""
            or float(item.get("rerank_score", 1)) > 0.0
        ]
```

Único cambio: se antepone `_es_escudo or` a la comprensión. `_es_escudo` ya está en
scope (definido en L3655). Cero líneas nuevas de lógica de control, cero cambios de firma.

---
## POR QUÉ ESTA OPCIÓN (A) Y NO LA (B)

- Opción A (elegida): gatear todo el filtro a `not _es_escudo`. Más limpia y coincide
  exactamente con la doctrina de determinismo del escudo: "la membresía la fija el RRF".
- Opción B (descartada): preservar sólo `tipo != tesis` en escudo. Más quirúrgica pero
  redundante: en escudo la membresía ya la fijó el RRF, así que preservar todo es correcto
  y no introduce una segunda regla que mantener.

---
## VALIDACIÓN OBLIGATORIA ANTES DE COMMIT (orden)

1. $0 no-regresión path normal:
   `./venv/bin/python scripts/_diag_colapso_tesis.py`
   DEBE seguir dando 8 ley + 2 tesis (el path $0 no cambia; el gate sólo afecta cuando
   hay rerank_score reales).

2. $0 CRÍTICO — reproducción de producción con scores simulados:
   `./venv/bin/python scripts/_probe_sim_rerank_cero.py`
   ANTES del fix: ley=0 tesis=2 (COLAPSO) en las 4 queries FISCAL.
   DESPUÉS del fix: ley>=4 (la ley sobrevive aunque Haiku la puntúe 0).
   Este es el probe que cierra el agujero metodológico (playbook L552-555).

3. $0 gate vial: confirmar que vial pasa por el filtro viejo (default del flag):
   `grep -n "if _es_escudo" search.py` + revisar que vial NO está en CORPUS_ESCUDO_LEGAL.
   CORPUS_ESCUDO_LEGAL = {CONSUMIDOR, LABORAL, FISCAL-SAT, COMEX} → vial NUNCA gatea.
   Como el cambio NO toca el carril vial (gated por `_es_escudo`, que es False para vial),
   por AGENTS.md regla 1 NO es obligatorio el harness vial 12/12. Basta el gate $0.

4. PAGADO (pedir OK aparte, ~$0.10-0.20): re-correr 2-3 queries FISCAL del log con key
   real vía Streamlit o script; el generador debe recibir ~10 chunks (no 2) y Sonnet
   debe RESPONDER citando ley (CFF/LISR/LIVA), no declinar.

---
## RIESGO / ALCANCE

- Toca 1 línea en un bloque gated por `_es_escudo`. Vial byte-idéntico.
- COMEX también es escudo → el fix también lo desmutila, pero como COMEX está en pausa
  no lo validamos ahora; no hay riesgo porque el cambio no lo empeora (hoy declina; con
  el fix recibirá más ley, en el peor caso igual declina por falta de cobertura TIGIE).
- No cambia latencia (el filtro corre igual, sólo deja pasar más chunks al generador;
  MAX_CHUNKS_LLM=8 sigue acotando el tope).

---
## PENDIENTE TRAS APLICAR
- Registrar resultado real (verbatim) en docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md, cerrando #27.
- Paso 3 (después): clasificar declines del log en tipo A (recuperables por este fix) vs
  tipo B (falta de cobertura de corpus), para medir cuánto sube la tasa de respuesta real.

---
## EVIDENCIA DE PROBES (verbatim, $0, key="") — 2026-08-11

COMANDO 1 (colapso reproducido a $0, SIN fix):
  ./venv/bin/python scripts/_probe_sim_rerank_cero.py
SALIDA:
  [FISCAL-SAT] cuales son las obligaciones del regimen simplificado de co
     chunks al generador: 2  ->  ley=0  tesis=2   [COLAPSO (declina)]
  [FISCAL-SAT] Estoy redactando un amparo indirecto contra un embargo pre
     chunks al generador: 2  ->  ley=0  tesis=2   [COLAPSO (declina)]
  [FISCAL-SAT] restriccion temporal de Certificados de Sello Digital plaz
     chunks al generador: 2  ->  ley=0  tesis=2   [COLAPSO (declina)]
  [FISCAL-SAT] cuales son las obligaciones de los resico con base a la le
     chunks al generador: 2  ->  ley=0  tesis=2   [COLAPSO (declina)]

COMANDO 2 (fix #27 simulado en memoria, gate escudo):
  ./venv/bin/python scripts/_probe_sim_rerank_cero.py --simular-fix
SALIDA:
  [FISCAL-SAT] cuales son las obligaciones del regimen simplificado de co
     chunks al generador: 10  ->  ley=8  tesis=2   [sano]
  [FISCAL-SAT] Estoy redactando un amparo indirecto contra un embargo pre
     chunks al generador: 10  ->  ley=8  tesis=2   [sano]
  [FISCAL-SAT] restriccion temporal de Certificados de Sello Digital plaz
     chunks al generador: 10  ->  ley=8  tesis=2   [sano]
  [FISCAL-SAT] cuales son las obligaciones de los resico con base a la le
     chunks al generador: 10  ->  ley=8  tesis=2   [sano]

CRUCE CON LOG DE PRODUCCION (logs/consultas_legal.jsonl): las mismas queries FISCAL
llegaron al generador con n=2 (0-ley + 2-tesis) y Sonnet declinó. El COMANDO 1 reproduce
ese estado a $0; el COMANDO 2 muestra que el gate lo revierte a 8-ley + 2-tesis.
Nota: el COMANDO 2 es una SIMULACION en memoria del gate (no toca search.py). La prueba
pagada con Haiku real (validación #4) sigue pendiente de tu OK para confirmar e2e.
