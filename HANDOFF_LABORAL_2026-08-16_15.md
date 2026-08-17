# HANDOFF LABORAL 2026-08-16_15 — FASE 2 CERRADA (VERDE), ARRANCAR FASE 3

Fecha: 2026-08-16
Track: CORPUS LABORAL
Cadena: _14 (F1 cerrada) → **_15 (este: F2 FIX-B CERRADA + commit; arrancar F3 probes)**
Modelo requerido: **opus-4 / opus-4.8**

⚠️ ARRANQUE DE SESIÓN:
- Cargar skills `paso-cero-corpus-pipeline` + `paso-cero-handoff-protocol` + `paso-cero-rama-nueva`.
- MEMORIA ~99%/~96% llena → NO memory(add). Hechos durables nuevos → aquí o en la skill.
- El HANDOFF manda; este (_15) es el N más alto de la serie LABORAL.
- CLI: bloques shell con `;`/`#`/paréntesis/regex disparan blocklist → script .py + UN comando.
- REGLA DE ORO: corpus completo → FIX-B → probes $0 → slang → eval pagada. No saltar orden.

═══════════════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════════════

Dejar en producción la rama LABORAL del RAG Paso Cero: corpus completo (18 docs /
6721 chunks) → metadata limpia (FIX-B ✓) → probes $0 → slang ciudadano →
eval pagada verde → misma calidad que FISCAL-SAT y COMEX.
MVP: usuario pregunta "me corrieron sin causa, cuánto me pagan" y el sistema cita
el artículo correcto de LFT con groundedness verificada.

═══════════════════════════════════════════════════════════════════════════════
## 1. LO QUE SE HIZO EN _15 (esta sesión) — FASE 2 FIX-B
═══════════════════════════════════════════════════════════════════════════════

### 1.1 HALLAZGO CLAVE (corrige el plan del _14)
El _14 afirmaba "mismatch articulo ≈7.9-26.8% → FIX-B re-derivar del cuerpo".
**ES UN FALSO POSITIVO.** El campo `articulo` YA venía correcto del chunker.
- La métrica del handoff usa `PAT_TEXTO = artículo\s+N` sobre el CUERPO del chunk,
  que matchea CROSS-REFERENCIAS legítimas (ej. LFT Art.1o dice "...comprendidas en
  el artículo 123, Apartado A, de la Constitución" → el audit lo marca como mismatch
  contra articulo='1o'). Eso NO es un error de metadata.
- La fuente autoritativa es el ENCABEZADO que el chunker inyecta: `[Art. N]` al inicio
  del texto. Medido contra el encabezado: **0/1869 = 0.00% mismatch** (ya estaba bien).
- Por eso el FIX-B re-deriva articulo SOLO del encabezado `[Art. N]`, NUNCA del cuerpo.
  Los 4515 chunks de CONTINUACIÓN (artículos largos partidos) NO tienen encabezado y
  se dejan intactos (heredan articulo del chunker). Re-derivar del cuerpo los habría
  CORROMPIDO con números de cross-referencias.

### 1.2 Script scripts/_fixb_limpieza_laboral.py (idempotente, $0)
Un backup + 3 acciones sobre metadata.json (NO toca faiss_index.bin):
- A. articulo ← encabezado `[Art. N]` (preserva NOM_035/Constitucion/TMEC). Resultado A=0.
- B. tipo_documento: LFT/LSS/LIFNVT → 'ley'; TMEC_23ESPLaboral → 'tratado'. (B=4604+48)
- C. tags ← derivados de tipo_documento corregido (TAGS_POR_TIPO). (C=6056+48)

Backups pristinos (previos al fix): 07-index/LABORAL/metadata.json.bak_fixb_20260816_184427
(+ .bak_f1_20260816_161841 del APPEND F1).

═══════════════════════════════════════════════════════════════════════════════
## 2. EVIDENCIA DE PROBES (verbatim) — todo $0
═══════════════════════════════════════════════════════════════════════════════

### 2.1 PASO 0 integridad (comando: ./venv/bin/python scripts/_paso0_integridad_laboral.py)
```
OK: ntotal=6721 == meta=6721
docs totales: 18
  Constitucion_Art123: 85 | LFPDPPP: 191 | LFPED: 314 | LFT: 3081 | LFTSE: 426
  LIFNVT: 421 | LISSSTE: 774 | LSS: 1102 | NOM_035_STPS_2018: 204
  OIT_C029: 28 | OIT_C087: 13 | OIT_C098: 6 | OIT_C100: 4 | OIT_C105: 2
  OIT_C111: 5 | OIT_C138: 9 | OIT_C182: 8 | TMEC_23ESPLaboral: 48
articulo_vacio: 0/6721
tags 'transito': 6008/6721   ← ANTES del fix
tipo_doc malo (desconocido/formato): 3550/6721   ← ANTES del fix
```

### 2.2 FIX-B aplicado (comando: ./venv/bin/python scripts/_fixb_limpieza_laboral.py, 2da corrida)
```
Backup: 07-index/LABORAL/metadata.json.bak_fixb_20260816_184507
A. articulo re-derivado (encabezado): 0
B. tipo_documento corregido:          48
C. tags corregidos:                   48
Total chunks: 6721
FIX-B LABORAL escrito. faiss_index.bin NO tocado.
```

### 2.3 AUDIT post-FIX-B (comando: ./venv/bin/python scripts/_audit_metadata_laboral.py)
```
Integridad faiss.ntotal==len(meta): OK  (ntotal=6721, meta=6721)
[HONESTO] articulo != encabezado: 0/1869 = 0.00%  (objetivo <4%)
[handoff-metric] articulo != cuerpo: 134/500 = 26.8%  (falso-positivo: cuenta cross-refs)
tags 'transito': 0/6721  (objetivo 0)
tipo_doc desconocido/formato: 0/6721  (objetivo 0)
articulo_vacio: 0/6721  (objetivo 0)
>>> VERDE <<<
```
Perfil final: los 18 docs con tipo_documento y tags correctos (ley/nom/tratado/
constitucion + tags [laboral, <tipo>]). NINGÚN doc con tags [reglamento,transito].

═══════════════════════════════════════════════════════════════════════════════
## 3. SIGUIENTE ACCIÓN — FASE 3 (probes de sanidad, $0)
═══════════════════════════════════════════════════════════════════════════════

¿GASTA? NO (retrieval local $0). Solo Fase 5 (eval) gasta → pedir OK ahí.

1. Integridad: ya verde (2.3). Re-confirmar al iniciar.
2. Recuperabilidad: adaptar tests/probe_laboral_append_recuperable.py para los 18 docs
   → cada documento debe aparecer en top-12 de una query representativa. $0.
3. Determinismo: adaptar scripts/_probe_determinismo_comex.py con filtro_ciudad='LABORAL'
   → 0 flaky queries. $0.
4. Recall baseline pre-slang: ./venv/bin/python tests/harness_slang_recall.py --tag baseline_post_f2_laboral
   (ya existe tests/_recall_baseline_pre_laboral.json del _14 sin commitear — revisar y
   agregarlo al commit de F3 si aplica).

Luego FASE 4 (slang, $0): router/slang_laboral.py con SLANG_LABORAL (ver skill rama-nueva
y _13). Integrar en search.py gated por filtro_ciudad='LABORAL'. Medir delta recall.
Bug conocido P-LAB-1: "aguinaldo" → chunk gold LFT coseno=0.151, no entra al pool-25.

Luego FASE 5 (eval pagada ~$0.15, PEDIR OK): 10 queries laborales.

═══════════════════════════════════════════════════════════════════════════════
## 4. ESTADO GIT
═══════════════════════════════════════════════════════════════════════════════
```
Último commit: cee6b1d
  "fix(laboral): FIX-B Fase 2 -> tipo_doc+tags correctos 18 docs, articulo 0% mismatch
   (metrica honesta por encabezado), faiss intacto 6721"
  4 files changed (metadata.json + 3 scripts _paso0/_fixb/_audit)
Previo: 9ee1590 (APPEND F0+F1, 18 docs/6721 chunks)

Sin commitear (NO tocar en sesión LABORAL — son FISCAL/vial):
  M search.py, M scripts/_bateria_palanca2_fiscal.py, M tests/reporte_palanca2_fiscal.txt
  ?? HANDOFF_FISCAL_2026-08-12_*.md (mover a docs/handoffs_archivo/ algún día)
  ?? tests/_recall_baseline_pre_laboral.json (agregar al commit de F3)
  ?? tests/probe_p1_*.py (revisar de qué track son)
Backups (gitignored): 07-index/LABORAL/metadata.json.bak_fixb_2026081618{4427,4507}
                       07-index/LABORAL/*.bak_f1_20260816_161841
```

═══════════════════════════════════════════════════════════════════════════════
## 5. PITFALL NUEVO (registrar en PLAYBOOK sección 6)
═══════════════════════════════════════════════════════════════════════════════
FIX-B: la métrica de "mismatch articulo" DEBE medirse contra el ENCABEZADO `[Art. N]`
que inyecta el chunker, NO contra `artículo N` en el cuerpo. El cuerpo contiene
cross-referencias legales legítimas (todo artículo remite a otros) → un audit por
cuerpo da 20-30% de falsos positivos. Corolario: el FIX-B jamás debe re-derivar
articulo del cuerpo; solo del encabezado, y dejar intactos los chunks de continuación
(sin encabezado). Aplicable a TODAS las ramas (COMEX/FISCAL/LABORAL comparten chunker
structure_aware con encabezado `[Art. N]`). La skill paso-cero-rama-nueva quedó
corregida en esta sesión (su template usaba el fallback por cuerpo = peligroso).
