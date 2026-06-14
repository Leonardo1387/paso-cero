# HANDOFF — Multi-ciudad Paso 8 (ULTIMO paso: E2E dos corpus sinteticos A vs B)

Fecha: jun 2026. Estado: Pasos 1–7 CERRADOS y commiteados. Sigue Paso 8 (el ultimo).
Objetivo de esta sesion: arrancar en frio (~30k tok) SIN re-derivar nada.

═══════════════════════════════════════════════════════════════
## DONDE ESTAMOS (no re-investigar)
═══════════════════════════════════════════════════════════════
Refactor multi-ciudad "strangler fig": la ciudad viaja como PARAMETRO POR-REQUEST
(nada de "ciudad activa" global — en FastAPI concurrente seria condicion de carrera).
Plan maestro: HANDOFF_MULTICIUDAD_PLAN.md. Fuente de verdad de ciudad:
router/ciudades.py::normalizar() ("", None, "cdmx", " CDMX " -> "CDMX"; otro -> upper().strip()).
search._norm_ciudad y cache_db._norm_ciudad DELEGAN en ella. NO crear otra normalizacion.

Commits hechos (git log --oneline):
  2cb405a  Paso 7: api.py/app.py pasan ciudad a cache_buscar (lookup aislado por ciudad)
  c1e9c37  Paso 6: cache aislado por ciudad (RAM + SQLite)
  0337cb5  Paso 5: cablear search.py (ciudad meta_loop -> verificadores)
  d336556  Paso 4: retriever_router registro LRU por-ciudad + ContextVar
  581c05f  Paso 3: verificador_caso cache por-ciudad
  12c58a6  Paso 1+2: router/ciudades.py + verificador_grounding por-ciudad
  f75e54f  pre-multiciudad: snapshot

PASO 7 (HECHO): los 4 call sites de cache_buscar(query) ahora pasan ciudad:
  - api.py::_procesar_query: normaliza ciudad UNA vez al entrar
    (from router import ciudades as _ci; ciudad = _ci.normalizar(ciudad))
    y usa esa clave canonica en cache_buscar + _recuperar + cache_db.guardar.
  - app.py: hacer_busqueda (ciudad param), y bloque principal x2 (861 hit_cache,
    949 _hit_ref) que usan ciudad_activa (ya en scope, igual que _recuperar/registrar_query).
  - tests/_probe_cache_multiciudad.py: + seccion [4] de integracion que monkeypatchea
    search_mod.cache_buscar con un espia y prueba que api._procesar_query("...", "GDL")
    pasa "GDL" tal cual, y que "cdmx" llega como "CDMX" canonico. 19 checks VERDE.

═══════════════════════════════════════════════════════════════
## REALIDAD DEL DISCO (decisivo para el alcance de Paso 8)
═══════════════════════════════════════════════════════════════
router.ciudades.ciudades_disponibles() -> ['CDMX'].  NO existe un 2o reglamento real.
07-index/ solo tiene: embeddings/ (corpus CDMX), input/, hybrid-search/ + logs jsonl.
=> Paso 8 DEBE usar CORPUS SINTETICO de 2 ciudades (A y B). NO esperes datos reales.
   El patron multi-ciudad YA esta probado a nivel unidad:
     - verificadores:  tests/_probe_multiciudad_contaminacion.py  (monkeypatch 2 mapas A/B)
     - cache RAM+SQLite: tests/_probe_cache_multiciudad.py  (+ integracion api Paso 7)
   Falta SOLO el broche E2E: misma pregunta -> normativa DISTINTA por ciudad atravesando
   RECUPERACION (+ cache, + opcionalmente generacion) de punta a punta.

═══════════════════════════════════════════════════════════════
## PASO 8 — TAREA EXACTA (alcance minimo, $0; NO tocar core .py)
═══════════════════════════════════════════════════════════════
Crear UN probe nuevo: tests/_probe_bloque_e2e_multiciudad.py  ($0, sin red, determinista).
Demuestra END-TO-END que una MISMA pregunta devuelve normativa DISTINTA segun la ciudad.
Es un TEST nuevo (archivo aditivo) — NO se modifica ningun .py del cerebro. Diff = 1 archivo.

Tres niveles; haz 1 y 2 (gratis). El 3 (Sonnet) SOLO con aprobacion explicita.

NIVEL 1 — RECUPERACION E2E ($0). Lo esencial. Como funciona el filtro de ciudad:
  search.buscar(query, top_k, filtro_ciudad, ...) carga UN indice compartido y filtra
  los chunks EN MEMORIA por el campo r.get("ciudad") de cada registro (search.py ~L1901):
      indices_validos = [i for i,r in registros if r["ciudad"].upper()==filtro ...]
  Inyeccion $0: buscar() acepta _registros_precargados=(index, registros, info). Construye
  un corpus sintetico con chunks de DOS ciudades, cada uno con su campo "ciudad", y un
  FAISS index chico sobre sus embeddings locales (modelo ya cacheado, $0). Luego:
      from search import buscar, _get_modelo
      # registros: list de dicts. Campos minimos que el pipeline lee:
      #   "ciudad","texto"/"contenido","articulo","doc","sensitivity"("publico"),
      #   y lo que use el display. Mira un registro real:
      #   python -c "import json;d=json.load(open('07-index/embeddings/metadata.json'));print(d[0] if isinstance(d,list) else list(d)[0])"
      # CIUDAD_A: art unico 500 ("multa 5 UMA"); CIUDAD_B: art unico 999 ("multa 12 UMA")
      # vectoriza cada texto con el modelo del indice; arma faiss.IndexFlatIP normalizado
      ra = buscar("cuanto es la multa", top_k=5, filtro_ciudad="CIUDAD_A",
                  api_key="", _registros_precargados=(index, registros, info))
      rb = buscar("cuanto es la multa", top_k=5, filtro_ciudad="CIUDAD_B",
                  api_key="", _registros_precargados=(index, registros, info))
  ASSERT: ra trae SOLO chunks con ciudad==CIUDAD_A (art 500, nunca 999); rb al reves.
          Con api_key="" no hay traduccion/step-back/HyDE/reranker (degradan a no-op, $0).
  ALT mas simple si armar FAISS estorba: probar la GUARDA de filtrado directamente —
          construye registros y verifica que indices_validos (la list-comp de L1901-1905)
          selecciona solo la ciudad pedida. Es el mismo invariante, aun mas barato.

NIVEL 2 — CACHE E2E por ciudad ($0). YA cubierto por _probe_cache_multiciudad.py
  (misma pregunta, 2 respuestas distintas, hit_cdmx!=hit_gdl, MTY=MISS, + integracion api).
  En el probe nuevo basta REFERENCIAR que esa capa esta verde (no re-implementar);
  o, si quieres todo-en-uno, replicar 2-3 asserts de cache aislado para el reporte unico.

NIVEL 3 — GENERACION real (Sonnet, ~$0.027/caso) — REQUIERE APROBACION EXPLICITA.
  Solo si el usuario lo pide: con ANTHROPIC_API_KEY puesta, correr generar_respuesta sobre
  los chunks de A y los de B y mostrar que la respuesta cita art 500 (A) vs art 999 (B).
  Por defecto DEJARLO DOCUMENTADO Y DESACTIVADO (api_key="" -> $0). El Nivel 1 ya prueba
  que el generador recibiria contexto DISTINTO por ciudad, que es la causa raiz.

NOTA tecnica util: buscar_con_evaluacion() (el loop agentico) llama cargar_indice()
  INTERNAMENTE (search.py ~L2611), NO acepta indice inyectado. Por eso el E2E $0 se hace
  por la puerta de buscar() con _registros_precargados. Si algun dia quieres E2E por el
  loop completo sin red, monkeypatchea search.cargar_indice para que devuelva el sintetico.

═══════════════════════════════════════════════════════════════
## VERIFICACION $0 OBLIGATORIA (correr ANTES de commitear)
═══════════════════════════════════════════════════════════════
cd /home/leoncio13_/code/paso-cero && source venv/bin/activate

# 1) El probe nuevo de Paso 8 (debe terminar VERDE / exit 0):
python tests/_probe_bloque_e2e_multiciudad.py 2>&1 | grep -E "RESULTADO|OK|FAIL"

# 2) Suite de regresion completa (NADA debe ponerse rojo por el archivo nuevo):
python -c "import search, app, api, cache_db; from router import verificador_grounding, verificador_caso, retriever_router, ciudades; print('IMPORTS OK')" 2>&1 | grep -v "ScriptRunContext\|CUDA\|HF_TOKEN\|torch\|Streamlit\|run it\|streamlit run\|AUTH"
python tests/_probe_multiciudad_contaminacion.py 2>&1 | grep -E "RESULTADO"
python tests/_probe_cache_multiciudad.py 2>&1 | grep -E "RESULTADO"
python tests/_probe_bloque2_e2e.py 2>&1 | grep -c "grounded=True"   # espera 5
python tests/_probe_bloque3_presupuesto.py 2>&1 | grep -c "SOBREVIVE" # espera 6

Esperado:
  RESULTADO: ... [PASO 8 ...]  (tu probe nuevo, sin FAIL)
  IMPORTS OK
  RESULTADO: SIN CONTAMINACION  [FIX CORRECTO]
  RESULTADO: SIN CONTAMINACION  [PASO 6 CORRECTO]
  5
  6

Si algo se pone ROJO: el archivo nuevo es aditivo, asi que un rojo en la regresion
significa que tocaste algo que no debias -> revisar/revertir SOLO ese archivo. NO seguir
con suite roja.

═══════════════════════════════════════════════════════════════
## AL CERRAR PASO 8 (fin del refactor multi-ciudad)
═══════════════════════════════════════════════════════════════
1. git add tests/_probe_bloque_e2e_multiciudad.py && git commit -m "multiciudad Paso 8:
   probe E2E \$0 dos corpus sinteticos (A vs B) — misma pregunta, normativa distinta por
   ciudad atravesando recuperacion+cache. Suite \$0 VERDE. Refactor multi-ciudad COMPLETO"
2. Escribir un cierre corto HANDOFF_MULTICIUDAD_CIERRE.md (o actualizar el PLAN) que diga:
   - Pasos 1–8 DONE. Patron: ciudad por-request, registros/cache/verificadores aislados.
   - Para agregar una ciudad real: soltar los 6 JSON en 07-index/<CIUDAD>/ (ver ciudades.py
     docstring "LAYOUT EN DISCO") + reindexar su corpus con campo "ciudad" en cada chunk.
     CERO codigo nuevo. El selector del cliente la toma de ciudades_disponibles().
   - Pendiente de PRODUCTO (no del refactor): cargar el 2o reglamento real cuando exista.
3. Actualizar memoria: marcar multi-ciudad COMPLETO (Pasos 1-8) en las notas del proyecto.

═══════════════════════════════════════════════════════════════
## REGLAS DEL USUARIO (criticas — respetar)
═══════════════════════════════════════════════════════════════
- PRESUPUESTO CRITICO: ~$550 gastados. NUNCA correr evals pagados (run_eval*, Sonnet
  generacion) sin pedir aprobacion. Paso 8 es $0 por defecto (api_key=""); el Nivel 3
  (Sonnet, ~$0.027/caso) SOLO con OK explicito.
- Over-analysis = frustracion #1. Fix/test GLOBAL y minimo, no parches por-palabra.
- NUNCA cambiar core .py sin aprobacion. Paso 8 NO toca core: es UN archivo de test nuevo.
- Aplicar codigo = $0; solo evals/Sonnet cuestan.
- Output en espanol. venv en paso-cero/venv. LLM=anthropic claude-sonnet-4-6.
- HANDOFF: si ya existe, LEER+APLICAR — no re-derivar en Opus (quema credito).
- Al cerrar el bloque: escribir el HANDOFF/cierre del siguiente (esta practica).
