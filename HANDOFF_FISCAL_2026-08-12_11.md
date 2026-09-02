# HANDOFF FISCAL 2026-08-12_11 — P1 RESUELTO (poda de FUENTE huérfana) + próximos frentes

Fecha: 2026-08-12
Track: RETRIEVAL escudo (multi-rama). Continúa _10.
Cadena: _8 (auditoría e2e → 3 patrones) → _9 (probe $0 corrige diagnóstico P1) →
  _10 (consolida 3 vías + corpus objetivo LABORAL) → **_11 (este: FIX P1 aplicado + validado, $0 código + batería pagada OK)**
Modelo: Sonnet basta. Regla AGENTS.md #6: toda afirmación verde lleva comando + salida verbatim.

⚠️ ARRANQUE DE SESIÓN:
- Cargar skills `paso-cero-corpus-pipeline` + `paso-cero-handoff-protocol`.
- MEMORIA ~99%/~96% llena → NO memory(add) (dispara loop). Hechos nuevos van AQUÍ.
- El HANDOFF manda; este (_11) es el N más alto de la serie FISCAL.
- CLI: bloques shell con `;`/`#`/paréntesis/regex disparan blocklist → tools nativas +
  scripts `.py` con UN comando `./venv/bin/python <x>`. Modelos Anthropic OK.

═══════════════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════════════
MVP escudo legal (FISCAL-SAT/COMEX/LABORAL/CONSUMIDOR) apto para demo/piloto Citibanamex
(meta 2 meses): retrieval grounded, 0 alucinaciones, citas de fuente CORRECTAS. Este
handoff cierra el mayor riesgo legal pendiente de FISCAL: la mal-atribución de FUENTE
numérica (PATRÓN 1 / P1).

═══════════════════════════════════════════════════════════════════════════════
## 1. DE DÓNDE VENIMOS
═══════════════════════════════════════════════════════════════════════════════
_10 dejó 3 vías ejecutables (4.A fix P1, 4.B slang, 4.C LABORAL) y el corpus objetivo
LABORAL. El usuario ordenó ejecutar 4.A y autorizó la batería pagada ("Ok para batería
pagada"). _9 ya había corregido el diagnóstico: el '80' NO entra al contexto por ningún
camino; la respuesta pasó por la rama CLAVE-AWARE R1g y un ancla válida (la tesis) avalaba
TODA la respuesta, incluida la FUENTE numérica huérfana.

═══════════════════════════════════════════════════════════════════════════════
## 2. LO QUE SE HIZO EN ESTA SESIÓN (P1 RESUELTO)
═══════════════════════════════════════════════════════════════════════════════
FIX opción (b) PODA — $0 código, gated por clave-aware (⊆ escudo con -JURISPRUDENCIA):

Archivos tocados:
- search.py:
  · NUEVA helper pura `_podar_fuente_huerfana(respuesta, arts_contexto_exp, claves_validas)`
    (~L5192, justo antes de validar_groundedness). Escanea líneas con 'FUENTE'+'art';
    si TODOS los 'Art. N' de la línea son huérfanos (N ∉ expandir_conjunto(arts_en_contexto)),
    poda la línea: si trae clave de tesis válida → reescribe a "FUENTE (criterio
    jurisprudencial): <clave>"; si no → elimina la línea. Permit-only sobre TEXTO (sólo
    QUITA cita falsa, nunca agrega). Devuelve (respuesta, podado_bool).
  · Rama R1g de validar_groundedness (return metodo=clave_aware_local, ~L5568): antes de
    aprobar, llama a la poda y añade al dict `respuesta_saneada` + `fuente_podada`.
  · generar_respuesta (~L4864, tras el bloque de decline): si fuente_podada y saneada,
    `respuesta_texto = _saneada` → el usuario recibe la versión sin la cita huérfana.
- scripts/_bateria_palanca2_fiscal.py: +1 query "P1" (replay consulta 5 marketing/viáticos)
  para prueba e2e live además de las 11 de no-regresión escudo.
- tests/probe_p1_fix_poda_fuente.py: NUEVO probe $0 (replay real por validar_groundedness).
- docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md: PATRÓN 1 marcado ">>> RESUELTO 2026-08-12 (HANDOFF _11)".

GATE de seguridad (verificado): la poda sólo corre dentro de la rama clave-aware, que exige
tesis (tipo='tesis' con 'clave') en el pool → sólo ramas con índice -JURISPRUDENCIA. El
carril vial NO tiene tesis → pasa por el código viejo, intacto. TRANSFERIBLE a COMEX y a
LABORAL/CONSUMIDOR futuras sin re-cablear.

═══════════════════════════════════════════════════════════════════════════════
## 3. EVIDENCIA DE PROBES (VERBATIM) — AGENTS.md #6
═══════════════════════════════════════════════════════════════════════════════

### 3.1 [$0] FIX validado — tests/probe_p1_fix_poda_fuente.py
COMANDO: cd /home/leoncio13_/code/paso-cero && ./venv/bin/python tests/probe_p1_fix_poda_fuente.py
SALIDA (esencial):
  chunks reconstruidos: 10/10
  tesis en pool: 2 | claves: ['1a./J. 75/2025 (11a.)', 'VI.1o.A.46 A (10a.)']
  grounded          : True
  metodo            : clave_aware_local
  fuente_podada     : True
  razon             : grounded por criterio jurisprudencial: clave(s) de tesis del pool citadas ['1a./J. 75/2025 (11a.)'] | FUENTE numérica huérfana podada (P1)
  --- LÍNEAS FUENTE tras poda ---
    FUENTE (criterio jurisprudencial): 1a./J. 75/2025 (11a.)
  A) grounded=True (no re-bloquea)         : True
  B) fuente_podada=True + saneada!=None     : True
  C) '80' podado de FUENTE                  : True
  D) tesis sobrevive                        : True
  E) FUENTE con art en-contexto NO se poda  : True
  F) respuesta sin FUENTE intacta           : True
  VEREDICTO: TODO OK — fix P1 valida

### 3.2 [$0] No-regresión R1d — tests/probe_noregresion_r1d.py
COMANDO: ./venv/bin/python tests/probe_noregresion_r1d.py
SALIDA: RESUMEN: 13/13 casos PASS. Fabricadas Art.999/Art.168/Art.777 SIGUEN bloqueadas
  (grounded=False, sin fuga). CDMX vial intacto. Todo por metodo LOCAL ($0).

### 3.3 [$0] No-regresión vial — tests/_probe_diag_regresion.py
COMANDO: ./venv/bin/python tests/_probe_diag_regresion.py
SALIDA: Q8 grounded=True heuristica_local | Q5 grounded=False anti_no_remision_alcohol_local
  | Q4 grounded=True heuristica_local | Art.95 grounded=True heuristica_local. Idénticos al
  baseline → el fix no toca vial.

### 3.4 [$0] Parser — router/legal_ids.py
COMANDO: ./venv/bin/python router/legal_ids.py
SALIDA: AUTOTEST legal_ids: OK (norm + formas + anti-leak + R2 extractor + clave-aware)

### 3.5 [$0] Diagnóstico P1 original sigue reproducible — tests/probe_p1_replay_consulta5.py
COMANDO: ./venv/bin/python tests/probe_p1_replay_consulta5.py
SALIDA: interseccion respuesta∩contexto (expandida): []  |  '80' es LABEL articulo: False
  |  '80' cita-cruzada en chunk 11f8bd74 doc=Reglamento_LISR art=137. VEREDICTO P1 CONFIRMADO.

### 3.6 [GASTA $0.2813] Batería pagada e2e — scripts/_bateria_palanca2_fiscal.py (12 queries)
COMANDO: ./venv/bin/python scripts/_bateria_palanca2_fiscal.py
RESUMEN VERBATIM:
  V1..V3, N1..N8, P1 → TODOS "AMARILLO(sin-cita-ley)" (sustantivo=True, declino=False).
  VERDES: 0/12 | COSTO TOTAL: $0.2813
  (El "0 VERDES / AMARILLO" es un ARTEFACTO del harness: su regex de éxito exige la palabra
   literal "Articulo N" pero Sonnet escribe "Art. N" → mismo perfil que el baseline pre-fix
   de _10, que también daba 0/11. Lo REAL: 12/12 responden sustantivo, 0 declinan, 0 se
   re-bloquean → la poda NO introdujo regresión.)
P1 LIVE (tests/reporte_palanca2_fiscal.txt, sección [P1]): respuesta grounded por la tesis
  1a./J. 75/2025 (11a.) (sobrevive) + criterios VI.1o.A.46 A / IV.2o.A.132 A; NO estampó
  ninguna "FUENTE: Art. N" huérfana esta corrida. (Sonnet no-determinista: la prueba dura de
  que la poda DISPARA es 3.1, replay del texto logueado que SÍ traía 'Art.80').

═══════════════════════════════════════════════════════════════════════════════
## 4. SIGUIENTE ACCIÓN (elegir; pedir OK donde GASTA — AGENTS.md #3)
═══════════════════════════════════════════════════════════════════════════════
P1 CERRADO. Frentes vivos, en orden sugerido:

### 4.B — FIX PATRÓN 2 (recall por slang/acrónimo, ej. RESICO). $0 hasta la batería.
Diccionario acrónimos→forma-canónica (resico→régimen simplificado de confianza; EFOS/EDOS→
69-B; DIOT; etc.) aplicado en carril escudo ANTES de FAISS/BM25. NO tocar traducción vial.
Medir con tests/harness_slang_recall.py (+ variante-acrónimo en tests/banco_slang.json, gold
anclado a HUELLA DE TEXTO). Diccionario+harness = $0; sólo la batería e2e final GASTA → OK.

### 4.C — ABRIR LABORAL ($0-first). Ver _10 §3 (corpus objetivo) + PLAYBOOK "RAMA LABORAL".
Secuencia: 1.[$0] harness_slang_recall.py sobre 3 queries LABORAL → baseline. 2.[$0] qué cae
fuera por falta de LFTSE/LISSSTE/NOM-035. 3.[GASTA poco, OK] APPEND incremental de esos PDFs
(faiss IndexFlatIP.add + append metadata + backup _bak_NN; NUNCA rebuild fase5/7). 4.[$0] delta
recall. 5.[GASTA, OK] batería pagada ~8 queries laborales. 6. Fase 2: LABORAL-JURISPRUDENCIA
(hereda la poda P1 automáticamente por el gate clave-aware).

### 4.D — (opcional, cierre limpio) commit de lo pendiente. Ver §6.

═══════════════════════════════════════════════════════════════════════════════
## 5. ¿GASTA la siguiente acción?
═══════════════════════════════════════════════════════════════════════════════
4.B/4.C paso 1-2/4 = $0 (diccionario, harness recall, diag). GASTAN sólo: APPEND (poco),
baterías pagadas e2e → PEDIR OK antes. Editar archivos/PLAYBOOK/handoff = $0.

═══════════════════════════════════════════════════════════════════════════════
## 6. ESTADO GIT (sin commit — pendiente)
═══════════════════════════════════════════════════════════════════════════════
Rama: master.
Modificados:  docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md · scripts/_bateria_palanca2_fiscal.py ·
              search.py · tests/reporte_palanca2_fiscal.txt
Untracked:    HANDOFF_FISCAL_2026-08-12_{8,9,10,11}.md · tests/probe_p1_fix_poda_fuente.py ·
              tests/probe_p1_replay_consulta5.py
Índices/FAISS INTOCADOS. Carril vial INTOCADO. PALANCA 2 y 3 en True.
Sugerencia de commit (cuando el usuario dé OK):
  git add search.py docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md scripts/_bateria_palanca2_fiscal.py \
    tests/probe_p1_fix_poda_fuente.py tests/probe_p1_replay_consulta5.py \
    tests/reporte_palanca2_fiscal.txt HANDOFF_FISCAL_2026-08-12_*.md
  git commit -m "P1: poda de FUENTE numerica huerfana en rama clave-aware (fix + probe $0 + bateria pagada)"

FIN _11. Sesión nueva: leer §0-§3, elegir 4.B / 4.C / 4.D. P1 cerrado con evidencia verbatim.
