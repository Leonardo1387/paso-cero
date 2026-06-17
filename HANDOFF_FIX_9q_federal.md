# HANDOFF — Fixes 9q federal (2 familias) — LISTO PARA APLICAR EN SESIÓN NUEVA

Fecha: 16-jun-2026. Diagnóstico fuente: `DIAGNOSTICO_9q_federal_3q_cdmx.md` (LÉELO, no re-derives).
Estado: **DIAGNOSTICADO, NO aplicado.** Requiere aprobación del usuario (regla de oro: no tocar core
.py sin OK). Aplicar código = $0. Solo evals/Sonnet cuestan — NO correr evals "para ver si quedó".

Regla de sesión: aplicar cada edición por ANCLA DE TEXTO (no por nº de línea), AST-parse $0 tras cada
edición, y marcar cada cambio DONE aquí mismo. Si ya leíste un cambio marcado DONE, no lo re-revises.

---

## FIX A — Anti-excepción deja de bloquear "no hay/procede remisión" (infracciones solo-multa)  [riesgo BAJO]

OBJETIVO: que la negación benigna de remisión ("solo multa, no hay corralón") NO se trate como exención
inventada. La negación de remisión PELIGROSA (decir que no procede cuando SÍ procede) ya la gobierna
`verificador_grounding` Patrón C (estructural, por-ciudad). El guardrail de texto romo debe dejar de
arbitrar remisión y quedarse solo con las exenciones de verdad peligrosas (escapar de la multa /
"puede llevarse el vehículo" / "queda exento" / "Art.X lo permite que no…").

ARCHIVO: `search.py`, definición `_PAT_EXENCION_RESPUESTA` (ancla: `_PAT_EXENCION_RESPUESTA = re.compile(`).
QUITAR las 3 alternativas de remisión-negación (las que hoy son líneas 160-162 y la rama "remision" de
la 166). DEJAR INTACTAS: "puede llevarse el vehiculo" (163), "permite que…no sea remitido" (164),
"queda/estan exent" (165), "no aplica/procede (la) multa|sancion|incautacion" (166 SIN "remision"),
"no le incautan/retiran/quitan el vehiculo" (167).

Edición exacta (replace):
  old: `    r"no (?:sera|seria|es|sea)\s+remitid|"` … hasta … `    r"no se (?:remite|remitira|lo llevan|lo incautan|incauta)|"`  (las 3 primeras alternativas)
  new: (eliminarlas)
  Y en la alternativa de "no aplica/procede": cambiar
  `r"no\s+(?:aplica|procede)\s+(?:la\s+)?(?:multa|sancion|remision|incautacion)|"`
  ->
  `r"no\s+(?:aplica|procede)\s+(?:la\s+)?(?:multa|sancion|incautacion)|"`   (quitar solo "remision")

POR QUÉ ES SEGURO RESPECTO AL BUG ORIGINAL Q9 (alcohol CDMX): el caso peligroso "tu amigo sobrio puede
llevarse el carro, Art.51 lo permite, no va al corralón" sigue bloqueado por "puede llevarse el
vehiculo" (163) y "permite que…no sea remitido" (164), que NO se tocan. Verificar con el probe.

REGRESIÓN OBLIGATORIA $0: re-correr `tests/_probe_fix1_fix2.py` (debe seguir 8/8). Añadir 3 casos
nuevos al probe (federal solo-multa) que ANTES bloqueaban y ahora deben pasar:
  - "Te multan; es solo multa, no hay remisión al depósito. FUENTE: Art.95" + contexto Art.95 sin
    "salvo/excepto" -> grounded=True (NO bloquear).
  - Mantener: Q9 "puede llevarse el carro / Art.51 lo permite" + contexto sin exención -> bloquear (True positive).

---

## FIX B — Normalizar montos "N-M" ↔ "N a M" antes de verificar grounding de montos  [riesgo BAJO, alta palanca]

OBJETIVO: que "100-150 veces" cuente como presente cuando la fuente dice "100 a 150 veces". Esto
desbloquea Q3 y Q6 y evita la omisión de Q8, sin tocar recuperación ni re-chunkear.

PASO 0 (barato, $0): localizar el verificador de montos. Buscar en search.py el texto del mensaje de
bloqueo de Q3/Q6 ("NO aparecen en el contexto" / montos) y la función que compara montos citados vs
contexto. Candidatos: el self-check Haiku de CAPA-2 (prompt en ~línea 882 / 3542) y/o un verificador
determinista de montos. Si el bloqueo lo emite Haiku con prompt, el fix es endurecer el prompt para
que trate "N-M", "N–M", "N a M" como equivalentes. Si hay un verificador determinista de montos,
normalizar AMBOS lados antes de comparar:
  - colapsar `(\d+)\s*[-–—]\s*(\d+)` -> `\1 a \2`
  - colapsar espacios; equiparar "veces la cuota diaria" / "veces" .
Implementar como helper `_normalizar_montos(t)` y aplicarlo a respuesta y contexto antes del match.

VERIFICACIÓN $0: probe determinista con pares ("100-150 veces", "100 a 150 veces") y ("30-60","30 a 60")
-> deben matchear. NO correr Sonnet.

CONFIRMAR primero la hipótesis del guion antes de tocar recuperación: si tras normalizar montos los 3
casos quedan "presentes en contexto", NO hay problema de recuperación y no se toca el router. Solo si
NO quedaran presentes, entonces sí investigar co-localización sanción/artículo en chunking (ver
DIAGNOSTICO Familia B, nota estructural).

---

## FIX C — (opcional, baja prioridad) UMA->pesos solo si está literal  [riesgo BAJO]
En SYSTEM_PROMPT (search.py) añadir 1 frase: "NUNCA conviertas UMA o cuota diaria a pesos a menos que
el monto en pesos aparezca literal en los fragmentos." Mata la fuga de Q12 CDMX. Global, $0.

---

## CURADO PENDIENTE FEDERAL (no bloquea los fixes; sube robustez)
`07-index/CARRETERAS-FEDERAL/mapa_reglamento.json` tiene `remision_enumeracion` VACÍA. Mientras siga
vacía, `verificador_grounding` no puede validar remisiones en federal. Curar la lista taxativa de
remisión al depósito del reglamento federal (anclada a su Art. correspondiente, plantilla = CDMX
`_REMISION_CURADA`/`_ANCLAS_ART67`) cierra el flanco de forma estructural. Tras eso, FIX A queda doblemente
respaldado (texto romo + mapa estructural). Es trabajo de curado legal, no de código.

---

## ORDEN SUGERIDO Y COSTO
1. FIX B (mayor palanca: 3 de las 7 fallas) — $0 aplicar, $0 verificar con probe.
2. FIX A (3 fallas) — $0 aplicar, $0 re-correr _probe_fix1_fix2 + 3 casos nuevos.
3. FIX C — $0.
4. Curado remisión federal — $0 (edición de JSON), requiere experto/lectura de la fuente.
NINGÚN paso requiere eval pagado. Solo cuando el usuario lo pida: correr en Streamlit las 9 querys
federales en vivo (eso sí gasta Sonnet por query) para confirmar end-to-end.

## NO TOCAR / VERDADES VERIFICADAS ESTA SESIÓN
- La recuperación del ARTÍCULO funciona en las 12 querys (el modelo cita el art correcto siempre).
- CDMX Q10/Q11/Q12 coinciden con golden; las "omisiones" CDMX del asesor son infundadas.
- Asesor externo se EQUIVOCA en Q9 federal (su Art.45/53 < Art.100 del modelo). No copiar su golden ahí.
