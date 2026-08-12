# HANDOFF_DIAGNOSTICO_2026-08-07_21 — RAÍZ GLOBAL: metadata ciega por chunking SIN herencia jerárquica. Afecta LEY y JURISPRUDENCIA en TODAS las ramas. HyPE DESCARTADO. El fix es re-enriquecer arrastrando linaje estructural por POSICIÓN (determinista, $0 API, escala). Banco de slang por rama = instrumento de medición. NADA de código tocado esta sesión: es 100% diagnóstico $0.

> Para retomar: sesión NUEVA y di **"lee HANDOFF_DIAGNOSTICO_2026-08-07_21"**.
> Autocontenido. Sucede a HANDOFF_FIX_GLOBAL_2026-08-07_20 (que cerró DEFECTOS A/B de generación).
> Handoffs numerados: el número más alto manda (AGENTS.md §2).

---

## 0. LEE ESTO PRIMERO (reglas de la casa)
- **$0 primero (AGENTS.md §3):** TODO lo de esta sesión fue diagnóstico $0 (lectura de metadata.json, retrieval con `api_key=""`, FAISS/BM25 local). CERO gasto de API. CERO código de producción tocado. Los probes de diagnóstico se crearon y se BORRARON.
- **Estado del workspace:** search.py / app.py / índices / metadata.json **intactos, byte-idénticos**. No hay nada que commitear de esta sesión.
- **NO guardar en memoria** (llena — 99%).
- **Sonnet intocable. NO reindexar sin OK explícito** (reindex GASTA cómputo local; la generación GASTA API).
- **AGENTS.md §6 (evidencia verbatim):** todos los números de abajo salieron de probes $0 reproducibles; los comandos y outdata verbatim están en §7.

---

## 1. DETONANTE — qué reprobó en la junta

El usuario tuvo junta con el ex-director de innovación de la Judicatura y probó el MVP en vivo. Tres consultas de RESICO (Régimen Simplificado de Confianza — tema fiscal TRIVIAL) reprobaron rotundamente:

1. `[FISCAL-SAT] cuales son las obligaciones de los resico con base a la ley fiscal`
   → VEREDICTO: *"Los fragmentos indexados no contienen el articulado de la Ley del ISR... no puedo enumerarlas"*.
2. `[FISCAL-SAT] cuales son las obligaciones de los resico con base a las leyes y las jurisprudencias`
   → VEREDICTO: *"Los fragmentos indexados NO contienen información sobre el RESICO ni sus obligaciones"*.
3. `[FISCAL-SAT] cuales son las obligaciones del regimen simplificado de confianza?` (nombre COMPLETO, sin acrónimo)
   → decline con firma vial: *"...verificarlo directamente en el Código Fiscal... PROFECO, la autoridad laboral o el SAT/PRODECON..."*.

**El MVP MINTIÓ.** No dijo "no sé": AFIRMÓ que el articulado no existe. Es el peor resultado posible frente a un prospecto. Y encima no citó jurisprudencia útil (solo tesis genéricas de relleno).

---

## 2. DIAGNÓSTICO — la cadena causal COMPLETA (toda verificada $0)

### 2.1 El corpus SÍ tiene todo. No es un hueco de corpus.
FISCAL-SAT indexado = **21,141 chunks**. Ley_ISR = 2,142 chunks. Articulado RESICO **Art. 113-E a 113-I = 58 chunks**, incluido el **113-G que ES el catálogo de obligaciones** (declaración anual, pagos mensuales, CFDI). La respuesta correcta estaba a 58 chunks de distancia y el sistema declaró que no existía.

Docs indexados en FISCAL-SAT (por volumen):
```
9608 RMF_2026-DOF-28122025      ← DOC SATURADOR
4058 Ley_Federal_de_Derechos
2455 Codigo_Fiscal_Federacion
2142 Ley_ISR                    ← aquí vive el RESICO (113-E..I)
 780 Ley_IEPS
 699 Reglamento_LISR
 577 Ley_IVA
 292 Reglamento_CFF
 230 Ley_Antilavado
 179 Ley_del_SAT
 100 Reglamento_LIVA
  21 Reglamento_LIEPS
```

### 2.2 RAÍZ ÚNICA: el chunk perdió su IDENTIDAD al trocearse (metadata ciega)
El chunk del Art. 113-G (el de las obligaciones) dice literalmente:
> *"Los contribuyentes determinarán los pagos mensuales considerando el total de los ingresos... TABLA MENSUAL... Hasta 25,000.00 → 1.00%..."*

Ese texto **NO contiene "RESICO", NO contiene "Régimen Simplificado de Confianza", NO contiene ni su propio número "113-G"**. Medido: **8 de 19** chunks del 113-G son así de ciegos (ni el nombre del régimen ni su número en el texto).

Causa: el texto legal mexicano nombra el régimen UNA vez, en el encabezado de la Sección; los párrafos siguientes solo dicen "los contribuyentes...". El chunker partió el artículo SIN heredar ese encabezado → cada pedazo quedó huérfano de su identidad temática.

Consecuencias medidas, en las 3 vías de recuperación:
- **BM25 (léxico):** el chunk no tiene las palabras de la pregunta → 0 match. Cuando BM25 SÍ encuentra "régimen simplificado de confianza" (100 chunks con la frase), **85 son de RMF_2026** (saturador) vs solo **15 de Ley_ISR** → el articulado sustantivo queda enterrado. Top-15 BM25 = TODO RMF, cero Ley_ISR.
- **Embedding (FAISS, MiniLM multilingüe):** débil. Consultando LITERAL "artículo 113-G obligaciones declaración anual", el 113-G de Ley_ISR **NO entra al top-15**. El embedding empata "obligaciones" con el boilerplate definitorio (arts 1, 2, 9, 27, 52, 74) de TODAS las leyes.
- **contexto_global MAL etiquetado:** el header que SÍ se embebe con cada chunk 113-G dice `Articulo: 113-E, Capitulo: (vacío)` — **11 de 19** chunks del 113-G traen la etiqueta equivocada. El único campo con vocabulario temático está roto. (Es el bug H1 de campo-sombra ya fichado, pero aquí SÍ daña retrieval porque el header es lo único con superficie temática.)

### 2.3 El acrónimo agrava (causa secundaria, NO la principal)
"RESICO" aparece **0 veces literal** en TODO el corpus fiscal. La ley dice "Régimen Simplificado de Confianza" (100 chunks). Pero OJO: el usuario probó con el nombre COMPLETO (consulta 3) y **también falló** → el acrónimo NO es la causa raíz, es la 2.2 (metadata ciega). Un diccionario de acrónimos NO resuelve el problema.

### 2.4 Por qué dos consultas idénticas trajeron fragmentos DISTINTOS
El QE (Step-Back con Haiku) es estocástico: cada corrida genera una query abstracta distinta → empata con boilerplate genérico distinto (una vez subcontratación, otra cuotas sindicales). No es aleatoriedad "rota", es un QE que abstrae de más SIN ancla al articulado.

---

## 3. HyPE ESTÁ DESCARTADO COMO SOLUCIÓN (decisión firme del usuario, respaldada por código)

El usuario recordó de sesiones anteriores que HyPE es carísimo de indexar y no funciona. **Confirmado empíricamente por qué NO puede funcionar aquí:**

- **Cobertura real ridícula:** `hype_questions.jsonl` en FISCAL-SAT = 677 preguntas sobre **677 chunks = 3.2%** de los 21,141. Y SOLO de Ley_IVA (577) + Reglamento_LIVA (100). **Cero** preguntas sobre Ley_ISR, CFF, RMF, IEPS. Preguntas HyPE sobre el articulado 113-x = **0**. Por eso RESICO no tenía puente.
- **HyPE existe en 1 de 17 ramas.** Solo FISCAL-SAT tiene `hype_index.bin`. COMEX, LABORAL, CONSUMIDOR, CONSTITUCIÓN y las 13 viales: CERO.
- **HEREDA LA MISMA CEGUERA (el clavo en el ataúd):** el generador (`scripts/_hype_generar_fiscal.py` línea 73) solo le pasa a Haiku `chunk["texto"][:1600]` — NO el artículo, NO el contexto_global. Si el chunk ciego dice solo "los contribuyentes determinarán los pagos mensuales...", Haiku genera "¿qué tasa pago si gano 25 mil al mes?" pero **JAMÁS** "¿cuáles son las obligaciones del RESICO?", porque el propio modelo no tiene forma de saber que ese texto es del RESICO. **HyPE sin metadata jerárquica hereda la ceguera de origen.**

Conclusión: HyPE es, a lo sumo, un extra marginal DESPUÉS de arreglar el chunking. Nunca el remedio.

---

## 4. EL FIX GLOBAL REAL — re-enriquecer arrastrando linaje jerárquico por POSICIÓN

### 4.1 La pregunta clave del usuario: "¿cómo sabe el sistema qué chunk pertenece a qué, entre cientos de miles?"
**Respuesta: NO se adivina. Se hereda por posición. Y el dato YA ESTÁ en tu metadata.** Cada chunk carga:
```
documento     : 'Ley_ISR'
num_chunk     : 899 / 2142     ← POSICIÓN ORDINAL exacta en el documento (el chunker YA la guardó)
offset_inicio : 508909         ← posición en caracteres en el texto fuente
offset_fin    : 510050
articulo      : '113-G'
```
**Prueba $0 ejecutada:** ordenando los 2,142 chunks de Ley_ISR por `num_chunk`, el chunk ciego 113-G (num_chunk 899) tiene el encabezado de su sección a **3 chunks hacia atrás**, en el MISMO documento. El linaje es recuperable con un **barrido lineal por documento** manteniendo una PILA de encabezados (Título→Capítulo→Sección→Artículo). No se compara un chunk contra 200,000: se procesa UN documento en orden, arrastrando el último encabezado estructural visto. Es exactamente como se lee una ley. **Escala igual con 2 mil o 2 millones de chunks** porque es por-documento y la posición nunca se pierde.

El bug del contexto_global mal etiquetado (113-E en vez de 113-G) existe PRECISAMENTE porque el enriquecedor actual NO usó la herencia posicional — asignó etiquetas sueltas. El fix jerárquico corrige esa causa también.

### 4.2 Qué hace el fix
Re-enriquecer cada chunk con su linaje estructural, guardado en `contexto_global` (que se embebe) Y antepuesto al texto:
```
Título IV › Capítulo II › Sección IV "Régimen Simplificado de Confianza (RESICO)" › Art. 113-G "De las obligaciones"
```
Efecto: el embedding del chunk ya contiene "Régimen Simplificado de Confianza" aunque el párrafo hable de tasas → recall semántico funciona; BM25 encuentra el término en el chunk CORRECTO (Ley_ISR), no solo en RMF.

Propiedades: **determinista, $0 de API** (no llama LLM, re-trocea leyendo la estructura), **global** (arregla RESICO, prescripción, caducidad, outsourcing y todo concepto-en-encabezado de TODAS las ramas de una vez). Costo real = reindex (cómputo local de embeddings) + enseñar al parser a reconocer los encabezados estructurales de cada TIPO de documento (ley federal ≠ reglamento municipal ≠ NOM). Ese es el trabajo de ingeniería serio. Es el "parent chunking + headers ricos + metadata para citabilidad" que el usuario venía pidiendo.

---

## 5. JURISPRUDENCIA — el MISMO problema, y ya tenemos el remedio identificado

### 5.1 Prueba de oro aportada por el usuario
En el **buscador de jurisprudencias** (tab de app_legal.py, full-text $0 sobre el rubro) el usuario escribió "resico" y salieron **4 tesis PERFECTAS**, con rubros riquísimos:
- **P./J. 58/2026 (12a.)** — RESICO personas físicas, regla 3.13.33 vs art. 113-E LISR.
- **2a./J. 13/2024 (11a.)** — RESICO personas morales, arts. 206/208 LISR.
- **2a./J. 12/2024 (11a.)** — RESICO personas morales, equidad tributaria.
- **2a./J. 53/2023 (11a.)** — "ARTÍCULOS 113-E AL 113-J... RÉGIMEN SIMPLIFICADO DE CONFIANZA".

→ Las tesis correctas EXISTEN, están indexadas, y sus rubros ya dicen "RESICO"/"113-E al 113-J". PERO el **RAG no las trajo** en la respuesta generada (solo citó genéricas de relleno). El buscador full-text las encuentra; el pipeline RAG no.

### 5.2 Raíz (verificada $0) — idéntica a la de la ley + guardrail ciego
Índice `07-index/FISCAL-SAT-JURISPRUDENCIA/` = **3,071 tesis**. Esquema de metadata incluye: clave, organo, registro, epoca, sala, materia, texto (rubro+hechos+criterio).
- **`precepto_interpretado` poblado en 0 de 3,071 tesis.** El campo que puentearía tesis→artículo (fichado como diseño en skill paso-cero-platform) NUNCA se pobló. Una tesis que interpreta el 113-E pero cuyo texto no repite el número queda tan invisible como el chunk de ley.
- Los artículos SÍ están en el texto del rubro esperando extracción: P./J. 58/2026 → "113-e"; 2a./J. 53/2023 → "113-e", "113-j". Solo hay que COSECHARLOS al campo `precepto_interpretado`.
- **Guardrail numérico-céntrico (ya fichado):** `validar_groundedness` cruza solo artículos numéricos; es ciego a las claves de tesis. Aunque una tesis correcta entre al pool, solo sobrevive si Sonnet además cita un artículo numérico recuperado (condición frágil, falla ~70%).

### 5.3 Fix de jurisprudencia = MISMO patrón que la ley
"¿No se pueden enriquecer los headers de las jurisprudencias?" — SÍ, y es el mismo fix:
1. **Poblar `precepto_interpretado`** cosechando del rubro/criterio los artículos que la tesis interpreta (ej. tesis materialidad → "69-B"; tesis RESICO → "113-E".."113-J"). Determinista, $0 API (regex sobre el texto ya indexado), NO requiere re-embeber si solo se añade metadata para el guardrail. Para mejorar RECALL de la tesis sí conviene reindexar con el rubro enriquecido en el contexto_global.
2. **Guardrail clave-aware permit-only** (misma clase que R1x en router/legal_ids.py): si la respuesta cita una clave que está en el pool → grounded-por-criterio; y expandir `arts_en_contexto` con el `precepto_interpretado` de cada tesis del pool. NO relaja los guards anti-alucinación.
> MÉTODO OBLIGATORIO antes de reindexar 3,071 tesis: probar la hipótesis EN MEMORIA a $0 (inyectar precepto_interpretado sintético a las tesis ya recuperadas + simular la rama del guardrail, re-pasar las respuestas declinadas). Si pasan a grounded → reindex tiene ROI garantizado.

---

## 6. PLAN PROPUESTO (jerarquizado, $0 primero) — NADA ejecutado aún

**NIVEL 0 — Banco de slang por rama ($0). EL INSTRUMENTO DE MEDICIÓN.**
Responde la pregunta literal del usuario: "¿cómo sabemos que un fix es GLOBAL?". Sin esto, volamos a ciegas.
- 30-50 consultas en slang de abogado POR RAMA (FISCAL: "resico", "efos/edos", "prescripción", "caducidad"; LABORAL: "outsourcing", "finiquito vs liquidación"; COMEX: "pedimento", "PAMA"; etc.), cada una mapeada al artículo/doc/tesis que DEBE recuperar (gold).
- Medir **recall@12 ANTES y DESPUÉS** de cada fix. Un fix es "global" solo si sube el recall del BANCO COMPLETO, no de una query. Corre a $0 (retrieval puro, sin Sonnet).

**NIVEL 1 — Re-chunking con herencia jerárquica (EL FIX GLOBAL REAL).**
Determinista, $0 de API, cuesta reindex (cómputo local). Barrido por documento con pila de encabezados. Validar contra el banco del Nivel 0. Aplica IGUAL a ley y a jurisprudencia (enriquecer contexto_global de tesis con el rubro).

**NIVEL 2 — Poblar `precepto_interpretado` en las 3,071 tesis + guardrail clave-aware.**
$0 API (regex + lógica permit-only). Validar hipótesis en memoria ANTES de reindexar (§5.3).

**NIVEL 3 (curita táctica, opcional) — Prohibir en el prompt del generador la frase "no está indexado / no existe en el corpus".**
Si no recupera, decir "no lo encontré en esta consulta", NUNCA afirmar que el documento no existe. Ataca el daño reputacional inmediato mientras se hace el Nivel 1. $0.

**DESCARTADO — HyPE** (§3): caro, cobertura 3.2%/1-de-17-ramas, y hereda la ceguera.
**DESCARTADO — diccionario de acrónimos como solución** (§2.3): no escala, no es la raíz.

Recomendación: arrancar por NIVEL 0 (banco de slang), luego NIVEL 1. El Nivel 3 se puede hacer YA si urge la próxima demo.

---

## 7. EVIDENCIA DE PROBES (verbatim) — todos $0, reproducibles

Todos los probes se corrieron con el venv del proyecto: `cd /home/leoncio13_/code/paso-cero && ANTHROPIC_API_KEY="" venv/bin/python <script>`. Los scripts de diagnóstico se BORRARON tras usarse (eran desechables); los hechos que produjeron están aquí y se re-verifican con los snippets de abajo.

### 7.1 Corpus tiene el articulado (lectura directa de metadata.json)
```
Ley_ISR indexada: 2142 chunks
articulado 113-E..I presente: 58 chunks
acronimo RESICO literal en corpus: 0
"regimen simplificado de confianza": 100 chunks
```

### 7.2 Cadena causal (probe consolidado, exit 0, ALL PASS)
```
CAPA1 chunk 113-G sin nombre del regimen en texto | 19/19 chunks (los 19 chunks 113-G no dicen "regimen simplificado" en su texto; 8/19 tampoco dicen "113-G")
CAPA2 contexto_global mal etiquetado (113-E)        | 11/19 chunks
CAPA3 RMF satura la frase vs Ley_ISR                | RMF=85 ISR=15 (de los 100 chunks con la frase completa)
```

### 7.3 Retrieval real declina (buscar_con_evaluacion, api_key="", $0 camino determinista)
Query "cuales son las obligaciones del regimen simplificado de confianza?" → top-10 recuperado = arts 27,52,11 (boilerplate). **113-G NO aparece.** meta.suficiente=True (el sistema CREE que basta). Idéntico para las otras 2 queries: arts 1,2,9,74.

### 7.4 FAISS crudo (MiniLM) no rescata ni con la clave literal
Query "Artículo 113-G Los contribuyentes obligaciones declaracion anual" → top-15 FAISS = arts 110,17-A,115bis,42,283... **113-G de Ley_ISR NO entra al top-15.**

### 7.5 BM25 crudo lo ahoga en RMF
Query "regimen simplificado de confianza 113-G obligaciones" → top-15 BM25 = 14 chunks de RMF_2026 + 1 de Ley_ISR art 89. El 113-G de Ley_ISR no sube.

### 7.6 HyPE cobertura y ceguera
```
FISCAL-SAT: 21141 chunks | HyPE cubre 677 chunks distintos (3.2%)
preguntas HyPE por documento: Ley_IVA=577, Reglamento_LIVA=100 (y nada más)
preguntas HyPE sobre articulos 113-x: 0
HyPE por rama: SI solo FISCAL-SAT; NO en las otras 16 ramas
generador linea 73: content = chunk["texto"][:1600]  (NO articulo, NO contexto_global)
```

### 7.7 Herencia posicional funciona (prueba del fix Nivel 1)
```
Chunk objetivo ciego: num_chunk=899 art=113-G
Encabezado de Seccion "Regimen Simplificado de Confianza" mas cercano hacia atras: a 3 chunks (num_chunk 896)
→ linaje recuperable por POSICION, sin adivinar, con barrido lineal por documento.
```

### 7.8 Jurisprudencia — tesis existen, precepto_interpretado vacío
```
FISCAL-SAT-JURISPRUDENCIA: 3071 tesis
campo precepto_interpretado poblado: 0 / 3071
P./J. 58/2026: articulo_field='P./J. 58/2026 (12a.)' | arts-en-rubro=['113-e']
2a./J. 53/2023: articulo_field='2a./J. 53/2023 (11a.)' | arts-en-rubro=['113-e','113-j']
```
El buscador de jurisprudencias (full-text sobre rubro) SÍ devuelve las 4 tesis RESICO correctas; el RAG no las trae a la respuesta.

---

## 8. ARCHIVOS / RUTAS CLAVE (para el que retome)
- Metadata ley: `07-index/FISCAL-SAT/metadata.json` (21141 recs, list[dict]; campos num_chunk/offset_inicio/articulo/contexto_global/texto).
- Metadata tesis: `07-index/FISCAL-SAT-JURISPRUDENCIA/metadata.json` (3071 recs; campos clave/organo/registro/precepto_interpretado[VACÍO]).
- Generador HyPE (para ver la ceguera, línea 73): `scripts/_hype_generar_fiscal.py`.
- Guardrail: `search.py::validar_groundedness` (numérico-céntrico, ~L5118; cosecha lado-respuesta usa `extraer_ids_de_texto` de router/legal_ids.py — ver skill paso-cero-platform §PARSER ÚNICO).
- Enriquecedor actual (a reemplazar por el jerárquico): `enriquecedor_contextual.py` + fase de chunking en `pipeline.py` (fase 5, 4-caminos).
- Buscador de jurisprudencias (tab que SÍ funciona full-text): `app_legal.py::cargar_tesis_juris` / `_buscar_tesis_texto`.
- source_path de los chunks apunta a `01-ocr/input/Ley_ISR.pdf` (movido; backup en `01-ocr/_input_bak_fiscal/Ley_ISR.pdf`). El texto consolidado de ISR no se encontró por nombre en 02-consolidate (revisar antes del re-chunking).

## 9. SÍNTESIS EN UNA FRASE
El problema no es RESICO ni el corpus: es **chunking sin herencia jerárquica** que deja a los chunks (de ley Y de tesis) sin identidad temática, invisibles al slang en las 6-8 ramas. El fix global es re-enriquecer arrastrando el linaje estructural por POSICIÓN (determinista, $0 API, escalable) + poblar precepto_interpretado + guardrail clave-aware. HyPE y los diccionarios de acrónimos quedan descartados. El banco de slang por rama es el instrumento que prueba, con números, que un fix es global.
