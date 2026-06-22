# HANDOFF — FIX C (UMA->pesos solo si literal) — LISTO PARA APLICAR EN SESIÓN NUEVA

Fecha base: 16-jun-2026. Origen: `HANDOFF_FIX_9q_federal.md` (FIX C, sección líneas 71-73) +
`DIAGNOSTICO_9q_federal_3q_cdmx.md` (Familia C, Q12 CDMX).
Estado: **FIX A y FIX B YA APLICADOS Y VERIFICADOS ($0). FIX C pendiente.**

Regla de oro: no tocar core `.py` sin OK del usuario. Aplicar código = $0; solo evals/Sonnet cuestan.
Aplicar por ANCLA DE TEXTO (no por nº de línea). Tras cada edición, lint del tool (status ok) basta;
si el usuario aprueba, AST-parse $0. Marca DONE aquí mismo y NO re-revises lo marcado DONE.

---

## ✅ YA HECHO ESTA SESIÓN — NO RE-REVISAR (DONE)

### FIX A — DONE (lint ok + probe 12/12)
- `search.py` `_PAT_EXENCION_RESPUESTA` (ancla `_PAT_EXENCION_RESPUESTA = re.compile(`):
  se QUITARON las 3 alternativas de negación-de-remisión benigna (`no sera remitid`,
  `no va al corralon/deposito`, `no se remite/...`) y se quitó `remision` de la rama
  `no aplica/procede`. Se DEJARON intactas las exenciones peligrosas (`puede llevarse el
  vehiculo`, `permite que...no sea remitid`, `queda/estan exent`, `no aplica/procede
  multa|sancion|incautacion`, `no le incautan/retiran/quitan`). Comentario FIX A inline.
- Efecto: federal Art.95 solo-multa ("solo multa, no hay corralón") ya NO se bloquea.
  Q9 alcohol CDMX (exención peligrosa inventada) SIGUE bloqueado (true positive verificado).

### FIX B — DONE (lint ok + probe 12/12)
- `search.py` helper nuevo `_normalizar_montos(texto)` justo tras `_normalizar_para_match`
  (anclas `_PAT_RANGO_DASH`, `_PAT_VECES_CUOTA`). Colapsa `N-M`/`N–M`/`N—M` -> `N a M`,
  `veces la cuota diaria` -> `veces`, y normaliza espacios.
- Aplicado en CAPA 1 de `validar_groundedness`: `respuesta_n`/`contexto_n` ahora pasan por
  `_normalizar_montos(_normalizar_para_match(...))`.
- `GUARDRAIL_SYSTEM_PROMPT` (CAPA 2 Haiku) endurecido con bloque "EQUIVALENCIA DE MONTOS".
- Efecto: Q3 ("100-150" vs "100 a 150") y Q6 ("30-60" vs "30 a 60") quedan grounded sin
  tocar recuperación ni re-chunkear. Hipótesis del guion CONFIRMADA: no hubo que tocar el router.

### Verificación $0 corrida (ambas verdes)
- `tests/_probe_fixA_fixB_federal.py` -> 12/12 PASS (NUEVO; lo creé esta sesión).
- `tests/_archivo/_probe_fix1_fix2.py` -> 8/8 PASS (regresión histórica; correr con
  `PYTHONPATH=/home/leoncio13_/code/paso-cero` porque el archivo vive en tests/_archivo/ y
  su `parent.parent` ya no apunta al repo root — bug de path del harness, NO del fix).
- Backup pre-fixes: `search.py.bak_pre_fixAB_20260616_141930`.

NO RE-DERIVAR ni RE-EDITAR FIX A/FIX B. Están aplicados y probados.

---

## ⏳ FIX C — POR APLICAR  [riesgo BAJO, GLOBAL, $0]

OBJETIVO: matar la fuga de grounding de Q12 CDMX, donde el modelo INVENTÓ una conversión a
pesos de la UMA ("~$535, $749, $1,070") que NO está en la fuente. El reglamento expresa montos
en UMA / "veces la cuota diaria"; convertir a pesos sin que la cifra en pesos esté literal en
los fragmentos es una alucinación numérica que el guardrail actual no caza.

ARCHIVO: `search.py`, constante `SYSTEM_PROMPT` (ancla: `SYSTEM_PROMPT = (` ~línea 962, el
prompt del generador Sonnet "abogado vial de emergencia"). Es texto concatenado entre paréntesis.

EDICIÓN EXACTA (replace, añadir UNA regla dura en la sección "REGLAS DURAS:"):
  Ancla un renglón existente de esa sección, p.ej.:
    `"- NUNCA inventes artículos. Si no está en el contexto, di que no tienes el dato.\n"`
  e inserta INMEDIATAMENTE DESPUÉS una línea nueva:
    `"- NUNCA conviertas UMA, valor diario de la UMA ni 'veces la cuota diaria' a pesos a "`
    `"menos que el monto en pesos aparezca LITERAL en los fragmentos. Si solo tienes UMA/veces, "`
    `"deja el monto en UMA/veces y NO calcules el equivalente en pesos.\n"`
  (Mantén el patrón de strings concatenados con `\n` al final de cada renglón, igual que el resto.)

POR QUÉ ES SEGURO: es aditivo, no quita ninguna regla existente; solo prohíbe una operación
aritmética que el modelo no debe hacer. No afecta recuperación, montos en UMA, ni FIX A/B.
GLOBAL (aplica a todas las ciudades) y $0 (solo edita el prompt; no corre nada de pago).

VERIFICACIÓN $0: NO requiere eval pagado. Basta:
  1. lint del tool (status ok) + AST-parse si el usuario lo aprueba.
  2. Opcional $0: grep visual de que la frase quedó dentro del literal `SYSTEM_PROMPT`
     (search_files pattern "NUNCA conviertas UMA" en search.py -> 1 match).
  NO correr Sonnet "para ver si quedó". La regla es de prompt; su efecto end-to-end solo se
  observa si el usuario decide pagar una corrida en vivo de Q12 CDMX (eso SÍ gasta Sonnet).

ORDEN/COSTO: 1 sola edición, $0 aplicar, $0 verificar. Riesgo BAJO.

---

## PENDIENTE DE CURADO (no bloquea FIX C; sube robustez) — NO es código
`07-index/CARRETERAS-FEDERAL/mapa_reglamento.json` tiene `remision_enumeracion` VACÍA. Mientras
siga vacía, `verificador_grounding` no puede validar/exonerar remisiones en federal de forma
estructural (queda solo el texto romo, ya relajado por FIX A). Curar la lista taxativa de
remisión al depósito del reglamento federal (anclada a su Art. correspondiente; plantilla =
CDMX `_REMISION_CURADA`/`_ANCLAS_ART67`) deja FIX A doblemente respaldado. Es trabajo de
curado legal (lectura de la fuente), NO de código.

---

## NO TOCAR / VERDADES VERIFICADAS (heredadas + de esta sesión)
- Recuperación del ARTÍCULO funciona en las 12 querys (el modelo cita el art correcto siempre).
- CDMX Q10/Q11/Q12 coinciden con golden; las "omisiones" CDMX del asesor son infundadas.
- Asesor externo se EQUIVOCA en Q9 federal (su Art.45/53 < Art.100 del modelo). No copiar su golden.
- FIX A y FIX B aplicados y probados $0 esta sesión — NO re-derivar.
- Hipótesis del guion (FIX B) CONFIRMADA: NO hay problema de recuperación de montos; NO tocar router.
