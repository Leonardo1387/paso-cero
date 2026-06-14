# HANDOFF — FIX #1 (evaluador de suficiencia) + FIX #2 (guardrail anti-excepcion)

> Fecha: 13-Jun-2026
> Estado: **HECHO Y VERIFICADO ($0).** NO re-correr todo el sistema para comprobar
> esto. Este handoff ES la fuente de verdad. Si vuelves a abrir el tema, LEE y APLICA,
> no re-derives (la re-derivacion en Opus es lo que quema el credito).
> Costo de esta sesion: **$0** — solo edicion de archivo + pruebas locales deterministas.

---

## 0. QUE SE PIDIO Y QUE SE ENTREGO

El usuario aprobo ejecutar los dos arreglos de mayor palanca del diagnostico de las 15
querys (ver `HANDOFF_diagnostico_15_querys_streamlit.md`, seccion 3, items #1 y #2):

  - **FIX #1** — endurecer el **evaluador de suficiencia** (daba falsos-verdes: aprobaba
    contexto sin la linea de sancion contigua al articulo decisivo). Mata Q3/Q5/Q12.
  - **FIX #2** — **guardrail anti-excepcion inventada**: si la respuesta afirma que una
    consecuencia NO aplica (no corralon / no remision / "el Art.X lo permite") sin
    respaldo textual en el contexto, se BLOQUEA. Mata Q9 (la mas peligrosa: alucino una
    exencion de "copiloto sobrio" con cita Art.51 real, sobre alcohol al volante).

Ambos eran los que SI tocan core `.py` (por eso esperaban aprobacion). Ya estan aplicados.

---

## 1. DESCUBRIMIENTO CLAVE — RUTA EN VIVO ES ROUTER, NO HIBRIDO

`app.py` (Streamlit) despacha por `ESTRATEGIA_RAG` (no seteada en `.env`) => **default
"router"** => corre `router/retriever_router.py::buscar_con_router`, NO el bucle hibrido
`search.buscar_con_evaluacion`. ESTO DETERMINO DONDE PONER CADA FIX:

  - `validar_groundedness` y `generar_respuesta` (con verificador_caso + verificador_grounding)
    son **compartidos** por router e hibrido. Cualquier fix ahi protege la ruta EN VIVO.
  - El evaluador de suficiencia `evaluar_contexto_local` SOLO lo llama el bucle hibrido.

Por eso:
  - **FIX #2 -> `validar_groundedness`** (chokepoint compartido, VIVO en router que el
    usuario probara en Streamlit). ✅ protege ambas rutas.
  - **FIX #1 -> `evaluar_contexto_local`** (su casa nombrada; ruta hibrida). Queda blindado
    para cuando se use el hibrido o se cambie `ESTRATEGIA_RAG=hibrido`.

---

## 2. CAMBIOS EXACTOS EN search.py (3 ediciones quirurgicas, aditivas)

Backup completo antes de tocar: `search.py.bak_fix1_fix2` (revertir = `cp` de vuelta).

**(A) Patrones deterministas a nivel modulo** (tras `MIN_RERANK_SCORE = 4.0`, ~linea 145):
  - `_PAT_LINEA_SANCION`     — detecta linea de monto/plazo (uma|multa|sancion|dias|horas|punto...).
  - `_PAT_EXENCION_RESPUESTA`— detecta que la RESPUESTA asevera una salvedad ("no sera remitido",
    "no va al corralon", "puede llevarse el vehiculo", "queda exento", "Art.X permite que...no").
  - `_PAT_EXENCION_CONTEXTO` — detecta lenguaje de exencion REAL en el texto legal
    (salvo|excepto|exento|"no sera remitido"|para evitar|a menos que|siempre que).
  Todos operan sobre texto NORMALIZADO (minuscula sin acentos) -> patrones escritos sin acentos.

**(B) FIX #1 — SANCION-LINE GATE** dentro de `evaluar_contexto_local`, en la rama
  `if score_ok:` (reranker confirmo articulo fuerte). Logica: si la pregunta implica multa/
  consecuencia (`_requiere_sancion_f1`) y NINGUN chunk del contexto tiene linea de sancion,
  retorna `suficiente=False` con `segunda_busqueda` dirigida a la sancion, en vez de aprobar a
  ciegas. **Las preguntas de REGLA PURA (preferencia/derecho de paso) NO piden sancion -> el
  gate no dispara** (preserva la PROP-4 existente).

**(C) FIX #2 — GUARDRAIL ANTI-EXCEPCION** al inicio de la CAPA-1 de `validar_groundedness`,
  justo despues de calcular `respuesta_n`/`contexto_n`, ANTES de la logica de articulo:
  si `_PAT_EXENCION_RESPUESTA` matchea la respuesta Y `_PAT_EXENCION_CONTEXTO` NO matchea el
  contexto => `grounded=False, accion=bloquear, metodo="anti_excepcion_local"`. Es $0,
  determinista, GLOBAL (no por-caso). Corre antes que todo para que ninguna ruta lo evada.

---

## 3. VERIFICACION ($0, motores reales, SIN API) — TODO PASO

Probe nuevo: `tests/_probe_fix1_fix2.py` (8 casos, todos PASS). Llama a `validar_groundedness`
y `evaluar_contexto_local` con `api_key=""` para que NUNCA escale a Haiku (CAPA-2). Resultado:

FIX #2 (anti-excepcion):
  - [PASS] Q9 alucinacion de exencion ("amigo sobrio se lleva el carro, Art.51 lo permite") -> BLOQUEADA
  - [PASS] Q9 respuesta CORRECTA ("el vehiculo SERA remitido, no existe excepcion") -> NO bloqueada
  - [PASS] Q10 excepcion LEGITIMA ("claxon para evitar choque", respaldo "salvo para evitar") -> NO bloqueada
  - [PASS] Respuesta normal afirmativa (pasarse el rojo) -> NO bloqueada (sin falso positivo)

FIX #1 (sancion-line gate):
  - [PASS] Q5: articulo OK por reranker pero chunk SIN linea de sancion -> insuficiente (pide 2a busqueda)
  - [PASS] Articulo + linea de sancion presente -> suficiente
  - [PASS] Regla pura de preferencia (no pide multa) -> suficiente (gate no dispara)
  - [PASS] Pregunta de multa con monto presente -> suficiente

Bancos de regresion (sin cambios, siguen verdes):
  - `tests/banco_verificacion_cero.py`     -> 11/11 VERDE
  - `tests/banco_format_enforcer_cero.py`  ->  6/6  VERDE
  - Trabajo Q6/Q9 de la sesion previa (router/reglas_caso.json) INTACTO:
    Q6 hechos={menor_de_edad, viaja_adelante} arts={39,44}; Q9 hechos={conduce_con_alcohol,
    menciona_consumo_alcohol} arts={50,51,67,68}.
  - Import smoke del stack completo (search + retriever_router + verificador_caso + cache_db): OK.

INTERACCION CLAVE VERIFICADA: la respuesta CORREGIDA de Q9 dice "el vehiculo SERA remitido"
(no es exencion) -> FIX #2 NO la bloquea. Y las exenciones reales se protegen porque el texto
del Art.50 contiene "salvo los supuestos del Art 68" -> matchea `_PAT_EXENCION_CONTEXTO`.

---

## 4. COSTO REAL EN PRODUCCION

  - FIX #1 y FIX #2 son CAPA-1 deterministas: **$0** en respuestas que ya salen bien.
  - FIX #2 bloquea de inmediato (no llama Haiku) cuando caza una exencion inventada -> $0 ese caso.
  - FIX #1 solo gatilla UNA segunda busqueda FAISS local (sin LLM) -> $0; el costo de 1 Sonnet
    extra solo aparece si el sistema realmente intenta responder con contexto mutilado.
  - No se corrio NINGUN eval pagado ni Sonnet "para ver si quedo". El usuario decide cuando probar en vivo.

---

## 5. ESTADO DE LA CACHE PARA PRUEBAS EN STREAMLIT

  - Streamlit (app.py) usa la cache semantica EN RAM de search.py, que se puebla desde
    `07-index/cache_semantico.json`. **Ese archivo NO existe** => Streamlit arranca con
    **cache vacia en cada reinicio**. No hay que hacer nada para "cache vacio".
  - `data/cache.db` (SQLite) es la cache de la API FastAPI (produccion), NO la usa Streamlit.
    Se verifico: 0 filas (ya estaba vacia). Schema intacto.
  - Boton "Limpiar cache" de la UI llama `search.cache_limpiar()` (vacia la RAM). Disponible.

**LISTO PARA PROBAR EN STREAMLIT** con cerebro actualizado y cache vacia:
```
cd ~/code/paso-cero && source venv/bin/activate && streamlit run app.py
```
(requiere ANTHROPIC_API_KEY en `.env` — ya esta.)

---

## 6. PROXIMA SESION — REVISION Y LIMPIEZA DE search.py

search.py = **4182 lineas** (crecio con cada fix por-caso historico). El usuario quiere
revision de codigo + limpieza de lo que no sirve. Pistas para esa sesion (NO ejecutar ahora):

  - Mucho codigo de la capa de RECUPERACION hibrida (FIX-C, semillas, sub-queries, OPCION 1/2/3,
    `_inyectar_*`, `_expandir_*`) **NO corre en la ruta VIVA (router)**. Candidato #1 a aislar/
    archivar: vive en `search.py` pero la app usa `retriever_router.py`. Confirmar con un trace
    real antes de borrar (algunas helpers las reusa generar_respuesta).
  - `generar_respuesta`, `validar_groundedness`, `_self_check_haiku`, `_seleccionar_chunks_para_generador`,
    `_recortar_preservando_sancion`, verificador_caso/grounding => SI son ruta viva (compartida). NO tocar sin cuidado.
  - Archivos `_probe_*.py`, `_ultimo_run_*.txt`, `*.bak_*` => candidatos a limpieza/mover a tests/ o borrar.
  - Regla de oro intacta: NO cambiar core `.py` sin aprobacion; presentar impacto+riesgo primero.

Artefactos de esta sesion:
  - `search.py.bak_fix1_fix2`  (backup pre-fix, para revert)
  - `tests/_probe_fix1_fix2.py` (suite $0 de los dos fixes — re-correr es gratis y rapido)
