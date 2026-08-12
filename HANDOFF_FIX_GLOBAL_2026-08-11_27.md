# HANDOFF_FIX_GLOBAL_2026-08-11_27 — LA RAÍZ REAL DEL DEMO ROTO: el filtro `rerank_score>0` mutila el pool de LEY en escudo (bug Haiku-only)

> Para retomar: sesión NUEVA y di **"lee HANDOFF_FIX_GLOBAL_2026-08-11_27"**.
> Autocontenido. Sucede a HANDOFF_FIX_GLOBAL_2026-08-08_26 (que cerró FIX #25 tesis).
> NUMERACIÓN: contador temático (…24 → 25 → 26 → **este 27**). Registrado también en
> docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md como "FIX GLOBAL CANDIDATO #27".
> ESTADO: **DIAGNÓSTICO CERRADO con evidencia $0 verbatim. FIX NO aplicado (pedir OK).**
> Esta sesión SOLO diagnosticó y documentó ($0). No se tocó search.py.

---

## 0. REGLAS DE LA CASA (recordatorio — leer antes de ejecutar)
- **$0 primero:** editar archivos NO gasta. Retrieval con `api_key=""` = camino determinista $0.
  PERO OJO (lección central de este handoff): ese camino $0 **BYPASSEA el bug**. Ver §4.
- **NUNCA `git add -A`:** el árbol tiene semanas de DATA sin commitear (metadata.json ~560k líneas,
  corpus/, backups). Stagear SOLO `search.py` + los scripts nuevos. Confirmar con
  `git diff --cached --name-only` antes de commitear.
- **CLI:** no exportar `ANTHROPIC_API_KEY` en el shell (el security-scan lo bloquea como HIGH).
  Los scripts de verificación leen la key del `.env` directamente (fallback ya incluido). Correr
  con prefijo `ANTHROPIC_API_KEY="" venv/bin/python ...` para el camino $0.
- **No relajar `validar_groundedness`.** Este fix NO lo toca. El guardrail está bien; el problema
  es que llega con el pool ya vacío de ley.
- **Prod INTOCADO:** este fix es de FLUJO en search.py. NO se reindexa, NO se toca faiss/metadata.
- **Memoria del agente ~99% llena** — no intentar añadir; ya está todo en playbook + este handoff.

---

## 1. SÍNTOMA (lo que reportó el dev)
"Hicimos un demo y salió terrible, puras respuestas incompletas." Semanas de fixes que no
funcionan. Intuición del dev (CORRECTA): "el retrieval sí se hace bien, la falla es al GENERAR la
respuesta." Y una pista de oro que resultó ser la llave: "descubrimos que había pasos de Haiku que
en local no sucedían pero en Streamlit sí hacía esos pasos extra."

---

## 2. DIAGNÓSTICO — CAUSA RAÍZ ÚNICA (verificada, cadena completa)

**El generador recibe el pool MUTILADO: típicamente 2-3 chunks (casi siempre solo las 2 TESIS
reservadas, CERO artículos de ley). Con eso Sonnet declina con honestidad ("los fragmentos no
contienen…"). El modelo NO está roto — está hambriento. El retrieval SÍ funciona; algo BORRA la
ley entre el retrieval y el generador.**

Cadena causal exacta (líneas de search.py, verificadas esta sesión):

1. **`reranker_haiku` (L2547)** en el path $0 (`api_key=""`) retorna en su rama temprana
   `if not api_key:` (L2561-2570) **SIN asignar `rerank_score`** a los chunks. El campo queda AUSENTE.

2. **El filtro "CAMBIO 2" (L3984-3989)** elimina chunks así:
   ```python
   chunks_finales = [
       item for item in chunks_finales
       if item.get("_inyectado_keyword")
       or item.get("rerank_score", "") == ""      # <- campo AUSENTE => SOBREVIVE
       or float(item.get("rerank_score", 1)) > 0.0  # <- score 0.0 => ELIMINADO
   ]
   ```
   En $0, ningún chunk-ley tiene el campo → la 2ª condición los salva a TODOS → el generador
   recibe 10 chunks (8 ley + 2 tesis). **Por eso todos los probes $0 se ven sanos.**

3. **En PRODUCCIÓN (Streamlit, Haiku real)** `reranker_haiku` SÍ asigna `rerank_score` a CADA
   chunk (L2650-2652: `sc = scores_haiku.get(i, 0.0)`). En queries jurídicas densas/expertas,
   Haiku puntúa la LEY con **0/10 con frecuencia** (ve el articulado denso "fuera de contexto").
   Esos chunks-ley entran a la 3ª condición del filtro con `rerank_score==0.0` → **se ELIMINAN**.

4. Las **TESIS RESERVADAS** (CUOTA_TESIS=2) se reinsertan DESPUÉS del reranker SIN `rerank_score`
   (L3971-3975, campo ausente) → sobreviven al filtro por la 2ª condición. Resultado: el pool
   colapsa a **solo las 2 tesis** → Sonnet declina. **Ese es exactamente el "paso extra de Haiku
   que solo pasa en Streamlit" que intuyó el dev.**

5. **El filtro NO está gated por rama.** Corre para escudo Y vial. En escudo CONTRADICE
   FRONTALMENTE el fix de determinismo del 2026-08-03 (playbook §1): ahí se decidió que "la
   MEMBRESÍA del top-8 la fija el RRF determinista; Haiku SOLO reordena, ya NO decide quién ENTRA".
   Este filtro deja que Haiku decida quién SALE → reabre por la puerta de atrás justo lo que ese
   fix cerró.

---

## 3. EVIDENCIA VERBATIM (regla AGENTS.md §6)

### 3.1 — El log de producción (logs/consultas_legal.jsonl, 20 registros). Parse $0:
```
#638762 08-07 FISCAL-SAT docs=2(ley0/tes2) chunks=2  DECLINE=True   obligaciones resico + jurisprudencias
#bafcd8 08-07 FISCAL-SAT docs=2(ley0/tes2) chunks=2  DECLINE=True   obligaciones resico + ley fiscal
#04e0a2 08-07 FISCAL-SAT docs=2(ley0/tes2) chunks=2  DECLINE=True   obligaciones del RESICO
#a5841c 08-08 FISCAL-SAT docs=2(ley0/tes2) chunks=2  DECLINE=True   restriccion temporal CSD
#74561a 08-08 FISCAL-SAT docs=2(ley0/tes2) chunks=2  DECLINE=True   embargo precautorio cuentas
#9c7e3c 08-08 FISCAL-SAT docs=2(ley0/tes2) chunks=2  DECLINE=True   embargo precautorio (repeticion)
#2cae39 08-08 COMEX      docs=2(ley0/tes2) chunks=2  DECLINE=True   aranceles piedras preciosas
... (17 de 20 declinan; el patron docs=2(ley0/tes2) es el bug puro)
```
Regla del parse: `docs=N(leyX/tesY)` cuenta cuántos de los `documentos` del registro son claves de
tesis (regex `J/|\./J\.|\(\d+a\.\)|VIII-P|P\.\w`) vs ley. `chunks` = len(chunks_ids). Cuando
`chunks<=3` y `ley==0`, el generador vio SOLO tesis → decline garantizado.

### 3.2 — El path $0 entrega el pool COMPLETO (scripts/_diag_colapso_tesis.py, key=""):
Comando: `ANTHROPIC_API_KEY="" venv/bin/python scripts/_diag_colapso_tesis.py`
```
[FISCAL-SAT] cuales son las obligaciones del regimen simplificado de conf
   chunks al generador (probe $0, key=''): 10  ->  ley=8  tesis=2
     - ley   Ley_ISR  art=27 ; Codigo_Fiscal_Federacion art=65 ; Reglamento_CFF art=72 ...
[FISCAL-SAT] embargo precautorio cuentas bancarias
   chunks al generador (probe $0, key=''): 10  ->  ley=8  tesis=2
     - ley   Codigo_Fiscal_Federacion art=24 ; Ley_IVA art=24 ; Ley_ISR art=59 ...
[FISCAL-SAT] restriccion temporal CSD
   chunks al generador (probe $0, key=''): 10  ->  ley=8  tesis=2
[COMEX] aranceles piedras preciosas / ley aduanera
   chunks al generador (probe $0, key=''): 10  ->  ley=8  tesis=2
     - ley   Ley_Aduanera art=67. ; Ley_Aduanera art=63-A ; Anexo2delasRGCEpara2026 art=135 ...
```
**Mismas queries que en el log declinaron con 2 chunks → en $0 entregan 10 (8 ley + 2 tesis).**
El corpus está bien, el retrieval está bien. La diferencia es SOLO el paso Haiku.

### 3.3 — Confirmación de que en $0 los chunks-ley NO tienen rerank_score
(scripts/_diag_rerank_score_ausente.py, key=""):
```
ley    rerank_score='<<AUSENTE>>'     Ley_ISR
ley    rerank_score='<<AUSENTE>>'     Codigo_Fiscal_Federacion
... (8 ley, todos AUSENTE)
TESIS  rerank_score='<<AUSENTE>>'     2a./J. 12/2024 (11a.)
=> $0: ningun ley tiene rerank_score => TODOS sobreviven el filtro.
=> prod (Haiku real): todo ley recibe rerank_score; los puntuados 0.0 => ELIMINADOS.
```

---

## 4. POR QUÉ ESTE BUG SOBREVIVIÓ SEMANAS (y por qué te dije "arreglado" sin arreglarlo)

### 4.1 — Genealogía del filtro (de dónde salió)
El filtro "CAMBIO 2" se introdujo el **2026-05-30** en una sesión 100% **VIAL** (título de sesión:
"Truncación 500 caracteres causa fallos búsqueda"). El contexto era: Haiku puntuaba 0/10 a un chunk
de sanción VIAL porque el reranker leía solo `[:500]` y la multa vivía en el char 1100. Ahí el
filtro tenía sentido: en vial, un `rerank_score==0.0` sí significaba "ruido confirmado". **Nació
como un fix vial correcto, pero quedó sin gate.** Cuando meses después se montaron las ramas escudo
(FISCAL/COMEX) con el fix de determinismo (RRF fija membresía, Haiku solo reordena), este filtro
viejo quedó CONTRADICIENDO ese diseño sin que nadie lo notara.

### 4.2 — El falso-verde: el test PAGADO que "cerró" el bug sin verlo
El **HANDOFF_FIX_GLOBAL_2026-08-08_26** declaró "CERRADO — VERDE e2e" apoyándose en el test PAGADO
`scripts/_verif_fix25_e2e.py`. **Ese test solo verifica que las TESIS lleguen al generador**
(líneas 61-73: filtra `tipo=='tesis'`, junta `claves_tesis`, y el veredicto es
`claves_tesis & esperadas`). **NUNCA cuenta cuántos chunks de LEY sobreviven.** Es un test que pasa
en VERDE exactamente mientras la ley se está borrando del pool. El falso-verde perfecto: gasté
dinero real en un e2e que confirmaba lo único que no estaba roto (las tesis, que se reinsertan sin
rerank_score y sobreviven) e ignoraba lo que sí estaba roto (la ley).

### 4.3 — El agujero metodológico (la causa de raíz de la frustración del dev)
**TODA la batería $0 del repo** (`harness_slang_recall.py`, `_spotcheck_comex.py`,
`_spotcheck_fiscal.py`, `_diag_retrieval_estres.py`, todos los `_poc_*`, `_probe_*`) corre con
`api_key=""`. Ese path bypassea `reranker_haiku` → **el pool nunca se mutila en probe** → todo se
ve verde. Cada fix de las últimas semanas (FIX-B metadata, R1g clave-aware, CUOTA_TESIS, FIX #25
query cruda) se validó por este camino y se declaró "VERDE". Todos esos fixes son CORRECTOS en lo
suyo — pero ninguno tocaba el filtro asesino, y ningún probe $0 podía revelarlo. Cuando en el
playbook atribuí declines residuales a "ranking/generación" (memoria: "declines residuales=ranking/
generacion; F3 trajo IEPS no IVA"), estaba mirando el síntoma correcto (generación declina) pero
culpando a la capa equivocada: la generación declina PORQUE el pool llega vacío de ley, no porque
Sonnet falle.

**LECCIÓN DURA (ya registrada en playbook):** un probe $0 con `api_key=""` NO valida el pipeline de
producción cuando el bug vive en un paso Haiku. Todo fix de retrieval en escudo necesita AL MENOS
un probe que SIMULE los `rerank_score` reales, o el "verde" es falso.

---

## 5. EL FIX (aplicar en la sesión nueva — pedir OK antes, toca search.py compartido)

### 5.1 — Cambio de código (Opción A, recomendada)
Gatear el filtro "CAMBIO 2" a `not _es_escudo`. En escudo la membresía del top-8 ya la fijó el RRF
determinista; Haiku solo debe REORDENAR, jamás eliminar. Vial conserva el filtro intacto.

Ubicación: search.py **L3984-3989**. Reemplazo exacto:
```python
        # CAMBIO 2 — Filtrar chunks con rerank_score=0.0 que no fueron inyectados
        # por keyword. SOLO VIAL: en escudo (FISCAL/COMEX) la membresia del top-8 la
        # fija el RRF determinista (fix 2026-08-03); Haiku solo reordena, NUNCA elimina.
        # Dejar que este filtro borre ley con score 0/10 de Haiku colapsaba el pool a
        # solo-tesis en produccion (HANDOFF #27). Vial si evalua score 0.0 = ruido real.
        if not _es_escudo:
            chunks_finales = [
                item for item in chunks_finales
                if item.get("_inyectado_keyword")
                or item.get("rerank_score", "") == ""
                or float(item.get("rerank_score", 1)) > 0.0
            ]
```
(Opción B más conservadora si se prefiere no gatear entero: en escudo preservar todo chunk-ley
`tipo!='tesis'` sin importar rerank_score. A es más limpia y alinea con el diseño de determinismo.)

Verificar que `_es_escudo` está en scope en ese bloque: SÍ (se define en L3655 dentro de
`buscar_con_evaluacion`, y el filtro está en el mismo cuerpo de función). Confirmar con grep antes.

### 5.2 — Construir el probe $0 que FALTABA (crítico — sin esto seguimos ciegos)
Crear `scripts/_probe_filtro_escudo_rerankscore.py`: toma un `chunks_finales` sintético (mezcla
ley + tesis), inyecta `rerank_score=0.0` a mano a los chunks-ley (simula lo que hace Haiku en prod
SIN llamar a la API), y ejercita el filtro L3984 en ambos modos. ASSERT: con el fix, en escudo los
chunks-ley con score 0.0 SOBREVIVEN (pool no colapsa); en vial siguen filtrándose. Este probe
reproduce el bug de producción a $0 y es la no-regresión permanente. Es el instrumento que cierra
el agujero de §4.3.

### 5.3 — Validación (secuencia de 3 puertas)
1. **$0 no-regresión del path limpio:** re-correr `_diag_colapso_tesis.py` → DEBE seguir dando
   8 ley + 2 tesis (el fix no debe romper el camino $0).
2. **$0 reproducción del bug:** correr el nuevo `_probe_filtro_escudo_rerankscore.py` → con el fix,
   escudo preserva la ley con score 0.0; sin el fix (revertir mentalmente) la borraría. VERDE.
3. **PAGADO (pedir OK explícito, ~$0.10-0.20):** re-correr las queries EXACTAS del log con key real
   (reusar/extender `_diag_colapso_tesis.py` pasándole `api_key` real, o adaptar
   `_verif_fix25_e2e.py` **corrigiéndolo para que cuente CHUNKS DE LEY, no solo tesis**). Criterio
   de éxito REAL: el generador recibe ~10 chunks (no 2) y Sonnet RESPONDE sustantivo citando ley,
   no declina. ESTA es la prueba que faltó en el handoff #26.

### 5.4 — Gate vial (no-regresión obligatoria si toca el carril vial)
El filtro SÍ está en código compartido y el fix cambia su comportamiento SOLO en escudo. Probar el
gate a $0: grep que confirme que vial pasa por la rama `if not _es_escudo` (comportamiento viejo,
byte-idéntico). Si el gate $0 confirma que vial es idéntico, por AGENTS.md §1 (no-regresión por
alcance + gate-proof $0) el harness vial NO es obligatorio. Si hay CUALQUIER duda, correr
`tests/harness_produccion.py --si` (12 casos, ~$0.48, pedir OK). El fix es provablemente vial-safe
(vial mantiene el filtro), pero documentar el gate-proof en el commit.

### 5.5 — Commit
`git add search.py scripts/_diag_colapso_tesis.py scripts/_diag_rerank_score_ausente.py scripts/_probe_filtro_escudo_rerankscore.py docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md`
→ `git diff --cached --name-only` (confirmar CERO metadata.json / corpus / backups) →
commit citando este handoff + los probes verdes verbatim. Sanidad: `venv/bin/python -c "import search"`.

---

## 6. ARCHIVOS DE ESTA SESIÓN (ya creados, $0)
- `scripts/_diag_colapso_tesis.py` — reproduce el pool completo por camino $0 (8 ley + 2 tesis).
- `scripts/_diag_rerank_score_ausente.py` — prueba que en $0 la ley no tiene rerank_score.
- `docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md` — sección "FIX GLOBAL CANDIDATO #27" con el diagnóstico.
- (este handoff).
Ubicaciones del bug: search.py L3984-3989 (filtro), L2650-2652 (Haiku asigna score),
L2561-2570 (rama $0 sin score), L3971-3975 (tesis reinsertadas sin score), L3655 (_es_escudo).

## 7. VISIÓN DEL DEV (contexto de por qué esto importa)
El objetivo es que "indexar una librería nueva → correr la automatización" funcione de punta a
punta, y que cuando algo falle el problema sea "falta corpus", NUNCA "el sistema no contesta". Este
fix + el probe con rerank_score simulado convierten esa visión en algo verificable: cierran la
última fuente conocida de "el sistema no contesta" y dejan el instrumento para que no vuelva a
esconderse detrás de un probe $0 falsamente verde.
