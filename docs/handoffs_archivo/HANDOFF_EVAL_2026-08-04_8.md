# HANDOFF_EVAL_2026-08-04_8 — Cablear el guardrail de search.py al parser único router/legal_ids.py

Fecha: 4 agosto 2026
Handoff anterior: HANDOFF_EVAL_2026-08-03_7.md (FIX-B FISCAL-SAT — ✅ aplicado y validado)
Estado: **✅ LISTO PARA EJECUTAR EN SESIÓN NUEVA.** Todo el trabajo $0 previo (crear el módulo,
        auditoría FASE 0, delegación de fix_b) YA está hecho y verificado. Esta sesión hace
        SOLO el cableado del guardrail + su gate de no-regresión.
Gasto proyectado: **$0.48 (harness vial obligatorio, es código COMPARTIDO)**. Pedir OK antes.

---

## 1. OBJETIVO GENERAL (no perder el hilo)

Plataforma jurídica RAG multi-rama (Paso Cero). Meta viva: un solo motor
(`buscar_con_evaluacion` + `generar_respuesta`) sirviendo ramas COMEX/FISCAL-SAT/LABORAL/…,
con la visión de eventualmente CRUZAR 2+ FAISS en un veredicto único (SPEC §4). Para eso el
esquema de metadata debe ser consistente entre ramas — de ahí la SPEC maestra
`docs/ESPEC_MAESTRA_CHUNKING_LEGAL_MX.md`. Este handoff cierra el último TODO $0 de la SPEC §6:
que chunker y guardrail usen UN SOLO parser de IDs de artículo, eliminando la familia R1x de
parches ad-hoc que ha causado un bug por sesión.

## 2. CONTEXTO / DE DÓNDE VENIMOS

- Handoff #6 (COMEX) y #7 (FISCAL-SAT): FIX-B reparó el campo `articulo` de metadata (arrastre
  del chunker viejo). Ambas ramas al 4% mismatch, FAISS intacto, backups `.bak_fixb_*`.
- Sesión 2026-08-04 (ESTA, que produce el handoff): se ejecutaron los 2 TODOs $0 de la SPEC §6:
  1. Se creó `router/legal_ids.py` — parser ÚNICO (ver §3 de este handoff).
  2. FASE 0 auditoría (3+ docs raw vs metadata) → hallazgos H1–H4 escritos en SPEC §7.
- Quedó UN pendiente que NO se hizo por ser código compartido (gate de dinero): cablear el
  guardrail `validar_groundedness` de search.py al módulo nuevo. **Eso es lo que hace esta sesión.**

## 3. LO QUE YA EXISTE Y ESTÁ VERIFICADO (no rehacer)

`router/legal_ids.py` (namespace package, sin __init__.py — importa con sys.path.insert):
- `normalizar_id_articulo(a)` = forma canónica ('14 - B'→'14-B'). = el viejo `fix_b._norm`.
- `formas_comparables(a)` = expansión PERMIT-ONLY (une R1d+R1e+R1f). Dado un ID de metadata
  con prefijo de colección / dotted / sufijo alfabético / punto final, devuelve TODAS las
  formas comparables SIN inventar números ajenos.
- `expandir_conjunto(s)` = aplica formas_comparables a un set y une (= el viejo `_expandir`).
- Autotest embebido: `venv/bin/python router/legal_ids.py` (exit≠0 si falla, $0).

Verificaciones YA corridas (2026-08-04, $0):
- PARIDAD PERFECTA `formas_comparables` vs la `_formas_art` inline de search.py sobre los IDs
  reales del corpus COMEX+FISCAL: 0 divergencias. Anti-leak probado ('Art. 999' no matchea).
- `scripts/fix_b_repoblar_articulo.py` YA delega (`_norm` → `normalizar_id_articulo`); dry-run
  COMEX y FISCAL siguen idempotentes al 4%.
- `scripts/_audit_fase0.py` (re-ejecutable $0) reproduce H1–H4.

## 4. SIGUIENTE ACCIÓN — el cableado (exacto)

Archivo: `search.py`, función `validar_groundedness`, bloque **L4909–4958** (dentro del
`if str(ciudad).strip().upper() in ("COMEX", "FISCAL-SAT"):` que empieza en L4884).

Hoy ese bloque define INLINE tres cosas idénticas al módulo:
- `_re_pref_dotted` (L4909–4913)
- `def _formas_art(_a)` (L4915–4948)
- `def _expandir(_conjunto)` (L4950–4954)
y luego en L4956–4958 hace:
```
        arts_en_contexto  = _expandir(arts_en_contexto)
        arts_con_score_ok = _expandir(arts_con_score_ok)
        arts_en_respuesta = _expandir(arts_en_respuesta)
```

PASO 1 — Añadir el import (arriba, junto a los demás; search.py NO importa router.* hoy).
Como no hay `router/__init__.py`, usar el patrón ya probado en fix_b. Cerca de L20, tras los
imports stdlib, agregar:
```python
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from router.legal_ids import expandir_conjunto as _expandir_ids
```
(sys y os ya están importados, L12/L15. Verificar que no rompa un import circular: legal_ids
NO importa search.py, así que es seguro — confirmar con `grep -n "import search" router/legal_ids.py` → vacío.)

PASO 2 — Reemplazar el bloque inline L4909–4958. Borrar `_re_pref_dotted`, `_formas_art` y
`_expandir` (L4909–4954) y dejar solo las 3 llamadas usando la función importada:
```python
        # R1d/e/f consolidados en router/legal_ids.py (SPEC §6): lógica permit-only allí.
        arts_en_contexto  = _expandir_ids(arts_en_contexto)
        arts_con_score_ok = _expandir_ids(arts_con_score_ok)
        arts_en_respuesta = _expandir_ids(arts_en_respuesta)
```
Conservar como puntero el porqué (los comentarios R1d/R1e/R1f documentan bugs históricos), pero
sin dejar código muerto: el detalle vive ahora en el módulo. KISS.

PASO 3 — Verificar $0 ANTES de gastar:
```
cd /home/leoncio13_/code/paso-cero
venv/bin/python -c "import search"                    # importa sin error (no circular)
venv/bin/python router/legal_ids.py                   # autotest verde
```
Y un probe $0 de paridad de comportamiento del guardrail (reusar el patrón del script ad-hoc de
la sesión previa, o `tests/probe_noregresion_r1d.py` si cubre los casos): confirmar que los mismos
IDs que antes pasaban/bloqueaban siguen igual. `tests/probe_noregresion_r1d.py` blanquea la API key
→ todos los PASS vienen por método local, sin gasto Haiku.

## 5. ¿GASTA?

- Cableado + verificación $0: **NO gasta** (edición + imports + probe local).
- **Gate obligatorio ANTES del commit: `tests/harness_produccion.py --si` (~$0.48).** SÍ GASTA.
  Es OBLIGATORIO aquí porque `validar_groundedness` está en el carril COMPARTIDO (lo usan vial
  y las ramas escudo). Regla AGENTS.md #1 + #4: no refactor de código compartido sin baseline
  verde. **PEDIR OK explícito antes de correrlo.** Debe dar 12/12.
- La paridad matemática ya está probada ($0), así que el harness debería pasar sin sorpresa;
  el riesgo real es solo el import path / circular, que el PASO 3 descarta antes de gastar.

## 6. CÓMO VERIFICAR SIN GASTAR

- `venv/bin/python -c "import search"` → sin ImportError (descarta circular / path).
- `venv/bin/python router/legal_ids.py` → "AUTOTEST legal_ids: OK".
- `scripts/_audit_fase0.py` → H1 "FIX-B efectivo 0/N" intacto (no debería cambiar; el cableado
  no toca metadata ni FAISS).
- Probe de paridad guardrail $0: replay de casos R1d/e/f con API key en blanco.
- Solo tras TODO lo anterior verde → pedir OK → harness vial (§5).

## 7. ESTADO GIT

HEAD: `5180368 fix(retrieval): determinismo escudo — memoiza traduccion + reranker set-determinista`
Working tree SUCIO (cambios de esta y sesiones previas SIN commitear):
- M `07-index/COMEX/metadata.json`, `07-index/FISCAL-SAT/metadata.json` (FIX-B #6/#7)
- Nuevos sin trackear de ESTA sesión: `router/legal_ids.py`, `scripts/_audit_fase0.py`
- M `scripts/fix_b_repoblar_articulo.py` (delegación), `docs/ESPEC_MAESTRA_CHUNKING_LEGAL_MX.md` (§7)
- Varios `_bak_*` / `_parqueo` sin trackear (backups, no commitear).

SUGERENCIA DE COMMIT (tras harness verde): agrupar el módulo + delegación + auditoría en un
commit "refactor(guardrail): parser único router/legal_ids.py + FASE 0 audit (SPEC §6)". NO
mezclar los metadata.json de FIX-B en el mismo commit (son datos, otro commit o ya commiteados).

## 8. ARCHIVOS CLAVE
```
router/legal_ids.py                       NUEVO — parser único (ya creado y verificado).
search.py  L4884–4958                     EL objetivo del cableado (bloque COMEX/FISCAL inline).
scripts/fix_b_repoblar_articulo.py        ya delega (referencia del patrón de import).
scripts/_audit_fase0.py                   auditoría FASE 0 re-ejecutable $0.
docs/ESPEC_MAESTRA_CHUNKING_LEGAL_MX.md   §6 TODO (marcar [x] al cerrar) + §7 hallazgos.
tests/harness_produccion.py --si          gate de no-regresión vial ($0.48, OBLIGATORIO).
tests/probe_noregresion_r1d.py            probe $0 de la familia R1x (API key en blanco).
```
