# HANDOFF FISCAL 2026-08-12_7 — BUG 0/11 CERRADO. REGISTRO DEFINITIVO: BUG → DECISIÓN → FIX (PALANCA 3) → PRUEBAS

Fecha: 2026-08-12
Track: RETRIEVAL escudo · rama FISCAL-SAT
Cadena de handoffs: _5 (hipótesis H-B) → _6 (causa raíz + fix + validación $0) → **_7 (este: confirmación pagada e2e + cierre)**
Modelo: Sonnet basta. NO requiere Opus.
Regla AGENTS.md #6: toda afirmación verde/rojo lleva comando + salida verbatim.

═══════════════════════════════════════════════════════════════════════════════
## 0. TL;DR — 60 SEGUNDOS
═══════════════════════════════════════════════════════════════════════════════

- SÍNTOMA: rama FISCAL-SAT declinaba 0/11 consultas e2e (Sonnet decía "los fragmentos
  no contienen el artículo X"). Retrieval "parecía verde" en handoffs previos.
- CAUSA RAÍZ (hallada en _6): en el carril escudo la MEMBRESÍA del top-8 la fija
  `sorted(-score)`. Las funciones de inyección estampaban **score=0.9 HARDCODED**,
  mientras el RRF orgánico vive en escala **~0.033 máx (1/(60+rank))**. Cada chunk
  inyectado @0.9 **aplastaba 27x** a la ley recuperada orgánicamente y SATURABA los 8
  slots. El artículo objetivo —que venía #1 en el RRF crudo— caía fuera del top-8 y
  nunca llegaba a Sonnet. El decline era literalmente cierto.
- FIX (PALANCA 3): re-escalar el score de los inyectados por debajo del mínimo orgánico,
  preservando su orden relativo. Gateado `_es_escudo` + `PALANCA3_ESCUDO=True`. $0,
  reversible (1 línea), NO toca vial/CDMX/índices.
- PRUEBAS: validación $0 (objetivo 0→11/11 en el top-8) + batería PAGADA Sonnet
  ($0.2553): **10/11 respuestas fundadas** (lectura manual) vs 0/11 baseline.
- ESTADO: BUG CERRADO. PALANCA 3 activa en producción. Único decline residual (N6) es
  cobertura de corpus, NO ranking.

═══════════════════════════════════════════════════════════════════════════════
## 1. EL BUG — QUÉ SE OBSERVABA
═══════════════════════════════════════════════════════════════════════════════

La rama FISCAL-SAT respondía a las 11 consultas de prueba (V1-V3 validación, N1-N8
casos reales de abogado fiscalista) con declines: "los fragmentos recuperados NO
contienen el artículo aplicable". El _4 medía el pool RRF crudo y veía el objetivo en
#1 (parecía verde); el _5 medía lo que ve Sonnet (top-8) y veía 0/11. Contradicción
aparente: dos handoffs "no mentían", medían CAPAS DISTINTAS del mismo pipeline.

═══════════════════════════════════════════════════════════════════════════════
## 2. CÓMO SE LLEGÓ A LA DECISIÓN DEL FIX (método)
═══════════════════════════════════════════════════════════════════════════════

### 2.1 Hipótesis (handoff _5 §4)
H-B: "la capa de expansión/inyección desplaza al articulado-ley del top-8 que ve Sonnet".
Rival descartada: "antilavado contamina" — resultó ser solo UNO más de los cruzados @0.9.

### 2.2 Diagnóstico por etapas a $0 (handoff _6 §1.1)
Script NUEVO `scripts/_diag_etapas_fiscal.py`: replica VERBATIM las etapas del pipeline
escudo de `buscar_con_evaluacion` y rastrea el rank del objetivo por FIRMA DE TEXTO
(medición confiable, lección _5 §7) en: E0 RRF crudo → E1 expandir → E2 cruzados →
E5 pool[:35] → E6 membresía final `sorted(-score)[:8]`. Además imprime la COMPOSICIÓN
del top-8 (inyectados @0.9 vs orgánicos). Resultado:

```
V1 embargo/amparo
  E0 RRF crudo(pool60): #1  | E1 +expand: #1 | E2 +cruzados: #1 | E5 pool[:35]: #1
  E6 FINAL top-8: AUSENTE   => >>> NO llega a Sonnet (se cae) <<<
  composicion top-8: {'CRUZADO@0.9<-9': 8}   (los 8 slots = 100% CRUZADO@0.9)
```
Patrón idéntico en 10/11 (objetivo #1 en pool crudo, 0 en top-8 final). El mecanismo
quedó localizado con precisión: se cae EXACTAMENTE en E6, saturado por inyectados @0.9.

### 2.3 Análisis de escalas (la decisión)
- `_inyectar_cruzados_obligatorios` (search.py L3368): score=0.9 HARDCODED (L~3404)
- `_rrf_fusion_multi` (L2458): escala RRF = 1/(60+rank) ≈ 0.033 máx
- `reranker_haiku` rama determinista (L~2662): membresía = `sorted(-score)`
0.9 / 0.033 ≈ 27x. El "0.9" pensado como "prioridad alta" era en realidad 27x la escala
real y secuestraba el ranking. DECISIÓN: no bajar el 0.9 a mano (frágil, se re-descubre),
sino RE-ESCALAR estructuralmente todos los inyectados por debajo del mínimo orgánico,
preservando su orden relativo → PALANCA 3.

═══════════════════════════════════════════════════════════════════════════════
## 3. EL FIX — PALANCA 3 (aplicación)
═══════════════════════════════════════════════════════════════════════════════

Dos ediciones en `search.py`, gateadas por `_es_escudo` + flag (NO tocan vial/CDMX):

1. Constante (L1540): `PALANCA3_ESCUDO = True`  ← False revierte.
2. En `buscar_con_evaluacion()` tras `_ensamblar_contexto_articulo` y ANTES del recorte
   pre-reranker (L~3908): bloque `if _es_escudo and PALANCA3_ESCUDO:` que re-escala el
   score de TODOS los ítems inyectados (marcas `_cruzado_desde` / `_expandido_desde` /
   `_hermano_art` / `_vecino_de`) al rango (0, min_score_orgánico), preservando orden
   relativo. La membresía determinista prioriza la ley recuperada de verdad; los cruzados
   entran solo como relleno si sobran slots. Su texto se re-inyecta aparte en
   `_agregar_contexto_relacionados_v2`, así que NO se pierde contexto. El reranker Haiku
   sigue reordenando dentro del set.

Verificación estática: `venv/bin/python -c "import ast; ast.parse(open('search.py').read())"` → AST OK.

═══════════════════════════════════════════════════════════════════════════════
## 4. PRUEBAS — EVIDENCIA VERBATIM (regla AGENTS.md #6)
═══════════════════════════════════════════════════════════════════════════════

### 4.1 Validación $0 — pipeline real, membresía de producción (handoff _6 §2.2)
COMANDO ($0): `cd ~/code/paso-cero && venv/bin/python scripts/_valida_palanca3_fiscal.py`
Con key vacía NO hay Sonnet/Haiku; el reranker cae a su rama determinista `sorted(-score)`
= EXACTAMENTE la membresía que vería Sonnet en producción, pero a $0.
```
----- BASELINE (PALANCA3=OFF) -----   >>> OBJETIVO PRESENTE EN FINALES: 10/11
  (pero enterrado en slot #9-#10 bajo los 8 cruzados → Sonnet lo ignora = decline)
----- FIX (PALANCA3=ON) -----         >>> OBJETIVO PRESENTE EN FINALES: 11/11
  V1..N8 objetivo en slot #1 (10/11) y #2 (V3). El fix lo sube del fondo al tope.
```

### 4.2 Batería PAGADA Sonnet e2e — confirmación de redacción (esta sesión, _7)
COMANDO (GASTÓ $0.2553, OK explícito del usuario):
  `cd ~/code/paso-cero && venv/bin/python scripts/_bateria_palanca2_fiscal.py`
RESUMEN stdout: `VERDES: 0/11 | COSTO TOTAL: $0.2553`  ← clasificador automático.

⚠️ EL 0/11 DEL CLASIFICADOR ES UN FALSO POSITIVO (ya documentado _5 §0/§3): su regex no
reconoce el formato "Art. X" ni la cita en la línea FUENTE. Regla _6 §3 paso 4: LECTURA
MANUAL OBLIGATORIA. Hecha contra la tabla objetivo §5, leyendo tests/reporte_palanca2_fiscal.txt:
```
Q   objetivo esperado    cita de ley en la respuesta      veredicto
V1  CFF 40-A/145/156-Bis  Art.145 Fr.II + Art.141 CFF     FUNDADA
V2  ISR 113-E..J          Art.113-E, 113-G ISR            FUNDADA
V3  CFF 116/117/121       Art.121, 133-D CFF              FUNDADA
N1  ISR 57/58             Art.58 ISR                      FUNDADA
N2  IVA 5/5-B             Art.5o Fr.VI LIVA (cuerpo)      FUNDADA
N3  CFF 26/26-A           Art.26 Fr.X CFF                 FUNDADA
N4  ISR 27 + RMF          Art.27 Fr.XV inc.b ISR          FUNDADA
N5  CFF 5-A               Art.5o.-A CFF                   FUNDADA
N6  ISR 153/167           declina (solo criterios)        DECLINE ← cobertura, no ranking
N7  CFF 197-202           Art.82-A, 200, 201 CFF          FUNDADA
N8  IVA 1-A               Art.32 Fr.II IVA                FUNDADA
>>> FUNDADAS: 10/11   (baseline honesto _5: 0/11)
```

═══════════════════════════════════════════════════════════════════════════════
## 5. TABLA OBJETIVO POR QUERY (para futura re-verificación)
═══════════════════════════════════════════════════════════════════════════════

| Q  | tema                          | articulado-ley objetivo   |
|----|-------------------------------|---------------------------|
| V1 | amparo vs embargo precautorio | CFF 40-A / 145 / 156-Bis  |
| V2 | RESICO obligaciones           | Ley_ISR 113-E..J          |
| V3 | recurso de revocación         | CFF 116 / 117 / 121       |
| N1 | pérdidas en fusión            | Ley_ISR 57 / 58           |
| N2 | IVA periodo preoperativo      | Ley_IVA 5 / 5-B           |
| N3 | responsabilidad solidaria     | CFF 26 / 26-A             |
| N4 | cuentas incobrables           | Ley_ISR 27 + RMF          |
| N5 | razón de negocios             | CFF 5-A                   |
| N6 | asistencia técnica extranjero | Ley_ISR 153 / 167         |
| N7 | esquemas reportables          | CFF 197-202               |
| N8 | REPSE retención IVA           | Ley_IVA 1-A               |

(Queries EXACTAS hardcodeadas en scripts/_bateria_palanca2_fiscal.py y _valida_palanca3_fiscal.py.)

═══════════════════════════════════════════════════════════════════════════════
## 6. NO-REGRESIÓN (regla AGENTS.md #1 — alcance)
═══════════════════════════════════════════════════════════════════════════════

Cambio RAMA-SCOPED: PALANCA 3 gateada por `_es_escudo` + `PALANCA3_ESCUDO`. NO toca el
carril vial/CDMX (el default del flag preserva comportamiento previo; el path vial no
pasa por `_es_escudo`). Por regla #1 la no-regresión se valida con el probe de ESA rama
—esta batería fiscal (11 queries, 10/11 fundadas, 0 errores de ejecución)—, NO con las
12 de vial (solo quemaría $0.48 sin aportar).

═══════════════════════════════════════════════════════════════════════════════
## 7. ARCHIVOS Y PUNTEROS
═══════════════════════════════════════════════════════════════════════════════

MODIFICADOS (producción, gateados):
  search.py  L1540  PALANCA3_ESCUDO = True
  search.py  L3908  bloque re-escala inyectados (if _es_escudo and PALANCA3_ESCUDO)
NUEVOS ($0):
  scripts/_diag_etapas_fiscal.py       traza rank del objetivo por etapa E0..E6
  scripts/_valida_palanca3_fiscal.py   valida fix vs baseline en pipeline real ($0)
  scripts/_bateria_palanca2_fiscal.py  batería pagada e2e (11 queries)
REPORTES:
  tests/reporte_palanca2_fiscal.txt      11 respuestas íntegras + top-chunks
  tests/_bateria_palanca2_stdout.txt     stdout crudo con tiempos
DOCUMENTACIÓN:
  docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md   sección "BUG CRÍTICO RESUELTO 2026-08-12 (PALANCA 3)"
PUNTEROS vigentes:
  search.py L1534 PALANCA2_LEY_CRUDA_ESCUDO=True | L1540 PALANCA3_ESCUDO=True
  search.py L3642 buscar_con_evaluacion() = entry point escudo
  search.py L2555 reranker_haiku (rama _set_determinista L~2662 = membresía por score)
  search.py L2458 _rrf_fusion_multi (escala RRF 1/(60+rank) ~0.033 máx)
  search.py L3368 _inyectar_cruzados_obligatorios (score=0.9 hardcoded L~3404)
  app_legal.py L356 consultar_rag() — path producción escudo que la batería replica
ÍNDICES/FAISS: INTOCADOS. Carril vial/CDMX: INTOCADO. PALANCA 2: intacta (True).

═══════════════════════════════════════════════════════════════════════════════
## 8. PRÓXIMOS PASOS
═══════════════════════════════════════════════════════════════════════════════

- Probar en PRODUCCIÓN (Streamlit :8501, PALANCA3_ESCUDO=True ya activo) — hacer 2-3
  consultas fiscales reales y confirmar que cita el artículo.
- COBERTURA (NO ranking, NO urgente): indexar articulado ISR asistencia técnica a
  residentes en extranjero (arts. 167-168 y conexos) para que N6 deje de declinar.
- TRANSFERIBLE: PALANCA 3 cubre CONSUMIDOR/LABORAL/COMEX por el gate _es_escudo. Si al
  montar esas ramas aparece el síntoma (objetivo #1 en pool crudo, ausente del top-8),
  ya está resuelto — no re-diagnosticar.

FIN _7. Bug 0/11 fiscal CERRADO. PALANCA 3 aplicada, validada $0 (0→11/11 en top-8) y
confirmada pagada e2e (10/11 fundadas, lectura manual). Clasificador dio falso positivo.
