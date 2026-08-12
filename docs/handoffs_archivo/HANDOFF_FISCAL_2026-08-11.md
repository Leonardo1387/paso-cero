# HANDOFF FISCAL — FIX #27 APLICADO (necesario, NO suficiente) + BUG REAL DESTAPADO: RANKING

Fecha: 2026-08-11
Track: RETRIEVAL escudo · rama FISCAL-SAT
Modelo requerido: Sonnet (código + probes). Batería pagada ya corrida (~$0.11).
Proyecto: ~/code/paso-cero · venv en ./venv · salida español
Precede a: integración de LABORAL (BLOQUEADA hasta que FISCAL dé 6-7/7 verde).

═══════════════════════════════════════════════════════════════════════════════
## 0. TL;DR — QUÉ PASÓ EN ESTA SESIÓN
═══════════════════════════════════════════════════════════════════════════════

1. Se APLICÓ el fix #27 a search.py (L3984, gate `_es_escudo or` en el filtro
   rerank_score>0). El fix es CORRECTO y está montado en el path de Streamlit.
2. RESULTADO: el pool YA NO colapsa. Antes producción entregaba 2 chunks (0 ley +
   2 tesis) → declinaba. AHORA entrega 10 chunks (8 ley + 2 tesis) SIEMPRE. Bug #27
   MUERTO. Verificado e2e pagado.
3. PERO la batería pagada FISCAL dio 1/7 RESPONDE (6/7 declinan). Sonnet declina
   AUNQUE recibe 8 chunks-ley. → El #27 era necesario pero NO era el "fix real".
4. CAUSA RAÍZ REAL (destapada al quitar el colapso): **el retrieval trae la LEY
   EQUIVOCADA**. Los artículos correctos SÍ están indexados, pero el ranking sube
   artículos genéricos de número bajo (art 3, 4, 12, 14, 15) de muchas leyes
   fiscales en lugar de los semánticamente relevantes. Sonnet declina CON RAZÓN:
   le llega art 3 del Reglamento LIVA cuando se preguntó por el RESICO.
5. Es el segundo fenómeno que el dueño intuía desde el inicio: "llegan bien al
   retrieval y aún así no contesta". CONFIRMADO. No es cobertura, es RANKING.

VEREDICTO: ROJO (1/7). NO integrar LABORAL todavía. Falta el fix de ranking.

═══════════════════════════════════════════════════════════════════════════════
## 1. EVIDENCIA DE PROBES (verbatim) — regla dura AGENTS.md #6
═══════════════════════════════════════════════════════════════════════════════

### 1.1 Fix #27 aplicado — no-regresión path $0 (VERDE)
COMANDO: ./venv/bin/python scripts/_diag_colapso_tesis.py
SALIDA (extracto):
  [FISCAL-SAT] cuales son las obligaciones del regimen simplificado de conf
     chunks al generador (probe $0, key=''): 10  ->  ley=8  tesis=2
  [FISCAL-SAT] Estoy redactando un amparo indirecto contra un embargo preca
     chunks al generador (probe $0, key=''): 10  ->  ley=8  tesis=2
  [FISCAL-SAT] restriccion temporal de Certificados de Sello Digital plazo
     chunks al generador (probe $0, key=''): 10  ->  ley=8  tesis=2

### 1.2 Probe simulación colapso $0 (antes/después del gate) — VERDE
COMANDO: ./venv/bin/python scripts/_probe_sim_rerank_cero.py            (SIN fix simulado)
  -> ley=0 tesis=2 x4  [COLAPSO reproducido a $0]
COMANDO: ./venv/bin/python scripts/_probe_sim_rerank_cero.py --simular-fix
  -> ley=8 tesis=2 x4  [gate desmutila]

### 1.3 Batería PAGADA FISCAL e2e (path Streamlit real) — ROJO 1/7
COMANDO: ./venv/bin/python scripts/_verif_fix27_fiscal_pagado.py   (~$0.11, 7 queries)
SALIDA:
  [1] DECLINA  n=10 ley=8 tes=2  60.0s  cuales son las obligaciones del regimen simplificado
  [2] DECLINA  n=10 ley=8 tes=2  12.5s  Estoy redactando un amparo indirecto contra un embar
  [3] DECLINA  n=10 ley=8 tes=2  11.8s  restriccion temporal de Certificados de Sello Digita
  [4] DECLINA  n=10 ley=8 tes=2  13.1s  cuales son las obligaciones de los resico con base a
  [5] RESPONDE n=10 ley=8 tes=2  13.0s  Estoy preparando un recurso de revocacion por un cre
  [6] DECLINA  n=10 ley=8 tes=2  11.4s  plazos para interponer el juicio de nulidad ante el
  [7] DECLINA  n=10 ley=8 tes=2  12.6s  que requisitos exige el CFF para la devolucion de sa
  RESULTADO FISCAL: 1/7 RESPONDEN
Observación clave: TODAS entregan n=10 (8 ley+2 tesis). El colapso #27 está resuelto;
el problema restante es 100% qué ley se recupera.

### 1.4 Prueba de que es RANKING y no cobertura ($0, inspección de índice) — DECISIVA
Los artículos que DEBERÍAN responder SÍ están indexados en 07-index/FISCAL-SAT/
(21,141 registros, 12 documentos):
  Ley_ISR art 113-E (RESICO):     PRESENTE
  Ley_ISR art 113:                PRESENTE
  Codigo_Fiscal_Federacion 22:    PRESENTE   (devolución saldos a favor)
  Codigo_Fiscal_Federacion 17-H:  PRESENTE   (CSD)
  Ley_ISR art 206:                PRESENTE
Pero el retrieval de esas queries trajo (log producción, hoy):
  RESICO         -> Reglamento_LIVA a3, LFD a3, Ley_IVA a14, CFF a4, Reg_LISR a3, Ley_ISR a4 ...
  juicio nulidad -> Reg_LISR a14, LFD a14, CFF a15, Reg_LIVA a14, Ley_del_SAT a15 ...
  devolución IVA -> Ley_IVA a4, Reg_LIVA a12, Ley_IEPS a12, LFD a12, Reg_CFF a12 ...
Patrón: artículos de número BAJO (3,4,12,14,15) repetidos across muchas leyes.
NUNCA aparece Ley_ISR 113-E ni CFF 22 pese a estar indexados. → RANKING ROTO.

═══════════════════════════════════════════════════════════════════════════════
## 2. UBICACIÓN EXACTA DE LOGS PARA VERIFICAR EN PRODUCCIÓN (lo pidió el dueño)
═══════════════════════════════════════════════════════════════════════════════

STREAMLIT FISCAL (Escudo Legal) = app_legal.py  — puerto 8503
  Lanzado con: streamlit run app_legal.py --server.port 8503 --server.headless true
  (proceso vivo desde Aug10; TRAS aplicar el fix hay que REINICIARLO para que
   recargue search.py — ver §4).
  NOTA: app.py (puerto 8501) es el Streamlit VIAL, no toca FISCAL.

LOG DE CONSULTAS FISCAL (uno por query, JSON por línea):
  ~/code/paso-cero/logs/consultas_legal.jsonl
  Lo escribe app_legal.registrar_consulta() (app_legal.py L286-289, LOG_PATH L42).
  Campos por registro: ts, rama, query, respuesta, articulos_recuperados,
  documentos, chunks_ids, suficiente, bloqueado, iteraciones, costo_usd,
  latencia_*, modelo, veredicto (lo llena el revisor).
  Para auditar: filtrar por rama=="FISCAL-SAT" y ts>=fecha; ver si `respuesta`
  contiene marcas de decline ("me falta información", "no contienen", "prefiero
  no afirmar") y si `articulos_recuperados` trae los artículos correctos.

LOG DE AUDITORÍA RAG (interno de search.py, más técnico):
  ~/code/paso-cero/07-index/rag_audit_log.jsonl
  Lo escribe search._escribir_audit_log() (search.py L465-482, L4096). Rota solo.
  Útil para ver historial/iteraciones/método_eval del loop agéntico.

CÓMO VERIFICAR TRAS UN FIX (patrón):
  1. Reiniciar app_legal.py (8503) para recargar search.py.
  2. Correr las 7 queries (script scripts/_verif_fix27_fiscal_pagado.py, PAGADO ~$0.11,
     reusa el MISMO path del botón Streamlit y escribe al mismo log).
  3. Leer logs/consultas_legal.jsonl (últimos 7) → contar RESPONDE vs DECLINA.
  4. Meta: >=6/7 RESPONDE citando ley correcta → listos para LABORAL.

═══════════════════════════════════════════════════════════════════════════════
## 3. EL FIX REAL QUE FALTA — RANKING FISCAL (próxima tarea, empezar aquí)
═══════════════════════════════════════════════════════════════════════════════

HIPÓTESIS ORDENADAS (verificar $0 antes de tocar código, en este orden):

H1. QUERY EXPANSION / Step-Back degrada la query fiscal. El QE (Haiku Step-Back)
    puede estar abstrayendo "obligaciones del RESICO" → "obligaciones fiscales
    generales" → BM25/FAISS traen art 1-4 genéricos de toda ley fiscal. Revisar
    _traducir_query_a_juridico / query_juridica_loop para FISCAL. Probe $0: imprimir
    la query traducida vs cruda y ver cuál recupera Ley_ISR 113-E.

H2. BM25 domina con términos genéricos. "ley", "obligaciones", "artículo" hacen
    match en el encabezado de CADA artículo 1-4 de cada ley. El peso BM25×2 del RRF
    (ver USER PROFILE / search.py) puede estar premiando ruido léxico. Probe $0:
    correr solo-FAISS vs solo-BM25 vs RRF y comparar si FAISS solo trae 113-E.

H3. El artículo correcto se recupera pero el RERANKER determinista lo hunde. Con
    #27 ya no se elimina, pero el ORDEN sigue mandando qué 8 entran al top-8 por RRF.
    Si 113-E llega en posición 15 del pool, no entra. Probe $0: imprimir pool_ensamblado
    COMPLETO (pre-cap 35) y buscar en qué rank está Ley_ISR 113-E.

H4. Chunking: el RESICO (LISR 113-E..J) quedó en chunks cuyo embedding no matchea
    "obligaciones RESICO". Menos probable (art PRESENTE), pero verificar el texto
    del chunk 113-E.

ANDAMIAJE YA LISTO PARA EL DIAGNÓSTICO:
  scripts/_diag_colapso_tesis.py        — imprime qué llega al generador ($0)
  scripts/_probe_sim_rerank_cero.py     — simula scores Haiku ($0, con --simular-fix)
  Para H1-H3 crear scripts/_diag_ranking_fiscal.py: por cada query, imprimir
  (a) query cruda, (b) query traducida, (c) pool completo con rank+score+origen
  (faiss/bm25/rrf), (d) marcar dónde cae el artículo-objetivo esperado.
  Tabla de artículos-objetivo por query (para el probe):
    RESICO            -> Ley_ISR 113-E/F/G/H/I
    amparo embargo    -> CFF 40-A, 145, 156-Bis (embargo precautorio)
    CSD restricción   -> CFF 17-H, 17-H Bis
    recurso revoc.    -> CFF 116, 117, 121  (este RESPONDIÓ: buen control)
    juicio nulidad    -> LFPCA 13, 58-2 (¿LFPCA indexada? verificar — puede faltar)
    devolución IVA    -> CFF 22, 22-A, 22-D

⚠️ OJO COBERTURA PARCIAL: LFPCA (Ley Federal de Procedimiento Contencioso Admvo)
   NO aparece en la lista de 12 documentos de FISCAL-SAT. El "juicio de nulidad ante
   TFJA" vive ahí. Ese caso PUEDE ser tipo-B (cobertura) y no ranking. Separar en el
   diagnóstico: no todos los 6 declines son el mismo bug.

═══════════════════════════════════════════════════════════════════════════════
## 4. ESTADO DEL CÓDIGO / ARCHIVOS TOCADOS
═══════════════════════════════════════════════════════════════════════════════

APLICADO a search.py (L3984, verificado $0 no-regresión + e2e):
  filtro rerank_score>0 ahora gated: `if _es_escudo or item.get(...) or ...`
  Doc del fix con diff y rationale: scripts/FIX_27_PROPUESTO.md (marcar APLICADO).

CREADOS (todos $0 salvo el pagado):
  scripts/_probe_sim_rerank_cero.py        probe simulación colapso/gate ($0)
  scripts/_verif_fix27_fiscal_pagado.py    batería e2e FISCAL (PAGADO, reusa app_legal)
  scripts/FIX_27_PROPUESTO.md              doc del fix (con evidencia verbatim)
  HANDOFF_FISCAL_2026-08-11.md             este documento

PENDIENTE INMEDIATO (antes de dar por bueno el #27 en prod):
  - REINICIAR app_legal.py (puerto 8503): el proceso vivo cargó search.py PRE-fix.
      pkill -f "app_legal.py" ; luego relanzar el streamlit run de 8503.
  - Registrar en docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md: cerrar #27 como "necesario,
    no suficiente" y abrir entrada #28 = RANKING FISCAL (artículo equivocado).

═══════════════════════════════════════════════════════════════════════════════
## 5. ORDEN DE EJECUCIÓN (sesión siguiente)
═══════════════════════════════════════════════════════════════════════════════

1. Reiniciar app_legal.py 8503 (recargar search.py con #27).
2. Crear scripts/_diag_ranking_fiscal.py ($0) y correr H1→H3 con la tabla de
   artículos-objetivo. Identificar en qué punto se pierde el artículo correcto.
3. Aplicar el fix de ranking que el diagnóstico señale (QE / pesos RRF / cap pool).
   Validar $0 primero (el artículo-objetivo debe entrar al top-8).
4. Re-correr scripts/_verif_fix27_fiscal_pagado.py (PAGADO, pedir OK). Meta 6-7/7.
5. Si VERDE 6-7/7 → integrar LABORAL y probar FISCAL+LABORAL juntas.
   Si ROJO → siguiente hipótesis de ranking; NO avanzar a laboral.
6. Actualizar playbook (#28) + INVENTARIO_CORPUS_POR_FAISS si LFPCA falta y hay
   que indexarla.

FIN DEL HANDOFF. El colapso #27 está resuelto y verificado; el bloqueador ahora es
RANKING (artículo equivocado), no membresía del pool. LABORAL espera.
