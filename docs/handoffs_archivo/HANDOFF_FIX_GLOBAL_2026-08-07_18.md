# HANDOFF_FIX_GLOBAL_2026-08-07_18 — Parser único CABLEADO y VERDE ($0). Retomar en FASE 3 (diagnóstico $0) → FASE 4 (batería Sonnet, GASTA, con OK).

> Para retomar: sesión NUEVA y di **"lee HANDOFF_FIX_GLOBAL_2026-08-07_18 y ejecuta la FASE 3 (diagnóstico $0 de ejes). Cuando la tengas, pídeme OK y corre la FASE 4 (batería Sonnet ~$0.11)."**
> Este documento es autocontenido. Sucede a HANDOFF_FIX_GLOBAL_2026-08-06_17 (FASES 1–2, YA EJECUTADAS Y VERDES). Handoffs numerados: el número más alto manda (AGENTS.md §2).

---

## 0. LEE ESTO PRIMERO (reglas de la casa)

- **$0 primero (AGENTS.md §3):** editar archivos/skills NO gasta. FASE 3 es $0 (carga FAISS+embeddings, SIN API). FASE 4 GASTA (~$0.11 Sonnet+Haiku) → pedir OK explícito ANTES.
- **NO tocar vial.** Verificado: el parser nuevo es superset compatible; `extraer_ids_de_texto("el artículo 62 dispone") == {"62"}`. El carril vial ve el mismo comportamiento.
- **NO reindexar ninguna rama.** El fix es de lectura (guardrail); la metadata ya tiene los IDs. `pipeline.py` fase5/7 hace REBUILD por ciudad (BORRA+reconstruye) → peligro.
- **NO guardar en memoria** (llena).
- **NO celebrar métricas parciales.** Estándar: 10/10 fundado. Declinar honesto es piso, no techo.
- **Bitácora obligatoria (AGENTS.md §5):** el fix R2 aún NO está registrado en `docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md`. Registrarlo tras FASE 4 verde (ver §6).

---

## 1. QUÉ SE HIZO EN ESTA SESIÓN (FASES 1–2 — TODO $0, TODO VERDE)

El bug estructural (auditoría §1 del #17): el guardrail cosechaba IDs de la respuesta con
`re.findall(r"(?:art(?:iculo)?\.?\s*)(\d+)")`, que (1) EXIGÍA la palabra "art" — no veía
"Regla 2.5.1", "numeral 5.3", "NOM-068" — y (2) solo capturaba `\d+` — "13-A"→"13", "6o"→"6".
Además, la normalización de formas estaba GATEADA a COMEX/FISCAL-SAT, cuando el problema es por
DOCUMENTO (cualquier rama puede traer un doc punteado), no por rama. Ese gate ERA el bug.

### FASE 1 — Parser único (router/legal_ids.py)
- **NUEVO `extraer_ids_de_texto(texto) -> set`**: cosecha las 5 familias de ID en prosa Y en
  texto de chunk, sin gating. Reconoce: numeral entero (59, 167), ordinal (6o, 1o), sufijo/bis
  (13-A, 29-A, 137 bis), punteado con/sin prefijo (Regla 2.5.1, RGCE-7.1.2, numeral 5.3), y NOM
  (NOM-068 → cosecha 'NOM068' + el numeral). Palabra-guía obligatoria (artículo/art/regla/
  numeral/apartado/inciso/fracción) para NO cosechar años/montos.
- **Prefijo `NOM\d+` añadido** a `_RE_PREFIJO_COLECCION` para que 'NOM068-5.3' → formas {'5.3','5'}.
- **CLAVES DE TESIS se mantienen en `claves_citadas_en_pool`** (NO se metieron al parser numérico):
  su validación requiere el pool recuperado (match verbatim airtight). Es lo que YA funcionaba;
  no se deshizo.
- **`__all__` actualizado**; autotest ampliado (R2 extractor + NOM + no-regresión vial + anti-fuga).
- Verificación: `./venv/bin/python router/legal_ids.py` → **AUTOTEST OK, exit 0**.

### FASE 1 — Probe $0 (tests/probe_parser_ids_global.py) — NUEVO ARCHIVO
- 18 checks: 5 tipos en prosa + 5 tipos en chunk + anti-fuga + no-regresión vial.
- `./venv/bin/python tests/probe_parser_ids_global.py` → **18/18 VERDE, exit 0**.

### FASE 2 — Cableado en search.py::validar_groundedness (3 cambios)
1. **L~5118**: `re.findall(art \d+)` → `from router.legal_ids import extraer_ids_de_texto as _extraer_ids; arts_en_respuesta = _extraer_ids(respuesta_n)`.
2. **L~5232**: `if str(ciudad).strip().upper() in ("COMEX","FISCAL-SAT"):` → `if True:  # universal — el parser único ya no gatea por rama (R2)`. La expansión `expandir_conjunto` es permit-only/monotónica; para IDs enteros pelados (vial) es no-op.
3. **L~5305 (R1g clave-aware)**: quitado el mismo gate `and str(ciudad)... in ("COMEX","FISCAL-SAT")`. El guard solo dispara si hay chunks tipo 'tesis' con 'clave' en el pool (solo ramas -JURISPRUDENCIA), así que es seguro universalizarlo.
- **NO se tocó** `_PAT_ART_TEXTO` (cosecha del `[Art. N]` propio del chunk): usar el extractor completo sobre el cuerpo reintroduciría la fuga de cross-refs que R1b arregló. La universalización vive en la EXPANSIÓN de formas, no en la cosecha del chunk.

### FASE 2 — Probes de no-regresión ($0, key en blanco)
- `ANTHROPIC_API_KEY= ./venv/bin/python tests/probe_noregresion_r1d.py` → **13/13 VERDE** (COMEX/FISCAL sin falso-bloqueo, 3 citas fabricadas siguen bloqueadas, CDMX intacto, todo método LOCAL).
- **NUEVO** `tests/probe_parser_cableado_e2e.py` → **6/6 VERDE**: demuestra capacidad nueva end-to-end vía `validar_groundedness`: (A) "Regla 2.5.1" sin 'art' = síntoma C5; (B) "numeral 5.3"; (C) "NOM-068 numeral 5.3"; (D) rama NO-COMEX (LABORAL) punteado ahora valida (gate eliminado); (E) "Regla 9.9.9" fabricada sigue bloqueada; (F) CDMX art 62 sin regresión.

### Estado git (NO commiteado aún — decidir con el usuario)
Archivos modificados/creados por esta sesión:
- M `router/legal_ids.py` (parser + autotest)
- M `search.py` (3 cambios en validar_groundedness)
- ?? `tests/probe_parser_ids_global.py` (nuevo)
- ?? `tests/probe_parser_cableado_e2e.py` (nuevo)
NOTA: el árbol trae MUCHO ruido previo sin trackear (data/backups/handoffs). **NUNCA `git add -A`** (AGENTS.md / #17 §7). Si se commitea, hacerlo archivo-por-archivo.

---

## 2. COMANDO DE VERIFICACIÓN RÁPIDA (correr al retomar, confirma que sigue verde, $0)
```
cd /home/leoncio13_/code/paso-cero
./venv/bin/python router/legal_ids.py
./venv/bin/python tests/probe_parser_ids_global.py
ANTHROPIC_API_KEY= ./venv/bin/python tests/probe_noregresion_r1d.py
ANTHROPIC_API_KEY= ./venv/bin/python tests/probe_parser_cableado_e2e.py
```
Esperado: autotest OK + 18/18 + 13/13 + 6/6, todo exit 0, todo método LOCAL.

---

## 3. FASE 3 — DIAGNÓSTICO $0 DE EJES (SIGUIENTE PASO — HACER PRIMERO)

Objetivo (#17 §3 FASE 3): antes de gastar en Sonnet, separar DÓNDE está el trabajo real en las
~10 queries de la batería. Por cada query, registrar 3 flags SIN generación (solo FAISS+BM25):
  1. ¿el `articulo`/`clave` esperado aparece en el POOL recuperado? → eje **RETRIEVAL**
  2. ¿`extraer_ids_de_texto` cosecharía ese id del lado-respuesta esperado? → eje **GUARDRAIL**
  3. resto → candidato **SONNET** (declinó honesto)
Entregable: tabla de 10 filas (una por query) → dice si el hueco es de recuperación, de guardrail
o genuino de generación. Esto es $0 (carga embeddings/FAISS pero NO llama API).

Las 10 queries están en `scripts/_spotcheck_tesis_10.py` (constante QUERIES: 5 FISCAL-SAT F1–F5 +
5 COMEX C1–C5, todas de jurisprudencia). Reusar esa lista.

Ruta de recuperación en search.py (confirmar firmas al retomar — la inspección AST quedó pendiente):
funciones relevantes = `buscar`, `buscar_con_evaluacion`, `_faiss_search`, `_bm25_search`,
`_rrf_fusion_multi`, `_recuperar_tesis_juris`. OJO: `buscar_con_evaluacion` invoca Haiku (QE +
reranker + evaluador de suficiencia) → ESO GASTA. Para FASE 3 $0 hay que usar SOLO la capa
FAISS+BM25+RRF (sin QE Haiku, sin reranker Haiku, sin evaluador). Verificar cuál función expone
el pool crudo sin escalar a Haiku; si no existe una entrada limpia, construir un script diag que
llame directamente a `_faiss_search`/`_bm25_search`/`_rrf_fusion_multi` con la key en blanco.
CLAVE ANTI-TRAMPA (skill guardrail-grounding): blanquear ANTHROPIC_API_KEY para garantizar $0 real.

Crear `scripts/_diag_fase3_ejes.py` (nuevo, $0), salida JSON `scripts/_diag_fase3_ejes_out.json`,
tabla de 10 filas: tag | rama | art/clave_esperado_en_pool (S/N) | guardrail_cosecharia (S/N) | eje.

---

## 4. FASE 4 — BATERÍA SONNET ACOTADA (SOLO CON OK EXPLÍCITO — GASTA ~$0.11)

Correr `scripts/_spotcheck_tesis_10.py` UNA vez (patrón correcto: buscar_con_evaluacion →
generar_respuesta; NO leer meta["respuesta"]). Salida: `scripts/_diag_tesis_10_out.json`.
Meta: **10/10 fundado** en COMEX/FISCAL, 0 alucinaciones de clave/artículo. Comparar contra
baseline. Verificar que las respuestas que antes se DECLINABAN por falso-bloqueo de formato
(Regla X.Y.Z, NOM, tesis) ahora pasen grounded, y que ninguna cita fabricada pase.
```
cd /home/leoncio13_/code/paso-cero && ./venv/bin/python scripts/_spotcheck_tesis_10.py
```

---

## 5. ARCHIVOS CLAVE
- `router/legal_ids.py` — parser único. NUEVO `extraer_ids_de_texto`; `formas_comparables`/
  `expandir_conjunto`/`normalizar_id_articulo`/`claves_citadas_en_pool` (permit-only). Autotest inline.
- `search.py::validar_groundedness` (L~5013–5350) — guardrail. Cambios R2 en L~5118, L~5232, L~5305.
- `tests/probe_parser_ids_global.py` — probe FASE 1 (18 checks, $0, sin importar search).
- `tests/probe_parser_cableado_e2e.py` — probe FASE 2 (6 casos e2e vía validar_groundedness, $0).
- `tests/probe_noregresion_r1d.py` — probe anti-fuga COMEX/FISCAL (14 casos, $0).
- `scripts/_spotcheck_tesis_10.py` — batería E2E que GASTA (~$0.11). Solo con OK (FASE 4).
- `docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md` — bitácora. Registrar R2 tras FASE 4 verde.
- `docs/AUDITORIA_ESTRUCTURA_CORPUS.md` — auditoría FASE 0 (tabla de 5 tipos de ID).

---

## 6. TRAS FASE 4 VERDE (cerrar el ciclo)
1. **Bitácora**: registrar en `docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md` la sección "R2 — parser único,
   jubila R1..R1g gating; extractor universal `extraer_ids_de_texto`" (bug→causa→fix→verificación→transferible).
2. **Skill** (petición del usuario): crear "indexar-nueva-area-legal" (append incremental sin rebuild +
   parser universal que ya cubre cualquier formato de ID). El golazo: áreas nuevas y jurisprudencias
   semanales se vuelven triviales.
3. **PASO 6 orden de archivos** (petición explícita del usuario — $0, pedir OK antes de mover/borrar):
   - Archivar `HANDOFF_*` sueltos de la raíz → `docs/handoffs_archivo/` (solo el N más alto vive en raíz).
     HAY ~90 handoffs en raíz (paja). Mover solo .md históricos; NUNCA borrar código/backups sin OK.
   - Logs/diagnósticos viejos (`*.log`, `scripts/_*_out.json`) → `.gitignore` o `scratch/`.
   - Backups pesados `07-index/_*_bak_*`: confirmar cuáles son seguros ANTES de tocar. NUNCA `git add -A`.
   - Regla del usuario: NO deshacerse de NADA que funcione (código armado, índices, backups vivos);
     solo la paja (handoffs viejos, logs). El PASO 6 (playbook + skills) se completa cuando el proceso
     esté todo verde — así confirmamos que el proceso funcionó antes de documentarlo.

---

## 7. NO-HACER (explícito)
- ❌ NO reindexar ninguna rama (pipeline fase5/7 BORRA+reconstruye).
- ❌ NO tocar el carril vial (verificado: extractor da {"62"} para "art 62").
- ❌ NO correr FASE 4 (Sonnet/Haiku) sin OK explícito del usuario.
- ❌ NO volver a gatear el parser por rama (ese ERA el bug).
- ❌ NO meter claves de tesis al set numérico (viven en claves_citadas_en_pool, pool-verbatim).
- ❌ NO guardar en memoria (llena).
- ❌ NO `git add -A` (árbol es campo minado de data/backups sin trackear).
- ✅ SÍ correr las 4 probes de §2 al retomar para confirmar verde antes de FASE 3.
- ✅ SÍ pedir OK antes de FASE 4 y antes de mover/borrar archivos (PASO 6).
