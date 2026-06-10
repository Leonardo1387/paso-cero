# HANDOFF — Diagnóstico de las 3 fallas reportadas (run-on, query2, query3)

Fecha: 2026-06-10 · Estado del repo: working tree LIMPIO de pérdidas, ADELANTE del último commit.
Todo este diagnóstico se hizo con git/grep/read = $0 API. No se tocó código.

## VERDAD SOBRE EL "RETROCESO": NO HUBO PÉRDIDA EN GIT
- HEAD = da26201 (7-9 jun). search.py y app.py están MODIFICADOS sin commitear,
  pero los cambios son AVANCES, no retrocesos:
  - search.py: MAX_TOKENS_GENERADOR 400->600 + SYSTEM_PROMPT mejorado (formato VEREDICTO).
  - app.py: +TTS audio, +observabilidad (registrar_query), +disclaimer_legal, +cache mp3.
- El working tree tiene MÁS que el commit (toda la obra de producción jun 8-9 vive ahí).
- Backups intactos: .backups/reglas_caso.json.pre_fraseo_20260609_134655 y 5 carpetas más.
- Conclusión: nada se borró. Lo que ves son 3 comportamientos, no trabajo perdido.

## FALLA 1 — RESPUESTA CORRIDA (no viñetas)  [RENDERING, app.py]
- CAUSA RAÍZ: app.py línea 724 (y ~900 para respuesta en vivo) usa `st.markdown(texto)`.
  En Markdown un salto de línea simple (\n) se COLAPSA a espacio. El SYSTEM_PROMPT pide
  "una idea por línea" => el modelo emite líneas con \n simple => markdown las aplasta
  en un solo párrafo corrido. Por eso sale "...irregular. — El vehículo... — PERO la ley...".
- FIX GLOBAL (una sola decisión, dos opciones):
  (A) En app.py, antes de renderizar: `texto_render = texto.replace("\n", "  \n")`  (hard-break markdown)
      o dividir en líneas y pintar cada una como viñeta "- ".
  (B) O instruir en SYSTEM_PROMPT que emita viñetas markdown reales ("- " al inicio de cada línea).
  RECOMENDADO: (A) — arregla el render sin re-pagar generación; es puramente visual y $0 de riesgo.
- DÓNDE: app.py línea 724 (historial) y la línea equivalente donde se pinta la respuesta recién generada.

## FALLA 2 — QUERY 2 BLOQUEADO (debió contestar como query 1)  [RETRIEVAL/GENERACIÓN]
- Query 2: "cochecito estacionado 20 días, me lo llevó el corralón sin avisarme".
  Es el MISMO caso que query 1 (abandono sin apercibimiento) => debió responder Art.35.
- Log dice: la respuesta propuesta citaba "Art.67 Frac.I". ESO ESTÁ MAL: Art.67 Frac.I es
  remisión por MULTAS NO PAGADAS >30 días, NO por abandono. El abandono entra por
  Art.67 Frac.III -> remite a Art.35 (que exige apercibimiento + 3 días hábiles).
- El guardrail BLOQUEÓ correctamente una cita equivocada. El fallo NO es el guardrail:
  es que el generador ancló en el artículo equivocado.
- CAUSA RAÍZ: varianza de recuperación. Query 1 trajo 26 chunks, query 2 trajo 67.
  Con 67 chunks entró ruido (Art.67 Frac.I de multas) y Sonnet se fue por ahí en vez de
  Art.35. El multi-hop abandono->Art.35 no quedó FORZADO para esa redacción coloquial.
- FIX GLOBAL: en router/reglas_caso.json (o _CATEGORIA_ARTICULOS en search.py), garantizar
  que la categoría "abandono/corralón sin aviso" SIEMPRE inyecte Art.35 como artículo
  obligatorio y lo priorice por encima de Art.67 Frac.I. Es la misma técnica "seed priority"
  ya usada (ver memoria: clase G). NO es código nuevo: es extender el mapa existente.
- VERIFICACIÓN $0: tests/probe_replay.py + probe de recuperación (sin LLM).

## FALLA 3 — QUERY 3 FALSO POSITIVO DEL GUARDRAIL  [GUARDRAIL CONTEXT TRUNCATION]
- Query 3: "inmovilizado 3 semanas, omitiendo notificación previa". Bloqueó la afirmación
  "el reglamento exige notificación escrita previa con 3 días hábiles" — que ES VERDADERA
  (Art.35, texto literal en reglamento-de-transito-cdmx_norm.txt líneas 1549-1551).
- CAUSA RAÍZ: search.py líneas 3754-3758. El guardrail Haiku NO ve los chunks completos:
  ve `chunks[:6]` y de cada uno solo `texto[:300]`. El párrafo del apercibimiento está al
  FINAL del Art.35 (pasado el char 300), así que el auditor recibió un Art.35 mutilado
  sin la frase de "3 días hábiles" => no halló soporte => bloqueó algo correcto.
- FIX GLOBAL (2 cifras): subir ventana 6->12 (alinear con Top-K real) y recorte 300->~1000.
  NO toca SYSTEM_PROMPT ni el escudo de dominio (líneas 3684-3771) que atrapó bien el query 2.
  Riesgo: +tokens en guardrail (Haiku, barato) ~0.3-0.5¢/consulta. Aceptable.
- VERIFICACIÓN $0: probe_replay.py (no llama API).

## ORDEN SUGERIDO DE ATAQUE (cuando el usuario apruebe; con Sonnet, no Opus)
1. FALLA 1 (rendering) — visual, $0 riesgo, arregla la queja más visible (viñetas).
2. FALLA 3 (guardrail 6->12, 300->1000) — quita falsos positivos sin debilitar escudo.
3. FALLA 2 (forzar Art.35 en abandono) — la más delicada; verificar con replay antes de pagar.

## REGLAS DE LA CASA (no romper)
- NUNCA tocar .py core sin aprobación explícita del usuario. Presentar diff, esperar OK.
- Arreglos GLOBALES, no por-palabra. Hacer todo en UN bloque. Backup antes de editar.
- Verificación primero offline ($0): probe_replay.py + suite recuperación. Pagar generación solo al final.

## ESTADO ECONÓMICO (realidad)
- Los ~$500 fueron costo de DESARROLLO acumulado, NO costo por consulta.
- Costo por consulta del producto sigue ~2-3¢. La unit economics NO cambió.
- Diagnóstico forense (git/grep/read) = $0. Solo correr la app o el LLM gasta crédito.
