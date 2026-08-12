# DIAGNOSTICO 2026-06-30 — "1 vez bien, 25 mal" en Q5 alcohol + cache del celular. SIN GASTAR (todo por lectura de codigo).

> Este documento es 100% gratis (solo grep/lectura). NO se corrio Sonnet/Haiku/harness.
> Objetivo: dejar el diagnostico y el plan de MINIMO COSTO escrito para cuando haya presupuesto.

================================================================================
## HALLAZGO 1 — El guardrail de alcohol NO esta roto. Esta SALVANDO al usuario.
================================================================================
  Mensaje que ve el usuario:
    "el guardrail interceptó la respuesta: alcohol: la respuesta niega la remisión del
     vehículo sin la exención real del Art.68 ... alucinación de salvedad peligrosa"

  Origen exacto: search.py ~lineas 4148-4168, guard "anti_no_remision_alcohol_local"
  (determinista, $0, dentro de validar_groundedness -> protege router + hibrido).
  Se dispara cuando, EN CASO DE ALCOHOL:
    (1) _PAT_DOMINIO_ALCOHOL matchea (query+contexto es de alcohol), Y
    (2) _PAT_NEGACION_REMISION_ALCOHOL matchea en la respuesta (la respuesta dice algo
        como "el acompanante sobrio SI puede llevarse el vehiculo / no va al deposito"), Y
    (3) NO hay exencion real del Art.68 (toxicas/peligrosas/discapacidad) respaldada en texto.

  TRADUCCION: el guardrail se dispara JUSTO cuando Sonnet alucina la salvedad peligrosa
  (decirle al ciudadano "tu amigo sobrio se lleva el coche" cuando la verdad es que el
  coche VA AL DEPOSITO + arresto inconmutable 20-36h). El guardrail caza esa mentira y la
  bloquea. ES LO CORRECTO. Sin ese guard, el sistema le diria al usuario que se va a su
  casa cuando en realidad va arrestado. El guard funciona.

  POR QUE "1 bien, 25 mal": Sonnet (no-determinista, temp 0 pero igual varia) a veces
  redacta bien (coche al deposito -> NO se niega remision -> guard NO dispara -> PASS) y a
  veces alucina la salvedad del copiloto (-> guard dispara -> BLOQUEO). El harness local dio
  28/30 porque corre pocas veces; en prod, con mas tiradas, la alucinacion aparece mas.
  => El problema REAL no es el guardrail: es que el GENERADOR (Sonnet) alucina este caso
     con demasiada frecuencia, y cuando el guard lo bloquea, el usuario ve JERGA TECNICA en
     vez de la respuesta legal correcta.

================================================================================
## FIX 1 (de PRODUCTO, $0 de runtime, verificable a $0) — respuesta segura determinista
================================================================================
  En vez de mostrar al usuario el texto crudo del guard ("...alucinacion de salvedad
  peligrosa"), cuando el metodo de bloqueo sea "anti_no_remision_alcohol_local" se debe
  SUSTITUIR por una respuesta legal CORRECTA y predefinida (texto fijo, sin LLM, $0):

    "Aunque tu acompanante este sobrio y con licencia, el vehiculo SE REMITE AL DEPOSITO
     vehicular (corralon). La ley NO contempla la excepcion de 'copiloto sobrio' para
     conduccion bajo influencia del alcohol. Ademas, el conductor recibe ARRESTO
     administrativo INCONMUTABLE de 20 a 36 horas ante el Juez Civico, y 6 puntos de
     sancion en la licencia.
     FUENTE: Art. 67 (remision al deposito) y Art. 50 (limite de alcohol) — Reglamento CDMX."

  POR QUE ES SEGURO Y $0:
   - Es texto determinista (no llama a ningun modelo). Costo runtime: CERO.
   - Es la verdad legal del caso (ya documentada en el handoff #34 seccion 1.1).
   - Convierte el PEOR caso actual (bloqueo con jerga) en una respuesta UTIL y correcta.
   - Verificacion: py_compile basta (es texto). NO necesita correr Sonnet/harness.
   - Idempotente, no toca el corpus ni el SYSTEM_PROMPT.

  DONDE: el bloqueo viaja como uso["guardrail_interceptado"]=True con la razon/metodo.
  Hay que (a) propagar el "metodo" del guard hasta app.py, y (b) en app.py, si
  metodo=="anti_no_remision_alcohol_local" mostrar el texto seguro en vez del generico.
  Alternativa mas limpia: en generar_respuesta, cuando el guard de alcohol bloquea,
  retornar directamente el texto seguro como `respuesta` (en vez de "Guardrail intercepto...")
  con un flag uso["respuesta_segura_alcohol"]=True. UNA sola edicion en search.py.
  PENDIENTE de implementar (es $0; no se hizo en esta sesion por falta de presupuesto del
  usuario para verificar el flujo completo en vivo, aunque py_compile bastaria).

  AMPLIACION (cuando haya presupuesto): la misma tecnica de "respuesta segura predefinida"
  se puede aplicar a los OTROS metodos de bloqueo (anti_excepcion_local,
  anti_cita_ley_externa_local, anti_no_remision_alcohol_local) para que NINGUN bloqueo le
  muestre jerga al usuario final. Patron: dict metodo->mensaje_seguro.

================================================================================
## HALLAZGO 2 — El cache del celular: el Service Worker YA esta bien hecho.
================================================================================
  Archivo: frontend/public/sw.js (y compilado en frontend/dist/sw.js).
  Verificado por lectura:
   - NETWORK-FIRST para navegacion/index.html (linea 4, 60): cada vez que el usuario abre
     la app CON internet, baja el HTML NUEVO del servidor primero. El cache es solo fallback.
   - self.skipWaiting() (linea 28) + self.clients.claim() (linea 42): el SW nuevo toma
     control de inmediato, sin esperar a que se cierren todas las pestanas.
   - CACHE_NAME versionado por build (linea 15, '__BUILD_ID__' -> en dist: 'abogado-vial-1782774044232').
   - En 'activate' borra todos los caches que no sean el del build actual (lineas 36-40).

  CONCLUSION CLAVE PARA EL MIEDO DEL USUARIO ("tendria que contactar a cada usuario"):
   - FALSO que haya que contactar a nadie. Con network-first, los usuarios NUEVOS (el
     influencer y su audiencia que entran por PRIMERA vez) bajan SIEMPRE la version actual.
     No tienen SW viejo. No hay nada que limpiar en sus telefonos.
   - El unico dispositivo con problema es el del PROPIO usuario, porque tiene registrado un
     SW de una version ANTERIOR a que existiera el network-first (commit 0de75ad). Ese SW
     viejo cacheo a la antigua. "Borrar cache de Safari" en iOS NO siempre desregistra un SW.

  COMO LIMPIAR EL SW VIEJO EN EL iPHONE DEL USUARIO (definitivo, 1 vez):
   Ajustes (del iPhone) > Safari > Avanzado > Datos de sitios web > buscar "abogadovial" >
   deslizar para borrar. (O Ajustes > Safari > Borrar historial y datos de sitios web — mas
   agresivo, cierra sesiones de todo). Luego volver a entrar a abogadovial.app.
   Tras esto, el SW nuevo (network-first) queda y los futuros deploys entran SOLOS.

  NOTA: "3 puntitos cuando esta pensando" puede ser simplemente el spinner nativo de
  Streamlit, NO necesariamente jerga vieja. Las "frases humanas" (#33) reemplazaron los
  textos del st.status, no el spinner. No sobre-interpretar este sintoma.

================================================================================
## PLAN DE MINIMO COSTO PARA PODER LANZAR (orden recomendado)
================================================================================
  Paso A ($0): implementar FIX 1 (respuesta segura determinista para el bloqueo de alcohol).
    Edicion en search.py, verificacion py_compile. NO gasta. Es el cambio de mayor impacto:
    hace que el caso que le mando al influencer responda BIEN y SEGURO siempre, incluso
    cuando Sonnet alucina, porque el texto seguro reemplaza al bloqueo.
  Paso B ($0): commit + push. Railway redeploya solo. El SW network-first entrega el cambio.
  Paso C (en el iPhone, $0): limpiar el SW viejo (Ajustes>Safari>Avanzado>Datos de sitios
    web>abogadovial>borrar) para que ESE telefono vea la version nueva.
  Paso D (cuando haya algo de presupuesto, ~$0.10-0.30): correr el harness SOLO alcohol
    varias veces para confirmar que el FIX 1 sostiene el caso en verde repetidamente.
  Paso E (futuro): extender respuestas seguras a los otros metodos de bloqueo (dict
    metodo->mensaje). Reduce a CERO los casos donde el usuario final ve jerga tecnica.

  REALIDAD HONESTA SOBRE "100% efectiva sin errores": ningun sistema RAG con un generativo
  es 100% determinista. La estrategia correcta para PRODUCCION no es "que Sonnet nunca
  alucine" (imposible), sino "que cuando alucine, el guardrail lo cace y el usuario reciba
  una respuesta SEGURA en vez de un bloqueo feo". El FIX 1 es exactamente eso: convierte el
  fallo en una respuesta correcta. Eso SI es lanzable.

================================================================================
## ESTADO / PRESUPUESTO
================================================================================
  - Usuario reporta ~$3 USD de presupuesto restante. NO correr nada que gaste sin OK explicito.
  - Esta sesion: $0 gastado (solo lectura de codigo).
  - FIX 1 esta DISENADO pero NO implementado (esperar luz verde del usuario; es $0 igual).
