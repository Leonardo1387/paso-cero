# HANDOFF FISCAL — REENCUADRE COMPLETO: EL BUG DE FONDO ERA #27, NO LA TRADUCCIÓN

Fecha: 2026-08-11 (3ª continuación del día)
Track: RETRIEVAL escudo · rama FISCAL-SAT
Sucede a: HANDOFF_FISCAL_2026-08-11_2.md (queda SUPERADO en su diagnóstico — ver §2)
Estado: DIAGNÓSTICO RE-ABIERTO. NINGÚN fix nuevo aplicado esta sesión. NINGÚN gasto.
Regla AGENTS.md #2: este número (3) manda sobre el _2. Regla #6: la evidencia verbatim
citada abajo proviene de corridas $0 YA registradas (handoff _2 §2 y playbook #27); este
handoff NO afirma ningún "verde" nuevo — plantea un plan de verificación $0 aún por correr.

═══════════════════════════════════════════════════════════════════════════════
## 0. TL;DR — PARA LEER EN 60 SEGUNDOS
═══════════════════════════════════════════════════════════════════════════════

- El handoff _2 concluyó "el ranking roto = traducción Haiku (BUG A) + RESICO FAISS-ciego
  (BUG B) + cobertura LFPCA". El diagnóstico de traducción estaba PARADO SOBRE UNA
  PREMISA FALSA (ver §2) y además RE-ABRÍA una decisión que el FIX #25 ya había tomado.
- El bug de FONDO que hundió el demo "pese a semanas de fixes" ya estaba identificado en el
  PLAYBOOK como FIX #27 (filtro `rerank_score>0` que mutilaba el pool de LEY en escudo).
  #27 YA ESTÁ APLICADO en el código (search.py L3985-3997) pero NUNCA se validó como el
  playbook exigió (falta un probe $0 que simule los rerank_score de Haiku — NO EXISTE).
- La herramienta es para NO-abogados que escriben en lenguaje jurídico experto (el usuario
  NO es abogado; sus usuarios finales tampoco necesariamente, pero las CONSULTAS vienen en
  lenguaje jurídico). Traducir jurídico→jurídico solo mete ruido: el FIX #25 ya lo decidió
  para TESIS; falta extender ese criterio a LEY en escudo.
- Hay DOS palancas GENERALES (ayudan a TODA query experta, no parche por caso) + UNA
  clase de problema de CORPUS (RESICO y posibles hermanos). Ver §4.
- PLAN INMEDIATO (todo $0, sin tocar producción): correr un diag de INSPECCIÓN DE RECALL
  sobre 11 consultas (3 viejas + 8 nuevas) que vuelca el top-8 del RRF crudo, para
  clasificar cada consulta ANTES de gastar un peso. Consultas en §6. NO ejecutado aún.

═══════════════════════════════════════════════════════════════════════════════
## 1. EL PIPELINE (para el agente nuevo — de dónde salen los declines)
═══════════════════════════════════════════════════════════════════════════════

Entrada única: `buscar_con_evaluacion()` en search.py (la llama app.py / api.py).

```
query usuario
  -> traducción jurídica (Haiku)      [vial: _traducir_query_a_juridico | escudo: _..._escudo]
  -> buscar():
       Step-Back QE + HyDE (Haiku)      [SOLO vial; escudo va DIRECTO, sin QE]
       FAISS (q_esp,q_abs,hyde) + BM25 (q_esp,q_abs)
       RRF ponderado (_rrf_fusion_multi)  [BM25 peso POR-RAMA: vial 1.0, COMEX/FISCAL 2.0]
       BOOST-DOC (si el abogado nombra la ley) -> listas restringidas al MISMO RRF
       -> top-25 RRF (RERANKER_POOL)
  -> expansiones $0 (vecinos, cruzados, semillas)
  -> reranker Haiku 2ª pasada -> recorta a MAX_CHUNKS_LLM=8   [escudo: _set_determinista=True]
  -> FILTRO rerank_score>0 (search.py L3984)   <== FIX #27 lo gateó a `not _es_escudo`
  -> evaluador (escudo: bypass) -> generar_respuesta(): Sonnet -> validar_groundedness -> resp
```

Constantes: `RERANKER_POOL=25`, `MAX_CHUNKS_LLM=8`,
`CORPUS_ESCUDO_LEGAL={CONSUMIDOR, LABORAL, FISCAL-SAT, COMEX}`.

Rama FISCAL-SAT = "escudo" (carril legal-neutro). El carril VIAL (CDMX/CARRETERAS/CUERNAVACA/
MONTERREY) es aparte y NO se toca. Todo fix aquí va gateado por `_es_escudo` o por rama.

En escudo la MEMBRESÍA del set de 8 chunks que llega a Sonnet la fija el RRF; el reranker
Haiku con `_set_determinista=True` SOLO reordena (no elimina). Esa fue la decisión de
diseño del fix de determinismo 2026-08-03 (playbook §1).

═══════════════════════════════════════════════════════════════════════════════
## 2. POR QUÉ EL DIAGNÓSTICO DEL HANDOFF _2 ESTABA MAL PLANTEADO
═══════════════════════════════════════════════════════════════════════════════

El _2 afirmó (su §1): "el path escudo es determinista, así que RAW ($0) reproduce el
retrieval de producción EXCEPTO por la traducción Haiku. Por eso comparar RAW vs log-de-prod
AÍSLA la traducción sin gastar."

ESA PREMISA ES FALSA, y el propio playbook lo prueba (entrada FIX #27, 2026-08-11):

  El path $0 (`api_key=""`) hace que `reranker_haiku` retorne en su rama temprana
  `if not api_key:` (search.py L2561-2570) SIN asignar `rerank_score`. Es decir: el path
  $0 NO SOLO se salta la traducción — TAMBIÉN se salta la asignación de rerank_score que
  en producción dispara el filtro asesino L3984. Entre RAW-$0 y producción hay AL MENOS
  DOS diferencias (traducción + rerank_score), no una. Atribuir toda la diferencia a la
  traducción es un error de aislamiento.

Consecuencia: el "H1 CONFIRMADO / airtight" del _2 NO es airtight. La evidencia que el _2
capturó (RAW mete el artículo al top-8, producción no) es REAL, pero es compatible con que
la causa dominante sea el FILTRO #27, no la traducción. De hecho el log de producción del
_2 §2.2 se tomó DESPUÉS de reiniciar con #27 y AÚN declina — lo que indica que #27 por sí
solo NO bastó, o que hay una segunda causa (traducción) actuando encima. No se puede
concluir cuál sin el probe que simula rerank_score (§5), que todavía no existe.

Además, el _2 propuso como FIX #28 "sumar la query cruda + conservar la traducción"
(belt-and-suspenders). Eso CONSERVA la traducción dañina. Contradice al FIX #25 (§3) y al
criterio del usuario. DESCARTADO.

═══════════════════════════════════════════════════════════════════════════════
## 3. LO QUE EL PLAYBOOK YA SABÍA (no re-descubrir, no re-litigar)
═══════════════════════════════════════════════════════════════════════════════

docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md es memoria acumulativa. Entradas CLAVE para este track:

### FIX #25 (2026-08-08) — TRADUCIR ENVENENA QUERIES YA-JURÍDICAS
  Cita verbatim del playbook: "la traducción coloquial→jurídico está pensada para vial;
  las queries FISCAL/COMEX YA vienen en lenguaje jurídico experto, así que traducirlas solo
  mete ruido y DESPLAZA el match." Fix #25 cambió el retrieval de TESIS a usar la query
  CRUDA (search.py L3763 `query_juridica_loop -> query`). VALIDADO pagado (~$0.03).
  => La decisión "no traducir en esta rama" YA está tomada para tesis. Falta LEY.
  => El usuario tenía razón: es herramienta donde las consultas vienen en jurídico;
     traducir jurídico→jurídico no aporta. NO re-abrir esto como si fuera hallazgo nuevo.

### FIX #27 (2026-08-11) — EL FILTRO rerank_score>0 MUTILA EL POOL DE LEY EN ESCUDO
  "ESTE es el bug que hizo fracasar el demo pese a semanas de fixes." Cadena causal:
   1. En queries jurídicas densas, el reranker Haiku puntúa la LEY con 0/10 con frecuencia
      (la ve "fuera de contexto"/densa).
   2. El filtro L3984 elimina chunks con rerank_score==0.0 → esos chunks-ley se BORRAN.
   3. Sobreviven solo las 2 TESIS reservadas (reinsertadas sin rerank_score) → el pool
      colapsa a 2 chunks → Sonnet declina honestamente ("los fragmentos no contienen...").
   4. El filtro NO estaba gated: corría en escudo Y vial. En escudo CONTRADICE el fix de
      determinismo 2026-08-03 (Haiku no debe decidir quién ENTRA/SALE, solo reordenar).
  POR QUÉ NINGÚN PROBE LO VIO: toda la batería $0 corre con api_key="" → BYPASSEA el
  reranker Haiku → el pool nunca se mutila en probe. Brecha local-vs-Streamlit = el filtro
  solo muerde cuando Haiku asigna score, y eso solo pasa en Streamlit.
  ESTADO EN CÓDIGO (verificado esta sesión, search.py L3985-3997): el filtro YA está
  gateado a `not _es_escudo`:
```
        chunks_finales = [
            item for item in chunks_finales
            if _es_escudo
            or item.get("_inyectado_keyword")
            or item.get("rerank_score", "") == ""
            or float(item.get("rerank_score", 1)) > 0.0
        ]
```
  => En escudo, todo chunk sobrevive (la membresía la fijó el RRF). #27 APLICADO.
  PERO su VALIDACIÓN quedó a medias (§5): el playbook exigió un probe $0 que SIMULE los
  rerank_score de Haiku (inyectar 0.0 a mano sin llamar Haiku) para reproducir producción a
  costo cero. Ese probe NO EXISTE en scripts/ (búsqueda de esta sesión: 0 resultados).
  Sin él, "#27 arregla producción" es una hipótesis NO verificada.

### Otros fixes vigentes relevantes (no tocar sin releer el playbook):
  - BOOST-DOC (2026-08-05, search.py L3024-3058): si el usuario NOMBRA la ley, se corre
    FAISS+BM25 restringido a esos chunks y se suma al MISMO RRF. Determinista, $0. router/
    documentos_nombrados.py tiene el diccionario por rama. Útil como palanca targeteada.
  - Peso BM25 por rama = 2.0 en FISCAL/COMEX (BM25 es el héroe con leyes nombradas; MiniLM
    falla). Ya saturado en algunos casos (playbook FIX #25 TAREA 2: subir peso no movió el
    target más allá de rank#4).
  - FIX-B metadata de artículo (COMEX 90→4%, FISCAL 30→4%): el campo `articulo` ya se
    re-derivó del texto; NO hay veto por metadata rota pendiente. faiss_index INTOCADO.
  - Jurisprudencia GATED (índices -JURISPRUDENCIA separados) + R1g guardrail clave-aware.
  - NUNCA relajar `validar_groundedness` (garantía anti-alucinación = valor del producto).

═══════════════════════════════════════════════════════════════════════════════
## 4. LOS BUGS QUE SIGUEN VIVOS Y QUÉ VAMOS A APLICAR
═══════════════════════════════════════════════════════════════════════════════

Se separan en DOS PALANCAS GENERALES (ayudan a TODA query experta, incluidas las 8 nuevas —
no son parche por caso) y UNA CLASE DE PROBLEMA DE CORPUS.

### PALANCA GENERAL 1 — FIX #27 (filtro gateado a escudo)  [YA EN CÓDIGO, FALTA VALIDAR]
  Estado: aplicado (search.py L3985-3997). Pendiente: el probe $0 que simula rerank_score
  (§5) + la validación pagada e2e (re-correr las queries del log con key real; el generador
  debe recibir ~8-10 chunks de ley, no 2). SIN esto no sabemos si #27 basta.

### PALANCA GENERAL 2 — TRADUCCIÓN OFF PARA LEY EN ESCUDO  [NO APLICADO]
  Qué: extender el criterio del FIX #25 (ya vigente para tesis) a la LEY. En el path escudo,
  usar la query CRUDA para el retrieval de ley (no la traducida por Haiku).
  Por qué NO es extremo: (a) #25 ya sentó el precedente para tesis; (b) es el razonamiento
  del usuario (consultas ya vienen en jurídico); (c) gateado por `_es_escudo`, reversible,
  no toca vial. Es CONSISTENCIA con una decisión ya tomada, no un giro nuevo.
  Ubicación probable: search.py rama `elif _es_escudo` (L2938-2946) donde
  `query_juridica = _query_juridica_precalculada or query`, y el caller
  buscar_con_evaluacion L3657 (`_traducir_query_a_juridico_escudo`). Revisar ambos puntos.
  Riesgo: que alguna query que hoy responde deje de responder. Mitigación: incluir el
  control "recurso de revocación" (hoy RESPONDE) en el diag de no-regresión.
  IMPORTANTE: esta palanca NO se puede validar sola con el path $0 (el $0 YA usa query
  cruda). Su efecto real solo se ve contra producción (Haiku activo) → requiere el probe
  simulado (§5) y/o un pase pagado.

### CLASE CORPUS — CEGUERA DE FAISS POR ENRIQUECIMIENTO (RESICO y posibles hermanos)  [NO APLICADO]
  Qué: chunks cuyo TEXTO no menciona el nombre de la figura que el usuario busca. Caso
  probado (handoff _2 §2.3): Ley_ISR 113-E dice "contribuyentes personas físicas que
  realicen actividades empresariales..." y su contexto_global NO dice "régimen simplificado
  de confianza". El usuario probó el término jurídico EXACTO ("régimen simplificado de
  confianza") y FAISS lo dejó AUSENTE del top-200. => NINGUNA query lo arregla; es corpus.
  Fixes candidatos (elegir tras el diag §5):
   (a) RE-ENRIQUECER + RE-EMBEBER solo esos chunks (append incremental, MiniLM local ~$0,
       NO rebuild de la rama — el rebuild BORRA la rama, ver memoria). Robusto a sinónimos
       y perífrasis porque el CONCEPTO entra al embedding. Preferido para robustez.
   (b) BOOST por keyword→sección (estilo BOOST-DOC): $0, determinista, pero SOLO dispara
       con el término literal → frágil ante fraseo distinto. Plan B.
  OJO: puede afectar a OTRAS figuras de las 8 nuevas (REPSE, razón de negocios 5-A,
  esquemas reportables). NO asumir que es solo RESICO — MEDIRLO con el diag.

### COBERTURA — DOCUMENTOS AUSENTES DEL CORPUS  [NO APLICADO]
  FISCAL-SAT tiene 12 docs (handoff _2 §2.4): RMF, LFD, CFF, Ley_ISR, IEPS, Reg_LISR, IVA,
  Reg_CFF, Antilavado, Ley_del_SAT, Reg_LIVA, Reg_LIEPS. NO están: LFPCA (juicio de nulidad
  ante TFJA) ni LFT (Ley Federal del Trabajo, que la consulta 8/REPSE invoca). Si el diag
  muestra el target AUSENTE porque el DOC no existe → es cobertura, se resuelve indexando
  (append incremental), NO tocando ranking. Independiente de las palancas 1 y 2.

### ORDEN SUGERIDO (todo gateado por rama, nada toca vial):
  1. Construir el probe $0 que simula rerank_score (§5) — cierra el agujero metodológico.
  2. Correr el diag de inspección de recall $0 sobre las 11 consultas (§6).
  3. Clasificar cada consulta: recuperable (palancas 1+2) vs corpus-ciego vs cobertura.
  4. Aplicar palanca 2 (traducción off ley escudo) — $0 aplicar.
  5. Validar con el probe simulado (§5) que en escudo el pool de ley NO se mutila y que la
     query cruda mete el material correcto al top-8.
  6. SOLO ENTONCES pedir OK para la batería pagada (Sonnet e2e sobre las 11).
  7. Corpus-ciego (RESICO + hermanos): re-enriquecer + append incremental (§4 clase corpus).
  8. Cobertura (LFPCA/LFT si aplican): indexar como docs nuevos. Pedir OK (gasta reindex).
  NO integrar LABORAL hasta tener 6-7/7 (o su equivalente) verde y estable.

═══════════════════════════════════════════════════════════════════════════════
## 5. EL AGUJERO METODOLÓGICO QUE HAY QUE CERRAR PRIMERO (probe $0 faltante)
═══════════════════════════════════════════════════════════════════════════════

Lección dura del playbook (FIX #27): "un probe $0 con api_key='' NO valida el pipeline de
producción si el bug vive en un paso Haiku. Todo fix de retrieval en escudo debe tener AL
MENOS un probe que simule los rerank_score reales, o el veredicto 'verde' es falso."

ESE PROBE NO EXISTE (búsqueda esta sesión en scripts/: 0 resultados para
_diag_colapso_tesis / _diag_rerank_score / simulación de score). TAREA 0 del agente nuevo:

  Construir `scripts/_probe_prod_simulada.py` ($0, sin Haiku):
   - Corre buscar() en escudo con _skip_reranker=False PERO monkeypatch de reranker_haiku
     que asigna rerank_score DETERMINISTAS simulando producción (p.ej. 0.0 a los chunks-ley
     densos, alto a tesis) SIN llamar a la API.
   - Verifica: (i) con #27 aplicado, los chunks-ley SOBREVIVEN al filtro L3984 en escudo
     (no se mutila el pool); (ii) el set final tiene ley + tesis, no colapsa a 2 tesis.
   - Este probe es el que faltaba para que cualquier "verde" $0 sea creíble para producción.

Sin la TAREA 0, no confiar en ningún diag $0 como proxy de producción.

═══════════════════════════════════════════════════════════════════════════════
## 6. LAS 11 CONSULTAS DE PRUEBA (3 viejas + 8 nuevas)
═══════════════════════════════════════════════════════════════════════════════

El agente nuevo debe extender `scripts/_diag_ranking_fiscal.py` (ya existe, $0, RAW) para
volcar, por consulta, el TOP-8 del RRF crudo (documento + artículo + fragmento de 55 char)
y así juzgar por INSPECCIÓN si el material correcto aparece. El "objetivo probable" de las 8
nuevas es una HIPÓTESIS de trabajo (ni el usuario ni el agente son abogados) — NO se afirma
como verdad; se usa solo para orientar la lectura del top-8. Confirmar por inspección.

### 3 VIEJAS (del probe anterior — triangulan las 3 clases de fallo):
  V1  "Estoy redactando un amparo indirecto contra un embargo precautorio del SAT"
      objetivo: CFF 40-A / 145 / 156-Bis.   Clase: PALANCA (raw ya lo metía al top-8; _2 §2.1
      mostró CFF:145 rank 2). Testea la palanca traducción-off.
  V2  "cuales son las obligaciones del regimen simplificado de confianza"
      objetivo: Ley_ISR 113-E..113-I.   Clase: CORPUS-CIEGO (raw lo deja AUSENTE del top-200;
      _2 §2.3). Testea la clase corpus. El usuario probó el término exacto y falló.
  V3  "Estoy preparando un recurso de revocacion por un credito fiscal"
      objetivo: CFF 116 / 117 / 121.   Clase: CONTROL (hoy RESPONDE). No-regresión: NO debe
      romperse al aplicar la palanca 2.

### 8 NUEVAS (todas lenguaje jurídico experto — perfil que dispara #27 y no gana nada con traducir):
  N1  Amortización de pérdidas fiscales en fusiones con cambio de control accionario.
      "Estoy redactando un dictamen corporativo-fiscal para una fusión de empresas, donde la
      sociedad absorbida tiene pérdidas fiscales millonarias pendientes de amortizar, pero
      habrá un cambio de control accionario. Con base en la Ley del ISR y el CFF, ¿en qué
      casos específicos la autoridad presume que el cambio de socios tiene como único fin la
      amortización de pérdidas y qué excepciones proceden para no perder el derecho a
      amortizarlas?"
      objetivo probable (SIN verificar): Ley_ISR art 57 y 58 (cambio de socios/presunción).

  N2  IVA acreditamiento en periodo preoperativo.
      "Estoy elaborando una solicitud de devolución de saldos a favor para una empresa
      constructora que acumuló IVA durante su periodo preoperativo, el cual el SAT se niega a
      devolver argumentando que aún no hay actos o actividades gravadas. Con base en la Ley
      del IVA, su Reglamento y los criterios aplicables del Tribunal Federal de Justicia
      Administrativa, ¿qué alternativas tiene el contribuyente para recuperar o acreditar ese
      IVA y qué hitos marcan legalmente el fin del periodo preoperativo?"
      objetivo probable: Ley_IVA art 5 fracc VI / 5-B (preoperativo). OJO: menciona criterios
      TFJA => posible componente de jurisprudencia/cobertura.

  N3  Responsabilidad solidaria de accionistas minoritarios.
      "Estoy preparando un amparo indirecto para proteger el patrimonio de un accionista
      minoritario al que el SAT le determinó responsabilidad solidaria por adeudos fiscales
      de la persona moral. Con base en el Código Fiscal de la Federación, ¿qué porcentaje
      exacto de participación accionaria y qué grado de control efectivo sobre la
      administración de la sociedad debe demostrar forzosamente la autoridad para que proceda
      esta responsabilidad solidaria?"
      objetivo probable: CFF art 26 fracc X (y 26-A).

  N4  Deducción de créditos incobrables.
      "Estoy armando el soporte documental para una demanda de nulidad, ya que el SAT nos
      rechazó la deducción de cuentas por cobrar con más de un año de antigüedad que
      resultaron incobrables. Con base en la Ley del ISR y la Resolución Miscelánea Fiscal
      (RMF) vigente, ¿cuál es el procedimiento exacto de aviso de deducción que se le debe dar
      al deudor y qué acciones extrajudiciales o judiciales exige la ley para demostrar la
      'imposibilidad práctica de cobro' dependiendo del monto adeudado?"
      objetivo probable: Ley_ISR art 27 fracc XV + regla RMF (notoria imposibilidad de cobro).

  N5  Reclasificación por falta de razón de negocios (Art. 5-A CFF).
      "Estoy contestando una resolución definitiva donde la autoridad, en ejercicio de sus
      facultades de comprobación, desconoció los efectos fiscales de una reestructura
      corporativa argumentando que carece de 'razón de negocios' y genera un beneficio fiscal
      indebido. Con base en el artículo 5-A del CFF, ¿qué formalidades procesales (como la
      opinión del órgano colegiado) debió agotar obligatoriamente la autoridad antes de emitir
      la resolución y qué elementos financieros sirven para demostrar la existencia de un
      beneficio económico cuantificable?"
      objetivo probable: CFF art 5-A. (Consulta nombra el artículo → BOOST-DOC podría ayudar.)

  N6  Retenciones al extranjero por asistencia técnica + tratados de doble tributación.
      "Estoy redactando la contestación a una auditoría donde el SAT rechaza la deducción por
      pagos a residentes en el extranjero por concepto de asistencia técnica, argumentando que
      no se materializó el servicio. Con base en la Ley del ISR, el CFF y las reglas sobre los
      Tratados para Evitar la Doble Tributación, ¿qué requisitos documentales exactos se
      exigen para acreditar la prestación real del servicio y validar la aplicación de una
      tasa de retención reducida o nula?"
      objetivo probable: Ley_ISR art 153 / 167 (pagos al extranjero) + CFF art 5. OJO:
      tratados podrían no estar en corpus => posible cobertura.

  N7  Esquemas reportables por asesores fiscales.
      "Estoy formulando un recurso de revocación contra una multa impuesta a mi cliente, un
      despacho contable, por supuestamente no revelar un esquema reportable general. Con base
      en el Título Sexto del Código Fiscal de la Federación y la Resolución Miscelánea Fiscal
      vigente, ¿qué características o filtros técnicos obligan a revelar un esquema y qué
      argumentos legales sirven para clasificar la estrategia implementada como un esquema
      personalizado no sujeto a reporte masivo?"
      objetivo probable: CFF arts 197-202 (Título Sexto) + reglas RMF de esquemas reportables.

  N8  Retenciones de IVA por servicios especializados (REPSE).
      "Estoy armando un alegato contra un crédito fiscal donde el SAT exige el pago de
      retenciones de IVA omitidas por la contratación de servicios especializados de
      mantenimiento. Con base en la Ley del IVA, la Ley Federal del Trabajo y la normatividad
      aplicable al REPSE, ¿cuáles son los supuestos estrictos en los que el contratante está
      obligado a verificar el cumplimiento fiscal del contratista para acreditar el IVA y qué
      elementos contractuales desvirtúan la presunción de que se puso personal a disposición
      del cliente?"
      objetivo probable: Ley_IVA art 1-A fracc IV. OJO: invoca LFT (Ley Federal del Trabajo)
      que NO está en el corpus FISCAL-SAT => casi seguro componente de COBERTURA.

═══════════════════════════════════════════════════════════════════════════════
## 7. CÓMO CORRER EL DIAG $0 (para el agente nuevo)
═══════════════════════════════════════════════════════════════════════════════

Base: `scripts/_diag_ranking_fiscal.py` ya hace lo correcto (RAW, api_key="", _skip_reranker
=True, _es_escudo=True, vuelca top-8 RRF con doc/art/score/fragmento). SOLO hay que:
  1. Reemplazar su lista QUERIES por las 11 de §6 (con sus objetivos probables).
  2. Correr: `./venv/bin/python scripts/_diag_ranking_fiscal.py`   (100% $0).
  3. Para cada consulta leer el top-8 y clasificar:
     - Material correcto EN top-8  -> RECUPERABLE (palancas 1+2). El fix es aguas abajo.
     - Material correcto FUERA del top-8 pero PRESENTE en el pool -> RANKING (peso BM25 /
       BOOST-DOC / sub-queries).
     - Material AUSENTE del pool aunque el DOC esté indexado -> CORPUS-CIEGO (re-enriquecer).
     - DOC no indexado -> COBERTURA (indexar).
Recordar (§2): el path $0 usa query CRUDA, así que este diag mide el TECHO de recall con
query cruda = exactamente el escenario de la palanca 2 (traducción off). Si el material está
en el top-8 crudo, la palanca 2 lo llevará a Sonnet en producción (una vez #27 evita que el
filtro lo borre). Lo que el $0 NO puede ver es el efecto de la traducción de producción —
para eso está el probe simulado de §5 y, al final, la batería pagada.

═══════════════════════════════════════════════════════════════════════════════
## 8. REGLAS DE ORO (no repetir errores caros)
═══════════════════════════════════════════════════════════════════════════════

- $0 primero: editar archivos/skills/memoria NO gasta. Sonnet/Haiku/harness SÍ → pedir OK
  explícito antes (AGENTS.md #3). NINGÚN gasto se hizo esta sesión.
- NO relajar `validar_groundedness` NUNCA (garantía anti-alucinación = valor del producto).
- NO tocar el carril VIAL. Todo gateado por `_es_escudo` o por rama. Verificar con grep que
  vial pasa por el código viejo antes de dar por buena una no-regresión (AGENTS.md #1).
- NO rebuild de la rama para agregar/enriquecer docs: el pipeline fase 5/7 BORRA+reconstruye
  la rama entera (riesgo de perder los 12 docs). Docs nuevos / re-enriquecer = APPEND
  incremental (faiss IndexFlatIP.add + append metadata + backup). Ver memoria.
- NO confiar en un "verde" $0 para producción si el bug puede vivir en un paso Haiku (§5).
- Registrar todo fix en docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md (bug → causa → fix → cómo se
  verificó → transferible?) — AGENTS.md #5.
- Handoffs con EVIDENCIA VERBATIM embebida (comando + salida) para todo "verde/rojo" —
  AGENTS.md #6.

═══════════════════════════════════════════════════════════════════════════════
## 9. ARCHIVOS Y PUNTEROS
═══════════════════════════════════════════════════════════════════════════════

- Handoff previo (diagnóstico superado): HANDOFF_FISCAL_2026-08-11_2.md
- Playbook (memoria acumulativa, LEER §1, FIX #25, FIX #27): docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md
- Reglas de trabajo: AGENTS.md (§ REGLAS DE TRABAJO, reglas 1-6)
- Código:
    search.py L2938-2946   rama `elif _es_escudo` (query_juridica = cruda o precalculada)
    search.py L3657        buscar_con_evaluacion: _traducir_query_a_juridico_escudo (caller LEY)
    search.py L3763        FIX #25: tesis usan query cruda (ya aplicado)
    search.py L3985-3997   FIX #27: filtro rerank_score gateado a `not _es_escudo` (ya aplicado)
    search.py L1562        _traducir_query_a_juridico_escudo (devuelve cruda si api_key="")
    search.py L3024-3058   BOOST-DOC (listas restringidas a doc nombrado -> mismo RRF)
    router/documentos_nombrados.py   diccionario nombre-de-ley -> documento por rama
- Diag base $0: scripts/_diag_ranking_fiscal.py (RAW, top-8 RRF por query)
- Probe FALTANTE (TAREA 0): scripts/_probe_prod_simulada.py (simular rerank_score, §5)
- App Streamlit fiscal: app_legal.py (puerto 8503)

FIN. Diagnóstico re-abierto y reencuadrado. El bug de fondo (filtro #27) ya está en código
pero sin validar como el playbook exige. Las dos palancas generales (traducción-off ley +
#27) atacan la mayoría; RESICO y hermanos son corpus. Plan $0 listo en §4-7; ningún fix
nuevo aplicado, ningún gasto. Arrancar por TAREA 0 (§5) y el diag de las 11 (§6-7).
