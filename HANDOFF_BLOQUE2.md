# HANDOFF — Paso Cero (Guardrails de dominio + arranque Bloque 3)
Fecha: jun 2026.  LEER ESTO PRIMERO. No re-diagnosticar lo ya cerrado.

═══════════════════════════════════════════════════════════════
## START HERE (estado al abrir sesion)
═══════════════════════════════════════════════════════════════
- BLOQUE 2 (Guardrails / cross-check de dominio): CERRADO ✅. Q1, Q4, Q7 -> grounded=True.
  Verificado a $0 (key vacia, cero llamadas pagadas). NO volver a tocar ni re-verificar
  salvo regresion. Detalle completo abajo en "BLOQUE 2 (CERRADO)".
- SIGUIENTE TRABAJO: BLOQUE 3 — Retrieval fino / presupuesto-de-chunks. Ver
  "BLOQUE 3 (POR HACER)" abajo. Empezar ahi directamente.

## REGLA DE PRESUPUESTO (critica — leer siempre)
- Lo unico que gasta es CADA TURNO del agente dev en Opus (~$1.6 input/turno, ~110k tok).
  El flujo del abogado y TODOS los probes locales cuestan $0.
- Comprimir el trabajo en bloques de execute_code (aplicar codigo + correr probes en UN
  solo bloque) para minimizar turnos. Aplicar codigo = $0; solo evals Sonnet/Haiku con key
  REAL cuestan. No correr evals pagados sin que el usuario lo pida.
- Sugerencia abierta: bajar el modelo dev de Opus a Sonnet para estirar credito.

═══════════════════════════════════════════════════════════════
## BLOQUE 2 (CERRADO) — guardrail de dominio. Evidencia por probes $0. NO repetir.
═══════════════════════════════════════════════════════════════
Diagnostico (cerrado):
Q1 (animales entre piernas, Art.38 II c) y Q4 (celular en monopatin no motorizado, Art.38 I d)
eran EL MISMO bug: falso positivo del cross-check de dominio (PROP 3, search.py ~3890,
metodo=heuristica_local_dominio -> bloquear). Vetaba respuestas CORRECTAS.
Causa raiz: Art.38 no estaba en ninguna categoria de
07-index/embeddings/rag_config.json::categoria_articulos.
 - Q4: detecta categoria "celular" -> dominio {11}; respuesta cita 38 -> "fuera de dominio"
   -> SOSPECHA -> bloquea.  FIX = datos (Opcion A).
 - Q1: no detecta categoria; _extraer_articulos_de_query_original saca ruido {51,70,60} de
   palabras incidentales -> "dominio" que excluye al 38 -> misma SOSPECHA. FIX = core (Opcion B).
Q7 (zona escolar 20 + >40% + fotomulta, Art.9 V/VII): el guardrail YA permite (grounded=True).
NO es bug de guardrail. Riesgo residual = presupuesto-de-chunks -> BLOQUE 3.

FIXES APLICADOS (ambos en disco, reversibles):
[A] DATOS — 07-index/embeddings/rag_config.json::categoria_articulos: +"38" en
    celular, motocicleta, cinturon, menores.  Backup: <mismo>.bak
[B] CORE — search.py, region cross-check de dominio PROP 3 (~3888 / ~3904):
    (1) tras `_ARTS_SANCION_GENERICOS = {...}` se agrego:
            _ARTS_DEBERES_CONDUCTOR = {"38"}
    (2) `_fuera = _arts_infraccion_resp - _arts_esperados - arts_garantizados`
        paso a `... - _ARTS_DEBERES_CONDUCTOR`
    Efecto: Art.38 (deberes del conductor) nunca se marca "fuera de dominio" -> mata el
    falso positivo de Q1. Riesgo bajo: una cita 38 fabricada la siguen filtrando
    par_verificado y verificador_grounding.  Backup: search.py.bak

VERIFICACION ($0, unica necesaria; re-correr solo si se sospecha regresion):
    cd /home/leoncio13_/code/paso-cero
    ANTHROPIC_API_KEY= OPENAI_API_KEY= ./venv/bin/python tests/_probe_bloque2_e2e.py
    -> esperar grounded=True en Q1, Q4, Q7.
Probes de regresion ($0, reutilizables): tests/_probe_bloque2{,_e2e,_retrieval,_dominio}.py
PITFALL detectado: si el probe sale VACIO (p.ej. comando mal armado, sin ./venv/bin/python),
NO interpretar como regresion ni revertir. Guard: solo evaluar resultado si la salida
contiene "grounded=". Usar siempre `./venv/bin/python tests/...` con keys vacias.

═══════════════════════════════════════════════════════════════
## BLOQUE 3 (POR HACER) — Retrieval fino / presupuesto-de-chunks
═══════════════════════════════════════════════════════════════
Objetivo: que los chunks DECISIVOS de baja superposicion lexica no se caigan del contexto
cuando el router agrega muchos articulos (problema de "presupuesto de chunks" / corte por Top-K).

Hipotesis de arranque (heredada de Bloque 2, NO re-derivar):
- Caso testigo Q7: el chunk con ">40% de la velocidad maxima... sancion especial... seis puntos"
  (Art.9 VII) tiene bajo solape lexico con la query. Hoy llega gratis al pool por BM25 (pos 2),
  pero el riesgo es que en prod, con el router agregando muchos articulos, ese chunk quede
  fuera del Top-K/reranker pool y la respuesta pierda la sancion especial.
- Parametros relevantes (de memoria del proyecto): Top-K=12, reranker pool=25.
  Pipeline en search.py: Step-Back QE (Haiku) -> doble FAISS+BM25 -> RRF ponderado (BM25x2)
  -> Reranker (Haiku batch) -> Sufficiency Evaluator (Haiku) -> Agentic Loop -> Sonnet.
  Entry point: buscar_con_evaluacion().

Plan sugerido (empezar a $0):
1. Escribir/usar un probe $0 que mida, para Q7 (y 2-3 queries multi-articulo), la POSICION del
   chunk decisivo en: (a) pool BM25, (b) pool FAISS, (c) post-RRF, (d) post-reranker, (e) si
   sobrevive al corte Top-K. Sin pagar: usar metadata.json + ranking local, key vacia.
   Reutilizar patron de scripts/probe_retrieval_rank.py si existe.
2. Identificar en que etapa se cae el chunk decisivo bajo carga (muchos arts del router).
3. Proponer fix GLOBAL (no por-query): p.ej. garantizar un cupo minimo para chunks de
   articulos "garantizados/decisivos", o subir pool del reranker, o boost RRF para chunks
   con senal de sancion. Presentar impacto+riesgo y ESPERAR aprobacion antes de tocar core.
4. Verificar con el probe $0. Evals pagados Sonnet SOLO si el usuario lo pide.

REGLA DURA: no cambiar core .py sin aprobacion del usuario — presentar impacto+riesgos y esperar.

═══════════════════════════════════════════════════════════════
## BACKUPS
═══════════════════════════════════════════════════════════════
07-index/embeddings/rag_config.json.bak
search.py.bak
(restaurar con: cp -f <archivo>.bak <archivo>)
