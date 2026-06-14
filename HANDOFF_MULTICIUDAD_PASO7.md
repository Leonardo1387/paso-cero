# HANDOFF — Multi-ciudad Paso 7 (api.py/app.py pasan ciudad al cache lookup)

Fecha: jun 2026. Estado: Pasos 5 y 6 CERRADOS y commiteados. Sigue Paso 7.
Objetivo de esta sesion: arrancar en frio (~30k tok) SIN re-derivar nada.

═══════════════════════════════════════════════════════════════
## DONDE ESTAMOS (no re-investigar)
═══════════════════════════════════════════════════════════════
Refactor multi-ciudad "strangler fig" (clase/registro por ciudad, ciudad viaja
como PARAMETRO POR-REQUEST — nada de "ciudad activa" global, que en FastAPI
concurrente seria condicion de carrera). Plan maestro: HANDOFF_MULTICIUDAD_PLAN.md.

Commits hechos (git log --oneline):
  c1e9c37  Paso 6: cache aislado por ciudad (RAM + SQLite)
  0337cb5  Paso 5: cablear search.py (ciudad meta_loop -> verificadores)
  d336556  Paso 4: retriever_router registro LRU por-ciudad + ContextVar
  581c05f  Paso 3: verificador_caso cache por-ciudad
  12c58a6  Paso 1+2: router/ciudades.py + verificador_grounding por-ciudad
  f75e54f  pre-multiciudad: snapshot

PASO 5 (HECHO): search.py propaga `ciudad` desde meta_loop["ciudad"] a
  _vc.verificar_respuesta / _vg.verificar_grounding / articulos_garantizados_por_hechos
  / _seleccionar_chunks_para_generador. recargar_rag_config = shim no-op deprecado.
PASO 6 (HECHO): cache semantico aislado por ciudad en AMBAS capas:
  - search.py: cache_buscar(query, ciudad="") y cache_guardar(..., ciudad="")
    filtran/guardan por campo entrada["ciudad"]. Helper search._norm_ciudad().
  - cache_db.py: _entry_id(query_norm, ciudad="") incluye ciudad en el hash
    (arregla colision PRIMARY KEY: misma pregunta en 2 ciudades ya NO se pisan).
    guardar/inicializar/actualizar_mp3 normalizan y propagan ciudad.
  TODO compat: ciudad omitida -> "CDMX" via router.ciudades.normalizar().

═══════════════════════════════════════════════════════════════
## FUENTE DE VERDAD DE CIUDAD (usar SIEMPRE, no reinventar)
═══════════════════════════════════════════════════════════════
router/ciudades.py::normalizar(ciudad) -> "", None, "cdmx", " CDMX " => "CDMX";
  otro => upper().strip(). Es la UNICA funcion que decide como se escribe una
  ciudad internamente. search._norm_ciudad y cache_db._norm_ciudad delegan en ella
  (con fallback local identico por si el import falla). NO crear otra normalizacion.

═══════════════════════════════════════════════════════════════
## PASO 7 — TAREA EXACTA (alcance minimo, $0)
═══════════════════════════════════════════════════════════════
El bug: los call sites de cache_buscar(query) NO pasan ciudad, asi que el lookup
SIEMPRE filtra contra CDMX (default). En produccion multi-ciudad eso significa:
una consulta de GDL nunca encontraria su propio cache (siempre MISS -> pago LLM),
y peor, si en RAM hubiera default mal puesto, podria leer CDMX. El fix de Paso 6
ya AISLA por ciudad; falta CABLEAR la ciudad en cada llamada de lectura.

CAMBIOS (todos triviales, ciudad YA esta en scope en cada sitio):

A) api.py  (PRINCIPAL — es el backend de produccion)
   - Linea ~162, dentro de _procesar_query(query, ciudad):
       hit = search_mod.cache_buscar(query)
     ->  hit = search_mod.cache_buscar(query, ciudad)
   - NOTA: cache_db.guardar(query, ciudad, ...) en linea ~207 YA pasa ciudad (ok).
   - El body ConsultaRequest.ciudad default="cdmx" (linea ~96) y _procesar_query
     ya recibe ciudad. Endpoints /consulta (294) y /consulta/voz (347) ya la pasan.
   - VERIFICAR: que `ciudad` que llega a cache_buscar sea la misma string que se
     usa en _recuperar/guardar (si en algun punto se normaliza distinto, unificar
     llamando ciudades.normalizar() una sola vez al entrar a _procesar_query).
     RECOMENDADO: al inicio de _procesar_query hacer
       from router import ciudades as _ci; ciudad = _ci.normalizar(ciudad)
     y usar esa variable en cache_buscar + _recuperar + cache_db.guardar.
     Asi todo el request usa UNA sola clave canonica.

B) app.py  (Streamlit — secundario, no es produccion pero debe quedar coherente)
   - Linea ~425 dentro de hacer_busqueda(query, ciudad, ...): ciudad EN SCOPE.
       hit = search_mod.cache_buscar(query)  ->  cache_buscar(query, ciudad)
   - Lineas ~861 y ~949: VERIFICAR si hay `ciudad` en scope en esas funciones.
     Si la hay, pasarla. Si NO (codigo viejo de un solo reglamento), dejar
     cache_buscar(query) -> default CDMX es correcto y retrocompatible; NO forzar.
     Leer el contexto de esas 2 funciones antes de tocar.

NO tocar logica legal, ni search.py core, ni los verificadores. Solo cablear ciudad
en las llamadas de lectura del cache. Diff esperado: ~3-5 lineas.

═══════════════════════════════════════════════════════════════
## VERIFICACION $0 OBLIGATORIA (correr ANTES de commitear)
═══════════════════════════════════════════════════════════════
cd /home/leoncio13_/code/paso-cero && source venv/bin/activate

# Suite completa (toda debe salir VERDE). Filtra ruido de warnings:
python -c "import search, app, api, cache_db; from router import verificador_grounding, verificador_caso, retriever_router, ciudades; print('IMPORTS OK')" 2>&1 | grep -v "ScriptRunContext\|CUDA\|HF_TOKEN\|torch"
python tests/_probe_multiciudad_contaminacion.py 2>&1 | grep -E "RESULTADO|FIX"
python tests/_probe_cache_multiciudad.py 2>&1 | grep "RESULTADO"
python tests/_probe_bloque2_e2e.py 2>&1 | grep -c "grounded=True"   # espera 5
python tests/_probe_bloque3_presupuesto.py 2>&1 | grep -c "SOBREVIVE" # espera 6

Esperado:
  IMPORTS OK
  RESULTADO: SIN CONTAMINACION  [FIX CORRECTO]       (verificadores)
  RESULTADO: SIN CONTAMINACION  [PASO 6 CORRECTO]    (cache)
  5
  6

Si algo se pone ROJO: revertir SOLO el archivo tocado (git checkout -- api.py)
y re-investigar. NO seguir con suite roja.

OPCIONAL (refuerza Paso 7): añadir al final de tests/_probe_cache_multiciudad.py
un check de integracion que simule api._procesar_query con monkeypatch de
search_mod.cache_buscar para confirmar que recibe ciudad!=CDMX cuando el request
trae otra ciudad. $0, sin red. Solo si queda tiempo/contexto.

═══════════════════════════════════════════════════════════════
## AL CERRAR PASO 7
═══════════════════════════════════════════════════════════════
1. git add api.py app.py [tests/...] && git commit -m "multiciudad Paso 7: api.py/app.py
   pasan ciudad a cache_buscar (lookup aislado por ciudad). Suite $0 VERDE"
2. Escribir HANDOFF_MULTICIUDAD_PASO8.md para el ULTIMO paso:
   PASO 8 = Probe E2E con DOS corpus sinteticos (Ciudad A vs B): misma pregunta
   devuelve normativa DISTINTA por ciudad, end-to-end (recuperacion+generacion+cache).
   Si no hay 2o reglamento real, usar corpus sintetico (el probe de contaminacion
   ya demuestra el patron). Costo: $0 si api_key="" (sin Sonnet). Documentar que
   correr generacion real (Sonnet) cuesta ~$0.027/caso -> pedir aprobacion antes.

═══════════════════════════════════════════════════════════════
## REGLAS DEL USUARIO (criticas — respetar)
═══════════════════════════════════════════════════════════════
- PRESUPUESTO CRITICO: ~$550 gastados. NUNCA correr evals pagados (run_eval*,
  Sonnet generacion) sin pedir aprobacion. Usar probes $0 (api_key="").
- Over-analysis = frustracion #1. Fix GLOBAL, no parches por-palabra.
- NUNCA cambiar core .py sin aprobacion -> presentar impacto+riesgos y esperar.
  (Paso 7 es cableado trivial en api.py/app.py, NO core; aun asi mostrar diff.)
- Aplicar codigo = $0; solo evals/Sonnet cuestan.
- Output en espanol. venv en paso-cero/venv. LLM=anthropic claude-sonnet-4-6.
- Al cerrar cada bloque: escribir HANDOFF para el siguiente (esta practica).
