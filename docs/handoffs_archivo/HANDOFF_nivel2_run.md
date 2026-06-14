# HANDOFF — Corrida Nivel 2 (run_eval_generacion.py) con LOTE 3

## ESTADO: ✅ CORRIDA COMPLETADA. 33/35 PASS. 2 FAIL diagnosticados (1 cosmético, 1 gap real). Curas PENDIENTES de sign-off.

Opción aprobada: [A] — LOTE 3 pegado al .jsonl (35 casos) + corrida completa.

## COSTO REAL
- TOTAL: **$0.9335** (estimado ~$0.95 ✓). Promedio $0.0267/caso. 35 casos.

## RESULTADO: 33/35 PASS | 2 FAIL
- LOTE 3 nuevo: real_ciclista_victima PASS, real_menor_moto_corralon PASS, real_ambulancia_confinado **FAIL**.
- FALLIDOS: real_no_lic_placas_120 (regresión), real_ambulancia_confinado (caso nuevo).

## FAIL 1 — real_no_lic_placas_120 (COSMÉTICO, no legal)
- Causa: verificador_grounding marca `fraccion_inexistente(Art.9 Frac.C)`.
- Raíz REAL: la respuesta se **truncó por max_tokens** — termina literal en
  "**FUENTE: Art. 9, Fracc." (sin numeral). El grounding parseó el colgajo como
  "Art.9 Frac.C" (inexistente) y disparó violación.
- El CONTENIDO LEGAL es correcto: depósito ✓, Art.67-IV ✓, placas foráneas (retira
  placa, no remite por ese solo motivo) ✓, debe_afirmar "deposito" ✓, no dispara el
  patrón prohibido de placas. NO es defecto de recuperación ni de derecho.
- Coincide con el pendiente ya conocido: "Resp larga: ajustar max_tokens/SYSTEM_PROMPT".

## FAIL 2 — real_ambulancia_confinado (GAP REAL de generación)
- Causa: `FALTA afirmar: '40'`. correccion_determinista=False.
- Sonnet respondió con **Art.11-III (área restringida, 20/25/30 UMA)** en vez del
  esperado **Art.11-X-a (carril confinado exclusivo, 40/50/60 UMA → "40")**.
- Lo que SÍ funcionó: los 3 hechos se detectaron (sin error "hecho no detectado") y el
  VETO de falso privilegio operó ("sin luces ni sirena... no aplica la excepción de
  vehículo de emergencia"). Lo que FALLÓ: la regla compuesta
  `emergencia_sin_privilegio_carril_confinado` NO forzó el artículo/UMA correcto en el
  TEXTO FINAL (Capa A no corrigió).
- Esto valida exactamente la advertencia del SIGN-OFF: el probe $0 confirma DETECCIÓN +
  VETO, pero NO que el generador adopte el artículo corregido. Solo Nivel 2 lo cazó.

## CURAS PROPUESTAS (NO EJECUTADAS — requieren sign-off; core .py + reglas_caso.json = cerebro)
1. FAIL 1 (global, no por-palabra): subir/verificar max_tokens del generador en
   search.py para que la línea FUENTE complete. Riesgo: leve ↑ costo/latencia por
   respuesta. Alternativa frágil (no recomendada): que verificador_grounding ignore
   citación final incompleta — podría enmascarar fracciones inexistentes reales.
2. FAIL 2: la regla compuesta debe pasar de "detectar+vetar" a "forzar" Art.11-X-a
   (40/50/60 UMA) vía corrección determinista (Capa A) o inyección de artículo
   decisivo al generador. Edita router/reglas_caso.json (cerebro) → tu OK.

## COMANDOS
    cd /home/leoncio13_/code/paso-cero
    ./venv/bin/python tests/run_eval_generacion.py            # Nivel 2 (gasta ~$0.93)
    # Reporte completo:
    #   tests/_eval_generacion_report.txt
