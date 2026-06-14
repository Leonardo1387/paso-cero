# HANDOFF — Cierre de los 2 FAIL del Nivel 2 (sign-off aplicado)

## ESTADO: ✅ AMBOS FIXES APLICADOS Y VERIFICADOS END-TO-END (path real router→Sonnet→Capa A).
Sign-off del usuario: "apruebo los fixes de los 2 fails". Ejecutados.

## QUÉ SE TOCÓ (cerebro + core, con backup)
- Backup íntegro previo: `.backups/20260609_130733_2fails_signoff/` (search.py + reglas_caso.json).

### FAIL 1 — real_no_lic_placas_120 (cosmético: FUENTE truncada) — search.py
- Causa raíz: `max_tokens=400` hardcodeado en las DOS llamadas Sonnet cortaba la
  respuesta más rica (multi-infracción) a mitad de la línea FUENTE
  ("FUENTE: Art. 9, Fracc."), colgajo que grounding parseaba como
  `fraccion_inexistente(Art.9 Frac.C)`.
- Fix GLOBAL (no por-palabra): nuevo knob único `MAX_TOKENS_GENERADOR = 600`
  (search.py:155) usado por generador principal (search.py:3113) y por la
  regeneración dirigida de Capa A (search.py:2993). Se evitó el parche frágil de
  que grounding ignore citas truncadas (habría enmascarado fracciones inexistentes reales).
- Riesgo: leve ↑ costo/latencia SOLO en respuestas que lo necesitan; el resto (~170 tok) no cambia.

### FAIL 2 — real_ambulancia_confinado (gap real: "detectar+vetar" → "FORZAR") — router/reglas_caso.json
- Regla `emergencia_sin_privilegio_carril_confinado`.
- Causa raíz: `debe_contener.any` incluía el token laxo `"art. 11"`. La respuesta
  ERRÓNEA (Art.11-III, área restringida, 20/25/30 UMA) lo satisfacía → la regla
  aplicaba pero NO encontraba violación → no se inyectaba corrección → quedaba el monto malo.
- Fix (forzar):
  1. `debe_contener` ahora exige la SEÑAL DECISIVA del resultado correcto:
     `["fraccion x","frac. x","fracc. x","40, 50","40,50","40 50"]`. Si la respuesta
     no la trae, dispara `informacion_faltante` → regeneración que inyecta
     `afirmacion_correcta` → FUERZA Art.11-X-a (40/50/60 UMA).
  2. Nuevo `prohibido_afirmar` que veta el monto erróneo `20,?\s*25\s*[oy]\s*30`
     (con `excepto_si_contiene` contrastivo para no cazar el 40/50/60 correcto).
  3. `_doc` actualizado documentando el upgrade.
- Blast radius: nulo fuera del escenario triple (los 3 hechos son de uso exclusivo
  de esta regla compuesta).

## VERIFICACIÓN (dos niveles, según lección "$0 probe GREEN ≠ generación pasa")
1. Probe $0 (verificadores aislados): reproduce ambos bugs y confirma la lógica. GREEN.
2. Path REAL dirigido (router→Sonnet→Capa A+grounding) sobre los 2 casos que fallaban:
   **2/2 PASS, costo real $0.1018**.
   - real_no_lic_placas_120: PASS, correc_det=True. FUENTE completa:
     "Art. 9, Fracc. I — Art. 44, Fracc. I — Art. 67, Fracc. IV — Art. 62". Sin colgajo.
   - real_ambulancia_confinado: PASS, correc_det=True. Emite
     "Art. 11, Fracc. X, inciso a) — 40, 50 o 60 UMA + 6 puntos". "40" presente; veto privilegio intacto.

## PENDIENTE (decisión del usuario — NO ejecutado sin OK)
- Re-correr la suite COMPLETA de Nivel 2 (35 casos) como gate canónico de regresión:
      cd /home/leoncio13_/code/paso-cero
      ./venv/bin/python tests/run_eval_generacion.py        # gasta ~$0.93
  Esperado: 35/35 (los 33 que ya pasaban + los 2 reparados). Justificación de re-correr
  todo: confirmar que el knob de 600 tok y la regla endurecida no introdujeron regresión
  en ningún otro caso. Costo ~$0.93. Alternativa: confiar en la verificación dirigida ya hecha.

## ARCHIVOS
- search.py (líneas 155, 2993, 3113)
- router/reglas_caso.json (regla emergencia_sin_privilegio_carril_confinado)
- Backup: .backups/20260609_130733_2fails_signoff/
