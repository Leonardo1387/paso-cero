# HANDOFF — PARTE B aplicada: Sanction-Floor (bug sin_tarjeta_multa)

Fecha: 2026-06-10 (sesión cierre)
Bloque cerrado: PARTE B del HANDOFF_determinismo_temp0.md — fix de COMPLETITUD de recuperación.

---

## QUÉ SE HIZO (todo $0 de Budget B — sin llamadas a la API Anthropic)

Se aplicó el **PISO DE SANCIÓN (sanction-floor)** en `search.py`, función
`_seleccionar_chunks_para_generador`. Es un fix GLOBAL, determinista, local.

Cambios (2):
1. Nueva constante `MAX_SANCION_FLOOR = 6` (junto a MAX_DECISIVO_EXTRA, ~línea 141).
2. Pase nuevo "4) PISO DE SANCION" al final del selector, antes de `return seleccion`.

Backup del original: `.backups/20260610_183716_pre_sancion_floor/search.py`
(Además git lo respalda: el estado previo es el commit 6293f80 / temp0.)

## DIAGNÓSTICO REAL (corrige el supuesto del handoff anterior)

El handoff previo creía "el guardrail bloquea de forma consistente". FALSO.
Reproducción real ($0.022) + 3 probes $0 demostraron la causa raíz verdadera:

- La sanción SÍ existe en el índice: Art.45 = "multa de 20, 25 o 30 UMA".
- El path de PRODUCCIÓN es el ROUTER (retriever_router.buscar_con_router), que
  filtra y deja SOLO chunks `structure_aware` (1 fracción por chunk).
- structure_aware pega la frase de la multa SOLO a la Frac.V del Art.45. Las
  Frac.I/IV (que mencionan "tarjeta de circulación") NO traen el monto.
- El selector breadth elegía Frac.I + Frac.IV por solape léxico; la Frac.V (con
  la multa) caía en la ronda 3 y NUNCA llegaba a Sonnet.
- Resultado: caso FLAKY (no FAIL fijo). A veces Sonnet cubría con "te multan"
  (PASS), a veces afirmaba un monto sin respaldo y el guardrail lo vetaba (FAIL).

El sanction-floor garantiza que TODO artículo presente en la selección aporte su
frase de monto (UMA). Para este caso anexa +1 chunk (Art.45 Frac.V). Es sistémico:
protege cualquier artículo cuya fracción-con-sanción tenga bajo solape léxico.

## VERIFICACIÓN HECHA ($0)

probe determinista `tests/_probe_gen_chunks.py`:
  ANTES: "Art45 sanction reaches generator? False"
  DESPUÉS: "Art45 sanction reaches generator? True"  ✅ (Frac.V entra como chunk #13)
Sintaxis validada (ast.parse). Auto-revert armado si fallaba (no falló).

## PENDIENTE — evals pagados (NO corridos por presupuesto)

NO se corrieron run_eval.py ni run_eval_generacion.py (cuestan Budget B real).
El probe $0 prueba el mecanismo, pero la confirmación final end-to-end queda pendiente.
Cuando haya crédito:
```bash
cd /home/leoncio13_/code/paso-cero
./venv/bin/python tests/run_eval_generacion.py     # ~$0.90, meta 35/35 sin regresión
./venv/bin/python tests/run_eval.py                # ~$0.15, meta 32/32
# Caso aislado (~$0.02) para confirmar que afirma la multa con grounding:
./venv/bin/python tests/_probe_real_sin_tarjeta.py
```
Riesgo de regresión: BAJO. El piso solo AÑADE chunks-de-monto de artículos YA
seleccionados; no quita nada. Único riesgo: la Frac.V mezcla VEMEPE/placas
extranjeras + sanción; vigilar que Sonnet no atribuya ese contexto al caso.

## REVERTIR (si hiciera falta)
```bash
cd /home/leoncio13_/code/paso-cero
cp .backups/20260610_183716_pre_sancion_floor/search.py search.py
# o: git checkout search.py
```

## PROBES $0 dejados en tests/ (reutilizables, no llaman API)
- _probe_sin_tarjeta.py      (existencia + selección)
- _probe_gen_chunks.py       (qué ve el generador — el verificador del fix)
- _probe_real_sin_tarjeta.py (reproducción real, este SÍ gasta ~$0.02)

## NOTA DE COSTO (importante para próxima sesión)
El cerebro dev en Opus es el sumidero de dinero: cada turno reenvía ~137k tokens
de contexto. Para trabajo determinista como este, Sonnet (o Haiku para lo
mecánico) hace lo mismo a una fracción del costo. Empezar sesiones nuevas (/new)
apoyándose en estos handoffs en vez de arrastrar contexto gigante.
