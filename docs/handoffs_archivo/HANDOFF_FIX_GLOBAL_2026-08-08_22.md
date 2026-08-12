# HANDOFF_FIX_GLOBAL_2026-08-08_22 — NIVEL 0 CERRADO (banco de slang + harness recall@12 $0). Baseline = 0/14. Arrancar en NIVEL 1: re-chunk con herencia jerárquica.

> Para retomar: sesión NUEVA y di **"lee HANDOFF_FIX_GLOBAL_2026-08-08_22"**.
> Autocontenido. Sucede a HANDOFF_DIAGNOSTICO_2026-08-07_21 (diagnóstico raíz) y a
> HANDOFF_FIX_GLOBAL_2026-08-07_20 (defectos A/B de generación).
> NUMERACIÓN: la cadena reciente comparte UN contador con prefijo temático (EVAL 1-15 →
> AUDITORIA 16 → FIX_GLOBAL 17-20 → DIAGNOSTICO 21 → **este 22**). Es #22 en ESE contador; NO
> confundir con la serie plana antigua `HANDOFF_YYYY-MM-DD_N` que llegó a 97 el 2026-08-02 (esa
> quedó obsoleta). En el hilo activo, este 22 manda (AGENTS.md §2).

---

## 0. LEE ESTO PRIMERO (reglas de la casa)
- **$0 primero (AGENTS.md §3):** TODA esta sesión fue $0 (retrieval con `api_key=""`, lectura de
  metadata.json local). CERO gasto de API. CERO código de producción tocado.
- **Estado del workspace:** search.py / app.py / índices / metadata.json **intactos, byte-idénticos**
  a como estaban. Esta sesión SOLO agregó 3 archivos nuevos en `tests/` (banco, harness, snapshot).
  Los `M` que muestra `git status` en search.py/app.py/07-index son DATA + edits PRE-EXISTENTES de
  sesiones anteriores (semanas de árbol sucio, ver skill paso-cero-platform "commit minefield") —
  NO son de esta sesión. NUNCA `git add -A`.
- **NO guardar en memoria** (llena 99%).
- **Sonnet intocable. NO reindexar sin OK explícito** (reindex GASTA cómputo local).
- **AGENTS.md §6 (evidencia verbatim):** los números de abajo salen de corridas reales; comando +
  salida verbatim en §6.

---

## 1. QUÉ SE HIZO ESTA SESIÓN — NIVEL 0 del handoff #21 (el instrumento de medición)
El usuario tiene demo HOY. Decidió (con los riesgos claros) NO aplicar curita para la demo y arrancar
directo por el NIVEL 0 del plan del #21: **construir el banco de slang por rama + el harness recall@12
$0**. Es el INSTRUMENTO que prueba, con un número defendible, si un fix es GLOBAL (no por fe). No
arregla nada todavía — mide.

### 1.1 Artefactos creados (los 3 únicos archivos nuevos, en `tests/`)
- **`tests/banco_slang.json`** — 14 consultas en slang de abogado: FISCAL-SAT 7, COMEX 2, LABORAL 3,
  CONSUMIDOR 2. Cada entrada: `{slang, gold_doc, concepto, huellas[]}`.
  **DECISIÓN DE DISEÑO CLAVE (no la rompas):** el gold se ancla en **HUELLAS DE TEXTO** (frases del
  CUERPO del artículo correcto), NO en el label `articulo`. Porque ese campo es RALO e INESTABLE
  (COMEX Ley_Aduanera solo tiene 19 arts poblados, con puntos "153.", le faltan 36/119/150/151) y
  además CAMBIARÁ tras el re-chunk. La huella de texto es metadata-independiente → el recall es
  comparable ANTES y DESPUÉS del fix. Cada huella fue validada $0 a que resuelve específicamente al
  `gold_doc` (≤ pocos chunks, todos en el doc correcto).
- **`tests/harness_slang_recall.py`** — corre
  `buscar_con_evaluacion(q, top_k=12, filtro_ciudad=RAMA, api_key="")` (camino determinista, $0, NO
  Sonnet/Haiku). HIT = algún chunk del top-12 es del `gold_doc` Y su `texto` (norm NFKD sin acentos)
  contiene alguna huella. Correr:
  `ANTHROPIC_API_KEY="" venv/bin/python tests/harness_slang_recall.py --tag <nombre>`
  → imprime recall por rama + global y guarda `tests/_recall_<tag>.json`.
- **`tests/_recall_baseline.json`** — snapshot del baseline (0/14).

### 1.2 Detalle interno (para extender el banco): item shape del retrieval
`buscar_con_evaluacion(...)` devuelve `chunks` = lista de `{"rank","score","chunk":reg,"_cruzado_desde",
"_cruzado_art"}`. El reg real está en `item["chunk"]` (el harness ya lo maneja con `chunk_reg()`).
`reg` tiene `documento/articulo/texto/num_chunk/...`. Para agregar consultas: mismo JSON, y preferir
huellas con ≤6 chunks totales en la rama (específicas). Validador de huellas: ver §6.3.

---

## 2. RESULTADO — BASELINE recall@12 ANTES DEL FIX = **0/14 (0.0%)**
```
FISCAL-SAT   recall@12 = 0/7   (0.0%)
COMEX        recall@12 = 0/2   (0.0%)
LABORAL      recall@12 = 0/3   (0.0%)
CONSUMIDOR   recall@12 = 0/2   (0.0%)
GLOBAL       recall@12 = 0/14  (0.0%)
```
**CERO en las 4 ramas.** Confirma empíricamente la tesis central del #21: la ceguera NO es de fiscal,
es GLOBAL. El retrieval trae boilerplate adyacente (art 4/36/109 de LEYES EQUIVOCADAS) que empata por
token; el articulado gold nunca sube al top-12.

**Dato que valida la cadena causal completa:** en la query RESICO, la TESIS correcta (P./J. 58/2026)
SÍ aparece en la posición #10 del pool — pero el **113-G de la Ley_ISR es invisible**. Exactamente lo
que predijo el #21 (§2.2): el chunk de ley perdió su identidad temática al trocearse.

**El harness NO tiene bug de "siempre-MISS" (verificado):** se instrumentó una query con el gold en el
top y se confirmó que la huella genuinamente NO está en el texto recuperado (el gold no entra, no es
que el matcher falle). El 0/14 es real. Evidencia en §6.

---

## 3. PRÓXIMO PASO — NIVEL 1: re-chunk con herencia jerárquica por POSICIÓN (EL FIX GLOBAL REAL)
Arrancar la siguiente sesión AQUÍ. Es el fix del #21 §4. Resumen operativo:

**Qué es:** barrido LINEAL POR DOCUMENTO manteniendo una PILA de encabezados
(Título→Capítulo→Sección→Artículo). La posición ya está guardada en cada chunk (`num_chunk` ordinal +
`offset_inicio/fin`). Cuando aparece "SECCIÓN IV — Del Régimen Simplificado de Confianza" entra a la
pila; los chunks siguientes HEREDAN ese linaje hasta la siguiente sección. El linaje va a
`contexto_global` (que se embebe) Y antepuesto al `texto` → el embedding y BM25 del chunk contienen
"Régimen Simplificado de Confianza" aunque el párrafo hable de tasas.

**Propiedades:** determinista, **$0 de API** (no llama LLM, re-trocea leyendo estructura),
por-documento → escala igual con 2k o 2M chunks. **Cuesta:** (a) reindex/embeddings (cómputo local,
PEDIR OK), (b) el trabajo serio = enseñar al parser a reconocer los encabezados estructurales de cada
TIPO de doc (ley federal ≠ reglamento ≠ NOM).

**Prueba de concepto $0 ya verificada (#21 §7.7):** ordenando Ley_ISR por `num_chunk`, el chunk ciego
113-G (num_chunk 899) tiene su encabezado de Sección a solo 3 chunks hacia atrás en el MISMO doc.

**MÉTODO OBLIGATORIO (barato → caro):**
1. Escribir el enriquecedor jerárquico y probarlo EN MEMORIA sobre 1 documento (Ley_ISR) a $0: generar
   el `contexto_global` heredado para los chunks 113-E..I y confirmar que ahora contienen "Régimen
   Simplificado de Confianza".
2. Re-embeber SOLO ese doc en un índice de PRUEBA (no tocar prod) y re-correr el harness Nivel 0
   filtrado a las queries RESICO → debe pasar de 0 a HIT. Si sube → ROI probado.
3. Recién entonces (PEDIR OK) reindexar la rama. Enriquecedor actual a reemplazar:
   `enriquecedor_contextual.py` + fase de chunking en `pipeline.py` (fase 5, 4-caminos).
   OJO reindex borra+reconstruye la rama (memoria: riesgo perder docs) → preferir approach que
   preserve el corpus; ver skill.

**Regla de oro:** un fix es "global" solo si sube el recall del BANCO COMPLETO (re-correr harness),
no de una query.

---

## 4. NIVELES PENDIENTES (del plan #21, tras el Nivel 1)
- **NIVEL 2** — poblar `precepto_interpretado` en las 3,071 tesis (regex $0 sobre rubro) + guardrail
  clave-aware permit-only. Validar hipótesis EN MEMORIA antes de reindexar (#21 §5.3).
- **NIVEL 3 (curita, $0, opcional)** — prohibir en el prompt del generador afirmar "no existe / no está
  indexado"; decir "no lo encontré en esta consulta". Ataca el daño reputacional ("el MVP MINTIÓ") sin
  esperar al Nivel 1. Toca SYSTEM_PROMPT compartido → si se aplica, validar no-regresión vial por
  alcance (AGENTS.md §1). **El usuario declinó aplicarla para la demo de hoy.**
- **DESCARTADOS:** HyPE (hereda la ceguera; cobertura 3.2%, 1 de 17 ramas) y diccionario de acrónimos
  (no escala). Ver #21 §3.

---

## 5. ARCHIVOS / RUTAS CLAVE
- Banco: `tests/banco_slang.json` (14 items, 4 ramas). Harness: `tests/harness_slang_recall.py`.
  Snapshot baseline: `tests/_recall_baseline.json`.
- Diagnóstico raíz completo: `HANDOFF_DIAGNOSTICO_2026-08-07_21` (raíz del repo).
- Skill fichada esta sesión: `paso-cero-platform` → sección "NIVEL 0 YA CONSTRUIDO" (banco+harness+
  baseline documentados) y `references/corpus-blindness-hierarchical-chunking.md` (cadena causal + fix).
- Enriquecedor a reemplazar (Nivel 1): `enriquecedor_contextual.py` + `pipeline.py` fase 5.
- Metadata por rama: `07-index/<RAMA>/metadata.json`. Ramas con corpus: FISCAL-SAT (21141), COMEX
  (19264), LABORAL (4604), CONSUMIDOR (4510).

---

## 6. EVIDENCIA DE PROBES (verbatim) — todos $0, reproducibles
Todos con el venv del proyecto desde la raíz: `cd /home/leoncio13_/code/paso-cero`.

### 6.1 Baseline recall@12 (comando + salida verbatim)
Comando:
```
ANTHROPIC_API_KEY="" venv/bin/python tests/harness_slang_recall.py --tag baseline
```
Salida (cola):
```
  FISCAL-SAT   recall@12 = 0/7  (  0.0%)
  COMEX        recall@12 = 0/2  (  0.0%)
  LABORAL      recall@12 = 0/3  (  0.0%)
  CONSUMIDOR   recall@12 = 0/2  (  0.0%)
------------------------------------------------------------------------------
  GLOBAL       recall@12 = 0/14  (  0.0%)
snapshot guardado: /home/leoncio13_/code/paso-cero/tests/_recall_baseline.json
```

### 6.2 Harness NO es falso-0 (query con gold en el pool, RESICO): verbatim de una corrida de debug
```
Q: cuales son las obligaciones de los resico | n=10 | item0 keys: ['rank','score','chunk','_cruzado_desde','_cruzado_art']
  ... 113-G de Ley_ISR AUSENTE del top-12 ...
  10 P./J. 58/2026 (12a.)  RUBRO: RÉGIMEN SIMPLIFICADO DE CONFIANZA PARA PERSONAS FÍSICAS ...
```
(la tesis correcta entra en #10; el articulado de la ley no → confirma ceguera, no bug del harness.)

### 6.3 Integridad del instrumento (verificador ad-hoc $0, ya limpiado)
Se corrió `/tmp/hermes-verify-slang.py` (borrado tras usarse). Validó: JSON parsea (14 items, 4 campos
c/u); las 15 huellas resuelven ESPECÍFICAMENTE a su `gold_doc` contra los 07-index reales (ninguna
ausente/ambigua); harness compila (AST) y fuerza `api_key=""`; snapshot global 0/14 == nº items.
Salida verbatim:
```
============================================================
items banco: 14 | baseline snapshot global: 0/14
huellas validadas contra 07-index de 4 ramas
TODO VERDE — banco+harness integros, huellas especificas, snapshot coherente, scratch limpio
============================================================
exit=0
```

---

## 7. SÍNTESIS EN UNA FRASE
El instrumento de medición del #21 (Nivel 0) YA EXISTE y funciona: banco de slang por rama + harness
recall@12 $0. Baseline = **0/14, cero en las 4 ramas** → la ceguera por chunking-sin-herencia es
GLOBAL, confirmado con número. Siguiente sesión: arrancar NIVEL 1 (re-chunk con herencia jerárquica por
posición), probar en memoria sobre Ley_ISR/RESICO, y solo con OK reindexar. Re-correr el harness para
probar que el recall sube en el banco COMPLETO.
