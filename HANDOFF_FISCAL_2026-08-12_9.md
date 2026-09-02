# HANDOFF FISCAL 2026-08-12_9 — PATRÓN 1 RE-DIAGNOSTICADO CON PROBE $0 (corrige el _8)

Fecha: 2026-08-12
Track: RETRIEVAL escudo · FISCAL-SAT · PATRÓN 1 (falso-grounding / cita huérfana)
Cadena: _6 (causa raíz) → _7 (cierre PALANCA 3) → _8 (auditoría e2e 13 logs + plan) →
  **_9 (este: ejecuta el paso 1 del _8 — probe de replay $0 de P1 — y CORRIGE su diagnóstico)**
Contador: serie temática FISCAL. Sucede al _8. Modelo: Sonnet basta. Nada gastó (probe $0).
Regla AGENTS.md #6: toda afirmación lleva comando + evidencia verbatim (abajo, sección EVIDENCIA).

═══════════════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════════════
MVP escudo legal (FISCAL-SAT/COMEX/LABORAL/CONSUMIDOR) apto para demo/piloto Citibanamex:
retrieval grounded, 0 alucinaciones, citas de fuente CORRECTAS. Este handoff endurece el eje
"precisión de cita" atacando el Patrón 1 (cita de FUENTE mal-atribuida), el de mayor riesgo legal.

═══════════════════════════════════════════════════════════════════════════════
## 1. CONTEXTO / DE DÓNDE VENIMOS
═══════════════════════════════════════════════════════════════════════════════
El _8 auditó 13 logs reales (10/13 fundadas, 0 alucinaciones) y definió 3 patrones causa-raíz.
Priorizó P1 (mayor riesgo legal) y su paso 1 era un **probe de replay $0** sobre la consulta 5
ANTES de tocar el guardrail. Este handoff EJECUTA ese probe. Resultado: el diagnóstico del _8
sobre P1 estaba **parcialmente equivocado**; el probe lo corrige con evidencia dura.

═══════════════════════════════════════════════════════════════════════════════
## 2. LO QUE SE HIZO EN ESTA SESIÓN
═══════════════════════════════════════════════════════════════════════════════
1. Se creó **tests/probe_p1_replay_consulta5.py** ($0, sin API): reconstruye el pool exacto de la
   consulta 5 desde chunks_ids + 07-index/FISCAL-SAT{,-JURISPRUDENCIA}/metadata.json y reproduce la
   Capa 1 local de validar_groundedness.
2. Se corrió → **P1 re-diagnosticado** (ver EVIDENCIA). Hallazgo clave: el "80" NO entra al contexto
   por ningún camino (la cosecha _PAT_ART_TEXTO sólo lee corchetes '[Art. N]', no prosa). La respuesta
   pasó por la **rama clave-aware R1g** (cita verbatim la tesis 1a./J. 75/2025 del pool).
3. Se actualizó **docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md** (bitácora AGENTS.md #5): PATRÓN 1 lleva ahora
   el bloque ">>> CORRECCIÓN 2026-08-12 (HANDOFF _9)" con la raíz real y el fix rediseñado.

RAÍZ REAL de P1: el guardrail es **grounded a nivel-respuesta BINARIO**. Un solo ancla válida (la
clave de tesis) aprueba TODA la respuesta, incluida una FUENTE numérica HUÉRFANA ("FUENTE: Art. 80
Ley ISR") que ningún mecanismo verifica. El fix del _8 (atar el ID al par documento-artículo) NO
servía: el "80" no es label de ningún chunk, así que "atarlo a su documento" lo deja igual de huérfano.

═══════════════════════════════════════════════════════════════════════════════
## 3. EVIDENCIA DE PROBES (verbatim) — AGENTS.md #6
═══════════════════════════════════════════════════════════════════════════════
COMANDO:
  cd /home/leoncio13_/code/paso-cero && ./venv/bin/python tests/probe_p1_replay_consulta5.py

SALIDA (verbatim, recortada a lo esencial):
  QUERY: Estoy elaborando los conceptos de impugnación para un juicio de nulidad, ya que el SAT
         rechazó la deducción de gastos fuertes en estrategias de marketing digita…
  chunks_ids: 10 | encontrados en metadata: 8
  …
  FUENTE: Art. 80 (párrafos penúltimo y último) — Ley del Impuesto sobre la Renta; criterio de
  apoyo: 1a./J. 75/2025 (11a.), S.C.J.N., 11a. Época
  --- FIN RESPUESTA ---
  IDs citados por la respuesta (extraer_ids_de_texto): ['80']
  arts_en_contexto (labels+[artN], SIN documento): ['137','145','153','209','26','28','32','48']
  interseccion respuesta∩contexto (expandida): []
  --- ANALISIS DEL '80' (la FUENTE afirmada) ---
  la respuesta menciona '80': True
  '80' es LABEL articulo de algun chunk recuperado: False
  '80' aparece como CITA-CRUZADA dentro del texto de:
    chunk 11f8bd74 doc=Reglamento_LISR art=137
      …rtículo 137. Para efectos del artículo 80, párrafos penúltimo y último de la Ley, las
        personas morales con fin…
  ¿Se recupero el Art. 27 LISR (lo que pedia la query)? False
  VEREDICTO P1 CONFIRMADO: la FUENTE '80' … NO es label de ningun chunk; solo existe como
  referencia cruzada dentro de OTRO documento/articulo. Es MAL-ATRIBUCION de fuente.

COMANDO (confirmación de la ruta clave-aware R1g):
  ./venv/bin/python -c "... claves_citadas_en_pool(resp, claves_pool) ..."
SALIDA (verbatim):
  chunks faltantes en FISCAL-SAT metadata: 2
  existe JURIS metadata: True
   FALTANTE hallado en JURIS: clave= 1a./J. 75/2025 (11a.) tipo= tesis
   FALTANTE hallado en JURIS: clave= VI.1o.A.46 A (10a.) tipo= tesis
  claves_pool tesis: {'1a./J. 75/2025 (11a.)', 'VI.1o.A.46 A (10a.)'}
  claves citadas verbatim en respuesta: {'1a./J. 75/2025 (11a.)'}

COMANDO (no-regresión del parser, $0):
  ./venv/bin/python router/legal_ids.py
SALIDA:
  AUTOTEST legal_ids: OK (norm + formas + anti-leak + R2 extractor + clave-aware)

═══════════════════════════════════════════════════════════════════════════════
## 4. SIGUIENTE ACCIÓN (elige una; PEDIR OK a la 4.A porque toca guardrail de prod + gasta)
═══════════════════════════════════════════════════════════════════════════════
4.A [DISEÑADO, PENDIENTE OK — FIX de P1] En validar_groundedness (search.py, tras L5524, la rama
   clave_aware_local), detectar FUENTE NUMÉRICA HUÉRFANA: si grounded_local se logró SÓLO por
   clave-aware (o sólo por overlap, sin art verificado) y la respuesta afirma un patrón de FUENTE
   "Art. N … Ley …" cuyo N ∉ expandir_conjunto(arts_en_contexto) → (opción B recomendada) PODAR esa
   línea FUENTE numérica dejando el criterio jurisprudencial, o (opción A) escalar a Haiku.
   Gated escudo (no tocar vial: verificar con grep que ciudad==CDMX/vacía no entra al bloque nuevo).
   ¿GASTA? El fix en sí $0, pero VALIDARLO exige batería pagada de no-regresión escudo (~8 queries
   fiscales) para confirmar que NO re-bloquea las 7/8 fundadas → PEDIR OK antes de correrla.
4.B [$0, alternativa barata] Atacar P2 (slang RESICO): diccionario acrónimos→forma-canónica en el
   carril escudo pre-retrieval + tests/harness_slang_recall.py con la variante-acrónimo. Todo $0
   hasta la batería.
4.C [$0-first] Abrir LABORAL: paso 1 del roadmap (harness_slang_recall.py sobre las 3 queries LABORAL
   de banco_slang.json → baseline). Ver sección RAMA LABORAL del PLAYBOOK.

═══════════════════════════════════════════════════════════════════════════════
## 5. ¿GASTA? / CÓMO VERIFICAR SIN GASTAR
═══════════════════════════════════════════════════════════════════════════════
- Lo hecho en ESTE handoff: TODO $0 (probe local + edición de PLAYBOOK + este handoff).
- 4.A y 4.B/4.C llegan a un punto donde la batería pagada de Sonnet/Haiku GASTA → pedir OK (AGENTS.md #3).
- Re-verificar sin gastar: correr de nuevo tests/probe_p1_replay_consulta5.py y router/legal_ids.py.
- NO-REGRESIÓN por alcance (AGENTS.md #1): el fix de P1 es gated escudo → NO corre harness vial (12
  casos). Verificación $0 obligatoria antes de mergear: grep que confirme que el path vial (ciudad
  CDMX/vacía, sin tesis en pool) pasa por el código viejo.

═══════════════════════════════════════════════════════════════════════════════
## 6. ARCHIVOS Y ESTADO GIT
═══════════════════════════════════════════════════════════════════════════════
TOCADOS (todos $0, sin commit aún):
  + tests/probe_p1_replay_consulta5.py (nuevo, evidencia de P1, re-ejecutable $0)
  ~ docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md (PATRÓN 1: bloque CORRECCIÓN _9)
  + HANDOFF_FISCAL_2026-08-12_9.md (este)
INTOCADOS: search.py, TODOS los índices/FAISS, carril vial/CDMX, PALANCA 2 y 3 (True).
git status previo: M docs/PLAYBOOK_… ; untracked HANDOFF_…_8.md, tests/probe_p1_… (aún sin add).
PUNTEROS vigentes: search.py L5192 validar_groundedness · L5521-5532 rama clave_aware_local (R1g,
  metodo='clave_aware_local') = donde entra el fix de P1 · router/legal_ids.py (parser único).

FIN _9. Paso 1 del _8 ejecutado: probe $0 CORRIGE el diagnóstico de P1. Raíz real = grounding
binario a nivel-respuesta (una clave de tesis avala una FUENTE numérica huérfana). Fix rediseñado
en PLAYBOOK, PENDIENTE OK (toca guardrail + batería pagada). Próximo agente: 4.A (fix P1, pedir OK),
o 4.B (P2 slang $0), o 4.C (abrir LABORAL $0).
