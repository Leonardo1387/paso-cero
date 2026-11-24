# PLAYBOOK — Ingeniería de Retrieval por Rama (memoria acumulativa)

Propósito: que montar el FAISS de una rama NUEVA del derecho (laboral, corporativo,
mercantil, penal, migratorio, etc.) NO se sienta como empezar de cero. Aquí se acumulan
los bugs ya resueltos, su causa raíz, el fix exacto y —lo más importante— **si el fix es
transferible** a otras ramas o fue específico de una.

Regla de oro (aprendida caro): en este sistema, **el 90% de los "el FAISS no responde"
NO es el índice FAISS** — es (a) no-determinismo del pipeline, (b) gaps de corpus, o
(c) el guardrail vetando correctamente citas fuera de contexto. Diagnostica SIEMPRE en
ese orden antes de tocar embeddings o reindexar.

Última actualización: 2026-09-02 (EVAL F5 jurisprudencia 3 ramas CORPORATIVO/LABORAL/CONSUMIDOR 9/9 verde — ver sección al final)

---

## 0. MAPA DEL PIPELINE (qué corre y en qué orden)

Entrada única: `buscar_con_evaluacion()` en search.py (la llama app.py / api.py).

```
query usuario
  -> traducción jurídica (Haiku)         [vial: _traducir_query_a_juridico | escudo: _..._escudo]
  -> buscar():
       Step-Back QE (Haiku) + HyDE (Haiku)   [SOLO vial; escudo va directo, sin QE]
       FAISS (q_esp,q_abs,hyde) + BM25 (q_esp,q_abs)
       RRF ponderado (_rrf_fusion_multi)       [BM25 peso POR-RAMA: vial 1.0, COMEX/FISCAL 2.0]
       -> top-25 RRF (RERANKER_POOL)
  -> expansiones $0 (vecinos, cruzados, relacionados_v2, semillas)
  -> reranker Haiku 2ª pasada -> recorta a MAX_CHUNKS_LLM=8
  -> evaluador (vial: Haiku/local con retry | escudo: bypass, sin retry)
  -> generar_respuesta(): Sonnet (temp=0) -> validar_groundedness (guardrail) -> respuesta
```

Constantes clave (search.py): `RERANKER_POOL=25`, `MAX_CHUNKS_LLM=8`,
`CORPUS_ESCUDO_LEGAL={CONSUMIDOR, LABORAL, FISCAL-SAT, COMEX}`.

"Escudo" = carril legal-neutro (sin jerga vial). Toda rama nueva del derecho entra como
escudo. El carril vial (CDMX/CARRETERAS-FEDERAL/CUERNAVACA/MONTERREY) es aparte y NO se
debe tocar.

---

## 1. DÓNDE VIVE EL NO-DETERMINISMO (y cómo matarlo) — TRANSFERIBLE A TODAS LAS RAMAS

Síntoma clásico ("el FAISS no queda"): la MISMA pregunta a veces responde bien y a veces
declina. Frustración histórica #1. NO es el índice: es que el pipeline recupera un
conjunto DISTINTO de chunks en cada corrida.

Fuentes de no-determinismo — TODAS son llamadas Haiku (los LLM NO son deterministas ni a
temperature=0; el routing/batching del lado servidor varía la salida):

| Etapa | ¿No-determinista? | Fix aplicado |
|---|---|---|
| FAISS | No (vector fijo, encode memoizado) | — |
| BM25 | No (corpus cacheado, sorted estable) | — |
| RRF (`_rrf_fusion_multi`) | No (dict + sorted por score) | — |
| **Traducción jurídica (Haiku)** | **SÍ** — alimenta TODO el retrieval | **Memoización por query** |
| Step-Back / HyDE (Haiku) | SÍ (solo vial) | pendiente si se vuelve problema en vial |
| **Reranker Haiku 2ª pasada** | **SÍ** — elegía QUÉ 8 chunks ve Sonnet | **Set determinista (RRF fija membresía)** |
| Evaluador Haiku (retry) | SÍ (solo vial) | escudo lo bypassa (sin retry) |

### FIX aplicado 2026-08-03 (handoff EVAL #4 -> #5) — escudo-scoped

**Bug:** 7/8 queries COMEX no-deterministas (probe `_probe_determinismo_comex.py`, N=3).
El set de 8 chunks que llega a Sonnet cambiaba entre corridas (C2: 0/18 chunks estables).
El guardrail luego vetaba "según el sorteo".

**Causa raíz (dos, encadenadas):**
1. `_traducir_query_a_juridico_escudo` (Haiku) daba query traducida distinta cada vez ->
   embeddings/FAISS/BM25/RRF distintos -> pool distinto.
2. `reranker_haiku` decidía la MEMBRESÍA del top-8 con su score ruidoso -> con empates
   enteros 0-10 masivos en el borde del corte, el conjunto bailaba.

**Fix (search.py, todo gated a escudo — vial intacto):**
1. `_TRAD_ESCUDO_CACHE` (dict módulo): memoiza la traducción por texto de query. Misma
   pregunta -> misma traducción -> mismo retrieval. Bonus: −1 Haiku de latencia/costo.
2. `reranker_haiku(..., _set_determinista=True)` (activado con `_es_escudo`): el CONJUNTO
   que sobrevive lo fija el score RRF (100% determinista); Haiku solo REORDENA dentro de
   ese set fijo (para lost-in-the-middle), ya no decide quién entra. Desempates
   deterministas: `(-rrf_score, chunk_id)`. Rutas de fallo (sin api_key / excepción)
   también ordenan por RRF+id.

**Verificación ($0 + barato):** `_probe_determinismo_comex.py` pasó de 7/8 flaky a **0/8**
(8/8 estable). No requirió las 12 de vial (el fix es escudo-scoped; `grep` confirmó que
vial pasa `_set_determinista=False` por default). Harness vial corrido igual esta vez por
precaución: 12/12 PASS.

**TRANSFERIBLE:** SÍ, a TODA rama escudo (laboral, corporativo, etc.). El fix ya aplica
a cualquier rama en `CORPUS_ESCUDO_LEGAL` automáticamente. Al montar una rama nueva NO
hay que reimplementar esto — ya está gated por `_es_escudo`. Solo verifica que la rama
nueva esté en `CORPUS_ESCUDO_LEGAL`.

**Lección para ramas nuevas:** ANTES de tocar embeddings/corpus, corre el probe de
determinismo. Si el retrieval no es reproducible, cualquier eval que corras miente
(mide azar, no calidad). Determinismo primero, SIEMPRE.

---

## 2. GAPS DE CORPUS vs FALLO DE RETRIEVAL vs GUARDRAIL (cómo distinguirlos $0)

Tras el determinismo, los declines que quedan tienen 3 causas distintas. Distinguirlas
es $0 (leer `guardrail_razon` + `arts_ctx` del probe) y decide qué fix aplicar:

| Señal en el probe | Causa | Fix correcto |
|---|---|---|
| `interceptado=False` + Sonnet dice "los fragmentos no contienen..." | **Gap de corpus real** (el texto NO está indexado o está como tabla) | FIX-C: agregar/reindexar el PDF. NO toques ranking. |
| `metodo=heuristica_local` + "articulos citados [X] no encontrados en contexto" | **Retrieval**: el art. correcto existe pero no llegó al top-8 | FIX-B: subir ese art. (poblar campo `articulo`, sub-queries dirigidas, o peso BM25) |
| `metodo=haiku_guardrail` + "afirma hechos ... el contexto solo tiene parcial" | **Retrieval parcial**: llegó el vecino/tabla, no el detalle | FIX-B/FIX-C según si el texto existe |

**NUNCA relajar `validar_groundedness`.** Cuando vetea, es porque Sonnet citó algo fuera
del contexto recuperado = alucinación potencial. Relajarlo muestra citas no verificadas
al usuario (peor que declinar). El guardrail es correcto; el trabajo es DARLE el chunk
correcto, no callarlo.

---

## 3. AJUSTES DE RETRIEVAL YA VALIDADOS (por rama)

- **Peso BM25 por rama** (`_RRF_PESO_BM25_POR_RAMA`): vial 1.0 (global, handoff #48),
  COMEX/FISCAL-SAT 2.0 (handoff #91 — en estas ramas BM25 es el héroe: docs nombrados
  T-MEC, Anexo 20, Código Fiscal; FAISS/MiniLM falla). CONSUMIDOR/LABORAL siguen en 1.0
  por falta de evidencia $0 aún. **Para rama nueva:** si el corpus tiene documentos muy
  "nombrados" (leyes/tratados con nombre propio citados literalmente), probar subir BM25
  a 2.0 con una sonda $0 antes de asumir.
- **QE viales (Step-Back/HyDE/categoría/keywords/celular) están DESACTIVADOS en escudo**
  (`_es_escudo`). Los mapas keyword->artículo son de CDMX y colisionan por número con
  otras leyes. NO los actives para una rama nueva sin construir sus propios mapas.
- **Reranker escudo** usa `RR_SYSTEM_PROMPT_ESCUDO` (neutro, sin encuadre vial).

---

## 4. CHECKLIST PARA MONTAR FAISS DE UNA RAMA NUEVA (laboral, corporativo, ...)

1. Ingesta/chunking con el pipeline de la skill `rag-pipeline-local` (Fases 3-7 de
   AGENTS.md). Poblar bien el campo `articulo` en metadata (crítico para el guardrail).
2. Añadir la rama a `CORPUS_ESCUDO_LEGAL` en search.py -> hereda GRATIS el determinismo
   (sección 1) y el carril neutro.
3. Correr `_probe_determinismo_comex.py` adaptado (cambiar filtro_ciudad y queries) ->
   confirmar 0/N flaky ANTES de evaluar calidad.
4. Probe con Sonnet (barato, acotado a la rama) leyendo `guardrail_razon` -> clasificar
   cada decline con la tabla de la sección 2.
5. Gaps de corpus -> agregar PDFs (pedir OK, gasta reindex). Retrieval -> FIX-B. NO
   tocar guardrail, NO tocar vial.
6. Registrar aquí lo aprendido de la rama (bug -> fix -> transferible?).

---

## 6. METADATA DE ARTÍCULO ROTA (FIX-B masivo COMEX/FISCAL) — hallazgo 2026-08-03

**Bug:** El campo `articulo` de la metadata NO coincide con el artículo real del texto en
el 95% de los chunks COMEX y 52% de FISCAL-SAT que contienen encabezados de artículo
(auditoría $0, ver docs/INVENTARIO_CORPUS_POR_FAISS.md sección 0). Ejemplo canónico:
Ley Aduanera, 14 chunks consecutivos etiquetados `articulo='13.'` cuyos textos son
ARTÍCULO 14, 14-B, 14-C, 14-D, 15, 144. Sólo hay 19 valores DISTINTOS de `articulo` para
915 chunks — el chunker congeló el artículo del chunk-cabecera y lo arrastró a todas las
continuaciones.

**Por qué importa (cadena de daño):**
1. `generar_respuesta` (search.py L4131) arma el encabezado que ve Sonnet como
   `[Fragmento N | ... Art: {reg.get('articulo')}]`. Con la metadata rota, a Sonnet se le
   dice que un texto del Art.151 es "Art.13". Sonnet cita según ese encabezado equivocado.
2. `validar_groundedness` (L4778) construye `arts_en_contexto` desde el MISMO campo roto.
   Cuando Sonnet cita el número correcto tomándolo de la PROSA (no del encabezado), el
   guardrail no lo halla en `arts_en_contexto` y VETA una cita correcta -> decline.
3. Mitigación parcial ya existente: `_PAT_ART_TEXTO` (L4801) cosecha `[Art. N` del INICIO
   del texto, y la familia R1x normaliza formatos. Pero eso sólo rescata el artículo del
   chunk-cabecera; los chunks de continuación (la mayoría) siguen con el número errado.

**Causa raíz:** el pipeline de chunking `structure_aware` viejo (COMEX/FISCAL) no re-detecta
el artículo por chunk; hereda el del bloque. El chunker nuevo (LABORAL 10% / CONSUMIDOR 3%
de mismatch) sí lo hace bien.

**Fix propuesto (FIX-B, $0 de embeddings, POST-PROCESO de metadata):** recorrer
metadata.json y, por cada chunk, re-derivar `articulo` del PRIMER encabezado real de su
texto (`ARTÍCULO N` / `Art. N` / `[Art. N |`), con herencia SÓLO cuando el chunk no abre
artículo nuevo (continuación real). NO se re-embeddea; el vector no cambia, sólo la
metadata que alimenta encabezado+guardrail. Verificación: re-correr la auditoría de
sección 0 (mismatch debe caer <10%) + probe COMEX Sonnet acotado (los declines C1–C7).

**TRANSFERIBLE:** SÍ — misma corrección aplica a FISCAL-SAT y a cualquier rama montada con
el chunker viejo. Ramas con chunker nuevo ya nacen sanas; igual correr la auditoría $0
antes de evaluar calidad (metadata rota = evals mienten, igual que el no-determinismo).

**Corrección al handoff #5:** el #5 clasificó 6 declines COMEX como "GAP CORPUS / falta el
PDF". La auditoría $0 probó que el texto SÍ está indexado en los 6 casos (grep en
metadata). NO hay FIX-C de documento ausente pendiente. C5 es este bug de metadata; C1,
C2, C4, C6, C7 son ranking (subir el chunk correcto al top-8: peso BM25 ya en 2.0, faltan
sub-queries dirigidas por concepto aduanero, hoy OFF en escudo — ver sección 3).

**RESULTADO REAL — FIX-B APLICADO A COMEX (2026-08-03, handoff #6 ejecutado):**
- `metadata.json` COMEX reescrito: mismatch **90% -> 4%** (6839/7572 -> 306/7572), 17,863/19,003
  chunks reetiquetados. Backup `metadata.json.bak_fixb_20260803_215143`. `faiss_index.bin`
  INTOCADO (mtime Jul 30 sin cambios). Idempotente confirmado (re-dry-run = 0 cambios).
- Probe Sonnet `scripts/_probe_comex_veto.py` (~$0.09, OK del dev). El veto por metadata
  DESAPARECIÓ: **C2, C4, C6, C7, C8 pasaron de decline a RESPONDE** (guardrail_interceptado=
  False). `arts_ctx` ahora muestra números reales y variados (121, 154, 156-Bis, 86-A, 104,
  116, 42...) donde antes había ~19 valores repetidos tipo '13'.
- Quedan 3 interceptados pero YA NO por el bug de metadata (no es regresión):
  - C1: `haiku_guardrail` — falta la Regla General Interpretativa 2a en corpus (gap real/ranking).
  - C3: `heuristica_local` — "articulos citados [] no encontrados": Sonnet no citó NINGÚN
    artículo en su prosa aunque el contexto tenía 104/116/42 correctos (problema de generación,
    no de metadata).
  - C5: `haiku_guardrail` semántico sobre el fondo (subvaluación/embargo precautorio) — ya no
    es "no halla Art en arts_en_contexto"; es juicio de suficiencia del contenido.
- CONCLUSIÓN: FIX-B cumplió su objetivo (matar el veto por metadata rota). Los declines
  residuales son de RANKING/CORPUS/GENERACIÓN, se atacan por separado. NO tocar el guardrail.

**RESULTADO REAL — FIX-B APLICADO A FISCAL-SAT (2026-08-03, handoff EVAL #7 ejecutado):**
- `metadata.json` FISCAL-SAT reescrito: mismatch **30% -> 4%** (4056/13699 -> 509/13699),
  10,584/21,141 chunks reetiquetados. Backup `metadata.json.bak_fixb_20260803_220213`.
  `faiss_index.bin` INTOCADO (mtime 2026-07-29 sin cambios). Idempotente confirmado
  (re-dry-run = 0 cambios, mismatch estable 4%).
- Probe Sonnet `scripts/_probe_fiscal_veto.py` (~$0.07, OK del dev; 6 queries article-heavy
  F1-F5,F7 del eval 2aug). **0 vetos por metadata rota** (objetivo cumplido):
  - F2, F4, F5 RESPONDEN sustantivo con artículos correctos (17-H/17-J, 143/146-D,
    responsabilidad solidaria CFF 26/27). `arts_ctx` muestra números reales y variados.
  - F3 ÚNICO interceptado (heuristica_local): `articulos citados [] ... contexto tiene ['12']`.
    NO es metadata: recuperó Ley_IEPS+Reglamento_LIVA cuando esperaba Ley_IVA -> fallo de
    RANKING (trajo el impuesto equivocado), no regresión.
  - F1, F7 declinan pero en la GENERACIÓN Sonnet (guardrail_interceptado=False): juzgó que el
    art. específico (140 LISR / prelación embargo) no estaba en los chunks. Decline honesto de
    contenido, no veto de metadata.
- CONCLUSIÓN: idéntico patrón a COMEX. FIX-B transferible confirmado en 2ª rama. Declines
  residuales = ranking/corpus/generación. NO tocar el guardrail.

---

## 5. LO QUE NO SE DEBE HACER (cementerio de errores caros)

1. NO asumir que "el FAISS no responde" = problema del índice. Diagnostica determinismo
   -> corpus -> guardrail en ese orden, $0, con probe antes de gastar.
2. NO relajar `validar_groundedness` para "arreglar" declines. Eso rompe la garantía
   anti-alucinación (el valor del producto legal).
3. NO correr las 12 de vial por cada fix escudo (regla AGENTS.md #1 act. 2026-08-03).
   Vial casi nunca se toca; validá la rama que tocas.
4. NO agregar normalizadores de formato de artículo (familia R1x) creyendo que es bug de
   formato: el handoff EVAL #4 probó que los declines COMEX eran retrieval/corpus, NO
   formato. Los R1x ya funcionan.
5. NO correr evals caros sobre un pipeline no-determinista: medís azar.

---

## 6. BITÁCORA DE FIXES (AGENTS.md #5)

### 2026-08-04 — Sprint A / A2: campo `motivo_decline` en audit log ($0, sin LLM)
- BUG/GAP: el audit log registraba `suficiente=False` pero sin categorizar POR QUÉ; cada
  decline se perdía como texto libre en `razon`. No se podía separar ranking vs corpus vs
  metadata sin re-correr el harness (gasta).
- CAUSA: faltaba derivar una etiqueta cerrada de las señales que YA existen en runtime.
- FIX: `_clasificar_motivo_decline(chunks_finales, corpus_gap)` (search.py ~L430), heurística
  $0 sin red. Se invoca UNA sola vez en el bloque de audit log (~L3780) y solo cuando
  `not suficiente`; si la respuesta se sirvió bien el campo es `None`. Taxonomía:
    gap_corpus   = corpus_gap flag (metodo_eval=heuristica_corpus_gap) o sin chunks.
    metadata_mala= campo `articulo` diverge de los encabezados ARTICULO del texto (residuo FIX-B).
    ranking_bajo = hubo chunks pero max(rerank_score) < MIN_RERANK_SCORE (4.0), o fallback.
- CÓMO SE VERIFICÓ ($0, sin gastar): `scripts/_probe_a2_motivo_decline.py` — syntax+import,
  4 casos frontera (gap/ranking/metadata/fallback) + robustez a rerank_score no numérico +
  invocación única. `router/legal_ids.py` autotest verde. TODO VERDE.
- CARRIL VIAL: intacto. El helper es post-loop, read-only sobre chunks ya recuperados; no
  toca retrieval, generación ni guardrail. grep confirma invocación aislada al audit log.
  Por AGENTS.md #1 (rama-scoped, no toca código compartido vial) NO requiere harness vial.
- TRANSFERIBLE: sí, agnóstico de rama; útil para instrumentar recall en cualquier FAISS nuevo.

### 2026-08-04 — Sprint A / A3: taxonomía cerrada de `materia` ($0, solo docs)
- Se CONGELÓ la taxonomía de `materia` por rama en ESPEC §6.1 (COMEX 14, FISCAL-SAT 16,
  LABORAL 12 reservada, VIAL 7 no-reetiquetar, TRANSVERSAL 7). snake_case ASCII, valor único
  obligatorio + 2ª transversal opcional en `sub_materia`. taxonomia_version:1. Cierra el TODO
  de ESPEC §6 y habilita el router §4.1 (JSON determinista) y el cruce §4.3 sin re-embeddear.

### 2026-08-05 — BOOST POR DOCUMENTO NOMBRADO (handoff #11→#12, $0, determinista)
- BUG/GAP: en ramas legales-neutro (FISCAL-SAT/COMEX) el abogado NOMBRA la ley ("Ley del IVA",
  "Código Fiscal", "Ley Aduanera") pero los documentos SATURADORES de alto volumen (RMF 9,608 ch,
  LFD 4,058, RGCE+Anexos) aplastan a la ley específica (Ley_IVA 577) en el top-K. HyPE (handoff #11)
  NO lo resolvía: indexa preguntas coloquiales y el abogado escribe formal.
- CAUSA: PROPORCIÓN+RANKING, no lenguaje. El chunk correcto está indexado pero no sube.
- FIX: `router/documentos_nombrados.py` (dicc POR RAMA nombre-de-ley→campo `documento`, regex sobre
  texto normalizado sin acentos) + bloque en `search.py buscar()` (~L2916): detecta docs nombrados →
  FAISS+BM25 RESTRINGIDO a esos chunks (q_esp + query_juridica) → suma esas listas al MISMO
  `_rrf_fusion_multi`. Aditivo, reversible, $0 (sin LLM). Mecanismo A del handoff #11 §4.3.
- GATE (OJO, el handoff #11 lo tenía INVERTIDO): NO usar `_es_escudo` — FISCAL/COMEX SÍ son escudo.
  El gate real es "la rama tiene diccionario": solo FISCAL-SAT/COMEX → todo lo demás (vial) →
  detectar_docs_nombrados()=set() → pipeline byte-idéntico.
- CÓMO SE VERIFICÓ ($0): `scripts/_probe_boost_doc.py` (detección+gate, TODO VERDE);
  `scripts/_probe_boost_efecto_rrf.py` (efecto real ranking: Ley_IVA 3→12 chunks en top-12;
  Ley_Aduanera rank 5→1). Harness ($0.1434): `scripts/_eval_fiscal_comex_handoff11.py` → global 80%,
  FISCAL 100%, COMEX 60%, 0 MAL, 0 alucinaciones. COMEX 0.5 = artefacto de rúbrica (3 docs_esperados
  exigentes), no fallo de retrieval — respuestas sustantivas y correctas.
- CARRIL VIAL: intacto (gate $0 verificado: vial→set vacío). Toca `buscar()` (compartido) → si se
  commitea, requiere gate vial `tests/harness_produccion.py --si` antes (AGENTS.md #1/#4). NO commiteado aún.
- TRANSFERIBLE: SÍ a cualquier rama legal-neutro. Al montar rama nueva, añadir su bloque en
  `_DOCS_POR_RAMA` (router/documentos_nombrados.py) con los nombres EXACTOS de `documento` de su metadata.

### 2026-08-05 — RÚBRICA NÚCLEO (honesta) + gap de recall residual aislado (handoff EVAL #13, $0)
- QUÉ: recalibrar la métrica del eval a lo que un abogado llamaría "bien" (doc NÚCLEO recuperado +
  respuesta sustantiva + grounded) y aislar el gap de recall REAL que la rúbrica vieja tapaba.
- CAMBIOS ($0, solo scripts de eval, NO tocan producción → sin gate vial): en
  `scripts/_eval_fiscal_comex_handoff11.py` (a) match de cobertura por PREFIJO (exacto | startswith |
  primeros-12ch) → robusto a docs seccionados (NotasNacionalesTIGIE_SeccionIV matchea el esperado
  NotasNacionalesTIGIE, arregla el BUG DE RÚBRICA de DC4); (b) campo `doc_nucleo` por query +
  veredicto = BIEN si núcleo recuperado, 0.5 si núcleo ausente pese a respuesta sustantiva.
  `cobertura_docs` degradada a métrica SECUNDARIA informativa. Nuevo `scripts/_replay_rubrica_13.py`
  (replay $0 sobre el jsonl viejo, sin API).
- RESULTADO (replay $0 sobre la corrida #12 ya pagada, sin gastar): COMEX 5/5 = 100% (DC1/DC2/DC3/DC4
  suben a BIEN — eran artefacto de rúbrica: núcleo SÍ salía). FISCAL 4.5/5 = 90%. GLOBAL 9.5/10 = 95%.
  Confirma el diagnóstico del handoff #13 §3: "no hubo retrieval" era FALSO; los 0.5 COMEX eran la vara,
  no el motor. Re-medir end-to-end (Paso 2, ~$0.14) es OPCIONAL: la generación no cambió, solo la vara.
- HALLAZGO CLAVE — el gap residual NO estaba donde el handoff predijo (DC3/DC1): la rúbrica honesta
  DESTAPÓ el único 0.5 real = **DF4 / `Ley_IVA`**. La rúbrica vieja le daba 1.0 por cobertura≥0.5
  contando el CFF Art.19 (representación) aunque fuera el artículo EQUIVOCADO; la respuesta misma admite
  "los fragmentos no contienen los artículos de la Ley del IVA". Es recall genuino, 0 alucinación.
- CAUSA RAÍZ (aislada $0 con `scripts/_diag_retrieval_estres.py`, reapuntado a DF4+DC3): para
  `Ley_IVA` en la query de devolución, FAISS-crudo lo deja **AUSENTE del top-15** (gap SEMÁNTICO:
  embedding no matchea; solo BM25 lo ve, #4). En la fusión RRF entra al pool-25 pero hundido (#19 con
  peso_bm25=1.0, #15 con peso 2.0) y NO sobrevive al top-8 que llega al generador. Subir peso_bm25
  ayuda pero NO basta por sí solo. Candidatos de fix (diferibles, para track #14): peso_bm25 por-rama
  más agresivo + boost-por-documento ya cubre Ley_IVA por nombre (verificar por qué no lo rescató en
  esta query) o reranker que priorice el doc-núcleo nombrado.
- DC3 / `TMEC_05` (secundario, NO baja puntos, núcleo TMEC_04 sí sale): en simulación RRF local SÍ
  llega al top-8 (#6). Que en la corrida real entrara TMEC_02 en su lugar apunta al reranker Haiku /
  Step-Back QE, NO a la fusión. No bloquea (0 alucinación, núcleo presente).
- NO BLOQUEANTE DEL MVP-DEMO: eje SEGURIDAD sigue VERDE (0 alucinaciones, núcleo siempre presente en
  9.5/10). El residual es mejora de recall de un secundario/artículo específico, diferible a track #14.
- CÓMO SE VERIFICÓ ($0): `venv/bin/python scripts/_replay_rubrica_13.py` (95% global) +
  `venv/bin/python scripts/_diag_retrieval_estres.py` (etapa exacta donde cae cada doc). AST OK.

---

## JURISPRUDENCIA GATED — COMEX/FISCAL-SAT (2026-08-06, HANDOFF_CORPUS_2026-08-06_2 B/C/D)

BUG/NECESIDAD: el corpus de tesis (SCJN/TFJA) estaba scrapeado pero sin indexar; faltaba
exponerlo como CRITERIO interpretativo sin contaminar el guardrail de groundedness (una tesis
NO es ley vigente).

CAUSA DE DISEÑO: mezclar tesis en el FAISS de ley las trataría como fundamento → alucinación
legal. Además pipeline.py fase 5/7 hace REBUILD por rama (riesgo de borrar los 122 docs COMEX).

FIX (todo $0, embeddings locales):
1. Índices SEPARADOS 07-index/<RAMA>-JURISPRUDENCIA/ (COMEX 587, FISCAL-SAT 3,071). Build con
   `bash scripts/_build_juris.sh <RAMA>` → convierte JSONL a chunks (1 tesis=1 chunk, tipo=tesis,
   articulo=clave para no falso-vetar) y corre SOLO fase 7 sobre índice nuevo y aislado.
2. pipeline.py fase_7: añadida propagación CONDICIONAL de metadata jurídica extendida
   (organo/registro/clave/epoca/sala/materia/fechaPublicacion) SOLO si el chunk la trae →
   aditivo, registro byte-idéntico para ley/vial. Sin esto, fase 7 dropeaba esos campos.
3. search.py: `_recuperar_tesis_juris(rama, qj)` recupera tesis del índice juris (FAISS+BM25x2,
   PESO_TESIS=0.6) y se inyectan al pool en buscar_con_evaluacion (1a iteración). El generador
   marca los fragmentos [TESIS/JURISPRUDENCIA] y añade PROMPT_TESIS_CRITERIO (ley=FUNDAMENTO,
   tesis=CRITERIO, no inventar rubros/claves).
4. ciudades.py: las 2 ramas juris se excluyen del selector (no consultables solas).

GATE (por qué NO toca vial — AGENTS.md #1): el bloque juris solo actúa si existe
07-index/<RAMA>-JURISPRUDENCIA/. Solo COMEX/FISCAL-SAT lo tienen → CDMX/GDL/MTY/vial devuelven
[] (dead code). Verificación $0: `venv/bin/python tests/probe_juris_retrieval.py` →
GATE vial OK (0 tesis en CDMX/GDL/MTY/CONSUMIDOR) + MIXTO OK (COMEX/FISCAL traen ley+tesis con
clave/organo/epoca poblados).

TRANSFERIBLE a otras ramas (laboral/corporativo): mismo patrón — scrapear tesis → añadir rama a
RAW_DIR de jsonl_to_pipeline_input.py → `_build_juris.sh <RAMA>`. El gate y el prompt ya son
genéricos por rama.

PENDIENTE (gasta, pedir OK): TAREA E5.2 batería Sonnet 6 queries (~$0.50) para afinar PESO_TESIS
y validar que cita ley(fundamento)+tesis(criterio) sin alucinar rubros. Retrieval $0 ya PASA.

CÓMO SE VERIFICÓ ($0): tests/probe_juris_retrieval.py (gate+mixto) + Streamlit AppTest de app.py
(vista Consulta vial intacta + vista DOF renderiza aislada por st.stop, COMEX muestra 2 pubs
reales). py_compile OK en search.py/pipeline.py/app.py/router/*.

## UI DOF DASHBOARD (2026-08-06, TAREA D — solo app.py + router/dof_view.py)
Vista "📰 Novedades DOF" (radio en sidebar) que LEE los JSONs de ~/code/dof-pipeline/
(data/dof/clasificado/<fecha>.json), NO integra el pipeline. Dashboard por área → click →
publicaciones → [Descargar TXT $0] + [Resumir Haiku ~$0.001]. Gate: si vista=DOF, render + st.stop()
ANTES del cuerpo vial → sección de consulta byte-idéntica cuando vista=Consulta (default).
Hoy el pipeline DOF solo clasifica COMEX (2 pubs); las demás áreas muestran "aún no cubierta".

## R1g — GUARDRAIL CLAVE-AWARE PARA JURISPRUDENCIA (2026-08-06, HANDOFF EVAL #15)
BUG: la batería de 10 queries de jurisprudencia (5 FISCAL + 5 COMEX) recuperaba tesis al pool
(fix #14 CUOTA_TESIS OK) pero el guardrail final `validar_groundedness` DECLINABA en falso.
CAUSA RAÍZ (verificada $0, scripts/_paso1_hipotesis_claveaware.py): el núcleo del guardrail es
100% numérico-céntrico — cosecha `art N` (enteros) de la respuesta y exige intersección con los
artículos numéricos del contexto. Las TESIS guardan su identidad en el campo `clave`
(ej. '1a./J. 174/2025 (11a.)', 'I.4o.A.10 A (11a.)'), NUNCA un entero → una clave de tesis vale
CERO para el grounding aunque Sonnet la cite correctamente como criterio y la tesis esté en el pool.
FIX (R1g, permit-only, misma clase que R1/R1b..R1f): `router/legal_ids.claves_citadas_en_pool()`
detecta claves de tesis del POOL citadas LITERALMENTE (verbatim, normalizado por espacios/caja) en
la respuesta; en `search.py::validar_groundedness` una rama gated a `ciudad in (COMEX,FISCAL-SAT)`
marca grounded-por-criterio (metodo="clave_aware_local") cuando eso pasa. AIRTIGHT anti-alucinación:
el match es contra la metadata REALMENTE recuperada → imposible avalar una clave que no esté en el
pool (medido: 0 claves fuera de pool en 10 queries). Los 3 guards anti-alucinación (excepción
inventada / cita de ley externa / alcohol) corren ARRIBA y NO se relajan; R1g sólo convierte
bloqueo-falso→permitir.
DECISIÓN DE DISEÑO clave: se DESCARTÓ poblar `preceptos_interpretados` (parsear "artículo N" del
texto de la tesis) — en el PASO 1 NO aportó ningún flip adicional y SÍ abría superficie de fuga (una
tesis que menciona "art. 47" de pasada avalaría una cita alucinada de Art. 47). El clave-aware
verbatim es estrictamente más seguro y cubre los 3 flips por sí solo.
CONSECUENCIA: el fix NO requiere reindexar las ~3,600 tesis (el PASO 3 del handoff #15). El campo
`clave` ya vive en la metadata de las 2 ramas -JURISPRUDENCIA; R1g lo lee en tiempo de guardrail.
NO se tocó ningún FAISS/índice/chunker.
CÓMO SE VERIFICÓ:
 - PASO 1 ($0+, 1 pase Sonnet ~$0.18): scripts/_paso1_hipotesis_claveaware.py — captura texto crudo
   de Sonnet (monkeypatch de validar_groundedness) y compara guardrail ORIGINAL vs VARIANTE. Result:
   ORIGINAL 5/10 bloqueadas; VARIANTE 8/10 grounded, 3 flips reales (F3-CSD, F5-resp-solidaria,
   C4-clasif-NOMs), 0 claves fuera de pool. C1/C5 NO voltean y NO son ceguera-a-tesis (C1 Sonnet
   declinó él mismo; C5 citó "Regla 2.5.1" = hueco de ID punteado en el lado-RESPUESTA, ortogonal).
 - $0: scripts/_verif_r1g_0dolar.py re-pasa las respuestas crudas por el guardrail REAL parcheado
   → 8/10 grounded (metodo clave_aware_local en F2 y C4), C1/C5 siguen bloqueados.
 - Autotest: `venv/bin/python router/legal_ids.py` (incluye 3 casos clave-aware: match verbatim con
   espacios distintos, anti-leak clave fuera de pool, no-match sin clave).
GATE vial (AGENTS.md #1): la rama R1g sólo se evalúa si `ciudad in (COMEX,FISCAL-SAT)`. CDMX/GDL/
MTY/vial/CONSUMIDOR/LABORAL nunca entran → pipeline byte-idéntico para vial. Harness vial NO
requerido (rama-scoped, provablemente fuera del carril vial). Verificación $0: `import search` OK.
PENDIENTE DISTINTO (no jurisprudencia): C5 destapó que el guardrail no cosecha IDs punteados
('Regla 2.5.1' → RGCE-2.5.1) del lado-RESPUESTA (sólo enteros `art N`). Es un hueco de familia-de-ID
del lado respuesta, no de tesis. Registrar como TAREA futura si reaparece.
ARCHIVOS: router/legal_ids.py (claves_citadas_en_pool + autotest), search.py::validar_groundedness
(rama R1g ~L5278). Backups: search.py.bak_r1g, router/legal_ids.py.bak_r1g.

---

## R2 — Decline en jurisprudencia: template mezclaba claves de tesis en "los Art." + falso-decline por clave-no-reproducida (2026-08-07, FASE 5, handoff #20)
RAMAS: COMEX + FISCAL-SAT (gated por presencia de tesis; vial intacto).
SÍNTOMA (baseline #19, batería Sonnet): 3/10 queries jurisprudencia (F2/C4/C5) devolvían un
decline con costo $0.0000 pese a suficiente=True; y el template concatenaba CLAVES DE TESIS
dentro de "verifícalo en los Art. PR.A.C.CN. J/7 A (11a.) … del Código Fiscal" (absurdo: una
clave de tesis NO es un artículo).
CAUSA RAÍZ (dos defectos independientes):
 - DEFECTO A: `_arts_fuente` cosechaba `chunk["articulo"]` de TODOS los chunks_seguros. En ramas
   con jurisprudencia el chunk-tesis tiene `articulo`==`clave` → la clave entraba al set de
   artículos del template de decline.
 - DEFECTO B: NO era un corto-circuito (refuta la hipótesis del #19). costo_usd=0.0 es POR DISEÑO:
   Sonnet SÍ genera un borrador, `validar_groundedness` lo bloquea y api.py L521-532 devuelve
   USO_GUARDRAIL sin cobrar ni cachear (blindaje anti-cache-envenenado). El falso-decline ocurría
   cuando el borrador se apoyaba en un criterio SIN reproducir la clave verbatim → clave_aware_local
   (R1g) no podía fundarlo. Prueba decisiva: F2 vs F5, mismo pool (2 tesis, 0 ley); F5 pasó porque
   citó las claves verbatim, F2 falló porque no.
FIX:
 - DEFECTO A: helper pura `_cosechar_fuente_decline` en search.py::generar_respuesta — excluye
   chunks-tesis de `_arts_fuente` (por `_es_tesis`/`tipo=='tesis'`) y los cita aparte como criterios.
 - DEFECTO B: reforzado `PROMPT_TESIS_CRITERIO` para exigir a Sonnet reproducir la CLAVE verbatim
   cuando se apoye en un criterio (dispara R1g clave_aware_local de forma fiable). Solo se añade
   cuando hay tesis en el pool → vial byte-idéntico. + instrumentación $0 aditiva en USO_GUARDRAIL
   (_diag_borrador_descartado, _diag_arts_en_respuesta, _diag_tokens_borrador).
CÓMO SE VERIFICÓ:
 - $0: tests/probe_decline_no_mezcla_tesis.py 9/9 VERDE (arma 1 ley + 1 tesis, fuerza fallback,
   asserta que la clave NO aparece tras "los Art."; incluye no-regresión vial).
 - PAGADO (batería real ~$0.1729, con OK): scripts/_spotcheck_tesis_10.py. Resultado vs baseline:
   C4 (decline $0 → paga $0.0221 fundado Art.47 LA), C5 (decline $0 → paga $0.0206 fundado
   Art.127 LA). F2 sigue en guardrail $0.0000 PERO ahora cita 2/2 claves como criterio (ya no
   mezcla en "los Art."). 0 alucinaciones. Evidencia verbatim en handoff #20 §7.
TRANSFERIBLE: SÍ a cualquier rama futura con jurisprudencia (laboral, corporativo…). El gate por
`_es_tesis` es genérico; no depende de metadata específica de COMEX/FISCAL.
LÍMITE CONOCIDO (distinto, no jurisprudencia-generación): F2 sigue bloqueado porque su pool trae
0 artículos de ley del CFF sobre embargo precautorio (40-A/145) — hueco de RETRIEVAL DE LEY, no de
generación. El guardrail bloquea CORRECTAMENTE (el borrador se apoyaba en artículos ausentes del
pool). TAREA futura acotada: diagnosticar $0 si esos artículos están indexados en FISCAL-SAT o si
el ranking los desplaza. Baja prioridad (degrada con honestidad + criterios citados).
ARCHIVOS: search.py::generar_respuesta (_cosechar_fuente_decline + PROMPT_TESIS_CRITERIO),
tests/probe_decline_no_mezcla_tesis.py (NUEVO), scripts/_spotcheck_tesis_10.py + _diag_tesis_10_out.json.

### FIX #25 — la traducción Haiku envenena el retrieval de tesis en queries ya-jurídicas (2026-08-08, HANDOFF_FIX_GLOBAL_2026-08-08_25)
RAMAS: FISCAL-SAT + COMEX (gated por presencia de índice -JURISPRUDENCIA; vial intacto).
SÍNTOMA: queries FISCAL/COMEX que piden TESIS respondían "no hay tesis" o citaban tesis
IRRELEVANTES, PESE a que las tesis correctas SÍ están indexadas y SÍ se recuperan con la query
cruda. El resto del sistema OK (LEY correcta, groundedness OK). Único subsistema roto: retrieval
de JURISPRUDENCIA.
CAUSA RAÍZ: `buscar_con_evaluacion` (rama escudo) traduce la query con Haiku
(`query_juridica_loop = _traducir_query_a_juridico_escudo`, L3632) y esa query TRADUCIDA se
pasaba a `_recuperar_tesis_juris` (L3763). La traducción coloquial→jurídico está pensada para
vial ("me pararon los tránsitos"); las queries FISCAL/COMEX YA vienen en lenguaje jurídico
experto, así que traducirlas solo mete ruido y DESPLAZA el match del índice -JURISPRUDENCIA hacia
otro tema. (Reindexar jerarquía LEY — handoff 24 — NO era esto: es ortogonal, no toca el índice
de tesis ni la query de búsqueda.)
FIX (1 edit, $0, gated escudo, VIAL-safe): search.py L3763 `query_juridica_loop` → `query`
(la query CRUDA del usuario). La LEY sigue usando la query traducida; solo las TESIS usan la cruda.
VIAL-safe porque `_recuperar_tesis_juris` hace gate por existencia de
07-index/<RAMA>-JURISPRUDENCIA/faiss_index.bin: vial no lo tiene → devuelve [] sea cual sea la
query (inerte, carril byte-idéntico).
CÓMO SE VERIFICÓ:
 - $0 alcance VIAL-safe: `_recuperar_tesis_juris('CUERNAVACA','x')=0 | ('FISCAL-SAT','embargo
   precautorio cuentas bancarias')=6` → arg de query irrelevante para vial.
 - $0 sanidad (scripts/_poc_diag_query_exacta.py): ambas FISCAL entregan al generador las tesis
   correctas (embargo→PR.A.C.CN. J/7 A + XI.1o.A.T. J/46; 69-B→2a./J. 133/2015 + III.7o.A.1 A).
 - PAGADO e2e (~$0.03, con OK): scripts/_verif_fix25_e2e.py corre buscar_con_evaluacion con key
   real (Haiku activo) y asserta la tesis esperada en el set final. VEREDICTO GLOBAL VERDE: ambas
   FISCAL traen la tesis correcta. Evidencia verbatim en handoff #25 §2/§4.
TRANSFERIBLE: SÍ a cualquier rama con índice -JURISPRUDENCIA (FISCAL, COMEX, futuras
LABORAL/CORPORATIVO). El gate por existencia de índice es genérico.
TAREA 2 (COMEX) — RESUELTA 2026-08-08, MISMO HANDOFF #25. El "ruido laboral" que el §5 del
handoff atribuía a la query resultó ser UNA tesis (PR.P.T.CS. J/22 L, materia='Laboral', RUBRO
"separación de juicios laborales") que rankeaba #1 en COMEX por tokens genéricos compartidos
("Tribunales Colegiados", "criterios contradictorios", "procedencia") y robaba un slot de
CUOTA_TESIS, dejando la tesis Anexo-24 (PR.A.C.CN. J/24 A) fuera del set final.
 - PALANCAS DEL §5 DESCARTADAS con evidencia $0 (scripts/_poc_diag_comex_tesis_rank.py): peso_bm25
   está SATURADO (target atascado en rank#4 desde peso 2.0→6.0, no sube); subir CUOTA_TESIS a 4
   (no basta 3) no sacrifica LEY (se mantiene en 8 chunks, medido con _poc_cuota_tesis_tradeoff.py)
   pero es una constante GLOBAL que mete tesis marginales en FISCAL.
 - FIX APLICADO (quirúrgico, $0, determinista, gated escudo, VIAL-safe): helper
   `_es_tesis_solo_laboral()` + filtro del universo de candidatos `iv` en `_recuperar_tesis_juris`
   (search.py ~L2500), ANTES de FAISS/BM25. Excluye tesis cuya materia, tras quitar tokens
   genéricos ('comun'/'general'), sea EXCLUSIVAMENTE laboral. Preserva materia mixta relevante
   (p.ej. 'Administrativa, Laboral' NO cae). Impacto: COMEX −19 tesis (3%), FISCAL −54 (1%).
 - VERIFICADO $0: COMEX Anexo-24 sube rank#4→#1 (query real usuario); FISCAL set final idéntico;
   vial byte-idéntico (`vial->0`). PAGADO e2e (scripts/_verif_fix25_e2e.py, 3 casos): VERDE GLOBAL,
   COMEX trae PR.A.C.CN. J/24 A + 2a./J. 76/2022 al generador (0 laboral). Evidencia handoff #25.
 - LECCIÓN: cuando una tesis off-topic gana un slot de cuota por vocabulario procesal genérico, el
   filtro por `materia` (poblada al 99% en los índices juris) es más limpio y barato que tocar
   pesos de ranking o cuotas. Transferible a cualquier rama escudo con jurisprudencia.
ARCHIVOS: search.py L3763 (query_juridica_loop→query), scripts/_verif_fix25_e2e.py (NUEVO),
scripts/_poc_diag_query_exacta.py + _verif_traduccion_vs_cruda.py (andamiaje $0/pagado).

### FIX GLOBAL CANDIDATO #27 — EL FILTRO `rerank_score>0` MUTILA EL POOL DE LEY EN ESCUDO (Haiku-only) — 2026-08-11
RAMAS: FISCAL-SAT + COMEX (escudo). ESTE es el bug que hizo fracasar el demo pese a semanas de fixes.
SÍNTOMA (log producción logs/consultas_legal.jsonl): las respuestas llegan MUTILADAS. De 20
consultas Streamlit, el generador recibió típicamente **2–3 chunks** (casi siempre las 2 TESIS
reservadas, 0 ley) → Sonnet declina honestamente ("los fragmentos no contienen…"). Distribución
real del log: 17/20 declinan; en FISCAL las que traen `docs=2(ley0/tes2)` son el patrón puro del bug.
CAUSA RAÍZ (verificada, cadena completa):
 1. El path $0 (`api_key=""`, TODOS los probes del playbook) hace que `reranker_haiku` retorne
    en su rama temprana `if not api_key:` (search.py L2561-2570) SIN asignar `rerank_score`.
 2. El filtro "CAMBIO 2" (search.py L3984-3989) elimina chunks con `rerank_score==0.0`, pero
    PRESERVA los que tienen el campo AUSENTE (`rerank_score,"")==""`). En $0 ningún chunk-ley
    tiene el campo → TODOS sobreviven → el generador recibe 10 chunks (8 ley + 2 tesis).
 3. En PRODUCCIÓN (Streamlit, Haiku real) `reranker_haiku` SÍ asigna `rerank_score` a CADA
    chunk (L2650-2652: `sc = scores_haiku.get(i, 0.0)`). En queries jurídicas expertas Haiku
    puntúa a la LEY con 0/10 con frecuencia (la ve "fuera de contexto"/densa) → esos chunks-ley
    caen al filtro L3988 y se ELIMINAN. Sobreviven solo las TESIS RESERVADAS (reinsertadas SIN
    rerank_score, campo ausente, L3971-3975) → el pool colapsa a las 2 tesis → decline.
 4. El filtro NO está gated: corre para escudo Y vial. En escudo CONTRADICE FRONTALMENTE el fix
    de determinismo 2026-08-03 (sección 1): ahí se decidió que "la MEMBRESÍA la fija el RRF, Haiku
    SOLO reordena, ya no decide quién ENTRA". Este filtro deja a Haiku decidir quién SALE →
    reintroduce por la puerta de atrás justo lo que ese fix cerró.
POR QUÉ NINGÚN PROBE LO VIO (la razón de "semanas de fixes que no funcionan"): TODA la batería $0
del repo (harness_slang, _spotcheck_*, _diag_retrieval_estres, _poc_*) corre con `api_key=""` →
BYPASSEA el reranker Haiku → el pool nunca se mutila en probe. La brecha local-vs-Streamlit que el
dev intuyó es EXACTAMENTE esto: el "paso extra de Haiku" que solo ocurre en Streamlit es la
asignación de `rerank_score`, y ese paso es el que dispara el filtro asesino.
EVIDENCIA $0 (scripts/_diag_colapso_tesis.py + _diag_rerank_score_ausente.py, key=""):
 - 4/4 queries del log entregan 10 chunks (8 ley + 2 tesis) por el camino $0.
 - Todos los chunks-ley traen `rerank_score` AUSENTE en $0 → confirma que el filtro no muerde sin Haiku.
 - Contraste directo con el log de producción (mismas queries): 2-3 chunks, 0-1 ley.
FIX PROPUESTO (NO aplicado aún — pedir OK, toca search.py compartido):
 (A) Gatear el filtro L3984 a `not _es_escudo` — en escudo la membresía ya la fijó el RRF
     determinista (top-8), Haiku solo debe REORDENAR, jamás eliminar. Alinea con el fix 2026-08-03.
     Vial conserva el filtro (ahí sí es un carril con evaluador y semántica de sanción distinta).
 O (B, más conservador) en escudo, preservar todo chunk-ley (tipo!=tesis) sin importar rerank_score.
VALIDACIÓN OBLIGATORIA antes de commitear:
 - $0: re-correr _diag_colapso_tesis.py DEBE seguir dando 8 ley + 2 tesis (no-regresión del path $0).
 - $0 CRÍTICO (lo que faltaba): un probe que ejercite el filtro CON rerank_score simulados (inyectar
   scores 0.0 a mano sin llamar Haiku) para reproducir producción a $0. Sin esto seguimos ciegos.
 - PAGADO (pedir OK): re-correr las queries exactas del log con key real; el generador debe recibir
   ~10 chunks (no 2) y Sonnet debe RESPONDER sustantivo citando ley, no declinar.
 - Vial: gate $0 (grep _es_escudo) + harness vial 12/12 si se confirma que toca el carril vial.
LECCIÓN TRANSFERIBLE (dura): un probe $0 con `api_key=""` NO valida el pipeline de producción si el
bug vive en un paso Haiku. Todo fix de retrieval en escudo debe tener AL MENOS un probe que simule
los `rerank_score` reales, o el veredicto "verde" es falso. Este es el agujero metodológico que
dejó pasar el bug semanas.
ARCHIVOS: search.py L3984-3989 (filtro), L2650-2652 (asignación score), L2561-2570 (rama $0).
Diagnóstico: scripts/_diag_colapso_tesis.py, scripts/_diag_rerank_score_ausente.py (NUEVOS, $0).


### FIX #28 (2026-08-11) — TAREA 0 CERRADA (probe prod-simulada) + EL CONFOUND DE METADATA `articulo`
Track FISCAL-SAT. Ejecuta el plan $0 del HANDOFF_FISCAL_2026-08-11_3. Dos resultados duros:

1) TAREA 0 (el probe $0 que faltaba, exigido por FIX #27): CONSTRUIDO y VERDE.
   scripts/_probe_prod_simulada.py monkeypatchea search.reranker_haiku por una versión
   determinista que asigna rerank_score SIMULADOS (0.0 a la ley densa, 8.0 a las tesis) SIN
   llamar a la API, y corre buscar_con_evaluacion() escudo real. Verifica:
     (i) con FIX #27 [gate _es_escudo] el pool final = 8 ley + 2 tesis (sobrevive);
     (ii) contrafactual filtro viejo sin gate -> 0 chunks (reproduce el colapso del demo).
   VERDE en V1/V3/N7. => #27 evita el colapso del pool en escudo, PROBADO a $0. El agujero
   metodológico que dejó pasar el bug queda CERRADO.
   COMANDO: ANTHROPIC_API_KEY="" ./venv/bin/python scripts/_probe_prod_simulada.py

2) CONFOUND DE METADATA `articulo` (hallazgo transferible, DURO): el campo `articulo` de los
   chunks está MAL en muchos casos. Ej: el texto "Artículo 5o.-A. Los actos jurídicos que
   carezcan de una razón de negocios..." está guardado con articulo=46. Un diag que juzgue
   "objetivo encontrado" por el campo `articulo` da FALSOS "AUSENTE/corpus-ciego".
   - Diag por metadata (_diag_ranking_fiscal.py) daba 6/11 AUSENTE.
   - Diag por FIRMA DE TEXTO (_diag_recall_por_texto_fiscal.py, regex sobre texto del chunk)
     da 11/11 material-objetivo DENTRO del top-8 RRF con QUERY CRUDA. Recall suficiente.
   - RESICO (V2), que el handoff _2 creyó "FAISS-ciego/ausente del top-200", aparece en top-8
     por texto (22 hits). Esa "ceguera" se midió por metadata: mismo confound. NO re-enriquecer
     RESICO por ahora.
   LECCIÓN: TODO diag de recall por rama debe clasificar por firma de TEXTO del artículo-
   objetivo, NUNCA por el campo metadata `articulo`. Si no, se declara corpus-ciego falso y se
   dispara re-enriquecimiento innecesario.

RE-ENCUADRE: el cuello de botella de los declines NO es el recall (RRF ya mete el material al
top-8 en 11/11 con query cruda). Es AGUAS ABAJO: filtro #27 (ya resuelto/gateado) y/o la
traducción Haiku de producción (invisible al $0). Clases corpus-ciego y cobertura NO
confirmadas en este set (salvo N8 tocando LFT, parcial y no urgente).

PENDIENTE (decisión usuario, nada aplicado): (A) Palanca 2 = traducción-off para ley escudo
($0 aplicar, reversible, punto search.py L3657) — su efecto es invisible al $0, solo se ve
contra producción, por eso no se aplicó a ciegas; (B) batería pagada Sonnet e2e sobre las 11
(pedir OK). Recomendación: correr B como BASELINE con el código actual (#27 ON, traducción ON)
ANTES de tocar nada; si responde 11/11, Palanca 2 es innecesaria.

ARCHIVOS NUEVOS ($0): scripts/_probe_prod_simulada.py, scripts/_diag_recall_por_texto_fiscal.py,
scripts/_diag_metadata_articulo_fiscal.py. MODIFICADO: scripts/_diag_ranking_fiscal.py (11 queries).
CÓDIGO DE PRODUCCIÓN E ÍNDICES: SIN CAMBIOS. Handoff: HANDOFF_FISCAL_2026-08-11_4.md.


---

## BUG CRÍTICO RESUELTO 2026-08-12 — "score hardcoded de inyección aplasta la ley orgánica" (PALANCA 3)

RAMA: FISCAL-SAT (transferible a TODO carril escudo: CONSUMIDOR, LABORAL, COMEX).
SEVERIDAD: máxima. Causaba 0/11 respuestas fundadas e2e pese a recall crudo PERFECTO.
Handoff: HANDOFF_FISCAL_2026-08-12_5.md (§4 hipótesis H-B) — CONFIRMADA a $0.

SÍNTOMA: en producción escudo, Sonnet declinaba 0/11 diciendo "los fragmentos NO
contienen el artículo X", aunque los diags de recall $0 mostraban el artículo-objetivo
en el TOP del pool RRF crudo (verde en handoff _4). Antilavado y reglamentos genéricos
"contaminaban" el top-6 de casi todas las queries.

CAUSA RAÍZ (probada con scripts/_diag_etapas_fiscal.py, $0): las funciones de expansión
estampan scores ABSOLUTOS fuera de la escala RRF:
  - _inyectar_cruzados_obligatorios (L~3404): score = 0.9 HARDCODED
  - _expandir_con_relacionados (L~3320): 0.85 * top_score
  - _inyectar_vecinos (L~3178): 0.9 * item_score
Pero el RRF orgánico (FAISS+BM25) vive en escala ~0.033 máx = 1/(60+rank) (_rrf_fusion_multi,
k=60). En el carril ESCUDO la membresía del top-8 la fija sorted(-score) determinista
(reranker_haiku _set_determinista=True, L~2678). Efecto: cada chunk inyectado @0.9 supera
27x a la ley recuperada orgánicamente (~0.03) y SATURA los 8 slots. El articulado-objetivo,
que venía #1 del RRF crudo, cae fuera del top-8 -> nunca llega a Sonnet.
EVIDENCIA: diag por etapas, 10/11 objetivos en #1 del pool crudo (E0), 0/11 en el top-8
final (E6); los 8 slots = 100% chunks 'CRUZADO@0.9'. Esto reconcilia el _4 (verde en pool
crudo) con el _5 (0/11 e2e) SIN que ninguno mienta: miden capas distintas del pipeline.

FIX (PALANCA 3, search.py, gateado _es_escudo + flag PALANCA3_ESCUDO=True, reversible,
$0, NO toca vial/CDMX ni el pool orgánico): tras las expansiones y antes del recorte
pre-reranker, re-escalar el score de TODOS los items inyectados (marcas _cruzado_desde /
_expandido_desde / _hermano_art / _vecino_de) al rango (0, min_score_orgánico), preservando
su orden relativo. Así la membresía determinista prioriza la ley recuperada de verdad; los
cruzados entran solo como relleno si sobran slots. Su texto ya se re-inyecta aparte en
_agregar_contexto_relacionados_v2, así que no se pierde contexto. El reranker Haiku sigue
reordenando dentro del set.

VALIDACIÓN $0 (scripts/_valida_palanca3_fiscal.py, pipeline REAL buscar_con_evaluacion,
api_key vacía = membresía determinista idéntica a producción):
  BASELINE PALANCA3=OFF: objetivo presente 10/11 pero enterrado en slot #9-#10 (bajo los
    8 cruzados) -> Sonnet lo ignora = decline. (En 4 casos ni siquiera aparecía útilmente.)
  FIX PALANCA3=ON: objetivo presente 11/11, en slot #1 en 10/11 (y #2 en la otra).
El delta 10@fondo -> 11@tope es la condición necesaria que fallaba.
CONFIRMADO E2E 2026-08-12 (HANDOFF_FISCAL_2026-08-12_7): batería pagada Sonnet real
($0.2553, 11 queries). Lectura MANUAL contra tabla objetivo (el clasificador automático
da FALSO POSITIVO 0/11 — su regex no reconoce "Art.X"/línea FUENTE): **10/11 respuestas
FUNDADAS con cita de ley correcta**, vs 0/11 baseline honesto del _5. Único decline: N6
(asistencia técnica extranjero), que ya NO es ranking sino COBERTURA de corpus (faltan
ISR 167-168 en el índice). BUG 0/11 FISCAL CERRADO.

TRANSFERIBLE: SÍ, a todo carril escudo. El bug es estructural del pipeline escudo
(inyección @score-absoluto + membresía determinista por score), no específico de FISCAL.
Al montar una rama nueva, PALANCA3_ESCUDO ya la cubre por el gate _es_escudo.

LECCIÓN PARA EL PLAYBOOK: cuando un carril decide membresía por sorted(-score), NINGÚN
paso posterior puede estampar scores en una escala distinta a la del RRF. Un "score=0.9"
que parecía inofensivo (pensado como "prioridad alta") era en realidad 27x la escala real
y secuestró el ranking. Regla: los boosts de inyección deben ser RELATIVOS al score del
pool vigente (multiplicador sobre el score orgánico), nunca constantes absolutas.

ARCHIVOS: MODIFICADO search.py (constante PALANCA3_ESCUDO L~1537; bloque re-escala en
buscar_con_evaluacion tras _ensamblar_contexto_articulo). NUEVOS $0:
scripts/_diag_etapas_fiscal.py (traza rank por etapa), scripts/_valida_palanca3_fiscal.py
(valida fix vs baseline). ÍNDICES/FAISS: INTOCADOS. Carril vial/CDMX: INTOCADO.


---

## FIX #29 (2026-08-12) — AUDITORÍA e2e DE 13 LOGS DE PRODUCCIÓN (post-PALANCA 3): 3 PATRONES CAUSA-RAÍZ
Track FISCAL-SAT + COMEX. Handoff: HANDOFF_FISCAL_2026-08-12_8.md.

CONTEXTO: tras cerrar PALANCA 3 (_7), se corrieron 13 consultas reales en Streamlit :8501
(8 FISCAL-SAT + 5 COMEX). Auditoría $0: leer logs/consultas_legal.jsonl y CRUZAR cada cita de
la respuesta contra el TEXTO REAL de los chunks recuperados (07-index/<RAMA>/metadata.json vía
chunks_ids), NUNCA contra el campo `articulo` (confound FIX #28).

VEREDICTO 2 EJES:
  SEGURIDAD (anti-alucinación) = VERDE. 0 alucinaciones puras, 0 bloqueos de guardrail, 0 firma
    vial en COMEX. Toda tesis citada estaba en el pool; todo número citado estaba en el contexto.
  RECALL/PRECISIÓN DE CITA = AMARILLO-VERDE. 10/13 fundadas. PALANCA 3 confirmada en producción
    REAL (no solo batería): el articulado-ley llega a Sonnet y lo cita.
  3 defectos, NINGUNO de seguridad → 3 patrones causa-raíz transferibles a TODO carril escudo:

### PATRÓN 1 — FALSO-GROUNDING POR REFERENCIA CRUZADA (PRIORIDAD ALTA, mayor riesgo legal)
Caso: deducción marketing/art.27 LISR. Respuesta sustantiva correcta + tesis 1a./J.75/2025 bien
citada, PERO "FUENTE: Art. 80 Ley ISR". El chunk 11f8bd74 es doc=Reglamento_LISR art=137 y su
texto dice "Para efectos del artículo 80... de la Ley" → el "80" es una CITA CRUZADA dentro de
otra norma, no el articulado que responde. El Art. 27 LISR (lo pedido) NO se recuperó. El Art. 80
LISR real es de personas morales con fines no lucrativos (irrelevante).
CAUSA (diagnóstico ORIGINAL del _8, PARCIALMENTE INCORRECTO — corregido abajo): se creyó que
validar_groundedness aceptaba el "80" como número-suelto presente en el contexto vía cita-cruzada.
RIESGO: el peor legalmente — da al abogado un fundamento REAL pero EQUIVOCADO. Es MAL-ATRIBUCIÓN
de fuente, no alucinación pura de número.

>>> CORRECCIÓN 2026-08-12 (HANDOFF _9) — probe de replay $0 EJECUTADO (tests/probe_p1_replay_consulta5.py):
El "80" NO está en el contexto de NINGUNA forma. La intersección respuesta∩contexto es VACÍA
(arts_en_contexto = ['26','28','32','48','137','145','153','209']; ids citados por la respuesta = ['80']).
El "80" sólo existe como cita-cruzada dentro del texto del chunk 11f8bd74 (doc=Reglamento_LISR
art=137: "Para efectos del artículo 80, párrafos penúltimo y último de la Ley…"), pero ESO NO es
lo que lo dejó pasar — el bloque _PAT_ART_TEXTO sólo cosecha corchetes '[Art. N]', no prosa, así
que el "80" NUNCA entró a arts_en_contexto. La respuesta pasó (bloqueado=False) por la RAMA
CLAVE-AWARE R1g (search.py L5521-5532, metodo='clave_aware_local'): cita VERBATIM la tesis
'1a./J. 75/2025 (11a.)' que SÍ está en el pool (FISCAL-SAT-JURISPRUDENCIA) → grounded_local=True.

RAÍZ REAL: el guardrail es GROUNDED A NIVEL-RESPUESTA BINARIO. Basta UN ancla válida (aquí la
clave de tesis) para aprobar TODA la respuesta, incluida una FUENTE numérica HUÉRFANA
("FUENTE: Art. 80 Ley ISR") que ningún mecanismo verificó. El fix propuesto en el _8 (atar el ID
al par documento-artículo) NO habría atacado nada: el "80" no es label de ningún chunk del pool,
así que "atarlo a su documento" lo deja igual de huérfano. Mal diagnóstico → mal fix.

FIX CORRECTO (rediseñado, $0, gated escudo — PENDIENTE DE OK, toca guardrail de producción):
cuando grounded_local se logró SÓLO por clave-aware (o sólo por overlap), y la respuesta ADEMÁS
afirma una FUENTE NUMÉRICA de ley (patrón "FUENTE: Art. N …Ley…" / "Art. N Ley del …") cuyo N NO
está en arts_en_contexto (ni por formas_comparables), esa cita numérica es HUÉRFANA → o (a) se
BLOQUEA/escala, o (b) se PODA la FUENTE numérica no respaldada dejando el criterio jurisprudencial
(más seguro: el abogado se queda con la tesis real, no con un artículo equivocado). Permit-only NO
aplica aquí porque es lo contrario: hay que DETECTAR una cita que hoy pasa. Requiere batería pagada
de no-regresión escudo antes de mergear (verificar que no re-bloquea las 7/8 fiscales fundadas).
EVIDENCIA VERBATIM: tests/probe_p1_replay_consulta5.py (salida en HANDOFF_FISCAL_2026-08-12_9.md).

>>> RESUELTO 2026-08-12 (HANDOFF _11) — FIX APLICADO opción (b) PODA, $0 código, batería pagada OK.
IMPLEMENTACIÓN (search.py): helper pura `_podar_fuente_huerfana(respuesta, arts_contexto_exp,
claves_validas)` (~L5192) + wire en la rama R1g de validar_groundedness (return clave_aware_local,
~L5568): cuando el grounding se logró SÓLO por clave-aware, se escanean las líneas 'FUENTE' que
citan 'Art. N'; si TODOS los N de la línea son huérfanos (∉ expandir_conjunto(arts_en_contexto)),
la línea se PODA: si trae una clave de tesis válida se reescribe a 'FUENTE (criterio
jurisprudencial): <clave>', si no se elimina. El dict del guard devuelve `respuesta_saneada` +
`fuente_podada`; generar_respuesta entrega la saneada (search.py ~L4864). Permit-only sobre el
TEXTO (jamás agrega cita nueva, sólo quita una falsa). GATE: sólo entra si hubo clave-aware, que
exige tesis en el pool → ramas -JURISPRUDENCIA; el carril vial (sin tesis) pasa por el código viejo.
EVIDENCIA VERBATIM (re-ejecutable $0): tests/probe_p1_fix_poda_fuente.py → 6/6 checks OK
(grounded=True, fuente_podada=True, '80' fuera de la línea FUENTE, tesis 1a./J.75/2025 sobrevive,
guarda-no-regresión: FUENTE con art en-contexto NO se poda + respuesta sin FUENTE intacta).
No-regresión $0: probe_noregresion_r1d.py 13/13 PASS (fabricadas 999/168/777 SIGUEN bloqueadas);
_probe_diag_regresion.py vial Q8/Q11/Q5/Q4/Art.95 idénticos; router/legal_ids.py AUTOTEST OK.
Batería pagada e2e (scripts/_bateria_palanca2_fiscal.py, 12 q, $0.2813): 0 declines/0 re-bloqueos,
mismo perfil que el baseline pre-fix; P1 live grounded por tesis SIN estampar FUENTE huérfana
(salida verbatim en tests/reporte_palanca2_fiscal.txt [P1]). NOTA: el probe $0 es la prueba dura
de que la poda DISPARA (replay del texto logueado que SÍ traía 'Art.80'); Sonnet en vivo es
no-determinista y esta corrida simplemente no emitió la línea mala.
TRANSFERIBLE: sí — cualquier rama con índice -JURISPRUDENCIA (COMEX ya; LABORAL/CONSUMIDOR futuras)
hereda la poda automáticamente por el mismo gate clave-aware. Sin gate por rama.

### PATRÓN 2 — RECALL POR SLANG / ACRÓNIMO (PRIORIDAD MEDIA)
Caso duro A/B en el MISMO log: "que debo hacer para ser RESICO" → DECLINA (arts genéricos
14/31/43 irrelevantes); "...régimen simplificado de confianza" → responde perfecto (113-E/113-G
ISR + reglas RMF). Misma pregunta, distinto léxico.
CAUSA: idéntica a la ceguera-de-metadata/recall-por-slang del skill paso-cero-platform. El
acrónimo no sube el 113-E al top; el nombre completo sí. El chunk existe y es recuperable.
FIX ($0, gated escudo): diccionario acrónimos→forma-canónica (resico→régimen simplificado de
confianza; EFOS/EDOS→69-B; DIOT; etc.) aplicado en el carril escudo ANTES de FAISS/BM25. NO tocar
la traducción vial. Medir con tests/harness_slang_recall.py (extender banco_slang.json con la
variante-acrónimo, gold anclado a huella de TEXTO).

### PATRÓN 3 — SOBRE-DECLIVE: Sonnet no ve texto que SÍ tiene (PRIORIDAD MEDIA)
Caso: regalías/valor en aduana. Afirma "el Art. 65 —cuyo texto no está en los fragmentos
disponibles—". FALSO: el chunk 771f9b92 tiene label articulo=63-A pero su cuerpo empieza
"ARTICULO 65. El valor de transacción... comprenderá... el importe de los siguientes cargos" =
exactamente los gastos incrementables pedidos. Sonnet sobre-declinó teniendo el texto.
CAUSA: (a) label `articulo` impreciso (dice 63-A, cuerpo es 65 — confound FIX #28 visto desde
generación); (b) Sonnet se fía del encabezado del fragmento y no reconoce el articulado embebido.
Es lo CONTRARIO de alucinar: pierde respuestas que tiene.
FIX: prompt de generar_respuesta — instruir que el articulado aplicable puede estar en el CUERPO
aunque el encabezado indique otro número. Estructural opcional ($0, sin reindex FAISS): re-derivar
el label `articulo` del primer "ARTÍCULO N" del cuerpo (parche de metadata).

RAÍZ COMÚN: P1 y P3 comparten el confound de metadata `articulo` (FIX #28) — el label es
RALO/INESTABLE, hay que anclar a TEXTO y al par (documento, artículo). P2 es el recall-por-slang.
Los 3 fixes son gated escudo → ayudan a TODAS las ramas (COMEX/FISCAL/CONSUMIDOR/LABORAL), no
solo FISCAL, y NO tocan vial. Ninguno aplicado aún (auditoría + diseño).

LECCIÓN PARA EL PLAYBOOK: "0 alucinaciones" NO implica "0 citas mal-atribuidas". El guardrail
numérico-céntrico previene inventar números, pero NO previene citar un número real de la ley
equivocada (P1) ni que Sonnet ignore texto presente (P3). Auditar SIEMPRE cruzando cita↔texto-del-
chunk↔documento, los tres ejes, no solo "¿el número está en el contexto?".


---

## RAMA LABORAL — ESTADO Y ROADMAP "que ese FAISS funcione" (abierto 2026-08-12, FIX #29 / HANDOFF _8)

ESTADO ACTUAL (verificado leyendo 07-index/LABORAL/metadata.json):
  FAISS LABORAL = 4604 vec, articulo poblado 4604/4604, 3 docs: LFT (3081) · LSS (1102) ·
    LIFNVT/INFONAVIT (421).
  raw_pdfs disponibles NO indexados: LFTSE.pdf, LISSSTE.pdf, NOM-035-STPS-2018.pdf.
  NO existe 07-index/LABORAL-JURISPRUDENCIA/ → tesis laborales = 0 (gate por existencia del
    índice → _recuperar_tesis_juris devuelve [] para LABORAL, inerte).
  LABORAL YA está en CORPUS_ESCUDO_LEGAL y ES escudo → PALANCA 2/3 y los 3 fixes de FIX #29 lo
    cubren AUTOMÁTICAMENTE por el gate _es_escudo. NO hay que re-cablear el pipeline.

SECUENCIA $0-FIRST (pedir OK antes de cualquier paso que gaste):
  1. [$0] Diag de recall laboral por TEXTO (harness_slang_recall.py sobre las 3 queries LABORAL
     ya en banco_slang.json) → baseline. Ver si LFT/LSS/INFONAVIT ya responden.
  2. [$0] Confirmar qué preguntas laborales típicas caen fuera por falta de LFTSE/LISSSTE/NOM-035.
  3. [GASTA poco, OK] APPEND incremental de los 3 PDFs faltantes a la rama viva (faiss
     IndexFlatIP.add + append metadata + backup). NUNCA rebuild fase5/fase7 (borra los 3 docs vivos).
  4. [$0] Re-correr harness recall → medir delta.
  5. [GASTA, OK] Batería pagada e2e ~8 queries laborales (patrón _bateria_palanca2_fiscal), lectura
     MANUAL contra tabla objetivo, reportar en 2 ejes (seguridad/recall).
  6. Fase 2 opcional: índice LABORAL-JURISPRUDENCIA (replicar patrón COMEX/FISCAL -JURISPRUDENCIA
     + agregar la rama a RAMAS_JURIS_FAISS en app_legal.py).

PITFALL LABORAL: añadir docs = APPEND incremental a la rama viva. El pipeline fase5/fase7 de COMEX
BORRA y reconstruye la rama entera (riesgo de perder los 3 docs indexados). Backup antes de tocar.

>>> APPEND EJECUTADO 2026-08-12 (HANDOFF _12): 3 docs añadidos a la rama viva. LABORAL pasó de
    4604 vec/3 docs → 6008 vec/6 docs. Script: scripts/_append_laboral.py (dry-run por defecto,
    --commit aplica). Chunkers reutilizados del pipeline (fidelidad byte con LFT):
      · LFTSE (426 chunks) + LISSSTE (774) → chunking_legal_semantico_v2 camino ley_mx (== LFT).
      · NOM_035_STPS_2018 (204) → _chunk_comex_core camino 'rgce' numeral-aware (articulo=
        NOM035STPS2018-N.N; NUNCA _preprocess_noms viales). 1404 chunks nuevos, 0 con articulo
        vacío (sin riesgo de veto groundedness). Backup en 07-index/LABORAL/*.bak_laboral_20260812_140541.
      · Integridad verificada: faiss.ntotal == len(metadata) == 6008. Headers PDF verificados:
        LFTSE/LISSSTE = Última Reforma DOF 15-01-2026 (Cámara Diputados, vigentes); NOM-035 DOF 23-10-2018.
      · Recuperabilidad nuevos docs (tests/probe_laboral_append_recuperable.py, $0): 6/6 en top-12
        (casi todos #1). Los 3 docs nuevos SÍ funcionan.

>>> ⚠️ REGRESIÓN DE RECALL POR DILUCIÓN (P-LAB-1, ABIERTO, diagnosticado 2026-08-12 HANDOFF _12):
    El harness_slang_recall.py bajó LABORAL de 1/3 → 0/3 tras el APPEND (baseline en
    tests/_recall_baseline_pre_laboral.json). CAUSA RAÍZ = NO es pérdida de datos ni bug del APPEND:
      · tests/_diag_laboral_perdida.py ($0): los 3 chunks gold LFT SIGUEN en metadata (art 15, 87,
        48/50). Vectores LFT intactos (APPEND solo hace faiss.add, no re-encodea lo viejo).
      · tests/_diag_laboral_coseno.py ($0): rank por COSENO CRUDO puro (sin BM25/RRF/pipeline) del
        chunk gold LFT entre los 6008: "outsourcing"→#377 (score 0.404), "aguinaldo"→#3061 (0.151!),
        "despido"→#16 (0.673). => El PROBLEMA ES EMBEDDING/RECALL VECTORIAL, no el pipeline: el
        MiniLM no acerca el slang ciudadano ("cuanto me toca de aguinaldo") al texto legal formal
        del artículo. Con 3 docs el ruido era menor y colaba por BM25/ventana; con 6 docs (+1404
        chunks, muchos de LISSSTE/LFTSE con vocabulario solapado: "aguinaldo", "indemnización",
        "trabajador") los gold LFT quedan sepultados. Es el MISMO patrón P2 (recall-por-slang) ya
        documentado en FISCAL (RESICO): el fix diseñado es DICCIONARIO acrónimos/slang→forma-canónica
        aplicado en carril escudo ANTES de FAISS/BM25 (ver HANDOFF _10 §4.B). Aplica IGUAL a LABORAL.
      · IMPLICACIÓN: el APPEND es CORRECTO y se queda. La regresión del harness es un ARTEFACTO de
        medición cruda ($0, sin reranker Haiku): en producción el reranker Haiku sobre pool=25 puede
        rescatar el gold si entra al pool — PERO con coseno #377/#3061 NO entra al pool de 25, así que
        el reranker tampoco lo salva. => El fix P2-slang es NECESARIO para que LFT slang funcione bien
        con el corpus ampliado. NO revertir el APPEND.

CORPUS OBJETIVO LABORAL (lista completa "qué debe tener" × estado real): ver HANDOFF_FISCAL_2026-08-12_10.md §3.
Resumen por jerarquía: A. Constitución (Art 1, 123 A/B) + Tratados (8 Convenios OIT fundamentales,
T-MEC Cap.23=LABORAL no COMEX, PIDESC) = rango constitucional post-2011. B. Leyes federales: LFT[✓],
LSS/IMSS[✓], INFONAVIT[✓] YA indexados; LFTSE, LISSSTE [RAW falta indexar]; L.Datos Personales,
L.Antidiscriminación [falta]. C. Fiscal/admin: CFF+LISR ya en FISCAL-SAT (X-RAMA, NO duplicar);
NOM-035 [RAW]; resto NOMs STPS + Regl.Interior STPS [falta]. D. Jurisprudencia SCJN/TCC laboral
[falta, fase2, índice -JURISPRUDENCIA separado, tipo=tesis]. E. CCT/Contratos-Ley/Regl.Interiores
= doc-por-caso, NO al FAISS base (envenena recall). F. Doctrina [fase3 opcional], costumbre=vía
jurisprudencia. Pitfalls transversales (librería MiniLM/IndexFlatIP, append-no-rebuild, versión-por-
header-DOF, structured→JSON, tratados=constitucional, cross-rama CFF/LISR) en _10 §4.

## R1h/R1i (2026-08-31, HANDOFF_LABORAL _18/_19) — veto-falso del guardrail sobre IDs de colección (cerró LABORAL 10/10)

- BUG: LABORAL DL9 declinaba con retrieval verde (cobertura 1.00, NOM-035 SÍ se recuperaba).
  El borrador de Sonnet citaba bien — `FUENTE: Art. NOM035STPS2018-7.1, 5.3, 5.8, 7.6, 7.8, 7.9
  — NOM-035-STPS-2018` (todo en contexto) — pero validar_groundedness vetaba: el extractor solo
  cosechó {'NOM035','NOM030','035','030'} → intersección vacía con el contexto → veto-falso.
  Dos capas independientes: (1) el extractor no cosechaba IDs con prefijo de colección tras
  palabra-guía ni los hermanos de lista de cita; (2) el pipeline pasa la respuesta por
  `_normalizar_montos()` ANTES de extraer, y `_PAT_RANGO_DASH` reescribía
  'NOM035STPS2018-5.3' → 'NOM035STPS2018 a 5.3' (el `\d+-\d+` matcheaba '2018-5' DENTRO del
  token), de modo que el extractor jamás veía el ID (por eso las probes offline del extractor
  daban verde pero el pipeline vetaba: TRAMPA offline-vs-pipeline).
- CAUSA RAÍZ: clase R1x (formato de ID); variantes extractor + normalizador-de-texto.
- FIX (GLOBAL, permit-only, familia R1/R1b..R1h):
  · CAPA 1 `router/legal_ids.py` (backup `.bak_r1i_20260831`): (a) `_RE_CITA_ID` acepta ID con
    prefijo de colección tras palabra-guía (`_TOK_PREFIJADO` = `[A-Z]{2,}[A-Z0-9]*-(?:\d+(?:\.\d+)*|s\d+)`);
    (b) LISTA DE CITA tras coma cosecha hermanos ('..., 5.3, 5.8') pero SOLO formas distintivas
    (prefijo/punteado/sufijo/bis/ordinal), NUNCA entero pelado (año/monto de prosa, anti-leak);
    (a+) `_RE_ID_COLECCION`: tokens con prefijo de colección son inequívocos → se cosechan
    GLOBALMENTE sin palabra-guía. Autotest ampliado con fixture del borrador REAL de DL9.
  · CAPA 2 `search.py` `_PAT_RANGO_DASH` (~L1725): lookbehind negativo `(?<![A-Za-z0-9])`.
    OJO: con solo `(?<![A-Za-z])` el regex arrancaba en '018' (precedido del dígito '2') y SEGUÍA
    destruyendo; el lookbehind DEBE incluir dígitos. Los rangos de monto reales ('100-150 veces')
    siempre vienen precedidos de espacio/puntuación → siguen colapsándose igual.
  · Carácter: solo convierte veto-falso → permitir; jamás inventa número ajeno; los 3 guards
    anti-alucinación (excepción inventada, ley externa, alcohol) corren ARRIBA y no se tocan.
- CÓMO SE VERIFICÓ ($0 + pagado con OK):
  · $0: autotest legal_ids OK; probe_parser_ids_global 18/18 (no-regresión vial '62' intacta);
    probe_noregresion_r1d 13/13; tests/probe_montos_r1i.py OK (rangos reales colapsan, IDs intactos);
    re-auditoría prefijos DL9: 0 huérfanos.
  · E2E DL9 post-fix ($0.0157): guardrail_interceptado=FALSE, respuesta fundada en NOM-035.
  · F5 LABORAL completa ($0.1593): **10/10 BIEN, INDICE 100.00%** (baseline 9/10; sin regresiones).
  · EVIDENCIA VERBATIM: embebida en HANDOFF_LABORAL_2026-08-31_19.md §5.1-5.6 (comando + salida
    literal de cada probe, regla AGENTS.md #6).
- CARRIL VIAL: legal_ids.py + search.py son código COMPARTIDO; las probes $0 salieron verdes
  (18/18 parser incluye el caso vial '62', 13/13 R1d) → por AGENTS.md #1 se commiteó SIN correr
  el harness vial de 12 casos (~$0.48) (commit 2625492). Si el harness vial se corre después, no
  se espera regresión: el cambio solo RELAJA un veto (permit-only).
- TRANSFERIBLE: SÍ — R1h ya cubrió 27 familias de IDs en LABORAL/COMEX/B2B/JURIS de un golpe;
  R1i es universal (extractor + montos). LECCIONES: (1) cualquier normalizador de texto que corra
  ANTES del extractor puede destruir tokens — SIEMPRE probar el texto YA NORMALIZADO como lo ve
  validar_groundedness; (2) el lookbehind debe excluir letras Y dígitos (el regex puede arrancar a
  mitad de número); (3) en listas de cita no cosechar entero pelado tras coma; (4) search.py
  acumula hunks sin commitear de VARIOS tracks: verificar `git diff` y commitear SOLO el hunk
  propio (`git apply --cached` de patch parcial).

## BOOST DOCS-NOMBRADOS CORPORATIVO + GATE LABORAL-JURIS + RETRY SCJN (2026-09-01, HANDOFF _21)

- BUG 1 — MISS COR1 (12 casos reales 2026-09-01): "acciones voto restringido / inversión
  extranjera" en CORPORATIVO recuperaba Ley_del_Mercado_de_Valores + Ley_de_Concursos_Mercantiles
  en el top, NO la LGSM/LIE. Causa raíz: la rama CORPORATIVO NO tenía bloque en
  router/documentos_nombrados.py (solo FISCAL-SAT y COMEX tenían mapa) → sin boost determinista,
  los docs saturadores de 2,555/782 chunks aplastan a LGSM (493) / LIE (451) en el top-K.
- FIX 1 ($0): bloque _DOCS_POR_RAMA["CORPORATIVO"] con 12 reglas regex→matchers, nombres
  `documento` VERBATIM de 07-index/CORPORATIVO/metadata.json (verificados en el mismo commit).
  El gate del boost es genérico ("la rama tiene mapa") — no toca vial/CDMX (pipeline byte-identico).
  Evidencia: tests/probe_casos_20260901.py COR1 pasó MISS→HIT (11/12; el único MISS restante es
  CMX2, fallo preexistente conocido del track COMEX).
- BUG 2 (latente) — filtro _es_tesis_solo_laboral (FIX #25-TAREA2) en _recuperar_tesis_juris:
  excluye tesis de materia exclusivamente laboral del pool de candidatos. Correcto para
  COMEX/FISCAL (ruido), pero al montar 07-index/LABORAL-JURISPRUDENCIA TODAS las tesis serían
  laborales → iv=[] → return [] → índice laboral inutilizable en producción.
- FIX 2 ($0, search.py ~L2546): `if filtro == "LABORAL": iv = list(range(len(registros_j)))`
  (sin filtro). Gated por existencia del índice: sin 07-index/LABORAL-JURISPRUDENCIA el branch es
  inalcanzable → COMEX/FISCAL/vial byte-identicos. Verificado con probe_juris_retrieval.py
  (TODO OK) tras el cambio.
- BUG 3 — SCJN api_post devolvía cuerpo vacío ("Unexpected end of JSON input") en ~2/14 términos
  del primer intento. FIX ($0): retry x3 con backoff 1.5s·(n+1) dentro de api_post. Evidencia:
  dry-run pre-fix: 'sociedades mercantiles' ERROR; post-fix el scrape real guarda 120+98 tesis
  de esos mismos términos.
- CÓMO VERIFICAR ($0): `ANTHROPIC_API_KEY= ./venv/bin/python tests/probe_casos_20260901.py`
  (12 casos reales, esperado 11 HIT / 1 MISS CMX2) + `./venv/bin/python tests/probe_juris_retrieval.py`
  + `./venv/bin/python tests/probe_corporativo_sanidad.py`.
- TRANSFERIBLE: SÍ — el patrón "rama escudo nueva ⇒ SIEMPRE añadir bloque en
  documentos_nombrados.py con nombres verbatim de metadata.json" aplica a toda rama futura
  (CONSUMIDOR, LABORAL...). Y el patrón "filtro de ruido por materia NO debe aplicar a la rama
  dueña de esa materia" es general (idempotente al añadir -JURISPRUDENCIA por rama).

## RAMAS DE JURISPRUDENCIA NUEVAS (2026-09-01): CORPORATIVO / LABORAL / CONSUMIDOR

- Scraper extendido: scrape_scjn_tesis.py + scrape_tfja_tesis.py con RAMA_CONFIG para las 3 ramas
  nuevas (CORPORATIVO/LABORAL/CONSUMIDOR), épocas elegidas por criterio de vigencia:
  · CORPORATIVO y CONSUMIDOR: 10a+11a+12a SCJN (núcleos estables: LGSM/CCom/LFPC llevan décadas);
    TFJA VII+VIII+IX (IMPI, competencia económica, multas PROFECO).
  · LABORAL: solo 11a+12a SCJN (reforma 2019 rompe criterios previos); TFJA VIII+IX (IMSS/INFONAVIT).
- jsonl_to_pipeline_input.py: RAW_DIR extendido (CORPORATIVO/LABORAL/CONSUMIDOR). El build es
  `bash scripts/_build_juris.sh <RAMA>` → 07-index/<RAMA>-JURISPRUDENCIA/ (índice NUEVO y AISLADO,
  embeddings locales $0). La inyección en producción es automática (gate por existencia del índice
  en _recuperar_tesis_juris; R2 hizo el guardrail clave-aware universal — sin gate por rama).
- El filtro _es_tesis_solo_laboral de FIX #25 NO aplica a LABORAL (fix 2026-09-01, ver arriba).

## EVAL F5 JURISPRUDENCIA 3 RAMAS — 9/9 VERDE (2026-09-02, HANDOFF _21 PASO 1 pagado)

- El handoff _21 traía scripts/_eval_corporativo_f5.py (batería C1..C10 del _20) como PASO 1,
  PERO el usuario pidió un eval NUEVO que compruebe LO CORREGIDO en _21: 3 consultas por rama
  (CORPORATIVO / LABORAL / CONSUMIDOR) = las de la sesión pasada. Se creó
  scripts/_eval_juris_3ramas_f5.py con:
  · CORPORATIVO: COR1..COR3 verbatim de tests/probe_casos_20260901.py (batería 2026-09-01).
  · LABORAL: LAB1..LAB3 = DL1..DL3 verbatim de scripts/_eval_laboral_f5.py (la F5 que cerró
    LABORAL 10/10 en _19).
  · CONSUMIDOR: CON1..CON3 verbatim de tests/probe_casos_20260901.py.
- QUÉ COMPRUEBA (distinto a la F5 de rama base): para cada query cuenta los chunks con
  tipo=tesis que llegaron a la ventana final de buscar_con_evaluacion() → columna
  tesis_inyectadas + resumen "inyección de tesis por rama". Eso verifica END-TO-END los 3
  índices <RAMA>-JURISPRUDENCIA del _21 y el gate LABORAL (fix search.py ~L2546). La rúbrica
  de puntos es la estándar (núcleo recuperado); la inyección se reporta aparte.
- RESULTADO (costo $0.1884, OK del usuario dado): **9/9 BIEN, INDICE 100.00%**, 0 MAL,
  0 RETRIEVAL_POBRE. Inyección: CORPORATIVO 3/3 queries con tesis (9 tesis), LABORAL 3/3
  (10 tesis — el gate FUNCIONA, iv no sale vacía), CONSUMIDOR 3/3 (13 tesis). Latencia
  10.8-26.1s (COR1 26s por el loop agéntico, resto ~12-15s).
- EVIDENCIA VERBATIM: embebida en HANDOFF_LABORAL_2026-09-02_22.md §4 (regla AGENTS.md #6).
  JSONL persistente: tests/eval_juris_3ramas_f5.jsonl (9 líneas, diag_guard + respuesta_trim).
- TRANSFERIBLE: SÍ — para toda rama que monte un índice -JURISPRUDENCIA nuevo: eval con 3+
  queries de la materia contando chunks tipo=tesis en la ventana final (no basta el probe $0
  de _recuperar_tesis_juris aislado, porque ese no pasa por RRF/reranker/loop agéntico que
  pueden desplazar las tesis fuera del top-K).

### 2026-11-21 — ROUTING ESCUDO LEGAL EN PRODUCCIÓN RAILWAY (dogfood tlamati, MVP para Jorge)

- BUG 1: default del selector era CDMX (tránsito/abogado vial) en un deploy de Escudo Legal.
  Causa raíz: `CIUDAD_DEFECTO` hardcodeado histórico. Fix: ea3605d → default CORPORATIVO.
- BUG 2: ramas de tránsito y municipales visibles en el selector de Escudo Legal.
  Fix: ea3605d + d864e20 → SIEMPRE_EXCLUIDAS += {CDMX, CARRETERAS-FEDERAL, CUERNAVACA,
  GUADALAJARA, MONTERREY, ZAPOPAN}. Verificado con curl a /ciudades: solo 6 ramas
  (CORPORATIVO, COMEX, CONSTITUCION, CONSUMIDOR, FISCAL-SAT, LABORAL).
- BUG 3: COMEX/CORPORATIVO/CONSTITUCION no estaban en `_CORPUS_ESCUDO_LEGAL` (app.py) →
  caían al flujo de despacho vial en vez del retriever híbrido genérico. Fix: daa680e
  (set de 3→6 ramas). Gate verificado: ciudades viales NO están en el set → carril vial
  intacto por construcción (verificación $0 con grep, regla AGENTS.md #1; evidencia en la
  autopsia Hermes del dogfood #6).
- CAMBIO DE ACCESO: modo directo Jorge sin login (App.jsx 78a63b4 + 721498c, reversibles,
  comentados in-situ) + `SOLO_ADMIN = set()` (e10fac9) — las 5 ramas beta quedan visibles
  para CUALQUIERA con la URL durante el piloto. REACTIVAR el gate cuando se abra el registro.
- FALSO POSITIVO DOCUMENTADO: "texto corrupto/OCR roto" reportado por el agente era un bug
  de SU parsing de deltas SSE (`}` residuales + letras 'n' comidas), NO del corpus. El stream
  crudo de producción sale limpio. No re-procesar OCR por esto.
- ARTEFACTO: índice CONSUMIDOR re-generado con pipeline.py --fase 7 (21:27) + redeploy
  forzado (3b8ebf1) tras el falso positivo — inofensivo (mismo corpus) pero sin baseline
  verde previo; pendiente consulta de prueba para confirmar paridad.
- TRANSFERIBLE: al montar cualquier rama nueva en producción: (1) agregarla a
  `_CORPUS_ESCUDO_LEGAL`, (2) verificar que NO aparezca en SIEMPRE_EXCLUIDAS, (3) probar
  con curl /ciudades + una consulta real antes de declarar verde.

### 2026-11-24 — LÉXICO ESCENARIO→CONCEPTO + CROSS-RAMA (OPCIÓN A, HANDOFF_CORPUS _6 §3.1/§3.2/§3.3, $0 determinista)

- BUG (clase GAP ESCENARIO-vs-CONCEPTO, chunk-level): query de escenario de negocio sin
  término jurídico ("traer mercancías de China recurrente") → gold-CHUNK preciso (RGCE
  1.3.2 padrón) >60 en FAISS Y BM25 crudos aunque el doc SÍ está indexado. El doc correcto
  llega al pool final pero con OTRO artículo → Sonnet declina diciendo la verdad.
  Distinto de ceguera-de-metadata (chunk intacto) y de PALANCA3 (sin inyectados).
  Diagnóstico completo: skill paso-cero-platform references/gap-escenario-vs-concepto-ranking.md.
- BUG 2 (cross-rama, Boolanga Q6): la consulta entra por CONSUMIDOR pero la norma
  (NOM-004-SCFI-2006 etiquetado textil) vive indexada en COMEX → decline honesto.
  DECISIÓN DEL FUNDADOR (2026-11-24): NO duplicar el doc en dos índices (opción a
  descartada); UNA fuente de verdad + cross-inject (opción b), porque en la segunda
  etapa todo irá a un FAISS único/arquitectura multi-rama y los duplicados serían deuda.
- BUG 3 (regresión FASE B, §3.3): "caducidad 67" pasó de HIT@4 a MISS tras el re-chunk:
  el prefijo de linaje '[Capitulo I]' + tokens de encabezado hunden el chunk en BM25
  (posición 27→57). Fix por la MISMA maquinaria del léxico (no tocar el chunker).
- FIX: nuevo módulo `router/lexico_escenarios.py` — mapeo regex-escenario (sobre query
  normalizada sin acentos) → gold-chunks identificados por HUELLA DE TEXTO
  (metadata-independiente: sobrevive reindex/re-chunk, misma regla de diseño que
  tests/banco_slang.json) con filtro opcional por `articulo` y tope `max` por gold.
  Campo `golds[].rama` = CROSS-RAMA: el inyector carga los registros de la rama del gold
  vía `cargar_indice` (caché _INDICE_CACHE, sin recargo). Cableado en search.py
  `_inyectar_escenarios(query, rama, registros, pool)` llamado tras el injector celular,
  gateado `if _es_escudo` → items `_inyectado_keyword="escenario:<tag>"` score 0.95 →
  sobreviven al reranker y se reinsertan al frente de chunks_finales (L4232+).
  UNION pura: solo AÑADE chunks YA indexados, $0, sin LLM.
- ENTRADAS INICIALES: COMEX padron_importadores (Boardy Q2 → RGCE 1.3.2);
  CORPORATIVO rnie_establecerse (Boardy Q1 → LIE Art.32); FISCAL dividendos_repatriacion
  (Boardy Q10 → LISR 164 tasa 10% + 140 + 166) y caducidad_facultades (CFF 67);
  CONSUMIDOR nom004_etiquetado_textil → COMEX NOM_004_SCFI_2006 (cross-rama).
- CÓMO SE VERIFICÓ ($0): `scripts/_probe_lexico_escenarios.py` TODO VERDE — gate vial
  (CDMX/CUERNAVACA/CARRETERAS-FEDERAL → [] y query vial en rama escudo no dispara),
  detección de los 5 escenarios, y membresía final determinista (api_key="") con gold
  HIT top-12 en los 5 casos (pos 1,1,2,1,1; inyectado=True). Banco slang ampliado con
  caso dividendos (FISCAL-SAT 7→8). harness_slang_recall post-fix en handoff _7.
- TRANSFERIBLE: al montar una rama nueva, agregar su lista en ESCENARIOS_POR_RAMA si hay
  escenarios de negocio conocidos; el inyector de search.py NO se toca. Para cross-rama
  declarar `"rama"` en el gold. Validar SIEMPRE con el probe $0 antes de batería pagada.
- PITFALL: los idx numéricos del metadata CAMBIAN con cada rebuild (FASE B desplazó los
  idx de FISCAL Q10: 7110→LISR-188, ya no 156) → NUNCA anclar golds por idx; anclar por
  huella de texto (+doc+art). Los diag viejos con idx hardcodeados (_diag_escenario_gold
  en skill) deben re-minarse tras rebuild (scripts/_mine_escenario_golds*.py).
