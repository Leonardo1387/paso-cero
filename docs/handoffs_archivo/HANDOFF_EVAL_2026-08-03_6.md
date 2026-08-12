# HANDOFF_EVAL_2026-08-03_6 — FIX-B metadata (repoblar `articulo`) COMEX + plan FISCAL-SAT

Fecha: 3 agosto 2026
Handoff anterior: HANDOFF_EVAL_2026-08-03_5.md
Estado: **✅ EJECUTADO 2026-08-03 21:51.** FIX-B aplicado a COMEX (mismatch 90%->4%, backup
        creado, faiss intocado, idempotente) + probe Sonnet corrido. Veto por metadata
        eliminado: C2,C4,C6,C7,C8 pasaron de decline a RESPONDE. Resultado completo en
        docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md sec 6 ("RESULTADO REAL"). Corrige la premisa del #5.
        SIGUIENTE: HANDOFF_EVAL_2026-08-03_7.md (FISCAL-SAT) — ya DESBLOQUEADO.
Gasto de esta sesión: diagnóstico $0 + probe Sonnet ~$0.09 (OK del dev).

---

## 0. TL;DR — el #5 se equivocó de causa

1. El #5 dijo: 6 declines COMEX (C1,C2,C4,C5,C6,C7) = **"GAP CORPUS / falta el PDF"** → FIX-C
   (reindexar). **ESO ES FALSO.** Grep en metadata.json COMEX: el texto de los 6 SÍ está
   indexado. NO falta ningún PDF. NO hay FIX-C pendiente de documento ausente.
2. Causa real = **metadata de `articulo` rota a gran escala.** El chunker viejo
   `structure_aware` congeló el artículo del chunk-cabecera y lo arrastró a las
   continuaciones. Auditoría $0:
   ```
   COMEX      90% de chunks (con encabezado en texto) tienen campo `articulo` ERRADO
   FISCAL-SAT 30% errado
   LABORAL    10%  ·  CONSUMIDOR 3%   (chunker nuevo, sanos)
   ```
   Ejemplo canónico: Ley Aduanera, 14 chunks seguidos etiquetados `articulo='13.'` cuyos
   textos son ARTÍCULO 14, 14-B, 14-C, 14-D, 15, 144. Sólo 19 valores DISTINTOS para 915
   chunks.
3. **Por qué mata respuestas** (cadena verificada en search.py):
   - `generar_respuesta` (L4131) arma el encabezado `[Fragmento N | Art: {reg['articulo']}]`
     que ve Sonnet. Con la metadata rota, a Sonnet se le dice que un texto del Art.151 es
     "Art.13" → cita mal.
   - `validar_groundedness` (L4778) arma `arts_en_contexto` del MISMO campo roto → cuando
     Sonnet cita bien el número tomándolo de la PROSA, el guardrail no lo halla y VETA la
     cita correcta → decline. C5 es exactamente esto.
4. C1/C2/C4/C6/C7 = ranking (el chunk correcto existe pero no llega al top-8). Post-metadata,
   se atacan con sub-queries dirigidas por concepto aduanero (hoy OFF en escudo).

---

## 1. EL FIX (FIX-B, $0 de embeddings, POST-PROCESO de metadata)

Script: `scripts/fix_b_repoblar_articulo.py` (ESCRITO, validado en dry-run).
Qué hace: recorre metadata.json por documento en orden `num_chunk`, re-deriva `articulo`
del PRIMER encabezado real del texto de cada chunk (`[Art. N |` estructural, o `ARTÍCULO N`
en prosa). Si el chunk es continuación (sin encabezado nuevo) HEREDA el del anterior.

SEGURIDAD (permit-only): SÓLO reescribe el campo `articulo`. NO toca `texto`, `id`,
`embedding`, ni el `.faiss`. NO re-embeddea (el vector no cambia). Reversible: hace
`.bak_fixb_<timestamp>` antes de escribir.

### Evidencia DRY-RUN (ya corrida, $0)
```
COMEX:      17,863/19,003 chunks reetiquetados. mismatch 90% -> 4%.
            Ley Aduanera ahora tiene tags 150(8) 151(21) 152(8) 153(12) — antes 151/152 = 0.
            valores distintos de `articulo`: 19 -> 213.
FISCAL-SAT: 10,584/21,141 reetiquetados. mismatch 30% -> 4%.
```
El 4% residual son chunks de tablas/anexos sin encabezado limpio (aceptable; los cazan
`_PAT_ART_TEXTO` L4801 + familia R1x del guardrail).

---

## 2. PRÓXIMO PASO CONCRETO (ejecutar en orden)

### PASO 1 — aplicar a COMEX (con backup)
```
cd /home/leoncio13_/code/paso-cero
venv/bin/python scripts/fix_b_repoblar_articulo.py --rama COMEX --apply
```
Verificación $0 inmediata: re-correr con `--dry-run` → debe reportar mismatch ~4% y
"chunks cambiados: 0" (idempotente). Confirmar que existe el `.bak_fixb_*`.

⚠️ El `.faiss` NO se toca → NO hay que reconstruir el índice ni reembeddear. El servicio
recoge la metadata nueva al reiniciar (o al invalidar `_INDICE_CACHE`; ver memoria
"Fantasma-latencia").

### PASO 2 — probe Sonnet acotado (GASTA ~$0.09, pedir OK al dev como manda AGENTS.md #3)
```
venv/bin/python scripts/_probe_comex_veto.py   # los declines C1..C8 del #5
```
Leer `guardrail_razon` de cada uno. Éxito esperado: C5 pasa de decline a RESPONDE (el
guardrail ya encuentra Art.151/152 en `arts_en_contexto`). C1,C2,C4,C6,C7 pueden seguir
declinando por RANKING (no metadata) — ése es el siguiente fix (sub-queries), NO regresión.

NO correr las 12 de vial (regla AGENTS.md #1): el fix es metadata de una rama escudo, no
toca vial ni código compartido. `grep` de confirmación: el script sólo escribe COMEX/*.

### PASO 3 — registrar resultado del probe en el PLAYBOOK sec 6 y pasar a FISCAL-SAT
Ver HANDOFF_EVAL_2026-08-03_7.md (FISCAL-SAT), que reusa el MISMO script con --rama FISCAL-SAT.

---

## 3. ARCHIVOS DE ESTA SESIÓN
```
scripts/fix_b_repoblar_articulo.py        FIX-B. ESCRITO + validado dry-run. NO aplicado aún.
docs/INVENTARIO_CORPUS_POR_FAISS.md       NUEVO. Inventario de los 6 FAISS + matriz de cruce + integridad metadata.
docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md       sec 6 NUEVA (bug metadata) + corrección al #5.
HANDOFF_EVAL_2026-08-03_6.md              este.
HANDOFF_EVAL_2026-08-03_7.md              plan FISCAL-SAT (mismo fix).
```

## 4. LO QUE NO SE DEBE HACER
- NO buscar/agregar el "PDF faltante": no falta ninguno (probado $0).
- NO reembeddear ni reconstruir el .faiss: el fix es sólo metadata.
- NO relajar `validar_groundedness`: el guardrail está bien; se le arregla el insumo.
- NO correr las 12 de vial por este fix (escudo-scoped, metadata COMEX).
