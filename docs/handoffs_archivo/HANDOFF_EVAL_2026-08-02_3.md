# HANDOFF_EVAL_2026-08-02_3 — FIX-1 aplicado + diagnóstico ranking (todo $0)

Fecha: 2 agosto 2026
Handoff anterior: HANDOFF_EVAL_2026-08-02_2.md
Estado gasto: $0 en esta sesión. NO se corrió eval pagado (falta OK explícito del dev).
search.py: INTOCADO (verificado con git status: solo cambió scripts/_eval_fiscal_comex_2aug.py).

---

## 1. FIX-1 APLICADO ($0) — meta_loop en el eval script

scripts/_eval_fiscal_comex_2aug.py líneas 304-309: se agregó `meta_loop=meta` a
generar_respuesta. py_compile OK.

Confirmado leyendo search.py línea 3684-3699: el `meta` que retorna
buscar_con_evaluacion YA trae `"ciudad": filtro_ciudad`. Por tanto pasar meta_loop=meta
activa correctamente `_es_escudo` en generar_respuesta (línea 4028-4033) y el guardrail
usa SYSTEM_PROMPT_ESCUDO en vez del vial. Esto elimina el texto "Reglamento de Tránsito"
en los declives de COMEX/FISCAL en el eval.

Efecto esperado: C3 y C5 (docs correctos ya llegaban al pool) deben contestar bien.

## 2. CORRECCIÓN AL HANDOFF_2 — NO hay corpus gap en los artículos "ausentes"

El HANDOFF_2 decía que Art.190 LISR estaba ausente y sugería reindexar. FALSO.
Diagnóstico $0 (scripts/_diag_handoff2.py y _diag_handoff2b.py) confirma que TODO está
en el corpus:

  FISCAL-SAT (21141 chunks):
    - Art.140 LISR: 24 chunks mencionan el artículo (campo articulo='140.')
    - Art.155 CFF:  6 chunks (campo articulo='155'/'155.')
    - Art.190 LISR: 12 chunks (Ley_ISR + Reglamento_LISR, campo articulo='190.')
    - Reglamento_LISR SÍ está indexado (699 chunks)
  COMEX (19003 chunks):
    - RGCE_2026: 438 chunks contienen tokens A1/V1/IMMEX/transferencia virtual

NO reindexar. El problema NO es "falta el documento".

## 3. CAUSA REAL DE F1/F6/F7/F8/C2/C4 — RANKING, no corpus

Docs gigantes inundan el pool y desplazan el artículo exacto fuera del top-12:
  FISCAL: RMF_2026 = 9608 chunks, LFD = 4058, CFF = 2455
  COMEX:  RMF_2026 = 2596, LFD = 2168, Anexo1 = 2022, RGCE = 1632

El artículo objetivo existe pero queda >top-12 tras RRF+reranker.

Nota de formato: el campo `articulo` usa punto final inconsistente ('140.' vs '140').
Cualquier lógica de boost por número de artículo debe normalizar quitando el punto.

## 4. PROPUESTA DE FIX DE RANKING ($0 de código, requiere harness $0.48 antes de commit)

Objetivo: cuando el query menciona un número de artículo explícito o el step-back lo
infiere, garantizar que ese chunk suba al top-12 (seed determinista, patrón ya usado en
carril vial vía _arts_semilla_directa, HOY desactivado para escudo en líneas 3310-3313).

Opción A (mínima, preferida): en carril escudo, permitir semillas por número de artículo
SIN los mapas viales CDMX. Es decir, usar _extraer_articulos_de_query sobre el query pero
resolviéndolos contra el índice de la rama (FISCAL/COMEX), no contra _ARTS_PRIORITARIOS
vial. Inyectar esos chunks al pool antes del reranker (garantía de presencia, el reranker
decide orden final).

Opción B: subir top_k de 12 a 15 solo para escudo. Barato pero no garantiza el artículo.

REGLA AGENTS.md: tocar search.py exige tests/harness_produccion.py --si VERDE antes del
commit ($0.48). No romper carril vial. Pedir OK antes.

## 5. SIGUIENTE PASO (pedir OK — GASTA)

Recomendación de secuencia mínima-gasto para NO entrar en loop:
  1. Implementar Opción A en search.py ($0 código).
  2. UNA corrida: harness vial ($0.48) para no-regresión + eval 16q ($0.28) = ~$0.76 total,
     que valida FIX-1 + ranking de una sola vez. (Evita pagar el eval dos veces.)

Alternativa si solo se quiere confirmar FIX-1 ya: eval 16q solo (~$0.28) sin tocar código.

## 6. ARCHIVOS DE ESTA SESIÓN
  - scripts/_eval_fiscal_comex_2aug.py  (FIX-1 aplicado)
  - scripts/_diag_handoff2.py           (diag $0, docs+articulos por rama)
  - scripts/_diag_handoff2b.py          (diag $0, artículos en TEXTO no solo campo)
  - HANDOFF_EVAL_2026-08-02_3.md        (este)
