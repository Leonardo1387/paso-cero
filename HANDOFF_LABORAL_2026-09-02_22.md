# HANDOFF LABORAL/JURIS 2026-09-02_22 — EVAL F5 JURISPRUDENCIA 3 RAMAS VERDE 9/9 ($0.1884), cierre del track _21

Fecha: 2026-09-02
Track: CORPUS JURISPRUDENCIA — cierre de _21 (CORPORATIVO/LABORAL/CONSUMIDOR-JURISPRUDENCIA montados)
Cadena: _20 (CORPORATIVO base) → _21 (+3 índices JURISPRUDENCIA, faltaba F5 pagada) → **_22 (este: F5 NUEVA 3x3 verde)**

⚠️ ARRANQUE DE SESIÓN:
- Cargar skills `paso-cero-corpus-pipeline` + `paso-cero-handoff-protocol`.
- Este (_22) es el N más alto. Todo lo que sigue está VERIFICADO; no re-revisar nada.
- CLI: bloques shell con `;`/`#`/paréntesis/regex disparan blocklist → script .py + UN comando.
- search.py ACUMULA 3 hunks sin committear del track FISCAL (P1-FIX): verificar `git diff` SIEMPRE
  antes de commitear. Este track NO tocó search.py.

═══════════════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════════════
Paso Cero: RAG agéntico legal multi-rama en producción (español). MVP por rama:
corpus completo → FIX-B → probes $0 → slang → eval pagada (F5) → verde → siguiente rama.
Estado tras este handoff: LABORAL verde 10/10 (F5 _19). CORPORATIVO base verde (probes _20).
Las 3 ramas de JURISPRUDENCIA (CORPORATIVO/LABORAL/CONSUMIDOR) montadas en _21 y AHORA
validadas END-TO-END con la F5 pagada: **9/9 BIEN, inyección de tesis confirmada en las 3**.
El track JURISPRUDENCIA queda CERRADO salvo los diferibles del §2 PASO 3.

═══════════════════════════════════════════════════════════════════════════════
## 1. LO QUE SE HIZO EN ESTA SESIÓN (todo verificado, evidencia §4)
═══════════════════════════════════════════════════════════════════════════════

### 1.1 Decisión del eval (el usuario cambió la batería)
El _21 traía como PASO 1 scripts/_eval_corporativo_f5.py (C1..C10 del _20, ~$0.15-0.20).
El usuario pidió que el eval NO fuera ése: debía comprobar LO CORREGIDO en _21 (los 3 índices
JURISPRUDENCIA + gate LABORAL + boost CORPORATIVO), con 3 consultas de cada rama — las mismas
de la sesión pasada. Batería armada con consultas VERBATIM ya existentes:
- CORPORATIVO: COR1..COR3 de tests/probe_casos_20260901.py (batería 2026-09-01).
- LABORAL: LAB1..LAB3 = DL1..DL3 de scripts/_eval_laboral_f5.py (F5 que cerró LABORAL 10/10).
- CONSUMIDOR: CON1..CON3 de tests/probe_casos_20260901.py.

### 1.2 Script nuevo scripts/_eval_juris_3ramas_f5.py
Misma rúbrica núcleo honesta de las F5 previas (decline+doc indexado=MAL, sustantiva+núcleo=BIEN
1.0, sustantiva sin núcleo=RETRIEVAL_POBRE 0.5) + COMPROBACIÓN ESPECÍFICA DEL FIX: cuenta los
chunks tipo=tesis en la ventana final de buscar_con_evaluacion() por query (tesis_inyectadas) y
un resumen de inyección por rama. Eso prueba end-to-end lo que el probe $0
(probe_juris_ramas_nuevas.py, que llama _recuperar_tesis_juris aislado) no puede: que las tesis
sobreviven RRF + reranker + loop agéntico hasta la ventana de generación.
Salida: /tmp/eval_juris_3ramas_f5.jsonl → copiado a tests/eval_juris_3ramas_f5.jsonl (persistente,
commiteado).

### 1.3 Corrida pagada (OK del usuario dado en el mensaje de arranque de la sesión)
Costo real: **$0.1884** (9 queries, loop agéntico completo Sonnet+Haiku vía OpenRouter).
Resultado: **9/9 BIEN, INDICE 100.00%, 0 MAL, 0 RETRIEVAL_POBRE**.
Inyección de tesis: CORPORATIVO 3/3 (9 tesis), LABORAL 3/3 (10 tesis → el gate de search.py
~L2546 FUNCIONA, el pool no sale vacío), CONSUMIDOR 3/3 (13 tesis). Evidencia verbatim §4.1.

### 1.4 PLAYBOOK sec 6 (AGENTS.md #5)
Entrada "EVAL F5 JURISPRUDENCIA 3 RAMAS — 9/9 VERDE (2026-09-02)" con el patrón transferible:
para toda rama que monte -JURISPRUDENCIA, eval contando chunks tipo=tesis en la ventana final.

═══════════════════════════════════════════════════════════════════════════════
## 2. SIGUIENTE ACCIÓN (orden)
═══════════════════════════════════════════════════════════════════════════════

### PASO 1 — Track JURISPRUDENCIA: CERRADO. No hay acción bloqueante pendiente.

### PASO 2 — Diferibles heredados del _21 (NO bloquean MVP):
- CMX2 (verificación de origen T-MEC): MISS preexistente del track COMEX — candidato a boost
  por capítulo (TMEC_04) en router/documentos_nombrados.py o slang.
- GATE VIAL opcional (~$0.48): los cambios de search.py del _21 están gateados (rama LABORAL +
  existencia del índice); probes $0 verdes. Solo correr si se toca código compartido otra vez.
- Eval F5 de rama CONSUMIDOR base (leyes LFPC/CCF sin tesis): hoy solo existe su cobertura
  jurisprudencial; la F5 pagada de la rama base CONSUMIDOR no se ha hecho nunca (probes $0 sí).
- search.py: 3 hunks P1-FIX del track FISCAL siguen sin committear (NO tocar, son de ese track).

¿GASTA? Todo lo diferible de arriba: CMX2 fix = $0 (probes) + eval opcional ~$0.15; GATE VIAL
~$0.48; F5 CONSUMIDOR base ~$0.15-0.20. Pedir OK antes de cada uno.

═══════════════════════════════════════════════════════════════════════════════
## 3. CÓMO VERIFICAR SIN GASTAR (todo $0, ANTHROPIC_API_KEY="")
═══════════════════════════════════════════════════════════════════════════════
./venv/bin/python tests/probe_casos_20260901.py        # 11 HIT / 1 MISS (CMX2 preexistente)
./venv/bin/python tests/probe_juris_ramas_nuevas.py    # TODO OK (3 ramas x 2 queries)
./venv/bin/python tests/probe_juris_retrieval.py       # gate vial intacto + mixto OK
./venv/bin/python tests/probe_juris_filtro_laboral.py  # FIX #25 sin regresión
./venv/bin/python tests/probe_corporativo_sanidad.py   # 15/15, 0 flaky
./venv/bin/python scripts/_diag_sanidad_juris_nuevas.py # 3 índices alineados
(El eval pagado NO se re-corre sin OK del usuario: cuesta ~$0.19.)

═══════════════════════════════════════════════════════════════════════════════
## 4. EVIDENCIA DE PROBES (verbatim) — eval pagada con OK del usuario
═══════════════════════════════════════════════════════════════════════════════

### 4.1 Eval F5 jurisprudencia 3 ramas (9 queries, 3 por rama)
Comando: `cd /home/leoncio13_/code/paso-cero && venv/bin/python scripts/_eval_juris_3ramas_f5.py`
Salida completa (literal):
```
============================================================
[1/9] COR1 (CORPORATIVO)
Query: Emisión de acciones con derechos patrimoniales y voto restringido para mantener el control en una so...
Warning: You are sending unauthenticated requests to the HF Hub. Please set a HF_TOKEN to enable higher rate limits and faster downloads.
  Veredicto: BIEN  Puntos: 1.0
  Tesis inyectadas: 3 ['I.5o.C.60 C (10a.)', 'I.5o.C.61 C (10a.)', '1a. IV/2017 (10a.)']
  Nota: Sustantiva + nucleo recuperado: ['Ley_General_de_Sociedades_Mercantiles', 'Ley_de_Inversion_Extranjera']. Cobertura secundarios: 100% ['Ley_General_de_Sociedades_Mercantiles', 'Ley_de_Inversion_Extranjera'] | TESIS inyectadas: 3, top: ['I.5o.C.60 C (10a.)', 'I.5o.C.61 C (10a.)', '1a. IV/2017 (10a.)']
  Costo: $0.0215  Duracion: 26.1s
  Docs recuperados: ['Ley_General_de_Sociedades_Mercantiles', 'Ley_de_Inversion_Extranjera', 'Ley_del_Mercado_de_Valores', 'I.5o.C.60 C (10a.)']
  Respuesta (300 chars): **VEREDICTO:** Sí procede emitir acciones con derechos patrimoniales y voto restringido en una sociedad anónima frente a inversión extranjera, siempre que se pacte en el contrato social y se respeten las reglas de prelación de dividendos y reembolso.

- Las acciones de voto limitado solo votan en As

============================================================
[2/9] COR2 (CORPORATIVO)
Query: Fideicomiso para adquirir inmuebles en zona restringida por sociedad extranjera conforme a la Ley de...
  Veredicto: BIEN  Puntos: 1.0
  Tesis inyectadas: 4 ['I.5o.C.61 C (10a.)', '1a. CCXXIV/2017 (10a.)', 'I.5o.C.60 C (10a.)']
  Nota: Sustantiva + nucleo recuperado: ['Ley_de_Inversion_Extranjera']. Cobertura secundarios: 100% ['Ley_de_Inversion_Extranjera'] | TESIS inyectadas: 4, top: ['I.5o.C.61 C (10a.)', '1a. CCXXIV/2017 (10a.)', 'I.5o.C.60 C (10a.)']
  Costo: $0.0219  Duracion: 12.1s
  Docs recuperados: ['Ley_de_Inversion_Extranjera', 'I.5o.C.61 C (10a.)', '1a. CCXXIV/2017 (10a.)', 'I.5o.C.60 C (10a.)']
  Respuesta (300 chars): **VEREDICTO:** Una sociedad extranjera puede acceder a bienes inmuebles en zona restringida con fines residenciales únicamente a través de fideicomiso bancario, nunca adquiriendo dominio directo, y requiere permiso previo de la Secretaría de Relaciones Exteriores.

- La institución de crédito actúa 

============================================================
[3/9] COR3 (CORPORATIVO)
Query: Fusión de sociedades mercantiles y responsabilidad solidaria por créditos fiscales, requisitos de la...
  Veredicto: BIEN  Puntos: 1.0
  Tesis inyectadas: 2 ['1a./J. 91/2013 (10a.)', 'PR.A.C.CN. J/24 A (11a.)']
  Nota: Sustantiva + nucleo recuperado: ['Ley_General_de_Sociedades_Mercantiles']. Cobertura secundarios: 100% ['Ley_General_de_Sociedades_Mercantiles'] | TESIS inyectadas: 2, top: ['1a./J. 91/2013 (10a.)', 'PR.A.C.CN. J/24 A (11a.)']
  Costo: $0.0185  Duracion: 10.8s
  Docs recuperados: ['Ley_General_de_Sociedades_Mercantiles', '1a./J. 91/2013 (10a.)', 'PR.A.C.CN. J/24 A (11a.)']
  Respuesta (300 chars): **VEREDICTO:** En una fusión de sociedades mercantiles, la sociedad fusionante asume universalmente el activo y pasivo de las fusionadas, lo que incluye responsabilidad solidaria por créditos fiscales pendientes.

- La fusión implica sucesión universal: la fusionante absorbe todas las obligaciones (

============================================================
[4/9] LAB1 (LABORAL)
Query: Estoy promoviendo una demanda por despido injustificado ante el Tribunal Laboral. Con base en la Ley...
  Veredicto: BIEN  Puntos: 1.0
  Tesis inyectadas: 2 ['II.1o.T.1 L (11a.)', 'III.2o.T.13 L (10a.)']
  Nota: Sustantiva + nucleo recuperado: ['LFT']. Cobertura secundarios: 100% ['LFT'] | TESIS inyectadas: 2, top: ['II.1o.T.1 L (11a.)', 'III.2o.T.13 L (10a.)']
  Costo: $0.0210  Duracion: 13.2s
  Docs recuperados: ['LFT', 'Constitucion_Art123', 'LFTSE', 'LISSSTE']
  Respuesta (300 chars): El trabajador despedido injustificadamente tiene derecho a elegir entre reinstalación o indemnización de tres meses de salario, más prima de antigüedad, conforme a la LFT.

- El Art. 48 LFT reconoce el derecho de opción: solicitar reinstalación o indemnización de tres meses de salario ante la Autori

============================================================
[5/9] LAB2 (LABORAL)
Query: Estoy asesorando a una empresa que presta servicios especializados y necesita cumplir con el regimen...
  Veredicto: BIEN  Puntos: 1.0
  Tesis inyectadas: 6 ['2a./J. 91/2023 (11a.)', '2a. V/2023 (11a.)', '2a./J. 89/2023 (11a.)']
  Nota: Sustantiva + nucleo recuperado: ['LFT']. Cobertura secundarios: 100% ['LFT'] | TESIS inyectadas: 6, top: ['2a./J. 91/2023 (11a.)', '2a. V/2023 (11a.)', '2a./J. 89/2023 (11a.)']
  Costo: $0.0222  Duracion: 13.5s
  Docs recuperados: ['LFT', 'LSS', '2a./J. 91/2023 (11a.)', '2a. V/2023 (11a.)']
  Respuesta (300 chars): La empresa debe registrarse ante la STPS (REPSE) antes de operar como prestadora de servicios especializados, y la subcontratación de personal (outsourcing de nómina) está prohibida desde la reforma de 2021.

- Para obtener el registro: acreditar estar al corriente de obligaciones fiscales y de segu

============================================================
[6/9] LAB3 (LABORAL)
Query: Represento a un trabajador que reclama el pago de aguinaldo proporcional, prima vacacional y vacacio...
  Veredicto: BIEN  Puntos: 1.0
  Tesis inyectadas: 2 ['VI.1o.T.4 L (11a.)', 'I.8o.T. J/1 L (11a.)']
  Nota: Sustantiva + nucleo recuperado: ['LFT']. Cobertura secundarios: 100% ['LFT'] | TESIS inyectadas: 2, top: ['VI.1o.T.4 L (11a.)', 'I.8o.T. J/1 L (11a.)']
  Costo: $0.0184  Duracion: 14.2s
  Docs recuperados: ['LFT', 'LFTSE', 'VI.1o.T.4 L (11a.)', 'I.8o.T. J/1 L (11a.)']
  Respuesta (300 chars): **Tu trabajador tiene derecho a aguinaldo proporcional (mínimo 15 días de salario), vacaciones conforme a la tabla de "vacaciones dignas" (mínimo 12 días desde el primer año) y prima vacacional, todo en proporción al tiempo laborado.**

- El aguinaldo mínimo es de 15 días de salario, pagadero antes 

============================================================
[7/9] CON1 (CONSUMIDOR)
Query: La empresa canceló órdenes de compra por un error de precio publicado en el comercio electrónico; la...
  Veredicto: BIEN  Puntos: 1.0
  Tesis inyectadas: 3 ['1a. CD/2015 (10a.)', 'I.10o.A.47 A (11a.)', 'I.20o.A.55 A (11a.)']
  Nota: Sustantiva + nucleo recuperado: ['LFPC']. Cobertura secundarios: 100% ['LFPC'] | TESIS inyectadas: 3, top: ['1a. CD/2015 (10a.)', 'I.10o.A.47 A (11a.)', 'I.20o.A.55 A (11a.)']
  Costo: $0.0207  Duracion: 12.7s
  Docs recuperados: ['1a. CD/2015 (10a.)', 'LFPC', 'CCF', 'I.10o.A.47 A (11a.)']
  Respuesta (300 chars): **VEREDICTO:** La empresa tiene la obligación de entregar el bien conforme a los términos de la oferta publicada, y cancelar unilateralmente las órdenes invocando un "error de precio" puede constituir una infracción a la LFPC, salvo que exista convenio en contrario o consentimiento escrito del consu

============================================================
[8/9] CON2 (CONSUMIDOR)
Query: Contrato de adhesión con renovación automática sin consentimiento expreso del consumidor, registro a...
  Veredicto: BIEN  Puntos: 1.0
  Tesis inyectadas: 5 ['1a. XCIX/2015 (10a.)', 'PC.I.C. J/8 C (11a.)', '1a./J. 112/2025 (11a.)']
  Nota: Sustantiva + nucleo recuperado: ['LFPC']. Cobertura secundarios: 100% ['LFPC'] | TESIS inyectadas: 5, top: ['1a. XCIX/2015 (10a.)', 'PC.I.C. J/8 C (11a.)', '1a./J. 112/2025 (11a.)']
  Costo: $0.0209  Duracion: 12.2s
  Docs recuperados: ['LFPC', '1a. XCIX/2015 (10a.)', 'PC.I.C. J/8 C (11a.)', '1a./J. 112/2025 (11a.)']
  Respuesta (300 chars): La renovación automática sin consentimiento expreso es una cláusula abusiva que se tiene por no puesta, y el contrato registrado con diferencias en tu perjuicio también carece de efectos contra ti.

- El proveedor no puede modificar unilateralmente el contrato ni sustraerse de sus obligaciones; la c

============================================================
[9/9] CON3 (CONSUMIDOR)
Query: Acción colectiva de consumidores por defecto de fabricación, bonificación del veinte por ciento y le...
  Veredicto: BIEN  Puntos: 1.0
  Tesis inyectadas: 5 ['I.11o.C.170 C (10a.)', '1a./J. 46/2022 (11a.)', 'I.4o.C.29 C (11a.)']
  Nota: Sustantiva + nucleo recuperado: ['LFPC']. Cobertura secundarios: 50% ['LFPC'] | TESIS inyectadas: 5, top: ['I.11o.C.170 C (10a.)', '1a./J. 46/2022 (11a.)', 'I.4o.C.29 C (11a.)']
  Costo: $0.0234  Duracion: 15.3s
  Docs recuperados: ['LFPC', 'I.11o.C.170 C (10a.)', '1a./J. 46/2022 (11a.)', 'I.4o.C.29 C (11a.)']
  Respuesta (300 chars): **VEREDICTO:** En una acción colectiva por defecto de fabricación, los consumidores tienen derecho a reposición, devolución del precio pagado *y* una bonificación mínima del 20% del precio; PROFECO puede promoverla ante autoridad judicial, aunque la vía colectiva es idónea para reclamar daños y perj

============================================================
RESUMEN — EVAL JURISPRUDENCIA 3 RAMAS (9 queries, 3 por rama)
============================================================

Total: 9 | BIEN(1.0): 9 | RETRIEVAL_POBRE(0.5): 0 | MAL(0.0): 0
Puntos: 9.0/9  INDICE: 100.00%  Costo: $0.1884

--- Tabla ---
ID     Rama         Veredicto                 Pts   Tesis  Costo    Segs  
--------------------------------------------------------------------------
COR1   CORPORATIVO  BIEN                      1.0   3      $0.0215  26.1  s
COR2   CORPORATIVO  BIEN                      1.0   4      $0.0219  12.1  s
COR3   CORPORATIVO  BIEN                      1.0   2      $0.0185  10.8  s
LAB1   LABORAL      BIEN                      1.0   2      $0.0210  13.2  s
LAB2   LABORAL      BIEN                      1.0   6      $0.0222  13.5  s
LAB3   LABORAL      BIEN                      1.0   2      $0.0184  14.2  s
CON1   CONSUMIDOR   BIEN                      1.0   3      $0.0207  12.7  s
CON2   CONSUMIDOR   BIEN                      1.0   5      $0.0209  12.2  s
CON3   CONSUMIDOR   BIEN                      1.0   5      $0.0234  15.3  s

--- COMPROBACION DEL FIX (_21): inyeccion de tesis por rama ---
  [OK] CORPORATIVO: 3/3 queries con tesis (total tesis=9, ids=['COR1', 'COR2', 'COR3'])
  [OK] LABORAL: 3/3 queries con tesis (total tesis=10, ids=['LAB1', 'LAB2', 'LAB3'])
  [OK] CONSUMIDOR: 3/3 queries con tesis (total tesis=13, ids=['CON1', 'CON2', 'CON3'])

MAL: []
RETRIEVAL_POBRE: []

JSONL: /tmp/eval_juris_3ramas_f5.jsonl
```
NOTA: la única desviación es el Warning de HF Hub (descarga de embeddings locales sin token,
inocuo). JSONL persistente commiteado: tests/eval_juris_3ramas_f5.jsonl (9 líneas con
diag_guard, tesis_inyectadas y respuesta_trim de cada query).

### 4.2 Probes $0 de referencia (heredados del _21, sin cambios esta sesión)
Ver HANDOFF_LABORAL_2026-09-01_21.md §4 — todos seguían verdes y NO se re-corrieron porque
esta sesión no tocó código (solo añadió el script de eval + PLAYBOOK + jsonl de resultados).

═══════════════════════════════════════════════════════════════════════════════
## 5. ESTADO GIT
═══════════════════════════════════════════════════════════════════════════════
Commits de esta sesión (master):
  ea3fa40 feat(juris): eval F5 jurisprudencia 3 ramas (9/9 verde, $0.1884) — script +
        jsonl resultados + PLAYBOOK sec6 + handoff _22
Sin committear (track FISCAL, NO tocar — idéntico al _21): M scripts/_bateria_palanca2_fiscal.py,
  M tests/reporte_palanca2_fiscal.txt, M search.py (3 hunks P1-FIX),
  ?? HANDOFF_FISCAL_2026-08-12_{8..12}.md, ?? tests/probe_p1_*.py
Untracked sin committear: ?? 01-ocr/_parqueo_pre_corporativo_20260901_124412/ (128 PDFs COMEX aparcados)

═══════════════════════════════════════════════════════════════════════════════
## 6. PITFALLS APRENDIDOS ESTA SESIÓN
═══════════════════════════════════════════════════════════════════════════════
1. Eval de jurisprudencia NUEVA ≠ eval de rama base: hay que contar los chunks tipo=tesis en la
   VENTANA FINAL de buscar_con_evaluacion(), porque el probe $0 que llama _recuperar_tesis_juris
   aislado no ve el RRF/reranker/loop que pueden desplazar las tesis fuera del top-K.
2. El handoff puede traer un eval que el usuario ya no quiere: preguntar/leer el mensaje de
   arranque antes de correr la batería heredada (aquí se sustituyó C1..C10 por la 3x3).
3. Costo real de 9 queries end-to-end con loop agéntico: $0.1884 (~$0.021/query) — útil para
   estimar futuras F5 de 3 ramas.
