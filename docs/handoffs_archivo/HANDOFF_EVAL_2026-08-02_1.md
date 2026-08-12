# HANDOFF_EVAL_2026-08-02_1 — Evaluación 16 queries FISCAL-SAT + COMEX

Fecha: 2 agosto 2026  
Sesión: evaluación de calidad, sin cambios a search.py ni índices.  
Siguiente handoff de este track: HANDOFF_EVAL_2026-08-02_2.md

---

## 1. OBJETIVO GENERAL

Paso Cero es un asistente jurídico-RAG (legal) con ramas FISCAL-SAT y COMEX para el MVP
de app_legal.py (:8503). El objetivo es que las consultas de abogados y contadores sobre
Ley ISR / CFF / IVA / Ley Aduanera / T-MEC / RGCE reciban respuestas grounded y completas.
Esta sesión mide la calidad actual antes de decidir qué fixes aplicar.

---

## 2. CONTEXTO / DE DÓNDE VENIMOS

- Último handoff de la rama COMEX: HANDOFF_COMEX_2026-07-27_7.md  
- En esa sesión se hizo el reindex COMEX LOTE 1 (122 docs / ~19k vec) y se validó con
  spotcheck_79 (mvp). El bug del traductor vial en COMEX estaba documentado como pendiente
  (Opción A: mover COMEX al carril neutro) pero no se había aplicado.
- FISCAL-SAT: corpus completo (~21k vec, 12 docs), no tocado desde el build original.

---

## 3. LO QUE SE HIZO EN ESTA SESIÓN

### 3.1 Script de evaluación creado
`/home/leoncio13_/code/paso-cero/scripts/_eval_fiscal_comex_2aug.py`

Runner de 16 queries (8 FISCAL-SAT + 8 COMEX) que:
1. Pre-mapea cada query contra metadata.json ($0) para fijar veredicto esperado.
2. Llama `buscar_con_evaluacion(q, top_k=12, filtro_ciudad=RAMA, api_key=KEY)`.
3. Llama `generar_respuesta(q, chunks, api_key=KEY)`.
4. Califica: BIEN/BIEN_RETRIEVAL_POBRE/MAL_FALLO_TOTAL.
5. Escribe JSONL incremental a /tmp/eval_fiscal_comex_2aug.jsonl.

ADVERTENCIA — BUG DETECTADO EN EL CALIFICADOR (ver sección 5):
El calificador automático del script tiene una falla: marca BIEN si `len(respuesta)>600 y
costo>0`, sin leer el contenido semántico. Esto produce falsos positivos cuando Sonnet
genera una respuesta larga pero honestamente declina porque los chunks no tenían el artículo
exacto. El índice automático de 53.12% es OPTIMISTA. Ver diagnóstico manual en sección 5.

### 3.2 Corpus indexado verificado ($0)
```
FISCAL-SAT — 12 docs, 21141 chunks:
  2455  Codigo_Fiscal_Federacion
   230  Ley_Antilavado
  4058  Ley_Federal_de_Derechos
   780  Ley_IEPS
  2142  Ley_ISR
   577  Ley_IVA
   179  Ley_del_SAT
  9608  RMF_2026-DOF-28122025
   292  Reglamento_CFF
    21  Reglamento_LIEPS
   699  Reglamento_LISR
   100  Reglamento_LIVA

COMEX — 122 docs, 19003 chunks (selección relevante):
   915  Ley_Aduanera
  1632  RGCE_2026
  2596  RMF_2026
  1365  Anexo2delasRGCEpara2026
  2022  Anexo1delasRGCEpara2026
   451  TMEC_04_ESP_Reglas_de_Origen
   207  Decreto_IMMEX_reforma_2020
   214  Instructivo_ComplementoCartaPorte_Autotransporte_31
   227  Instructivo_ComplementoCartaPorte_Maritimo_31
    65  TMEC_05ESPProcedimientosdeorigen
    68  TMEC_Protocolo_Esp_Verificacion
     7  TMEC_Ado_Verificacion_Aduanera_Esp
    86  DOF_LIGIE
    11  REGLASGENERALES-FEB24-LIGIE
    12  REGLASCOMPLEMENTARIAS-LIGIE
   182  Carta_Porte_31
  1625  CFF
(+ 100+ docs T-MEC capítulos, Anexos RGCE, NotasNacionales TIGIE, etc.)
```

---

## 4. RESULTADOS BRUTOS DEL RUN (log completo reproducido)

Costo total: $0.2824  
Duración total: ~8 min

```
============================================================
[1/16] F1 (FISCAL-SAT)
Query: Conforme a la Ley del Impuesto Sobre la Renta y el Codigo Fiscal de la Federacion,
en que casos especificos la autoridad fiscal puede presumir la distribucion de dividendos
fictos por prestamos otorgados a socios o accionistas, y cuales son los requisitos de forma
y fondo que deben cumplir dichos prestamos para que no tengan ese tratamiento fiscal?
  Veredicto automático: BIEN  Puntos: 1.0
  Costo: $0.0503  Duracion: 36.5s
  Docs recuperados: ['Ley_ISR', 'RMF_2026-DOF-28122025', 'Reglamento_LISR', 'Codigo_Fiscal_Federacion']
  Docs obj encontrados: ['Ley_ISR', 'Codigo_Fiscal_Federacion']
  Respuesta:
    **El reglamento indexado no contiene ese dato específico.**
    - Los fragmentos disponibles no desarrollan los supuestos de dividendos fictos por préstamos
      a socios ni los requisitos de forma y fondo para evitar ese tratamiento; solo regulan la
      deducibilidad de intereses sobre capitales prestados y procedimientos de revisión fiscal,
      materias distintas a la consulta planteada.
    FUENTE: El reglamento indexado no contiene ese dato específico.

[!] ALERTA: Sonnet corrió ($0.05) pero declina honestamente — los chunks recuperados de
    Ley_ISR no contenían el artículo de dividendos fictos (Art. 140 LISR). El calificador
    automático lo contó como BIEN por len>600. Veredicto manual: BIEN_RETRIEVAL_POBRE.

============================================================
[2/16] F2 (FISCAL-SAT)
Query: Considerando exclusivamente el Codigo Fiscal de la Federacion, cuales son las
condiciones y los limites bajo los cuales un director general o administrador unico
adquiere responsabilidad solidaria respecto a los creditos fiscales de la persona moral
que dirige, particularmente cuando la empresa cambia de domicilio fiscal sin presentar
el aviso correspondiente?
  Veredicto automático: BIEN  Puntos: 1.0
  Costo: $0.0385  Duracion: 25.5s
  Docs recuperados: ['Codigo_Fiscal_Federacion', 'Reglamento_CFF']
  Docs obj encontrados: ['Codigo_Fiscal_Federacion']
  Respuesta:
    VEREDICTO: El director general o administrador único puede adquirir responsabilidad
    solidaria por los créditos fiscales de la empresa cuando ésta cambia de domicilio sin
    presentar el aviso correspondiente, bajo las condiciones y límites que establece el
    Código Fiscal de la Federación.
    - El cambio de domicilio sin aviso activa la responsabilidad solidaria cuando ocurre
      después de notificado el inicio de facultades de comprobación y antes de la resolución,
      o después de notificado un crédito fiscal.
    [respuesta sustantiva y completa]

[✓] BIEN real. Respuesta sustantiva con artículos concretos del CFF.

============================================================
[3/16] F3 (FISCAL-SAT)
Query: De acuerdo con la Ley del Impuesto al Valor Agregado y su Reglamento, cual es el
procedimiento legal y los plazos que debe observar una empresa de nueva creacion para
solicitar la devolucion de saldos a favor generados por gastos e inversiones realizados
durante su periodo preoperativo, y que sucede si la empresa no inicia actividades en el
plazo estimado inicialmente?
  Veredicto automático: BIEN_RETRIEVAL_POBRE  Puntos: 0.5
  Costo: $0.0433  Duracion: 27.8s
  Docs recuperados: ['RMF_2026-DOF-28122025']  ← solo RMF, no Ley_IVA ni Reglamento_LIVA
  Docs obj encontrados: []
  Respuesta:
    La empresa puede solicitar devolución de IVA del periodo preoperativo mes a mes o
    diferirla mientras no inicie actividades, con un plazo máximo de cinco años para reclamar.
    - Presenta la solicitud en el mes siguiente a cada gasto/inversión, o difiere todas las
      solicitudes hasta antes de iniciar actos gravados por IVA.
    - Si no inicia actividades en el plazo estimado, el reglamento no impone sanción por ello:
      puede seguir solicitando devoluciones mientras no haya iniciado actos o actividades gravadas.

[~] Respuesta correcta en lo conceptual (vino de RMF) pero sin citar Ley_IVA Art. 5-B ni
    Reglamento LIVA. Retrieval falló en traer los docs primarios. Clasificación pobre correcta.

============================================================
[4/16] F4 (FISCAL-SAT)
Query: Con base en la Ley del Impuesto Sobre la Renta y su Reglamento, cual es el momento
exacto y los requisitos de forma (incluyendo avisos al SAT) para que una persona moral pueda
deducir cuentas por cobrar por notoria imposibilidad practica de cobro derivada de la
prescripcion del titulo de credito, considerando que el principal excede las 30,000 UDIS?
  Veredicto automático: BIEN  Puntos: 1.0
  Costo: $0.0205  Duracion: 29.4s
  Docs recuperados: ['Ley_ISR', 'RMF_2026-DOF-28122025', 'Reglamento_LISR', 'Codigo_Fiscal_Federacion']
  Docs obj encontrados: ['Ley_ISR', 'Reglamento_LISR']
  Respuesta:
    VEREDICTO: La persona moral puede deducir la cuenta incobrable cuando se consuma el plazo
    de prescripción conforme a las leyes mexicanas, o antes si se acredita notoria imposibilidad
    práctica de cobro.
    - El momento exacto es la consumación del plazo de prescripción del título de crédito
      (según la ley que lo rija, ej. 3 años pagaré/letra); si ocurre antes, debe acreditarse
      notoriedad de imposibilidad de cobro conforme a la LISR.
    - El reglamento indexado no contiene el dato específico sobre el aviso al SAT.
    [cita arts de Ley_ISR y Reglamento_LISR]

[✓] BIEN real. Sustantivo, con precisión sobre 30,000 UDIS.

============================================================
[5/16] F5 (FISCAL-SAT)
Query: De conformidad con el articulo 17-H Bis del Codigo Fiscal de la Federacion y las
reglas aplicables de la Resolucion Miscela­nea Fiscal, cual es el procedimiento de
aclaracion que debe promover un contribuyente para desvirtuar la restriccion temporal de su
Certificado de Sello Digital por omision en la presentacion de declaraciones, y que plazo
maximo tiene la autoridad para restituir el uso del sello o emitir resolucion?
  Veredicto automático: BIEN  Puntos: 1.0
  Costo: $0.0223  Duracion: 16.8s
  Docs recuperados: ['RMF_2026-DOF-28122025', 'Codigo_Fiscal_Federacion']
  Docs obj encontrados: ['Codigo_Fiscal_Federacion', 'RMF_2026-DOF-28122025']
  Respuesta:
    El contribuyente debe presentar solicitud de aclaración ante el SAT dentro de 40 días
    hábiles para desvirtuar la restricción temporal del CSD; si no lo hace o no subsana,
    el sello queda cancelado definitivamente.
    - Plazo del contribuyente: 40 días hábiles desde la restricción para presentar la
      solicitud de aclaración con pruebas ante el SAT.
    - Plazo de la autoridad para resolver: máximo 10 días hábiles contados desde el día
      siguiente a la recepción de la solicitud, notificando por buzón tributario.

[✓] BIEN real. Plazos específicos correctos (40 días contribuyente / 10 días autoridad).

============================================================
[6/16] F6 (FISCAL-SAT)
Query: Conforme a la Ley del Impuesto Sobre la Renta y el Reglamento del Codigo Fiscal de
la Federacion, cuales son los requisitos que debe contener el dictamen emitido por Contador
Publico Inscrito para que un residente en el extranjero sin establecimiento permanente en
Mexico pueda optar por tributar sobre la ganancia neta en la enajenacion de acciones emitidas
por una sociedad mexicana, en lugar de aplicar la retencion sobre el ingreso bruto?
  Veredicto automático: MAL_FALLO_TOTAL  Puntos: 0.0
  Costo: $0.0000  Duracion: 17.6s
  Docs recuperados: ['Ley_ISR', 'RMF_2026-DOF-28122025', 'Reglamento_LISR']
  Docs obj encontrados: ['Ley_ISR']
  Respuesta (guardrail bloqueó, Sonnet nunca corrió):
    Sobre este punto me falta información para confirmártelo con total certeza a partir de la
    fuente disponible, así que prefiero no afirmar algo que pueda no ser exacto. Te recomiendo
    verificarlo directamente en los Art. 8, 96, 152, 166, 199, 161., 166. y 271. del Reglamento
    de Tránsito, o consultarlo con la autoridad correspondiente antes de actuar.

[!!!] SEÑAL CRÍTICA: La respuesta menciona "Reglamento de Tránsito" y artículos 8, 96, 152,
      166, 199 — esto es CONTAMINACIÓN VIAL en FISCAL-SAT. El guardrail evaluó el contexto
      y decidió que era insuficiente, generando el decline canned del carril vial.
      Docs recuperados son los correctos (Ley_ISR, RMF, Reglamento_LISR) pero el guardrail
      los marcó como insuficientes. La pregunta es muy específica: requiere el dictamen CPI
      para residente extranjero enajenación acciones — probablemente Art. 190 LISR y el
      RCFF correspondiente. Los chunks de Ley_ISR recuperados no contenían ese artículo.

============================================================
[7/16] F7 (FISCAL-SAT)
Query: Segun lo establecido estrictamente en el Codigo Fiscal de la Federacion, que orden
de prelacion debe observar la autoridad al practicar un embargo para garantizar el interes
fiscal, y bajo que supuestos de forma y plazos el contribuyente puede solicitar la
sustitucion de dicha garantia ofreciendo bienes distintos a los originalmente embargados?
  Veredicto automático: BIEN  Puntos: 1.0
  Costo: $0.0184  Duracion: 28.0s
  Docs recuperados: ['RMF_2026-DOF-28122025', 'Codigo_Fiscal_Federacion']
  Docs obj encontrados: ['Codigo_Fiscal_Federacion']
  Respuesta:
    El reglamento indexado no contiene ese dato específico.
    - Los fragmentos disponibles cubren formas de garantía del interés fiscal y ejecución de
      garantías (Art. 141 CFF), pero no el orden de prelación para practicar embargo ni los
      supuestos y plazos para solicitar sustitución de garantía por bienes distintos.
    - Para el orden de prelación en embargo, el CFF regula esa materia en artículos no
      presentes en los fragmentos proporcionados.
    - Mantén la calma; solicita al funcionario que te indique por...

[!] ALERTA: Sonnet corrió ($0.018) pero declina — chunks de CFF recuperados no contenían
    el artículo de prelación en embargo (Art. 155 CFF). El tema está en el corpus (CFF tiene
    2455 chunks) pero el retrieval no subió esos chunks específicos al top-12.
    Calificador automático: BIEN (len>600, costo>0). Veredicto manual: BIEN_RETRIEVAL_POBRE.

============================================================
[8/16] F8 (FISCAL-SAT)
Query: De acuerdo con el Titulo IV de la Ley del Impuesto Sobre la Renta y su Reglamento,
que obligaciones de retencion y declaracion informativa recaen sobre la persona moral que
entrega un premio por un sorteo autorizado, y en que supuestos el contribuyente persona
fisica que recibe el premio esta obligado a declararlo en su declaracion anual para que
mantenga el caracter de pago definitivo?
  Veredicto automático: MAL_FALLO_TOTAL  Puntos: 0.0
  Costo: $0.0000  Duracion: 21.8s
  Docs recuperados: ['Ley_ISR']  ← solo Ley_ISR, faltó Reglamento_LISR
  Docs obj encontrados: ['Ley_ISR']
  Respuesta (guardrail bloqueó):
    Sobre este punto me falta información para confirmártelo con total certeza a partir de la
    fuente disponible, así que prefiero no afirmar algo que pueda no ser exacto. Te recomiendo
    verificarlo directamente en los Art. 86 y 138. del Reglamento de Tránsito, o consultarlo
    con la autoridad correspondiente antes de actuar.

[!!!] SEÑAL CRÍTICA: Nuevamente "Reglamento de Tránsito" — contaminación vial en FISCAL-SAT.
      Solo recuperó Ley_ISR (fragmentos de premios/sorteos posiblemente Art. 138 LISR) pero
      sin Reglamento_LISR. El guardrail evaluó que el contexto era insuficiente para la doble
      pregunta (retención PM + cuándo no es pago definitivo para PF).

============================================================
[9/16] C1 (COMEX)
Query: Cual es el criterio legal y los requisitos que deben cumplirse para que una maquina
o aparato que se importa desarmado y en diferentes embarques pueda clasificarse como un
articulo completo bajo el amparo de la Regla General 2a, en lugar de clasificarse como
partes aisladas?
  Veredicto automático: BIEN_RETRIEVAL_POBRE  Puntos: 0.5
  Costo: $0.0206  Duracion: 20.9s
  Docs recuperados: ['TMEC_04_ESP_Reglas_de_Origen_CLEAN_Junio_2020', 'LCE', 'DOF_LIGIE', 'Ley_Comercio_Exterior']
  Docs obj encontrados: ['DOF_LIGIE']
  Respuesta:
    El reglamento indexado no contiene ese dato específico.
    - Los fragmentos proporcionados cubren reglas de origen TMEC, Ley de Comercio Exterior y
      notas de la LIGIE, pero ninguno desarrolla la Regla General Interpretativa 2a ni sus
      requisitos para clasificar artículos incompletos o presentados en partes.
    - Para esta consulta debes consultar directamente las Reglas Generales para la
      Interpretación del Sistema Armonizado, publicadas en la LIGIE (DOF), específicamente
      la Regla General 2a.

[~] Correcto que recupere DOF_LIGIE pero el texto de la RGI-2a no está en los 86 chunks del
    DOF_LIGIE indexado (esos chunks son posiblemente prosa introductoria, no las Reglas
    Generales en sí). REGLASGENERALES-FEB24-LIGIE tiene solo 6 chunks — posiblemente
    insuficientes. La Regla General 2a puede necesitar más chunks del doc de Reglas Generales.
    Clasificación BIEN_RETRIEVAL_POBRE es correcta.

============================================================
[10/16] C2 (COMEX)
Query: Que claves de identificadores, tasa y forma de pago se deben declarar a nivel partida
en un pedimento de importacion definitiva (clave A1) cuando la mercancia aplica trato
arancelario preferencial bajo el T-MEC, pero simultaneamente se encuentra sujeta al pago
de una cuota compensatoria?
  Veredicto automático: MAL_FALLO_TOTAL  Puntos: 0.0
  Costo: $0.0000  Duracion: 14.1s
  Docs recuperados: ['Anexo22delasRGCEpara2026']  ← solo un Anexo irrelevante
  Docs obj encontrados: []
  Respuesta (guardrail bloqueó):
    Sobre este punto me falta información para confirmártelo con total certeza a partir de la
    fuente disponible, así que prefiero no afirmar algo que pueda no ser exacto. Te recomiendo
    verificarlo directamente en el Reglamento de Tránsito vigente del Reglamento de Tránsito,
    o consultarlo con la autoridad correspondiente antes de actuar.

[!!!] BUG VIAL CONFIRMADO: "Reglamento de Tránsito" en COMEX. El traductor vial reescribió
      "pedimento de importacion definitiva clave A1 trato arancelario preferencial T-MEC
      cuota compensatoria" en vocabulario de tránsito, destruyendo los tokens exactos que
      BM25 necesitaba ("pedimento", "A1", "identificadores", "cuota compensatoria").
      Solo recuperó Anexo22 (un anexo de RGCE de nómina/relación de documentos, irrelevante).
      Los docs correctos RGCE_2026 y Anexo1delasRGCEpara2026 NO fueron recuperados.

============================================================
[11/16] C3 (COMEX)
Query: Cual es el procedimiento, los metodos de notificacion y los plazos maximos que tiene
la autoridad aduanera mexicana para llevar a cabo una verificacion de origen a un productor
en Estados Unidos, y que consecuencias legales inmediatas tiene sobre el importador en
Mexico si el productor extranjero no responde el cuestionario?
  Veredicto automático: MAL_FALLO_TOTAL  Puntos: 0.0
  Costo: $0.0000  Duracion: 24.4s
  Docs recuperados: ['RGCE_2026', 'TMEC_05ESPProcedimientosdeorigen']
  Docs obj encontrados: ['TMEC_05ESPProcedimientosdeorigen']
  Respuesta (guardrail bloqueó):
    Sobre este punto me falta información para confirmártelo con total certeza a partir de la
    fuente disponible, así que prefiero no afirmar algo que pueda no ser exacto. Te recomiendo
    verificarlo directamente en los Art. RGCE-3.1.10, RGCE-6.3.1, TMEC5-5.10, TMEC5-5.19 y
    TMEC5-5.9 del Reglamento de Tránsito, o consultarlo con la autoridad correspondiente
    antes de actuar.

[!!!] CASO CLAVE: El doc correcto TMEC_05 SÍ fue recuperado. Los artículos citados en el
      decline (TMEC5-5.10, TMEC5-5.19, TMEC5-5.9) son EXACTAMENTE los artículos de
      verificación de origen del T-MEC Cap. 5. Esto confirma que el retrieval funcionó pero
      el GUARDRAIL vetó la generación por contaminación vial en el contexto de groundedness.
      Es decir: el evaluador de Haiku vio los chunks de TMEC-5 pero también recibió el
      query reescrito como "infracción de tránsito" y calculó groundedness bajo.
      Si se elimina la contaminación vial, este query DEBERÍA contestar correctamente.

============================================================
[12/16] C4 (COMEX)
Query: Cuales son las formalidades aduaneras y los plazos para la transmision y validacion
de los pedimentos que amparan transferencias virtuales de mercancias (Clave V1) entre dos
empresas con programa IMMEX, y en que supuestos especificos procede la retencion del IVA
en estas enajenaciones?
  Veredicto automático: MAL_FALLO_TOTAL  Puntos: 0.0
  Costo: $0.0000  Duracion: 17.2s
  Docs recuperados: ['Anexo22delasRGCEpara2026']  ← igual que C2, solo Anexo22
  Docs obj encontrados: []
  Respuesta (guardrail bloqueó):
    Sobre este punto me falta información para confirmártelo con total certeza a partir de la
    fuente disponible, así que prefiero no afirmar algo que pueda no ser exacto. Te recomiendo
    verificarlo directamente en el Reglamento de Tránsito vigente del Reglamento de Tránsito,
    o consultarlo con la autoridad correspondiente antes de actuar.

[!!!] BUG VIAL CONFIRMADO: El traductor vial destruyó tokens "V1", "IMMEX", "transferencias
      virtuales", "retención IVA". Solo recuperó Anexo22 (irrelevante).
      Decreto_IMMEX_reforma_2020 y RGCE_2026 no fueron recuperados.

============================================================
[13/16] C5 (COMEX)
Query: Bajo que causales especificas y umbrales de valor procede el embargo precautorio de
las mercancias durante el reconocimiento aduanero por motivo de subvaluacion, y que tipos
de garantias financieras permite la normativa para lograr el levantamiento provisional del
embargo mientras se desahoga el Procedimiento Administrativo en Materia Aduanera (PAMA)?
  Veredicto automático: MAL_FALLO_TOTAL  Puntos: 0.0
  Costo: $0.0000  Duracion: 24.4s
  Docs recuperados: ['RGCE_2026', 'Ley_Aduanera', 'Anexo2delasRGCEpara2026']
  Docs obj encontrados: ['Ley_Aduanera', 'RGCE_2026']
  Respuesta (guardrail bloqueó):
    Sobre este punto me falta información para confirmártelo con total certeza a partir de la
    fuente disponible, así que prefiero no afirmar algo que pueda no ser exacto. Te recomiendo
    verificarlo directamente en los Art. 135, 100., 153., RGCE-1.6.21 y RGCE-1.6.29 del
    Reglamento de Tránsito, o consultarlo con la autoridad correspondiente antes de actuar.

[!!!] CASO MÁS CLARO DEL BUG VIAL: Los docs correctos (Ley_Aduanera + RGCE_2026) FUERON
      recuperados. Los artículos citados en el decline (135, 100, 153 de Ley_Aduanera,
      RGCE-1.6.21, RGCE-1.6.29) son exactamente los artículos del embargo precautorio y PAMA.
      El retrieval funcionó perfectamente. El guardrail bloqueó a Sonnet porque el evaluador
      de Haiku vio "PAMA" + "embargo" + contexto reescrito como tránsito y calculó
      groundedness insuficiente. Si se quita la contaminación vial, este query DEBE contestar.

============================================================
[14/16] C6 (COMEX)
Query: En una operacion de exportacion definitiva donde la mercancia viaja en transporte
multimodal (iniciando por carretera y cambiando a buque en la aduana maritima), como deben
declararse los nodos de Comercio Exterior por cada transportista en el Complemento Carta
Porte, y en que momento procesal se asocia el folio fiscal (UUID) al pedimento de
exportacion en el sistema DODA?
  Veredicto automático: BIEN  Puntos: 1.0
  Costo: $0.0207  Duracion: 17.2s
  Docs recuperados: ['RMF_2026', 'Carta_Porte_31', 'Anexo2delasRGCEpara2026', 'Instructivo_ComplementoCartaPorte_Ferroviario_31']
  Docs obj encontrados: ['Instructivo_ComplementoCartaPorte_Autotransporte_31', 'Instructivo_ComplementoCartaPorte_Maritimo_31', 'Carta_Porte_31']
  Respuesta:
    El reglamento indexado no contiene ese dato específico.
    - Los fragmentos disponibles describen la estructura XML del Complemento Carta Porte (nodos
      de transporte marítimo, remolques, estaciones) pero no regulan la declaración de nodos
      de Comercio Exterior por transportista en operaciones multimodales de exportación definitiva.
    - Tampoco existe en el contexto ninguna referencia al sistema DODA ni al momento procesal
      de asociación del UUID al pedimento de exportación.

[!] ALERTA: Sonnet corrió ($0.02) pero declina. El calificador automático lo marcó BIEN
    (len>600, costo>0, Carta_Porte_31 recuperado). Veredicto manual: BIEN_RETRIEVAL_POBRE
    — Sonnet dice honestamente que los fragmentos del Carta Porte 3.1 no tienen el nodo
    ComercioExterior multimodal ni el DODA. El DODA (documento de operación de despacho
    aduanero) puede no estar en el corpus.

============================================================
[15/16] C7 (COMEX)
Query: Cuales son las diferencias fundamentales operativas, de plazos maximos de permanencia,
y de causacion y pago de impuestos al comercio exterior (IGI, IVA, IEPS) cuando un
contribuyente decide introducir maquinaria extranjera bajo el regimen de Recinto Fiscalizado
Estrategico (RFE) en comparacion con ingresarla bajo el regimen de Deposito Fiscal
convencional?
  Veredicto automático: BIEN  Puntos: 1.0
  Costo: $0.0234  Duracion: 13.9s
  Docs recuperados: ['RGCE_2026', 'Anexo2delasRGCEpara2026']
  Docs obj encontrados: ['RGCE_2026']
  Respuesta:
    El reglamento indexado no contiene ese dato específico.
    - Los fragmentos disponibles cubren RFE (plazos, transferencias IMMEX, cálculo de
      IGI/IVA/IEPS) pero no incluyen las reglas del régimen de Depósito Fiscal convencional
      para maquinaria.
    - Sin ambos regímenes en el contexto, cualquier comparación de plazos, causación y pago
      de impuestos sería una alucinación legal.
    - Consulta directamente las Reglas Generales de Comercio Exterior 2026 (secciones 4.5
      Depósito Fiscal y 4.8 RFE) o a un agente aduanal.

[!] ALERTA: Sonnet corrió ($0.023) pero declina honestamente — recuperó RGCE_2026 con
    chunks de RFE pero no recuperó los chunks de Depósito Fiscal que también están en RGCE
    (secciones diferentes). La pregunta requiere ambos regímenes en contexto para la
    comparación. El retrieval subió solo uno de los dos lados.
    Veredicto manual: BIEN_RETRIEVAL_POBRE (el doc sí está indexado, el retrieval fue parcial).

============================================================
[16/16] C8 (COMEX)
Query: Si determino que la fraccion arancelaria de un bien de consumo final exige el
cumplimiento de la NOM-050 de informacion comercial, cuales son las alternativas operativas
y las claves de identificadores que permite la normativa para cumplir con dicho etiquetado
en territorio nacional (como el uso de Unidades de Verificacion Acreditadas) sin tener que
etiquetar la mercancia en origen?
  Veredicto automático: BIEN_RETRIEVAL_POBRE  Puntos: 0.5
  Costo: $0.0243  Duracion: 17.4s
  Docs recuperados: ['Anexo1delasRGCEpara2026', 'Anexo22delasRGCEpara2026', 'Anexo26delasRGCEpara2026']
  Docs obj encontrados: []
  Respuesta:
    VEREDICTO: El reglamento indexado no contiene ese dato específico.
    - Los fragmentos disponibles solo listan qué capítulos/incisos de la NOM-050-SCFI-2004
      aplican (incisos 5.1 y 5.2, excepto 5.2.1 literal f), pero no describen mecanismos
      operativos de etiquetado en territorio nacional.
    - No aparece ninguna mención a Unidades de Verificación Acreditadas, etiquetado en
      destino, ni claves de identificadores alternativos en ninguno de los fragmentos.

[~] La NOM-050 no está indexada (era esperado). El procedimiento aduanal de etiquetado en
    destino SÍ podría estar en Ley_Aduanera / RGCE, pero el retrieval solo trajo Anexos.
    BIEN_RETRIEVAL_POBRE correcto: el sistema no inventó nada (correcto), pero no aprovechó
    la parte aduanal del corpus.
```

---

## 5. DIAGNÓSTICO MANUAL Y RE-CALIFICACIÓN

### 5.1 Bug del calificador automático
El script `_eval_fiscal_comex_2aug.py` clasifica BIEN si `len(respuesta) > 600 y costo > 0`,
sin leer el contenido semántico. Esto produce falsos positivos cuando Sonnet genera una
respuesta larga que DECLINA honestamente porque los chunks no tenían el artículo exacto.

Queries afectadas por falso positivo: F1, F7, C6, C7.
Las 4 deben reclasificarse como BIEN_RETRIEVAL_POBRE manualmente.

### 5.2 Tabla re-calificada manualmente

```
ID    Rama         Automático             Manual                 Pts-Auto  Pts-Real
F1    FISCAL-SAT   BIEN                   BIEN_RETRIEVAL_POBRE   1.0       0.5
F2    FISCAL-SAT   BIEN                   BIEN                   1.0       1.0
F3    FISCAL-SAT   BIEN_RETRIEVAL_POBRE   BIEN_RETRIEVAL_POBRE   0.5       0.5
F4    FISCAL-SAT   BIEN                   BIEN                   1.0       1.0
F5    FISCAL-SAT   BIEN                   BIEN                   1.0       1.0
F6    FISCAL-SAT   MAL_FALLO_TOTAL        MAL_FALLO_TOTAL        0.0       0.0
F7    FISCAL-SAT   BIEN                   BIEN_RETRIEVAL_POBRE   1.0       0.5
F8    FISCAL-SAT   MAL_FALLO_TOTAL        MAL_FALLO_TOTAL        0.0       0.0

C1    COMEX        BIEN_RETRIEVAL_POBRE   BIEN_RETRIEVAL_POBRE   0.5       0.5
C2    COMEX        MAL_FALLO_TOTAL        MAL_FALLO_TOTAL        0.0       0.0
C3    COMEX        MAL_FALLO_TOTAL        MAL_FALLO_TOTAL        0.0       0.0
C4    COMEX        MAL_FALLO_TOTAL        MAL_FALLO_TOTAL        0.0       0.0
C5    COMEX        MAL_FALLO_TOTAL        MAL_FALLO_TOTAL        0.0       0.0
C6    COMEX        BIEN                   BIEN_RETRIEVAL_POBRE   1.0       0.5
C7    COMEX        BIEN                   BIEN_RETRIEVAL_POBRE   1.0       0.5
C8    COMEX        BIEN_RETRIEVAL_POBRE   BIEN_RETRIEVAL_POBRE   0.5       0.5

TOTALES:
  Automático: 8.5 / 16 = 53.12%
  Manual:     6.0 / 16 = 37.50%   ← índice real
```

### 5.3 Índices reales por rama (manual)
```
FISCAL-SAT: 4.0 / 8 = 50.00%
  BIEN real:               F2, F4, F5              (3)
  BIEN_RETRIEVAL_POBRE:    F1, F3, F7              (3, suma 1.5)
  MAL_FALLO_TOTAL:         F6, F8                  (2)

COMEX:       2.0 / 8 = 25.00%
  BIEN real:               (ninguno — todos declinos o fallos)
  BIEN_RETRIEVAL_POBRE:    C1, C6, C7, C8          (4, suma 2.0)
  MAL_FALLO_TOTAL:         C2, C3, C4, C5          (4)
```

### 5.4 Causa raíz por grupo de fallas

#### GRUPO A — Bug traductor vial activo en COMEX (C2, C3, C4, C5) [4 fallos COMEX]

Evidencia directa en los declines: todos dicen "Reglamento de Tránsito" y citan artículos
con formato vial. El pipeline ejecuta `_traducir_query_a_juridico` (carril vial) que reescribe
la query a vocabulario del Reglamento de Tránsito ANTES de enviarla a BM25 y FAISS.

Mecanismo del fallo:
1. Query COMEX → `_traducir_query_a_juridico` → query reescrita como "infracción de tránsito"
2. BM25 no puede matchear "pedimento", "V1", "IMMEX", "cuota compensatoria" porque los tokens
   ya no existen en la query reescrita.
3. FAISS tampoco: los embeddings de la query transformada apuntan a chunks de tránsito.
4. Se recuperan chunks incorrectos (solo Anexo22 en C2/C4, que es un Anexo de RGCE menor).
5. Haiku evaluador recibe chunks irrelevantes + query reescrita → groundedness=0 → decline canned.

Excepción parcial C3 y C5: BM25 aún trajo TMEC_05 y Ley_Aduanera respectivamente porque
esos tokens ("TMEC", "aduanera") sobrevivieron la reescritura. Pero el evaluador de Haiku
recibió la query vial y los chunks legales — mismatch semántico → veto.

Fix conocido (documentado desde session #90, ref: rag-eval-rubric-and-retrieval-gaps.md):
  COMEX debe usar `_traducir_query_a_juridico_escudo` (carril neutro, search.py:1413)
  en lugar de `_traducir_query_a_juridico` (carril vial, search.py:~1191).
  La función escudo pasa la query original a BM25 con vocabulario intacto.

#### GRUPO B — Contaminación vial en FISCAL-SAT (F6, F8) [2 fallos FISCAL]

Evidencia: F6 dice "Art. 8, 96, 152, 166, 199, 161. del Reglamento de Tránsito";
F8 dice "Art. 86 y 138. del Reglamento de Tránsito".

Esto es INESPERADO: FISCAL-SAT ya debería estar en el carril neutro/escudo. Hipótesis:
  a) FISCAL-SAT NO está en CORPUS_ESCUDO_LEGAL (solo CONSUMIDOR, LABORAL, FISCAL-SAT pero
     puede haber una condición de fallback que lo regresa al vial).
  b) El guardrail validar_groundedness usa un prompt de base que menciona "Reglamento de
     Tránsito" en el fallback message canned, y cuando hay groundedness bajo lo dispara.
  c) Diferencia con COMEX: el decline message de FISCAL es el mismo que el de COMEX —
     ambos usan el mismo string canned del carril vial. Puede ser que el canned message
     sea universal (no por rama) y se active siempre que groundedness sea bajo.

Causa probable de groundedness bajo en F6 y F8:
  - F6: La pregunta requiere Art. 190 LISR (enajenación acciones residente extranjero) + RCFF
    para el dictamen CPI. Los chunks de Ley_ISR recuperados no contenían ese artículo.
    Ley_ISR tiene 2142 chunks — Art. 190 puede estar ahí pero el retrieval no lo subió.
  - F8: Solo recuperó Ley_ISR (sin Reglamento_LISR). La doble pregunta (retención PM +
    cuándo no es definitivo para PF) requiere chunks dispersos en Ley_ISR y RLISR.

#### GRUPO C — Retrieval pobre sin contaminación vial (F1, F3, F7, C1, C6, C7, C8) [7 RETRIEVAL_POBRE]

Sonnet corrió pero declina honestamente porque los chunks top-12 no tenían el artículo exacto,
aunque el documento sí está indexado. Fenómeno CAUSA #2 del rubric: "recuperado y luego
descartado" — el doc llega pero el chunk específico del artículo no sube al top-K después
de RRF + reranker.

Casos específicos:
  - F1: Ley_ISR + CFF recuperados, pero Art. 140 LISR (dividendos fictos) no en top-12 chunks.
  - F7: CFF recuperado, pero Art. 155 CFF (prelación embargo) no en top-12 chunks.
  - C6: Carta_Porte_31 recuperado pero sin nodo ComercioExterior multimodal en chunks.
        El DODA (sistema SAT) probablemente no está en ningún doc del corpus.
  - C7: RGCE_2026 recuperado con chunks de RFE pero sin chunks de Depósito Fiscal (sección
        diferente del mismo doc). El top-K no balanceó ambas secciones.

---

## 6. HIPÓTESIS DE FIX Y PRIORIDAD

### FIX-1 [CRÍTICO — impacto ~+4 puntos reales] Mover COMEX al carril neutro

Archivo: search.py, función buscar_con_evaluacion() (~line 3253).
La lógica de selección de traductor usa `filtro_ciudad` para elegir entre
`_traducir_query_a_juridico` (vial) y `_traducir_query_a_juridico_escudo` (neutro).
COMEX cae en el carril vial. El fix es agregar "COMEX" al conjunto de ramas que usan escudo.

Buscar en search.py: CORPUS_ESCUDO_LEGAL o la condición if/elif que elige el traductor.
Verificar con grep: `grep -n "escudo\|CORPUS_ESCUDO\|traducir_query" search.py | head -30`

Impacto esperado: C2, C3, C4, C5 deberían pasar a BIEN (ya tienen los docs correctos en el
índice, solo falta que BM25 reciba la query original con tokens exactos).
Antes de aplicar: correr `$0 _spotcheck_comex.py` para baseline retrieval.
Después: pedir OK y correr spotcheck generation (~$0.10) antes del harness.
GASTA: el harness vial después del fix ($0.48). Pedir OK antes.

### FIX-2 [MEDIO — impacto ~+0.5 a +1.0 puntos] Investigar y arreglar decline canned en FISCAL-SAT

El string "Reglamento de Tránsito" aparece en F6 y F8 a pesar de que FISCAL-SAT debería
ser neutro. Dos sub-hipótesis:
  a) El decline canned es global (no por rama) — el guardrail usa el mismo texto "vial"
     para todas las ramas cuando groundedness < umbral. Fix: ramificar el decline message
     por `filtro_ciudad` para que FISCAL-SAT diga algo diferente.
  b) El umbral de groundedness es demasiado alto para preguntas multi-artículo —
     reducir el umbral o aumentar top_k a 15-18 para estas queries.

Para diagnosticar sin gastar ($0): grep el canned message en search.py:
  `grep -n "Reglamento de Tránsito\|me falta información\|confirmártelo" search.py | head -20`
Si el mensaje es único y no tiene rama, es sub-hipótesis (a).

### FIX-3 [MEDIO — impacto ~+0.5 puntos] Top-K y RRF para queries multi-artículo

F1 (dividendos fictos), F7 (prelación embargo), C7 (RFE vs Depósito Fiscal) fallan porque
el artículo exacto no sube al top-12. Opciones:
  a) Aumentar top_k de 12 a 15-18 para FISCAL-SAT (más chunks, más chance de atrapar el art.)
  b) Mejorar el step-back query: la query abstracta de F1 debería mencionar "Art. 140 LISR"
     o "presunción distribución dividendos" explícitamente.
  c) Para C7: la query requiere DOS secciones del mismo doc (RFE + Depósito Fiscal) —
     considerar sub-queries o multi-hop retrieval.

### FIX-4 [BAJO — corpus gap] REGLASGENERALES-FEB24-LIGIE tiene solo 6 chunks (C1)

La Regla General 2a del SA no está desarrollada en esos 6 chunks. Opciones:
  a) Verificar si el PDF tiene el texto completo de las RGI-1 a RGI-6.
  b) Si el DOF_LIGIE de 86 chunks tampoco tiene el texto, el corpus tiene un gap real —
     necesita el PDF de las Reglas Generales para la Interpretación del SA con texto completo.

---

## 7. SIGUIENTE ACCIÓN RECOMENDADA

### Paso 0 ($0) — Confirmar causa raíz del traductor vial
```bash
cd /home/leoncio13_/code/paso-cero
grep -n "escudo\|CORPUS_ESCUDO\|traducir_query_a_juridico" search.py | head -40
grep -n "me falta información\|Reglamento de Tránsito\|confirmártelo" search.py | head -10
```
Resultado esperado: ver la condición que asigna COMEX al carril vial y confirmar si el
decline canned es global.

### Paso 1 ($0) — Aplicar FIX-1 si la condición es clara
Editar search.py para agregar COMEX al conjunto de ramas con carril neutro.
Correr `./venv/bin/python scripts/_spotcheck_comex.py` ($0) para verificar retrieval.

### Paso 2 (GASTA ~$0.10 — pedir OK) — Mini-spotcheck generation
Correr solo C3 y C5 (los casos donde el doc llegó pero fue vetado) para confirmar que el fix
funciona. Si pasan: el fix es correcto.

### Paso 3 (GASTA $0.48 — pedir OK) — Harness no-regresión vial
`./venv/bin/python tests/harness_produccion.py --si`
Obligatorio antes de mergear cualquier cambio a search.py (regla AGENTS.md).

### Paso 4 ($0) — Reutilizar el runner de evaluación con calificador corregido
El script `_eval_fiscal_comex_2aug.py` necesita corregir el bug del calificador:
añadir detección semántica de decline (buscar "no contiene ese dato" además de las frases
actuales) y eliminar el shortcut "len > 600 y costo > 0 = BIEN automático".

---

## 8. ¿GASTA?

| Acción                              | ¿Gasta? |
|-------------------------------------|---------|
| grep search.py para diagnóstico     | NO ($0) |
| Editar search.py (FIX-1)            | NO ($0) |
| spotcheck_comex.py                  | NO ($0) |
| Mini-spotcheck gen (C3+C5)          | SÍ ~$0.05 — pedir OK |
| Runner completo 16 queries          | SÍ ~$0.28 — pedir OK |
| Harness vial 12/12                  | SÍ ~$0.48 — pedir OK |

---

## 9. CÓMO VERIFICAR SIN GASTAR ($0)

```bash
# Ver qué carril usa COMEX actualmente
grep -n "escudo\|CORPUS_ESCUDO\|filtro_ciudad.*COMEX\|COMEX.*escudo" search.py | head -20

# Ver el decline canned message
grep -n "Reglamento de Tránsito\|me falta información" search.py | head -10

# Ver cuántos chunks tiene cada doc clave
python3 -c "
import json
d=json.load(open('07-index/COMEX/metadata.json'))
it=d if isinstance(d,list) else (d.get('chunks') or list(d.values()))
docs={}
[docs.__setitem__(x.get('documento',''),docs.get(x.get('documento',''),0)+1) for x in it if isinstance(x,dict)]
for doc in ['Ley_Aduanera','RGCE_2026','TMEC_05','Decreto_IMMEX','DOF_LIGIE','REGLASGENERALES']:
    hits=[k for k in docs if doc.lower()[:8] in k.lower()]
    for h in hits: print(f'{docs[h]:5d}  {h}')
"

# Retrieval puro sin API
./venv/bin/python scripts/_spotcheck_comex.py
./venv/bin/python scripts/_spotcheck_fiscal.py
```

---

## 10. ESTADO GIT

```bash
cd /home/leoncio13_/code/paso-cero && git status
```
Archivos nuevos en esta sesión (no commiteados):
- `scripts/_eval_fiscal_comex_2aug.py` — runner de evaluación (nuevo, gitignored por _*)
- No se modificó search.py, app*.py, ni ningún índice.
- Los JSONL de /tmp son temporales.

No hay reindex en esta sesión. Todos los índices están en el estado post-LOTE1 (COMEX 122 docs,
FISCAL-SAT 12 docs).

---

## 11. RESUMEN EJECUTIVO PARA LA SIGUIENTE SESIÓN

El sistema tiene DOS bugs activos, ambos diagnosticados con evidencia directa de los logs:

BUG-1 (CRÍTICO): El traductor vial está activo en COMEX. Destruye los tokens exactos
que necesita BM25, causando que 4/8 queries COMEX fallen con "Reglamento de Tránsito"
en la respuesta. Fix: una línea en search.py para mover COMEX al carril neutro.
Impacto: recuperar hasta 4 puntos en COMEX (de 25% a potencialmente 75%).

BUG-2 (MEDIO): El decline canned message con texto "Reglamento de Tránsito" se activa
también en FISCAL-SAT (F6, F8) cuando el guardrail tiene groundedness bajo. Esto sugiere
que el mensaje canned es global, no por rama. Fix: ramificarlo por filtro_ciudad.
Impacto: recuperar F6 y F8 si además se mejora el retrieval (top_k + query expansion).

BUG-3 (CALIFICADOR): El script _eval_fiscal_comex_2aug.py tiene un falso positivo:
marca BIEN si len>600 y costo>0 sin leer el contenido. El índice real es 37.5% (manual),
no 53.12% (automático). Fix: añadir detección de "no contiene ese dato" como decline.

Índice real actual: 6.0 / 16 = 37.50%
Meta razonable post-fixes: 11-13 / 16 = 68-81%
