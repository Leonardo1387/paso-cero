# HANDOFF — Cura determinista Casos 3, 4, 6 (cerebro reglas_caso.json)

## ESTADO: ✅ CERRADO a nivel $0 (Nivel 1 + Blindaje ALL_GREEN). Nivel 2 (Sonnet) PENDIENTE de sign-off.

Sesión: cura de 3 de los 4 FAIL detectados en la auditoría previa. El Caso 5 (hidrante)
queda INTOCADO por riesgo de regresión legal (espera sign-off del Patrocinador, Fase 1.1).

## QUÉ SE CAMBIÓ (solo config + tests, CERO core .py)

router/reglas_caso.json — 5 ediciones:
  1. hecho `atropello_sin_lesion`: +patrones perspectiva VÍCTIMA/3ª persona
     ("me embistió", "un coche me atropelló") + excluir víctima-lesionada
     ("me fracturé", "salí herido"). → Caso 4 detección.
  2. +3 hechos atómicos nuevos: `vehiculo_emergencia`, `carril_confinado_exclusivo`,
     `sin_luces_ni_sirena` (para regla compuesta AND). → Caso 3 detección.
  3. regla `menor_no_conduce_moto_vemepe`: +consecuencia Art.67-IV (corralón SÍ procede)
     + prohibido_afirmar contra "no procede corralón". → Caso 6 consecuencia.
  4. regla `red_guardrail_atropello_sin_lesion`: +prohibido_afirmar disyuntiva Art.56
     (multa O arresto, NO se suman). → Caso 4 corrección legal.
  5. +regla compuesta nueva `emergencia_sin_privilegio_carril_confinado` (AND de 3 hechos):
     fuerza Art.11-X-a (40/50/60 UMA), veta falso privilegio Art.13. → Caso 3 corrección.

tests/probe_nivel1.py — +2 traps (ambulancia_confinado, ciclista_victima).
tests/blindaje_deterministic.py — +6 invariantes (3 MALA + 3 BUENA para casos 3/4/6).

## VERIFICACIÓN (protocolo anti-retroceso, RED→GREEN honesto)
- Baseline previo: ambos gates ALL_GREEN.
- RED-before-GREEN: con tests nuevos y SIN tocar cerebro → fallaron EXACTO los 5 casos nuevos
  (ni uno de más), las 3 anclas viejas + 9 regresiones siguieron verdes. Hueco real, aislado.
- Tras las 5 ediciones: ambos gates ALL_GREEN. Cero regresión.
- Blast radius extra ($0): ambulancia legítima (con luces), coche en metrobús, "casi me
  atropella", víctima con lesión, moto sin luces → NINGÚN falso disparo. Gating AND correcto.

## COSTO
- Esta sesión: $0 (solo capa determinista, sin llamadas a Sonnet).
- Nivel 2 pendiente: tests/run_eval_generacion.py ≈ $0.57–1.27 (path real Sonnet).

## PENDIENTES
1. [SIGN-OFF $] Correr Nivel 2 (run_eval_generacion.py) — confirma que el GENERADOR
   redacta la respuesta corregida, no solo que la red detecta. Gasta dinero → requiere tu OK.
   LECCIÓN registrada: run_eval pasó 32/32 mientras el app alucinaba en generación.
2. [SIGN-OFF LEGAL] Caso 5 hidrante: la exención del Art.33 está condicionada a Frac.I
   (Art.30 IV/VII/XIII/XVIII); el hidrante es Art.30-X, NO está en esa lista. Codificarlo
   incondicionalmente crearía una NUEVA respuesta errónea. NO auto-codificar sin experto legal.
3. Prueba humana en Streamlit con la batería de queries propuesta (ver respuesta de la sesión).

## COMANDOS
    cd /home/leoncio13_/code/paso-cero
    ./venv/bin/python tests/probe_nivel1.py            # Nivel 1 $0 → ALL_GREEN
    ./venv/bin/python tests/blindaje_deterministic.py  # Blindaje $0 → ALL_GREEN
    # Nivel 2 (gasta $, requiere sign-off):
    ./venv/bin/python tests/run_eval_generacion.py
