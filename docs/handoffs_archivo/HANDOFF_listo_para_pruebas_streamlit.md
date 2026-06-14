HANDOFF — Paso Cero — ¿CEREBRO LISTO PARA PRUEBAS EN STREAMLIT?
================================================================
Cierre: Junio 2026 | Pregunta del usuario: "¿está el cerebro correcto conectado a
Streamlit para que con TODOS los arreglos de hoy + el PUNTO 2 estén activos en las
pruebas?" — RESPUESTA CORTA: SÍ. Con 1 sola tarea previa (limpiar 1 entrada de caché).
Este documento es la fuente de verdad para arrancar las pruebas.

────────────────────────────────────────────────────────────────────────────
0. VEREDICTO EN UNA LÍNEA
────────────────────────────────────────────────────────────────────────────
El cerebro correcto YA está conectado a Streamlit. Todos los arreglos de hoy
(Capa A ampliada = "punto 2" del asesor, + Format-enforcer Fase D, + sanción-floor)
están en el código que la app ejecuta en vivo. Solo falta limpiar 1 entrada de
caché vieja (pre-arreglos) para que las pruebas reflejen el cerebro actual.

────────────────────────────────────────────────────────────────────────────
1. QUÉ EJECUTA LA APP EN VIVO (verificado leyendo el código, $0)
────────────────────────────────────────────────────────────────────────────
Flujo real cuando un usuario pregunta en Streamlit (app.py):
  1) RECUPERACIÓN  -> estrategia "router" por defecto (app.py:72 ESTRATEGIA_RAG).
     - router/retriever_router.py: Haiku elige artículos + red coloquial determinista
       (router/lexico_coloquial.json) que mata el "una sí y una no" de vocabulario
       ciudadano<->ley. Esto dio 32/32 en RECUPERACIÓN.
  2) GENERACIÓN    -> search_mod.generar_respuesta() (app.py:438 y :904).
     Dentro de generar_respuesta (search.py) corren EN VIVO, en este orden:
       (A) Capa A — router/verificador_caso.py (search.py:3237). Detecta hechos por
           regex contra router/reglas_caso.json y FUERZA la cadena de artículos
           correcta. <-- ESTE es el "punto 2" del asesor. YA está hecho y activo.
       (G) Grounding — router/verificador_grounding.py (search.py:3242). Verifica
           que cada cita "Art.X/Frac.Y" exista en el mapa estructural.
       Si A o G detectan violación -> 1 regeneración dirigida de Sonnet (solo si hace falta).
       (D) Format-enforcer Fase D — _normalizar_a_vinetas() (search.py:3341).
           Normaliza el cuerpo a viñetas "- " ($0, cosmético, con garantía anti-pérdida).
           <-- arreglo de HOY, activo.
       (Guardrail) — intercepción final (search.py:3305) antes de entregar al usuario.
  3) OBSERVABILIDAD -> observabilidad.registrar_query() (app.py:996) escribe 1 línea
     JSON por consulta a 07-index/generacion_log.jsonl (costo, guardrail, corrección,
     tokens). Activo.
  4) DISCLAIMER LEGAL -> componentes_ui.disclaimer_legal() (app.py:678). Activo.

CONCLUSIÓN: la app NO corre un cerebro "viejo". Corre el router + las 3 capas
deterministas + el enforcer de hoy. Las evals verdes (REC 32/32, GEN 26/26) se
corrieron sobre ESTE MISMO path (router), no sobre otro. Confirmado.

────────────────────────────────────────────────────────────────────────────
2. SOBRE EL ANÁLISIS DEL ASESOR EXTERNO (para cerrar el tema)
────────────────────────────────────────────────────────────────────────────
El asesor analizó search.py asumiendo el path HÍBRIDO (reranker Haiku, RRF,
POOL_RERANKER_CAP=35, loop agéntico). PERO LA APP NO CORRE ESE PATH POR DEFECTO
— corre el ROUTER. Por eso:
  - Punto 1 (metadata / chunking jerárquico): ya existe (contexto_global,
    articulos_relacionados, tags_contextuales en los 876 chunks). No aplica.
  - Punto 3 (POOL_RERANKER_CAP=35) y Punto 4 (single-pass / Adaptive RAG):
    son del path híbrido que la app NO usa. No aplican al producto en vivo.
  - Punto 2 (ampliar Capa A / reglas_caso.json): ES el único que toca el path
    real, y YA ESTÁ HECHO hoy (router/reglas_caso.json creció +867 líneas:
    15 hechos, 13 reglas con patrones_regex globales, no parches por-frase).
Resultado: el análisis del asesor NO agrega nada nuevo accionable. Su única
recomendación válida coincide con el trabajo de hoy.

────────────────────────────────────────────────────────────────────────────
3. ESCALACIÓN A HUMANO: DECISIÓN = NO. (y no hay nada que quitar)
────────────────────────────────────────────────────────────────────────────
Decisión del usuario: NO habrá ruta de escalamiento a un abogado humano (inviable
cobrando $175 MXN/mes; no hay equipo de servicio al cliente legal).
Estado del código: NUNCA se implementó escalación a humano. componentes_ui.py
solo tiene disclaimer_legal(). NO hay banner_ruta_humana ni CTA "habla con un
abogado" en ningún lado. => CERO cambios necesarios. Nada que borrar.
NOTA: el disclaimer legal ("no constituye asesoría jurídica profesional...") SÍ se
queda — es protección de responsabilidad civil, no una ruta de escalamiento.

────────────────────────────────────────────────────────────────────────────
4. ÚNICA TAREA PREVIA A LAS PRUEBAS — LIMPIAR 1 ENTRADA DE CACHÉ ($0, sin API)
────────────────────────────────────────────────────────────────────────────
data/cache.db tiene 1 entrada vieja (hits: 0) creada ANTES de los arreglos de hoy:
  query: "no traigo licencia me paro la policia"
  -> En un cache-hit, esta entrada devolvería la respuesta vieja SIN el formato de
     viñetas de hoy (Fase D) y sin las correcciones nuevas de Capa A. Para que las
     pruebas reflejen el cerebro actual, hay que borrarla.
Cómo (elige una):
  a) Borrar solo esa fila:   sqlite3 data/cache.db "DELETE FROM cache_entries;"
  b) O subir REG_VERSION en .env (ej. REG_VERSION=v2) -> invalida toda la caché vieja
     sin borrar el archivo (el código filtra por reg_version, ver cache_db.py:52).
Recomendación: opción (a) — es 1 fila con 0 hits, regenerable, trivial.
(No lo ejecuté yo: requiere tu visto bueno / no quise tocar datos sin permiso.)

────────────────────────────────────────────────────────────────────────────
5. CÓMO PROBAR EN STREAMLIT
────────────────────────────────────────────────────────────────────────────
  source venv/bin/activate
  # (paso 4 primero: limpiar caché)
  streamlit run app.py
COSTOS DE LA PRUEBA (ojo presupuesto):
  - Cada consulta NUEVA cuesta ~2¢ (router Haiku + Sonnet generador). Las cacheadas $0.
  - Probar 10-15 consultas reales ≈ $0.20-0.30. Moderado.
  - NO hace falta correr la suite GEN (~$2-3) para probar en UI.
QUÉ PROBAR (casos del conductor para el piloto Uber):
  - "no traigo licencia me paró la policía" (Art.44 + remisión depósito)
  - "mis placas son de otro estado / foráneas" (Art.62/64)
  - "mi hijo de 16 manejaba su moto, se la quieren llevar al corralón" (44 + depósito)
  - "iba tomado / me hicieron la prueba de alcohol" (50/51)
  - "me multaron por exceso de velocidad" (9 + sanciones)
  - 1 pregunta fuera de tema (ver que el guardrail/disclaimer la manejen bien)
VERIFICAR EN CADA RESPUESTA:
  - Cuerpo en viñetas "- " (Fase D activo).
  - Cita "FUENTE: Art. X" correcta y completa (no truncada).
  - Disclaimer legal al pie.
  - Revisar 07-index/generacion_log.jsonl: 1 línea nueva por consulta con costo real.

────────────────────────────────────────────────────────────────────────────
6. EVALS — ESTADO Y COSTO REAL (corregido)
────────────────────────────────────────────────────────────────────────────
  - tests/run_eval.py (RECUPERACIÓN, router): NO es $0. En path router llama a Haiku
    para seleccionar artículos (~32 casos = ~$0.03-0.10). El modo --dry SÍ es $0
    (solo valida carga, no llama API): ./venv/bin/python tests/run_eval.py --dry
  - tests/run_eval_generacion.py (GENERACIÓN): ~$2-3 (Sonnet por caso). El .jsonl
    creció a 72 casos (antes 26). Correr COMPLETO cuesta más que antes. NO correr sin
    saldo y sin avisar el costo. Es el gate de cierre, no para probar UI.
  - Verde histórico: REC 32/32, GEN 26/26 (sobre los 26 originales; los 72 no están
    todos validados todavía).

────────────────────────────────────────────────────────────────────────────
7. ESTADO GIT (el usuario hace los commits)
────────────────────────────────────────────────────────────────────────────
Trabajo de HOY está SIN COMMITEAR en el working tree:
  M router/reglas_caso.json      (+867 líneas — Capa A ampliada = "punto 2")
  M router/verificador_caso.py   (+regex globales)
  M search.py                    (+Format-enforcer Fase D, +sanción-floor)
Último commit: 6293f80 (determinismo temperature=0.0).
ACCIÓN SUGERIDA: tras validar en Streamlit que todo se ve bien, commitear este lote
como "brain-v1.1: Capa A ampliada + format-enforcer Fase D". (Tú haces el commit.)
REGLA DURA VIGENTE: no tocar archivos del cerebro sin tu aprobación.

────────────────────────────────────────────────────────────────────────────
8. SIGUIENTE FASE (después de validar el cerebro en Streamlit): PWA / APP MÓVIL
────────────────────────────────────────────────────────────────────────────
El usuario YA está aceptado en los programas de desarrollador de Apple y Google
(pagados, vía otra app). Quiere la experiencia lo más cercana a app móvil, con PWA,
lista para producción / para enseñar a Uber.
DECISIÓN ESTRATÉGICA: Web App con PWA primero (instalable, offline-básico,
pantalla completa tipo app), reusando el backend FastAPI (api.py) que ya existe.
NO exponer unit economics a Uber. El cerebro NO se toca: el frontend pega a la API.
Tareas de esa fase (todas $0 de API, son frontend/infra):
  - Frontend web responsive con look&feel de app (no el Streamlit de dev).
  - manifest.json + service worker (PWA instalable, icono en home screen).
  - Deploy estable en Railway con URL para el demo de Uber.
  - Conectar STT/TTS (agente de voz) — construir $0; probar consume saldo de voz.
Ya existen insumos: sketches/001-escudo-oscuro/index.html y
sketches/002-claro-minimalista/index.html (mockups), ESPECIFICACION_APP_MOVIL.md,
DOCUMENTACION_FULLSTACK_APP_STORE.md. Revisar antes de construir el frontend real.

────────────────────────────────────────────────────────────────────────────
9. CHECKLIST PARA "LISTO PARA PRUEBAS EN STREAMLIT"
────────────────────────────────────────────────────────────────────────────
  [x] Cerebro correcto (router) conectado a Streamlit.
  [x] Capa A ampliada ("punto 2") activa en el path en vivo.
  [x] Format-enforcer Fase D activo.
  [x] Grounding + guardrail activos.
  [x] Disclaimer legal activo.
  [x] Logging por-query activo.
  [x] Escalación a humano: confirmado que NO existe (decisión correcta) — nada que quitar.
  [ ] Limpiar 1 entrada de caché vieja (sección 4) — ÚNICO pendiente, $0.
  [ ] (opcional) ./venv/bin/python tests/run_eval.py --dry  -> confirma carga, $0.
Tras el [ ] de caché: LISTO PARA PROBAR EN STREAMLIT.
