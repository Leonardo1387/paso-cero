# HANDOFF_FIX_GLOBAL_2026-08-08_26 — CIERRE: FIX #25 completo (TAREA 1 FISCAL + TAREA 2 COMEX) VERDE e2e.

> Para retomar: sesión NUEVA y di **"lee HANDOFF_FIX_GLOBAL_2026-08-08_26"**.
> Autocontenido. Sucede a HANDOFF_FIX_GLOBAL_2026-08-08_25 (que dejó TAREA 1 aplicada y TAREA 2
> pendiente). ESTE handoff cierra AMBAS con evidencia verbatim (regla AGENTS.md §6).
> NUMERACIÓN: contador temático (…24 → 25 → **este 26**). Estado: **CERRADO, nada bloqueante**.

---

## 0. REGLAS DE LA CASA (recordatorio)
- **$0 primero:** editar archivos NO gasta. Retrieval con `api_key=""` = camino determinista $0.
- **Prod INTACTO:** no se reindexó nada. Todo fue edición de FLUJO en `search.py`. Ningún
  `faiss_index.bin` ni `metadata.json` tocado.
- **Los `M` en `git status`** (search.py/pipeline.py/FISCAL-SAT/metadata.json) son PRE-EXISTENTES.
  **NUNCA `git add -A`.** Memoria ~99% llena.
- **CLI:** no exportar `ANTHROPIC_API_KEY` en el shell (el security-scan lo bloquea como HIGH).
  Los scripts de verificación leen la key del `.env` directamente (fallback ya incluido).

---

## 1. QUÉ SE HIZO (2 fixes, ambos en search.py, $0, gated escudo, VIAL-safe)

### TAREA 1 — tesis con query CRUDA (no la traducida por Haiku). [search.py L3763]
Bug: `_recuperar_tesis_juris` se alimentaba con `query_juridica_loop` (traducida coloquial→jurídico
por Haiku, pensada para vial). En queries FISCAL/COMEX ya-jurídicas eso DESVIABA el match del
índice -JURISPRUDENCIA. Fix: pasar `query` (la cruda del usuario). La LEY sigue usando la traducida.

### TAREA 2 — filtro anti-laboral-puro. [search.py ~L2478 helper + ~L2500 filtro de `iv`]
Diagnóstico que CORRIGE la premisa del §5 del handoff #25: el "ruido" era UNA tesis
`PR.P.T.CS. J/22 L` (materia='Laboral', "SEPARACIÓN DE JUICIOS LABORALES") que rankeaba #1 en COMEX
por tokens procesales genéricos compartidos y robaba un slot de CUOTA_TESIS=2, dejando la tesis
Anexo-24 correcta fuera del set final.
- Palancas del §5 DESCARTADAS con evidencia $0: peso_bm25 SATURADO (target atascado en rank#4 de
  peso 2.0→6.0); subir CUOTA_TESIS es constante GLOBAL que ensucia FISCAL con tesis marginales.
- Fix aplicado: helper módulo `_es_tesis_solo_laboral(materia)` (excluye si, tras quitar tokens
  genéricos 'comun'/'general', la materia es EXCLUSIVAMENTE laboral; preserva mixta como
  'Administrativa, Laboral') + filtro del universo `iv` en `_recuperar_tesis_juris` ANTES de
  FAISS/BM25. Impacto: COMEX −19 tesis (3%), FISCAL −54 (1%). Determinista, $0.

---

## 2. EVIDENCIA VERBATIM (regla §6)

### 2a. Probe $0 permanente de no-regresión: `tests/probe_juris_filtro_laboral.py`
Comando: `cd /home/leoncio13_/code/paso-cero && ANTHROPIC_API_KEY="" venv/bin/python tests/probe_juris_filtro_laboral.py`
Salida (13/13 OK):
```
[helper] _es_tesis_solo_laboral: 'Laboral'->filtra, 'Comun,Laboral'->filtra, 'Laboral,Comun'->filtra,
         'Administrativa,Laboral' mixta->NO filtra, 'Administrativa'->NO filtra, vacia->NO filtra
[gate]   CUERNAVACA->[], CDMX->[]   (vial byte-identico)
[FISCAL] recupera 6 tesis; ninguna laboral-pura
[COMEX]  PR.P.T.CS. J/22 L NO en pool; Anexo-24 PR.A.C.CN. J/24 A en top-2
         (top3=['PR.A.C.CN. J/24 A','2a./J. 76/2022','PC.III.C. J/4 K']); ninguna laboral-pura
RESULTADO: OK TODO VERDE ($0). Fix #25 (T1+T2) sin regresion.
```

### 2b. Verificación PAGADA e2e (pipeline completo, Haiku activo): `scripts/_verif_fix25_e2e.py`
Comando: `cd /home/leoncio13_/code/paso-cero && venv/bin/python scripts/_verif_fix25_e2e.py`
(lee la key del .env; NO exportar en shell). Salida:
```
[FISCAL-SAT] embargo precautorio -> OK  (PR.A.C.CN. J/7 A + XI.1o.A.T. J/46)
[FISCAL-SAT] materialidad 69-B   -> OK  (2a./J. 133/2015 + III.7o.A.1 A)
[COMEX] Anexo 24 (TAREA 2)       -> OK  (PR.A.C.CN. J/24 A + 2a./J. 76/2022, 0 laboral)
VEREDICTO GLOBAL: VERDE — todas las FISCAL traen la tesis correcta
```

---

## 3. ARCHIVOS TOCADOS (NO commit hecho; los `M` previos son ajenos)
- `search.py`: L3763 (query cruda) + helper `_es_tesis_solo_laboral` y filtro `iv` en
  `_recuperar_tesis_juris`.
- `tests/probe_juris_filtro_laboral.py` (NUEVO, probe $0 permanente).
- `scripts/_verif_fix25_e2e.py` (NUEVO, verificación pagada e2e; lee key del .env).
- `docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md`: entrada FIX #25 + TAREA 2 RESUELTA (bitácora §6).
- Andamiaje $0 archivado en `tests/_archivo/`: `_poc_diag_comex_tesis_rank.py`,
  `_poc_comex_ruido_laboral.py`, `_poc_filtro_laboral.py`, `_poc_materia_cobertura.py`,
  `_poc_cuota_tesis_tradeoff.py`. Los `_poc_diag_query_exacta.py` y `_verif_traduccion_vs_cruda.py`
  siguen en `scripts/` (los usa el handoff #25).

---

## 4. PENDIENTES (ninguno bloqueante)
- **Deploy:** el fix vive en el repo local; NO se hizo commit ni push. Si producción (Railway/
  Streamlit) corre otra versión, el arreglo llega tras commit + deploy. El usuario decide cuándo.
- **Handoff 24 (reindex jerárquico FISCAL-LEY):** sigue ORTOGONAL y válido como mejora de LEY;
  evaluar aparte. No lo tocó este trabajo.

## 5. SÍNTESIS EN UNA FRASE
FIX #25 cerrado: las tesis se buscan con la query cruda (T1, FISCAL limpio) y se excluye la tesis
laboral-pura que robaba slot de cuota en COMEX (T2, Anexo-24 sube a #1); verificado $0 (probe
permanente) y PAGADO e2e (VERDE global). Prod intacto, sin deploy.
