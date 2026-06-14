# HANDOFF — Fix de Determinismo (temp=0) + Evals

Fecha: 2026-06-10 (sesión cierre ~18:10)
Bloque cerrado: PASO 2 (checkpoint) + PASO 3 (PARTE A: temp=0) + PASO 4 (evals)

---

## ESTADO

### Commits nuevos (master)
```
6293f80  fix(rag): determinismo pipeline - temperature=0.0 en las 10 llamadas LLM
cc4a531  checkpoint: respaldo obra jun 8-9, pre-fix determinismo
da26201  (baseline previo) grounding remision-juez vs deposito. GEN 26/26
```

### Qué se hizo
- **PASO 2 — Checkpoint ($0):** commit `cc4a531` blinda toda la obra jun 8-9 en git
  (36 archivos, 5016 inserciones). `.env` y `venv/` confirmados FUERA (0 staged).
- **PASO 3 — PARTE A ($0):** commit `6293f80`. Agregado `temperature=0.0` a las
  **10** llamadas `messages.create` de `search.py`. Antes corrían al default de
  Anthropic (1.0) = "tira el dado ~9 veces por consulta". Ahora REPRODUCIBLE.
  - Backup del original: `.backups/20260610_174607_pre_temp0/search.py`
  - `router/retriever_router.py` ya estaba en temp=0.0 (no se tocó).
  - Sintaxis validada con `./venv/bin/python -c ast.parse`. Solo +10 líneas, cero
    cambios de lógica.
- **PASO 4 — Evals (gasto real Anthropic):** medido con temp=0.

### MARCADOR FINAL (temp=0)
```
RECUPERACION (run_eval.py):            32/32 PASS  ✅
GENERACION   (run_eval_generacion.py): 34/35 PASS  ⚠️  (1 FAIL)
```
Outputs crudos:
- `tests/_eval_recuperacion_temp0.out`
- `tests/_eval_generacion_temp0.out`
- `tests/_eval_generacion_report.txt` (detalle por caso)

### Las 10 temperaturas (search.py)
```
@1051  _llamar_hyde            Haiku   HyDE
@1088  _llamar_traduccion      Haiku   Traducción coloquial
@1281  _llamar_step_back       Haiku   Step-Back QE
@1539  _llamar_reranker        Haiku   Reranker
@2992  _regenerar_correcciones Sonnet  Regen con correcciones
@3112  _llamar_sonnet          Sonnet  GENERADOR PRINCIPAL
@3358  _llamar_check           Haiku   Self-check suficiencia
@3420  _llamar_complemento     Haiku   Complemento directo
@3482  _llamar_retry           Haiku   Retry complemento
@3775  _llamar_guardrail       Haiku   GUARDRAIL
```

---

## COSTO

- PASO 2 y 3: **$0** (git + edición de texto, sin LLM).
- Eval RECUPERACION: ~**$0.15** (32 casos, ~1 Haiku/caso).
- Eval GENERACION: ~**$0.80–0.95** (35 casos path real, ~$0.02–0.027 Sonnet/caso).
- **Total sesión: ~$1.00–1.10** de crédito Anthropic.
- Crédito reportado por usuario antes: **$3.51**. Estimado restante: **~$2.40**.

---

## PENDIENTES

### 1. EL ÚNICO FAIL — `sin_tarjeta_multa` — NO es regresión, es GAP REAL preexistente
Query: "No tengo tarjeta de circulación de mi auto particular y me detuvo
tránsito. ¿Qué sanción me corresponde?"

- **Diagnóstico (triage hecho):** con temp=1.0 pasaba por SUERTE (el guardrail a
  veces dejaba pasar). Con temp=0 el guardrail **bloquea de forma consistente**
  → el test ya no ve "multa" → FAIL determinista. El fix NO causó el bug: lo hizo
  VISIBLE y ESTABLE. Es exactamente el síntoma "jun 9 ok / jun 10 roto".
- **Causa raíz:** el modelo cita **Art. 45 Fracc. IV** (existe, sí habla de
  "Tarjeta de circulación vigente" — confirmado en reglamento norm.txt línea 1992),
  pero el chunk recuperado NO trae el texto de la sanción (la multa del Art. 45).
  El guardrail bloquea correctamente una cita sin respaldo en contexto.
- **El problema es de RECUPERACIÓN, no del guardrail.** Falta subir al top el
  chunk del Art. 45 con la multa.

### 2. PARTE B — guardrail-que-reintenta + hard-break de render (Fase 10 del doc)
Es el fix arquitectónico, NO un diff de 2 líneas. Se dejó como commit separado a
propósito. El caso `sin_tarjeta_multa` es el caso de uso #1:
- Guardrail detecta hueco → en vez de CALLAR ("no puedo responder" = el "no
  contesta" que el usuario odia) → debe DISPARAR REINTENTO: buscar más fuerte,
  traer el Art. 45 con su multa, y RECIÉN responder.
- Reconcilia los 2 mandamientos: "PROHIBIDO no responder" + "PROHIBIDO alucinar".
- Hard-break de render (evitar viñetas/párrafo inconsistente) va en el mismo bloque.

### 3. Diferidos previos (no tocar sin pedirlo)
- Latencia ~15-18s/respuesta (real, no 35s; 35s es solo arranque de Streamlit).
- Respuesta larga: ajustar max_tokens / SYSTEM_PROMPT si reaparece truncamiento.

---

## COMANDOS

### Re-correr evals (gasto real Anthropic)
```bash
cd /home/leoncio13_/code/paso-cero
# Recuperación (32 casos, ~$0.15, ~70s):
./venv/bin/python tests/run_eval.py
# Recuperación SIN gastar ($0, valida que carga):
./venv/bin/python tests/run_eval.py --dry
# Generación (35 casos, ~$0.90, ~7 min):
./venv/bin/python tests/run_eval_generacion.py
# Generación, 1 caso:
./venv/bin/python tests/run_eval_generacion.py --limit 1
```

### Reproducir SOLO el caso que falla
```bash
cd /home/leoncio13_/code/paso-cero
grep sin_tarjeta_multa tests/_eval_generacion_report.txt
# Ver el reglamento sobre tarjeta de circulación:
grep -niE -A2 "tarjeta de circulaci" \
  03-clean-normalize/output/normalized/txt/reglamento-de-transito-cdmx_norm.txt
```

### Revertir el fix de temp=0 (si hiciera falta)
```bash
cd /home/leoncio13_/code/paso-cero
git revert 6293f80          # crea commit inverso (limpio)
# o restaurar desde backup:
cp .backups/20260610_174607_pre_temp0/search.py search.py
```

### Verificar estado git
```bash
cd /home/leoncio13_/code/paso-cero
git --no-pager log --oneline -5
git --no-pager diff HEAD~1 search.py   # ver las 10 temperaturas
```

---

## NOTA PARA LA PRÓXIMA SESIÓN
El cimiento (determinismo) está PUESTO, MEDIDO y COMMITEADO. El sistema ya es
reproducible: lo que se prueba es lo que el usuario recibe. NO está "listo para
producción" todavía porque el mandamiento "PROHIBIDO no dar respuesta" aún se
viola en `sin_tarjeta_multa` (guardrail calla en vez de reintentar). Próximo
bloque = PARTE B (guardrail-reintenta), que cierra ese hueco. Empezar por
reproducir el caso, ver qué chunk falta, y diseñar el reintento dirigido ANTES
de tocar search.py (regla dura: no tocar core .py sin aprobación + presentar
diff con impacto/riesgos primero).
