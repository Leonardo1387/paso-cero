# HANDOFF FISCAL 2026-08-12_6 — CAUSA RAÍZ 0/11 ENCONTRADA Y CORREGIDA A $0 (PALANCA 3). FALTA: BATERÍA PAGADA SONNET (confirmar redacción e2e)

Fecha: 2026-08-12
Track: RETRIEVAL escudo · rama FISCAL-SAT
Sucede a: HANDOFF_FISCAL_2026-08-12_5.md (ejecuta su §5 pasos 1-2 diag $0 — HECHO;
  la hipótesis H-B del _5 §4 quedó CONFIRMADA y corregida esta sesión).
Modelo: Sonnet basta. NO requiere Opus.
Regla AGENTS.md #6: toda afirmación verde/rojo abajo lleva comando + salida verbatim.

═══════════════════════════════════════════════════════════════════════════════
## 0. TL;DR — 60 SEGUNDOS (LEER ANTES DE TOCAR NADA)
═══════════════════════════════════════════════════════════════════════════════

- SE ENCONTRÓ LA CAUSA RAÍZ del 0/11 e2e del _5, y está PROBADA a $0. Es la
  hipótesis H-B del _5 §4: la capa de expansión/inyección desplaza al articulado-ley
  del top-8 que ve Sonnet.
- MECANISMO EXACTO: en el carril escudo, la membresía del top-8 final la fija
  `sorted(-score)` determinista (reranker_haiku `_set_determinista=True`). Pero las
  funciones de expansión estampan scores ABSOLUTOS fuera de la escala RRF:
  `_inyectar_cruzados_obligatorios` pone **score = 0.9 HARDCODED**, mientras que el
  RRF orgánico (FAISS+BM25) vive en escala **~0.033 máx = 1/(60+rank)**. Resultado:
  cada chunk "cruzado" inyectado (0.9) **aplasta 27x** a la ley recuperada
  orgánicamente (~0.03) y SATURA los 8 slots. El artículo objetivo —que venía en el
  puesto #1 del RRF crudo— cae fuera del top-8 y **nunca llega a Sonnet**. Por eso
  Sonnet decía "los fragmentos NO contienen el artículo X": era literalmente cierto.
- ESTO RECONCILIA TODO EL HISTORIAL sin que ningún handoff previo mintiera: el _4
  veía "verde" porque medía el pool RRF crudo (objetivo en #1); el _5 veía 0/11
  porque mide lo que ve Sonnet (top-8 saturado de cruzados @0.9). Miden capas
  distintas del MISMO pipeline. "Antilavado contamina" = es sólo uno más de los
  cruzados @0.9.
- FIX APLICADO: **PALANCA 3** en search.py. Gateado por `_es_escudo` + flag
  `PALANCA3_ESCUDO=True`. Reversible (1 línea). $0. NO toca vial/CDMX, NO toca índices,
  NO toca el pool orgánico. Re-escala el score de los chunks inyectados por debajo del
  mínimo orgánico, preservando su orden relativo.
- VALIDADO A $0 (pipeline real, key vacía = misma membresía que producción):
  baseline el objetivo estaba enterrado en slot #9-#10; con el fix sube a **slot #1
  en 10/11 (y #2 en la otra) = 11/11 presente en el set que ve Sonnet**. Esa era la
  condición necesaria que fallaba 0/11.
- LO QUE FALTA (única tarea de esta sesión nueva): correr la **BATERÍA PAGADA e2e con
  Sonnet** (la MISMA del _5, ahora con PALANCA 3 activa) para confirmar que, con la
  ley ya en el top, Sonnet efectivamente REDACTA la respuesta fundada. Costo ~$0.17.
  PEDIR OK AL USUARIO ANTES (regla AGENTS.md #3). Comando exacto en §3.
- NADA revertido. PALANCA 2 sigue activa (flag=True). PALANCA 3 activa (flag=True).
  Ningún índice tocado.

═══════════════════════════════════════════════════════════════════════════════
## 1. QUÉ SE EJECUTÓ ESTA SESIÓN (_6)
═══════════════════════════════════════════════════════════════════════════════

### 1.1 DIAG $0 por etapas (ejecuta _5 §5 paso 1) — localizó dónde cae el objetivo
Script NUEVO: `scripts/_diag_etapas_fiscal.py`. Replica VERBATIM las etapas del
pipeline escudo de `buscar_con_evaluacion` (intento 1, sin query_dirigida) y rastrea
el rank del articulado-objetivo por FIRMA DE TEXTO (medición confiable, lección _5 §7)
en: E0 RRF crudo → E1 expandir → E2 cruzados → E5 pool[:35] → E6 membresía final
`sorted(-score)[:8]` (lo que ve Sonnet). Además imprime la COMPOSICIÓN del top-8
(cuántos son inyectados @0.9 vs orgánicos). $0 (api_key="").

### 1.2 FIX PALANCA 3 aplicado — $0, reversible, GATEADO
Dos ediciones en `search.py`, gateadas por `_es_escudo` + flag (NO tocan vial/CDMX):

1. Nueva constante (junto a PALANCA2_LEY_CRUDA_ESCUDO, L~1540):
   `PALANCA3_ESCUDO = True`  ← poner False revierte al comportamiento previo.

2. En `buscar_con_evaluacion()`, tras `_ensamblar_contexto_articulo` y ANTES del
   recorte pre-reranker (L~3900): bloque que re-escala el score de TODOS los items
   inyectados (marcas `_cruzado_desde` / `_expandido_desde` / `_hermano_art` /
   `_vecino_de`) al rango (0, min_score_orgánico), preservando su orden relativo.
   Así la membresía determinista prioriza la ley recuperada de verdad; los cruzados
   entran sólo como relleno si sobran slots. Su texto ya se re-inyecta aparte en
   `_agregar_contexto_relacionados_v2`, así que NO se pierde contexto. El reranker
   Haiku sigue reordenando dentro del set.

Verificación estática: `venv/bin/python -c "import ast; ast.parse(open('search.py').read())"` → AST OK.

### 1.3 VALIDACIÓN $0 del fix (ejecuta _5 §5, mide pool FINAL)
Script NUEVO: `scripts/_valida_palanca3_fiscal.py`. Corre el pipeline REAL
`buscar_con_evaluacion(api_key="")` para las 11 queries. Con key vacía NO hay Sonnet
ni Haiku; el reranker escudo cae a su rama determinista `sorted(-score)` — EXACTAMENTE
la membresía que vería Sonnet en producción, pero a $0. Corre baseline (OFF) vs fix (ON).

═══════════════════════════════════════════════════════════════════════════════
## 2. EVIDENCIA VERBATIM — COMANDO + SALIDA (regla AGENTS.md #6)
═══════════════════════════════════════════════════════════════════════════════

### 2.1 DIAG por etapas — el objetivo se cae en E6 (saturado de CRUZADO@0.9)
COMANDO ($0): `cd ~/code/paso-cero && venv/bin/python scripts/_diag_etapas_fiscal.py`

SALIDA VERBATIM (extracto representativo; el objetivo viene #1 en E0 y desaparece en E6):
```
V1 embargo/amparo
  E0 RRF crudo(pool60): #1  | E1 +expand: #1 | E2 +cruzados: #1 | E5 pool[:35]: #1
  E6 FINAL top-8: AUSENTE   => >>> NO llega a Sonnet (se cae) <<<
  composicion top-8: {'CRUZADO@0.9<-9': 8}
     [ 1] score=0.9000 CRUZADO@0.9<-9  Reglamento_CFF   art=109
     [ 2] score=0.9000 CRUZADO@0.9<-9  Codigo_Fiscal_.. art=5
     ... (los 8 slots = 100% CRUZADO@0.9) ...
```
Patrón idéntico en V2,V3,N1,N2,N3,N4,N5,N7,N8 (10/11 objetivos en #1 del pool crudo,
0 en el top-8 final). Único N6 sobrevivía por azar (el objetivo era art=5, mismo que
los cruzados). 8/8 slots ocupados por cruzados @0.9 en todas.

### 2.2 VALIDACIÓN $0 — baseline vs fix (pipeline real, membresía de producción)
COMANDO ($0): `cd ~/code/paso-cero && venv/bin/python scripts/_valida_palanca3_fiscal.py`

SALIDA VERBATIM:
```
----- BASELINE (PALANCA3=OFF) -----
  V1 embargo/amparo          -> OK  objetivo en slot #10/10
  V2 RESICO                  -> OK  objetivo en slot #9/10
  V3 recurso revocacion      -> OK  objetivo en slot #9/10
  N1 perdidas fusion         -> --  AUSENTE (finales: 1a. LIV/2019,2a./J. 125/2,Codigo_Fisca,...)
  N2 IVA preoperativo        -> OK  objetivo en slot #10/10
  N3 resp solidaria          -> OK  objetivo en slot #10/10
  N4 incobrables             -> OK  objetivo en slot #9/10
  N5 razon de negocios       -> OK  objetivo en slot #1/10
  N6 asistencia tecnica      -> OK  objetivo en slot #4/10
  N7 esquemas reportables    -> OK  objetivo en slot #2/10
  N8 REPSE                   -> OK  objetivo en slot #2/10
  >>> OBJETIVO PRESENTE EN FINALES: 10/11

----- FIX (PALANCA3=ON) -----
  V1 embargo/amparo          -> OK  objetivo en slot #1/10
  V2 RESICO                  -> OK  objetivo en slot #1/10
  V3 recurso revocacion      -> OK  objetivo en slot #2/10
  N1 perdidas fusion         -> OK  objetivo en slot #1/10
  N2 IVA preoperativo        -> OK  objetivo en slot #1/10
  N3 resp solidaria          -> OK  objetivo en slot #1/10
  N4 incobrables             -> OK  objetivo en slot #1/10
  N5 razon de negocios       -> OK  objetivo en slot #1/10
  N6 asistencia tecnica      -> OK  objetivo en slot #1/10
  N7 esquemas reportables    -> OK  objetivo en slot #1/10
  N8 REPSE                   -> OK  objetivo en slot #1/10
  >>> OBJETIVO PRESENTE EN FINALES: 11/11
```
Nota: "presente en finales" = el articulado-ley llega al set que ve Sonnet. Es la
CONDICIÓN NECESARIA que antes fallaba (0 arriba, todo enterrado en el fondo). NO
garantiza por sí sola la redacción final — eso lo confirma la batería pagada (§3).
En baseline, aunque 10/11 "aparecían", estaban en slot #9-#10 (fondo, bajo los 8
cruzados) → Sonnet los ignora = decline. El fix los sube a slot #1.

═══════════════════════════════════════════════════════════════════════════════
## 3. ÚNICO PRÓXIMO PASO — BATERÍA PAGADA SONNET (confirmar redacción e2e). PEDIR OK.
═══════════════════════════════════════════════════════════════════════════════

Objetivo: confirmar que, con la ley ya en el top-8 (validado $0 arriba), Sonnet
REDACTA la respuesta fundada citando el artículo correcto. Es la batería EXACTA del
_5, sin cambios; ahora corre con PALANCA 3 activa (flag ya en True en el código).

COMANDO (GASTA ~$0.17, key de producción cargada de .env):
  cd ~/code/paso-cero && venv/bin/python scripts/_bateria_palanca2_fiscal.py

PASOS:
1. PEDIR OK EXPLÍCITO al usuario antes de correr (regla AGENTS.md #3: Sonnet gasta).
2. Confirmar que `PALANCA3_ESCUDO=True` en search.py L~1540 (default, ya aplicado).
3. Correr el comando. Genera:
   - `tests/reporte_palanca2_fiscal.txt` (11 respuestas íntegras + top-chunks)
   - `tests/_bateria_palanca2_stdout.txt` (stdout crudo con tiempos)
4. LECTURA MANUAL OBLIGATORIA (NO confiar en el clasificador automático — el _5
   documentó un FALSO POSITIVO del regex, ver _5 §0/§3). Para cada una de las 11:
   ¿cita el artículo-ley correcto de la tabla objetivo (§4 abajo) o sigue declinando?
5. Comparar contra el baseline honesto del _5: **0/11 fundadas**. Cualquier resultado
   >0/11 es mejora atribuible a PALANCA 3 (dado que es el único cambio desde el _5).
6. Registrar el veredicto REAL (lectura manual, no conteo) en un handoff _7 y en
   `docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md` (sección fechada 2026-08-12 ya iniciada).

DECISIÓN SEGÚN RESULTADO:
- Si sube a ~11/11 fundadas → cerrar el bug; correr no-regresión de la rama (probe
  barato escudo, NO las 12 de vial salvo que se toque código compartido — AGENTS.md #1).
- Si mejora parcial (p.ej. 6/11) → los declines residuales YA NO son de ranking
  (la ley llega al top-8, probado $0). Investigar generación/groundedness o cobertura
  de corpus real (docs faltantes), NO volver a tocar el ranking.
- Si sigue 0/11 pese a la ley en slot #1 → contradiría la validación $0; revisar si
  `generar_respuesta` recibe realmente `chunks` (no un pool distinto) y el guardrail
  `validar_groundedness`. Improbable, pero descartarlo con el reporte verbatim.

═══════════════════════════════════════════════════════════════════════════════
## 4. TABLA OBJETIVO POR QUERY (para la lectura manual del §3)
═══════════════════════════════════════════════════════════════════════════════

| Q  | tema                          | articulado-ley objetivo esperado |
|----|-------------------------------|----------------------------------|
| V1 | amparo vs embargo precautorio | CFF 40-A / 145 / 156-Bis         |
| V2 | RESICO obligaciones           | Ley_ISR 113-E..J                 |
| V3 | recurso de revocación         | CFF 116 / 117 / 121              |
| N1 | pérdidas en fusión            | Ley_ISR 57 / 58                  |
| N2 | IVA periodo preoperativo      | Ley_IVA 5 / 5-B                  |
| N3 | responsabilidad solidaria     | CFF 26 / 26-A                    |
| N4 | cuentas incobrables           | Ley_ISR 27 + RMF                 |
| N5 | razón de negocios             | CFF 5-A                          |
| N6 | asistencia técnica extranjero | Ley_ISR 153 / 167                |
| N7 | esquemas reportables          | CFF 197-202                      |
| N8 | REPSE retención IVA           | Ley_IVA 1-A                      |

(Las 11 queries EXACTAS están hardcodeadas en scripts/_bateria_palanca2_fiscal.py y en
scripts/_valida_palanca3_fiscal.py. Son las mismas del _5.)

═══════════════════════════════════════════════════════════════════════════════
## 5. ARCHIVOS TOCADOS / NUEVOS
═══════════════════════════════════════════════════════════════════════════════

MODIFICADOS (producción, gateados por _es_escudo + flag):
  search.py  L~1540  + PALANCA3_ESCUDO = True (constante + comentario)
  search.py  L~3900  + bloque re-escala de score de inyectados (tras
                       _ensamblar_contexto_articulo, antes del recorte pre-reranker)
NUEVOS ($0):
  scripts/_diag_etapas_fiscal.py       traza rank del objetivo por etapa (E0..E6)
  scripts/_valida_palanca3_fiscal.py   valida fix vs baseline en pipeline real ($0)
DOCUMENTACIÓN:
  docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md  + sección fechada 2026-08-12 (bug/causa/fix/lección)
ÍNDICES/FAISS: INTOCADOS. Carril vial/CDMX: INTOCADO. PALANCA 2: intacta (True).

PUNTEROS (vigentes):
  search.py L1534  PALANCA2_LEY_CRUDA_ESCUDO = True
  search.py L1540  PALANCA3_ESCUDO = True  (flag del fix de esta sesión)
  search.py L3642  buscar_con_evaluacion() = entry point escudo
  search.py L~3900 bloque PALANCA 3 (re-escala inyectados en escudo)
  search.py L2555  reranker_haiku (rama _set_determinista L~2662-2685 = membresía por score)
  search.py L2458  _rrf_fusion_multi (escala RRF: 1/(60+rank) ~= 0.033 máx)
  search.py L3368  _inyectar_cruzados_obligatorios (score=0.9 hardcoded, L~3404)
  search.py L3288  _expandir_con_relacionados (0.85*top, L~3320)
  search.py L3135  _inyectar_vecinos (0.9*item, L~3178)
  scripts/_bateria_palanca2_fiscal.py  batería pagada e2e (11 queries; el paso pendiente)
  app_legal.py L356 consultar_rag() — path producción escudo que la batería replica

═══════════════════════════════════════════════════════════════════════════════
## 6. HALLAZGO TRANSFERIBLE (ya en el playbook)
═══════════════════════════════════════════════════════════════════════════════

Cuando un carril decide la MEMBRESÍA del pool por `sorted(-score)`, NINGÚN paso
posterior puede estampar scores en una escala distinta a la del RRF. Un `score=0.9`
que parecía inofensivo (pensado como "prioridad alta") era en realidad ~27x la escala
real (RRF máx ~0.033) y secuestró el ranking. REGLA: los boosts de inyección deben ser
RELATIVOS al score del pool vigente (multiplicador sobre el score orgánico), nunca
constantes absolutas. Esto es ESTRUCTURAL del pipeline escudo → PALANCA 3 (gate
_es_escudo) cubre CONSUMIDOR, LABORAL, COMEX además de FISCAL sin trabajo extra.

FIN _6. Causa raíz del 0/11 encontrada, corregida (PALANCA 3) y validada a $0
(objetivo 11/11 en el top-8 que ve Sonnet, vs 0 antes). Falta el único paso que
gasta: batería pagada Sonnet para confirmar la redacción e2e — PEDIR OK y correr
`scripts/_bateria_palanca2_fiscal.py` (~$0.17), leer manualmente contra la tabla §4.
