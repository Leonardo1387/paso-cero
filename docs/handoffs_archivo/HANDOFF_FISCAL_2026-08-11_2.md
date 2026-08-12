# HANDOFF FISCAL — DIAGNÓSTICO DE RANKING $0 CERRADO: SON DOS BUGS DISTINTOS

Fecha: 2026-08-11 (continuación)
Track: RETRIEVAL escudo · rama FISCAL-SAT
Precede a: FIX #28 (traducción) + FIX #29 (enriquecimiento RESICO). LABORAL sigue BLOQUEADO.
Regla dura AGENTS.md #6: evidencia verbatim embebida abajo. TODO fue $0 (api_key='').

═══════════════════════════════════════════════════════════════════════════════
## 0. TL;DR — EL "RANKING ROTO" SON DOS CAUSAS INDEPENDIENTES, YA LOCALIZADAS
═══════════════════════════════════════════════════════════════════════════════

Corrí `scripts/_diag_ranking_fiscal.py` + 2 probes de aislamiento, TODO $0. El
hallazgo clave del handoff anterior ("trae la ley equivocada") se DESCOMPONE en dos
bugs con causa raíz distinta y fix distinto:

BUG A — LA TRADUCCIÓN HAIKU DEGRADA LA QUERY FISCAL  (afecta 3 de 6 declines)
  Con la query CRUDA (RAW, $0) el artículo-objetivo SÍ entra al top-8 RRF.
  En producción, la MISMA query pero TRADUCIDA por Haiku (_traducir_query_a_juridico_escudo)
  trae basura genérica (art 3,4,12,14,15 de LFD/RMF/Reglamentos) y Sonnet declina.
  El path escudo NO usa step-back/HyDE; la traducción es la ÚNICA diferencia. => H1 CONFIRMADO.
  Casos: amparo/embargo, CSD 17-H, devolución saldos.  RAW los mete al top-8; prod los pierde.

BUG B — RESICO ES FAISS-CIEGO POR ENRIQUECIMIENTO/CHUNKING  (afecta 2 de 6 declines)
  Ley_ISR 113-E está indexado, pero su TEXTO no dice "régimen simplificado de confianza"
  (dice "contribuyentes personas físicas que realicen actividades empresariales...") y su
  metadata embebida (contexto_global) NO incluye el título de la Sección "RESICO". => el
  embedding MiniLM no matchea "obligaciones del RESICO". FAISS lo deja AUSENTE incluso en
  top-200 con query cruda. BM25 lo halla en rank ~50 (por la mención literal en fracciones),
  demasiado bajo para el top-8. Es un bug de Fase 5.3 (inyección de contexto), NO de ranking.
  Casos: las 2 formulaciones de RESICO.

COVERAGE (no es bug de retrieval) — juicio de nulidad ante TFJA
  La LFPCA NO está entre los 12 documentos de FISCAL-SAT (confirmado). El plazo del juicio
  de nulidad vive ahí. Este decline es tipo-B (cobertura). Se resuelve indexando LFPCA, no
  tocando el ranking. (1 de 6 declines.)

RECUENTO: de 7 queries, 1 ya respondía (recurso de revocación). De los 6 declines:
  3 = BUG A  ·  2 = BUG B  ·  1 = COVERAGE.
PROYECCIÓN: FIX A -> 4/7. FIX A+B -> 6/7. FIX A+B + indexar LFPCA -> 7/7. (Meta: 6-7/7.)

═══════════════════════════════════════════════════════════════════════════════
## 1. POR QUÉ ESTO ES 100% $0 Y DECISIVO (mecánica del path escudo)
═══════════════════════════════════════════════════════════════════════════════

En Escudo Legal la MEMBRESÍA del set de 8 chunks-ley que llega a Sonnet la fija el
RRF (reranker con _set_determinista=True SOLO reordena, jamás elimina — search.py
L2654-2676). Además el path escudo NO usa step-back ni HyDE (search.py L2938-2946).
=> El "ranking" es literalmente el orden RRF sobre FAISS+BM25. Reproducirlo offline
con api_key='' (el traductor escudo devuelve la query cruda cuando no hay key,
L1579-1582) es idéntico al retrieval de producción EXCEPTO por la traducción Haiku.
Por eso comparar RAW($0) vs log-de-producción aísla la traducción sin gastar.

═══════════════════════════════════════════════════════════════════════════════
## 2. EVIDENCIA DE PROBES (verbatim)
═══════════════════════════════════════════════════════════════════════════════

### 2.1 BUG A — query EXACTA de prod en RAW ($0) mete el objetivo al top-8
COMANDO: ./venv/bin/python scripts/_diag_h1_airtight.py
SALIDA (extracto):
  Q: Estoy redactando un amparo indirecto contra un embargo precautorio del SAT
     prod=[3,2,22,3,3,2,3,3] DECLINA
     RAW top-8: [CFF:141, CFF:145, CFF:145, CFF:173, CFF:145, CFF:145, CFF:153, CFF:145]
     >>> RAW rank 2 art=145 -> DENTRO top-8
  Q: restriccion temporal de Certificados de Sello Digital plazo restablecimiento
     prod=[183,3,110,183,110,290,3,3] DECLINA
     RAW top-8: [CFF:49 Bis, CFF:49 Bis, RMF:17-H, CFF:17-H, RMF:26, CFF:17-H, RMF:151, LFD:78]
     >>> RAW rank 4 art=17-H -> DENTRO top-8
  Q: que requisitos exige el CFF para la devolucion de saldos a favor de IVA
     prod=[4,12,12,12,12,12,12,4] DECLINA
     RAW top-8: [RMF:22, RMF:22, CFF:22-A, RMF:23, RMF:87, RMF:55, RMF:22, RMF:187]
     >>> RAW rank 3 art=22-A -> DENTRO top-8
  Q: cuales son las obligaciones del regimen simplificado de confianza
     prod=[3,3,14,4,3,4,3,4] DECLINA
     RAW top-8: [RMF:113-E, RMF:215, Regl:74, RMF:113-E, RMF:113-E, RMF:30, RMF:214, RMF:113-E]
     >>> RAW rank None -> AUSENTE  (Ley_ISR 113-E nunca aparece; RMF sí lo menciona)
INTERPRETACIÓN: RAW arregla amparo/CSD/devolución (3/3). RESICO sigue AUSENTE => BUG B.

### 2.2 Log de producción (query TRADUCIDA) — verbatim, los declines traen art bajos
COMANDO: ./venv/bin/python scripts/_peek_log_fiscal.py   (lee logs/consultas_legal.jsonl)
SALIDA (extracto, corrida 2026-08-11T23:5x, tras reiniciar app_legal con #27):
  Q amparo embargo       arts=[3,2,22,3,3,2,3,3]        DECLINA
  Q CSD restriccion      arts=[183,3,110,183,110,290,3,3] DECLINA
  Q RESICO obligaciones  arts=[3,3,14,4,3,4,3,4]        DECLINA
  Q RESICO ingresos      arts=[177,3,3,4,3,3,4,3]       DECLINA
  Q recurso revocacion   arts=[3,15,15,3,3,3,3,15]      RESPONDE
  Q juicio nulidad TFJA  arts=[14,14,15,14,15,14,14,15] DECLINA
  Q devolucion saldos    arts=[4,12,12,12,12,12,12,4]   DECLINA
PATRÓN: la query traducida colapsa a artículos 3/4/12/14/15 (encabezados genéricos
"para los efectos de esta Ley..." presentes en el art 1-4 de CADA ley fiscal). Con
BM25×2 (peso FISCAL) y con RMF+LFD = 65% del corpus (9608+4058 de 21141 chunks), esos
encabezados saturadores ganan el RRF. La traducción los dispara al volver la query
más verbosa/genérica.

### 2.3 BUG B — RESICO: FAISS-ciego (aislamiento FAISS vs BM25 + texto del chunk)
COMANDO: ./venv/bin/python scripts/_diag_resico_h2h4.py
SALIDA (extracto):
  Q 'obligaciones RESICO regimen simplificado de confianza personas fisicas'
     FAISS: AUSENTE (top-200)      BM25: rank 52 art=113-E
  Q 'regimen simplificado de confianza'
     FAISS: AUSENTE (top-200)      BM25: rank 50 art=113-E
  Q 'RESICO'
     FAISS: AUSENTE (top-200)      BM25: AUSENTE (top-200)
  --- texto del chunk Ley_ISR 113-E ---
  contexto_global: Documento: Ley_ISR / Articulo: 113-E / Fraccion: I   (NO dice "RESICO"
     ni "régimen simplificado de confianza")
  texto: "Artículo 113-E. Los contribuyentes personas físicas que realicen únicamente
     actividades empresariales, profesionales u otorguen el uso o goce temporal..."
INTERPRETACIÓN: ni el texto ni el contexto_global del chunk contienen el nombre de la
Sección. MiniLM no puede alinear "obligaciones del RESICO" con ese cuerpo. Es
enriquecimiento (Fase 5.3), no ranking.

### 2.4 Cobertura — LFPCA ausente
COMANDO: ./venv/bin/python scripts/_peek_meta_fiscal.py
SALIDA: 12 documentos: RMF(9608), LFD(4058), CFF(2455), Ley_ISR(2142), IEPS(780),
  Reg_LISR(699), IVA(577), Reg_CFF(292), Antilavado(230), Ley_del_SAT(179),
  Reg_LIVA(100), Reg_LIEPS(21). NO aparece LFPCA. => juicio de nulidad = coverage.

═══════════════════════════════════════════════════════════════════════════════
## 3. FIXES PROPUESTOS (aún NO aplicados — $0 aplicar, PAGADO validar => pedir OK)
═══════════════════════════════════════════════════════════════════════════════

FIX #28 — BUG A (traducción). Opción recomendada (mínima, reversible, $0 aplicar):
  En el path escudo, SUMAR la query CRUDA como listas FAISS+BM25 extra al MISMO RRF
  (belt-and-suspenders): conserva cualquier upside de la traducción y GARANTIZA los
  hits de RAW que ya probamos entran al top-8. Alternativa aún más simple: para
  FISCAL-SAT usar query cruda como query_juridica (saltar la traducción). Riesgo bajo:
  el probe RAW ya mostró 3/3 al top-8. Gate por rama (no toca vial/COMEX/CONSUMIDOR).
  Ubicación: search.buscar() rama `elif _es_escudo` (L2938) y/o buscar_con_evaluacion
  L3657. Validar $0 primero con _diag_ranking_fiscal.py (objetivo debe seguir en top-8),
  luego batería pagada.

FIX #29 — BUG B (RESICO). Enriquecer los chunks de la Sección RESICO (Ley_ISR
  113-E..113-J) inyectando el título de la Sección ("RÉGIMEN SIMPLIFICADO DE CONFIANZA")
  en contexto_global/tags_contextuales, y RE-EMBEBER solo esos chunks (append incremental,
  NO rebuild de la rama — ver memoria: rebuild borra la rama). Alternativa determinista sin
  re-embeber: mapa tipo documentos_nombrados que detecte "RESICO"/"régimen simplificado de
  confianza" -> boost de los chunks Ley_ISR 113-x en el RRF (como el BOOST-DOC existente,
  L3024-3058). Esta 2a opción es $0 de embeddings y reversible; probar primero.

COVERAGE — juicio de nulidad. Indexar LFPCA (Ley Federal de Procedimiento Contencioso
  Administrativo) como doc nuevo de FISCAL-SAT (append incremental). Independiente de A/B.

ORDEN SUGERIDO: FIX #28 (mayor ROI, 3 casos) -> re-validar -> FIX #29 (2 casos) ->
  LFPCA si se busca 7/7. NO integrar LABORAL hasta 6-7/7 verde.

═══════════════════════════════════════════════════════════════════════════════
## 4. ARCHIVOS CREADOS ESTA SESIÓN (todos $0)
═══════════════════════════════════════════════════════════════════════════════
  scripts/_diag_ranking_fiscal.py   diag principal: rank del art-objetivo en RRF top-8, por query
  scripts/_diag_h1_airtight.py      H1 airtight: query EXACTA de prod en RAW -> top-8
  scripts/_diag_resico_h2h4.py      aísla RESICO: FAISS-solo vs BM25-solo + texto del chunk
  scripts/_peek_log_fiscal.py       lee consultas_legal.jsonl (arts recuperados en prod)
  scripts/_peek_meta_fiscal.py      inventario de docs/chunks de la rama
  scripts/_peek_arts_fiscal.py      confirma presencia de arts-objetivo por (doc,articulo)
  HANDOFF_FISCAL_2026-08-11_2.md    este documento

ESTADO app_legal.py (8503): REINICIADO con #27 (proceso viejo Aug10 matado con kill -9;
  relanzado, "You can now view ... localhost:8503"). El log de prod §2.2 es de ESTE proceso.

FIN. El "ranking roto" quedó descompuesto en A (traducción, 3 casos) + B (enriquecimiento
RESICO, 2 casos) + coverage LFPCA (1 caso). Fixes propuestos, ninguno aplicado. Falta OK
para gastar en validación pagada.
