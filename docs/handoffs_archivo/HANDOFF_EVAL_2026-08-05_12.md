# HANDOFF_EVAL_2026-08-05_12 — Boost por Documento Nombrado IMPLEMENTADO + MEDIDO (cierra handoff #11)

Fecha: 5 agosto 2026
Handoff anterior: HANDOFF_EVAL_2026-08-04_11.md (proponía el boost; ESTE lo ejecuta y mide).
Estado: **BOOST IMPLEMENTADO, VERIFICADO $0, y MEDIDO con harness ($0.1434). Working tree SUCIO,
NADA commiteado. Decisión de commit pendiente (ver §4).**

---

## 0. TL;DR
- Se implementó la Opción 1 del handoff #11 (Boost por Documento Nombrado, mecanismo A: listas FAISS+BM25
  restringidas al doc nombrado, sumadas al RRF). $0 de API en la lógica, determinista, gated.
- HyPE se dejó cableado + activo (Opción 2). Coexiste con el boost sin romperlo.
- Harness NUEVO con las 10 consultas de defensa del dev: **global 80%, FISCAL 100%, COMEX 60%, 0 MAL,
  0 alucinaciones, $0.1434.**

---

## 1. QUÉ SE IMPLEMENTÓ

### 1.1 Nuevo módulo `router/documentos_nombrados.py`
Diccionario POR RAMA (solo FISCAL-SAT y COMEX tienen entradas) que mapea el lenguaje del abogado
("Ley del IVA", "Código Fiscal", "Ley Aduanera", "T-MEC", "RGCE", "LIGIE", "Anexo 24"...) a los nombres
EXACTOS del campo `documento` en metadata.json (verificados contra ambas ramas). API:
- `detectar_docs_nombrados(query, rama) -> set(matchers)` — set vacío si la rama no tiene mapa.
- `doc_coincide(documento, matchers) -> bool` — soporta exacto, prefijo (`TMEC_*`), contiene (`*delasRGCEpara2026*`).

### 1.2 Cableado en `search.py buscar()` (~L2916, tras el bloque HyPE, antes del RRF)
```
_docs_boost = detectar_docs_nombrados(query, filtro)
if _docs_boost:  # solo FISCAL-SAT/COMEX
    _idx_boost = [i in indices_validos si registros[i].documento coincide]
    faiss/bm25 RESTRINGIDO a _idx_boost (q_esp + query_juridica) -> append a _listas_faiss/_listas_bm25
_rrf_fusion_multi(_listas_faiss, _listas_bm25, peso_bm25=_peso_bm25_para(...))
```
Aditivo, reversible, determinista.

### 1.3 Gate de seguridad (OJO: el handoff #11 estaba invertido)
El handoff #11 §4.3 decía "desactivar en `_es_escudo`". ESO ESTABA MAL: FISCAL-SAT y COMEX **SÍ** son
escudo (`CORPUS_ESCUDO_LEGAL = {CONSUMIDOR, LABORAL, FISCAL-SAT, COMEX}`). El gate correcto (implementado)
es **"la rama tiene diccionario"**: solo FISCAL-SAT/COMEX → todo lo demás (vial CDMX/GDL/MTY/carreteras)
→ `detectar_docs_nombrados` devuelve set vacío → pipeline byte-idéntico. Verificado con 5 ramas viales.

---

## 2. VERIFICACIÓN $0 (TODO VERDE, correr para reproducir)
- `venv/bin/python scripts/_probe_boost_doc.py` → import OK; 10/10 queries mapean correcto; gate vial
  vacío; gate "query sin ley" vacío; doc_coincide OK; docs existen indexados.
- `venv/bin/python scripts/_probe_boost_efecto_rrf.py` → efecto real sobre ranking RRF (sin Haiku):
  · FISCAL Ley_IVA: chunks del doc nombrado en top-12 pasan de **3 → 12** (+9).
  · COMEX Ley_Aduanera: **3 → 12** (+9), primer chunk del doc sube de **rank 5 → 1**.

Esto ataca directamente el diagnóstico raíz del handoff #11 §3 (saturadores aplastan la ley nombrada).

---

## 3. HARNESS MEDIDO ($0.1434, aprobado por el dev)
`scripts/_eval_fiscal_comex_handoff11.py` — 10 consultas de defensa REAL del dev (5 FISCAL: EFOS,
embargo cuentas, CSD, IVA negada, resp. solidaria; 5 COMEX: PAMA, IMMEX cert, verificación origen T-MEC,
clasificación arancelaria, regularización). Config: boost ON + HyPE ON.

```
Total: 10 | BIEN(1.0): 6 | RETRIEVAL_POBRE(0.5): 4 | MAL(0.0): 0
Puntos: 8.0/10  INDICE: 80.00%  Costo: $0.1434  |  0 alucinaciones
  FISCAL-SAT: 5.0/5 = 100%   (todos BIEN, boost activo en las 5)
  COMEX:      3.0/5 = 60%     (DC5 BIEN; DC1-DC4 RETRIEVAL_POBRE cob 0.33)
```
Salidas: `/tmp/harness_h11_out.txt` (verbose con trazas `[BOOST-DOC]`), `/tmp/eval_fiscal_comex_handoff11.jsonl`.

### 3.1 Lectura de los COMEX RETRIEVAL_POBRE (importante, NO es fallo del boost)
DC1-DC4 dieron respuesta SUSTANTIVA y CORRECTA (0 alucinaciones) pero calificaron 0.5 porque la rúbrica
exige cobertura ≥0.5 de `docs_esperados` y en COMEX se pusieron **3 docs esperados exigentes por query**
(p.ej. Ley_Aduanera+Reglamento+RGCE); recuperar 1/3 = 0.33 < 0.5. El boost SÍ activó (trazas lo confirman,
p.ej. DC1 "6883 chunks priorizados"). Es artefacto de rúbrica, no de retrieval. DC5 con 2 docs esperados
→ 1.0 y cita el Art.101 Ley Aduanera correcto. **Antes de concluir que COMEX regresó, comparar contra un
run boost-OFF sobre ESTAS mismas queries** (el swing COMEX ±12% por no-determinismo del loop está
documentado en handoff #11 §2.2). No hay baseline OFF de estas 10 queries todavía.

### 3.2 HyPE
HyPE solo tiene `hype_index.bin` en FISCAL-SAT → en COMEX no aplica (traza sin `[HyPE]`). En FISCAL
coexiste con el boost (ambos suman listas al RRF) y FISCAL salió 100%. No hay evidencia de interferencia.
Para aislar HyPE del boost habría que correr boost-ON/HyPE-OFF (renombrar hype_index.bin) — no crítico ahora.

---

## 4. DECISIÓN PENDIENTE: COMMIT

**NADA commiteado.** Working tree acumula semanas de cambios (HyPE, A2/A3, guardrail #8, boost). Reglas:
- El boost toca `search.py buscar()` que es CÓDIGO COMPARTIDO (lo usa el carril vial). AGENTS.md #1/#4
  exigen gate vial `tests/harness_produccion.py --si` (12 casos, ~$0.48) ANTES de commitear código
  compartido. **PERO** el boost está gated para vial ($0 verificado: vial → set vacío → pipeline idéntico).
  Verificación $0 previa obligatoria: grep/probe que confirme que vial pasa por el código viejo.
- Opciones para la próxima sesión:
  1. Correr gate vial (~$0.48, PEDIR OK) → si 12/12 verde → commit del boost aislado.
  2. Dejar en working tree como el resto (HyPE/A2) hasta consolidar todo en un commit revisado.
- **Recomendación:** commit AISLADO del boost (`router/documentos_nombrados.py` + el bloque en `buscar()`)
  tras gate vial verde, porque es la pieza más madura y validada. NO arrastrar HyPE/A2 sin su propia validación.

---

## 5. DEUDA / SIGUIENTE
- **Rúbrica COMEX**: revisar si 3 docs_esperados por query es realista o si debe ser "al menos el doc
  núcleo". Afecta la métrica, no el sistema.
- **A/B boost OFF vs ON** sobre las 10 queries para cuantificar el efecto limpio (no hecho; ~$0.29).
- **Corpus**: ver `HANDOFF_CORPUS_2026-08-05_1.md` (completar librerías COMEX+FISCAL, pipeline descarga
  + clasificador). Es el FRENTE 2 independiente.
- Deuda heredada sigue abierta (handoff #11 §7): guardrail #8 sin commit, A2/A3 sin commit.

## 6. ARCHIVOS
```
router/documentos_nombrados.py                    NUEVO — dicc nombre→documento por rama (boost)
search.py ~L2916 (dentro de buscar())             cableado del boost (bloque [BOOST-DOC])
scripts/_probe_boost_doc.py                        verificación $0 detección + gate
scripts/_probe_boost_efecto_rrf.py                 verificación $0 efecto sobre ranking (3→12)
scripts/_eval_fiscal_comex_handoff11.py            harness 10q del dev (medir; ~$0.14, PEDIR OK)
/tmp/harness_h11_out.txt                           última corrida verbose (boost ON+HyPE ON)
07-index/{FISCAL-SAT,COMEX}/metadata.json          nombres EXACTOS de `documento` (base del dicc)
```
