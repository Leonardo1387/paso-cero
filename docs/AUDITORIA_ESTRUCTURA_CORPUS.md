# AUDITORIA_ESTRUCTURA_CORPUS — FASE 0 (2026-08-06)

> Entregable de la FASE 0 ordenada en HANDOFF_AUDITORIA_2026-08-06_16.
> Diagnóstico en papel, **$0** (sin API, sin FAISS build, sin editar código de producción).
> Fuente de datos: muestreo de `07-index/*/metadata.json` (script `scripts/_audit_fase0_ids.py`, solo lee) + lectura dirigida de `router/legal_ids.py`, `search.py::validar_groundedness`, `pipeline.py`.
> **NADA se implementa hasta que el usuario apruebe un plan.** Este doc termina en una recomendación y PARA.

---

## RESUMEN EJECUTIVO (para decidir rumbo en 1 minuto)

1. **La raíz que diagnosticaste es correcta y ahora está medida.** El corpus mezcla 4–5 esquemas de "unidad citable" y NO hay modelo de datos común. La familia R1..R1g son parches sobre el MISMO hueco.
2. **El hueco real está en UN solo punto de código, no en el corpus.** El corpus (lado-contexto) ya está razonablemente normalizado por `formas_comparables`. Quien está roto de origen es la **cosecha del lado-RESPUESTA**: `search.py:5118`. Ese regex solo entiende `art + entero`. No entiende punteados ("2.5.1"), ni "Regla/RGCE", ni romanos, ni claves de tesis salvo el parche R1g.
3. **Por eso reaparece el mismo bug sesión tras sesión:** cada rama nueva trae un formato que el regex del lado-respuesta no cosecha → nuevo veto en falso → nuevo parche Rx. Es un bucle garantizado por diseño.
4. **La solución NO es otro parche.** Es un único `id_legal` canónico + `tipo_id`, con UN normalizador aplicado SIMÉTRICAMENTE a ambos lados (respuesta y contexto). Eso permite retirar R1..R1g.
5. **Buena noticia de costo/riesgo:** el fix de fondo es de CÓDIGO (parser + guardrail), **NO requiere reindexar** ninguna rama. La metadata ya tiene los IDs; el problema es cómo se leen, no cómo se guardaron. (El campo `id_legal`/`tipo_id` canónico se puede derivar en caliente desde `articulo`/`clave` sin tocar FAISS.)

---

## A) INVENTARIO DE FORMATOS DE ID POR RAMA (medido, no asumido)

Forma de `metadata.json`: **TODAS las 17 ramas vivas son LIST** (lista plana de chunks). NO hay DICT `{_meta,documentos}` en los índices (eso era del `manifest.yaml` del corpus, no del índice). Nota: `-JURISPRUDENCIA` NO es una LIST de "tesis atómicas" distinta como decía el handoff — es LIST igual, pero cada chunk lleva además campos `clave, epoca, organo, sala, registro, materia, tipo`.

Campo de ID por rama y su formato dominante (muestreo ≤400 por rama):

| Rama | n chunks | Formato(s) de `articulo` | Otros campos ID | Ejemplos reales |
|---|---|---|---|---|
| COMEX | 19264 | numeral + **punteado con prefijo** | fraccion:romano | `INSTRUCTIVOCOM-1.1`, `ANEXO16DELASRG-s1`, `NOM015SCFI2007-s2`, `TMEC0-s1` |
| COMEX-JURISPRUDENCIA | 587 | **prefijo_guion + clave_tesis** | `clave` (=articulo) | `IX-TASS-3`, `PR.A.C.CN. J/24 A (12a.)`, `IX-CASR-OR2-9` |
| FISCAL-SAT | 21141 | numeral | fraccion:romano, sufijo `13-A`, `20-A` | `1`, `13-A`, `20-A` |
| FISCAL-SAT-JURISPRUDENCIA | 3071 | **clave_tesis** | `clave` | `PR.P.T.CS. J/18 L (12a.)` |
| CARRETERAS-FEDERAL-B2B | 817 | **punteado NOM + prefijo_guion** | fraccion:romano | `NOM068-5.3`, `SICT-3`, `NOM068-preambulo` |
| CARRETERAS-FEDERAL | 672 | numeral | fraccion:romano | `1`, `I` |
| CARRETERAS-FEDERAL-AEROPUERTO | 35 | numeral | fraccion:romano | `2`, `I` |
| CONSTITUCION | 1160 | numeral + **ordinal `2o/3o/6o`** | fraccion:romano | `123`, `2o`, `6o` |
| CONSUMIDOR | 4510 | numeral + ordinal `1o..9o` | fraccion:romano | `10`, `1o` |
| LABORAL | 4604 | numeral + ordinal + **`XIV Bis`** | fraccion:romano/bis | `10`, `5o`, `XIV Bis` |
| CUERNAVACA / MONTERREY / GUADALAJARA(+MUNICIPAL) / ZAPOPAN(+MUNICIPAL) / DERECHOS-CIUDADANOS | 162–970 | numeral | fraccion:romano | `1`, `I` |

**Cinco esquemas de identificación confirmados (no cuatro):**
- (1) **numeral entero**: `59`, `167`, `10`
- (2) **ordinal**: `1o`, `2o`, `6o` (constitución/leyes federales) — hoy caen en "otro", el regex de respuesta extrae `\d+` y da "1","2","6" pero el metadata guarda "1o" → **desajuste no cubierto por ningún Rx**
- (3) **sufijo alfabético / bis**: `13-A`, `29-A`, `137 bis`, `XIV Bis`
- (4) **punteado con prefijo de colección**: `RGCE-7.1.2`, `INSTRUCTIVOCOM-1.1`, `NOM068-5.3`, `IMMEX-s19`, `TMEC4-4.5`, `ANEXO16DELASRG-s1`, `CARTAPORTE-s1`
- (5) **clave de tesis**: `PR.A.C.CN. J/24 A (12a.)`, `1a./J. 174/2025 (11a.)` + variante `IX-TASS-3` (criterios TFJA)
- (transversal) **romano en `fraccion`**: `I`, `IV`, `XIV Bis`

**Hallazgo A-clave:** el problema NO es homogéneo por rama sino por DOCUMENTO. Dentro de COMEX conviven numerales (Ley Aduanera) y punteados (RGCE, instructivos, NOMs, T-MEC). Por eso "arreglar por rama" (gating COMEX/FISCAL) es insuficiente estructuralmente: cualquier rama puede recibir mañana un doc punteado.

---

## B) MAPA DEL PIPELINE — DÓNDE SE DEFORMA / NO SE LEE EL ID

Flujo: `raw PDF → chunker (scripts/_chunk_*) → metadata.json (LIST) → FAISS → [runtime] search.py → guardrail`.

**Dónde se MINTA el prefijo punteado** (esto es CORRECTO, no es el bug):
- `scripts/_chunk_comex_core.py:148` → `"{prefijo}-{...}"` (RGCE-, INSTRUCTIVOCOM-, ANEXO…-)
- `scripts/_chunk_numeral_core.py:9,111` y `scripts/_preprocess_noms.py:13,91,120` → `NOM012-`, `NOM068-`
- `scripts/reingestar_tabulador_federal.py:12`, `escribir_veredictos_45.py:39` → `TABULADOR-`
- `router/aeropuerto.py`, `router/servicios_auxiliares.py` → reescriben en RUNTIME a `AERO-`/`SA-` (para el agrupador del generador)

El prefijo se pone A PROPÓSITO (evita colisión de `Art.62` entre colecciones en el agrupador). No es corrupción; es diseño. **El error es no tener un normalizador simétrico que lo revierta al comparar.**

**El punto exacto donde se rompe — `search.py:5118-5120`:**
```python
arts_en_respuesta = set(re.findall(
    r"(?:art(?:iculo)?\.?\s*)(\d+)", respuesta_n, re.I))
```
Este regex del **lado-RESPUESTA** tiene DOS defectos estructurales:
1. **Exige la palabra "art".** Si Sonnet escribe "conforme a la **Regla 2.5.1**" o "**NOM-068** numeral 5.3" o "la **fracción IV**", cosecha CERO. → el síntoma que destapó tu enojo (C5, "Regla 2.5.1").
2. **Solo captura `\d+` (entero).** "artículo 2.5.1" → cosecha `"2"`. "artículo 13-A" → cosecha `"13"`. "artículo 6o" → cosecha `"6"`. Pierde el sufijo/jerarquía.

El **lado-CONTEXTO** (5121-5152) SÍ se normaliza vía `formas_comparables` (R1d/e/f) — pero SOLO para COMEX/FISCAL (gate en 5227) y SOLO se aplica también a `arts_en_respuesta` DESPUÉS (5258). El problema: `formas_comparables` recibe lo que ya cosechó el regex roto. Si el regex devolvió `"2"` en vez de `"2.5.1"`, ninguna expansión lo recupera; y si devolvió `∅` (porque no había "art"), no hay nada que expandir. **R1d/e/f/g parchan el lado-contexto y el gating, pero el agujero primario es la EXTRACCIÓN del lado-respuesta, que nadie ha reescrito.**

R1g (claves de tesis) es la prueba: tuvo que añadir un CANAL SEPARADO (`claves_citadas_en_pool`, 5290-5302) porque el regex `art (\d+)` es incapaz de ver una clave. Cada esquema nuevo = un canal nuevo. Eso es el bucle.

---

## C) CÓMO FUNCIONA EL FAISS AQUÍ

- **Un índice por rama**: `07-index/<RAMA>/faiss_index.bin` + `metadata.json` (LIST paralela, índice i del vector ↔ registro i) + `index_info.json`.
- **Tipo**: `IndexFlatIP`, dim 384, `paraphrase-multilingual-MiniLM-L12-v2`, L2-normalizado (coseno). COMEX=19264 vec/128 docs, FISCAL-SAT=21141/12, COMEX-JURIS=587/587.
- **`-JURISPRUDENCIA`** es índice separado por rama madre (COMEX, FISCAL-SAT), misma estructura LIST, con campos extra de tesis. El guardrail lee `clave` de estos chunks en runtime (5293).
- **APPEND vs REBUILD (confirmado en `pipeline.py:1769-1884`):** la fase de indexado hace **REBUILD por ciudad/rama**: carga metadata existente, **elimina todos los registros de esa ciudad** (1776-1781), re-lee los chunks nuevos, y reconstruye `IndexFlatIP` desde cero con `index.add(vectores)` (1883-1884). → **Correr el pipeline sobre una rama BORRA y reconstruye esa rama entera.** Riesgo real de perder docs si la entrada de chunks no está completa (memoria: COMEX tiene 128 docs; un rebuild parcial los perdería). Añadir docs a una rama viva debe ser APPEND incremental manual (faiss `.add` + append a metadata + backup), NUNCA el pipeline fase5/7.
- **Backups**: existen `_COMEX_bak_preNOMs`, `_FISCAL-SAT_bak_74/75` (los excluí del muestreo). Suman cientos de MB sin trackear (ver §basura).

**Implicación para el fix:** como `id_legal`/`tipo_id` se derivan de `articulo`+`clave` que YA están en metadata, el fix de fondo NO necesita rebuild. Se puede (a) derivar en caliente en el guardrail, o (b) hacer un pase de post-proceso $0 que añada los campos a metadata.json sin tocar FAISS (append de claves, no reindex de vectores).

---

## D) PROPUESTA DE MODELO DE DATOS ÚNICO `id_legal` (en papel, SIN implementar)

**Objetivo:** un solo esquema canónico que absorba R1..R1g y cierre el bucle. Hogar: `router/legal_ids.py`.

Estructura canónica por unidad citable:
```
id_legal = {
  "tipo_id":  "numeral" | "ordinal" | "sufijo" | "punteado" | "clave_tesis" | "romano",
  "coleccion": "RGCE" | "INSTRUCTIVOCOM" | "NOM068" | "TMEC4" | None,   # prefijo, sin guion
  "nucleo":    "7.1.2" | "13-A" | "137 bis" | "6" | "PR.A.C.CN. J/24 A (12a.)",
  "canonico":  "RGCE-7.1.2",        # forma de almacenamiento (= articulo actual)
  "comparables": {"7.1.2","7","RGCE-7.1.2", ...}  # permit-only, hoy formas_comparables()
}
```

**La pieza que falta (el verdadero fix), un solo extractor bidireccional:**
`extraer_ids_de_texto(texto) -> set[id_legal]` que reemplace el regex `art (\d+)` de `search.py:5118`. Debe reconocer, en PROSA de la respuesta Y en el texto del chunk, con UN solo parser:
- `art[íi]culo N`, `art. N`, `N`
- `Regla 2.5.1`, `regla 7.1.2`, punteados con y sin prefijo
- `NOM-068 ... 5.3`, `NOM068-5.3`
- `13-A`, `29-A`, `137 bis`, `6o`, `1o`
- `fracción IV` (romano)
- claves de tesis (integra `claves_citadas_en_pool` como caso de `tipo_id=clave_tesis`)

Con eso, el guardrail compara `extraer_ids(respuesta)` ∩ `extraer_ids(contexto)` sobre `comparables`, **simétrico, sin gating por rama**, y R1..R1g se retiran (quedan como comentario histórico). La monotonía permit-only se conserva (solo agrega formas de la misma familia; un número inventado no matchea).

**Diff conceptual (NO aplicar aún):**
- `router/legal_ids.py`: añadir `tipo_id_de(id)` y `extraer_ids_de_texto(texto)`. Mantener `formas_comparables` como el generador de `comparables`.
- `search.py:5118`: sustituir el `re.findall(art \d+)` por `extraer_ids_de_texto(respuesta_n)`. Borrar el gating COMEX/FISCAL de 5227 (el parser ya es universal). Colapsar R1g al caso `clave_tesis` del mismo parser.
- **Sin tocar** chunker, índice, ni carril vial (el parser es superset compatible: sigue devolviendo `"62"` para `art 62`).

**Verificación propuesta (cuando se apruebe, $0):** una probe que corra `extraer_ids_de_texto` contra (a) los ejemplos reales de la tabla A y (b) el corpus de `probe_noregresion_r1d.py`, exigiendo 0 fugas (número inventado no matchea) y captura de los 5 tipos. Solo si esa probe pasa en verde $0 se considera correr batería con Sonnet.

---

## E) SEPARACIÓN DE EJES DEL 5/10 (guardrail vs retrieval vs Sonnet)

No re-corrí la batería (gasta, prohibido). Con lo medido en A/B se pueden clasificar los ejes SIN gastar, y la evidencia apunta claro:

- **Eje guardrail (veto en falso):** confirmado ESTRUCTURAL para cualquier respuesta cuya cita no sea `art + entero`. Todo lo punteado / ordinal / clave / "Regla N" que Sonnet cite CORRECTAMENTE puede ser vetado hoy. Este eje es real y es el barato de arreglar (fix D, sin reindex). El síntoma C5 "Regla 2.5.1" es 100% de este eje.
- **Eje retrieval (no trajo la ley):** NO medible desde metadata sola; requiere ver, por query fallida, si el chunk de respaldo estaba en el pool top-K. Es el eje potencialmente más caro y el que el handoff sospecha dominante. **Recomendación:** antes de gastar en Sonnet, correr un diagnóstico $0 de retrieval (por cada una de las 10 queries, ¿el `articulo`/`clave` esperado aparece en el pool recuperado? — solo FAISS+BM25, sin generación). Eso separa "no se recuperó" de "se vetó".
- **Eje Sonnet (declinó honesto):** solo se puede afirmar tras descartar los dos anteriores. Declinar cuando la fuente SÍ estaba recuperada pero fue vetada = falso-eje guardrail, no honestidad.

**Método propuesto para atribuir los 5 fallos (todo $0, sin generación):** por query, registrar 3 flags — (1) ¿id esperado en pool recuperado? (retrieval), (2) ¿`extraer_ids_de_texto` actual lo cosecharía del lado-respuesta? (guardrail), (3) resto = candidato Sonnet. Tabla de 10 filas. Esto dice DÓNDE está el trabajo antes de gastar un solo token de Sonnet.

---

## RECOMENDACIÓN Y PARADA

1. **El fix de fondo es el parser universal `extraer_ids_de_texto` (§D)** que reemplaza el regex `art (\d+)` del lado-respuesta y jubila R1..R1g. Es CÓDIGO, permit-only, **sin reindexar**, sin tocar vial.
2. **Orden de trabajo sugerido (cuando apruebes):** (a) escribir el parser + probe $0 de tipos y anti-fuga; (b) diagnóstico $0 de retrieval sobre las 10 queries (§E) para separar ejes; (c) SOLO entonces, si hace falta, 1 batería Sonnet acotada.
3. **Limpieza de "porquería" (paralelo, $0):** raíz llena de `HANDOFF_*` sueltos, backups `_*_bak_*` de cientos de MB sin trackear, logs `.log` y `_out.json` de diagnósticos viejos. Proponer mover a `docs/handoffs_archivo/` y `.gitignore` de backups. (No lo hago sin tu OK.)

**PARO AQUÍ.** No implementé nada. No reindexé. No corrí baterías. Espera tu decisión sobre el plan.

_Artefacto de auditoría: `scripts/_audit_fase0_ids.py` (solo-lectura, reproducible $0)._
