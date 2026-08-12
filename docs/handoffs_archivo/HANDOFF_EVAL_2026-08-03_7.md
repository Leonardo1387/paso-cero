# HANDOFF_EVAL_2026-08-03_7 — FIX-B metadata FISCAL-SAT (reusa el fix de COMEX)

Fecha: 3 agosto 2026
Handoff anterior: HANDOFF_EVAL_2026-08-03_6.md (COMEX)
Estado: **✅ DESBLOQUEADO — COMEX ya aplicado y validado (handoff #6, 2026-08-03 21:51).**
        Este es el trabajo de la NUEVA sesión. Mismo bug, mismo script, ya validado en
        dry-run sobre FISCAL-SAT (30%->4%, 10,584/21,141). Empezar aquí.
Gasto proyectado: $0 (fix) + ~$0.05-0.09 si se corre un probe Sonnet fiscal (pedir OK).

> NOTA DE ENTRADA (sesión nueva): antes de nada, leer docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md
> sec 6 "RESULTADO REAL" para ver cómo salió COMEX (qué queries se recuperaron y qué
> declines residuales NO son metadata). El patrón esperado en FISCAL-SAT es idéntico.
> Ver además la sección 5 de ESTE handoff: la estrategia del DOCUMENTO MAESTRO de chunking
> que pidió el dev — decisión sobre cuándo construirlo.

---

## 0. TL;DR — FISCAL-SAT tiene el MISMO bug de metadata que COMEX

FISCAL-SAT comparte el chunker viejo `structure_aware` → misma metadata de `articulo`
rota. Auditoría $0: **30% de chunks (con encabezado en texto) con `articulo` errado**
(menos que el 90% de COMEX porque sus leyes son más homogéneas, pero igual de dañino para
el guardrail). Dry-run del FIX-B: **30% -> 4%, 10,584/21,141 chunks reetiquetados.**

Corpus FISCAL-SAT (21,141 chunks, 12 docs):
```
RMF_2026-DOF-28122025 (9,608)  Ley_Federal_de_Derechos (4,058)  CFF (2,455)
Ley_ISR (2,142)  Ley_IEPS (780)  Reglamento_LISR (699)  Ley_IVA (577)
Reglamento_CFF (292)  Ley_Antilavado (230)  Ley_del_SAT (179)
Reglamento_LIVA (100)  Reglamento_LIEPS (21)
```

---

## 1. LOS FIXES QUE SIRVIERON EN COMEX (aplicar idénticos)

1. **FIX-A determinismo (handoff #5)** — YA aplica a FISCAL-SAT automáticamente: está en
   `CORPUS_ESCUDO_LEGAL` → hereda `_TRAD_ESCUDO_CACHE` + reranker `_set_determinista`.
   ✅ No hay que reimplementar. VERIFICAR corriendo el probe de determinismo adaptado
   (cambiar filtro_ciudad a FISCAL-SAT + queries fiscales) → confirmar 0/N flaky ANTES de
   evaluar calidad (metadata rota + no-determinismo = eval miente doble).
2. **Peso BM25 = 2.0** — YA activo para FISCAL-SAT (`_RRF_PESO_BM25_POR_RAMA`, handoff #91).
   ✅ En estas ramas BM25 es el héroe (docs "nombrados": CFF, Anexo 20, RMF). No tocar.
3. **Familia R1x del guardrail (R1d incluye FISCAL-SAT)** — ✅ ya normaliza formatos de ID
   de artículo COMEX/FISCAL en `validar_groundedness` (L4884, `ciudad in (COMEX,FISCAL-SAT)`).
   Nota: FISCAL-SAT no tiene prefijos alfabéticos raros → el fix de metadata basta.
4. **FIX-B metadata (este handoff)** — el nuevo. Mismo script.

---

## 2. PASOS (ejecutar después de COMEX validado)

### PASO 1 — aplicar FIX-B a FISCAL-SAT (con backup)
```
cd /home/leoncio13_/code/paso-cero
venv/bin/python scripts/fix_b_repoblar_articulo.py --rama FISCAL-SAT --apply
```
Verificación $0: re-correr `--dry-run` → mismatch ~4%, "chunks cambiados: 0" (idempotente),
confirmar `.bak_fixb_*`. El `.faiss` NO se toca → NO reembeddear, NO reconstruir.

### PASO 2 — probe Sonnet fiscal acotado (GASTA, pedir OK — AGENTS.md #3)
No existe aún un `_probe_fiscal_veto.py`. Opción $bajo: clonar `scripts/_probe_comex_veto.py`
cambiando `filtro_ciudad="FISCAL-SAT"` y 6-8 queries fiscales representativas (p.ej.:
deducciones autorizadas ISR art.27; requisitos CFDI/comprobantes; plazos de devolución
IVA; facultades de comprobación CFF art.42; RESICO; recargos y actualización). Leer
`guardrail_razon`. Éxito = declines por cita-vetada-por-metadata desaparecen; los que
queden serán ranking (siguiente fix), NO regresión.

### PASO 3 — registrar en PLAYBOOK sec 6 (bitácora, AGENTS.md #5)
Anotar: mismatch antes/después real, qué queries pasaron de decline a responde, y si
apareció algún hueco de corpus REAL (documento ausente) — hasta ahora NINGUNO confirmado.

NO correr las 12 de vial (regla #1): metadata de rama escudo, no toca vial ni compartido.

---

## 3. VALIDACIÓN CRUZADA — el fix es TRANSFERIBLE (registrado en PLAYBOOK sec 6)
El mismo `scripts/fix_b_repoblar_articulo.py` sirve para CUALQUIER rama montada con el
chunker viejo. Para una rama nueva: correr `--dry-run` primero; si mismatch >10%, aplicar.
Ramas con chunker nuevo (LABORAL 10%, CONSUMIDOR 3%) probablemente NO lo necesitan, pero
correr la auditoría $0 igual antes de evaluar calidad.

## 4. ARCHIVOS
```
scripts/fix_b_repoblar_articulo.py   MISMO script del #6 (parametrizado por --rama).
HANDOFF_EVAL_2026-08-03_7.md         este.
docs/ESPEC_MAESTRA_CHUNKING_LEGAL_MX.md  NUEVO — el "documento maestro" (spec de chunking+metadata).
```

---

## 5. DOCUMENTO MAESTRO DE CHUNKING — decisión y plan (pregunta del dev)

El dev preguntó: ¿escribir el documento maestro AHORA o esperar a que todos los fixes estén
aplicados y el FAISS corra al 100%? ¿Ayudaría hacerlo ya, contrastando la estructura de los
docs raw, a ENCONTRAR el problema del FAISS actual?

**DECISIÓN TOMADA (handoff #6): escribir la SPEC ahora ($0), re-chunkear después (diferido).**
Ya está creada: `docs/ESPEC_MAESTRA_CHUNKING_LEGAL_MX.md`. Racional:
- El bug de FIX-B no fue aislado: fue el síntoma de NO tener un CONTRATO de metadata. Cada
  sesión "descubre" la misma deuda (chunks sin jerarquía). La spec la vuelve un checklist.
- Contrastar estructura raw vs metadata actual (Fase 0 de la spec) ES el diagnóstico $0 que
  revela dónde más está roto el FAISS ANTES de gastar en re-embeddings. → Sí, hacerlo ya ayuda.
- Pero re-chunkear/re-embeddear TODO ahora es caro y prematuro: FIX-B deja las ramas al ~4%,
  usables. Re-chunk = decisión explícita con OK del dev, solo en Fase 2 (rama CORPORATIVO nueva)
  o Fase 3 (si se justifica). La spec NO ordena re-embeddear por sí sola (respeta AGENTS.md #3/#4).
- El cruce multi-FAISS que quiere el dev (FISCAL-SAT × CORPORATIVO → un veredicto) es
  IMPOSIBLE sin esta spec: requiere campos de metadata comparables entre ramas (campos [CROSS]
  del §2). La spec es el prerequisito de esa visión, ver §4 de la spec.

**Lo que la sesión nueva puede hacer con la spec (todo $0, opcional, después de FISCAL-SAT):**
- FASE 0 auditoría: elegir 3 docs raw (1 ley, 1 reglamento, 1 anexo RGCE) y tabular
  estructura-real vs metadata-actual; anotar hallazgos en §7 de la spec.
- Promover `_norm()` de fix_b a un `router/legal_ids.py` compartido (parser único de IDs).
NO es bloqueante para FISCAL-SAT; el fix de metadata (secciones 1–3 de este handoff) va primero.
