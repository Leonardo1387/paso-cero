# HANDOFF_FIX_GLOBAL_2026-08-06_17 — Parser único de IDs legales (jubila R1..R1g). Objetivo: COMEX y FISCAL a 10/10 sin reindexar, sin tocar vial.

> Para retomar: abre sesión NUEVA desde cero y di **"lee HANDOFF_FIX_GLOBAL_2026-08-06_17 y ejecuta la FASE 1 (parser + probe $0). NO reindexar, NO tocar vial, NO batería Sonnet hasta que yo apruebe la probe verde."**
> Este documento es autocontenido. Sucede a HANDOFF_AUDITORIA_2026-08-06_16 (auditoría FASE 0, ya ejecutada). Handoffs numerados: el número más alto manda (regla AGENTS.md §2).

---

## 0. LEE ESTO PRIMERO (contexto humano + reglas de la casa)

- **$0 primero (AGENTS.md §3):** editar archivos/skills NO gasta. Evals/harness/Sonnet SÍ gastan → pedir OK explícito antes. La FASE 1 completa es $0.
- **NO tocar vial.** El carril vial (CDMX/GDL/MTY, app.py SYSTEM_PROMPT vial, Capa A/verificador_caso, RRF global, _CATEGORIA_ARTICULOS, KEYWORDS vial) queda intacto. El parser nuevo es un SUPERSET compatible: para `art 62` sigue devolviendo "62", así que el path vial pasa por el mismo comportamiento. Verificación $0 obligatoria antes de tocar: `grep` que confirme que el default no altera vial.
- **NO reindexar ninguna rama.** El fix es de lectura (guardrail), la metadata ya tiene los IDs. `pipeline.py` fase5/7 hace REBUILD por ciudad (BORRA+reconstruye, pipeline.py:1776) → peligro de perder docs. Añadir docs a rama viva = APPEND incremental manual, nunca el pipeline.
- **NO guardar en memoria** (llena; desperdicia turnos en loops de "no se pudo guardar").
- **NO celebrar métricas parciales.** El estándar del usuario: 10/10 fundado. Declinar honesto es piso, no techo.
- **Bitácora obligatoria (AGENTS.md §5):** todo fix de retrieval/pipeline se registra en `docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md` (bug→causa→fix→verificación→transferible).

---

## 1. DIAGNÓSTICO DEFINITIVO (de la auditoría FASE 0 — docs/AUDITORIA_ESTRUCTURA_CORPUS.md)

**El problema NO era raw vs indexación.** Refutado con datos. La metadata guarda los IDs de forma coherente; el prefijo de colección se mina a propósito (evita colisión de `Art.62` entre colecciones en el agrupador del generador — router/aeropuerto.py, router/servicios_auxiliares.py, _chunk_comex_core.py:148). No es corrupción.

**El problema real es la EXTRACCIÓN del lado-RESPUESTA en `search.py:5118-5120`:**
```python
arts_en_respuesta = set(re.findall(
    r"(?:art(?:iculo)?\.?\s*)(\d+)", respuesta_n, re.I))
```
Dos defectos estructurales:
1. **Exige la palabra "art".** "conforme a la **Regla 2.5.1**", "**NOM-068** numeral 5.3", "la **fracción IV**" → cosecha CERO. (Síntoma que destapó el enojo: C5, "Regla 2.5.1".)
2. **Solo captura `\d+`.** "artículo 2.5.1" → "2"; "artículo 13-A" → "13"; "artículo 6o" → "6". Pierde jerarquía/sufijo/ordinal.

El lado-CONTEXTO sí se normaliza (`formas_comparables`, R1d/e/f) pero SOLO para COMEX/FISCAL (gate línea 5227) y recibe lo que el regex roto ya mutiló. R1g tuvo que abrir un CANAL SEPARADO (`claves_citadas_en_pool`, 5290) porque el regex es incapaz de ver una clave de tesis. **Cada esquema nuevo = un canal/parche nuevo. Eso es el bucle que reaparece sesión tras sesión.**

**5 esquemas de ID confirmados en el corpus (medidos, tabla completa en la auditoría §A):**
1. numeral entero: `59`, `167`
2. ordinal: `1o`, `2o`, `6o` (Constitución, leyes federales) — HOY NO cubierto por ningún Rx
3. sufijo alfabético / bis: `13-A`, `29-A`, `137 bis`, `XIV Bis`
4. punteado con prefijo: `RGCE-7.1.2`, `INSTRUCTIVOCOM-1.1`, `NOM068-5.3`, `IMMEX-s19`, `TMEC4-4.5`, `ANEXO16DELASRG-s1`, `CARTAPORTE-s1`
5. clave de tesis: `PR.A.C.CN. J/24 A (12a.)`, `1a./J. 174/2025 (11a.)`, + `IX-TASS-3` (criterios TFJA)
(transversal) romano en `fraccion`: `I`, `IV`

**Hallazgo clave:** el problema NO es por rama sino por DOCUMENTO. Dentro de COMEX conviven numerales (Ley Aduanera) y punteados (RGCE, NOMs, T-MEC). Por eso gatear COMEX/FISCAL nunca cierra el hueco — cualquier rama nueva puede traer un doc punteado mañana.

---

## 2. EL FIX (diseño aprobado en papel — §D de la auditoría)

**Un parser único bidireccional en `router/legal_ids.py`** que reemplaza el regex `art (\d+)` y se aplica SIMÉTRICO a ambos lados (respuesta y contexto), sin gating por rama. Jubila R1..R1g (quedan como comentario histórico).

Firma nueva a implementar:
```python
def extraer_ids_de_texto(texto: str) -> set:
    """Cosecha TODOS los IDs citables de un texto (respuesta o chunk).
    Reconoce los 5 tipos. Permit-only: devuelve formas comparables, nunca inventa."""
```
Debe reconocer, en prosa Y en texto de chunk, con UN solo parser:
- `art[íi]culo N`, `art. N`, `N` pelado en contexto de cita
- punteados con/sin prefijo: `Regla 2.5.1`, `RGCE-7.1.2`, `7.1.2`
- NOMs: `NOM-068 ... 5.3`, `NOM068-5.3`
- sufijo/ordinal/bis: `13-A`, `29-A`, `137 bis`, `6o`, `1o`
- romano: `fracción IV`
- clave de tesis (absorbe `claves_citadas_en_pool` como caso `tipo_id=clave_tesis`)

Reutiliza `formas_comparables()` existente como generador de comparables (ya es permit-only y monotónico). El extractor es la pieza NUEVA; `formas_comparables` es la pieza que ya funciona.

**Diff conceptual (search.py):**
- L5118: sustituir `re.findall(art \d+)` por `extraer_ids_de_texto(respuesta_n)`.
- L5227: **eliminar el gate** `if ciudad in (COMEX, FISCAL-SAT)` — el parser ya es universal y permit-only, seguro para todas las ramas.
- L5290-5332 (R1g): colapsar al caso `clave_tesis` del parser único.
- NO tocar: chunker, índices, FAISS, carril vial.

**Por qué es seguro (permit-only, anti-alucinación intacto):** el parser solo AGREGA formas de la misma familia; un `Art. 999` inventado no matchea porque 999 no es forma comparable de ningún ID del contexto. Los 3 guards anti-alucinación (excepción inventada, cita de ley externa, alcohol) corren ARRIBA en `validar_groundedness` y NO se relajan. El fix solo convierte bloqueo-falso→permitir.

---

## 3. PLAN DE EJECUCIÓN POR FASES

**FASE 1 — Parser + probe $0 (sin gastar, sin reindexar, sin tocar vial):**
1. Implementar `extraer_ids_de_texto` en `router/legal_ids.py` + casos en su `_autotest()` (correr `venv/bin/python router/legal_ids.py`, exit 0).
2. Escribir probe `tests/probe_parser_ids_global.py` que valide, $0:
   - Captura de los 5 tipos con los ejemplos reales de la tabla §1 (lado-respuesta Y lado-contexto).
   - ANTI-FUGA: número/clave inventado NO matchea contexto real (reusar corpus de `tests/probe_noregresion_r1d.py`).
   - NO-REGRESIÓN VIAL: `extraer_ids_de_texto("el artículo 62 dispone")` == {"62", ...} — el path vial ve el mismo "62" de antes.
3. **PARAR y mostrar la probe verde al usuario.** No seguir sin su OK.

**FASE 2 — Cablear guardrail (tras OK de FASE 1, aún $0):**
4. Sustituir L5118, quitar gate L5227, colapsar R1g. Correr la probe de FASE 1 + `probe_noregresion_r1d.py` en verde $0.
5. Registrar en `docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md` (sección "R2 — parser único, jubila R1..R1g").

**FASE 3 — Separar ejes del 5/10 con diagnóstico $0 (§E auditoría), ANTES de gastar en Sonnet:**
6. Por cada una de las ~10 queries de la batería, registrar 3 flags SIN generación (solo FAISS+BM25):
   - (1) ¿el `articulo`/`clave` esperado aparece en el pool recuperado? → eje RETRIEVAL
   - (2) ¿`extraer_ids_de_texto` cosecharía ese id del lado-respuesta? → eje GUARDRAIL
   - (3) resto → candidato SONNET (declinó honesto)
7. Tabla de 10 filas. Esto dice DÓNDE está el trabajo real antes de gastar un token.

**FASE 4 — Batería Sonnet acotada (SOLO con OK explícito del usuario, GASTA ~$0.11):**
8. Correr `scripts/_spotcheck_tesis_10.py` (o la batería vigente) una vez. Meta: 10/10 fundado en COMEX/FISCAL. Comparar contra baseline. 0 alucinaciones de clave/artículo.

---

## 4. ARCHIVOS CLAVE (rutas confirmadas en FASE 0)

- `router/legal_ids.py` — HOGAR del parser. Ya tiene `normalizar_id_articulo`, `formas_comparables`, `expandir_conjunto`, `claves_citadas_en_pool`. Autotest: `venv/bin/python router/legal_ids.py`. AÑADIR aquí `extraer_ids_de_texto`.
- `search.py::validar_groundedness` (L5013–5333) — guardrail. Punto de cambio: L5118 (extracción), L5227 (gate a quitar), L5290-5332 (R1g a colapsar).
- `docs/AUDITORIA_ESTRUCTURA_CORPUS.md` — la auditoría FASE 0 completa (A–E). LEER esto es opcional si este handoff basta; contiene la tabla de formatos por rama y el script reproducible.
- `scripts/_audit_fase0_ids.py` — inventario solo-lectura ($0, idempotente, verificado). Correr para re-medir formatos si se añade una rama.
- `pipeline.py` (fases 5/7 chunking+index; L1769-1884 = REBUILD por ciudad, PELIGRO).
- `tests/probe_noregresion_r1d.py` — probe anti-fuga COMEX/FISCAL existente, reusar corpus.
- `scripts/_spotcheck_tesis_10.py` — batería E2E que GASTA (~$0.11). Solo con OK.
- `docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md` — bitácora de fixes (R1g documentado). AGENTS.md — reglas de la casa.

---

## 5. ESTADO DEL CORPUS (medido, FASE 0)

17 ramas vivas, todas metadata LIST (no DICT). Índices IndexFlatIP dim384, paraphrase-multilingual-MiniLM-L12-v2:
- COMEX 19264 vec/128 docs · COMEX-JURISPRUDENCIA 587 · FISCAL-SAT 21141/12 · FISCAL-SAT-JURISPRUDENCIA 3071
- CARRETERAS-FEDERAL 672 (+B2B 817, +AEROPUERTO 35) · CONSTITUCION 1160 · CONSUMIDOR 4510 · LABORAL 4604
- Vial: CUERNAVACA 390 · MONTERREY 495 · GUADALAJARA 970 (+MUNICIPAL 780) · ZAPOPAN 970 (+MUNICIPAL 162) · DERECHOS-CIUDADANOS 11
- NOMs SCFI ya en COMEX (no rebuild). `-JURISPRUDENCIA` = índice separado por rama madre; guardrail lee `clave` en runtime.

---

## 6. ORDEN DE ARCHIVOS (petición explícita del usuario — hacer en paralelo, $0)

El usuario quiere "más orden, tener perfectamente localizadas las instrucciones, skills, playbooks de lo que SÍ funciona". Propuesta $0 (pedir OK antes de mover/borrar):
- **Basura a archivar:** raíz llena de `HANDOFF_*` sueltos → mover históricos a `docs/handoffs_archivo/` (solo el N más alto vive en raíz, AGENTS.md §2).
- **Backups pesados:** `07-index/_*_bak_*` (cientos de MB sin trackear) → confirmar cuáles son seguros de borrar / mover fuera del árbol git. NUNCA `git add -A`.
- **Logs/diagnósticos viejos:** `*.log`, `scripts/_*_out.json`, `scripts/_paso1_*` → `.gitignore` o carpeta `scratch/`.
- **Índice de "lo que funciona":** crear/actualizar `docs/INVENTARIO_CORPUS_POR_FAISS.md` (ya existe) + un `docs/INDICE_MAESTRO.md` que enlace: qué skill/playbook cubre qué (retrieval por rama, pipeline, guardrail, vial harness). Objetivo: no re-descubrir desde cero al montar una rama nueva.
- **Skill a crear tras FASE 2 verde:** "indexar-nueva-area-legal" (append incremental sin rebuild + parser universal que ya cubre cualquier formato de ID) — el golazo que el usuario visualiza: áreas nuevas y jurisprudencias semanales se vuelven triviales.

---

## 7. NO-HACER (explícito)
- ❌ NO reindexar ninguna rama (pipeline fase5/7 BORRA+reconstruye).
- ❌ NO tocar el carril vial (verificar con grep que el default no lo altera).
- ❌ NO correr batería Sonnet/Haiku hasta FASE 4 con OK explícito.
- ❌ NO gatear el parser por rama — debe ser universal (ese ERA el bug).
- ❌ NO guardar en memoria (llena).
- ❌ NO `git add -A` (árbol es campo minado de data/backups sin trackear).
- ✅ SÍ parar tras la probe verde de FASE 1 y esperar OK del usuario.
- ✅ SÍ registrar el fix en PLAYBOOK_RETRIEVAL_POR_RAMA.md.
