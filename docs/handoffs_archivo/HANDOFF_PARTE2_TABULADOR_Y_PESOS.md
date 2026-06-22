# HANDOFF — PARTE 2: Tabulador de corralón (federal) + Montos en pesos (federal)
## (PEGAR EN SESIÓN NUEVA DESDE CERO — autocontenido, NO re-revisar nada)

Fecha: 17-jun-2026. Continúa de `HANDOFF_TABULADOR_FEDERAL_Y_PESOS.md` (Parte 1 = DONE, NO tocar).
Este handoff trae el DISEÑO YA RESUELTO de los 2 pendientes + el código exacto a aplicar.
La sesión anterior YA leyó search.py (secciones clave), retriever_router.py, aeropuerto.py,
ciudades.py, app.py, pipeline.py (fase 7) y verificador_grounding.py. **NO los vuelvas a leer
enteros.** Todo lo necesario está abajo con anclas de texto y números de línea de referencia.

> CONVENCIÓN DEL REPO: aplicar código/JSON = **$0**. Solo Sonnet/evals cuestan. Pide OK antes de
> pagar. `python` NO existe en este WSL → usa `./venv/bin/python`. Edita por ANCLA DE TEXTO, no por
> nº de línea. Tras editar core .py: `./venv/bin/python -m py_compile search.py` ($0).
> Los pasos de ingesta/probes son LOCALES ($0 Anthropic): el usuario los corre en SU terminal y
> pega la salida. NO corras evals/Sonnet sin pedir.

---

## 0) REGLA DE PRESUPUESTO (crítica)
- Cada bloqueo de aprobación = round-trip caro. BATCH todos los comandos que requieran aprobación
  en UN solo script = 1 aprobación.
- Pasos locales (editar metadata.json, reconstruir FAISS con el modelo cacheado, probes regex) son
  $0 Anthropic. El usuario los ejecuta en su terminal.
- Sesión Opus = sumidero (~137k tok). Sugiere bajar a Sonnet para ejecutar este handoff.

---

## 1) MAPA MENTAL DEL SISTEMA (verdades verificadas $0 esta sesión — NO re-derivar)

### 1.1 Path LIVE = ROUTER, no híbrido
- `app.py:72`: `ESTRATEGIA_RAG = os.environ.get("ESTRATEGIA_RAG", "router")`. **Default = "router".**
- `app.py:75 _recuperar()`: primero checa gate aeropuerto; si no, si ESTRATEGIA=="router" llama
  `retriever_router.buscar_con_router(query, api_key, ciudad)`. El híbrido (`search.buscar_con_evaluacion`)
  es solo FALLBACK si el router no devuelve chunks.
- **El router NO toca FAISS.** `retriever_router._construir_estado(ciudad)` SOLO lee `metadata.json`,
  arma `by_art` (dict articulo→[chunks]) y un BM25 a nivel artículo desde el catálogo.

### 1.2 PELIGRO #1 — el router DESCARTA chunks no-structure_aware
`retriever_router.py:109-111`:
```python
_sa = [r for r in corpus if r.get("chunking_strategy") == "structure_aware"]
if _sa:
    corpus = _sa   # <-- si hay ALGÚN structure_aware, descarta TODO lo demás
```
Federal = 669/669 chunks `structure_aware`. **Los 3 chunks del tabulador son `chunking_strategy="pagina"`
→ si se meten en la colección federal TAL CUAL, el router los DESCARTA en silencio.**
→ OBLIGATORIO: al re-etiquetar el tabulador hacia federal, ponerles `chunking_strategy="structure_aware"`.

### 1.3 El router rutea por: Haiku(catálogo) + léxico determinista + BM25
`buscar_con_router` (retriever_router.py:396) une: `arts_router` (Haiku ve `catalogo_articulos.json`),
`arts_coloquial` (`lexico_coloquial.json` regex $0, ALTA confianza), `arts_bm25`. Luego
`_chunks_de_articulo(art)` trae los chunks de `by_art[art]`. Para que el tabulador sea ALCANZABLE en
federal, su identificador de artículo debe (a) estar en el léxico federal y/o (b) tener entrada en el
catálogo federal.

### 1.4 Léxicos (dos archivos DISTINTOS, no confundir)
- `router/lexico_coloquial.json` = léxico **CDMX/default** (paths_ciudad("")→CDMX legacy). Aquí vive
  `corralon_grua → ["67"]` y `cinturon_uso → ["37"]`. **Esto es CDMX, NO federal.**
- `07-index/CARRETERAS-FEDERAL/lexico_coloquial.json` = léxico **federal**. Hoy tiene UN SOLO concepto:
  `autoridad_federal_guardia_nacional_policia_federal_sict → ["4","22"]`. **NO tiene mapeo de corralón.**
  → Federal hoy no puede puentear "corralón/grúa" a ningún artículo.

### 1.5 CORRECCIÓN LEGAL IMPORTANTE (el handoff viejo estaba MAL)
- El handoff `HANDOFF_TABULADOR_FEDERAL_Y_PESOS.md` decía "Art.67 federal = remisión/depósito". **FALSO.**
  Verificado verbatim: **federal Art.67 = "El arreo de ganado para cruzar las vías federales..."** (arreo
  de ganado, NADA de corralón). Ese "67=corralón" es un dato de CDMX que se coló.
- **AUTORITATIVO (instrucción del usuario, experto legal): los artículos de REMISIÓN en carreteras
  federal son el Art.89 y el Art.93.** Usar estos para el mapeo del léxico de corralón.
- TENSIÓN A RESOLVER EN EL PASO 0 (lectura $0, sin Anthropic): el grep $0 de la sesión anterior mostró
  que el Art.89 verbatim dice *"La internación legal a territorio nacional de los vehículos que transiten
  con placas o documentación extranjera..."* (suena a vehículos extranjeros, no a corralón), y el texto
  más explícito de costo de remisión/arrastre/salvamento/depósito apareció en **Art.211 Frac.V** (*"Se
  cubra el importe del servicio de depósito de vehículo, así como el de arrastre o el de arrastre y
  salvamento"*) y en Arts. 210, 218, 219, 74. **PRIMER PASO OBLIGATORIO de la sesión nueva:** leer
  verbatim ($0, solo `metadata.json`) el Art.89 y Art.93 federales para CONFIRMAR que tratan remisión
  antes de cablear el léxico. Si 89/93 NO hablan de remisión al depósito, usar los que el usuario
  confirme (probablemente 210/211/218). NO inventar; preguntar al usuario si hay discrepancia. El
  usuario dijo 89 y 93 → respétalo salvo que el verbatim lo contradiga, en cuyo caso REPORTA y pregunta.

### 1.6 Colisión Art.62 (por qué el tabulador necesita identificador propio)
- Federal YA tiene su Art.62 (1 chunk): *"Artículo 62.- La aplicación de las multas... no excluye la
  denuncia..."* — contenido TOTALMENTE distinto al tabulador.
- El tabulador (`documento="tabulador_servicios_auxiliares_art62"`) tiene texto que empieza con
  *"# Artículo 62. Tabuladores de los servicios auxiliares."*.
- `retriever_router` y `search._seleccionar_chunks_para_generador` agrupan por el STRING `articulo`.
  Dos "62" colisionan. → El tabulador debe llevar un identificador propio y su texto NO debe inducir a
  citar "Art. 62". PREFERENCIA DEL USUARIO (handoff viejo): "quitar la referencia a Art.62 y darle un
  tag propio tipo REMISION-VEHICULO".

### 1.7 Estado actual del tabulador (3 chunks, colección OCULTA)
- Viven SOLO en `07-index/CARRETERAS-FEDERAL-AEROPUERTO/metadata.json` (gateada por "aeropuerto").
- NO están en `07-index/CARRETERAS-FEDERAL/`.
- Campos actuales de cada chunk: `articulo=""`, `capitulo=""`, `fraccion=""`,
  `chunking_strategy="pagina"`, `ciudad="CARRETERAS-FEDERAL-AEROPUERTO"`,
  `documento="tabulador_servicios_auxiliares_art62"`, `tipo_documento="reglamento"`,
  `tags=["reglamento","transito"]`, `source_path=".../01-ocr/input/tabulador_servicios_auxiliares_art62.pdf"`.
- IDs (num_chunk 1,2,3 de 3):
  - chunk 1: `7a125952-2e71-4e45-b192-83a493b6c087`
  - chunk 2: `0d7592f1-610a-486b-9d83-88bb8957e49c`
  - chunk 3: `8564f91a-18e3-46a3-bd7d-8b701a777122`
- TEXTO verbatim (los 3 chunks, ya en contexto — NO re-leer del JSON):
  - chunk1: encabezado "# Artículo 62. Tabuladores de los servicios auxiliares." + Tabla I (arrastre:
    Por Banderazo UMA y Por Kilómetro UMA, grúas A/B/C/D 12/13.50/15.50/19.00 y 0.30/0.40/0.55/0.65) +
    Tabla II (salvamento dentro: custodia 8.00 UMA/h, grúas A/B/C/D 19/20/22/28) + Tabla III (salvamento
    fuera: custodia 8.00, grúas A/B/C/D 21.50/22.50/25/30) + inicio "Salvamento con Grúa Industrial".
  - chunk2: continúa grúa industrial (cap. 30/50/75/100 Ton con costos) + Tabla IV inicio (servicio de
    DEPÓSITO de vehículos, Cuota por Día o Fracción UMA: Bicicletas 0.20, Motocicletas 0.20).
  - chunk3: resto Tabla IV depósito por día (Automóviles 0.65, Camionetas 1.15, Camiones 1.25,
    Convertidor 0.65, Tractores Agrícolas 1.15, Tractocamiones 1.30, Autobuses 1.35, Remolques 1.30,
    Semirremolques 1.30, Tractocamiones con Semirremolque 1.40).
- DECISIÓN: el tabulador queda en AMBAS colecciones (AERO para Uber + FEDERAL para todos). Físicamente
  separadas (FAISS distintos); en AERO el código renombra a "AERO-..." así que NO colisiona. NO borrar
  la copia AERO (no romper el escudo Uber).

### 1.8 Catálogo federal
- `07-index/CARRETERAS-FEDERAL/catalogo_articulos.json`: 233 artículos, formato por entrada:
  `{"articulo","capitulo","titulo_verbatim","terminos_clave":[...],"n_chunks","total_chars",
  "es_cajon_sastre":bool,"chunk_ids":[...]}`. El router ofrece a Haiku solo entradas con
  `es_cajon_sastre=false` (`_catalogo_compacto`). Para que Haiku/BM25 puedan rutear al tabulador, hay
  que AÑADIR una entrada de catálogo para su identificador.

### 1.9 Grounding ($0, determinista) — verificador_grounding.py
- `validar_groundedness` (search.py:3773) corre DESPUÉS de generar, ANTES del return (línea 3443).
- Extrae artículos citados con regex SOLO NUMÉRICA: `art\.?\s*(\d+)` → un identificador no numérico
  como "TABULADOR-CORRALON" NUNCA se interpreta como cita de artículo (no rompe nada).
- `verificador_grounding.verificar_grounding`: caza artículo inexistente/derogado, fracción
  inexistente/derogada y "remisión no fundada". Para federal, el mapa `mapa_reglamento.json` tiene
  `remision_enumeracion={}` VACÍA → la regla 5 (remisión no fundada) NO dispara en federal (no hay lista
  taxativa). `articulos_existentes` tiene 233 arts. **Si el modelo cita Art.89/93/211 etc., deben estar
  en `articulos_existentes` (lo están).** Un identificador no-numérico jamás se valida como artículo.
- CDMX (FIX C) NO se toca: su prohibición de pesos sigue intacta.

---

## 2) PENDIENTE #1 — Exponer el tabulador de corralón a TODO el federal (no solo Uber)

OBJETIVO: que una consulta federal de corralón/grúa/arrastre/depósito (sin la palabra "aeropuerto")
recupere (a) la base legal de remisión (Art.89/93 según usuario, CONFIRMAR verbatim primero) y (b) el
tabulador de costos.

DISEÑO RESUELTO (ejecutar, NO re-diseñar):

### Paso 1.A — Identificador del tabulador
Usar `articulo = "TABULADOR-CORRALON"` para los 3 chunks (no colisiona con ningún artículo numérico;
el regex de grounding lo ignora; el agrupador lo trata como grupo propio). Es el "tag propio" que pidió
el usuario.

### Paso 1.B — Neutralizar el texto que induce a citar "Art. 62"
En el texto del chunk 1, cambiar el encabezado:
- DE:  `# Artículo 62. Tabuladores de los servicios auxiliares.`
- A:   `# Tabulador de servicios auxiliares (arrastre, grúa, salvamento y depósito vehicular)`
(El resto del texto de los 3 chunks queda igual.) Así el modelo cita la base legal real (Art.89/93) y
usa el tabulador solo para los NÚMEROS de costo, sin inventar "Art. 62".

### Paso 1.C — Re-etiquetar campos de los 3 chunks para FEDERAL
Para cada uno de los 3 chunks que se añadirán a la colección federal:
- `articulo = "TABULADOR-CORRALON"`
- `chunking_strategy = "structure_aware"`  ← CRÍTICO (ver §1.2, si no, el router los descarta)
- `ciudad = "CARRETERAS-FEDERAL"`
- `id` = generar uno NUEVO (uuid4) distinto del de AERO (para no duplicar ids entre colecciones; aunque
  son archivos separados, mantener ids únicos evita confusión). Sugerencia: `tabfed-1/2/3` o uuid4.
- `documento` = `"tabulador_servicios_auxiliares"` (sin "_art62" para no sugerir el 62).
- mantener `tipo_documento`, `tags`, `source_path`, `owner`, `version`, `sensitivity`, `language`.

### Paso 1.D — Añadir entrada al catálogo federal
En `07-index/CARRETERAS-FEDERAL/catalogo_articulos.json`, añadir a la lista `articulos`:
```json
{
  "articulo": "TABULADOR-CORRALON",
  "capitulo": "",
  "titulo_verbatim": "Tabulador de servicios auxiliares: tarifas en UMA de arrastre con grúa (banderazo y por kilómetro), salvamento dentro y fuera del camino, salvamento con grúa industrial y depósito de vehículos por día.",
  "terminos_clave": ["tabulador","arrastre","grua","salvamento","deposito","corralon","tarifa","banderazo","kilometro","custodia","uma","vehiculo","dia","costo","cobro"],
  "n_chunks": 3,
  "total_chars": 0,
  "es_cajon_sastre": false,
  "chunk_ids": ["<id1>","<id2>","<id3>"]
}
```
(Rellenar chunk_ids con los nuevos ids del Paso 1.C. `total_chars` puede quedar en la suma real o 0.)

### Paso 1.E — Cablear el léxico federal (puente coloquial → artículos)
PRIMERO confirma verbatim ($0) Art.89 y Art.93 (ver §1.5). Luego, en
`07-index/CARRETERAS-FEDERAL/lexico_coloquial.json`, añadir a `conceptos`:
```json
{
  "concepto": "corralon_grua_costo",
  "triggers": [
    "corralon", "grua", "arrastre", "salvamento", "deposito vehic",
    "se (lo |me )?llevaron (el|mi|la) (carro|coche|vehiculo|auto|camioneta|moto)",
    "remitieron (el|mi) (carro|coche|vehiculo|auto)",
    "cuanto (cuesta|sale|cobran) (el |la )?(corralon|grua|deposito|arrastre)",
    "tarifa (del |de )?(corralon|grua|deposito|arrastre|salvamento)",
    "banderazo"
  ],
  "articulos": ["89", "93", "TABULADOR-CORRALON"]
}
```
(Triggers en MINÚSCULAS y SIN acentos — la query se normaliza antes. AJUSTAR ["89","93"] a los
artículos que el verbatim confirme como remisión. Si 89/93 resultan NO ser remisión, usar 210/211/218
y reportarlo al usuario.)

### Paso 1.F — Re-ingestar el tabulador en la colección FEDERAL (script LOCAL $0)
El router NO usa FAISS, pero el FALLBACK híbrido y otras rutas SÍ; para no dejar metadata.json (672) y
faiss_index.bin (669) DESALINEADOS (lo que rompería `_faiss_search` por índices corridos), hay que
RECONSTRUIR el FAISS federal tras añadir los 3 chunks. El modelo de embedding
(`paraphrase-multilingual-MiniLM-L12-v2`) está CACHEADO local → $0 Anthropic.

Crear `scripts/reingestar_tabulador_federal.py` (el usuario lo corre con `./venv/bin/python` en SU
terminal). Lógica EXACTA (replica fase_7 de pipeline.py: IndexFlatIP, normalize_embeddings=True,
texto_embedding = contexto_global + texto + tags):
```python
#!/usr/bin/env python3
"""Añade los 3 chunks del tabulador a la colección CARRETERAS-FEDERAL y reconstruye FAISS. LOCAL $0."""
import json, uuid, datetime
from pathlib import Path
from sentence_transformers import SentenceTransformer
import faiss

BASE = Path("/home/leoncio13_/code/paso-cero")
FED  = BASE / "07-index/CARRETERAS-FEDERAL"
AERO = BASE / "07-index/CARRETERAS-FEDERAL-AEROPUERTO"
MODELO = "paraphrase-multilingual-MiniLM-L12-v2"
DIM = 384

meta_fed = json.loads((FED/"metadata.json").read_text(encoding="utf-8"))
meta_aero = json.loads((AERO/"metadata.json").read_text(encoding="utf-8"))

# idempotencia: si ya existe el tabulador en federal, abortar
if any(str(r.get("articulo","")).strip()=="TABULADOR-CORRALON" for r in meta_fed):
    print("Ya existe TABULADOR-CORRALON en federal. Nada que hacer."); raise SystemExit(0)

tab = sorted([r for r in meta_aero if "tabulador" in str(r.get("documento","")).lower()],
             key=lambda r: r.get("num_chunk",0))
assert len(tab)==3, f"esperaba 3 chunks tabulador, hay {len(tab)}"

nuevos_ids = []
nuevos = []
for r in tab:
    n = dict(r)
    n["id"] = str(uuid.uuid4())
    nuevos_ids.append(n["id"])
    n["articulo"] = "TABULADOR-CORRALON"
    n["chunking_strategy"] = "structure_aware"   # CRÍTICO (ver handoff §1.2)
    n["ciudad"] = "CARRETERAS-FEDERAL"
    n["documento"] = "tabulador_servicios_auxiliares"
    n["fecha_creacion"] = datetime.datetime.now().isoformat()
    # neutralizar encabezado "# Artículo 62." (solo chunk 1)
    n["texto"] = n["texto"].replace(
        "# Artículo 62. Tabuladores de los servicios auxiliares.",
        "# Tabulador de servicios auxiliares (arrastre, grúa, salvamento y depósito vehicular)")
    nuevos.append(n)

todos = meta_fed + nuevos

# texto_embedding idéntico a pipeline.fase_7 (_texto_embedding): contexto_global + texto + tags
def texto_emb(r):
    base = (r.get("contexto_global","") or "").strip()
    t = f"{base}\n\n{r['texto']}".strip() if base else r["texto"]
    tags = r.get("tags_contextuales", [])
    if tags:
        t = t + "\n\n[Conceptos relacionados: " + ", ".join(tags) + "]"
    return t

modelo = SentenceTransformer(MODELO)
vecs = modelo.encode([texto_emb(r) for r in todos], batch_size=32,
                     convert_to_numpy=True, normalize_embeddings=True).astype("float32")
idx = faiss.IndexFlatIP(DIM); idx.add(vecs)
faiss.write_index(idx, str(FED/"faiss_index.bin"))
(FED/"metadata.json").write_text(json.dumps(todos, ensure_ascii=False, indent=2), encoding="utf-8")

# actualizar index_info.json
info = json.loads((FED/"index_info.json").read_text(encoding="utf-8"))
info["total_vectores"] = idx.ntotal
info["total_documentos"] = len(set(r["documento"] for r in todos))
info["fecha_indexacion"] = datetime.datetime.now().isoformat()
(FED/"index_info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")

print(f"OK. Federal ahora: {idx.ntotal} vectores (antes 669). Nuevos ids: {nuevos_ids}")
print("AHORA: pega estos 3 ids en chunk_ids del catálogo (entrada TABULADOR-CORRALON).")
```
NOTA: el script imprime los 3 ids nuevos; con esos se rellena `chunk_ids` del Paso 1.D. (Alternativa:
hacer que el mismo script edite el catálogo; pero mantenerlo manual evita corromper el JSON si algo
falla. Decidir en sesión: si se automatiza, parsear catálogo, reemplazar la entrada y reescribir.)

ORDEN de ejecución Pendiente #1: 1.B/1.C van DENTRO del script (1.F). Luego 1.D (catálogo, con los ids
que imprimió el script) y 1.E (léxico). py_compile no aplica (son JSON); validar JSON con
`./venv/bin/python -c "import json;json.load(open('...'))"`.

### Verificación $0 Pendiente #1 (probe local, sin Anthropic)
Probe que el usuario corre en su terminal. Debe confirmar:
1. `metadata.json` federal tiene 672 registros y 3 con `articulo=="TABULADOR-CORRALON"` y
   `chunking_strategy=="structure_aware"`.
2. `faiss_index.bin` federal tiene ntotal==672 (alineado con metadata).
3. El léxico federal matchea: query "se llevaron mi coche al corralón, cuánto cuesta" →
   `retriever_router._red_coloquial` (con ciudad CARRETERAS-FEDERAL) devuelve
   `["89","93","TABULADOR-CORRALON"]` (o los arts confirmados). Esto NO llama Anthropic
   (`_red_coloquial` es regex puro). Ejemplo de probe:
```python
import sys; sys.path.insert(0,"/home/leoncio13_/code/paso-cero")
from router import retriever_router as rr
est = rr.obtener_estado("CARRETERAS-FEDERAL")
tok = rr._ESTADO_VAR.set(est)
print("coloquial:", rr._red_coloquial("se llevaron mi coche al corralon cuanto cuesta la grua"))
print("TABULADOR-CORRALON en by_art:", "TABULADOR-CORRALON" in est["by_art"],
      "| n chunks:", len(est["by_art"].get("TABULADOR-CORRALON", [])))
rr._ESTADO_VAR.reset(tok)
```
4. NO correr Sonnet "para ver si quedó". El efecto end-to-end solo se observa si el usuario paga una
   corrida en vivo (eso SÍ gasta). Ofrecer, no ejecutar.

---

## 3) PENDIENTE #2 — Mostrar el monto en PESOS en carreteras federal

OBJETIVO: federal expresa multas en "N veces la cuota diaria". El usuario confirma:
**1 cuota diaria (federal) = 1 UMA = $117.31 MXN (valor UMA diaria 2026).** Mostrar el equivalente en
pesos SOLO en federal, SIN resucitar la alucinación de pesos de Q12 CDMX (FIX C).

TENSIÓN: `SYSTEM_PROMPT` (search.py:996-998) PROHÍBE GLOBALMENTE convertir UMA/cuota diaria a pesos
(regla añadida por FIX C, ver `HANDOFF_FIX_C_uma_pesos.md`). NO relajar esa regla en el prompt (eso
reintroduce el riesgo de aritmética inventada). En su lugar:

DISEÑO RESUELTO — conversión DETERMINISTA en POST-PROCESO (no la hace el modelo):

### Paso 2.A — Constante
En search.py, cerca de `_normalizar_montos` (~línea 1113), añadir:
```python
# Valor UMA diaria 2026 (MXN). En el reglamento federal "1 vez la cuota diaria" == 1 UMA.
# El usuario confirma la equivalencia. Solo se usa para ANOTAR pesos en respuestas FEDERALES
# (NUNCA CDMX: ahí sigue vigente la prohibición de FIX C de inventar pesos).
VALOR_UMA_MXN = 117.31
```

### Paso 2.B — Helper de anotación (determinista, $0)
Añadir junto a `_normalizar_montos`:
```python
_PAT_RANGO_CUOTA = re.compile(r"(\d+(?:[.,]\d+)?)\s*a\s*(\d+(?:[.,]\d+)?)\s*veces\s+la\s+cuota\s+diaria", re.I)
_PAT_UNA_CUOTA   = re.compile(r"(\d+(?:[.,]\d+)?)\s*veces\s+la\s+cuota\s+diaria", re.I)

def _fmt_mxn(n: float) -> str:
    return "$" + f"{round(n):,.0f}".replace(",", "X").replace("X", ",") + " MXN"

def _anotar_pesos_federal(texto: str, ciudad: str) -> str:
    """Anexa el equivalente en pesos a montos 'N veces la cuota diaria' SOLO en federal.
    Determinista (N * VALOR_UMA_MXN). No toca CDMX (FIX C intacto). $0, post-proceso tras el guardrail.
    Idempotente: no re-anota si ya hay '(≈ $' pegado."""
    if not ciudad or not str(ciudad).strip().upper().startswith("CARRETERAS-FEDERAL"):
        return texto
    def _num(s): return float(s.replace(",", "."))
    def _rango(m):
        a, b = _num(m.group(1)), _num(m.group(2))
        return f"{m.group(0)} (≈ {_fmt_mxn(a*VALOR_UMA_MXN)} a {_fmt_mxn(b*VALOR_UMA_MXN)})"
    def _una(m):
        # evitar doble-match si ya pasó por _rango (el rango contiene 'N a M veces...')
        v = _num(m.group(1))
        return f"{m.group(0)} (≈ {_fmt_mxn(v*VALOR_UMA_MXN)})"
    # aplicar rango primero; marcar para que _una no re-procese lo ya anotado
    out = _PAT_RANGO_CUOTA.sub(_rango, texto)
    # _una: solo donde NO sigue inmediatamente un '(≈' (ya anotado por rango)
    def _una_guard(m):
        tail = out[m.end():m.end()+4]
        if tail.startswith(" (≈"):
            return m.group(0)
        return _una(m)
    out = _PAT_UNA_CUOTA.sub(_una_guard, out)
    return out
```
NOTA: revisar el guard de no-doble-anotación al implementar (el closure sobre `out` puede necesitar
ajuste porque `sub` reescribe índices). Alternativa más simple y robusta: hacer UNA sola pasada que
primero capture rangos y luego, sobre el resultado, capture "N veces" que NO estén ya seguidos de "(≈".
Probar con el probe del Paso 2.D antes de dar por bueno.

### Paso 2.C — Llamar el helper DESPUÉS del guardrail (clave anti-bloqueo)
En `generar_respuesta` (search.py), el guardrail corre en línea ~3443; si pasa, sigue. El texto se
normaliza a viñetas en ~3489 (`respuesta_texto = _normalizar_a_vinetas(respuesta_texto)`) y se retorna
en ~3491. **Anotar pesos JUSTO DESPUÉS de `_normalizar_a_vinetas`, antes del return**, así los números
en pesos NUNCA pasan por `validar_groundedness` (no estarán literales en el corpus → bloquearían).
Ancla de edición (search.py:3489):
- DE:
```python
        respuesta_texto = _normalizar_a_vinetas(respuesta_texto)

        return _advertencia_loop + _advertencia_degradacion + respuesta_texto + _complemento, {
```
- A:
```python
        respuesta_texto = _normalizar_a_vinetas(respuesta_texto)
        # Pendiente #2: anotar pesos SOLO en federal, determinista, DESPUÉS del guardrail
        # (así los pesos no disparan groundedness). CDMX intacto (FIX C).
        respuesta_texto = _anotar_pesos_federal(respuesta_texto, _ciudad)

        return _advertencia_loop + _advertencia_degradacion + respuesta_texto + _complemento, {
```
(`_ciudad` ya está en scope: se define en search.py:3301 `_ciudad = (meta_loop or {}).get("ciudad","")`.
Para federal, el router pone `meta["ciudad"]="CARRETERAS-FEDERAL"`; el gate aeropuerto pone
`"CARRETERAS-FEDERAL-AEROPUERTO"` — ambos hacen `.startswith("CARRETERAS-FEDERAL")` → True, así que la
anotación de pesos también aplica a la ruta Uber/aeropuerto, lo cual es correcto.)

### Paso 2.D — Verificación $0 Pendiente #2 (probe local, sin Anthropic)
```python
import sys; sys.path.insert(0,"/home/leoncio13_/code/paso-cero")
import search as S
# federal: anota
print(S._anotar_pesos_federal("Multa de 100 a 150 veces la cuota diaria.", "CARRETERAS-FEDERAL"))
# esperado: "...100 a 150 veces la cuota diaria (≈ $11,731 MXN a $17,597 MXN)."
print(S._anotar_pesos_federal("Multa de 80 veces la cuota diaria.", "CARRETERAS-FEDERAL"))
# esperado: "...80 veces la cuota diaria (≈ $9,385 MXN)."
# CDMX: NO toca
print(S._anotar_pesos_federal("Multa de 20 UMA.", "CDMX"))
# esperado: "Multa de 20 UMA." (sin pesos; CDMX usa UMA, no cuota diaria)
print(S._anotar_pesos_federal("Multa de 100 a 150 veces la cuota diaria.", "CDMX"))
# esperado: SIN anotación (no es federal)
```
Comprobar: 100×117.31=11731, 150×117.31=17596.5→17,597, 80×117.31=9384.8→9,385.
También `./venv/bin/python -m py_compile search.py` ($0) tras la edición.

---

## 4) ORDEN DE EJECUCIÓN (1 sola tanda de aprobación, todo $0)

1. (Sesión) Leer verbatim $0 Art.89 y Art.93 federales desde `07-index/CARRETERAS-FEDERAL/metadata.json`
   y CONFIRMAR si son remisión. Si NO, decidir arts correctos (210/211/218) y avisar al usuario.
2. (Sesión) Aplicar ediciones JSON: catálogo (1.D) y léxico (1.E) — $0. Validar JSON.
3. (Sesión) Aplicar ediciones search.py: constante (2.A) + helper (2.B) + call site (2.C). `py_compile` $0.
4. (Sesión) Crear `scripts/reingestar_tabulador_federal.py` (1.F).
5. (Usuario, terminal, $0 Anthropic) Correr el script de re-ingesta → pega los 3 ids nuevos.
6. (Sesión) Pegar los 3 ids en `chunk_ids` del catálogo (1.D). Validar JSON.
7. (Usuario, terminal, $0) Correr probes de §2.5 (Pendiente#1) y §3 Paso 2.D (Pendiente#2) → pegar salida.
8. (Sesión) Confirmar verde. NO correr Sonnet/evals salvo que el usuario lo pida explícitamente.

Idea: batchear pasos 2-4 en respuestas con todas las ediciones, y pasos 5+7 en UN script que el usuario
corre de una vez (re-ingesta + probes) para una sola pegada de salida.

---

## 5) NO TOCAR (verdades verificadas — no revertir)
- Parte 1 (4 fixes 13q: A tono, D cinturón→Art.37, C gate Uber conservador, B ventana art-aware): DONE.
- `meta["ciudad"]="CARRETERAS-FEDERAL-AEROPUERTO"` en aeropuerto.py (neutraliza grounding Rule 5).
- El gate aeropuerto sigue CONSERVADOR (solo dispara con "aeropuerto"/"aeroportuari"). NO ampliar.
- FIX C: la prohibición de pesos en el SYSTEM_PROMPT (search.py:996-998) NO se quita; CDMX sigue sin
  pesos. Pendiente #2 añade pesos SOLO en federal por post-proceso determinista, sin tocar el prompt.
- La copia AERO del tabulador NO se borra (escudo Uber).
- Q3,Q4,Q5,Q6,Q10,Q12,Q13 PASAN. No regresionar.

## 6) ARCHIVOS / RUTAS CLAVE
- Cerebro generador + guardrail: `search.py` (SYSTEM_PROMPT 973-1074; `_normalizar_montos` 1113;
  `_seleccionar_chunks_para_generador` 3049; `generar_respuesta` 3247; `_ciudad` 3301; call site pesos
  3489; `validar_groundedness` 3773).
- Router (path LIVE): `router/retriever_router.py` (`_construir_estado` 99; drop no-SA 109-111;
  `_red_coloquial` 334; `buscar_con_router` 396).
- Resolver de rutas por ciudad: `router/ciudades.py` (CARRETERAS-FEDERAL-AEROPUERTO excluida como ciudad
  de usuario en `ciudades_disponibles`, líneas 149-153).
- Despachador: `app.py::_recuperar` (75-112); `ESTRATEGIA_RAG` (72, default "router").
- Léxico FEDERAL: `07-index/CARRETERAS-FEDERAL/lexico_coloquial.json` (1 concepto hoy).
- Léxico CDMX/default: `router/lexico_coloquial.json` (NO es federal).
- Catálogo federal: `07-index/CARRETERAS-FEDERAL/catalogo_articulos.json` (233 arts).
- Mapa federal: `07-index/CARRETERAS-FEDERAL/mapa_reglamento.json` (remision_enumeracion VACÍA).
- Corpus federal: `07-index/CARRETERAS-FEDERAL/metadata.json` (669 chunks, todos structure_aware) +
  `faiss_index.bin` (669) + `index_info.json`.
- Tabulador (fuente): colección `07-index/CARRETERAS-FEDERAL-AEROPUERTO/metadata.json` (35 chunks =
  32 amparo + 3 tabulador) + su faiss.
- Pipeline fase 7 (referencia de cómo se construye FAISS): `pipeline.py:1618` (IndexFlatIP, dim 384,
  normalize_embeddings=True, texto_embedding = contexto_global+texto+tags).
- PDF tabulador: `01-ocr/input/tabulador_servicios_auxiliares_art62.pdf`.
- Embedding: `paraphrase-multilingual-MiniLM-L12-v2` (cacheado, $0). LLM gen: claude-sonnet-4-6.
