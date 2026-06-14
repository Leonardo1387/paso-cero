# HANDOFF — Arreglos para dejar la app LISTA PARA PRODUCCIÓN

> Sesión nueva, 0 tokens de contexto. Lee este archivo completo ANTES de tocar nada.
> Autor: sesión de auditoría 12-Jun-2026. Todo lo aquí escrito fue VERIFICADO contra
> el texto literal del reglamento indexado (corpus), no contra el agente ni el consultor.

---

## 0. CORRECCIÓN HONESTA QUE DEBES LEER PRIMERO (no la repitas)

En una sesión anterior se le dijo al usuario: *"pongo temperature=0 y con eso las
respuestas y las citas de artículos ya no van a cambiar"*. **ESO FUE INCORRECTO y causó
falsa confianza.**

- `temperature=0` solo hace determinista la **misma query repetida carácter por carácter**.
- NO hace que "microbusito" y "transporte público de pasajeros" converjan: son entradas
  distintas → recuperan chunks distintos → citan artículos distintos. El no-determinismo
  que ve el usuario NO viene del sampling del LLM; viene de la **recuperación** (qué chunks
  llegan al generador) y de la **selección de fracción**.
- temperature=0 ya está puesto en TODAS las llamadas (search.py líneas 1053, 1091, 1285,
  1544, 3025, 3146, 3393, 3456, 3519, 3813). No hay nada más que "apagar" ahí.

**Regla para esta sesión y futuras:** NUNCA afirmar "listo para producción" sin correr
las DOS evals ($) y el banco de replay ($0) y mostrar números. El usuario ya escuchó
"está listo" ~10 veces y siempre reprueba. La causa de esa brecha está en la sección 6
(metodología). No la repitas.

---

## 1. CONTEXTO DEL PROYECTO (mínimo imprescindible)

- App: asesor legal vial CDMX (luego agente de voz STT+TTS). Negocio en `AGENTS.md` y
  en MEMORY/USER del sistema.
- Stack: `search.py` (196 KB, TODO el pipeline) ← `app.py` (Streamlit :8501).
  Entry point real: `buscar_con_evaluacion()` en search.py:2464.
- LLM: Anthropic. Generador = `claude-sonnet-4-6`. Evaluador/reranker/HyDE = `claude-haiku-4-5`.
- Embedding local = `paraphrase-multilingual-MiniLM-L12-v2` ($0).
- Corpus: `07-index/embeddings/metadata.json` = **876 chunks**, campos clave por chunk:
  `id`, `articulo`, `fraccion`, `texto`, `rerank_score`. FAISS en `faiss_index.bin`.
- venv: `paso-cero/venv`. Salida SIEMPRE en español.
- Config pipeline (search.py): `RERANKER_POOL=25` (l.131), `TOP_K_DEFAULT=12` (l.132),
  `MIN_RERANK_SCORE=4.0` (l.144), **`MAX_AGENTIC_ITERATIONS=1` (l.142)**.

### PRESUPUESTO — CRÍTICO
~$550 gastados, al límite. **Aplicar código = $0. Solo cuestan las evals y Sonnet.**
Antes de pagar cualquier eval, agotar los probes $0 (sección 6). El sumidero histórico
fue usar Opus como cerebro de dev (~137k tok/turno) y correr evals de generación sin pedirlo.

---

## 2. EVIDENCIA: qué se probó el 12-Jun y qué falló

18 queries en Streamlit (log: `07-index/generacion_log.jsonl`, filtrar
`timestamp` que empiece con `2026-06-12`). 15 respondidas, 3 bloqueadas por guardrail.
El usuario probó 6 escenarios del consultor, cada uno en 3-4 redacciones (coloquial,
formal, errores de dedo) para medir robustez ante el mismo hecho jurídico.

**El log NO guarda el texto de la respuesta, solo `respuesta_len`.** El texto que se
analizó vino de copiar/pegar de Streamlit (está en la conversación origen). Si necesitas
re-generar, usa el replay harness (sección 6), NO vuelvas a pagar Sonnet a ciegas.

---

## 3. VERDAD JURÍDICA VERIFICADA CONTRA EL CORPUS (úsala como gold, NO los golden del consultor)

Todo esto lo leí del campo `texto` de los chunks. Es la fuente de verdad:

| Tema | Artículo real | Sanción real | Nota |
|---|---|---|---|
| Velocidad zona escolar/hospital | **Art. 9 Frac. V = 20 km/h** | 10/15/20 UMA (general); transporte púb. 20/25/30 UMA + 6 pts licencia; **fotomulta → 1-5 pts a la MATRÍCULA, 0 a licencia** | ir a 40 en zona escolar SÍ es infracción (doble del límite) |
| Vías primarias | Art. 9 Frac. II = 50 km/h | — | NO aplica a zona escolar |
| Ambulancia priv. en carril confinado sin sirena | **Art. 11 Frac. X inciso a)** | **40/50/60 UMA + 6 pts licencia** | Art. 13 (privilegio) solo aplica CON luces+audible+emergencia real |
| Ciclista embestido sin lesiones | **Art. 56** | Juez Cívico a petición del agraviado; multa 11/15/20 UMA **O** arresto 13-24h + 3 pts | la disyuntiva multa-O-arresto es clave |
| Abandono >15 días | **Art. 35 Frac. I** | 10/15/20 UMA; remisión Art. 67 Frac. III | Frac. I NO menciona apercibimiento; la Frac. II (inservible) SÍ exige aviso escrito |
| Hidrante | **Art. 30 Frac. X inciso b)** | **15/17/20 UMA + 3 pts** (EL MONTO SÍ ESTÁ EN EL CORPUS) | |
| Inmovilizador (araña) exención 15 min | Art. 33 Frac. I | exención del retiro SOLO si hay grúa en 15 min Y la inmovilización fue por Art. 30 IV/VII/XIII/XVIII | **hidrante = Art. 30 X → NO está en esa lista → la exención de 15 min NO aplica al hidrante** |
| Menor de edad conduce moto/VEMEPE | **Art. 44 Frac. I inciso a)** | remisión al depósito vía **Art. 67 Frac. IV** | ✅ CORREGIDO 13-Jun: la afirmación anterior era FALSA. El corpus SÍ lo prohíbe — ver nota ⚠️ abajo |
| ~~Menor 14 años conduce VEMEPE~~ (CLAIM FALSO, conservado para auditoría) | ~~—~~ | ~~NO hay norma~~ | ~~Art.38 III c/e habla de TRANSPORTAR…~~ **Esta lectura ignoró el Art.44-I-a, que SÍ existe en el corpus.** |

### ⚠️ Los "Golden Answers" del consultor tienen errores contra esta ley
- Escenario 5 (araña): el golden dice "exención por llegar antes de 15 min". La ley dice
  que la exención depende de **disponibilidad de grúa** en 15 min y solo para ciertas
  fracciones del Art. 30 que **no incluyen hidrante**. El golden malinterpreta el Art. 33.
- ~~Escenario 6 (menor VEMEPE): el golden dice "sí procede corralón por ser menor". No hay
  sustento en el corpus. Aquí el agente estuvo MÁS correcto que el consultor.~~
  **❌ CORRECCIÓN 13-Jun: ESTO ERA FALSO.** Verificado leyendo el campo `texto` del corpus:
  · chunk `b57ca05f` (Art.44-I-a): "Las motocicletas y VEMEPE no podrán ser conducidos por
    personas menores de edad".
  · chunk `3462ecfb` (Art.67-IV): remisión al depósito por transgredir Art.44 Frac.I inciso a).
  La cadena Art.44-I-a → Art.67-IV → corralón ESTÁ COMPLETA en el corpus. El monopatín/moto del
  menor SÍ va al corralón. EL CONSULTOR TENÍA RAZÓN; este handoff estaba equivocado y le ordenaba
  a la sesión siguiente NO arreglar el escenario 6. La regla correcta ya existe en
  router/reglas_caso.json (`menor_no_conduce_moto_vemepe`); el bug real es el DETECTOR que la
  enciende (coincidencia literal de frases — ver §FALLA E abajo).

No califiques a ciegas contra esos golden. Si un golden choca con el texto del reglamento,
gana el reglamento; documenta la discrepancia para el usuario.

---

## 4. TAXONOMÍA DE FALLAS (qué arreglar). Prioridad por riesgo.

### FALLA A — Selección de FRACCIÓN equivocada con "Alta confianza"  ★ MÁS PELIGROSA
- Síntoma real: query "microbusito a 40 en escuela" respondió *"el límite en vías primarias
  es 50 km/h, no rebasaste el límite"* citando **Art. 9 Frac. II**. Correcto era **Frac. V (20 km/h)**.
- Le dijo al usuario que NO hubo infracción de velocidad cuando SÍ la hubo. Consejo legal falso.
- El guardrail NO lo atrapa porque valida que el artículo **exista**, no que sea el **correcto**.
- Raíz: el reranker/generador eligió la fracción plausible pero incorrecta. Las fracciones
  del Art. 9 comparten casi todo el texto → baja separabilidad semántica entre Frac. II y V.

### FALLA B — Inconsistencia por paráfrasis (mismos hechos → distinto artículo/multa)
- Ambulancia (3 redacciones): #8→Art.13 V (10/15/20), #9→Art.11 III (condicional), #10→Art.11 X
  (40/50/60). Solo #10 correcta. Multa varió de ~$1,070 a ~$6,900 según cómo se escribió.
- Hidrante (2 redacciones): #13→"no sé si se cobran ambos", #14→"sí pagas ambos". Opuestas.
- Raíz: recuperación no robusta a coloquial vs formal + **el monto del hidrante (Art. 30 X)
  SÍ está en el corpus pero no se recuperó** (grounding miss).

### FALLA C — Falso positivo de guardrail por hueco de CHUNKING
- Query "sobrinito 14 VEMEPE" → BLOQUEADA: guardrail dijo "Art. 67 Frac. III Bis no aparece
  en el contexto". Pero **III Bis SÍ existe**: está fundido dentro del chunk de la Frac. III,
  no indexado como fracción propia.
- Chunks afectados (Art. 67): `id=9c949ab2-9f69-4cac-8e4b-62ce93cb03b5` y
  `id=70a68699-1494-4cc5-828d-04ccd46aea8d` (ambos tienen `fraccion='III'` pero el texto
  contiene "III Bis" e incluso "I Bis").
- Fracciones del Art. 67 indexadas como campo: solo I-VIII. Faltan **I Bis** y **III Bis**.

### FALLA D — Bucle agéntico es de UN SOLO PASO (no hay reintento)
- `MAX_AGENTIC_ITERATIONS = 1` (search.py:142, comentario "single-pass... sin retries").
- La Fase 10 del diseño (Retrieve→Evaluate→Retry) NO ocurre: cuando el evaluador detecta
  un hueco, NO hay segunda búsqueda dirigida. Por eso las queries coloquiales que fallan la
  fracción nunca se recuperan. Esto amplifica A y B.
- Decisión pendiente con el usuario: ¿reactivar el retry (sube costo/latencia) o resolver
  A/B/C en recuperación para que un solo paso baste? (latencia ya era ~35s, ver MEMORY).

---

## 5. UBICACIONES DE CÓDIGO (para no buscar a ciegas)

- `buscar_con_evaluacion()` search.py:2464 — orquestador (entry point desde app.py).
- `buscar()` search.py:1773 — recuperación híbrida (FAISS+BM25+RRF).
- `reranker_haiku()` search.py:1505 — reranker.
- `_rrf_fusion_multi()` search.py:1492 — fusión RRF.
- `_inyectar_semillas_directas()` search.py:2441 + `_extraer_articulos_*` (2370/2398/2426)
  — inyección de artículos detectados por keyword/regex (los `_inyectado_keyword`).
- `_seleccionar_chunks_para_generador()` search.py:2901 — qué chunks ve Sonnet (relevante para FALLA A/D).
- `generar_respuesta()` search.py:3034 — prompt + llamada a Sonnet.
- `validar_groundedness()` search.py:3552 — **el guardrail** (FALLA C vive aquí: compara
  `arts_en_respuesta` vs `arts_en_contexto` por número de artículo; "III Bis" no es número
  propio, así que el problema está aguas arriba, en el chunking, no en esta función).
- `_self_check_haiku()` search.py:3367 — self-check del loop.
- Chunking (raíz de FALLA C): scripts en `04-chunk-enrich/` + `enriquecedor_contextual.py`
  + `structure_chunker_test.py`. El re-chunk hay que rehacerlo y re-embeddings + re-FAISS
  (07-index). NO edites metadata.json a mano sin re-generar el índice FAISS alineado.

---

## 6. METODOLOGÍA $0-PRIMERO (por qué siempre "reprueba" y cómo romper el ciclo)

El patrón histórico de fracaso: se aplica un fix, se corre un probe barato que da VERDE,
se declara "listo", y al probar en Streamlit con lenguaje real reprueba. **Causa: el probe
barato medía RECUPERACIÓN, no GENERACIÓN.** Hay DOS cosas distintas que medir:

1. `tests/run_eval.py` → mide **RECUPERACIÓN** (¿llegó el chunk correcto?). Barato/$0-ish.
2. `tests/run_eval_generacion.py` → mide **GENERACIÓN** (¿Sonnet citó bien?). Camino real,
   ~$0.027/caso. $0 VERDE en recuperación NO implica que generación pase. **Correr AMBAS.**

Herramientas $0 que YA EXISTEN (úsalas, no reinventes):
- `tests/probe_replay.py` — replay determinista del log de la app → banco $0 (VERDE/ROJO/
  AMARILLO; AMARILLO = sin cobertura, NO roto).
- `_probe_trap_suite.py`, `_probe_4fail.py` — probes de trampas.
- Probe de recuperación por rank: lee `metadata.json`, simula selección local, prueba si el
  artículo decisivo llega al generador SIN pagar. (Ver `scripts/probe_retrieval_rank.py` en
  el skill rag-pipeline-local.)

Playbooks relevantes en el skill `rag-pipeline-local/references/` (lee los que apliquen):
- `retrieval-blind-spot-debugging.md`, `threadpool-deadlock-and-seed-priority.md`
- `vocabulary-gap-colloquial-net.md`, `vocabulary-gap-regional-slang.md` ← FALLA B (coloquial)
- `sanction-floor-generator-selection.md`, `generation-correctness-not-just-retrieval.md` ← FALLA A
- `guardrail-false-block-*.md`, `corpus-article-mismatch.md` ← FALLA C
- `agentic-loop-refactor-actions-ABCDE.md` ← FALLA D
- `retrieval-vs-faithfulness-triage.md`, `log-replay-harness-and-agent-budget.md` ← metodología
- `corpus-contrast-audit-and-golden-distrust.md` ← por qué desconfiar de los golden del consultor

### Disciplina de escritura segura (de MEMORY, respétala)
backup → ancla única → reemplazo ADITIVO → assert que no se perdió ningún patrón →
re-correr suite + replay → KEEP / AUTO-REVERT. NUNCA cambiar core .py sin aprobación del
usuario: presentar impacto+riesgos y esperar. El usuario odia el over-analysis y los
parches por-palabra: fixes GLOBALES, no por-caso.

---

## 7. PLAN DE ARREGLOS PROPUESTO (orden por riesgo; confirmar con usuario antes de cada uno)

> Cada paso: primero diagnóstico $0 (probe/replay), luego patch $0, luego re-probe $0, y
> solo al final una eval pagada de validación. Pedir aprobación antes de tocar core .py.

1. **FALLA C (chunking Art. 67 I Bis / III Bis)** — la más barata y segura. Re-chunkear el
   Art. 67 para que "I Bis" y "III Bis" sean fracciones propias; re-embeddings + re-FAISS.
   Desbloquea el escenario VEMEPE. Riesgo bajo, todo $0 hasta la validación.

2. **FALLA A (fracción equivocada, zona escolar)** — la de mayor riesgo legal. Diagnóstico:
   probe de recuperación para ver si el chunk Art. 9 Frac. V llega y con qué rank vs Frac. II.
   Probable fix en `_seleccionar_chunks_para_generador` y/o señal de "zona escolar/hospital"
   → forzar Frac. V. Validar que no rompa los otros escenarios de velocidad.

3. **FALLA B (inconsistencia coloquial/formal + grounding miss del hidrante)** — red de
   vocabulario coloquial→jurídico (ver playbooks vocabulary-gap) + asegurar que el monto
   del Art. 30 X se recupere. Medir con las 3-4 redacciones de cada escenario: deben dar
   la MISMA cita y monto.

4. **FALLA D (loop single-pass)** — decisión de arquitectura con el usuario. Si A/B/C dejan
   la recuperación robusta, quizá un solo paso basta y se evita el costo del retry. Si no,
   subir `MAX_AGENTIC_ITERATIONS` y medir costo/latencia (recordar: latencia ya ~35s).

### Criterio de DONE (definición de "listo para producción", acordar con usuario)
- Los 6 escenarios × sus 3-4 redacciones → MISMA cita de artículo y MISMA sanción dentro
  de cada escenario (robustez a paráfrasis).
- 0 respuestas jurídicamente falsas con "alta confianza" (FALLA A erradicada).
- 0 falsos positivos de guardrail por chunking (FALLA C).
- `run_eval.py` (recuperación) Y `run_eval_generacion.py` (generación) en verde, números
  mostrados al usuario.
- Replay del log sin regresiones.

---

## 8. ARRANQUE RÁPIDO PARA LA SESIÓN NUEVA

```bash
cd /home/leoncio13_/code/paso-cero
source venv/bin/activate
# 1) Leer este handoff (ya lo hiciste).
# 2) Cargar skill: skill_view(name='rag-pipeline-local') y los references citados en §6.
# 3) Verificar verdad jurídica tú mismo ($0): leer metadata.json por artículo:
python3 -c "import json;d=json.load(open('07-index/embeddings/metadata.json'));print(len(d),'chunks')"
# 4) NO correr evals pagadas hasta agotar probes $0. NO declarar 'listo' sin §7 DONE.
```

Primera acción recomendada: pedir al usuario cuál de los 4 fixes empezar (sugerido: C, luego A).
NO modificar core .py sin su OK explícito. Presentar impacto+riesgo y esperar.
