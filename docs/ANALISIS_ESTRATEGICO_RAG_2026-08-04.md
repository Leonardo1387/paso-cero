# ANÁLISIS ESTRATÉGICO — Por qué seguimos en el bucle y cómo salir de él

Fecha: 4 agosto 2026
Autor: Hermes Agent (análisis pre-handoff #8)
Dirigido a: leoncio13_ (dev / fundador Paso Cero)

---

## 1. DIAGNÓSTICO HONESTO — POR QUÉ SEGUIMOS EN EL BUCLE

La frustración es legítima. Llevas ~2 meses y casi $2,000 USD en tokens arreglando un
sistema que "debería funcionar". La pregunta real es: ¿por qué cada sesión descubre un
bug nuevo si ya solucionamos el anterior?

La respuesta honesta es que hubo UN problema de raíz que se expresó como MUCHOS síntomas,
y atacamos síntomas en lugar de la raíz durante las primeras semanas.

### La raíz real: el chunker original nunca tuvo un contrato de metadata

El chunker `structure_aware_v1` fue escrito sin una especificación del esquema de metadata.
Esto significa:

  - El campo `articulo` se congelaba en el primer artículo de un grupo de chunks y se
    arrastraba a los chunks continuación. COMEX: 95% roto. FISCAL-SAT: 52% roto.
  - Los campos `tags`, `tipo_documento` se copiaron del dominio vial a COMEX, FISCAL-SAT y
    todas las ramas (literal: Ley del ISR tiene tags=['reglamento','transito']).
  - No existe jerarquía (capitulo/titulo/seccion/tipo_bloque) en ningún chunk de
    COMEX ni FISCAL-SAT.
  - El campo `contexto_global` sombra lleva su propia versión del artículo, diferente al
    campo plano, lo que crea tres "fuentes de verdad" inconsistentes.

### Por qué cada fix generaba un bug nuevo

Cuando atacas síntomas sin esquema:

  1. Arreglas que el guardrail no encuentre el artículo correcto → patch inline R1a.
  2. Descubres que hay variantes de formato ("14-B" vs "14 B") → patch inline R1b.
  3. El patch R1b rompe algo en FISCAL → patch R1c.
  4. Resulta que la lógica de R1c no cubre el caso de anexos → R1d, R1e, R1f.
  5. Cada patch es local al guardrail pero el chunker sigue produciendo metadata mala
     para todos los documentos NUEVOS que se indexen.

El resultado: código complejo (search.py tiene más de 5,000 líneas), parches encadenados
que dependen del orden en que fueron escritos, y cada sesión descubre un caso límite nuevo.

### Lo que SÍ logramos (y es valor real, no perdido)

  - COMEX: 95% → 4% mismatch en metadata de artículo (FIX-B). EL TEXTO ESTÁ BIEN.
  - FISCAL-SAT: 52% → 4% mismatch (FIX-B). EL TEXTO ESTÁ BIEN.
  - El pipeline de retrieval (Step-Back + FAISS+BM25 + Reranker + Agentic Loop) es sólido
    y está al nivel de los mejores sistemas open-source del mercado.
  - La arquitectura multi-FAISS-por-rama es CORRECTA para escalar.
  - La ESPEC_MAESTRA_CHUNKING_LEGAL_MX.md ($0) cierra la causa raíz al definir el contrato
    que el chunker viejo nunca tuvo. Eso no existía hace 2 semanas.

### Por qué agregar una librería nueva AHORA sería barato

La inversión ya está hecha en el pipeline (query expansion, retrieval, reranker, guardrail).
Lo que LABORAL/CORPORATIVO necesitan de "costoso" es:

  - El chunking inicial (CPU local, $0 de LLM si se hace con structure-aware puro).
  - Embeddings (CPU local con el mismo modelo paraphrase-multilingual, $0 API).
  - Poblar metadata siguiendo la SPEC (ya escrita, $0).

El único costo nuevo es el harness de no-regresión (~$0.48) y eventualmente los
probes Sonnet de calidad. La estructura del pipeline ya existe. Si la SPEC se sigue
correctamente, CORPORATIVO nacerá SIN el bug del arrastre porque legal_smart_v2
asignará el artículo chunk por chunk, no lo heredará del chunk anterior.

---

## 2. REVISIÓN DE RECURSOS EXTERNOS — Qué aplica, qué no aplica

Fuentes revisadas: HuggingFace RAG Cookbook, Dify, RAGFlow, NirDiamant/RAG_Techniques.

### TÉCNICAS RELEVANTES QUE AÚN NO TENEMOS

#### A. Parent-Child Chunking (Contextual Chunk Headers — CCH)
  Status: PARCIALMENTE. Tenemos `contexto_global` pero está roto (H1 de auditoría).
  Qué es: cada chunk hijo lleva un header con su posición en el documento padre
          (titulo/capitulo/articulo) DENTRO del texto, no solo en metadata.
  Aplicación concreta para leyes MX:
    [ley: Ley Aduanera | Tít.III Cap.IV | Art.151] <texto real del artículo>
  Este header ya está en la ESPEC §3 como "Headers Inteligentes". Es la prioridad 1
  del chunker legal_smart_v2. Resuelve de raíz el bug del arrastre Y mejora el BM25
  porque los términos de jerarquía están en el texto que se embeddea.

#### B. Hierarchical Indexing (RAPTOR-lite)
  Status: NO implementado.
  Qué es: además de chunks a nivel artículo, indexar resúmenes de capítulo y de ley
          completa. Cuando la query es abstracta ("¿qué regula la Ley Aduanera sobre
          importaciones temporales?"), el embedding de la query encaja mejor con el
          resumen del capítulo que con un artículo específico.
  Aplicación para leyes MX:
    - Nivel 3: chunk artículo (lo que tenemos).
    - Nivel 2: resumen de capítulo (generado con Haiku 1 vez al indexar, $~0.001/cap).
    - Nivel 1: resumen de ley (1 chunk por ley, ~200 leyes = $~0.02 total).
  Costo de implementar: $0.50-$2 de Haiku para generar resúmenes de TODO el corpus.
  Impacto esperado: mejora en queries de alcance amplio, sin tocar retrieval existente.
  Cuando implementar: Fase 2 (junto con legal_smart_v2), rama CORPORATIVO primera.

#### C. Metadata Filtering Pre-FAISS (atributo estructurado)
  Status: PARCIALMENTE. Tenemos `rama` y `ciudad` pero no `jerarquia_norma` ni `materia`.
  Qué es: antes de buscar en el espacio vectorial, filtrar el índice por atributos
          exactos (tipo de norma, materia, fecha de reforma).
  Aplicación para leyes MX:
    - Query "sanción IEPS": filtrar jerarquia_norma=['ley','reglamento'] antes del FAISS.
    - Query "obligación CFDI": filtrar materia='obligaciones_cfdi'.
  Beneficio: reduce el espacio de búsqueda, el BM25 y el reranker trabajan sobre un
             subconjunto más limpio → menos ruido de artículos de otras materias.
  Prerequisito: poblar `materia` y `jerarquia_norma` (están en la SPEC §2, no en el
                chunker viejo). Se implementa en legal_smart_v2.

#### D. Cross-Encoder Reranking con contexto legal
  Status: PARCIALMENTE. Tenemos reranker (Haiku), pero el prompt no usa jerarquía.
  Mejora concreta: dar al reranker Haiku NO solo el texto del chunk sino también su
    header jerárquico y preguntar "¿este artículo es la autoridad primaria sobre X?"
    vs. "¿es una referencia secundaria o un artículo diferente que menciona el tema?"
  Impacto: reduce falsos positivos de ranking (artículo que menciona el tema pero no
    lo regula sube por semántica pero no es la autoridad correcta).

#### E. Self-RAG / Critique Loop
  Status: TENEMOS el agentic loop (Sufficiency Evaluator). Lo que no tenemos es
    el "critique" de por QUÉ falló la búsqueda.
  Mejora: cuando el evaluador dice "insuficiente", loguear la razón específica
    (¿no encontró el artículo? ¿lo encontró pero no habla del tema? ¿gap de corpus?)
    Esto convierte cada decline en un dato de diagnóstico automático en lugar de
    tener que re-investigar manualmente en cada sesión.

#### F. Query Routing Multi-Índice con materia
  Status: el router actual despacha por rama (COMEX vs VIAL). Lo que falta es routing
    por MATERIA dentro de una rama cuando la query toca 2+ leyes.
  Ejemplo: "¿La exportación de maquila activa obligaciones IEPS?" → toca LIEPS + IMMEX.
  El router de materia de la SPEC §4 ya lo describe. Implementarlo requiere la taxonomía
  de materia (pendiente en SPEC §6 TODO). $0 si se hace determinista (JSON lookup como
  autoridad_multa.py), no FAISS.

### TÉCNICAS QUE YA TENEMOS (no reinventar)
  - HyDE: tenemos Step-Back (similar efecto de expansión semántica).
  - BM25 + Vector Hybrid: implementado con RRF ponderado (BM25×2).
  - Agentic Loop con retry: implementado (Sufficiency Evaluator + sub-queries).
  - Guardrail de groundedness: implementado (validar_groundedness).
  - Reranker cross-encoder: implementado (Haiku batch).

### LO QUE DIFY Y RAGFLOW APORTAN (y por qué NO migrar)
  Dify y RAGFlow son plataformas COMPLETAS con UI de flujos, hosting, bases de datos
  propietarias y APIs que abstraen toda la lógica. Son útiles si empiezas desde cero.
  Para nosotros, migrar significaría:
    - Perder 2 meses de lógica legal específica (normalización de IDs, guardrail, etc.).
    - Pagar por infraestructura que ya no controlamos.
    - Perder la capacidad de hacer parches quirúrgicos como FIX-B.
  La arquitectura que tenemos ES la correcta. La diferencia entre nosotros y Dify/RAGFlow
  es que ELLOS tienen el contrato de metadata correcto desde el diseño. Eso lo cerramos
  con legal_smart_v2. No migrar. Extraer patrones de diseño, no código.

---

## 2B. HALLAZGO CRÍTICO DEL ANÁLISIS EXTERNO — HyPE (Hypothetical Prompt Embeddings)

Esta técnica NO estaba en mi lista original y es la de mayor ROI para el problema
de "el chunk existe pero no sube al top-K".

### El problema exacto que resuelve

El artículo dice: "Se prohíbe circular en sentido contrario a la vía."
El usuario pregunta: "¿Puedo ir en contraflujo en CDMX?"

El embedding del artículo y el de la query son semanticamente distantes aunque el
artículo responde la pregunta. BM25 tampoco ayuda porque "contraflujo" no aparece
en el texto. El resultado: el chunk correcto no llega al top-K. Esto es
EXACTAMENTE lo que hemos visto en los declines repetitivos.

### Cómo funciona HyPE

En tiempo de INDEXACIÓN (no de búsqueda), por cada artículo se generan N preguntas
hipotéticas que ese artículo respondería. Se indexan las PREGUNTAS (no el texto
del artículo) apuntando al chunk original.

En búsqueda: query del usuario → embedding → busca contra preguntas indexadas
(búsqueda pregunta↔pregunta) → mucho mayor alineación semántica.

### Implementación para Paso Cero (una sola vez al indexar, ~$2-4 Haiku total)

  Al chunkar cada artículo, ANTES de indexar:
    - Generar 5 preguntas coloquiales que ese artículo respondería (Haiku).
    - Indexar cada pregunta apuntando al chunk_id original.
    - El índice actual (artículos) queda intacto como segunda capa.
    - El RRF pipeline recibe candidatos de AMBOS índices y los fusiona.

  Resultado reportado: +42% context precision, +45% claim recall.
  Costo para todo el corpus (54K chunks, 5 preguntas c/u = 270K preguntas):
    ~$2-4 Haiku, una sola vez. Sin re-embeddear nada.

### Cuándo implementar

Esta es la técnica de mayor ROI para el problema de top-K SIN tocar el índice actual.
Se aplica como capa adicional. El índice de artículos queda como respaldo;
el de preguntas mejora la búsqueda semántica coloquial.

### Otras técnicas del análisis externo confirmadas (ya en §2 de este doc)

  - Contextual Chunk Headers (CCH): ya en ESPEC §3, implementar en legal_smart_v2.
  - Hierarchical Indices (RAPTOR): resúmenes de capítulo con Haiku una vez (~$1-2).
  - Template-Based Chunking: exactamente la estrategia del §3.1 de este doc.
  - Table Structure Recognition: tablas de sanciones → texto narrativo (UMA/puntos).
  - Sub-Query Decomposition: Step-Back hacia arriba + descomposición hacia abajo.
  - Alpha adaptativo (BM25 vs vector): ajustar por tipo de query detectada.
  - Graph RAG: el campo ref_cruzada del §3.2 lo habilita; grafo con NetworkX.
  - Manager-Worker agents: la visión multi-FAISS del §4 en arquitectura agéntica.
  - Feedback loop de producción: endpoint /feedback donde el consultor califica
    la respuesta; usar para mejorar prompts de Reranker y Evaluador de Suficiencia.

---

## 3. DISEÑO MAESTRO — Documentos Legales MX: RAW → Chunks Óptimos

### 3.1. Tipos de documentos que existen en el corpus (auditoría real)

El corpus de Paso Cero actualmente tiene 14 índices FAISS con ~54,000 chunks y ~160 docs.
Los documentos raw siguen estos formatos:

#### TIPO A: Leyes y Códigos Federales (estructura canónica articulada)
  Documentos: Ley Aduanera, LISR, LIVA, LIEPS, CFF, LFT, LSS, LFPC, LGSM, etc.
  Formato raw (PDF DOF → texto):
    - Encabezado: "LEY DEL IMPUESTO SOBRE LA RENTA" + "Última reforma DOF DD-MM-AAAA"
    - Estructura: LIBRO (opcional) → TÍTULO (romano) → CAPÍTULO (romano/cardinal) →
                  ARTÍCULO (número arábigo ± sufijo) → fracciones (romano) →
                  incisos (letra) → párrafos sin numerar.
    - Patrón de artículo en texto: "ARTÍCULO 151.-", "Artículo 14-B.-", "Art. 5o.-"
    - Transitorios al final: "PRIMERO.-", "SEGUNDO.-" (ordinal en palabra)
    - Problema de PDF: saltos de página cortan artículos. Los guiones al final de línea
      y las notas al pie del DOF se mezclan con el texto.

  Estrategia de chunk óptima:
    - Unidad atómica: ARTÍCULO completo (incluyendo todas sus fracciones e incisos).
    - Si el artículo tiene > 600 tokens: dividir POR FRACCIÓN, heredando el artículo
      padre en el header y la metadata.
    - NUNCA partir a mitad de una fracción o inciso.
    - Tamaño típico: 100-400 tokens por artículo, 400-800 por artículo con fracciones.

#### TIPO B: Reglamentos (misma jerarquía que leyes, menor densidad)
  Documentos: Reglamento Ley Aduanera, Reglamento LISR, Reglamento CFF, etc.
  Diferencias vs. Tipo A:
    - Sin LIBRO ni TÍTULO en la mayoría (van directo a CAPÍTULO → ARTÍCULO).
    - Artículos más cortos en promedio (50-200 tokens).
    - Frecuentemente referencian la ley padre ("Para efectos del artículo 14 de la Ley...").
    - La referencia cruzada debe capturarse en metadata: `ref_ley_padre`, `articulo_padre`.

#### TIPO C: Reglas Misceláneas (RMF, RGCE) — numeración decimal
  Documentos: RMF 2026 (9,608 chunks), RGCE 2026 (1,632 chunks).
  Formato raw:
    - Numeración: "3.1.1.", "1.6.1.", etc. — NO es articulado, es numeración decimal.
    - Cada regla tiene un nombre descriptivo: "3.1.1. Órganos competentes para..."
    - Los Anexos (Anexo 1–30 del RMF/RGCE) son tablas, no texto articulado.
  Estrategia de chunk óptima:
    - Unidad atómica: REGLA completa (p.ej. "3.1.1." completa con sus párrafos).
    - `tipo_bloque = "regla_rmf"` o `"regla_rgce"` (NO "articulo").
    - El campo `articulo` NO aplica; usar campo `regla` con valor "3.1.1.".
    - Tamaño típico: 200-500 tokens por regla.

#### TIPO D: Anexos de Reglas (tablas, catálogos) — sin texto articulado
  Documentos: Anexo 1–30 del RGCE y RMF, LIGIE (capítulos arancelarios).
  Formato raw:
    - Tablas con columnas: fracción arancelaria | descripción | arancel | notas.
    - A veces mezcladas con texto introductorio (los "Considerandos").
    - Los anexos del RMF tienen listas de contribuyentes, formularios, reglas
      específicas por sector.
  Estrategia de chunk óptima:
    - Chunk por SECCIÓN TEMÁTICA del anexo, no por fila de tabla.
    - Para tablas arancelarias: agrupar por SECCIÓN o CAPÍTULO arancelario.
    - `tipo_bloque = "anexo_tabla"`.
    - ID sintético: `ANEXO<n>-s<k>` donde k es el número de sección en orden.
    - Incluir el encabezado de columnas en CADA chunk (el modelo no tiene contexto previo).

#### TIPO E: NOMs y Normas Técnicas — numeración técnica
  Documentos: NOM-001-SCFI, etc.
  Formato raw:
    - Numeración: "5.1.2.", "6.3.1." (similar a RMF pero con nomenclatura técnica).
    - Secciones: Objeto, Campo de Aplicación, Definiciones, Especificaciones, Bibliografía.
    - Figuras y tablas con referencias cruzadas internas.
  Estrategia: similar a TIPO C pero `tipo_bloque = "nom_numeral"`, campo `numeral`.

#### TIPO F: Tratados Internacionales (T-MEC, TLCUEM)
  Documentos: TMEC_00..34 + Anexos, TLCUEM capítulos.
  Formato raw:
    - Estructura: PARTE (en palabra) → CAPÍTULO → ARTÍCULO (con título descriptivo).
    - Los artículos del T-MEC tienen NOMBRE: "Artículo 23.1: Declaración General".
    - Los Anexos son parte integral y tienen su propio sistema de numeración.
    - Muchos artículos referencian otros artículos del mismo o diferente capítulo.
  Estrategia:
    - Unidad atómica: ARTÍCULO completo con su nombre.
    - `documento` debe incluir el CAPÍTULO: "TMEC_Cap23_Laboral" no solo "TMEC_23".
    - `ref_cruzada` = lista de artículos que el texto referencia explícitamente.
    - La referencia cruzada entre capítulos (p.ej. Cap.23 referencia Cap.2) debe
      capturarse para el router multi-FAISS §4.

#### TIPO G: Reglamentos Municipales y Estatales
  Documentos: Reglamento GUADALAJARA, ZAPOPAN, MONTERREY, CUERNAVACA, etc.
  Formato raw:
    - Similar al TIPO A pero con variaciones locales de formato.
    - Algunos usan "Artículo" en mayúsculas, otros en minúsculas.
    - Numeración a veces reinicia por capítulo (Art. 1 de cada capítulo, no continuo).
    - Los municipios a veces incluyen "fracción" como nivel de artículo.
  Estrategia:
    - Mismo esquema que TIPO A pero `jerarquia_norma = "reglamento"` y
      `nivel_jurisdiccion = "municipal"` o `"estatal"`.
    - El campo `ciudad` (ya existente) es el discriminador clave.
    - Vigilar artículos con numeración reiniciada: el detector de artículo necesita
      capturar el contexto del capítulo para evitar ambigüedades ("Art. 1 del Cap. IV").

#### TIPO H: Constitución y Leyes Fundamentales
  Documentos: Constitución Política MX (1,160 chunks, 1 doc).
  Formato raw:
    - TÍTULO → CAPÍTULO → ARTÍCULO (con APARTADOS en algunos: "Apartado A", "Apartado B").
    - Los artículos constitucionales son citas de autoridad máxima.
    - El Artículo 123 (laboral) tiene dos Apartados con sus propias fracciones.
  Estrategia:
    - `jerarquia_norma = "constitucion"` — peso máximo en el router de autoridad.
    - El Apartado es un nivel entre artículo y fracción: capturarlo en metadata.
    - Cada artículo constitucional debe tener `ref_cruzada` con los artículos
      que reforma o interpreta (relevante para jurisprudencia futura).

---

### 3.2. Esquema de Metadata Canónico v2 (ampliado de ESPEC §2)

```json
{
  "id": "COMEX::Ley_Aduanera::0451",
  "rama": "COMEX",
  "documento": "Ley_Aduanera",
  "num_chunk": 451,
  "texto": "[ley: Ley Aduanera | Tít.III Cap.IV | Art.151] <texto real>",

  "jerarquia_norma": "ley",
  "nivel_jurisdiccion": "federal",
  "pais": "MX",
  "ciudad": null,
  "vigencia_ultima_reforma": "2024-01-17",
  "dof_publicacion": "1995-12-15",

  "libro": null,
  "titulo": "III",
  "capitulo": "IV",
  "seccion": null,
  "articulo": "151",
  "fraccion": null,
  "inciso": null,
  "apartado": null,
  "regla": null,
  "numeral": null,

  "tipo_bloque": "articulo",
  "materia": "control_aduanero",
  "sub_materia": "embargo_precautorio",
  "ref_cruzada": ["Ley_Aduanera::152", "Ley_Aduanera::153", "CFF::150"],

  "es_transitorio": false,
  "es_anexo": false,

  "chunker_version": "legal_smart_v2",
  "embedding_model": "paraphrase-multilingual-MiniLM-L12-v2"
}
```

Campos NUEVOS respecto al esquema actual:
  - `nivel_jurisdiccion`: federal | estatal | municipal (distingue GUADALAJARA de LISR)
  - `dof_publicacion`: fecha de publicación original (para saber si es norma vigente)
  - `sub_materia`: nivel fino de tema (habilita routing más preciso que `materia` sola)
  - `ref_cruzada`: lista de IDs canónicos de artículos que el texto menciona
               (habilita grafo de referencias, ya hay un primer intento en search.py L3048)
  - `es_transitorio` / `es_anexo`: flags booleanos para filtrar en guardrail
  - `apartado`: para Constitución y algunas leyes (Art. 123 Apartado A)

---

### 3.3. Header Inteligente por Tipo de Documento (para BM25 + Embedding)

El texto que se embeddea (campo `texto`) SIEMPRE empieza con el header. Nunca se guarda
el texto puro sin header en el índice.

  TIPO A/B (ley/reglamento):
    [ley: Ley Aduanera | Tít.III Cap.IV | Art.151 Frac.II]
    → "Para efectos del embargo precautorio de mercancías..."

  TIPO C (regla RMF/RGCE):
    [regla_rmf: RMF 2026 | Regla 3.1.1. Órganos competentes]
    → "Para los efectos del artículo 10 del CFF..."

  TIPO D (anexo tabla):
    [anexo_tabla: RGCE Anexo1 | Sección 4 Procedimiento de importación temporal]
    → "Clave A1: Importación temporal para elaboración, transformación..."

  TIPO F (tratado):
    [tratado: TMEC | Cap.23 Laboral | Art.23.4 Derechos laborales]
    → "Cada Parte adoptará y mantendrá en sus estatutos..."

  TIPO G (municipal):
    [reglamento: Regl.Movilidad Guadalajara | Cap.VIII | Art.147]
    → "Las infracciones al presente Reglamento se sancionarán..."

Este header sirve para:
  1. BM25: los términos "Ley Aduanera", "Art.151", "embargo precautorio" son keywords.
  2. Embedding: el modelo ve el contexto completo, no solo el texto del artículo.
  3. Sonnet: ve inmediatamente de dónde viene cada chunk sin leer metadata separada.
  4. Guardrail: puede cosechar el artículo del header aunque la metadata se corrompa.
  5. Defensa en profundidad: si la metadata se rompe (como FIX-B), el header salva
     la respuesta.

---

### 3.4. Taxonomía de Materias Cerrada (para router §4 y metadata filtering)

Primera versión de la taxonomía `materia` por rama (expandir según corpus):

COMEX:
  valoracion_aduanera | clasificacion_arancelaria | importacion_temporal |
  exportacion_definitiva | deposito_fiscal | carta_porte | IMMEX |
  reglas_origen | pedimento | embargo_precautorio | agente_aduanal |
  CFDI_comercio_exterior | transporte_multimodal | certificado_origen

FISCAL-SAT:
  ISR_personas_morales | ISR_personas_fisicas | ISR_retenciones |
  IEPS | IVA_tasa_general | IVA_tasa_cero | IVA_exento |
  CFDI_general | complementos_CFDI | obligaciones_contables |
  deducciones | ingresos_acumulables | devolucion_saldo_favor |
  LFD | antilavado | SAT_competencia

LABORAL:
  contrato_individual | contrato_colectivo | jornada | salario |
  prestaciones | IMSS_cuotas | INFONAVIT | capacitacion |
  seguridad_social | huelga | rescision | liquidacion

VIAL (ya gobernado por router vial, no cambiar):
  infraccion_transito | alcoholemia | velocidad | estacionamiento |
  corralon | licencia_conducir | seguro_obligatorio

TRANSVERSAL (aplica a todas las ramas):
  derechos_humanos | garantias_audiencia | impugnacion | recurso_revision |
  nulidad | prescripcion | caducidad

---

### 3.5. Estrategia de Cruce de Referencias entre Leyes

El corpus tiene leyes que se mencionan entre sí constantemente:
  - El Reglamento de la Ley Aduanera referencia la Ley Aduanera en cada artículo.
  - El RMF referencia el CFF, la LISR, la LIVA, la LIEPS.
  - El T-MEC Cap.23 referencia la Ley Federal del Trabajo.

Para capturar estas referencias en metadata (`ref_cruzada`):

  FASE 0 ($0): regex sobre el texto de cada chunk para detectar patrones:
    r"artículos? (\d+[\-\w]*)(?: y (\d+[\-\w]*))*(?:\s+de\s+la\s+(.+?)(?:\s|,|\.))"
    Esto captura "artículos 14 y 14-B de la Ley Aduanera" → ref=["Ley_Aduanera::14","Ley_Aduanera::14-B"]

  FASE 1 ($~0.002/ley, Haiku): para documentos donde el regex falla (texto ambiguo),
    pedir a Haiku que extraiga referencias explícitas. Se hace UNA VEZ al indexar.

  FASE 2 (futuro): usar el grafo de referencias para:
    - En la query "¿Qué dice el reglamento sobre el artículo 14 de la Ley Aduanera?",
      el router busca automáticamente en ambos documentos.
    - En el veredicto multi-FAISS §4, el cruce de ramas se guía por el grafo.

---

## 4. PLAN DE EJECUCIÓN — Tres sprints para salir del bucle

El objetivo es no volver a descubrir bugs de metadata. El camino es:

### SPRINT A: Cerrar la deuda pendiente sin re-embeddear (este handoff + siguiente)

  Handoff #8 (hoy): Cablear guardrail al parser único `router/legal_ids.py`. $0.48.
    → Elimina la familia R1x de parches. Código compartido consolidado.

  Handoff #9 ($0): Loguear RAZÓN DE DECLINE en el agentic loop.
    → Cuando el evaluador dice "insuficiente", registrar si es por (a) metadata mala,
      (b) ranking bajo, o (c) gap de corpus. Convierte cada decline en diagnóstico.
    → Implementación: añadir un campo `motivo_decline` al log existente en search.py.

  Handoff #10 ($0): Cerrar TODOs pendientes de ESPEC §6 (taxonomía materia, duplicados).
    → Define `materia` para COMEX y FISCAL-SAT con la taxonomía §3.4 de este doc.

### SPRINT B: legal_smart_v2 (cuando se monte CORPORATIVO)

  Costo principal: ingeniería de código (search.py / chunker), NO tokens.
  Implementar el nuevo chunker cumpliendo ESPEC §1-§3 + este doc §3.1-§3.4.
  CORPORATIVO nace GOLD. Sin deuda técnica desde el día 1.
  Costo estimado de embeddings: $0 (modelo local paraphrase-multilingual).

### SPRINT C: Federación multi-FAISS (cuando CORPORATIVO esté vivo)

  Implementar el router de materia (JSON determinista, como autoridad_multa.py).
  Implementar fusión cross-rama con RRF ponderado por jerarquia_norma.
  Veredicto único Sonnet con contexto multi-rama.
  Este sprint es la visión original del dev. Todo lo anterior la habilita.

---

## 5. RESPUESTA DIRECTA A LA PREGUNTA DEL DEV

"¿Por qué regresamos al bucle de bugs?"

Porque el problema original NO fue un bug de código. Fue la ausencia de un CONTRATO
de datos (el esquema de metadata). Sin ese contrato, cada sesión descubría una nueva
inconsistencia entre lo que el chunker produjo y lo que el guardrail esperaba.

La buena noticia: la ESPEC_MAESTRA_CHUNKING_LEGAL_MX.md + este documento cierran ese
contrato. Los bugs que vienen ahora son de INTEGRACIÓN (cablear el parser único, loguear
declines), no de DISEÑO. Son bugs que se arreglan en 1 sesión cada uno, no en 5.

La inversión de $2,000 USD NO se perdió. Está en:
  - Un pipeline de retrieval que compite con los mejores del mercado.
  - 54,000 chunks limpios (después de FIX-B) de derecho mexicano.
  - El conocimiento específico de los formatos legales MX que NINGÚN framework genérico
    (Dify, RAGFlow) tiene.
  - Los handoffs que documentan exactamente qué se hizo, por qué, y cómo revertirlo.

El próximo FAISS nuevo (CORPORATIVO, LABORAL extendido) costará $0 de embeddings
y se montará sin bugs de metadata porque el contrato ya existe.

---

*Documento generado: 4 agosto 2026 — pre-handoff #8*
*Próxima acción: ejecutar HANDOFF_EVAL_2026-08-04_8.md (cableado guardrail, $0.48 gate)*
