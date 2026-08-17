# HANDOFF LABORAL 2026-08-16_16 — FASE 3 CERRADA (probes $0 verdes), ARRANCAR FASE 4 (slang)

Fecha: 2026-08-16
Track: CORPUS LABORAL
Cadena: _14 (F1) → _15 (F2 FIX-B cerrada) → **_16 (este: F3 probes de sanidad $0; arrancar F4 slang)**
Modelo requerido: **opus-4 / opus-4.8**

⚠️ ARRANQUE DE SESIÓN:
- Cargar skills `paso-cero-corpus-pipeline` + `paso-cero-handoff-protocol` + `paso-cero-rama-nueva`.
- MEMORIA ~99%/~96% llena → NO memory(add). Hechos durables nuevos → aquí o en la skill.
- El HANDOFF manda; este (_16) es el N más alto de la serie LABORAL.
- CLI: bloques shell con `;`/`#`/paréntesis/regex disparan blocklist → script .py + UN comando.
- REGLA DE ORO: corpus completo → FIX-B → probes $0 → slang → eval pagada. No saltar orden.

═══════════════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════════════

Dejar en producción la rama LABORAL del RAG Paso Cero: corpus completo (18 docs /
6721 chunks) → metadata limpia (FIX-B ✓) → probes $0 (✓ este handoff) → slang
ciudadano → eval pagada verde → misma calidad que FISCAL-SAT y COMEX.
MVP: usuario pregunta "me corrieron sin causa, cuánto me pagan" y el sistema cita
el artículo correcto de LFT con groundedness verificada.

═══════════════════════════════════════════════════════════════════════════════
## 1. LO QUE SE HIZO EN _16 (esta sesión) — FASE 3 PROBES DE SANIDAD ($0)
═══════════════════════════════════════════════════════════════════════════════

Los 4 sub-pasos de la FASE 3 del handoff _15, todos por camino determinista ($0,
ANTHROPIC_API_KEY=""). Scripts nuevos creados:
- tests/probe_laboral_recuperable_18.py   (recuperabilidad ampliada 3→18 docs)
- scripts/_probe_determinismo_laboral.py  (determinismo, adaptado de COMEX)
- tests/_diag_miss_laboral_f3.py           (diagnóstico de los 3 MISS)

VEREDICTO F3: integridad VERDE, determinismo VERDE, recuperabilidad 15/18 (3 MISS
que son territorio de FASE 4 slang/recall, NO fallas de integridad). Recall
baseline pre-slang guardado. La rama está lista para FASE 4.

═══════════════════════════════════════════════════════════════════════════════
## 2. EVIDENCIA DE PROBES (verbatim) — todo $0
═══════════════════════════════════════════════════════════════════════════════

### 2.1 Integridad (comando: ./venv/bin/python scripts/_paso0_integridad_laboral.py)
```
OK: ntotal=6721 == meta=6721
docs totales: 18
  Constitucion_Art123: 85 | LFPDPPP: 191 | LFPED: 314 | LFT: 3081 | LFTSE: 426
  LIFNVT: 421 | LISSSTE: 774 | LSS: 1102 | NOM_035_STPS_2018: 204
  OIT_C029: 28 | OIT_C087: 13 | OIT_C098: 6 | OIT_C100: 4 | OIT_C105: 2
  OIT_C111: 5 | OIT_C138: 9 | OIT_C182: 8 | TMEC_23ESPLaboral: 48
articulo_vacio: 0/6721
tags 'transito': 0/6721
tipo_doc malo (desconocido/formato): 0/6721
```

### 2.2 Recuperabilidad 18 docs (comando: ./venv/bin/python tests/probe_laboral_recuperable_18.py)
```
PROBE $0 FASE 3 — recuperabilidad de los 18 docs LABORAL (top-12)
  [HIT @#1  ] gold=Constitucion_Art123    q='derechos laborales constitucionales jornad'
  [HIT @#1  ] gold=LFPDPPP                q='proteccion de datos personales en posesion'
  [HIT @#1  ] gold=LFPED                  q='prevenir y eliminar la discriminacion medi'
  [HIT @#1  ] gold=LFT                    q='despido injustificado indemnizacion tres m'
  [HIT @#1  ] gold=LFTSE                  q='trabajadores al servicio del estado aparta'
  [MISS     ] gold=LIFNVT                 q='fondo nacional de la vivienda para los tra'
       top6: ['LISSSTE', 'LISSSTE', 'LISSSTE', 'LISSSTE', 'LISSSTE', 'LFT']
  [HIT @#1  ] gold=LISSSTE                q='pension por jubilacion del issste seguro d'
  [HIT @#2  ] gold=LSS                    q='seguro social cotizacion semanas cesantia '
  [HIT @#1  ] gold=NOM_035_STPS_2018      q='factores de riesgo psicosocial en el traba'
  [HIT @#1  ] gold=OIT_C029               q='convenio sobre el trabajo forzoso u obliga'
  [MISS     ] gold=OIT_C087               q='libertad sindical y proteccion del derecho'
       top6: ['LFT', 'LFTSE', 'LFT', 'LFTSE', 'OIT_C098', 'LFT']
  [MISS     ] gold=OIT_C098               q='derecho de sindicacion y de negociacion co'
       top6: ['LFT', 'OIT_C087', 'LFT', 'LFT', 'LFT', 'Constitucion_Art123']
  [HIT @#1  ] gold=OIT_C100               q='igualdad de remuneracion mano de obra masc'
  [HIT @#2  ] gold=OIT_C105               q='abolicion del trabajo forzoso convenio'
  [HIT @#1  ] gold=OIT_C111               q='discriminacion en materia de empleo y ocup'
  [HIT @#1  ] gold=OIT_C138               q='edad minima de admision al empleo convenio'
  [HIT @#1  ] gold=OIT_C182               q='peores formas de trabajo infantil convenio'
  [HIT @#1  ] gold=TMEC_23ESPLaboral      q='capitulo laboral del t-mec obligaciones de'
  RECUPERABILIDAD: 15/18
```

### 2.3 Diagnóstico de los 3 MISS (comando: ./venv/bin/python tests/_diag_miss_laboral_f3.py)
```
LIFNVT: primera aparicion en top-40 = NO en top-40
   top12: ['LISSSTE','LISSSTE','LISSSTE','LISSSTE','LISSSTE','LFT','LFT','LFT']
OIT_C087: primera aparicion en top-40 = NO en top-40
   top12: ['LFT','LFTSE','LFT','LFTSE','OIT_C098','LFT','LSS','LFT']
OIT_C098: primera aparicion en top-40 = NO en top-40
   top12: ['LFT','OIT_C087','LFT','LFT','LFT','Constitucion_Art123','LFT','LFT']
```

### 2.4 Determinismo (comando: ./venv/bin/python scripts/_probe_determinismo_laboral.py)
```
MAX_CHUNKS_LLM=8  N=3  (camino $0, sin LLM)
=== LFT_despido ===  set_estable=True  orden_estable=True
=== LISSSTE_pension ===  set_estable=True  orden_estable=True
=== NOM035 ===  set_estable=True  orden_estable=True
=== OIT100_igualdad ===  set_estable=True  orden_estable=True
=== LFPDPPP_datos ===  set_estable=True  orden_estable=True
0/5 queries LABORAL con retrieval NO-determinista.
```

### 2.5 Recall baseline pre-slang (comando: ./venv/bin/python tests/harness_slang_recall.py --tag baseline_post_f2_laboral)
```
  [MISS     ] LABORAL     subcontratacion 15 registro      top:LFT,LFT,LFT,LSS,LSS,LFTSE
  [MISS     ] LABORAL     aguinaldo 87                     top:LFT,LISSSTE,LFT,LFT,LFT,LFPED
  [MISS     ] LABORAL     despido 48/50                    top:LFT,LFT,LFT,LFT,LFT,LFT
  LABORAL      recall@12 = 0/3  (  0.0%)
  GLOBAL       recall@12 = 3/14  ( 21.4%)
snapshot guardado: tests/_recall_baseline_post_f2_laboral.json
```
NOTA: el baseline previo (_14, 6 docs) daba LABORAL 1/3; con el corpus completo
(18 docs) baja a 0/3 → ampliar el corpus metió competencia que desplazó el HIT de
"aguinaldo". Es baseline PRE-slang; FASE 4 debe subirlo. Los 3 MISS del banco
(subcontratación/aguinaldo/despido) coinciden con el patrón: LFT domina por volumen
(3081 chunks) y el chunk gold específico no sube al top-12 sin ayuda de slang/QE.

═══════════════════════════════════════════════════════════════════════════════
## 3. SIGUIENTE ACCIÓN — FASE 4 (slang ciudadano, $0)
═══════════════════════════════════════════════════════════════════════════════

¿GASTA? NO (retrieval local $0). Solo Fase 5 (eval) gasta → pedir OK ahí.

1. Crear router/slang_laboral.py con SLANG_LABORAL (ver skill rama-nueva §FASE 4 y
   handoff _13). Coloquialismos ciudadanos → forma canónica legal. Semillas:
     "me corrieron" → "despido injustificado rescisión relación de trabajo"
     "cuanto me toca"/"finiquito" → "liquidación indemnización"
     "aguinaldo" → "aguinaldo anual artículo 87 antes del veinte de diciembre"
     "outsourcing" → "subcontratación registro artículo 15"
     "imss" → "Instituto Mexicano del Seguro Social"
     "issste" → "ISSSTE seguridad servicios sociales trabajadores del estado"
     "infonavit" → "fondo nacional de la vivienda para los trabajadores"  (ataca MISS LIFNVT)
     "sindicato"/"huelga" → "libertad sindical negociación colectiva convenio OIT"  (ataca MISS OIT_C087/098)
2. Integrar en search.py GATED por filtro_ciudad='LABORAL' (patrón de las otras ramas;
   verificar que el path vial pasa por el código viejo = default del flag, AGENTS.md #1).
3. Medir delta: re-correr tests/harness_slang_recall.py y comparar contra
   tests/_recall_baseline_post_f2_laboral.json (objetivo: LABORAL 0/3 → 3/3).
4. Opcional: re-correr probe_laboral_recuperable_18.py; ver si slang recupera los 3 MISS
   (LIFNVT, OIT_C087, OIT_C098). Si aún fallan por volumen LFT, evaluar boost por doc raro.

Bug conocido P-LAB-1: "aguinaldo" → chunk gold LFT coseno=0.151, no entra al pool-25.

Luego FASE 5 (eval pagada ~$0.15, PEDIR OK): ~10 queries laborales, lectura manual.

═══════════════════════════════════════════════════════════════════════════════
## 4. ESTADO GIT
═══════════════════════════════════════════════════════════════════════════════
```
Commit F3 (este handoff): ver git log tras commitear.
Previo: 5b7033d "docs(laboral): handoff _15 F2 cerrada verde + hallazgo metrica-articulo-por-encabezado"
        cee6b1d "fix(laboral): FIX-B Fase 2 ..."

Commiteado en F3 (RAMA-SCOPED laboral, NO toca vial):
  tests/probe_laboral_recuperable_18.py   (nuevo)
  scripts/_probe_determinismo_laboral.py  (nuevo)
  tests/_diag_miss_laboral_f3.py           (nuevo)
  tests/_recall_baseline_post_f2_laboral.json (snapshot F3)
  tests/_recall_baseline_pre_laboral.json  (snapshot _14 que estaba sin commitear)
  HANDOFF_LABORAL_2026-08-16_16.md

Sin commitear (NO tocar en sesión LABORAL — son FISCAL/vial):
  M search.py, M scripts/_bateria_palanca2_fiscal.py, M tests/reporte_palanca2_fiscal.txt
  ?? HANDOFF_FISCAL_2026-08-12_{8,9,10,11,12}.md (mover a docs/handoffs_archivo/ algún día)
  ?? tests/probe_p1_fix_poda_fuente.py, tests/probe_p1_replay_consulta5.py (track FISCAL)
Backups (gitignored): 07-index/LABORAL/metadata.json.bak_fixb_* y *.bak_f1_*
```

═══════════════════════════════════════════════════════════════════════════════
## 5. NOTA PARA FASE 4
═══════════════════════════════════════════════════════════════════════════════
Los 3 MISS de recuperabilidad (LIFNVT, OIT_C087, OIT_C098) NO entran ni en top-40:
- LIFNVT (INFONAVIT/vivienda) lo ahoga LISSSTE (FOVISSSTE, mismo vocabulario "fondo
  de vivienda"). El slang "infonavit" con términos distintivos debería separarlos.
- OIT_C087/C098 (sindicación/negociación colectiva) los tapa LFT por volumen (3081
  chunks con vocabulario sindical). Convenios OIT son docs cortos (13/6 chunks) →
  desventaja estructural. Slang que agregue "convenio OIT" + numeral debería ayudar;
  si no, considerar un pequeño boost de recall para docs de <15 chunks.
Estos MISS son de RECALL (Fase 4), no de integridad — el índice está sano y determinista.
