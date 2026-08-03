# HANDOFF_EVAL_2026-08-02_2 — Diagnóstico Definitivo + Plan de Fixes

Fecha: 2 agosto 2026
Sesión: diagnóstico profundo del eval. Sin cambios a search.py ni índices.
Handoff anterior: HANDOFF_EVAL_2026-08-02_1.md
Siguiente handoff: HANDOFF_EVAL_2026-08-02_3.md (tras aplicar fixes)

---

## CONTEXTO CRÍTICO — Por qué abrimos esta sesión

El eval del 2 agosto arrojó 37.5% real (6.0/16), con 4/4 fallos COMEX y 2/2 fallos FISCAL-SAT
mostrando texto "Reglamento de Tránsito" en las respuestas de declive.

El desarrollador está justificadamente preocupado: llevamos 3 meses de trabajo en el RAG,
el sistema funciona bien para abogado vial (B2B cruza NOMs, CAPUFE, SICT), y es inaceptable
que COMEX y FISCAL-SAT fallen por contaminación vial cuando ya se hicieron fixes específicos
para eso.

Esta sesión hizo el diagnóstico profundo leyendo el código actual (no asumiendo).

---

## 1. DIAGNÓSTICO DEFINITIVO — Lo que realmente pasó

### 1.1 El fix YA EXISTE en el código actual

Contrario a lo que describe el HANDOFF_1, **el fix de COMEX → carril neutro YA ESTÁ APLICADO**:

```
search.py línea 1385:
CORPUS_ESCUDO_LEGAL = {"CONSUMIDOR", "LABORAL", "FISCAL-SAT", "COMEX"}
```

Este fix fue commiteado el **31 julio 11:15** (commit 46a3524, "FIX A R1d + FIX B fallback
COMEX usa rama aduanera"). El eval se corrió el **2 agosto** con ese commit ya en HEAD.

Verificar:
```bash
grep -n 'CORPUS_ESCUDO_LEGAL' search.py
# Resultado: línea 1385, COMEX incluido.

git log --oneline -5 -- search.py
# e814157 R1f: 6 prefijos COMEX huerfanos en normalizador
# d1f9581 R1e: T-MEC prefix en normalizador
# 46a3524 FIX A (R1d)... + FIX B: fallback COMEX usa rama aduanera  <-- este
# 3089366 R1c: normaliza formato artículo en validar_groundedness
# 7bfc293 COMEX LOTE 1: reindex (74->122 docs)
```

Entonces la pregunta correcta es: **¿por qué el eval mostró "Reglamento de Tránsito"
si COMEX ya estaba en el carril neutro?**

### 1.2 Bug real: el script de eval no pasa meta_loop a generar_respuesta

El script `scripts/_eval_fiscal_comex_2aug.py` llama generar_respuesta así (líneas 304-308):

```python
texto_resp, uso = generar_respuesta(
    q["texto"],
    chunks,
    api_key=api_key,
    # meta_loop AUSENTE — no se pasa
)
```

Dentro de `generar_respuesta` (search.py línea 4028):
```python
_ciudad = (meta_loop or {}).get("ciudad", "") if meta_loop else ""
_es_escudo = str(_ciudad).strip().upper() in CORPUS_ESCUDO_LEGAL
_system_activo = SYSTEM_PROMPT_ESCUDO if _es_escudo else SYSTEM_PROMPT
```

Sin `meta_loop`, `_ciudad = ""` y `_es_escudo = False`. Entonces el guardrail evalúa el
contexto con el prompt vial y cuando veto (groundedness bajo), genera el decline canned
del carril vial: "...verificarlo directamente en [...] del Reglamento de Tránsito".

**Esto NO ocurre en producción.** `app_legal.py` línea 278-281:
```python
respuesta, uso = search_mod.generar_respuesta(
    query=query, chunks=chunks, api_key=api_key,
    modelo_llm=MODELO_SONNET, meta_loop=meta,  # <-- se pasa correctamente
)
```

El pipeline de recuperación (buscar_con_evaluacion) SÍ calcula `_es_escudo` desde
`filtro_ciudad` directamente (línea 3301), no desde meta_loop. Entonces el retrieval
neutro funciona bien tanto en eval como en producción.

### 1.3 Impacto real del bug del eval por query

El bug meta_loop afecta SOLO al guardrail del generador (generar_respuesta).
El retrieval (buscar_con_evaluacion) funciona correctamente en ambos casos.

Por tanto, hay que separar los fallos por causa real:

**GRUPO A — Bug del eval script (meta_loop) causó decline "Reglamento de Tránsito":**
- F6 FISCAL-SAT: retrieval correcto (Ley_ISR, RMF, Reglamento_LISR), pero chunks
  del artículo exacto (Art.190 LISR, dictamen CPI) no subieron al top-12 → guardrail
  haiku evalúa insuficiente → decline con tono vial por bug meta_loop.
- F8 FISCAL-SAT: solo recuperó Ley_ISR, faltó Reglamento_LISR → guardrail evalúa
  insuficiente → decline vial por bug meta_loop.
- C3 COMEX: TMEC_05 SÍ recuperado (artículos correctos en el decline: TMEC5-5.10,
  5.19, 5.9). El guardrail vetó, y el decline salió vial por bug meta_loop.
- C5 COMEX: Ley_Aduanera + RGCE_2026 SÍ recuperados (artículos correctos: 135,
  RGCE-1.6.21, RGCE-1.6.29). El guardrail vetó, decline vial por bug meta_loop.

**GRUPO B — Fallo de retrieval real (independiente del bug meta_loop):**
- C2 COMEX: solo recuperó Anexo22 (irrelevante). Los tokens "clave A1", "pedimento",
  "cuota compensatoria", "T-MEC" no matchearon en BM25/FAISS. Aun con el carril neutro
  y el meta_loop correcto, habría fallado porque los chunks correctos no llegaron.
- C4 COMEX: igual, solo Anexo22. "V1", "IMMEX", "transferencias virtuales" no matchearon.

**GRUPO C — Retrieval pobre pero Sonnet corrió (falsos positivos del calificador automático):**
- F1: Ley_ISR recuperada pero Art.140 (dividendos fictos) no en top-12. Sonnet declina
  honestamente. Calificador automático lo marcó BIEN por len>600.
- F7: CFF recuperado pero Art.155 (prelación embargo) no en top-12. Mismo patrón.
- C6: Carta_Porte_31 recuperado, pero nodo ComercioExterior multimodal + DODA ausentes.
- C7: RGCE_2026 recuperado pero solo chunks RFE, no los de Depósito Fiscal.
- F3, C1, C8: correctamente clasificados como RETRIEVAL_POBRE en el eval.

### 1.4 Índice real corregido

Reclasificando con el conocimiento del bug meta_loop:

```
ID    Causa real del fallo               Pts reales  Pts si fix meta_loop
F1    Retrieval pobre (Art.140 ausente)  0.5         0.5  (retrieval no mejora)
F2    BIEN real                          1.0         1.0
F3    Retrieval pobre (Ley_IVA ausente)  0.5         0.5
F4    BIEN real                          1.0         1.0
F5    BIEN real                          1.0         1.0
F6    Retrieval pobre + meta_loop bug    0.0         0.0→0.5? (chunks insuf. de todas formas)
F7    Retrieval pobre (Art.155 ausente)  0.5         0.5
F8    Retrieval pobre + meta_loop bug    0.0         0.0→0.5? (Regl.LISR faltó)

C1    Retrieval pobre (RGI-2a sin texto)  0.5        0.5
C2    Retrieval gap real (BM25 no matchea) 0.0       0.0  (bug meta_loop no es la causa)
C3    meta_loop bug (doc correcto llegó)  0.0        1.0  (si se pasa meta_loop)
C4    Retrieval gap real                  0.0        0.0
C5    meta_loop bug (doc correcto llegó)  0.0        1.0  (si se pasa meta_loop)
C6    Retrieval pobre (DODA ausente)      0.5        0.5
C7    Retrieval pobre (DF ausente)        0.5        0.5
C8    Retrieval pobre (NOM no indexada)   0.5        0.5

ACTUAL: 6.0/16 = 37.5%
CON FIX META_LOOP: potencialmente 8.0/16 = 50% (C3+C5 si guardrail no veta de todas formas)
CON TODOS LOS FIXES: ver sección 3
```

---

## 2. ESTADO ACTUAL DEL CÓDIGO (confirmado leyendo search.py HEAD)

### Lo que ya funciona correctamente

1. CORPUS_ESCUDO_LEGAL incluye COMEX (línea 1385).
2. buscar_con_evaluacion calcula _es_escudo desde filtro_ciudad (línea 3301) y lo pasa
   a buscar() (línea 3381). El retrieval neutro funciona para COMEX y FISCAL-SAT.
3. buscar() en carril escudo: usa _traducir_query_a_juridico_escudo (prompt neutro),
   sin step-back/HyDE viales, sin semillas CDMX (líneas 2639-2647, 3307-3314, 3348).
4. El reranker usa RR_SYSTEM_PROMPT_ESCUDO para carril escudo (línea 3561).
5. El fallback de COMEX en generar_respuesta cita marco aduanero "Ley Aduanera / RGCE 2026
   / T-MEC / IMMEX" (línea 4250-4267). Esto está correcto.
6. R1d/R1e/R1f: normalizador de ID de artículo en validar_groundedness (commits recientes).
7. app_legal.py pasa meta_loop=meta correctamente a generar_respuesta.

### Lo que está roto

**BUG-1 (CRÍTICO — script de eval):**
`scripts/_eval_fiscal_comex_2aug.py` líneas 304-308 no pasa `meta_loop=meta` a
`generar_respuesta`. Resultado: _ciudad="" en generador → guardrail vial → decline canned
con texto "Reglamento de Tránsito". Esto invalida parcialmente los resultados del eval.

**BUG-2 (RETRIEVAL — C2, C4):**
Queries con tokens técnicos muy específicos ("clave A1", "V1 IMMEX") no recuperan docs
correctos. Posibles causas:
  a) BM25 no tiene esos tokens en sus docs (los docs están en FAISS pero los chunks
     específicos no tienen esas cadenas textuales en el campo `texto`).
  b) El vocabulario técnico aduanal es poco frecuente → score BM25 bajo → FAISS domina
     y retorna chunks semánticamente cercanos pero no exactos.
  c) Los chunks del RGCE donde están esos identificadores son muy cortos o tienen
     el código sin contexto suficiente para el embedding.

**BUG-3 (RETRIEVAL — CAUSA #2, varios):**
Para F1, F7, C6, C7: el doc correcto llega pero el artículo exacto no sube al top-12
después de RRF + reranker. El doc de mayor volumen (RMF_2026 con 9608 chunks, RGCE con
1632) domina el pool y desplaza los chunks específicos de interés.

**BUG-4 (CALIFICADOR del eval script):**
El script marca BIEN si len(respuesta)>600 y costo>0, sin leer el contenido semántico.
Produce 4 falsos positivos (F1, F7, C6, C7 marcados BIEN cuando son RETRIEVAL_POBRE).
Afecta solo al score reportado, no al sistema real.

---

## 3. FIXES PRIORIZADOS

### FIX-1 [CRÍTICO — $0, script eval] Pasar meta_loop al script de evaluación

Archivo: `scripts/_eval_fiscal_comex_2aug.py` líneas 304-308.

```python
# ANTES (buggy):
texto_resp, uso = generar_respuesta(
    q["texto"],
    chunks,
    api_key=api_key,
)

# DESPUÉS (correcto):
texto_resp, uso = generar_respuesta(
    q["texto"],
    chunks,
    api_key=api_key,
    meta_loop=meta,   # <-- pasar la ciudad para que el guardrail sea correcto
)
```

Impacto: C3 y C5 deben contestar correctamente (los docs llegaron, el guardrail los
vetó por bug meta_loop). F6 y F8 pueden mejorar si los chunks son suficientes para Haiku.

No gasta. Requiere re-run del eval para confirmar (~$0.28, pedir OK antes).

### FIX-2 [MEDIO — $0, retrieval C2/C4] Diagnóstico BM25 para tokens técnicos

Antes de codear, diagnosticar con el script $0:
```bash
cd /home/leoncio13_/code/paso-cero
./venv/bin/python scripts/_diag_retrieval_estres.py
```
Si el script no tiene C2/C4, añadirlas al array de queries del script para ver top-15
de FAISS y BM25 por separado.

Si BM25 no retorna RGCE_2026 para "clave A1" o "V1 IMMEX":
  a) Verificar que esos términos existen en los chunks de RGCE_2026 en metadata.json.
  b) Si existen pero BM25 no los sube: aumentar peso BM25 en el RRF (actualmente BM25×2).
  c) Si no existen en los chunks: el chunker los cortó. Revisar estrategia de chunking.

### FIX-3 [MEDIO — $0] Top-K para queries multi-artículo

Para F1, F7 (FISCAL-SAT): el artículo exacto (Art.140, Art.155) está en el corpus
(Ley_ISR tiene 2142 chunks, CFF tiene 2455) pero no sube al top-12.

Opciones a evaluar ($0, sin tocar índice):
  a) Aumentar top_k de 12 a 15 para FISCAL-SAT en el eval (buscar_con_evaluacion top_k=15).
  b) Añadir query expansion con el número de artículo explícito en el step-back.
  c) En `_ensamblar_contexto_articulo`: verificar si se está filtrando el artículo objetivo.

Diagnóstico $0:
```bash
# Ver si Art.140 y Art.155 están en el índice FISCAL
python3 -c "
import json
d = json.load(open('07-index/FISCAL-SAT/metadata.json'))
it = d if isinstance(d,list) else (d.get('chunks') or [])
arts = [r.get('articulo','') for r in it if isinstance(r,dict)]
print('Art.140 chunks:', arts.count('140'))
print('Art.155 chunks:', arts.count('155'))
"
```

### FIX-4 [BAJO — corpus gap] REGLASGENERALES-FEB24-LIGIE para C1

Los 6 chunks de REGLASGENERALES-FEB24-LIGIE no tienen el texto de la Regla General 2a.
Verificar:
```bash
python3 -c "
import json
d = json.load(open('07-index/COMEX/metadata.json'))
it = d if isinstance(d,list) else (d.get('chunks') or [])
rg = [r for r in it if isinstance(r,dict) and 'REGLASGENERALES' in r.get('documento','')]
for r in rg: print(r.get('articulo',''), r.get('texto','')[:80])
"
```
Si los chunks no tienen el texto de RGI-2a, es corpus gap real — el PDF original no tiene
el desarrollo completo. Acción: buscar el DOF donde se publicaron y agregar ese PDF al corpus.

---

## 4. SECUENCIA DE TRABAJO (sin gastar hasta que esté indicado)

### PASO 0 ($0) — Aplicar FIX-1 al script de eval

```python
# En scripts/_eval_fiscal_comex_2aug.py, líneas 304-308, cambiar a:
texto_resp, uso = generar_respuesta(
    q["texto"],
    chunks,
    api_key=api_key,
    meta_loop=meta,
)
```

Verificar con py_compile que no hay error de sintaxis:
```bash
./venv/bin/python -m py_compile scripts/_eval_fiscal_comex_2aug.py && echo OK
```

### PASO 1 ($0) — Diagnóstico de retrieval para C2/C4

```bash
# Verificar qué chunks tiene RGCE_2026 con esos tokens
python3 -c "
import json
d = json.load(open('07-index/COMEX/metadata.json'))
it = d if isinstance(d,list) else (d.get('chunks') or [])
for r in it:
    if isinstance(r,dict) and 'RGCE_2026' in r.get('documento',''):
        t = r.get('texto','').lower()
        if 'v1' in t or 'clave a1' in t or 'immex' in t or 'transferencia virtual' in t:
            print(r.get('articulo',''), '|', r.get('texto','')[:100])
" | head -20
```

### PASO 2 ($0) — Diagnóstico de retrieval para F1/F7 (FISCAL-SAT)

```bash
python3 -c "
import json
d = json.load(open('07-index/FISCAL-SAT/metadata.json'))
it = d if isinstance(d,list) else (d.get('chunks') or [])
arts = {}
for r in it:
    if isinstance(r,dict):
        a = r.get('articulo','')
        arts[a] = arts.get(a,0)+1
for a in ['140','155','190']:
    print(f'Art.{a} en FISCAL-SAT: {arts.get(a,0)} chunks')
"
```

### PASO 3 (GASTA ~$0.28 — pedir OK explícito) — Re-run del eval con meta_loop fijo

Solo pedir OK y correr después de tener FIX-1 aplicado y diagnósticos leídos.
```bash
./venv/bin/python scripts/_eval_fiscal_comex_2aug.py 2>&1 | tee /tmp/eval_2aug_run2.log
```

### PASO 4 (GASTA ~$0.48 — pedir OK explícito) — Harness no-regresión vial

Solo si se tocó search.py. En esta sesión NO se tocó, pero si el próximo fix
toca search.py: obligatorio antes del commit.
```bash
./venv/bin/python tests/harness_produccion.py --si
```

---

## 5. LO QUE NO SE DEBE HACER

1. NO refactorizar el pipeline completo. El sistema funciona bien en producción (app_legal.py).
   El problema del eval era el script de eval, no el pipeline.

2. NO tocar el carril vial (app.py, SYSTEM_PROMPT, _traducir_query_a_juridico). Está
   intocable y funcionando. El B2B de abogado vial está correcto.

3. NO reindexar nada hasta tener evidencia clara de que un corpus gap es la causa.
   Primero diagnosticar con $0, después reindexar si aplica.

4. NO asumir que un bug "conocido del handoff anterior" sigue activo sin verificar el
   código actual. En este caso el fix ya estaba; el handoff_1 lo describía como pendiente
   pero ya estaba commiteado.

5. NO correr evaluaciones costosas sin pasar meta_loop correctamente.

---

## 6. ESTADO GIT

```
HEAD: e814157 — R1f (#97): 6 prefijos COMEX huerfanos en normalizador ID de validar_groundedness
Archivos nuevos sin commitear:
  - scripts/_eval_fiscal_comex_2aug.py (nuevo, debe corregirse FIX-1 antes del próximo run)
  - HANDOFF_EVAL_2026-08-02_1.md
  - HANDOFF_EVAL_2026-08-02_2.md (este)
No se modificó search.py en esta sesión.
```

---

## 7. ¿GASTA?

| Acción                                   | ¿Gasta? |
|------------------------------------------|---------|
| Leer search.py, verificar código         | NO ($0) |
| Aplicar FIX-1 al eval script             | NO ($0) |
| Diagnóstico retrieval C2/C4 y F1/F7      | NO ($0) |
| Re-run eval 16 queries (con fix meta_loop)| SÍ ~$0.28 — pedir OK |
| Mini-spotcheck solo C3+C5                | SÍ ~$0.05 — pedir OK |
| Harness vial (si se toca search.py)      | SÍ ~$0.48 — pedir OK |

---

## 8. RESUMEN EJECUTIVO

**El sistema NO tiene el bug del traductor vial activo en COMEX.** El fix ya fue aplicado
el 31 julio (commit 46a3524). El código actual es correcto para producción.

**Lo que falló en el eval fue el script de evaluación**, no el sistema:
el script no pasa `meta_loop=meta` a `generar_respuesta`, haciendo que el guardrail
no sepa en qué rama está y use el tono/fallback vial.

**Los fallos reales de retrieval** (C2, C4, F1, F7) son de CAUSA #2 (artículo correcto
no sube al top-12) y no de contaminación vial. Requieren diagnóstico de BM25/FAISS
antes de decidir fix.

**C3 y C5** (COMEX) deberían contestar bien una vez que el eval script se corrija,
porque los documentos correctos SÍ llegaron al pool de retrieval.

**F6 y F8** (FISCAL-SAT) tienen retrieval pobre adicional (Art.190 LISR ausente,
Reglamento_LISR no recuperado). Con el meta_loop correcto el decline será en tono
fiscal (no vial), pero puede seguir siendo decline si los chunks no son suficientes.

**Prioridad**: FIX-1 ($0) → diagnóstico retrieval ($0) → re-run eval (pedir OK ~$0.28).
