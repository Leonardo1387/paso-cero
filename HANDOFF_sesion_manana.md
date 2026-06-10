HANDOFF — Paso Cero (app abogado vial CDMX) — RUTA CRÍTICA SIGUIENTES PASOS
============================================================================
Cierre: Junio 2026 | Estado: cerebro v1 terminado y blindado parcialmente.
ESTE DOCUMENTO ES LA FUENTE DE VERDAD para la próxima sesión. Léelo completo
ANTES de tocar nada.

────────────────────────────────────────────────────────────────────────────
0. PRESUPUESTO — LEER PRIMERO (condiciona TODO)
────────────────────────────────────────────────────────────────────────────
- Saldo API restante: ~$0.50 USD. ES MUY POCO. Sé quirúrgico.
- Re-correr la suite de GENERACIÓN completa (tests/run_eval_generacion.py, 26 casos)
  cuesta ~$2. >> CON $0.50 NO SE PUEDE CORRER. NO la corras.
- run_eval.py (RECUPERACIÓN) es $0 (sin LLM): se puede correr libremente.
- 1 caso E2E suelto por el path real ≈ 2¢: usar con moderación (máx 3-4 en la sesión).
- BUENA NOTICIA: TODO lo que falta hacer abajo (disclaimer, ruta humana, logging,
  frontend) es $0 de API — es UI/Python que NO llama al LLM. El saldo casi no se toca
  si se respetan las reglas de archivos prohibidos (sección 2).

────────────────────────────────────────────────────────────────────────────
1. ¿CAMBIAR EL MODELO DEL AGENTE A SONNET? — SÍ, ES BUENA IDEA (con 1 matiz)
────────────────────────────────────────────────────────────────────────────
OJO con la ambigüedad de "cerebro" — hay DOS modelos distintos:
  (a) MODELO DEL AGENTE DESARROLLADOR (el que escribe código): hoy = Opus.
  (b) MODELO GENERADOR DE LA APP (el que redacta la respuesta legal): = claude-sonnet-4-6
      dentro de search.py. ESTE NO SE TOCA NUNCA (es parte del cerebro, ver sección 2).

Lo que vas a cambiar es (a), el agente desarrollador: Opus -> Sonnet. VEREDICTO: HAZLO.
  POR QUÉ SÍ:
   - El trabajo que queda es IMPLEMENTACIÓN mecánica y bien especificada (UI Streamlit,
     un módulo de logging aditivo, frontend). NO requiere razonamiento Opus.
   - El trabajo DURO (root-cause de bugs de RAG, distinguir falsos-fallos de bugs reales)
     YA ESTÁ HECHO. Ahí Opus valió la pena; ya no hace falta.
   - Sonnet cuesta una fracción de Opus por token. Para esto, es ahorro puro.
  ÚNICO MATIZ / CUÁNDO VOLVER A OPUS:
   - Si durante la integración reaparece un bug SUTIL del cerebro (no debería, porque la
     regla es NO tocar el cerebro), Sonnet puede tardar más en diagnosticarlo. Si eso
     pasa, es la señal para volver a Opus SOLO para ese diagnóstico puntual.
   - Mientras te limites a UI/logging/frontend (lo de abajo), Sonnet es más que suficiente.

────────────────────────────────────────────────────────────────────────────
2. ARCHIVOS PROHIBIDOS — EL CEREBRO. NO TOCAR. (regla dura)
────────────────────────────────────────────────────────────────────────────
Estos archivos producen la respuesta legal correcta y están en verde (REC 32/32,
GEN 26/26). Modificarlos invalida las evals y exigiría re-correr GEN (~$2, no hay saldo).
NO los edites bajo ninguna circunstancia en los siguientes pasos:

  PROHIBIDO TOTAL:
   - search.py                  (pipeline, prompts, SYSTEM_PROMPT, guardrail, generador)
   - router/verificador_caso.py
   - router/verificador_grounding.py
   - router/retriever_router.py
   - router/reglas_caso.json     (la "perilla" legal — ya calibrada)
   - router/mapa_reglamento.json, router/catalogo_articulos.json, router/lexico_coloquial.json
   - 07-index/embeddings/*       (el índice FAISS + metadata)
   - tests/eval_gold.jsonl, tests/eval_generacion.jsonl  (los casos de verdad)
   - El modelo generador de la app: claude-sonnet-4-6 dentro de search.py. NO cambiarlo.

  REGLA DE ORO: el disclaimer y la ruta humana NO van en SYSTEM_PROMPT (eso es cerebro).
  Van en la CAPA DE PRESENTACIÓN (app.py UI) APÉNDICE a la respuesta ya generada. Así
  cero cambios al cerebro y cero necesidad de re-correr GEN.

────────────────────────────────────────────────────────────────────────────
3. ARCHIVOS PERMITIDOS — LA CÁSCARA (UI + observabilidad)
────────────────────────────────────────────────────────────────────────────
  - app.py  -> SOLO la capa de PRESENTACIÓN (bloques st.*, render del chat, badges,
    pie de página). PROHIBIDO tocar dentro de app.py: la función _recuperar()/despacho
    de ESTRATEGIA_RAG, y la llamada a generar_respuesta(). Esos invocan el cerebro.
    Lo que SÍ puedes editar en app.py: lo que se MUESTRA al usuario (markdown, banners,
    captions, disclaimers) DESPUÉS de obtener la respuesta.
  - NUEVOS archivos que puedes crear libremente (recomendado para no ensuciar app.py):
      * observabilidad.py  (logging por-query de generación — módulo aparte)
      * componentes_ui.py  (disclaimer, banner de ruta humana — funciones de render)
  - tests/ : puedes AÑADIR casos nuevos al jsonl SOLO si luego se va a correr GEN; con
    $0.50 NO se corre, así que NO añadas casos esta sesión (quedarían sin validar).

────────────────────────────────────────────────────────────────────────────
4. ESTADO DEL ROADMAP
────────────────────────────────────────────────────────────────────────────
  Paso 1 — fix q5 + dos evals verdes ............... HECHO
  Paso 2 — commitear base brain-v1 (tag brain-v1) .. HECHO (commit 0e8937b)
  Paso 4 (parcial) — Lote 1: eval 7->26 + reglas de
           riesgo (alcohol/lesionados) + redes guardrail HECHO (commit ce5abe7)
  Paso 4 (parcial) — Fix A: grounding distingue
           remisión-ante-juez vs remisión-al-depósito .. HECHO (commit da26201)
  --------------------------------------------------------------------------
  FALTA:
  Paso 3 — voz (STT/TTS) + frontend (EN PARALELO)
  Paso 4 (resto) — disclaimer + ruta humana, logging por-query
  Paso 5 — gate de lanzamiento pagado

────────────────────────────────────────────────────────────────────────────
5. RUTA CRÍTICA — PASO POR PASO (ordenada por valor/riesgo y respetando $0.50)
────────────────────────────────────────────────────────────────────────────
Hacer en ESTE orden. Los pasos A, B, C son $0 de API. D y E se DIFIEREN hasta tener
más saldo.

PASO A — DISCLAIMER + RUTA HUMANA  [PRIORIDAD #1 · $0 API · riesgo legal mayor]
  Por qué primero: es el riesgo #1 de una app legal de pago (responsabilidad civil).
  Hoy NO existe ningún disclaimer. Es barato y desbloquea el camino a cobrar.
  Instrucciones:
   A.1  Crear componentes_ui.py con 2 funciones de render (Streamlit):
        - disclaimer_footer(): texto fijo "Esta es una orientación informativa basada en
          el Reglamento de Tránsito de la CDMX y NO constituye asesoría jurídica
          profesional. Para tu caso concreto, consulta a un abogado." Render con st.caption
          o st.info al pie de CADA respuesta.
        - banner_ruta_humana(motivo): banner st.warning con un CTA ("Habla con un abogado")
          que se muestre SOLO cuando aplique (ver A.3).
   A.2  En app.py, en el bloque de render de la respuesta del asistente (ahí donde hoy se
        hace st.markdown(texto) y los badges, ~líneas 690-748), llamar a:
          - disclaimer_footer() SIEMPRE, después del texto de la respuesta.
          - banner_ruta_humana(...) condicionalmente (A.3).
        NO tocar la lógica que OBTIENE la respuesta; solo lo que se MUESTRA.
   A.3  Condición de escalamiento a humano (usar señales que YA expone el cerebro, sin
        tocarlo): mostrar la ruta humana cuando CUALQUIERA de:
          - meta_loop.get("bloqueado") == True   (loop agéntico sin evidencia)
          - uso.get("guardrail_interceptado") == True  (guardrail bloqueó)
          - meta_loop.get("suficiente") == False
        Estas claves ya vienen en el meta/uso que app.py recibe hoy. Cero llamadas extra.
   A.4  Verificación ($0): levantar Streamlit (streamlit run app.py), hacer 1 pregunta
        normal (ver disclaimer al pie) y 1 pregunta sin evidencia / fuera de tema (ver el
        banner de ruta humana). NO se necesita la suite GEN.

PASO B — LOGGING POR-QUERY DE GENERACIÓN  [$0 API · auditoría + unit economics]
  Hoy 07-index/rag_audit_log.jsonl solo registra el LOOP de recuperación, NO la decisión
  final. Falta loguear: veredicto redactado, costo_usd, input/output tokens,
  correccion_determinista (uso.get), guardrail_interceptado, hechos detectados, timestamp.
  Instrucciones:
   B.1  Crear observabilidad.py con registrar_query(query, respuesta, uso, meta_loop) que
        escriba 1 línea JSON a un archivo NUEVO (ej. 07-index/generacion_log.jsonl). NO
        escribir al rag_audit_log.jsonl existente (ese lo maneja el cerebro).
        Toda la data ya está en los dicts `uso` y `meta_loop` que app.py recibe; solo se
        serializan. Cero llamadas al LLM.
   B.2  En app.py, tras renderizar la respuesta, llamar registrar_query(...). Punto único.
   B.3  Verificación ($0): hacer 2-3 preguntas en Streamlit y confirmar que se escriben
        líneas en 07-index/generacion_log.jsonl con costo y veredicto.

PASO C — FRONTEND  [$0 API · pulido de producto]
  Mejorar la UI Streamlit para experiencia de usuario final (no es el cerebro): layout,
  copy, estados de carga, manejo de errores visibles, branding. Todo en app.py capa de
  presentación + posibles componentes nuevos. NO tocar el despacho de recuperación.
  (Si más adelante se migra a un frontend web real —React/Next— el cerebro se expone vía
  una API que llama a search.buscar_con_evaluacion/generar_respuesta SIN modificarlas.)

PASO D — VOZ (STT/TTS)  [DIFERIR: construir es $0, PROBAR consume API de Whisper/TTS]
  El scaffolding (integrar Whisper STT + TTS) se puede CONSTRUIR con $0 de dev, pero
  PROBARLO de extremo a extremo consume saldo de la API de voz. Con $0.50 es arriesgado.
  Recomendación: dejar el código listo, pero posponer las pruebas con audio real hasta
  recargar saldo. Construir en paralelo a A/B/C; no bloquea nada.

PASO E — GATE DE LANZAMIENTO PAGADO (Paso 5)  [DIFERIR: requiere correr GEN ~$2]
  El gate de pago EXIGE re-correr la suite GEN completa (verde) + idealmente ampliar a
  30-40 casos + prueba adversarial (prompt injection). Todo eso cuesta API que hoy no hay.
  NO intentar con $0.50. Recargar saldo primero.

────────────────────────────────────────────────────────────────────────────
6. ¿EL CEREBRO ESTÁ 100% LISTO? (recordatorio honesto)
────────────────────────────────────────────────────────────────────────────
- SÓLIDO para montar voz/frontend encima: SÍ. Dos evals en verde (REC 32/32, GEN 26/26),
  3 capas de seguridad funcionando (verificador determinista $0, guardrail LLM, grounding).
- LISTO PARA COBRAR: TODAVÍA NO. Faltan: disclaimer+ruta humana (Paso A, este handoff),
  logging (Paso B), y para el gate de pago: más cobertura de eval + prueba adversarial.
- La generación es NO DETERMINISTA (el set de fallos variaba entre corridas). 26/26 prueba
  esos 26 escenarios, no infalibilidad fuera de muestra.

────────────────────────────────────────────────────────────────────────────
7. REGLAS DE TRABAJO DEL USUARIO (no negociables)
────────────────────────────────────────────────────────────────────────────
- Salida SIEMPRE en español.
- NO modificar archivos del cerebro (sección 2) sin aprobación explícita. Presentar
  propuesta con impacto + riesgos y ESPERAR visto bueno. El usuario hace los commits.
- Frustración #1: el sobre-análisis. Proponer fixes GLOBALES, no parches palabra-por-palabra.
- Verificar cambios DETERMINISTAS OFFLINE (sin re-correr GEN). Solo correr GEN antes de un
  commit de cierre y AVISANDO el costo. Con el saldo actual ($0.50): NO correr GEN.

COMANDOS ÚTILES:
  source venv/bin/activate
  streamlit run app.py                      # probar UI ($0, sin pruebas que llamen LLM caro)
  ./venv/bin/python tests/run_eval.py       # RECUPERACIÓN ($0)
  # NO: ./venv/bin/python tests/run_eval_generacion.py  (cuesta ~$2, sin saldo)
  git log --oneline -5                      # último: da26201 (Fix A)
