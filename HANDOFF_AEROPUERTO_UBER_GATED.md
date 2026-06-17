# HANDOFF — Blindaje Uber/Aeropuerto como colección AUMENTADORA gateada ($0 hasta el final)

Fecha de diseño: 16-jun-2026. Estado: **ESTRATEGIA LISTA, SIN EJECUTAR.** Próxima sesión: ejecutar pasos 1→7.
**Si ya leíste esto, NO re-derives la arquitectura. Las decisiones ya están tomadas y justificadas contra el código real. Ve directo a "PLAN DE EJECUCIÓN".**

> Regla de presupuesto vigente: aplicar código y correr el pipeline local = **$0** (Ollama + embeddings cacheados). Lo único pagado son las generaciones Sonnet de la verificación final (paso 7), y **se piden antes de pagar**. Dev en Opus quema crédito: ejecuta esto en Sonnet si se puede.

---

## 1. OBJETIVO DE NEGOCIO
Demo Uber: blindar a conductores que **recogen/dejan pasajeros en aeropuertos** en zona federal. Deben poder mostrar al instante (1) la ley federal de carreteras que ya tenemos, (2) el **escudo legal Uber** (naturaleza ERT, límites a Guardia Nacional/corralones, amparo SCJN) y (3) el **tabulador de tarifas de corralón/grúa/depósito** (lo que les cobran si los remiten). Todo esto **solo cuando la consulta menciona "aeropuerto"**, sin ensuciar el RAG de carreteras federales ya probado.

## 2. LOS DOS DOCUMENTOS FUENTE (ya en el repo raíz)
- `defensa legal para uber.pdf` — 10 págs. Jurisprudencia SCJN: ERT, amparos (454/2020, AI 63/2017, 13/2017, 134/2019), arts. 94 Const. / 223 Ley de Amparo. **NO es un reglamento numerado** → el router de artículos no lo puede catalogar bien (por eso recuperación por FAISS/BM25, no por router; ver §4).
- `tabulador_servicios_auxiliares_art62.txt` — 64 líneas. Tablas en UMA de arrastre/salvamento/depósito de "Artículo 62" de **otra ley** (Reglamento de Autotransporte Federal y Servicios Auxiliares; cita "art. 20 de la Ley" y "art. 50 del presente reglamento"). Es el tabulador de corralón.

## 3. POR QUÉ NO SE FUSIONAN EN `CARRETERAS-FEDERAL` (decisión dura, verificada en código)
Tres razones bloquean meterlos en la colección federal existente:
1. **Colisión de número de artículo.** El reglamento federal ya tiene Art.1→Art.233, **incluido un Art.62 propio**. El tabulador también es "Art.62". `search._inyectar_semillas_directas` y `router._construir_estado.by_art` indexan **por número de artículo sólo** → un Art.62 federal y el tabulador Art.62 se mezclarían en `by_art["62"]` y en el agrupador `_seleccionar_chunks_para_generador` (search.py:3053, agrupa por `articulo`). Contaminación garantizada.
2. **Solape semántico.** El corpus federal YA tiene 40 chunks con "servicios auxiliares", 26 con "permisionario", 8 con "arrastre" (verificado con Counter). Si el tabulador viviera en el mismo FAISS, saldría en consultas NORMALES (no-aeropuerto) sobre arrastre/servicios auxiliares → ensucia lo probado.
3. **"aeropuerto" casi no existe en el texto federal sustantivo** (0 menciones reales; 1 falso hit en el glosario Art.2). El keyword-gate es limpio: casi nulo riesgo de sobre-disparo.

**Conclusión: colección SEPARADA y OCULTA `CARRETERAS-FEDERAL-AEROPUERTO`**, que se **aumenta** sobre la respuesta federal sólo cuando el gate "aeropuerto" dispara. CARRETERAS-FEDERAL y CDMX quedan **byte-idénticos** (se prueba con md5).

## 4. ARQUITECTURA DE LA SOLUCIÓN (aislamiento máximo)
```
consulta del usuario (ciudad=CARRETERAS-FEDERAL)
        │
        ▼
app.py :: _recuperar()   ← ÚNICO punto de edición en el flujo (1 branch nuevo arriba)
        │
   ¿gate("aeropuerto")?  ── NO ──▶  comportamiento ACTUAL intacto (router federal). FIN.
        │ SÍ
        ▼
router/aeropuerto.py (MÓDULO NUEVO, self-contained)
   1. recuperación federal normal (reusa retriever_router.buscar_con_router, ciudad=CARRETERAS-FEDERAL)
   2. fetch aeropuerto: FAISS+BM25 sobre 07-index/CARRETERAS-FEDERAL-AEROPUERTO (corpus chico)
   3. RENOMBRA articulo de cada chunk aeropuerto -> "AERO-<x>" (evita colisión en el agrupador)
      + rerank_score alto (9.x) para que sobreviva a _seleccionar_chunks_para_generador
   4. merge: [chunks aeropuerto] + [chunks federales], dedup por id
        │
        ▼
search.generar_respuesta(query, merged, meta_loop={"ciudad":"CARRETERAS-FEDERAL", ...})  ← SIN CAMBIOS
        │
        ▼
search.validar_groundedness(...) ← SIN CAMBIOS (valida contra los chunks provistos, no filtra por ciudad)
```

**Archivos que se TOCAN:** `router/aeropuerto.py` (NUEVO), `app.py` (1 branch en `_recuperar`, ~6 líneas), `router/ciudades.py` (1 línea: ocultar la colección del selector UI). **Archivos que NO se tocan:** `search.py`, `router/retriever_router.py`, `pipeline.py`, metadata de CARRETERAS-FEDERAL y CDMX.

> **HARD RULE del usuario:** no cambiar core .py sin aprobación. `app.py` y `ciudades.py` no son el cerebro (search.py) pero IGUAL se presentan el diff + riesgos y se espera OK antes de aplicar.

---

## PLAN DE EJECUCIÓN (orden estricto)

### PASO 0 — Red de seguridad ($0)
```bash
cd ~/code/paso-cero
git add -A && git commit -m "snapshot pre-aeropuerto-uber"
source venv/bin/activate
# Baseline md5 de lo que NO debe cambiar:
md5sum 07-index/embeddings/faiss_index.bin 07-index/embeddings/metadata.json \
       07-index/CARRETERAS-FEDERAL/faiss_index.bin 07-index/CARRETERAS-FEDERAL/metadata.json \
       | tee /tmp/baseline_aeropuerto.md5
```

### PASO 1 — Convertir el tabulador .txt → PDF ($0; reportlab 4.5.1 ya instalado)
El pipeline (fase 2) sólo descubre `*.pdf` en `01-ocr/input/` (pipeline.py:939 `glob("*.pdf")`). El tabulador es .txt → hay que convertirlo. Script listo (preserva las tablas como texto plano legible):
```python
# scripts/txt_a_pdf_tabulador.py  (crear y correr; $0)
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from pathlib import Path
src = Path("tabulador_servicios_auxiliares_art62.txt")
out = Path("tabulador_servicios_auxiliares_art62.pdf")
lineas = src.read_text(encoding="utf-8").splitlines()
c = canvas.Canvas(str(out), pagesize=letter)
W, H = letter; x = 2*cm; y = H - 2*cm; c.setFont("Helvetica", 9)
for ln in lineas:
    if y < 2*cm:
        c.showPage(); c.setFont("Helvetica", 9); y = H - 2*cm
    c.drawString(x, y, ln[:110]); y -= 0.45*cm
c.save(); print("OK ->", out, out.stat().st_size, "bytes")
```
Verificar: `python -c "import pdfplumber;print(pdfplumber.open('tabulador_servicios_auxiliares_art62.pdf').pages[0].extract_text()[:300])"`

### PASO 2 — Aislar input/ para la colección nueva ($0)
```bash
mkdir -p /tmp/holding_pdfs
# mover CUALQUIER pdf que no sea de Uber fuera de input (el reglamento federal NO debe re-entrar)
find 01-ocr/input -maxdepth 1 -name '*.pdf' -exec mv {} /tmp/holding_pdfs/ \;
# dejar SOLO los 2 PDFs Uber en input:
cp "defensa legal para uber.pdf" "tabulador_servicios_auxiliares_art62.pdf" 01-ocr/input/
# limpiar scratch intermedio (receta probada del HANDOFF_CARGA_CARRETERAS_FEDERAL):
rm -f 01-ocr/output/extracted/*.json 02-consolidate/output/clean/*/* \
      03-clean-normalize/output/normalized/*/* 04-chunk-enrich/output/chunks/*.json \
      04-chunk-enrich/metadata/* 05-quality-gates/output/validated/*
curl -s http://localhost:11434/api/tags >/dev/null && echo "Ollama vivo" || echo "Ollama caido (solo degrada enriquecimiento, no rompe)"
```
> **RIESGO conocido (HANDOFF_CARGA_CARRETERAS_FEDERAL):** el pipeline estampa el `--ciudad` que le pases sobre TODO pdf en input/. Por eso input/ debe contener SOLO los 2 PDFs Uber. Ambos quedarán etiquetados `CARRETERAS-FEDERAL-AEROPUERTO` — correcto, los queremos juntos en esta colección.

### PASO 3 — Ingesta de la colección nueva ($0, todo local)
```bash
LLM_LOCAL_MODEL=llama3.2:3b python pipeline.py --ciudad CARRETERAS-FEDERAL-AEROPUERTO
```
Produce `07-index/CARRETERAS-FEDERAL-AEROPUERTO/{faiss_index.bin, metadata.json, index_info.json}`.
**No hace falta** catalogo/mapa/lexico/reglas: la recuperación aeropuerto es FAISS+BM25 directa (corpus chico), NO usa el router de artículos. (Si algún día se quiere router para aeropuerto, ahí sí construir catálogo — pero el escudo jurisprudencial no tiene numeración de artículos, así que router NO es apropiado.)

### PASO 4 — Verificar aislamiento ($0)
```bash
md5sum -c /tmp/baseline_aeropuerto.md5    # CDMX y CARRETERAS-FEDERAL deben dar OK (intactos)
python - <<'PY'
import json
from collections import Counter
m=json.load(open("07-index/CARRETERAS-FEDERAL-AEROPUERTO/metadata.json"))
print("chunks:",len(m))
print("ciudades:",Counter(r.get("ciudad") for r in m))   # debe ser {CARRETERAS-FEDERAL-AEROPUERTO: N}
print("docs:",Counter(r.get("documento") for r in m))     # debe listar SOLO defensa + tabulador
PY
# devolver los pdfs al holding y restaurar input:
rm -f 01-ocr/input/*.pdf; mv /tmp/holding_pdfs/*.pdf 01-ocr/input/ 2>/dev/null
```

### PASO 5 — Crear el módulo `router/aeropuerto.py` (NUEVO, self-contained) — pedir OK antes de escribir
Especificación (todo $0/query salvo que reuse el router federal que ya hace 1 Haiku, igual que hoy):
```python
"""
router/aeropuerto.py — Capa AUMENTADORA gateada por 'aeropuerto'.
Activa el escudo Uber + tabulador SOLO si la consulta menciona aeropuerto.
No toca search.py ni retriever_router.py. Aislado: si la colección no existe, es no-op.
"""
import re, json, os
from pathlib import Path
from typing import List, Dict, Tuple
from router import ciudades as _ci

COLECCION = "CARRETERAS-FEDERAL-AEROPUERTO"
# gate TIGHT por defecto (el usuario pidió "solo cuando se use la palabra aeropuerto").
# Ampliable si lo piden: "terminal aerea", "aicm", "aifa", "vuelo".
_TRIGGERS = [r"\baeropuerto\b", r"\baeroportuari"]
_PAT = [re.compile(p) for p in _TRIGGERS]
_NORM = {"á":"a","é":"e","í":"i","ó":"o","ú":"u","ü":"u","ñ":"n"}

def _norm(t:str)->str:
    t=(t or "").lower()
    for k,v in _NORM.items(): t=t.replace(k,v)
    return t

def gate(query:str)->bool:
    q=_norm(query)
    return any(p.search(q) for p in _PAT)

def existe()->bool:
    return _ci.existe(COLECCION)

def _fetch_aeropuerto(query:str, top_k:int=4)->List[dict]:
    """FAISS+BM25 sobre la colección aeropuerto. Reusa primitivas read-only de search.py.
    Renombra articulo->'AERO-<x>' y pone rerank_score alto para sobrevivir al agrupador."""
    import search as S
    idx, regs, info = S.cargar_indice(COLECCION)          # resuelve por paths_ciudad
    validos = list(range(len(regs)))
    modelo = S._get_modelo(info.get("modelo_embedding", S.EMBEDDING_MODEL))
    fa = S._faiss_search(query, idx, regs, validos, top_k*3, modelo)
    bm = S._bm25_search(query, regs, validos, top_k*3)
    fus = S._rrf_fusion_multi([fa],[bm])
    out=[]
    for rank,(i,sc) in enumerate(fus[:top_k]):
        r=dict(regs[i])
        art=str(r.get("articulo","")).strip()
        r["articulo"]=f"AERO-{art}" if art else "AERO"          # evita colisión Art.62
        out.append({"chunk":r,"rerank_score":round(9.8-0.1*rank,2),
                    "score":9.8-0.1*rank,"_aeropuerto":True})
    return out

def recuperar_aumentado(query:str, api_key:str="", ciudad:str="CARRETERAS-FEDERAL",
                        top_k:int=8)->Tuple[List[dict],dict]:
    """Federal normal + bloque aeropuerto. Salida compatible con buscar_con_evaluacion()."""
    from router import retriever_router as RR
    fed_chunks, meta = RR.buscar_con_router(query, api_key=api_key, ciudad=ciudad)
    aero = _fetch_aeropuerto(query)
    vistos=set(); merged=[]
    for it in (aero + fed_chunks):                              # aeropuerto PRIMERO (prioridad)
        cid=it.get("chunk",{}).get("id","")
        if cid and cid in vistos: continue
        vistos.add(cid); merged.append(it)
    meta=dict(meta or {})
    meta.update({"aeropuerto_gate":True,"n_aeropuerto":len(aero),
                 "estrategia":(meta.get("estrategia","")+"+aeropuerto")})
    return merged, meta
```
**Notas de diseño (no re-debatir):**
- `articulo -> "AERO-<x>"` es lo que impide que el tabulador Art.62 se agrupe con el Art.62 federal en `search._seleccionar_chunks_para_generador` (search.py:3053-3063). Verificado: ese agrupador agrupa por el string `articulo`.
- `rerank_score` 9.8↓ garantiza que los chunks aeropuerto encabecen y sobrevivan al recorte a `MAX_CHUNKS_LLM`.
- `meta["ciudad"]` se deja "CARRETERAS-FEDERAL" → `_seleccionar_chunks_para_generador` lee `articulos_ruido("CARRETERAS-FEDERAL")` = [] (reglas_caso vacío) → ningún chunk aeropuerto se descarta como ruido.
- Si `MAX_CHUNKS_LLM=8` resulta apretado (4 aeropuerto + 4 federal), subir `top_k` del federal o el budget SÓLO en el path gateado; evaluar en el probe del paso 6.

### PASO 6 — Editar `app.py :: _recuperar` (1 branch) — pedir OK antes de aplicar
Insertar AL INICIO de `_recuperar` (app.py ~línea 81, antes del `if ESTRATEGIA_RAG == "router"`):
```python
    # --- Gate aeropuerto (Uber): aumenta con escudo legal + tabulador SOLO si dispara ---
    try:
        from router import aeropuerto as _aero
        if ciudad and ciudad.strip().upper().startswith("CARRETERAS-FEDERAL") \
           and _aero.gate(query) and _aero.existe():
            return _aero.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=top_k)
    except Exception as e:
        print(f"[despachador] aeropuerto fallo ({type(e).__name__}: {e}); sigo flujo normal")
    # --- fin gate aeropuerto ---
```
**CACHE:** las respuestas gateadas contienen "aeropuerto" en la query → no colisionan con queries normales en `cache_buscar/cache_guardar`. Aun así, recomendado: si `_aero.gate(query)`, pasar `ciudad=f"{ciudad}@aeropuerto"` SÓLO a las llamadas de cache en `hacer_busqueda` (app.py:439,448) para namespacing duro. Opcional; evaluar.

### PASO 6.5 — Ocultar la colección del selector UI — `router/ciudades.py` (1 línea) — pedir OK
En `ciudades_disponibles()` (ciudades.py:149) agregar la colección al set de exclusión para que NO aparezca como ciudad elegible (es interna, no la elige el usuario):
```python
            if nombre in ("EMBEDDINGS", "INPUT", "HYBRID-SEARCH", "CARRETERAS-FEDERAL-AEROPUERTO"):
                continue
```
`paths_ciudad()` la sigue resolviendo (el augmentador la carga), pero el dropdown no la ofrece. Verificado: `ciudades_disponibles()` sólo arma el selector; `cargar_indice`/`paths_ciudad` resuelven cualquier nombre.

### PASO 7 — VERIFICACIÓN
**A) Probes $0 (correr SIEMPRE antes de pagar):**
```python
# tests/_probe_aeropuerto_gate.py  ($0 — sin Sonnet)
from router import aeropuerto as A
assert A.gate("cuanto cuesta el corralon en el aeropuerto?") is True
assert A.gate("me pararon en el aeropuerto, soy de uber") is True
assert A.gate("que multa por exceso de velocidad?") is False          # NO dispara
assert A.gate("vidrios polarizados en carretera") is False            # NO dispara
print("GATE OK")
if A.existe():
    aero = A._fetch_aeropuerto("corralon deposito grua aeropuerto uber")
    print("aeropuerto chunks:", [(c['chunk'].get('articulo'), c['chunk'].get('documento')) for c in aero])
    assert all(str(c['chunk']['articulo']).startswith("AERO") for c in aero)  # sin colisión
    merged, meta = A.recuperar_aumentado("corralon en el aeropuerto", api_key="")  # router puede no traer sin key; ok
    print("merge meta:", {k:meta[k] for k in ("aeropuerto_gate","n_aeropuerto") if k in meta})
print("PROBES $0 OK")
```
**B) Probe de NO-contaminación $0 (el crítico):** una consulta SIN "aeropuerto" debe dar `gate=False` → flujo idéntico a hoy, cero chunks aeropuerto. Confirmar que `merged` de una query normal no contiene `_aeropuerto=True`.
**C) Live Sonnet (PAGADO ~$0.03–0.05/caso) — PEDIR AL USUARIO ANTES:** 1–2 generaciones de una query aeropuerto (ej. "soy conductor de Uber, me quieren llevar al corralón en el aeropuerto, ¿qué tarifa me pueden cobrar y qué ley me ampara?") para confirmar que la respuesta cita (a) la ley federal de carreteras, (b) el escudo ERT/amparo, (c) el tabulador en UMA. Correr `run_eval_generacion.py` style si aplica.

### PASO 8 — Cierre
```bash
git add -A && git commit -m "feat: blindaje Uber/aeropuerto como colección aumentadora gateada (aislada de CARRETERAS-FEDERAL)"
```

---

## CHECKLIST DE NO-REGRESIÓN (lo que prueba que NO ensuciamos nada)
- [ ] `md5sum -c /tmp/baseline_aeropuerto.md5` → CDMX y CARRETERAS-FEDERAL OK (intactos).
- [ ] metadata aeropuerto: `Counter(ciudad) == {CARRETERAS-FEDERAL-AEROPUERTO: N}`, docs = solo los 2 Uber.
- [ ] Probe B: query normal (sin "aeropuerto") → gate False → 0 chunks aeropuerto → comportamiento actual.
- [ ] `ciudades_disponibles()` NO lista CARRETERAS-FEDERAL-AEROPUERTO en el dropdown.
- [ ] search.py / retriever_router.py / pipeline.py: `git diff` vacío (sin cambios).

## PENDIENTES / DEUDA (no bloquean la demo)
- Ampliar triggers del gate si la demo lo pide (aifa/aicm/terminal aérea/vuelo). Hoy TIGHT = solo "aeropuerto"/"aeroportuari".
- La defensa Uber es jurisprudencia con tablas/notas al pie; revisar que el chunker structure_aware no fragmente mal los amparos. Si la cita sale pobre, considerar pre-limpieza del PDF (quitar notas al pie) — $0, fase 4.
- FIX E (respuesta parcial segura por tipo de bloqueo) quedó pendiente de la sesión anterior; INDEPENDIENTE de esto. No mezclar.
