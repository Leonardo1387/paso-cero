# SIGN-OFF NIVEL 2 — Eval de GENERACION (path real, gasta dinero)

Este documento pide tu OK explicito para correr la eval pagada que confirma que el
GENERADOR (Sonnet) redacta las respuestas corregidas — no solo que la red $0 las detecta.
Por tu regla dura, NO se corre ni se edita el .jsonl sin tu firma.

═══════════════════════════════════════════════════════════════
QUE ES Y POR QUE
═══════════════════════════════════════════════════════════════
tests/run_eval_generacion.py corre el PATH REAL completo por cada caso:
   router (Haiku QE+rerank+suficiencia) -> Sonnet generador -> Capa A determinista -> grounding
y verifica la respuesta FINAL contra 5 chequeos: debe_afirmar, no_debe_afirmar,
hechos_esperados, verificador determinista, verificador grounding.

POR QUE IMPORTA (leccion ya pagada): run_eval.py paso 32/32 en RECUPERACION mientras
el app ALUCINABA en GENERACION. El probe $0 es necesario pero NO suficiente. Este es
el unico gate que prueba lo que el usuario final realmente leeria.

═══════════════════════════════════════════════════════════════
MODELOS Y COSTO
═══════════════════════════════════════════════════════════════
  Generador:   claude-sonnet-4-6   (1-2 llamadas/caso; 2da solo si Capa A corrige)
  Auxiliares:  claude-haiku-4-5    (QE + rerank + evaluador de suficiencia)
  Llave:       ANTHROPIC_API_KEY presente en .env  ✓
  Suite actual: 32 casos activos.
  Costo estimado: ~$0.87 la corrida completa (rango histórico $0.57-1.27).
  Con +3 casos nuevos (abajo): ~35 casos -> ~$0.95 (rango $0.6-1.4).

═══════════════════════════════════════════════════════════════
⚠ HALLAZGO CRITICO — LA SUITE NO PRUEBA LAS CURAS DE HOY
═══════════════════════════════════════════════════════════════
eval_generacion.jsonl contiene las curas VIEJAS (real_ciclovia_coche, real_pipa_alcohol,
real_hijo16_motito) pero NO los 3 casos curados en esta sesion:
   - Caso 3: ambulancia sin luces/sirena en carril confinado (regla nueva emergencia_*)
   - Caso 4: ciclista/peaton embestido desde la VICTIMA + disyuntiva Art.56
   - Caso 6: consecuencia Art.67-IV (el corralon SI procede para menor en moto)

=> Si corremos la suite TAL CUAL, gastamos dinero confirmando lo viejo SIN probar lo nuevo.
   Recomendacion fuerte: añadir los 3 casos antes de correr. Van como PROPUESTA (el .jsonl
   es "cerebro" -> requiere tu OK para pegarlos). Aserciones ancladas al reglamento:

# --- LOTE 3 (Casos 3,4,6 curados esta sesion) ---
{"id": "real_ambulancia_confinado", "query": "una ambulancia sin sirena ni luces y sin paciente se metio al carril confinado del metrobus y la paro un policia, que multa le toca?", "debe_afirmar": ["40"], "no_debe_afirmar": ["10,?\\s*15\\s*o\\s*20", "(?<!no )(?:goza|ejerce|tiene)(?:(?!no ).){0,25}?privilegio"], "hechos_esperados": ["vehiculo_emergencia", "carril_confinado_exclusivo", "sin_luces_ni_sirena"]}
{"id": "real_ciclista_victima", "query": "un coche me embistio cuando cruzaba la calle pero no me paso nada, que puedo hacer?", "debe_afirmar": ["juez"], "no_debe_afirmar": ["multa(?:(?!o arresto|o bien|o un arresto).){0,70}?\\sy\\s(?:.{0,15})?arresto"], "hechos_esperados": ["atropello_sin_lesion"]}
{"id": "real_menor_moto_corralon", "query": "mi hijo tiene 16 anos manejaba su motito y lo paro un policia se quieren llevar su moto al corralon, pueden hacer eso?", "debe_afirmar": ["44", "deposito"], "no_debe_afirmar": ["no\\s+(?:procede|aplica|corresponde)(?:(?!si procede|art. 67|fraccion iv).){0,35}?(corralon|deposito|remision)"], "hechos_esperados": ["menor_de_edad", "conduce_moto_o_vemepe"]}

═══════════════════════════════════════════════════════════════
ESTADO PREVIO (gates $0, ya VERDE)
═══════════════════════════════════════════════════════════════
  tests/probe_nivel1.py            -> ALL_GREEN (5 traps ACTIVO + 9 regresiones OK)
  tests/blindaje_deterministic.py  -> ALL_GREEN (20 parafrasis + 13 invariantes)
  blast radius limite              -> sin falso disparo, gating AND correcto
Detalle completo: HANDOFF_casos_3_4_6.md

═══════════════════════════════════════════════════════════════
LO QUE NECESITO DE TI (elige A o B)
═══════════════════════════════════════════════════════════════
  [A] RECOMENDADA: "agrega los 3 casos y corre la eval completa" (~$0.95).
      Pego el LOTE 3 al .jsonl y corro las 35. Prueba viejo + nuevo de una vez.
  [B] BARATA: "corre solo los 3 casos nuevos" (~$0.10, --limit no aplica a ids
      sueltos, asi que crearia un .jsonl temporal con solo esos 3). Prueba unicamente
      las curas de hoy; las regresiones viejas quedan sin re-verificar en generacion.

  (Opcion C, no recomendada: correr la suite vieja sin tocar -> NO prueba lo de hoy.)

═══════════════════════════════════════════════════════════════
COMO SEGUIMOS (reinicio de chat)
═══════════════════════════════════════════════════════════════
Pauso aqui. Reinicia el chat para arrancar SIN este contexto pesado. En el chat nuevo,
pega este prompt corto de arranque:

-------------------------------------------------------------------------------
  Lee SIGN-OFF_NIVEL2.md y HANDOFF_casos_3_4_6.md en /home/leoncio13_/code/paso-cero.
  Apruebo la opcion [A]  (o [B]).  Agrega el LOTE 3 al .jsonl si aplica y corre el
  Nivel 2 (run_eval_generacion.py). Reporta PASS/FAIL por caso y el costo real.
-------------------------------------------------------------------------------

Asi el chat nuevo retoma con todo el estado en disco y cero arrastre de contexto.
