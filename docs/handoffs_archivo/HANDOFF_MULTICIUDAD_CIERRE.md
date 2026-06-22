# HANDOFF — Multi-ciudad CIERRE (Pasos 1–8 DONE, refactor COMPLETO)

Fecha: jun 2026. Estado: refactor multi-ciudad "strangler fig" CERRADO y commiteado.
Este archivo es el cierre del bloque. No queda trabajo pendiente DEL REFACTOR.

═══════════════════════════════════════════════════════════════
## QUE QUEDO HECHO (Pasos 1–8)
═══════════════════════════════════════════════════════════════
Patron final: la ciudad viaja como PARAMETRO POR-REQUEST (nunca "ciudad activa"
global — en FastAPI concurrente seria condicion de carrera). Fuente unica de verdad
de normalizacion: router/ciudades.py::normalizar() ("", None, "cdmx", " CDMX " -> "CDMX";
otro -> upper().strip()). search._norm_ciudad y cache_db._norm_ciudad DELEGAN en ella.

Aislamiento por ciudad probado en las 3 capas:
  - Verificadores:  tests/_probe_multiciudad_contaminacion.py    -> SIN CONTAMINACION
  - Cache RAM+SQLite + integracion api: tests/_probe_cache_multiciudad.py -> SIN CONTAMINACION
  - RECUPERACION E2E (broche final, Paso 8): tests/_probe_bloque_e2e_multiciudad.py -> OK

Commits (git log --oneline, mas reciente arriba):
  a9779b8  Paso 8: probe E2E $0 dos corpus sinteticos (A vs B) — refactor COMPLETO
  2cb405a  Paso 7: api.py/app.py pasan ciudad a cache_buscar (lookup aislado por ciudad)
  c1e9c37  Paso 6: cache aislado por ciudad (RAM + SQLite)
  0337cb5  Paso 5: cablear search.py (ciudad meta_loop -> verificadores)
  d336556  Paso 4: retriever_router registro LRU por-ciudad + ContextVar
  581c05f  Paso 3: verificador_caso cache por-ciudad
  12c58a6  Paso 1+2: router/ciudades.py + verificador_grounding por-ciudad
  f75e54f  pre-multiciudad: snapshot

═══════════════════════════════════════════════════════════════
## PASO 8 — COMO QUEDO (el broche E2E)
═══════════════════════════════════════════════════════════════
Archivo NUEVO y aditivo: tests/_probe_bloque_e2e_multiciudad.py (diff = 1 archivo,
CERO cambios en core .py). Demuestra que UNA MISMA pregunta devuelve normativa
DISTINTA segun la ciudad, atravesando la recuperacion REAL (search.buscar).

Por que es $0 y determinista (sin una sola llamada de pago):
  - _registros_precargados=(index, registros, info): corpus sintetico de 2 ciudades
    inyectado, evita cargar_indice() y la red.
  - _query_override=PREGUNTA: salta traduccion juridica + Step-Back + HyDE (0 Haiku).
  - _skip_reranker=True: salta reranker_haiku (0 Haiku). Queda FAISS+BM25+RRF en
    memoria con el modelo de embeddings YA cacheado localmente.
  Corpus: CIUDAD_A art 500 (multa 5 UMA) vs CIUDAD_B art 999 (multa 12 UMA) + distractores.
  Asserts (8/8 VERDE): cada ciudad devuelve SOLO sus chunks; art 999 nunca aparece en A
  y art 500 nunca en B; los conjuntos de articulos A y B son DISJUNTOS.

Niveles 2 y 3 del plan:
  - NIVEL 2 (cache E2E): ya cubierto y VERDE en _probe_cache_multiciudad.py. Solo se
    REFERENCIA en el probe nuevo (no se re-implementa).
  - NIVEL 3 (generacion real con Sonnet, ~$0.027/caso): documentado y DESACTIVADO por
    defecto (api_key=""). El Nivel 1 ya prueba que el generador recibiria contexto
    DISTINTO por ciudad, que es la causa raiz. Activar SOLO con aprobacion explicita.

═══════════════════════════════════════════════════════════════
## VERIFICACION $0 (toda VERDE en el cierre)
═══════════════════════════════════════════════════════════════
cd /home/leoncio13_/code/paso-cero && source venv/bin/activate
python tests/_probe_bloque_e2e_multiciudad.py    | grep RESULTADO  # OK [PASO 8 ...]
python tests/_probe_multiciudad_contaminacion.py | grep RESULTADO  # SIN CONTAMINACION
python tests/_probe_cache_multiciudad.py         | grep RESULTADO  # SIN CONTAMINACION
python tests/_probe_bloque2_e2e.py        | grep -c grounded=True  # 5
python tests/_probe_bloque3_presupuesto.py| grep -c SOBREVIVE      # 6
python -c "import search, app, api, cache_db; from router import \
  verificador_grounding, verificador_caso, retriever_router, ciudades; print('IMPORTS OK')"

═══════════════════════════════════════════════════════════════
## PARA AGREGAR UNA CIUDAD REAL (CERO codigo nuevo)
═══════════════════════════════════════════════════════════════
1. Soltar los 6 JSON del nuevo reglamento en 07-index/<CIUDAD>/ (ver el docstring
   "LAYOUT EN DISCO" en router/ciudades.py).
2. Reindexar ese corpus asegurando que CADA chunk lleve el campo "ciudad" correcto.
3. El selector del cliente la toma automaticamente de ciudades_disponibles().
   NO se toca search.py, cache_db.py, api.py ni app.py.

Realidad del disco hoy: router.ciudades.ciudades_disponibles() -> ['CDMX']. No existe
aun un 2o reglamento real; por eso el E2E del Paso 8 usa corpus sintetico. Cargar el
2o reglamento real es trabajo de PRODUCTO, no del refactor (que ya esta completo).
