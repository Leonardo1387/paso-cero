# HANDOFF — Paso Cero · LIMPIEZA + MULTI-CIUDAD (post Bloque 3)
Fecha: jun 2026.  LEER ESTO PRIMERO. No re-diagnosticar lo ya cerrado.

═══════════════════════════════════════════════════════════════
## START HERE (estado al abrir sesion)
═══════════════════════════════════════════════════════════════
- BLOQUE 2 (guardrail de dominio): CERRADO ✅ (ver HANDOFF_BLOQUE2.md).
- BLOQUE 3 (presupuesto-de-chunks): CERRADO ✅ SIN tocar core. Evidencia $0 abajo.
  Resultado: el chunk decisivo SOBREVIVE al corte en los 6 escenarios probados,
  tanto en el piso $0 como bajo carga prod simulada. NO hay fix que aplicar.
- SIGUIENTE TRABAJO: en ESTE orden ->
    (1) LIMPIEZA de codigo/artefactos sobrantes (seccion "LIMPIEZA").
    (2) MULTI-CIUDAD: cablear el sistema para N reglamentos (seccion "MULTI-CIUDAD",
        marcada CRITICA). Es lo importante; arrancar aqui despues de limpiar.

## REGLA DE PRESUPUESTO (critica — leer siempre)
- Lo unico que gasta es CADA TURNO del agente dev en Opus (~$1.6 input/turno, ~110k tok)
  y las llamadas Sonnet/Haiku con key REAL. El flujo del abogado y TODOS los probes
  locales (key vacia) cuestan $0.
- Aplicar codigo = $0. Comprimir trabajo en bloques de execute_code. No correr evals
  pagados sin que el usuario lo pida. Sugerencia abierta: bajar dev de Opus a Sonnet.
- REGLA DURA: no cambiar core .py sin aprobacion del usuario — presentar impacto+riesgos
  y ESPERAR. (En Bloque 3 no hubo que tocar core, por eso se cerro sin pedir aprobacion.)

═══════════════════════════════════════════════════════════════
## BLOQUE 3 (CERRADO) — presupuesto-de-chunks. Evidencia $0. NO repetir.
═══════════════════════════════════════════════════════════════
CORRECCION DE MODELO MENTAL (importante para no re-derivar):
El plan original (HANDOFF_BLOQUE2.md) asumia la ruta HIBRIDA (FAISS+BM25+RRF+
reranker, Top-K=12 / pool=25). PERO la app corre la ruta ROUTER por default:
    app.py: ESTRATEGIA_RAG = os.environ.get("ESTRATEGIA_RAG","router")  (linea ~72)
    app.py _recuperar() -> router.retriever_router.buscar_con_router()   (linea ~86)
En la ruta ROUTER NO existe Top-K/reranker pool. El UNICO corte que decide que ve
Sonnet es:
    search._seleccionar_chunks_para_generador()   (search.py ~2960, "Fase B")
    perillas: MAX_CHUNKS_GEN=12 (breadth) + MAX_DECISIVO_EXTRA=6 (cross-ref remision)
              + MAX_SANCION_FLOOR=6 (garantiza la frase de monto UMA por articulo).
Pipeline LIVE real:
    buscar_con_router (router Haiku + red coloquial $0 + red BM25 $0 -> interleave
    round-robin por articulo) -> generar_respuesta -> _seleccionar_chunks_para_generador
    -> reorden anti-Lost-in-the-Middle -> Sonnet.

PROBE $0 (la unica evidencia necesaria; re-correr solo si se sospecha regresion):
    cd /home/leoncio13_/code/paso-cero
    ANTHROPIC_API_KEY= OPENAI_API_KEY= ./venv/bin/python tests/_probe_bloque3_presupuesto.py
Mide, para 3 queries multi-articulo, la posicion del chunk DECISIVO en (a) el pool
interleave del router y (b) la seleccion final que ve Sonnet, en DOS escenarios:
PISO $0 (router Haiku devuelve [] con key vacia) y CARGA PROD (monkeypatch de
_router_haiku con un set realista de muchos articulos, $0, sin pagar Haiku).

RESULTADO (6/6 SOBREVIVE ✓):
  Q7 zona escolar +40% fotomulta   -> Art.9 Frac.VII: pool pos 2/1, seleccion pos 1.
  multi sin-licencia+placas+alcohol -> Art.67 Frac.I : pool pos 3, seleccion pos 3.
  multi celular+sentido contra+alto -> Art.8 Frac.IV : pool pos 0/2, seleccion pos 2.
  Bajo carga prod el pool crece (56->119, 99->109, 44->87 chunks) pero la seleccion
  final se mantiene en 12-13 chunks y el decisivo NUNCA se cae. El round-robin del
  router + el breadth round-robin de Fase B garantizan >=1 chunk por articulo
  prioritario ANTES de llenar cupo, por eso un chunk de baja superposicion lexica
  no compite por posicion: entra por su articulo.
CONCLUSION: el riesgo "el router agrega muchos articulos -> el decisivo se cae del
Top-K" NO se materializa en la arquitectura actual. La hipotesis del Top-K/reranker
pool era de la ruta hibrida, que NO esta LIVE. Cero cambios de core. Cerrado.
PITFALL: si el probe sale VACIO (comando mal armado / sin ./venv/bin/python) NO
interpretar como regresion. Solo evaluar si la salida contiene "SOBREVIVE"/"CAE".

═══════════════════════════════════════════════════════════════
## (1) LIMPIEZA — codigo/artefactos sobrantes. $0. Hacer ANTES de multi-ciudad.
═══════════════════════════════════════════════════════════════
OBJETIVO: dejar el repo legible antes de la cirugia multi-ciudad. NADA de esto toca
logica del abogado. REGLA: antes de borrar un archivo, confirmar con search_files que
NINGUN .py vivo lo importa/referencia. Mover, no borrar, ante la duda (a _archivo/).

A) BACKUPS .bak redundantes (8 archivos, ~1.2 MB). Conservar solo el ultimo bueno de
   cada archivo; el resto es ruido de iteraciones cerradas:
     search.py.bak            (Bloque 2 — el ultimo bueno; CONSERVAR como red de Bloque2)
     search.py.bak_fix1_fix2  (stale, borrar)
     search.py.bak_pre_opts   (stale, borrar)
     07-index/embeddings/metadata.json.bak   (591 KB — verificar si difiere del vivo; si no, borrar)
     07-index/embeddings/rag_config.json.bak (Bloque 2 datos — CONSERVAR hasta cerrar multi-ciudad)
     router/reglas_caso.json.bak_q6q9        (stale, borrar)
     router/verificador_grounding.py.bak_bloque1 (stale, borrar)
     .backups/20260602_194013/rag_config.json.bak (snapshot viejo, borrar carpeta si no se usa)
   Sugerencia: crear .gitignore con "*.bak" y "*.bak_*" para que no vuelvan a colarse.

B) HANDOFFS dispersos en la raiz (20 .md HANDOFF_* + tests/_handoff_q5_next_session.md).
   Mover los de BLOQUES CERRADOS a docs/handoffs_archivo/ y dejar en la raiz SOLO los
   activos. Activos hoy: este archivo + HANDOFF_BLOQUE2.md (red de regresion B2).
   El resto (HANDOFF_2fails_cierre, _3fallas, _PRODUCCION_arreglos, _backend_supabase,
   _blindaje_capa4, _bloque1_corralon_fix, _cache_mp3, _casos_3_4_6, _detector_global,
   _determinismo_temp0, _diagnostico_15*, _fix1_*, _listo_para_pruebas, _nivel2_run,
   _replay_harness, _sancion_floor, _sesion_manana) -> archivo.

C) PROBES/VALIDADORES one-off. Separar KEEPERS (suite de regresion) de descartables:
   KEEPERS (mover todos a tests/ si no estan, NO borrar):
     tests/_probe_bloque2{,_e2e,_retrieval,_dominio}.py   (regresion Bloque 2)
     tests/_probe_bloque3_presupuesto.py                  (evidencia Bloque 3)
     tests/probe_replay.py                                (harness de replay $0, ver memoria)
     tests/run_eval.py, tests/run_eval_generacion.py      (evals pagados — conservar)
   DESCARTABLES (bloques ya cerrados; archivar a tests/_archivo/ o borrar tras confirmar
   que ningun runner los llama):
     _probe_4fail.py, _probe_trap_suite.py, _smoke_test.py        (estan en la RAIZ; mover)
     router/validar_router_{5,10,coloquial,haiku_ab}.py, router/prueba_e2e_router.py
     tests/_probe_fix1_fix2.py, _probe_gen_chunks.py, _probe_real_sin_tarjeta.py,
     tests/_probe_sin_tarjeta.py, tests/validar_5_queries.py, tests/probe_nivel1.py,
     tests/banco_format_enforcer_cero.py, tests/banco_verificacion_cero.py,
     tests/blindaje_deterministic.py
   PITFALL: NO borres _probe_bloque2* ni _probe_bloque3* — son la red de regresion barata.

D) __pycache__ huerfanos en router/ (verificador_grounding.pyc, construir_mapa_*.pyc):
   inofensivos; `find . -name __pycache__ -type d -prune -exec rm -rf {} +` si molesta.
   Añadir __pycache__/ al .gitignore.

VERIFICACION post-limpieza ($0): correr la suite de regresion barata y confirmar que
sigue VERDE (la limpieza no debe romper imports):
    cd /home/leoncio13_/code/paso-cero
    ANTHROPIC_API_KEY= OPENAI_API_KEY= ./venv/bin/python tests/_probe_bloque2_e2e.py
    ANTHROPIC_API_KEY= OPENAI_API_KEY= ./venv/bin/python tests/_probe_bloque3_presupuesto.py
    ./venv/bin/python -c "import app, search; from router import retriever_router, verificador_grounding, verificador_caso; print('imports OK')"

═══════════════════════════════════════════════════════════════
## (2) MULTI-CIUDAD — CRITICO. Lo importante. Arrancar despues de la limpieza.
═══════════════════════════════════════════════════════════════
VISION (confirmada con el usuario):
  Paso Cero no es solo CDMX. Es un abogado vial para MULTIPLES ciudades. Cada ciudad
  tiene su propio reglamento de transito vectorizado/indexado por SEPARADO (no todo en
  un solo archivo/repositorio, para no estresar al sistema). En la app el usuario ELIGE
  la ciudad, y el motor se conecta SOLO al reglamento de esa ciudad. Modelo mental
  correcto: "cada ciudad su FAISS/corpus, el usuario elige".

ESTADO REAL HOY: el motor es MONO-CIUDAD. Hay UN solo corpus (07-index/embeddings/
metadata.json), UN solo catalogo/lexico de router, y —el riesgo silencioso— UN solo
mapa de grounding cacheado a nivel de MODULO.

RIESGO #1 — CONTAMINACION CRUZADA DEL VERIFICADOR DE GROUNDING (pre-existente, NO lo
introdujo ningun fix de Bloque 2/3). Ver router/verificador_grounding.py lineas 37-38:
    _MAPA_PATH  = Path(__file__).parent / "mapa_reglamento.json"   # ruta UNICA fija
    _MAPA_CACHE: Optional[Dict] = None                            # cache GLOBAL de modulo
  cargar_mapa() (lineas ~49-64) cachea el PRIMER mapa cargado en _MAPA_CACHE y lo
  reusa para SIEMPRE. Si mañana entra Ciudad B con su propio FAISS pero el verificador
  sigue apuntando a mapa_reglamento.json (el de Ciudad A): la 1a consulta cachea el
  mapa de A y TODAS las siguientes —aunque el usuario eligio B— se verifican contra la
  tabla de A. Falsos "articulo inexistente"/"fraccion derogada" o, peor, deja pasar
  citas invalidas de B. Contaminacion silenciosa.

RIESGO #2 — el mismo patron de cache global/ruta fija existe en la capa router:
  router/retriever_router.py: _CORPUS, _BY_ART, _CATALOGO, _LEXICO, _BM25_ART son
  globales de modulo cargados UNA vez por _cargar() desde rutas fijas (META_JSON,
  CATALOGO_JSON, LEXICO_JSON). Mismo problema multi-ciudad: el primer corpus cargado
  se queda pegado. verificador_caso.py (reglas_caso.json) probablemente igual — revisar.

ALCANCE DEL TRABAJO MULTI-CIUDAD (esquema; NO ejecutar aun, es el proximo bloque):
  a) Layout por ciudad: indices/<ciudad>/ con su metadata.json + catalogo + lexico +
     mapa_reglamento.json + reglas_caso.json. (Definir nombre/estructura con el usuario.)
  b) Parametrizar la carga por `ciudad`: convertir los cache globales de modulo en un
     cache POR CIUDAD (dict ciudad -> estructura), o instanciar un objeto por ciudad.
     Afecta: retriever_router._cargar/_BY_ART/_BM25_ART, verificador_grounding.cargar_mapa
     (firma cargar_mapa(ciudad)), verificador_caso. Propagar `ciudad` desde app.py
     (_recuperar ya recibe `ciudad`) -> buscar_con_router -> generar_respuesta ->
     verificadores. Hoy `ciudad`/filtro_ciudad se acepta por firma pero el router lo ignora.
  c) Selector de ciudad en la UI (app.py) -> setea la ciudad activa -> el motor abre
     SOLO ese indice. Cache LRU por ciudad para no recargar en cada query.
  d) Cache semantico (cache_db.py) y observabilidad: segmentar por ciudad (la key de
     cache debe incluir ciudad, si no, una pregunta identica devuelve la respuesta de
     otra ciudad).
  e) Pipeline de ingesta por ciudad: como se agrega un reglamento nuevo (script/conector
     -> chunking structure_aware -> embeddings -> construir_catalogo.py + construir_mapa_
     reglamento.py por ciudad). Reusar el pipeline existente parametrizado por ciudad.
  REGLA DURA: presentar impacto+riesgos y ESPERAR aprobacion antes de tocar core .py.
  Empezar a $0: un probe que cargue DOS corpus distintos y demuestre la contaminacion
  del _MAPA_CACHE actual (carga A, consulta, carga B, verifica que aun responde con A)
  -> evidencia objetiva del bug antes de proponer el refactor.

═══════════════════════════════════════════════════════════════
## BACKUPS / RUTAS CLAVE
═══════════════════════════════════════════════════════════════
search.py.bak ; 07-index/embeddings/rag_config.json.bak  (restaurar: cp -f <a>.bak <a>)
Ruta LIVE: app.py(ESTRATEGIA_RAG=router) -> router/retriever_router.py::buscar_con_router
           -> search.py::generar_respuesta -> _seleccionar_chunks_para_generador (Fase B)
           -> verificador_caso.py (Capa A) + verificador_grounding.py (Capa G) -> Sonnet.
Probes regresion $0: tests/_probe_bloque2*.py , tests/_probe_bloque3_presupuesto.py
