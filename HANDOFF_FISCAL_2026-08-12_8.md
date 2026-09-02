# HANDOFF FISCAL 2026-08-12_8 — AUDITORÍA e2e DE PRODUCCIÓN (13 logs) + PLAN LABORAL

Fecha: 2026-08-12
Track: RETRIEVAL escudo · FISCAL-SAT (foco) + apertura de rama LABORAL
Cadena de handoffs: _6 (causa raíz) → _7 (cierre PALANCA 3, confirmación pagada e2e) →
  **_8 (este: auditoría de los 13 logs reales de :8501 tras el fix + roadmap LABORAL)**
Contador: serie temática FISCAL (NO la serie plana obsoleta de 97). Sucede al _7.
Modelo: Sonnet basta.
Regla AGENTS.md #6: toda afirmación verde/roja lleva comando + evidencia verbatim.

═══════════════════════════════════════════════════════════════════════════════
## 0. TL;DR — 60 SEGUNDOS
═══════════════════════════════════════════════════════════════════════════════

- QUÉ SE HIZO: auditoría $0 de las 13 consultas reales corridas en Streamlit :8501 el
  2026-08-12 (15:12–15:36Z, 8 FISCAL-SAT + 5 COMEX), post-PALANCA 3. Método: leer
  `logs/consultas_legal.jsonl` y CRUZAR cada cita de la respuesta contra el TEXTO REAL de
  los chunks recuperados (`07-index/<RAMA>/metadata.json`), NO contra el campo `articulo`
  (confound conocido, FIX #28).
- VEREDICTO 2 EJES:
    SEGURIDAD (anti-alucinación) = VERDE. 0 alucinaciones puras, 0 bloqueos de guardrail,
      0 firma vial en COMEX. Toda tesis citada estaba en el pool; todo número citado estaba
      en el contexto.
    RECALL/PRECISIÓN DE CITA = AMARILLO-VERDE. 10/13 fundadas correctamente. 3 defectuosas,
      ninguna de seguridad: 1 cita mal-atribuida, 1 falso-decline total, 1 falso-decline parcial.
- PALANCA 3 CONFIRMADA EN PRODUCCIÓN REAL (no solo batería): el articulado-ley llega a
  Sonnet y lo cita. FISCAL-SAT respondió sustantivo en 7/8 (el 8º fue slang, ver P2).
- 3 PATRONES CAUSA RAÍZ identificados (transferibles a TODAS las ramas escudo).
- LABORAL: FAISS existe (4604 vec) pero INCOMPLETO (3 de 6 docs) y SIN índice
  -JURISPRUDENCIA. Roadmap $0-first al final.

═══════════════════════════════════════════════════════════════════════════════
## 1. MÉTODO DE LA AUDITORÍA (re-ejecutable, $0)
═══════════════════════════════════════════════════════════════════════════════

Fuente: `logs/consultas_legal.jsonl` (lo escribe `app_legal.registrar_consulta`, 40 entradas
totales; auditadas las últimas 13). Cada entrada trae: query, respuesta íntegra,
documentos, articulos_recuperados, chunks_ids, costo, latencia, bloqueado, suficiente.

Cruce de groundedness (el que importa): por cada respuesta, extraer las citas (Art. N y
claves de tesis) y verificar que el chunk correspondiente ESTUVO recuperado leyendo su
`texto` real desde el metadata.json de FISCAL-SAT/COMEX (+ sus -JURISPRUDENCIA). Se cargan
los ids de chunks_ids y se lee documento/articulo/texto. Esto detecta el falso-grounding
que el campo `articulo` esconde (FIX #28).

REGLA DE ORO REAFIRMADA: juzgar SIEMPRE por firma de TEXTO del chunk, nunca por el label
`articulo` ni por el clasificador automático de la batería (da falsos positivos, _5/_7).

═══════════════════════════════════════════════════════════════════════════════
## 2. RESULTADO POR CONSULTA (13/13)
═══════════════════════════════════════════════════════════════════════════════

FISCAL-SAT (8):
| # | tema                              | veredicto              | nota |
|---|-----------------------------------|------------------------|------|
| 1 | resp. solidaria accionista minor. | FUNDADA ✓              | 26-X CFF recuperado y bien usado |
| 2 | fusión / amortización pérdidas    | FUNDADA ✓              | 58 LISR + 69-B Bis CFF SÍ en contexto (chunk 3be6daec) |
| 3 | REPSE / retención IVA             | FUNDADA ✓              | 32/15 LIVA ok; declara honesto gap 15-D CFF/LFT |
| 4 | beneficiario controlador          | FUNDADA ✓              | 32-B CFF + tesis 18/2024 ok; honesto sobre "imposibilidad material" |
| 5 | deducción marketing / art.27 LISR | ⚠ CITA MAL-ATRIBUIDA   | ver Patrón 1 |
| 6 | embargo con interventor a caja    | FUNDADA ✓              | 100 Regl.CFF + tesis XVI.1o.A.T.21 ok |
| 7 | "que debo hacer para ser RESICO"  | ✗ FALSO DECLINE        | ver Patrón 2 |
| 8 | "...régimen simplificado confianza"| FUNDADA ✓             | 113-E/113-G ISR + reglas RMF (misma pregunta que #7, sin slang) |

COMEX (5):
| #  | tema                             | veredicto              | nota |
|----|----------------------------------|------------------------|------|
| 9  | aranceles piedras preciosas      | DECLINE CORRECTO ✓     | arancel=dato-duro fuera de FAISS por diseño; no inventó tasas |
| 10 | multa por identificador pedimento| FUNDADA parcial ✓      | 176 LA (del rubro tesis 2a./J.40/2022) + honesto sobre 152/153/184 no indexados |
| 11 | NOM en reconocimiento aduanero   | FUNDADA parcial ✓      | RGCE-3.7.7 ok; honesto sobre lo que falta |
| 12 | regalías / valor en aduana       | ⚠ FALSO DECLINE PARCIAL| ver Patrón 3 |
| 13 | T-MEC discrepancias de origen    | FUNDADA ✓              | TMEC5-5.4 + RGCE-5.1.4 ok |

TOTAL: 10/13 fundadas · 0 alucinaciones · 0 bloqueos guardrail.

═══════════════════════════════════════════════════════════════════════════════
## 3. LOS 3 PATRONES CAUSA RAÍZ (transferibles a todas las ramas escudo)
═══════════════════════════════════════════════════════════════════════════════

### PATRÓN 1 — FALSO-GROUNDING POR REFERENCIA CRUZADA  [consulta 5]  (PRIORIDAD ALTA)
SÍNTOMA: la respuesta a la deducción de marketing (art. 27 LISR) es sustantivamente correcta
y cita bien la tesis 1a./J. 75/2025 (recuperada), PERO estampa "FUENTE: Art. 80 Ley ISR".
EVIDENCIA (chunk 11f8bd74, doc=Reglamento_LISR art=137): el texto dice literalmente
"Para efectos del artículo 80, párrafos penúltimo y último de la Ley..." → el "80" es una
REFERENCIA CRUZADA dentro del Reglamento art. 137, NO el articulado que responde. El Art. 27
LISR (lo que pedía la query) NO se recuperó.
CAUSA: el guardrail `validar_groundedness` valida por NÚMERO presente en el contexto (suelto),
sin atarlo a SU documento. Un número citado dentro de otra norma pasa el filtro. El Art. 80
LISR real regula PERSONAS MORALES CON FINES NO LUCRATIVOS — no tiene que ver con el caso.
RIESGO: es el más peligroso legalmente — le da al abogado un fundamento REAL pero EQUIVOCADO.
FIX PROPUESTO ($0, gated escudo): en la cosecha del lado-respuesta de `validar_groundedness`,
atar el ID al par (documento, artículo) del chunk donde aparece, no al número suelto. Un
número que solo aparece como cita-cruzada dentro de OTRO documento no cuenta como grounding
de una FUENTE afirmada de ese documento. Reutiliza `router/legal_ids.py` (R2 ya cosecha
esquemas; falta el eje documento). VALIDAR con probe $0 de replay sobre la consulta 5 antes
de tocar generación.

### PATRÓN 2 — RECALL POR SLANG / ACRÓNIMO  [consultas 7 vs 8]  (PRIORIDAD MEDIA)
SÍNTOMA: "que debo hacer para ser RESICO" → DECLINA (costo $0, remite a arts. genéricos
14/31/43 irrelevantes). La MISMA pregunta como "...régimen simplificado de confianza" [8] →
responde perfecto (113-E/113-G ISR + reglas RMF).
CAUSA: idéntica a la ceguera de metadata / recall-por-slang ya documentada en el skill
paso-cero-platform. El acrónimo "RESICO" no sube el 113-E ISR al top; el nombre completo sí.
El chunk existe y es recuperable; el problema es el matching léxico/semántico de la query corta.
FIX PROPUESTO ($0, gated escudo): normalizar/expandir acrónimos fiscales en la query ANTES
del retrieval de ley (resico→régimen simplificado de confianza; EFOS/EDOS→69-B; DIOT, etc.).
Diccionario pequeño de acrónimos→forma-canónica, aplicado en el carril escudo antes de FAISS/BM25.
NO tocar la traducción vial. Medir con harness recall@12 $0 (tests/harness_slang_recall.py,
extender banco_slang.json con la variante-acrónimo).

### PATRÓN 3 — SOBRE-DECLIVE (Sonnet no ve texto que SÍ tiene)  [consulta 12]  (PRIORIDAD MEDIA)
SÍNTOMA: en regalías/valor en aduana afirma "el Art. 65 —cuyo texto no está en los fragmentos
disponibles—". FALSO.
EVIDENCIA (chunk 771f9b92, label=63-A pero el texto empieza "ARTICULO 65. El valor de
transacción de las mercancías importadas comprenderá, además del precio pagado, el importe de
los siguientes cargos..."): el Art. 65 LA —exactamente los gastos incrementables que pedía la
query— SÍ estaba recuperado. Sonnet sobre-declinó teniendo el texto.
CAUSA: (a) el label `articulo` del chunk dice "63-A" mientras el cuerpo es el 65 (chunking de
label impreciso, mismo confound FIX #28 pero visto desde la generación); (b) Sonnet se fía del
encabezado/label del fragmento y no reconoce el articulado embebido. Es lo CONTRARIO a alucinar:
pierde respuestas que tiene.
FIX PROPUESTO: es aguas-arriba (chunking) + prompt. Barato: en el prompt de `generar_respuesta`,
instruir explícitamente que el articulado aplicable puede estar en el CUERPO del fragmento aunque
el encabezado indique otro número. Estructural: re-derivar el label `articulo` del primer
"ARTÍCULO N" del cuerpo (parche de metadata $0, sin reindex FAISS — solo reescribe el campo).

NOTA COMÚN: los 3 patrones ayudan a TODAS las ramas escudo (COMEX/FISCAL/CONSUMIDOR/LABORAL),
no solo a FISCAL. P1 y P3 comparten raíz con el confound de metadata `articulo` (FIX #28):
el label es RALO/INESTABLE, hay que anclar a TEXTO. P2 es el recall-por-slang del skill.

═══════════════════════════════════════════════════════════════════════════════
## 4. ESTADO DE FISCAL-SAT (foco de este handoff)
═══════════════════════════════════════════════════════════════════════════════

FAISS FISCAL-SAT: 21141 vec / 12 docs. -JURISPRUDENCIA: 3071 tesis. PALANCA 3 ON en prod.
Veredicto operativo: LISTO PARA DEMO/PILOTO. 7/8 consultas fiscales sustantivas fundadas,
0 alucinaciones. Los 2 defectos fiscales (P1 cita, P2 slang) son de PRECISIÓN, no de seguridad.
Cobertura conocida faltante (NO urgente, es corpus no ranking): ISR 167-168 (asistencia técnica
a residentes en extranjero, decline N6 del _7).

RECOMENDACIÓN DE ORDEN para FISCAL:
1. P1 (cita mal-atribuida) — mayor riesgo legal, $0, probe de replay sobre consulta 5.
2. P2 (slang RESICO) — pierde consultas triviales muy comunes, $0, diccionario acrónimos.
3. P3 (sobre-declive) — parche de prompt $0; el re-label de metadata es opcional.

═══════════════════════════════════════════════════════════════════════════════
## 5. ROADMAP LABORAL — "que ese FAISS funcione"  ($0-first)
═══════════════════════════════════════════════════════════════════════════════

ESTADO ACTUAL (verificado 2026-08-12 leyendo 07-index/LABORAL/metadata.json):
  FAISS LABORAL = 4604 vec, articulo poblado 4604/4604, 3 docs indexados:
    LFT (3081) · LSS (1102) · LIFNVT/INFONAVIT (421).
  raw_pdfs disponibles NO indexados: LFTSE.pdf, LISSSTE.pdf, NOM-035-STPS-2018.pdf.
  NO existe índice 07-index/LABORAL-JURISPRUDENCIA/ → tesis laborales = 0 (el gate por
    existencia del índice hace que _recuperar_tesis_juris devuelva [] para LABORAL, inerte).
  LABORAL YA está en CORPUS_ESCUDO_LEGAL y ES escudo → PALANCA 2/3 y los 3 fixes lo cubren
    automáticamente por el gate _es_escudo. NO hay que re-cablear el pipeline.

LO QUE FALTA PARA "FUNCIONE BIEN":
  (a) COBERTURA: indexar LFTSE + LISSSTE + NOM-035 (append incremental a la rama viva, NO
      rebuild — mismo patrón que NOMs COMEX: faiss IndexFlatIP.add + append metadata + backup).
  (b) MEDICIÓN $0 ANTES de gastar: banco de slang laboral (tests/banco_slang.json ya tiene 3
      entradas LABORAL) + harness_slang_recall.py --tag laboral_baseline. Anclar gold por
      HUELLA DE TEXTO, no por label articulo (regla FIX #28).
  (c) JURISPRUDENCIA (opcional, fase 2): si se quiere buscador de tesis laborales, replicar el
      patrón COMEX/FISCAL -JURISPRUDENCIA (índice separado + append JSONL). La UI de app_legal
      lo absorbe agregando la rama a RAMAS_JURIS_FAISS.

SECUENCIA PROPUESTA (pedir OK antes de cualquier paso que gaste):
  1. [$0] Diag de recall laboral por TEXTO: correr harness_slang_recall.py sobre las 3 queries
     LABORAL existentes → baseline. Ver si LFT/LSS/INFONAVIT ya responden.
  2. [$0] Confirmar qué preguntas laborales típicas caen fuera por falta de LFTSE/LISSSTE/NOM-035.
  3. [GASTA poco, pedir OK] Append incremental de los 3 PDFs faltantes (NO rebuild). Backup previo.
  4. [$0] Re-correr harness recall → medir delta.
  5. [GASTA, pedir OK] Batería pagada e2e de ~8 queries laborales (patrón _bateria_palanca2_fiscal),
     lectura MANUAL contra tabla objetivo. Reportar en 2 ejes (seguridad/recall).
  6. Fase 2 opcional: -JURISPRUDENCIA laboral.

PITFALL LABORAL: NO usar el pipeline fase5/fase7 de COMEX para "reconstruir" LABORAL — borra y
reconstruye la rama entera (riesgo de perder los 3 docs vivos). Añadir docs = APPEND incremental.

═══════════════════════════════════════════════════════════════════════════════
## 6. NO-REGRESIÓN (AGENTS.md #1 — alcance)
═══════════════════════════════════════════════════════════════════════════════

Este handoff NO aplica código todavía (solo auditoría + plan). Cuando se implementen los
fixes P1/P2/P3, todos son gated escudo (_es_escudo) → NO tocan vial/CDMX. La no-regresión se
valida con el probe de la rama afectada (retrieval $0 + batería fiscal/laboral acotada), NO
con las 12 de vial (regla #1). Verificación $0 obligatoria antes: grep que confirme que el
path vial pasa por el código viejo (default del flag).

═══════════════════════════════════════════════════════════════════════════════
## 7. ARCHIVOS Y PUNTEROS
═══════════════════════════════════════════════════════════════════════════════

AUDITORÍA (este handoff): fuente logs/consultas_legal.jsonl (últimas 13 entradas,
  2026-08-12T15:12–15:36Z). Cruce contra 07-index/{FISCAL-SAT,COMEX}/metadata.json.
PLAYBOOK: docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md — FIX #29 (los 3 patrones) + sección LABORAL.
PENDIENTE DE IMPLEMENTAR (ninguno aplicado):
  P1: router/legal_ids.py + validar_groundedness (atar ID a documento). Probe replay consulta 5.
  P2: diccionario acrónimos fiscales pre-retrieval escudo. Harness recall@12.
  P3: prompt generar_respuesta + opcional re-label metadata articulo desde cuerpo.
  LABORAL: append LFTSE/LISSSTE/NOM-035 + harness laboral + (fase2) -JURISPRUDENCIA.
PUNTEROS vigentes (de _7): search.py L1540 PALANCA3_ESCUDO=True · L3642 buscar_con_evaluacion
  · L2555 reranker_haiku · L3368 _inyectar_cruzados_obligatorios (score 0.9 hardcoded).
ÍNDICES/FAISS: INTOCADOS. Carril vial/CDMX: INTOCADO. PALANCA 2 y 3: intactas (True).

FIN _8. Auditoría e2e de producción cerrada: 10/13 fundadas, 0 alucinaciones, PALANCA 3
confirmada en logs reales. 3 patrones causa-raíz documentados (transferibles). LABORAL con
roadmap $0-first (falta indexar 3 docs + medición). Próximo agente: atacar P1 (mayor riesgo
legal) o abrir LABORAL con el diag $0 del paso 1.
