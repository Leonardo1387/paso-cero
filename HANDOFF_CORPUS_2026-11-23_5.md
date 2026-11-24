# HANDOFF_CORPUS_2026-11-23_5 — REANUDACIÓN DE FASE B TRAS CONGELAMIENTO
# Generado por Hermes 23-nov-2026 noche. El handoff _4 SIGUE VIGENTE como plan
# general (FASE R cerrada verde, §3 plan FASE B). ESTE _5 documenta el estado
# exacto de la INTERRUPCIÓN y la secuencia de reanudación. El número más alto manda.
#
# Arranque de sesión cero-contexto:
#   "lee HANDOFF_CORPUS_2026-11-23_5 y reanuda FASE B desde FISCAL-SAT"
# Cargar también: skill paso-cero-corpus-pipeline + AGENTS.md del repo.

## 1. QUÉ PASÓ (la interrupción)

Sesión de la tarde ejecutando FASE B (B3, re-chunk jerárquico rama por rama):
- CORPORATIVO: REBUILD COMPLETO con chunker v2 (linaje). Verificado esta noche:
  ntotal==metadata (11748), key 'capitulo' presente en metadata. Backup en
  07-index/_bak_B_CORPORATIVO_20261123/.
- COMEX: REBUILD COMPLETO con chunker v2. Verificado: ntotal==metadata (22854),
  key 'capitulo' presente. Backup en 07-index/_bak_B_COMEX_20261123/.
- FISCAL-SAT: INTERRUMPIDO AQUÍ. Secuencia del fallo:
  1. `pipeline.py --fase 3 --ciudad FISCAL-SAT` murió DOS veces con EXIT=137
     (OOM; la máquina tiene 7GB) en el MISMO archivo: Ley_Federal_de_Derechos.pdf.
     pdfplumber revienta con sus tablas (565 páginas). RMF de 666 pág SÍ pasó.
  2. FIX APLICADO ($0): LFD extraída con fitz (PyMuPDF) al MISMO schema de
     _extraer_pdf → 01-ocr/output/extracted/Ley_Federal_de_Derechos.json
     (565 páginas, 1,805,791 chars, extractor="fitz", tipo_documento="reglamento",
     ciudad="FISCAL-SAT"). Equivalencia verificada: el índice viejo tenía 0/4058
     chunks con [TABLAS] en LFD, así que fitz-sin-tablas es equivalente.
  3. PDF movido a 01-ocr/_holding_LFD/ (fuera del input de fase 3; quedan 11 PDFs).
     La consolidación de fase 3 hace glob de TODOS los .json en extracted/, así
     que el JSON de LFD entra igual.
  4. Fase 3 relanzada sin LFD en background → la sesión se congeló esperándola
     (process wait) y el proceso murió con la sesión. /tmp se limpió: se
     perdieron logs y probes (el probe RESICO fue RE-ESCRITO y ahora vive en
     el repo: scripts/_probe_b3_fiscal.py).

## 2. ESTADO EN DISCO VERIFICADO ESTA NOCHE (23-nov, ~21:30)

- 07-index/FISCAL-SAT/: INTACTO pero VIEJO (metadata del 2026-09-29, pre-chunker-v2).
  Producción NO está rota. Backup frío B3 en 07-index/_bak_B_FISCAL-SAT_20261123/
  (completo, 16:26).
- 01-ocr/output/extracted/: SOLO 2 JSON frescos de la corrida interrumpida
  (RMF_2026-DOF-28122025.json 17:39 + Ley_Federal_de_Derechos.json 18:02 vía fitz).
  La fase 3 NO terminó de extraer los otros 9 PDFs → HAY QUE RE-LANZARLA.
  (Verificar si fase 3 re-extrae o salta los que ya tienen JSON; si re-extrae
  RMF son ~70s extra, aceptable. NO re-extraer LFD con pdfplumber — su PDF está
  en _holding_LFD a propósito; si alguien lo regresa a input, OOM otra vez.)
- 03-clean-normalize/output/normalized/: dirs vacíos (16:27) — nada que limpiar,
  fases 4-5 corren desde cero.
- git: handoff _3 commiteado (3a8c74c); los rebuilds CORP/COMEX están en working
  tree (07-index/ modificado, SIN commitear — como manda la regla: datos no se
  commitean a mvp porque redeploya prod). scripts/_probe_b3_fiscal.py NUEVO, untracked.

## 3. SECUENCIA DE REANUDACIÓN (todo $0 en APIs)

1. `cd /home/leoncio13_/code/paso-cero`
   `venv/bin/python pipeline.py --fase 3 --ciudad FISCAL-SAT` — en BACKGROUND
   con notify_on_complete (tarda 20-40 min). NO esperar en foreground (eso
   congeló la sesión anterior). Si vuelve a aparecer EXIT=137, revisar QUÉ
   archivo (debe ser alguno distinto a LFD/RMF que ya pasaron).
2. Fases 4 y 5 de FISCAL-SAT (normalización + chunking v2 con linaje), igual
   que se hizo para CORPORATIVO/COMEX en esta misma tanda — seguir exactamente
   los mismos comandos que usó la sesión interrumpida para CORP/COMEX (están
   implícitos en pipeline.py --fase N --ciudad; consultar el flow en el
   §B3 del handoff _4 y en la skill paso-cero-corpus-pipeline).
3. Rebuild del índice FISCAL-SAT + SWAP ATÓMICO (reemplazo del directorio,
   NUNCA remove_ids in-place). Backup ya existe (_bak_B_FISCAL-SAT_20261123).
4. Verificación $0: `venv/bin/python scripts/_probe_b3_fiscal.py` — debe dar:
   ntotal==metadata, linaje aplicado (key capitulo), RESICO 113-E..J con
   contexto 'regimen simplificado de confianza', huellas gold 146/67 CFF
   encontradas, LFD ~4000 chunks.
5. B4: `ANTHROPIC_API_KEY=*** venv/bin/python tests/harness_slang_recall.py`
   vs baseline 0/14 (objetivo ≥12/16 en el banco nuevo).
6. B5: no-regresión por alcance (AGENTS.md #1) — FISCAL-SAT es rama-scoped,
   gates $0; harness vial ($0.48) SOLO con OK si se tocó código compartido.
   OJO: pipeline.py SÍ es código compartido (chunker v2 toca todas las ramas)
   → el grep de verificación del path vial es obligatorio; si el chunker cambió
   comportamiento default, preguntar al fundador antes de gastar.
7. Resto de ramas (LABORAL, CONSUMIDOR, CONSTITUCION + 5 JURISPRUDENCIAS si
   aplica al re-chunk — decidir con el fundador; las juris se rebuildaron en
   R3 y quizá no llevan linaje de ley).
8. B6 (GASTA ~$0.35, pedir OK): baterías Boardy 10/10 + Boolanga 6/6 + deploy
   remote `mvp` (NUNCA origin).

## 4. PITFALLS NUEVOS DE ESTA INTERRUPCIÓN

P1. OOM determinista: Ley_Federal_de_Derechos.pdf + pdfplumber = EXIT=137 con
    7GB RAM. Fix permanente: extraer con fitz y dejar el JSON en extracted/
    (script original /tmp/b3_lfd_fitz.py — perdido; el JSON resultante SIGUE
    en disco y es válido). NUNCA regresar el PDF a 01-ocr/input/.
P2. process(wait) largo congela la sesión: procesos >5 min SIEMPRE en
    background + notify_on_complete, y seguir trabajando o cerrar turno.
P3. /tmp NO es durable: probes y evidencias que el handoff referencie van en
    scripts/ del repo (_probe_b3_fiscal.py ya está ahí).
P4. Tras el congelamiento, NO asumir que la fase 3 terminó: extracted/ tenía
    solo 2 de 11+ JSON. Verificar conteos antes de pasar a fase 4.

## 5. EVIDENCIA (verbatim, comandos de esta noche)

- `pgrep -af pipeline.py` → sin procesos vivos (la fase 3 murió con la sesión).
- `ls 01-ocr/output/extracted/` → solo RMF_2026-DOF-28122025.json (17:39) y
  Ley_Federal_de_Derechos.json (18:02).
- `ls 01-ocr/_holding_LFD/` → Ley_Federal_de_Derechos.pdf. Input: 11 PDFs.
- Integridad CORP/COMEX (python inline): CORPORATIVO ntotal==meta True (11748),
  COMEX True (22854), ambos con key 'capitulo' en metadata = chunker v2.
- `stat 07-index/FISCAL-SAT/metadata.json` → 2026-09-29 (índice viejo intacto).
