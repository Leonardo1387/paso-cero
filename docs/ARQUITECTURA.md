# ARQUITECTURA — Mapa del codigo Paso Cero (RAG agentico vial MX)

> Generado en FASE D (2026-06-19, $0 — solo lectura dirigida de codigo).
> PROPOSITO: que los fixes futuros sean QUIRURGICOS, no a ciegas. El codigo se
> percibe como "spaghetti" porque la logica vive en archivos gigantes
> (`search.py` = 4621 lineas). Este documento dice QUE hace cada archivo y DONDE
> vive cada capa dentro de `search.py` (con rangos de linea aproximados).
>
> REGLA DE ORO antes de tocar nada: `tests/harness_produccion.py --si` verde
> ANTES y DESPUES de cualquier cambio (ver `docs/RED_DE_SEGURIDAD.md`).
> Rangos de linea = aproximados al 2026-06-19; reconfirmar con
> `search_files(pattern='^def ', path='<archivo absoluto>')` antes de editar.

---

## 1) MAPA DE ARCHIVOS (archivo -> responsabilidad)

| Archivo | Lineas | Responsabilidad en una linea |
|---|---|---|
| `search.py` | 4621 | GOD-FILE: el cerebro RAG completo (QE, retrieval, RRF, reranker, evaluador, loop agentico, generador Sonnet, Capa A, grounding, cache en RAM, CLI). |
| `pipeline.py` | 1879 | Ingesta/ETL: triage -> OCR/extraccion -> consolidacion -> limpieza -> chunking legal -> quality gates -> indexar (FAISS+BM25). |
| `app.py` | 1149 | UI Streamlit (entry point actual). Sube PDFs, corre pipeline, llama al cerebro, renderiza respuesta + badges del loop. |
| `router/retriever_router.py` | 539 | Recuperador "Opcion A" (ROUTER, estrategia POR DEFECTO en prod). Router Haiku + red coloquial + red BM25 -> chunks por articulo. |
| `router/verificador_grounding.py` | 403 | Guardrail de grounding determinista (remision de vehiculo / Art.67-68). RELEVANTE a Q7/Q8 (pendiente Uber). |
| `api.py` | 362 | Backend FastAPI: expone el cerebro como REST (`/salud`, `/consulta`, `/consulta/voz`). Auth + cuota + cache + TTS. Base de la WEB APP. |
| `cache_db.py` | 301 | Persistencia SQLite del cache semantico (RAM = fuente de verdad; SQLite = durabilidad entre arranques) + cache mp3. |
| `router/construir_mapa_reglamento.py` | 277 | Builder ($0): segmenta articulos/fracciones/excepciones Art.67-68 -> mapa del reglamento para el verificador. |
| `router/verificador_caso.py` | 226 | Capa determinista: `detectar_hechos()` + `articulos_garantizados_por_hechos()` (la REGLA DE ORO de Capa A: discriminador = HECHO de la query). |
| `router/aeropuerto.py` | 225 | Sub-recuperador especializado (caso aeropuerto / amparo). Gate + fetch dirigido. |
| `router/servicios_auxiliares.py` | 218 | Sub-recuperador especializado (servicios auxiliares / amparo Uber en CARRETERAS-FEDERAL). |
| `router/construir_catalogo.py` | 202 | Builder ($0): catalogo compacto de articulos para el prompt del router Haiku. |
| `auth.py` | 179 | Supabase auth: verifica JWT, revisa cuota de queries, descuenta. Modo BYPASS si no hay Supabase en `.env`. |
| `router/ciudades.py` | 158 | Multi-ciudad: normaliza nombre de ciudad, resuelve paths del corpus por ciudad. |
| `tts_client.py` | 119 | (NUEVO, no en inventario del handoff) Wrapper OpenAI TTS-1: texto -> mp3 idempotente por hash. Solo en path MISS. |
| `telemetria_cobertura.py` | 131 | (NUEVO) Capa 4 del blindaje: loguea queries sin hecho detectado como backlog de puntos ciegos. $0, aditivo. |
| `derivar_keywords.py` | — | Builder ($0): deriva keyword->articulo desde el indice (cobertura coloquial). |

NOTA: el inventario del handoff #3 NO listaba `tts_client.py` ni `telemetria_cobertura.py`; ambos existen y los usa `api.py`. Tenerlo presente en Fase E.

---

## 2) FLUJO DE UNA CONSULTA (runtime)

Hay DOS entradas al cerebro (UI Streamlit y API REST) que convergen en las mismas
funciones de `search.py`. La estrategia por defecto en prod es ROUTER
(`ESTRATEGIA_RAG=router`); el pipeline hibrido de `search.py` es el FALLBACK.

```
  [Usuario]
     |
     +--(A) Streamlit ----> app.py: hacer_busqueda()/_recuperar()
     |
     +--(B) Web/movil ----> api.py: POST /consulta -> _autorizar_identidad() (JWT, auth.py)
                                            |
                                            v
                              _procesar_query(query, ciudad)
                                            |
                       1) cache_buscar()  --HIT--> respuesta $0 (+ mp3 si falta)
                                            |
                                          MISS
                                            v
                              _recuperar()  ==>  ESTRATEGIA?
                                            |
                  router (default) <--------+--------> hibrido (fallback)
                          |                                   |
   router/retriever_router.buscar_con_router()    search.buscar_con_evaluacion()
     - _router_haiku() (Haiku elige arts)            === BUCLE AGENTICO ===
     - _red_coloquial() ($0 determinista)            1. generar_queries_step_back() (Haiku)
     - _red_bm25() (lexico)                          2. buscar(): _faiss_search + _bm25_search
     - _chunks_de_articulo() (round-robin)           3. _rrf_fusion_multi() (RRF, BM25 x2)
     - sub-recuperadores: aeropuerto.py,             4. reranker_haiku() (top-25 -> reordena)
       servicios_auxiliares.py                       5. evaluar_contexto_haiku() (suficiente?)
                          |                           6. si NO -> retry dirigido (max 3 iter)
                          +------------------+        7. expansion vecinos/cruzados/semillas
                                             |
                                             v
                          (chunks, meta_loop)  ->  meta_loop["bloqueado"]?  --SI--> 422 sin evidencia
                                             |
                                            NO
                                             v
                          search.generar_respuesta()  [modelo: claude-sonnet-4-6]
                             a. _seleccionar_chunks_para_generador()
                             b. LLAMADA A SONNET (respuesta grounded)
                             c. CAPA A: verificador_caso.verificar_respuesta()
                                + verificador_grounding.verificar_grounding()
                             d. si viola -> _regenerar_con_correcciones() (1 reintento dirigido)
                             e. validar_groundedness() (guardrail final 2 capas)
                                            |
                          guardrail_interceptado?  --SI--> respuesta NO se cachea (segura, sin alucinar)
                                            |
                                            NO
                                            v
                          tts_client.generar_audio() (mp3) + cache_db.guardar()
                                            |
                          telemetria_cobertura.registrar()  ->  ConsultaResponse
                                            |
                                            v
                                        [Usuario]
```

ENTRY POINT del cerebro (hibrido): `buscar_con_evaluacion()` en `search.py:2784`.
ENTRY POINT del cerebro (router, default prod): `buscar_con_router()` en
`router/retriever_router.py:396`.
Generador comun a ambos caminos: `generar_respuesta()` en `search.py:3428`.

---

## 3) CAPAS DENTRO DE search.py (LO MAS IMPORTANTE — mapa para fixes quirurgicos)

Tabla capa -> funcion(es) -> rango de lineas aprox. 68 funciones top-level, 0 clases.

| # | Capa logica (fase AGENTS.md) | Funcion(es) clave | Lineas aprox. |
|---|---|---|---|
| 0 | Infra: errores API, degradacion, audit log | `_fmt`, `_registrar_error_api`, `_registrar_error_logico`, `_es_error_de_red`, `limpiar_flags_api`, `resumen_degradacion`, `_cita_ley_externa_no_respaldada`, `_cargar_rag_config`, `recargar_rag_config`, `_escribir_audit_log` | 46-451 |
| 0b | Retry con jitter (anti rate-limit) | `_con_jitter_retry` | 453-776 |
| 0c | Cobertura keyword->articulo / categorias | `_cargar_keywords_derivadas`, `_compilar_patrones_categoria`, `_detectar_categoria_infraccion`, `_inyectar_por_categoria`, `agregar_arco_estatico`, `cargar_arcos_desde_json` | 777-901 |
| 0d | Carga del modelo de embeddings (local $0) + prompts constantes | `_get_modelo` (+ bloque de prompts/constantes 902-1196) | 902-1196 |
| 8 | Query Transformation: HyDE + traduccion juridica + montos | `_expandir_query_fallback`, `_normalizar_para_match`, `_fmt_mxn`, `_anotar_pesos_federal` (federal/UMA), `_normalizar_montos`, `_generar_documento_hyde` (HyDE), `_traducir_query_a_juridico` | 1197-1357 |
| 7c | Cache semantico (RAM) | `_vector_query`, `_norm_ciudad`, `cache_buscar`, `cache_guardar`, `cache_stats`, `cache_limpiar`, `cache_cargar_desde_disco` | 1358-1502 |
| 8 | Query Transformation: Step-Back + carga de indice | `_terminos_consulta`, `_resumen_cita_chunk`, `respuesta_sin_evidencia`, `generar_queries_step_back` (Step-Back, Haiku), `_patch_registros_en_memoria`, `cargar_indice` | 1503-1740 |
| 9a | Retrieval hibrido + RRF | `_tokenizar`, `_faiss_search` (FAISS), `_bm25_search` (BM25), `_rrf_fusion_multi` (RRF ponderado BM25 x2) | 1741-1798 |
| 9b | Reranker | `reranker_haiku` (Haiku, top-25 -> reordena) | 1799-1929 |
| 10a | Evaluador de suficiencia | `evaluar_contexto_haiku`, `evaluar_contexto_local` | 1930-2092 |
| 9/9b | Recuperacion base (1 pasada) | `buscar` (orquesta QE->FAISS+BM25->RRF->reranker) | 2093-2264 |
| 5/9c | Enriquecimiento: vecinos, articulo, cruzados, semillas | `_fusionar_chunks_sin_duplicados`, `_inyectar_vecinos`, `_ensamblar_contexto_articulo`, `_expandir_con_relacionados`, `_construir_grafo_cruzado`, `_inyectar_cruzados_obligatorios`, `_agregar_contexto_relacionados_v2`, `_extraer_articulos_derivados`, `_extraer_articulos_de_query_original`, `_extraer_articulos_de_query`, `_inyectar_semillas_directas` | 2265-2783 |
| 10 | BUCLE AGENTICO (entry point hibrido) | `buscar_con_evaluacion` (retrieve->evaluate->retry, max 3 iter) | 2784-3163 |
| 10c/12 | Generacion grounded + Capa A | `_recortar_preservando_sancion`, `_seleccionar_chunks_para_generador`, `_regenerar_con_correcciones` (Capa A: regen dirigida), `_normalizar_a_vinetas`, `generar_respuesta` (LLAMA A SONNET + corre Capa A y grounding), `_self_check_haiku` | 3164-3957 |
| 11.2 | Guardrail final (groundedness, 2 capas) | `validar_groundedness` | 3958-4417 |
| — | Utilidades multi-ciudad + CLI | `listar_ciudades`, `borrar_ciudad`, `main` | 4418-4621 |

PUNTOS CALIENTES (donde caen la mayoria de los fixes):
- Capa A / regeneracion dirigida: comentarios y logica en 3338-3642 dentro de
  `generar_respuesta`. La REGLA DE ORO (memoria): el discriminador de una regla de
  Capa A debe ser un HECHO DE LA QUERY (`verificador_caso.detectar_hechos`), NUNCA
  una subcadena de la RESPUESTA (el LLM la fabrica/cita el articulo).
- Guardrail de grounding (Q7/Q8 Uber): logica de remision en
  `router/verificador_grounding.py` (`niega_remision`, `afirma_remision`,
  `_remision_valida_para`, `verificar_grounding`) + el ensamble en
  `generar_respuesta` (~3553-3642). Pendiente documentado en RED_DE_SEGURIDAD.md.
- Federal/UMA: `_anotar_pesos_federal` (1238) — solo CARRETERAS-FEDERAL,
  cuota_diaria == UMA == 117.31 MXN (confirmado, no discutible).

---

## 4) FLUJO DE INGESTA (pipeline.py) — etapas resumidas

`main()` (1833) orquesta. Fases (los nombres `fase_N_` conviven con una
numeracion antigua y otra nueva; el orden logico es):

```
  fase_1_validar_entrada_local()           valida que haya PDFs de entrada
        v
  fase_2_descubrir_pdfs_locales()          inventario de PDFs
        v
  fase_3_triage_extraer_convertir()        clasificar_documento() -> _extraer_pdf()
        |   (OCR/parsing por tipo: reglamento, multa, formato gubernamental)
        v
  fase_3_consolidar_convertidos()          unifica a texto plano (.txt/.md)
        v
  fase_4/3_limpiar_normalizar()            _normalizar_texto_corpus(), dedup, encoding
        v
  fase_5/4_chunk_enrich()                  CHUNKING LEGAL:
        |   - chunking_legal_semantico_v2()  (structure-aware por articulo)
        |   - _chunk_articulo_structure_aware(), _sa_* (sancion-aware)
        |   - extraer_jerarquia_legal(), inferir_tags_contextuales() (Contextual RAG)
        v
  fase_6_quality_gates()                   cobertura/completitud/trazabilidad
        v
  fase_7_indexar()                         genera embeddings -> FAISS + corpus BM25
```

Helpers de chunking clave: `_dividir_respetando_fronteras` (444),
`_aplicar_overlap` (517), `_partir_texto_largo` (552),
`chunking_legal_semantico_v2` (811). El LLM de tags corre LOCAL
(`_llamar_llm_local`, 184) = $0.

---

## 5) PUNTOS DE INTEGRACION PARA LA WEB APP

### Que YA existe
- `api.py` (FastAPI) — 3 endpoints:
  - `GET /salud` — healthcheck (modelo, estrategia, estado de cache, auth_bypass).
  - `POST /consulta` — `{query, ciudad, user_id?}` + header `Authorization: Bearer <JWT>`
    -> `{respuesta, audio_url?, cache_hit, cache_sim?, confianza, guardrail, costo_usd, iteraciones}`.
  - `POST /consulta/voz` — audio multipart -> Whisper local (STT) -> mismo flujo.
  - CORS abierto (`*`) en dev — RESTRINGIR en prod.
  - Sirve los mp3 del cache como estaticos en `/audio/<hash>.mp3`.
  - Logica de cuota correcta: cache HIT = gratis (no descuenta aunque el limite este
    agotado); MISS = `_verificar_cuota()` (402 si agotado) + `auth.descontar_query()`.
- `auth.py` (Supabase) — `verificar_token()`, `obtener_usuario()`, `descontar_query()`,
  modo BYPASS si no hay `SUPABASE_URL`/`SUPABASE_SERVICE_KEY` en `.env`.
- `cache_db.py` — `inicializar()` (carga SQLite->RAM al startup), `guardar()`, `stats()`.
- `tts_client.py` — TTS OpenAI (mp3 idempotente por hash). `telemetria_cobertura.py` — backlog de huecos.

### Que FALTA para servir la web app (insumo para Fase E)
- Frontend web (decidir: seguir con Streamlit vs SPA React que consuma `api.py`).
- PWA: `manifest.json` + service worker + "Add to Home Screen" (instalable desde celular).
- Endpoints de pagos web (tiers Basico/Pro) + webhooks — NO existen aun.
- Endpoints de gestion de usuario/plan (signup, estado de cuota) mas alla del JWT.
- Deploy en Railway (Dockerfile/Procfile, vars de entorno, persistencia del SQLite/mp3).
- Endurecer CORS, rate-limiting, y servir audio desde almacenamiento durable (no disco efimero).

---

## 6) RIESGO GOD-FILE + PLAN DE REFACTOR DIFERIDO

`search.py` (4621 lineas, 68 funciones) concentra TODA la logica del cerebro. Es la
causa raiz del "spaghetti que se rompe con cada fix": un cambio en una capa puede
romper otra sin que se note. El refactor recomendado (DIFERIDO) parte el god-file
siguiendo exactamente las capas de la seccion 3:

| Modulo propuesto | Capas que absorbe (lineas actuales) |
|---|---|
| `nucleo/query_transform.py` | Step-Back + HyDE + traduccion juridica (1197-1357, 1503-1740) |
| `nucleo/retrieval.py` | FAISS + BM25 + RRF + `buscar` (1741-1798, 2093-2264) |
| `nucleo/reranker.py` | `reranker_haiku` (1799-1929) |
| `nucleo/evaluador.py` | suficiencia (1930-2092) |
| `nucleo/enriquecimiento.py` | vecinos/cruzados/semillas (2265-2783) |
| `nucleo/agentic_loop.py` | `buscar_con_evaluacion` (2784-3163) |
| `nucleo/generador.py` | `generar_respuesta` + Sonnet (3428-3772) |
| `nucleo/capa_a.py` | regen dirigida + verificadores (3164-3427, 3773-3957) |
| `nucleo/guardrails.py` | `validar_groundedness` (3958-4417) |
| `nucleo/cache_ram.py` | cache_* (1358-1502) |
| `nucleo/infra.py` | errores/retry/config (46-901) |

CONDICIONES INNEGOCIABLES PARA EL REFACTOR (no antes):
1. DIFERIDO hasta DESPUES de Fase E (produccion). No se refactoriza un god-file
   justo antes de lanzar.
2. SIEMPRE con red de seguridad: `tests/harness_produccion.py --si` VERDE antes ->
   refactor -> VERDE despues. Sin baseline verde previo, no se toca (AGENTS.md regla 4).
3. Modulo por modulo, harness entre cada extraccion. Nunca todo de golpe.

---

## 7) PENDIENTE DE CALIDAD ABIERTO (no es de esta fase)
- Q7/Q8 (casos Uber en CARRETERAS-FEDERAL): interceptados por el guardrail de
  grounding. Costo $0, CERO alucinacion (comportamiento SEGURO) pero el usuario no
  recibe la respuesta util. Probable falso positivo del guardrail. Fix dedicado
  pendiente — ver `docs/RED_DE_SEGURIDAD.md`. Tocar `verificador_grounding.py` y/o
  el ensamble en `generar_respuesta` (~3553-3642), siempre con harness verde.
