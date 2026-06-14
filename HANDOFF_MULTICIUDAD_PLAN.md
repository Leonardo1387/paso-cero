# PLAN — Refactor MULTI-CIUDAD (enfoque: objeto/clase por ciudad)
Fecha: jun 2026. Estado: PROPUESTA. NO ejecutado. Requiere aprobacion del usuario antes de tocar core.
Evidencia base: tests/_probe_multiciudad_contaminacion.py (BUG CONFIRMADO $0).

═══════════════════════════════════════════════════════════════
## HALLAZGOS DE LA RECON ($0, solo lectura)
═══════════════════════════════════════════════════════════════
1. BUG #1 (grounding) CONFIRMADO con probe: verificador_grounding._MAPA_CACHE se
   queda pegado al 1er mapa cargado. En Ciudad B sigue validando contra Ciudad A:
   falso "articulo inexistente" para citas validas de B + fuga de citas de A.
2. MISMO patron (cache global de modulo + ruta fija) en los 3 modulos del nucleo:
     - router/verificador_grounding.py : _MAPA_CACHE   + _MAPA_PATH
     - router/retriever_router.py      : _CORPUS/_BY_ART/_CATALOGO/_LEXICO/_BM25_ART
                                         + META_JSON/CATALOGO_JSON/LEXICO_JSON (rutas fijas)
     - router/verificador_caso.py      : _REGLAS_CACHE + _REGLAS_PATH
3. Andamiaje multi-ciudad PARCIAL y SIN CABLEAR ya presente:
     - search.py: _cargar_rag_config(index_dir) + recargar_rag_config(nuevo_index_dir)
       EXISTEN pero recargar_rag_config NO la llama NADIE (codigo muerto/aspiracional).
     - search.py: INDEX_DIR es constante fija (CDMX). No hay switch de ciudad vivo.
     - app.py: _recuperar(...) YA recibe `ciudad` pero en ruta router NO lo pasa
       (linea ~86: buscar_con_router(query, api_key=api_key) — sin ciudad).
     - app.py: listar_ciudades() + selector de ciudad YA existen en la UI.
     - retriever_router.buscar_con_evaluacion(...) acepta filtro_ciudad y lo IGNORA.

TENSION DE DISEÑO A RESOLVER (decision del usuario):
  El repo tiene una convencion iniciada de "recargar globales al cambiar ciudad"
  (recargar_rag_config). El enfoque elegido (clase por ciudad) la SUPERSEDE.
  Propuesta: convertir recargar_rag_config en wrapper de compat o retirarla.

═══════════════════════════════════════════════════════════════
## DISEÑO PROPUESTO — "strangler fig" (construir al lado, cablear al final)
═══════════════════════════════════════════════════════════════
Clase `ReglamentoCiudad` que encapsula TODO el estado por-ciudad:
    corpus, by_art, catalogo, lexico, bm25, bm25_ids, mapa_grounding, reglas_caso,
    rag_config, index_dir.
Registro LRU `_CIUDADES: OrderedDict[str, ReglamentoCiudad]` (cap p.ej. 3 ciudades
en memoria; al exceder, descarta la menos usada). Carga perezosa por ciudad.
Funcion `obtener_ciudad(ciudad: str) -> ReglamentoCiudad` (crea si no existe).

Layout en disco por ciudad (a definir contigo el nombre exacto):
    07-index/<CIUDAD>/  con metadata.json + catalogo_articulos.json +
    lexico_coloquial.json + mapa_reglamento.json + reglas_caso.json + rag_config.json
CDMX = ciudad por defecto; su carpeta actual (07-index/embeddings + router/*.json)
se migra/symlinkea a 07-index/CDMX/ SIN romper la ruta vieja (fallback).

COMPATIBILIDAD (clave para no romper nada):
  Las funciones globales actuales (cargar_mapa, cargar_reglas, _cargar,
  verificar_grounding, verificar_caso) se mantienen como wrappers delgados que
  delegan en la ciudad ACTIVA (default CDMX). Firmas viejas siguen funcionando.
  Se AÑADE el parametro opcional `ciudad=...`; si se omite -> ciudad activa.

═══════════════════════════════════════════════════════════════
## CAMBIOS POR ARCHIVO (alcance exacto)
═══════════════════════════════════════════════════════════════
A) router/verificador_grounding.py
   - Nuevo: cache dict por ciudad o atributo en ReglamentoCiudad.
   - cargar_mapa(ciudad="") y verificar_grounding(query, respuesta, ciudad="").
   - Wrapper de compat: sin ciudad -> ciudad activa (CDMX). Cero cambio para callers viejos.
   RIESGO: medio-bajo. Es el modulo del BUG #1. Probe de contaminacion ya lo cubre.

B) router/verificador_caso.py
   - cargar_reglas(ciudad="") + verificar_caso(..., ciudad=""). Mismo patron de wrapper.
   RIESGO: medio. Es Capa A (razonamiento legal). Lo cubren _probe_bloque2*.

C) router/retriever_router.py
   - _cargar(ciudad) -> construye/recupera ReglamentoCiudad (corpus+by_art+catalogo+
     lexico+bm25). buscar_con_router(query, api_key, ciudad="", verbose=False).
   - buscar_con_evaluacion: pasar filtro_ciudad -> ciudad (hoy lo ignora).
   RIESGO: medio-alto. Es el recuperador LIVE. Lo cubren _probe_bloque3 + replay.

D) search.py
   - generar_respuesta y el bloque de verificadores (lineas ~2962, 3293-3299) deben
     propagar `ciudad` a _vc.verificar_caso y _vg.verificar_grounding.
   - Decidir destino de recargar_rag_config (wrapper de compat o retiro).
   RIESGO: ALTO (archivo de 4200 lineas, nucleo del abogado). Cambios MINIMOS y
   quirurgicos solo en los puntos de invocacion de verificadores. NADA de logica legal.

E) app.py
   - _recuperar: pasar `ciudad` a buscar_con_router (hoy no lo hace, linea ~86).
   - Selector de ciudad -> set ciudad activa -> LRU abre solo ese indice.
   RIESGO: bajo-medio. Andamiaje (selector, listar_ciudades) ya existe.

F) cache_db.py (cache semantico)
   - La key de cache DEBE incluir `ciudad` (si no, misma pregunta devuelve respuesta
     de otra ciudad). RIESGO: bajo, pero CRITICO para correccion multi-ciudad.

═══════════════════════════════════════════════════════════════
## ESTRATEGIA DE EJECUCION SEGURA (orden + verificacion VERDE en cada paso)
═══════════════════════════════════════════════════════════════
Regla: tras CADA paso, correr la suite $0 (imports + _probe_bloque2_e2e +
_probe_bloque3_presupuesto + _probe_multiciudad_contaminacion). Si algo se pone
ROJO, revertir ese paso (git checkout del archivo) ANTES de seguir.

Paso 0  Backups: cp search.py search.py.bak_premulti, etc. + git add -A commit "pre-multiciudad".
Paso 1  Crear ReglamentoCiudad + registro LRU (modulo NUEVO, no toca core). Verde.
Paso 2  Refactor verificador_grounding a ciudad (con wrapper compat). El probe de
        contaminacion debe pasar de BUG CONFIRMADO -> SIN contaminacion. Resto Verde.
Paso 3  Refactor verificador_caso. _probe_bloque2* Verde.
Paso 4  Refactor retriever_router. _probe_bloque3 + replay Verde.
Paso 5  Cablear search.py (propagar ciudad a verificadores). Suite completa Verde.
Paso 6  Cablear app.py (selector -> ciudad activa -> _recuperar pasa ciudad).
Paso 7  cache_db.py: key incluye ciudad.
Paso 8  Probe multi-ciudad E2E con DOS corpus reales (si hay un 2o reglamento) o
        sintetico: misma pregunta en A y B devuelve normativa distinta. Verde.

COSTO: todo el refactor + probes es $0 (key vacia). Solo costaria si corremos evals
pagados (run_eval*), que NO se haran sin que lo pidas.

═══════════════════════════════════════════════════════════════
## RIESGOS GLOBALES Y MITIGACION
═══════════════════════════════════════════════════════════════
- R1 Romper la ruta CDMX viva. Mitiga: wrappers de compat (ciudad omitida = CDMX) +
  suite VERDE en cada paso + git por paso + revert atomico.
- R2 search.py es enorme y fragil. Mitiga: tocar SOLO puntos de invocacion de
  verificadores; cero cambios de logica legal; diff minimo revisable.
- R3 Doble mecanismo (clase nueva vs recargar_rag_config vieja). Mitiga: decidir en
  Paso 1 si recargar_rag_config se retira o se vuelve wrapper.
- R4 Falta un 2o reglamento real para probar E2E. Mitiga: Paso 8 con corpus sintetico
  si no hay ciudad B real todavia (el probe de contaminacion ya es sintetico y vale).

PREGUNTAS ABIERTAS PARA EL USUARIO (antes de Paso 1):
  Q1 Nombre/estructura del layout por ciudad: 07-index/<CIUDAD>/... ¿ok?
  Q2 ¿Hay ya un 2o reglamento real (otra ciudad) para indexar, o por ahora solo CDMX
     y queremos dejar el motor LISTO para N?
  Q3 ¿recargar_rag_config se retira o se conserva como wrapper de compat?
