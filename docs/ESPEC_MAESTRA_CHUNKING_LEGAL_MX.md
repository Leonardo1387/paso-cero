# ESPECIFICACIÓN MAESTRA — Chunking + Metadata para Derecho Mexicano (Paso Cero)

Fecha inicio: 2026-08-03 · Estado: **BORRADOR / spec viva** · Costo de escribirla: $0
Origen: pregunta del dev tras FIX-B (handoff #6). "El sistema no está bien estructurado;
cada sesión aparece un bug nuevo (metadata mal integrada). Necesitamos una regla de chunks
inteligentes con headers adecuados al formato de leyes/normas/reglamentos MX, y un camino
para (a) integrar documentación nueva a un FAISS existente y (b) montar una rama nueva desde
cero — y eventualmente cruzar el resultado de 2+ FAISS (p.ej. FISCAL-SAT × CORPORATIVO) en un
solo veredicto."

Este documento es el CONTRATO. Todo chunker (viejo o nuevo) y todo FAISS debe cumplirlo. Es
la "fuente de la verdad" del esquema; los handoffs registran ejecución, esto registra el diseño.

═══════════════════════════════════════════════════════════════════════════════
## 0. POR QUÉ EXISTE (el diagnóstico que esta spec vuelve sistemático)

El bug de FIX-B (campo `articulo` congelado y arrastrado a las continuaciones, 90% COMEX /
30% FISCAL) NO fue un accidente aislado: fue el síntoma de NO tener un contrato de metadata.
El chunker `structure_aware` viejo inventó su propio comportamiento y nadie lo validó contra
la estructura real de las leyes. Sin un esquema canónico:
  - cada rama se montó con reglas distintas → metadata inconsistente entre FAISS,
  - no se puede cruzar FISCAL × CORPORATIVO (campos no comparables),
  - cada sesión "descubre" un bug que en realidad es la misma deuda: chunks sin jerarquía.

Esta spec ataca la causa raíz. Contrastar la ESTRUCTURA de los documentos raw (abajo, §1)
contra la metadata que produjo el FAISS actual es el método de auditoría $0 para hallar
dónde más está roto ANTES de gastar en re-embeddings.

═══════════════════════════════════════════════════════════════════════════════
## 1. GRAMÁTICA JERÁRQUICA DEL DOCUMENTO LEGAL MEXICANO

Leyes, reglamentos, códigos y NOMs mexicanos comparten una jerarquía anidada. El chunker
DEBE reconocerla y NUNCA partir un chunk a mitad de un nivel atómico (fracción/artículo corto).

Jerarquía canónica (de mayor a menor granularidad):

  LIBRO            → "LIBRO PRIMERO" / "LIBRO SEGUNDO"           (opcional, códigos grandes)
  TÍTULO           → "TÍTULO TERCERO" (+ nombre)                 (romanos u ordinales)
  CAPÍTULO         → "CAPÍTULO IV" / "CAPÍTULO PRIMERO"          (romanos u ordinales)
  SECCIÓN          → "Sección Segunda" / "SECCIÓN III"           (opcional)
  ARTÍCULO         → "ARTÍCULO 151", "Art. 14-B", "137 bis"      ← UNIDAD PRINCIPAL DE CITA
  FRACCIÓN         → romanos: "I.", "II.", "XІV."                ← subdivisión temática
  INCISO           → letras: "a)", "b)", "c)"
  NUMERAL/PÁRRAFO  → "1.", "2." o párrafos sin numerar
  APARTADO         → "Apartado A" / "Apartado B"                 (Constitución, algunos)

Variantes de ID de artículo que el detector DEBE normalizar a forma canónica:
  "14", "14-B", "14 Bis", "137 bis", "151-A", "5o.", "Quinto" (transitorios) →
  regla canónica: `<numero>[-<sufijo>]` en minúscula, sufijo bis/ter/quater o letra.
  (Ya implementado parcial en scripts/fix_b_repoblar_articulo.py `_norm()` — PROMOVER a
   módulo compartido `router/legal_ids.py` para que chunker y guardrail usen el MISMO parser.)

Formatos especiales que rompen la gramática simple (documentar caso por caso):
  - ANEXOS de RGCE/RMF: tablas, no articulado → usar id sintético `ANEXO<n>-s<k>` (ya se ve
    en probe COMEX C6/C8). NO forzar `articulo`; marcar `tipo_bloque="anexo_tabla"`.
  - REGLAS misceláneas (RMF): numeración "3.1.1." tipo decimal, NO "artículo".
  - TRANSITORIOS: "Primero", "Segundo"... ordinal en palabra.
  - NOMs: numerales "5.1.2", no artículos.

═══════════════════════════════════════════════════════════════════════════════
## 2. ESQUEMA CANÓNICO DE METADATA POR CHUNK (el contrato)

Todo chunk, en TODA rama, DEBE llevar estos campos. Los marcados [CROSS] deben ser
comparables entre ramas para habilitar el cruce multi-FAISS (§4).

  id                str   único global. Sugerido: "<rama>::<documento>::<num_chunk>".
  rama              str   [CROSS] COMEX / FISCAL-SAT / CORPORATIVO / LABORAL / VIAL / ...
  documento         str   [CROSS] nombre canónico del doc (ver §3 sobre duplicados LCE==...).
  num_chunk         int   orden dentro del documento (para herencia de jerarquía).
  texto             str   el contenido. NO se toca en post-proceso de metadata.
  # --- jerarquía (nuevos, hoy ausentes en chunker viejo) ---
  libro             str?  "PRIMERO" | null
  titulo            str?  "TERCERO — De los ..." | null
  capitulo          str?  "IV — ..." | null
  seccion           str?  "SEGUNDA" | null
  articulo          str   [CROSS] id canónico (§1). Campo que FIX-B repara hoy.
  fraccion          str?  romano normalizado "XIV" | null
  inciso            str?  "a" | null
  # --- clasificación / gobernanza ---
  tipo_bloque       str   "articulo" | "anexo_tabla" | "transitorio" | "regla_rmf" | "nom_numeral"
  materia           str   [CROSS] tema jurídico normalizado (p.ej. "valoracion_aduanera",
                          "deducciones_isr", "obligaciones_cfdi") — habilita cruce por TEMA.
  jerarquia_norma   str   [CROSS] "ley" | "reglamento" | "codigo" | "constitucion" |
                          "tratado" | "nom" | "regla_admin" — para pesar autoridad en el cruce.
  vigencia          str?  fecha de última reforma si se conoce (DOF).
  chunker_version   str   "structure_aware_v1" | "legal_smart_v2" — trazabilidad de deuda.

Campos [CROSS] = mínimo común denominador para federar índices. Si CORPORATIVO y FISCAL-SAT
comparten `materia`, `jerarquia_norma`, `articulo` normalizados, el router puede recuperar de
ambos y fusionar con criterio (§4).

═══════════════════════════════════════════════════════════════════════════════
## 3. HEADERS INTELIGENTES INYECTADOS EN EL TEXTO (Contextual RAG, Fase 5.3 del plan)

Además de la metadata, cada chunk lleva al INICIO del `texto` un encabezado contextual
determinista para que embedding, BM25 y Sonnet vean la jerarquía. Formato propuesto:

  [<jerarquia_norma>: <documento> | Tít.<titulo> Cap.<capitulo> | Art. <articulo> Frac. <fraccion>]
  Ejemplo: "[ley: Ley Aduanera | Tít.III Cap.IV | Art. 151 Frac. II] <texto real...>"

Esto (a) da a BM25 los términos jerárquicos, (b) da al reranker/Sonnet la ubicación exacta,
(c) permite reconstruir `articulo` desde la prosa aunque la metadata se corrompa (defensa en
profundidad — el bug de FIX-B NO habría matado citas si el header estuviera SIEMPRE presente
y bien formado). El guardrail `validar_groundedness` debe cosechar de este header canónico.

═══════════════════════════════════════════════════════════════════════════════
## 4. VISIÓN: CRUCE MULTI-FAISS (FISCAL-SAT × CORPORATIVO → un veredicto)

Lo que pidió el dev. Arquitectura objetivo (capa de FEDERACIÓN sobre los índices existentes,
NO un índice gigante único):

  1. ROUTER de materia: dada la query, decide qué ramas son relevantes (p.ej. una pregunta de
     M&A toca CORPORATIVO + FISCAL-SAT + LABORAL). Reusa la lógica determinista de
     router/autoridad_multa.py (JSON lookup, no FAISS) extendida a `materia`.
  2. RECUPERACIÓN PARALELA: correr buscar_con_evaluacion() por cada rama seleccionada con su
     propio FAISS+BM25. Cada rama devuelve top-K con metadata [CROSS] homogénea.
  3. FUSIÓN CROSS-RAMA: RRF global ponderado por `jerarquia_norma` (ley > reglamento >
     regla_admin) y por score de suficiencia por rama. Aquí el esquema canónico §2 es
     REQUISITO: sin campos comparables no se pueden mezclar rankings de dos índices.
  4. VEREDICTO ÚNICO GROUNDED: Sonnet recibe contexto multi-rama etiquetado por rama/norma y
     produce un veredicto que CRUZA (p.ej. "fiscalmente deducible SÍ [ISR 27], pero requiere
     acta de asamblea CORPORATIVO [LGSM 178]"). El guardrail valida groundedness POR rama.

CONCLUSIÓN CLAVE: el cruce multi-FAISS es IMPOSIBLE de hacer bien sin esta spec primero. El
esquema canónico §2 no es un lujo, es el prerequisito de la visión. Por eso escribirla ahora
(aunque no se re-chunkee todavía) desbloquea el futuro.

═══════════════════════════════════════════════════════════════════════════════
## 5. ESTRATEGIA POR FASES (respuesta a "¿ahora o después?")

Recomendación: **SPEC ahora ($0), re-chunk después (caro, diferido).** Fases:

  FASE 0 — SPEC (AHORA, $0, este documento):
    Escribir/afinar §1–§4. Usar §1–§2 como LENTE DE AUDITORÍA: contrastar 2-3 documentos raw
    representativos (una ley, un reglamento, un anexo RGCE) contra su metadata actual en el
    FAISS. Cada divergencia = un bug catalogado ANTES de gastar. → Esto responde la última
    pregunta del dev: SÍ, hacer el doc maestro ahora ayuda a encontrar los problemas del FAISS
    actual, porque vuelve explícito el contrato que hoy nadie verifica.

  FASE 1 — PARCHE BARATO (en curso, $0 embeddings):
    Terminar FIX-B en todas las ramas con chunker viejo (COMEX ✅, FISCAL-SAT siguiente,
    auditar el resto). Deja el sistema USABLE al ~4% mismatch sin re-embeddear. NO esperar a
    la Fase 2 para tener valor.

  FASE 2 — CHUNKER NUEVO DE REFERENCIA (cuando se monte CORPORATIVO desde cero):
    Implementar `legal_smart_v2` que cumpla §1–§3 (jerarquía completa + headers inteligentes +
    esquema §2 + chunker_version). CORPORATIVO nace como rama GOLD, la implementación de
    referencia. Es el momento natural: rama nueva = sin costo de migración.

  FASE 3 — BACK-PORT SELECTIVO (solo si el cost/benefit lo justifica):
    Re-ingestar COMEX/FISCAL con legal_smart_v2 SOLO si tras FIX-B siguen apareciendo declines
    estructurales que el parche de metadata no cubre. Hoy NO justificado (FIX-B los dejó al 4%).

  FASE 4 — FEDERACIÓN MULTI-FAISS (§4):
    Una vez ≥2 ramas comparten el esquema canónico, construir el router + fusión cross-rama +
    veredicto único. Es la visión del dev; llega sola cuando el contrato está respetado.

REGLA DE ORO: esta spec NO ordena re-embeddear nada por sí sola (respeta AGENTS.md #3/#4).
Re-chunk = decisión explícita con OK del dev, y solo en Fase 2 (rama nueva) o Fase 3 (justificado).

═══════════════════════════════════════════════════════════════════════════════
## 6. PENDIENTES / TODO de esta spec (para la sesión nueva)

  [ ] Promover `_norm()` de fix_b a `router/legal_ids.py` (parser único de IDs de artículo,
      usado por chunker + guardrail). Elimina la familia R1x de parches ad-hoc a mediano plazo.
  [ ] FASE 0 auditoría: elegir 3 docs raw (1 ley, 1 reglamento, 1 anexo) y tabular
      estructura-real vs metadata-actual. Anexar el hallazgo aquí en §7.
  [ ] Resolver duplicados de documento señalados en INVENTARIO_CORPUS_POR_FAISS.md
      (LCE == Ley_Comercio_Exterior) — el campo `documento` [CROSS] debe ser único canónico.
  [x] Definir taxonomía cerrada de `materia` por rama (habilita router §4.1 y cruce §4.3).
      → CERRADA en §6.1 abajo (HANDOFF_EVAL #9 / A3, $0). Lista congelada, versionada.
  [ ] Especificar el chunker `legal_smart_v2` a nivel de pseudocódigo antes de Fase 2.

## 7. HALLAZGOS DE AUDITORÍA (Fase 0 ejecutada 2026-08-04, $0 — solo lectura de metadata)

Método: contrastar estructura-real-del-texto vs 3 fuentes de `articulo` que HOY coexisten
en cada chunk: (a) campo plano `articulo`, (b) la línea `Articulo:` embebida en
`contexto_global`, (c) lo detectado del texto por `detectar_articulo()`. 5 docs muestra:
Ley_Aduanera, Reglamento_Ley_Aduanera, Anexo1delasRGCE (COMEX); Ley_ISR, Reglamento_CFF
(FISCAL). Herramienta: scripts/_audit_fase0.py (re-ejecutable, $0).

### H1 — FIX-B reparó el campo CRÍTICO al 100%, pero dejó un CAMPO SOMBRA roto
  - `articulo` (plano) vs detectado-en-texto = **0/N divergencias** en los 5 docs. FIX-B
    hizo su trabajo sobre el campo que Sonnet realmente ve (search.py L4131 arma el header
    `Art: reg.get('articulo')`) y que lee el guardrail. ✅
  - PERO la línea `Articulo:` dentro de `contexto_global` (campo sombra que FIX-B NO tocó)
    sigue con el bug de arrastre viejo: **86% Ley_Aduanera, 89% Regl_LA, 100% Anexo1, 31%
    Ley_ISR, 3% Regl_CFF** de divergencia contra el campo plano ya reparado.
  - IMPACTO: BAJO pero real. `contexto_global` se usa en 2 sitios, ambos bag-of-words:
    search.py L2502 (membresía de términos en evaluador de suficiencia) y L3048 (grafo de
    referencias cruzadas art→art). NO alimenta el header de Sonnet ni el veto del guardrail,
    así que NO reintroduce el bug de citas. Es RUIDO, no veneno. Deuda catalogada, no urgente.
  - FIX SUGERIDO (diferible, permit-only, $0 embeddings): extender fix_b para regenerar
    también la línea `Articulo:` de `contexto_global` desde el `articulo` ya reparado. O
    mejor: eliminarlo en legal_smart_v2 (§2) a favor del header canónico §3.

### H2 — La jerarquía §2 NO existe en el chunker viejo (deuda estructural confirmada)
  - `capitulo` lleno en **0–1 de N** chunks en los 5 docs (Ley_Aduanera 1/915, el resto 0).
  - `libro`, `titulo`, `seccion`, `inciso`, `tipo_bloque`, `materia`, `jerarquia_norma`,
    `vigencia`, `chunker_version` NO EXISTEN como campos (el esquema real tiene solo
    articulo/fraccion/capitulo de la jerarquía). Confirma §0: los chunks no tienen jerarquía.
  - `fraccion` sí se puebla decentemente (856/915, 299/348, 1790/2142) → es el único nivel
    sub-artículo que el chunker viejo capturó.
  - IMPACTO: es exactamente la deuda que hace imposible el cruce multi-FAISS §4. Se salda en
    Fase 2 (legal_smart_v2), no con parche.

### H3 — Metadata de gobernanza CONTAMINADA con etiquetas vial (bug transversal nuevo)
  - `tags` = `['reglamento', 'transito']` LITERALMENTE en el 100% de chunks COMEX y FISCAL,
    incluyendo Ley del ISR y Ley Aduanera. Etiquetas del dominio vial copiadas a todas las
    ramas por el chunker viejo. `tags_contextuales` = `[]` (vacío) en todos.
  - `tipo_documento` sin sentido: Ley_Aduanera→'multa', Ley_ISR/Regl_CFF→'formato',
    Anexo1→'formato'. No corresponde a `jerarquia_norma` §2 (ley/reglamento/anexo).
  - IMPACTO: BAJO hoy (no se filtra por estos campos en el retrieval de rama escudo), pero
    envenenaría cualquier router por `materia`/`tipo` del §4. Se corrige en legal_smart_v2.

### H4 — Anexos: el campo plano `articulo` es SPURIO, el sombra es más correcto
  - Anexo1delasRGCE: 1919/2022 chunks sin encabezado de artículo (correcto: son tablas), pero
    el campo plano `articulo` está forzado a números ('31', '131'…) heredados del arrastre.
    El `contexto_global` sombra, irónicamente, guarda el ID sintético correcto
    ('ANEXO1DELASRGC-preambulo', 'ANEXO1DELASRGC-s1') que coincide con §1 (id sintético
    `ANEXO<n>-s<k>`). El guardrail R1f ya normaliza ese prefijo (search.py L4911) → matchea.
  - IMPACTO: BAJO (R1f cubre el matching). Pero confirma §1: anexos necesitan
    `tipo_bloque="anexo_tabla"` y NO forzar `articulo`. Pendiente para legal_smart_v2.

### VEREDICTO DE LA AUDITORÍA (responde la pregunta del dev)
  - FIX-B fue el fix CORRECTO para el bug que estaba matando citas (H1: campo crítico 0%
    divergencia). NO era un parche ciego: atacó el campo exacto que ve Sonnet + guardrail.
  - Re-chunkear COMEX/FISCAL AHORA NO se justifica por H1 (ya resuelto). Los hallazgos
    residuales (H2/H3/H4) son deuda estructural REAL pero de impacto BAJO en la ruta de
    respuesta actual — ninguno reintroduce el bug de citas. Se saldan naturalmente en Fase 2
    (legal_smart_v2 sobre CORPORATIVO), no con más parches sobre el índice actual.
  - CONCLUSIÓN: la estrategia "SPEC ahora, re-chunk en Fase 2" se CONFIRMA con evidencia. La
    auditoría $0 encontró 4 clases de deuda ANTES de gastar un peso en re-embeddings, que es
    exactamente para lo que la SPEC §0 existe. Re-chunk = decisión explícita del dev, no
    forzada por estos hallazgos.

### TODO §6 cerrados en esta sesión
  [x] `_norm()` promovido a `router/legal_ids.py` — parser único (normalizar_id_articulo +
      formas_comparables permit-only). Autotest verde; paridad PERFECTA vs lógica vieja sobre
      5,118 IDs reales del corpus. fix_b ya delega en él. search.py guardrail: cableado
      PROPUESTO (pendiente OK — toca código compartido → gate harness vial).
  [x] FASE 0 auditoría 3+ docs raw vs metadata → H1–H4 arriba.

### 6.1. TAXONOMÍA CERRADA DE `materia` (CONGELADA — HANDOFF_EVAL #9 / A3)

Contrato de valores permitidos para el campo `materia` [CROSS] por rama. Esta lista es
CERRADA: legal_smart_v2 (Sprint B) y el router de materia (§4.1, JSON determinista tipo
autoridad_multa.py) SOLO pueden poblar/filtrar con estos valores. Ampliar la lista es un
cambio versionado de esta spec (subir taxonomia_version), NO una decisión ad-hoc del chunker.
Valores en snake_case ASCII, sin acentos (claves estables para JSON lookup y filtros FAISS).

  taxonomia_version: 1  (2026-08-04)

  COMEX (14):
    valoracion_aduanera | clasificacion_arancelaria | importacion_temporal |
    exportacion_definitiva | deposito_fiscal | carta_porte | immex |
    reglas_origen | pedimento | embargo_precautorio | agente_aduanal |
    cfdi_comercio_exterior | transporte_multimodal | certificado_origen

  FISCAL-SAT (16):
    isr_personas_morales | isr_personas_fisicas | isr_retenciones |
    ieps | iva_tasa_general | iva_tasa_cero | iva_exento |
    cfdi_general | complementos_cfdi | obligaciones_contables |
    deducciones | ingresos_acumulables | devolucion_saldo_favor |
    lfd | antilavado | sat_competencia

  LABORAL (12) — reservada para rama futura, aún no indexada:
    contrato_individual | contrato_colectivo | jornada | salario |
    prestaciones | imss_cuotas | infonavit | capacitacion |
    seguridad_social | huelga | rescision | liquidacion

  VIAL (7) — YA gobernada por el router vial; NO re-etiquetar chunks viales:
    infraccion_transito | alcoholemia | velocidad | estacionamiento |
    corralon | licencia_conducir | seguro_obligatorio

  TRANSVERSAL (7) — aplicable a cualquier rama (segunda materia opcional):
    derechos_humanos | garantias_audiencia | impugnacion | recurso_revision |
    nulidad | prescripcion | caducidad

Reglas de uso:
  - `materia` es de valor único obligatorio por chunk (la materia dominante de la rama).
  - Una segunda etiqueta TRANSVERSAL puede ir en `sub_materia` (§3.3 ANALISIS) cuando aplica
    (p.ej. un artículo COMEX sobre `embargo_precautorio` que además concede `garantias_audiencia`).
  - Un valor fuera de esta lista es un ERROR de chunking (quality gate Fase 6.1): rechazar,
    no inventar. Si el corpus exige un valor nuevo → subir taxonomia_version aquí primero.
  - VIAL no se re-etiqueta desde este contrato: su gobierno es el router vial existente.

Origen: primera versión bosquejada en docs/ANALISIS_ESTRATEGICO_RAG_2026-08-04.md §3.4;
aquí se CONGELA como contrato de la spec. Habilita router §4.1 (filtrado por materia) y el
cruce multi-índice §4.3 sin re-embeddear (el campo se puebla en metadata en Sprint B).
