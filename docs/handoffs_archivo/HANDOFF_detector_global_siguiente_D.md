# HANDOFF — Detector global (FALLA E) cerrado · siguiente: D + escenarios consultor

> Sesión 13-Jun-2026. 0 tokens de contexto al abrir. Lee este archivo y NADA MÁS para arrancar.

---

## ⛔ CÓMO CONFIAR EN ESTE HANDOFF SIN QUEMAR CONTEXTO (léelo primero)

El usuario aplica el handoff PARA AHORRAR. Su queja real: cada sesión nueva yo
"re-audito" la sesión anterior (releo metadata.json, re-diagnostico) para confiar en
el handoff, y AHÍ se va el dinero/contexto. **No lo hagas.**

Este handoff es auto-certificable. Para confiar en su estado NO releas el corpus ni
re-diagnostiques. Corre **UN solo comando $0** y mira el número:

```bash
cd /home/leoncio13_/code/paso-cero && source venv/bin/activate
python tests/banco_verificacion_cero.py    # debe imprimir: TOTAL: 11/11 verdes  (EXIT 0)
```

- Si da **11/11 verde** → el estado de abajo es CIERTO, NO verifiques nada más, ve directo a "QUÉ SIGUE".
- Si da rojo → algo cambió desde el cierre; SOLO entonces investiga, empezando por el rojo.

Eso es todo. No abras metadata.json, no leas los 876 chunks, no re-corras diagnósticos.
El banco es la prueba determinista de que lo cerrado sigue cerrado.

---

## ESTADO AL CIERRE (qué quedó hecho, verificado, $0)

**FALLA E — "parche por-frase" en el detector — CERRADA.** Era la causa real del
"arreglas y nada cambia".

Diagnóstico (confirmado, no corazonada):
- El MOTOR `router/verificador_caso.py` siempre fue global y determinista.
- El CONOCIMIENTO en `router/reglas_caso.json` eran LISTAS DE FRASES literales escritas
  a mano. El detector hacía `frase_literal in query`. Cada "fix" agregaba LA FRASE EXACTA
  que falló (el propio JSON lo confesaba: "se agrego tras la falla real 'mi hijo tiene 16'").
  La siguiente redacción caía igual. Por eso se sentía que el fix no se aplicaba.
- Antes del fix, el detector del escenario menor-VEMEPE daba **4/11** redacciones. El hueco
  estaba en DOS detectores: edad (`menor_de_edad`) Y vehículo (`conduce_moto_o_vemepe`,
  no tenía "manejo moto" ni "patín del diablo").

Qué se hizo (riesgo bajo, $0, backup en `.backups/20260612_140841_fix_B_detector_global/`):
1. `verificador_caso.py` → `detectar_hechos()` ahora soporta, ADEMÁS de `patrones`
   (literales, retrocompatibles), campos nuevos por hecho:
   `patrones_regex`, `excluir_regex`. Cambio aditivo: regex inválida se ignora, nunca rompe.
2. `reglas_caso.json` → al hecho `menor_de_edad` se le agregó `patrones_regex` que entiende
   CUALQUIER edad 0-17 (acotada numéricamente → adulto 18/35/40/50 NO dispara) + parentescos
   + "menor". A `conduce_moto_o_vemepe` se le amplió vocabulario + regex `\bmoto\b`.
   **Se conservaron los 27+15 patrones literales originales** (assert: 0 perdidos).
3. Resultado: banco **11/11 verde** (menor_vemepe 8/8, controles adulto 3/3 → sin falsos+).

**Doc corregido (riesgo cero):** `HANDOFF_PRODUCCION_arreglos.md` líneas 77/83-84 afirmaban
FALSAMENTE que "no hay norma que prohíba a un menor conducir VEMEPE / el agente estuvo más
correcto que el consultor". **Era una mina:** ordenaba a la sesión siguiente NO arreglar el
escenario 6. Verificado contra el texto literal del corpus:
- chunk `b57ca05f` (Art.44-I-a): "Las motocicletas y VEMEPE no podrán ser conducidos por
  personas menores de edad".
- chunk `3462ecfb` (Art.67-IV): remisión al depósito por transgredir Art.44-I-a.
La cadena Art.44-I-a → Art.67-IV → corralón ESTÁ COMPLETA. **El consultor tenía razón.** Ya
quedó corregido en ese .md con la verdad y la fecha.

**Banco $0 nuevo:** `tests/banco_verificacion_cero.py`. Corre cada escenario del consultor en
varias redacciones contra el detector REAL. Red/verde determinista, exit 0/1, sin API. Es la
red de seguridad: antes de declarar "listo" o pagar una eval, debe estar 100% verde.

---

## QUÉ SIGUE (en orden; pedir OK antes de tocar core .py)

**D) Format-enforcer — viñetas consistentes.** $0. Causa ya diagnosticada (no re-diagnostiques):
- `SYSTEM_PROMPT` (search.py ~l.926) pide "una idea por línea" pero NO obliga marcador (•/-).
- El self-check (`search.py:3270`) PEGA `_complemento` en prosa corrida DESPUÉS de la respuesta.
- Cuando Capa A corrige, REGENERA con otro estilo.
Fix = endurecer el prompt (exigir viñeta "- " por ítem) + un post-procesador determinista que
normalice a viñetas al final. Sin costo de API. Presentar el cambio de prompt + el enforcer al
usuario antes de tocar search.py.

**Luego: los otros fallos del consultor — MISMO patrón (selección de fracción/artículo), uno por
uno, como escenarios NUEVOS en el banco $0.** NO reventar el alcance; cerrar uno, banco verde,
siguiente. Cada uno: probar la(s) redacción(es) → si el detector/regla no lo cubre, fix GLOBAL
(regla compuesta o regex), NO la frase exacta. Lista (golden verificado por el consultor):
- Paso cebra: usuario "quedé atorado sobre el paso peatonal en rojo" → debe ser **Art.11 Frac.I**
  (invadir cruce peatonal, 20/25/30 UMA), NO Art.10 Frac.VI (10/15/20). Colisión semántica.
- Insultos al oficial: **Art.7 Frac.I** → la sanción real es **20/25/30 UMA y NO da puntos**
  (remite a autoridad competente). El modelo dio 10/15/20 + 3 pts (mezcló reglas adyacentes).
- Banqueta "me subí tantito para pasar" = CIRCULAR → **Art.11 Frac.III inciso a)** (20/25/30 +3pts),
  NO Art.30 Frac.I (estacionar, multa baja). Confundió "circular" con "estacionar".
- Parquímetro placas foráneas 3h vencidas: el MISMO Art.33 dice que tras >2h inmovilizado sin
  pago **SÍ procede corralón**. El modelo cortó la lectura antes de ese párrafo (párrafo anidado).
- Metrobús, reparación en carril confinado: **Art.11 Frac.X inciso c)** (20/25/30 +3pts), no el
  Art.29 general. Jerarquía espacial: el incidente ocurre DENTRO del carril exclusivo.

**NO TOCAR ESTA SESIÓN (el usuario lo pidió explícito):** el problema del guardrail. El usuario
observó que ~30% de queries entran a guardrail y sospecha que algo está mal en la ARQUITECTURA
del "cerebro" del agente (no en el guardrail en sí — el guardrail interceptando es un acierto).
**Él va a re-plantear esto la próxima sesión.** Cuando lo haga, ESE es el tema grande. Por ahora
solo queda anotado; no le dediques contexto.

---

## REGLAS DURAS (de MEMORY/USER, respétalas)
- NUNCA cambiar core .py sin OK del usuario: presentar impacto+riesgo y esperar. (.md y .json de
  reglas = riesgo bajo, pero igual avisa qué cambias.)
- Fixes GLOBALES, no por-frase. El over-analysis es la frustración #1.
- PRESUPUESTO al límite (~$550). Aplicar código = $0. Solo cuestan evals y Sonnet. NO correr
  evals pagadas sin pedirlo; agotar probes/banco $0 primero.
- Disciplina de escritura segura: backup → cambio aditivo con ancla única → assert que no se
  perdió ningún patrón → re-correr banco → KEEP/AUTO-REVERT.

## ARCHIVOS CLAVE (para no buscar a ciegas)
- `tests/banco_verificacion_cero.py` — banco $0, la prueba de estado. Agregar escenarios aquí.
- `router/verificador_caso.py` — MOTOR del detector (soporta patrones / patrones_regex /
  excluir / excluir_regex por hecho). `detectar_hechos()`, `articulos_garantizados_por_hechos()`.
- `router/reglas_caso.json` — CONOCIMIENTO (la "perilla" editable sin código). Hechos + reglas.
- `HANDOFF_PRODUCCION_arreglos.md` — taxonomía FALLA A/B/C/D + verdad jurídica verificada vs
  corpus + ubicaciones de código en search.py. (Su escenario 6 YA está corregido.)
- `search.py` — todo el pipeline. SYSTEM_PROMPT ~l.926, self-check l.3270/3367 (relevante para D).
- Corpus: `07-index/embeddings/metadata.json` (876 chunks; campo id = 'id'). NO releer salvo
  que un escenario nuevo lo exija puntualmente.

## ARRANQUE
```bash
cd /home/leoncio13_/code/paso-cero && source venv/bin/activate
python tests/banco_verificacion_cero.py     # 11/11 verde = handoff confiable, sigue con D
# skill: skill_view(name='rag-pipeline-local') solo si necesitas un reference puntual.
```
Primera acción: confirmar 11/11 verde, luego proponer D al usuario (no aplicar sin OK).
