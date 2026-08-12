# Diagnostico GLOBAL de recuperacion — 2026-07-07 (resultado)
# Metodo: scripts/_probe_global_fusion.py — label-free, $0, retrieval local (sin Haiku/Sonnet).
# Corre sobre las 24 queries reales del usuario (docs/queries_diagnostico_global_2026-07-07.md).

## QUE MIDE (sin necesidad de etiquetar el chunk correcto)
Por query: cuantos hits no-cero da BM25, solape FAISS-top5 vs BM25-top5, y si el
FAISS #1 SOBREVIVE al RRF real (peso BM25 x2) dentro del Top-K=12. Ademas re-simula
la fusion bajo los 3 fixes candidatos del handoff.

## RESULTADO (24 queries: GDL 8, Cuernavaca 8, Monterrey 8)
  BM25 pobre (<3 hits no-cero):            0/24   <- BM25 NO esta vacio en estas queries
  FAISS#1 HUNDIDO fuera del Top-12 (hoy):  12/24  <- 50% ! el desplazamiento ES sistemico
  ... aun hundido con FIX A (stemming):     9/24   (solo rescata 3)
  ... aun hundido con FIX B (BM25 x1):      0/24   (rescata los 12, cero nuevos hundidos)
  FIX C (piso FAISS#1-2):                    0/24   (rescata todos por construccion)

## HALLAZGO CLAVE — corrige la hipotesis del HANDOFF #47
El handoff apostaba a que la causa sistemica era "BM25 pierde por plural/acentos
(sin stemming)" y ponia el STEMMING (fix 1) como "el mas potente". Los datos dicen
LO CONTRARIO para las queries largas y descriptivas del usuario:

- BM25 NO esta perdiendo por falta de match: devuelve sus 25 hits en las 24 queries.
  El caso "celular" (query corta, singular vs plural) era un caso ESPECIAL, no el
  patron global. Por eso el injector deterministico de celular fue la decision correcta
  para ESE caso, pero el stemming NO resuelve el problema global.
- El problema global es DISTINTO: con queries largas, BM25 encuentra 25 coincidencias
  lexicas sobre palabras comunes (estacionar, multa, calle, licencia) que NO son el
  nucleo semantico. Con peso x2 esas coincidencias RUIDOSAS superan al FAISS #1
  (el chunk semanticamente correcto). Solape FAISS/BM25 = 0-2 en casi todos:
  estan en desacuerdo, y BM25 x2 gana.
- Por eso STEMMING (FIX A) casi no ayuda (3/12): no es un problema de inflexion.
- BAJAR EL PESO DE BM25 x2 -> x1 (FIX B) rescata los 12/12 y no hunde ninguno nuevo.
  Es el lever dominante y el de menor cirugia (una constante en _rrf_fusion_multi).

## CAVEAT HONESTO (lo que este probe $0 NO puede afirmar)
"FAISS#1 hundido" es un PROXY. Prueba que la fusion desplaza masivamente a FAISS,
pero NO prueba que FAISS#1 sea siempre el chunk correcto (no hay etiquetas para las
24). Del set etiquetado anterior (4 casos distractor) SI sabemos que FAISS top1-2 era
el correcto. Riesgo simetrico de FIX B: en casos donde BM25 tiene razon (cita legal
exacta tipo "Art. 40", numero de fraccion), bajar su peso podria perjudicar. El probe
no mide correctness, solo desplazamiento. Confirmar cual fix es CORRECTO (no solo cual
conserva FAISS#1) exige el harness + un eval E2E -> eso SI cuesta -> pedir OK.

## RECOMENDACION
FIX B (BM25 x2 -> x1) como candidato global principal; FIX C (piso FAISS#1-2) como
red de seguridad complementaria y reversible. FIX A (stemming) descartado como fix
global: bajo impacto (3/12) y mas riesgo. NADA se toca sin baseline verde de
tests/harness_produccion.py --si primero (regla no-regresion, AGENTS.md).
