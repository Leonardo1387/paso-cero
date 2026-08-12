# HANDOFF_EVAL_2026-08-04_11 — HyPE DESCARTADO como solución principal + PIVOTE a Boost por Documento Nombrado

Fecha: 4 agosto 2026
Handoff anterior: HANDOFF_EVAL_2026-08-04_10.md (Sprint A cerrado + A1 HyPE calibrado).
Análisis base: docs/ANALISIS_ESTRATEGICO_RAG_2026-08-04.md + docs/VEREDICTO_HARNESS_COMEX_FISCAL_2026-08-04.md
Estado: **HyPE F3 GENERADO ($0.90), CABLEADO (working tree, gated), MEDIDO ($0.22) → NO resuelve el
caso de uso real (abogados escriben FORMAL, no coloquial). Diagnóstico raíz identificado con datos:
SATURADORES aplastan la ley específica en el ranking. Solución propuesta: BOOST POR DOCUMENTO NOMBRADO
($0, determinista). Este handoff es EJECUTABLE: leer y hacer Opción 1, luego Opción 2.**

---

## 0. TL;DR — QUÉ EJECUTAR (en orden)

1. **OPCIÓN 1 — Implementar Boost por Documento Nombrado** (§4). $0 de API. Determinista. Ataca la
   causa raíz que HyPE NO atacaba: el abogado NOMBRA la ley ("Ley del IVA", "Código Fiscal") pero el
   índice está tan saturado de RMF/LFD que la ley específica no sube al top-K. Reusa el patrón FIX-C
   que YA existe (semillas por artículo → subir a nivel DOCUMENTO). Detalle e implementación en §4.
2. **OPCIÓN 2 — Dejar HyPE cableado y gated en working tree, SIN commitear, SIN escalar** (§5).
   El cableado HyPE actual NO se revierte. Se deja tal cual PERO solo si NO interfiere con el boost
   (verificación en §5). Si interfiere → gatear HyPE también por un flag OFF-por-defecto.
3. **MEDIR** ambos con el harness (`scripts/_eval_fiscal_comex_2aug.py`, ~$0.22, PEDIR OK antes).
   Meta: F3 y los COMEX 0.5 suben, F1-F8 y C4-C5 no regresan.

**NO commitear nada hasta que el harness valide. NO escalar HyPE a más ramas (los datos no lo justifican).**

---

## 1. OBJETIVO GENERAL (no perder el hilo)

Plataforma jurídica RAG multi-rama (Paso Cero). Motor único (`buscar_con_evaluacion` + `generar_respuesta`)
sirviendo COMEX/FISCAL-SAT/LABORAL/…. **Caso de uso REAL: ABOGADOS. ≥85% de las queries vienen en
lenguaje FORMAL/jurídico, parecido al texto de las leyes, y frecuentemente NOMBRAN la ley aplicable.**
Esta corrección de perfil de usuario es el hallazgo central de esta sesión y cambia la estrategia.

Harness 4-ago (baseline): 81.2% global (FISCAL 87.5%, COMEX 75%), 0 alucinaciones. La deuda es
**recall de ranking**: el chunk correcto está indexado pero no sube al top-K.

## 2. LO QUE SE HIZO ESTA SESIÓN Y EL VEREDICTO DE HyPE

### 2.1 HyPE F3 — generado, cableado, medido. VEREDICTO: no es la solución principal.
- **Generado**: `scripts/_hype_generar_fiscal.py --generar --f3 --si` → 677 chunks (Ley_IVA 577 +
  Reglamento_LIVA 100), 3,385 preguntas coloquiales. Costo real **$0.904**. Salida:
  `07-index/FISCAL-SAT/hype_questions.jsonl`. (Se añadió flag `--f3` y param `docs=` a `cargar_foco`.)
- **Side-index construido**: `scripts/_hype_build_index.py --rama FISCAL-SAT` → `hype_index.bin`
  (3,385 vec, dim 384, IndexFlatIP/coseno, MISMO modelo paraphrase-multilingual-MiniLM-L12-v2) +
  `hype_rowmap.json` (fila→chunk_id). $0 (embedding local). ADITIVO: no toca faiss_index.bin.
- **Cableado en search.py** (working tree, ver §5 para ubicación exacta): en `buscar()`, tras los
  `_faiss_search`, se llama `_hype_faiss_search(query cruda, ...)` + `(q_abs, ...)` y sus hits entran
  como listas FAISS extra al `_rrf_fusion_multi`. **Gated**: rama sin `hype_index.bin` → `[]` →
  pipeline byte-identical al anterior (vial y demás ramas INTACTAS, AGENTS.md #1).
- **Verificación $0** (ad-hoc /tmp/hermes-verify-*.py, ya limpiado): import OK; gate OK (ramas sin
  HyPE → []); mapeo chunk_id→idx_global válido; query COLOQUIAL "si rento mi depa pago IVA?" → 5/5
  hits Ley_IVA. HyPE **sí** funciona para lo que fue diseñado (coloquial).
- **Medición harness** ($0.2175): **Global 78.1% (bajó de 81.2), FISCAL 93.75% (subió de 87.5),
  COMEX 62.5% (bajó de 75), 0 MAL/alucinaciones.**

### 2.2 Por qué el veredicto es "no es la bala mágica"
- **F3 SIGUIÓ en 0.5** (recuperó RMF_2026, no Ley_IVA) **A PESAR de que la query NOMBRA la ley**
  ("De acuerdo con la Ley del Impuesto al Valor Agregado y su Reglamento..."). La query del harness
  está en lenguaje FORMAL; HyPE indexa preguntas COLOQUIALES → no alinean → HyPE no ayuda a F3.
- **COMEX bajó 12.5% SIN tener HyPE** (gate → código idéntico). Ese swing es **ruido/no-determinismo
  del loop agéntico** (Haiku con temperatura, reranker, orden de llamadas). Conclusión dura: con UNA
  corrida no se puede separar "HyPE ayudó a FISCAL" de "ruido favorable". El +6.25 de FISCAL puede ser
  parcialmente ruido.
- **Perfil de usuario**: 85% abogados formales → HyPE (que resuelve el hueco coloquial B2C) es de
  bajo retorno para el producto actual. Se DESCARTA como solución principal. Se CONSERVA gated por si
  se abre canal ciudadano B2C.

## 3. DIAGNÓSTICO RAÍZ (con datos, esta es la clave de todo)

**El problema no es lenguaje (coloquial vs formal). Es PROPORCIÓN y RANKING: documentos SATURADORES
de alto volumen aplastan a la ley específica en el top-K, aunque el abogado la nombre.**

Conteo real de chunks por documento (metadata.json):
```
FISCAL-SAT (21,141):  RMF_2026=9,608 | Ley_Fed_Derechos=4,058 | CFF=2,455 | Ley_ISR=2,142 |
                      Ley_IEPS=780 | Regl_LISR=699 | Ley_IVA=577 | Regl_CFF=292 | Antilavado=230 |
                      Ley_SAT=179 | Regl_LIVA=100 | Regl_LIEPS=21
COMEX (19,003):       RMF_2026=2,596 | LFD=2,168 | Anexo1_RGCE=2,022 | RGCE_2026=1,632 | CFF=1,625 |
                      Anexo2_RGCE=1,365 | Ley_Aduanera=915 | ... | LIVA=377 | LCE/Ley_Comercio_Ext=238
```
Cuando el abogado pregunta de IVA, RMF (9,608 ch, vocabulario fiscal similar) inunda el top-K y hunde
a Ley_IVA (577). F3 lo demuestra: recuperó RMF con la ley nombrada explícitamente. Mismo patrón en
los COMEX 0.5 (RGCE/Anexos/LFD saturan sobre Ley_Aduanera/LCE).

## 4. OPCIÓN 1 — BOOST POR DOCUMENTO NOMBRADO (implementar esto)

### 4.1 Concepto
El abogado TE DICE qué ley quiere. Detectar el/los documento(s) nombrados en la query y darles BOOST
fuerte en el ranking (o filtrar/priorizar el pool a esos docs + transversales obligatorios). $0 de API,
determinista, no se rompe con actualizaciones del DOF (ley nueva = una línea más en el diccionario).

### 4.2 Patrón a reusar (YA existe en el código)
FIX-C hace esto a nivel ARTÍCULO: `_extraer_articulos_de_query_original(query)` (search.py L3425) detecta
"artículo 62" y `_inyectar_semillas_directas` (L3468) fuerza esos chunks al pool pre-reranker (L~3720).
**Boost por documento = la misma idea, un nivel arriba (DOCUMENTO en vez de artículo).**

### 4.3 Implementación (pasos, todo $0)
1. **Diccionario nombre→documento por rama.** Nuevo dict, ej. en search.py cerca de `_CATEGORIA_ARTICULOS`
   (L799) o en un módulo `router/documentos_nombrados.py`. Mapear regex/alias coloquiales+formales al
   valor EXACTO del campo `documento` en metadata.json. Ejemplos (usar los nombres reales del §3):
   ```
   FISCAL-SAT:
     r"ley del (impuesto al valor agregado|iva)|\bLIVA\b"        -> "Ley_IVA"
     r"reglamento .*(iva|valor agregado)|\bRLIVA\b"              -> "Reglamento_LIVA"
     r"ley del (impuesto sobre la renta|isr)|\bLISR\b"           -> "Ley_ISR"
     r"reglamento .*(isr|renta)"                                 -> "Reglamento_LISR"
     r"c[oó]digo fiscal( de la federaci[oó]n)?|\bCFF\b"          -> "Codigo_Fiscal_Federacion"
     r"ley del (ieps|impuesto especial)|\bLIEPS\b"               -> "Ley_IEPS"
     r"resoluci[oó]n miscel[aá]nea|\bRMF\b"                      -> "RMF_2026-DOF-28122025"
     r"ley federal de derechos|\bLFD\b"                          -> "Ley_Federal_de_Derechos"
     r"ley (antilavado|federal para la prevenci[oó]n)"           -> "Ley_Antilavado"
     r"ley del sat"                                              -> "Ley_del_SAT"
   COMEX:
     r"ley aduanera"                          -> "Ley_Aduanera"
     r"reglamento .*ley aduanera|\bRLA\b"     -> "Reglamento_Ley_Aduanera"
     r"ley de comercio exterior|\bLCE\b"      -> "Ley_Comercio_Exterior" (OJO: existe LCE=119 y Ley_Comercio_Exterior=119, mapear a AMBOS o consolidar)
     r"reglas generales de comercio exterior|\bRGCE\b" -> "RGCE_2026" (+ Anexos si aplica)
     r"\bIMMEX\b|decreto immex"               -> ["Decreto_IMMEX_reforma_2020","IMMEX"]
     r"\bT-?MEC\b|tratado.*m[eé]xico"         -> (familia TMEC_*, decidir si boost por prefijo)
     r"carta porte"                           -> (familia Carta_Porte/Instructivo_ComplementoCartaPorte_*)
   ```
   **CUIDADO CFF y RMF viven en AMBAS ramas con nombres distintos** (FISCAL: "Codigo_Fiscal_Federacion"
   / "RMF_2026-DOF-28122025"; COMEX: "CFF" / "RMF_2026"). El diccionario debe ser POR RAMA. Verificar
   siempre contra los nombres exactos del §3 antes de escribir el regex.

2. **Detección + boost en el flujo.** En `buscar()` (search.py, dentro del bloque de fusión ~L2892-2924):
   - Detectar docs nombrados: `docs_boost = _detectar_docs_nombrados(query, filtro_ciudad)`.
   - **Mecanismo de boost (elegir uno, recomendado A):**
     - **A) Boost en RRF (mínimo-invasivo):** tras `rrf_fusionado`, multiplicar el score de los idx
       cuyo `registros[idx]["documento"] in docs_boost` por un factor (ej. ×1.5-3.0) y re-ordenar.
       O añadir una lista FAISS extra construida SOLO con chunks de esos docs (búsqueda restringida a
       `indices_validos ∩ docs_boost`). Aditivo, reversible, no toca el resto.
     - **B) Inyección pre-reranker (estilo FIX-C):** garantizar N chunks de cada doc nombrado en el
       pool antes del reranker (análogo a `_inyectar_semillas_directas` pero filtrando por documento).
   - **Gate seguridad:** si `docs_boost` vacío (query no nombra ley) → no hacer nada → pipeline
     idéntico. Desactivar en `_es_escudo` (vial no debe usar este mapa fiscal/comex), igual que FIX-C
     se desactiva en escudo (L3521).
3. **Verbose**: imprimir `[BOOST-DOC] detectados={docs_boost} → +N chunks priorizados` para trazar.

### 4.4 Por qué es mejor que HyPE para ESTE producto
- $0 generación, $0 por consulta (lookup local). HyPE cuesta generar + mantener por actualización.
- Determinista (sin ruido LLM). Ataca el 85% formal directamente. No se rompe con el DOF.
- Reusa infraestructura existente (FIX-C). Latencia ~0.

## 5. OPCIÓN 2 — DEJAR HyPE CABLEADO Y GATED (no revertir)

**Instrucción del dev: NO revertir el cableado HyPE. Dejarlo en working tree, sin commitear, sin
escalar — ÚNICAMENTE si NO afecta al sistema de boost por documento nombrado.**

### 5.1 Ubicación exacta del cableado HyPE (search.py, working tree actual)
- **Funciones nuevas** (~L388-460, tras `limpiar_cache_indice`): `_HYPE_CACHE`, `_HYPE_CACHE_LOCK`,
  `_HYPE_CID_CACHE`, `_cargar_hype(idx_dir)`, `_hype_faiss_search(query, idx_dir, registros,
  indices_validos, top_k, modelo)`. Gate: sin `hype_index.bin` → None/[].
- **Inyección** (search.py ~L2898-2915, dentro de `buscar()`): tras `faiss_hyde`, resuelve
  `_hype_idx_dir` vía `router.ciudades.paths_ciudad(filtro_ciudad)["index_dir"]`, llama
  `_hype_faiss_search(query, ...)` y `(q_abs, ...)`, arma `_listas_faiss` (append condicional), pasa a
  `_rrf_fusion_multi(listas_faiss=_listas_faiss, ...)` en L2917.
- **Builder**: `scripts/_hype_build_index.py`. **Generador**: `scripts/_hype_generar_fiscal.py` (+`--f3`).
- **Datos**: `07-index/FISCAL-SAT/{hype_questions.jsonl, hype_index.bin, hype_rowmap.json}`.

### 5.2 Compatibilidad HyPE ↔ Boost (verificar al implementar Opción 1)
Ambos inyectan listas FAISS extra al MISMO `_rrf_fusion_multi`. Coexisten SI el boost por documento
domina cuando hay ley nombrada. Riesgo: en una query FISCAL que nombra "Ley del IVA", HyPE añade
chunks IVA coloquiales (bien) PERO también podría reforzar ruido. **Prueba de no-interferencia:**
correr el harness con boost ON + HyPE ON, y compararlo con boost ON + HyPE OFF. Si HyPE ON degrada
algún caso que boost-solo acierta → **gatear HyPE tras un flag `HYPE_ACTIVO=False` por defecto**
(o renombrar temporalmente hype_index.bin) para que quede en working tree pero inerte. Regla del dev:
HyPE se queda SOLO si no estorba.

### 5.3 Cómo desactivar HyPE por completo si estorba (sin borrar código)
Renombrar/mover `07-index/FISCAL-SAT/hype_index.bin` → el gate lo detecta ausente → `[]` → inerte.
Reversible en 1 comando. (El código de cableado puede quedarse; es un no-op sin el .bin.)

## 6. PLAN DE VERIFICACIÓN

- **$0 (obligatorio antes de gastar):** `venv/bin/python -c "import search"` (sin ImportError).
  Ad-hoc /tmp/hermes-verify-*.py: (a) `_detectar_docs_nombrados` mapea correctamente queries de prueba
  a los docs esperados por rama; (b) boost sube idx de docs nombrados en el ranking sobre un `registros`
  real; (c) gate: query sin ley nombrada → ranking idéntico; (d) `_es_escudo` no usa el mapa.
- **Harness ($0.22, PEDIR OK):** `venv/bin/python scripts/_eval_fiscal_comex_2aug.py`.
  Comparar contra baseline (FISCAL 87.5 / COMEX 75 / global 81.2) y contra HyPE-solo (93.75 / 62.5 / 78.1).
  **OJO RUIDO:** COMEX se movió ±12% por no-determinismo. Para conclusión limpia idealmente correr 2x
  o A/B (boost ON vs OFF) sobre las mismas queries. Meta: F3→1.0 y COMEX 0.5→sube, sin regresar F1-F8/C4-C5.

## 7. DEUDA HEREDADA (sigue abierta, NO olvidar)
- **#8 guardrail sin commit**: `search.py L~4990` `from router.legal_ids import expandir_conjunto`
  APLICADO sin commit; gate vial `tests/harness_produccion.py --si` (12/12, ~$0.48) NO corrido. Como
  `validar_groundedness` es compartido, ese gate es OBLIGATORIO antes de commitear (AGENTS.md #1/#4).
- **A2/A3** (handoff #10): `_clasificar_motivo_decline` + taxonomía materia congelada. HECHOS $0, sin commit.

## 8. ESTADO GIT
HEAD: `5180368 fix(retrieval): determinismo escudo — memoiza traduccion + reranker set-determinista`
Working tree SUCIO. Cambios de ESTA sesión (sin commitear):
- M `search.py` (HyPE: funciones _cargar_hype/_hype_faiss_search + inyección en buscar(); ADEMÁS A2
  helper _clasificar_motivo_decline + guardrail #8 de sesiones previas).
- ?? `scripts/_hype_generar_fiscal.py` (+flag --f3), `scripts/_hype_build_index.py` (nuevos).
- ?? `07-index/FISCAL-SAT/{hype_questions.jsonl, hype_index.bin, hype_rowmap.json}` (datos HyPE).
- ?? `scripts/_probe_a2_motivo_decline.py`, `scripts/_eval_fiscal_comex_2aug.py`.
- (+ working tree previo acumulado de semanas — ver handoff #10 §8/#9 §7).
**NADA de HyPE ni A2/A3 ni boost commiteado. Todo reversible con git checkout.**

## 9. ARCHIVOS CLAVE
```
search.py L799    _CATEGORIA_ARTICULOS (patrón de mapa por dominio — modelo para el dict nombre→doc).
search.py L3425   _extraer_articulos_de_query_original (patrón detección desde query — reusar).
search.py L3468   _inyectar_semillas_directas (patrón inyección al pool — modelo para boost opción B).
search.py L3521   _es_escudo desactiva FIX-C (replicar el gate en el boost).
search.py L2892-2924  bloque FAISS+HyPE+RRF en buscar() (AQUÍ va el boost por documento).
search.py L2426   _rrf_fusion_multi (fusión; boost opción A re-pondera su salida).
search.py L388-460    funciones HyPE (_cargar_hype, _hype_faiss_search) — cableado a conservar (Opción 2).
scripts/_eval_fiscal_comex_2aug.py   harness 16q (medir; ~$0.22, PEDIR OK). filtro_ciudad=rama.
scripts/_hype_build_index.py         builder side-index HyPE ($0 local).
07-index/FISCAL-SAT/metadata.json    nombres EXACTOS de documento (base del dict de boost).
07-index/<RAMA>/hype_index.bin       gate HyPE: ausente → HyPE inerte.
```

## 10. RESUMEN ECONÓMICO DE LA SESIÓN
Gastado: HyPE generar $0.904 + harness $0.2175 = **~$1.12**. Comprado: descarte con datos de HyPE como
solución principal + diagnóstico raíz (saturadores) + dirección correcta (boost por documento nombrado,
$0). Barato para evitar escalar HyPE a $8.8-25 sin evidencia.
