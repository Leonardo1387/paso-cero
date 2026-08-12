# PROPUESTA UI/UX — MVP Streamlit (Plataforma Jurídica Paso Cero)
## Fecha: 2026-07-29 | Estado: PROPUESTA (no ejecutar) | $0

> Responde a la petición del usuario (sesión #81→): diseñar la UI/UX del MVP en
> Streamlit para empezar a hacer pruebas. Dos productos en una sola app:
>   (1) Carta Porte 3.1 automatizada a partir de documentos del cliente.
>   (2) Cerebro legal RAG: COMEX + FISCAL-SAT (+ LABORAL como 3ª rama opcional, leyes cruzadas).
> No sustituye al ORDEN_MAESTRO ni a la AUDITORIA_LIBRERIA; los complementa.

---

## 0. DECISIÓN DE ARQUITECTURA DE APP

Una sola app nueva: `app_legal.py` (Streamlit, puerto 8503) que NO toca:
- `app.py`   (vial, :8501, dominio www.abogadovial.app — intocable)
- `app_comex.py` (:8502, MVP determinista de Carta Porte — se ABSORBE como una pestaña)

`app_legal.py` es el "cascarón" del Nivel 1 de la VISIÓN (una plataforma, secciones por
materia). En el MVP no hay login/pago todavía: se simula el entitlement con un toggle de
sesión (ver §4). El motor RAG (`search.buscar_con_evaluacion`) y el motor determinista
(`router/comex_*.py`) ya existen y se reusan tal cual — la app solo es la piel.

---

## 1. MAPA DE NAVEGACIÓN (Information Architecture)

```
app_legal.py  (:8503)
│
├─ [Sidebar] Selector de MÓDULO (radio):
│     ○ Consultar la ley (Cerebro legal RAG)
│     ○ Generar Carta Porte 3.1
│     ○ (futuro) Newsletter DOF
│
├─ MÓDULO A — CEREBRO LEGAL (RAG)
│     Sidebar: selector de RAMA
│        ○ COMEX / Aduanero
│        ○ FISCAL-SAT
│        ○ LABORAL   (3ª rama, leyes cruzadas fiscal-laboral — opcional en MVP)
│     Cuerpo: caja de pregunta → respuesta grounded (Sonnet) + citas + fuentes
│
└─ MÓDULO B — CARTA PORTE 3.1
      Sub-flujo en 5 pasos (wizard):
        1. Cargar documentos del cliente
        2. Extracción → orden estructurada (revisión humana)
        3. Generación CFDI 4.0 + Carta Porte 3.1 (pre-timbre) + validación
        4. Timbrado (FAKE en MVP; PAC real en plataforma)
        5. Descargar XML
```

---

## 2. MÓDULO A — CEREBRO LEGAL (RAG). Diseño de pantalla

Objetivo UX: que un abogado escriba una duda en lenguaje natural y reciba una respuesta
**fundamentada con artículos exactos**, sin alucinar, con las fuentes a la vista. Es una
herramienta de escritorio (no celular) → se tolera latencia 30-40 s (decisión #81).

### Layout
```
┌─ Sidebar ───────────────┐   ┌─ Cuerpo ─────────────────────────────────┐
│ Módulo: ● Consultar ley │   │  Rama activa:  [ COMEX ▼ ]                 │
│ Rama:                   │   │                                           │
│   ○ COMEX               │   │  ┌─ Tu consulta ─────────────────────────┐│
│   ● FISCAL-SAT          │   │  │ (text_area, 4 líneas)                 ││
│   ○ LABORAL             │   │  └───────────────────────────────────────┘│
│                         │   │  [ 🔎 Consultar ]   Top-K: 12 (fijo)      │
│ ⏱ Nota: 30-40 s por     │   │                                           │
│   consulta (calidad     │   │  ── Respuesta ────────────────────────────│
│   sobre velocidad).     │   │  <texto grounded de Sonnet, con           │
│                         │   │   fundamentos: "Ley Aduanera Art. X...">   │
│ [Modo admin ☐]          │   │                                           │
└─────────────────────────┘   │  ▸ Fuentes citadas (expander)             │
                              │     - documento · artículo · score        │
                              │  ▸ Ver contexto recuperado (expander)      │
                              │  ℹ️ Respuesta basada solo en el corpus.    │
                              └───────────────────────────────────────────┘
```

### Comportamiento
- El selector de RAMA mapea 1:1 al `filtro_ciudad` de `buscar_con_evaluacion()`:
  - COMEX → `filtro_ciudad="COMEX"`
  - FISCAL-SAT → `filtro_ciudad="FISCAL-SAT"`
  - LABORAL → `filtro_ciudad="LABORAL"`
  (mismo patrón exacto que el vial pasa la ciudad; es el eje de gating ya existente).
- Botón "Consultar" → `st.spinner("Analizando la ley… (~30-40 s)")` → llamada.
- Respuesta: `chunks, meta = buscar_con_evaluacion(query, top_k=12, filtro_ciudad=RAMA, api_key=...)`.
  El texto generado por Sonnet vive en `meta` (ver cómo lo extrae `app.py` para no reinventar).
- Expander "Fuentes citadas": tabla con `documento`, `articulo`, `score` de cada chunk usado.
- Disclaimer fijo abajo: "Respuesta fundamentada solo en el corpus cargado; verifique la
  vigencia en el DOF." (honestidad = estándar de producto del #81).
- Manejo de latencia: NO recortar pipeline (regla #81). Solo comunicar la espera.

### Micro-decisiones UX
- NADA de streaming token a token en el MVP (el pipeline agéntico responde al final). Usar
  spinner con mensaje honesto de tiempo.
- Guardar historial de consulta de la sesión en `st.session_state` (lista de Q/A) para que
  el abogado compare respuestas sin re-pagar la latencia.
- Un solo `text_area`, sin chat multi-turno en el MVP (el pipeline es single-shot). El chat
  conversacional es fase posterior.

---

## 3. MÓDULO B — CARTA PORTE 3.1. Diseño de pantalla + EL GAP REAL

### El gap que hay que nombrar antes de diseñar
Hoy `app_comex.py` recibe una **orden en JSON ya estructurada** (emisor, receptor,
mercancías, autotransporte, operador…) y corre extractor determinista → XML. Es decir:
el MVP actual asume que ALGUIEN ya convirtió los documentos del cliente en ese JSON.

Lo que pediste ("el usuario carga sus documentos y el sistema los convierte") requiere una
**capa de extracción documental** (el "cerebro" de la Carta Porte) que HOY NO EXISTE:
   documentos crudos (factura PDF, remisión, orden de embarque, carta del cliente)
        → [OCR + LLM extractor]  ← ESTO FALTA CONSTRUIR
        → orden JSON estructurada
        → motor determinista existente (extraer_datos → generar_xml → timbrar)

Por eso el wizard se diseña en DOS carriles y se es honesto sobre cuál está listo:

### Wizard de 5 pasos (con estado por paso)
```
[1] CARGAR DOCUMENTOS
    Carril A (LISTO hoy):  subir/pegar/elegir un JSON de orden (como app_comex.py).
    Carril B (POR CONSTRUIR): file_uploader multi-archivo (PDF/JPG/XLSX):
        factura, remisión, orden de embarque, ficha del transportista.
        → botón "Extraer con IA" → llama al extractor-cerebro (FALTA) → produce el JSON.
    UX: en el MVP se muestra el Carril B en la UI con un badge "beta / requiere cerebro
        de extracción" y, si no está construido, cae al Carril A. No mentir sobre timbrado
        ni sobre extracción.

[2] REVISIÓN DE LA EXTRACCIÓN  (Human-in-the-loop)
    Tabla editable (st.data_editor) con:
      - campos resueltos a clave de catálogo (verde)
      - campos SIN resolver → el motor los vetará (rojo, editable a mano)
    El usuario corrige, confirma, y recién ahí pasa al paso 3.
    (Esto ya lo hace parcialmente app_comex.py con rep_ext["resoluciones"]/["sin_resolver"].)

[3] GENERAR + VALIDAR
    generar_xml(datos) → métricas: validaciones catálogo, errores catálogo, errores XSD.
    Si el motor VETA (regla dura Art.184-A) → mostrar errores y detener. (ya existe)

[4] TIMBRADO
    MVP: timbrar_fake() con banner grande "SIMULADO — SIN VALIDEZ FISCAL".
    Plataforma: PAC real + CSD real (gap documentado). (ya existe el fake)

[5] DESCARGAR
    download_button del XML pre-timbre y del timbrado de prueba. (ya existe)
```

### Layout del wizard
- Barra de progreso arriba (`st.progress` o breadcrumbs "1·2·3·4·5").
- Panel izquierdo: entrada (upload/JSON). Panel derecho: resultado del paso.
- Reusar textual y visualmente lo de `app_comex.py` (ya probado, $0), solo re-enmarcado
  dentro del wizard y con el Carril B de carga de documentos añadido.

---

## 4. ENTITLEMENT / GATING (simulado en MVP)

- El router ya tiene `SOLO_ADMIN = {CONSUMIDOR, LABORAL, FISCAL-SAT, COMEX}` (ciudades.py:151):
  COMEX y FISCAL-SAT hoy solo son visibles con `es_admin=True`.
- En el MVP: un checkbox lateral "Modo admin" (o un secreto en `st.secrets`) que fuerza
  `es_admin=True` para exponer las ramas legales. Es el simulador del "pago libera 1 sección"
  de la VISIÓN Nivel 1. NO construir login/pago real en el MVP.
- Cuando exista pago (fase posterior): el entitlement decide qué ramas ve el selector, sin
  duplicar corpus (regla del ORDEN_MAESTRO §4).

---

## 5. ¿QUÉ RAMA "CRUZADA" METER COMO 3ª? (respuesta a tu pregunta)

Tu duda: "no sé si tengamos otro que valga la pena meter que tiene leyes cruzadas".

Recomendación para el MVP:
- SÍ incluir **LABORAL** como 3ª rama. Es el cruce natural fiscal-laboral (REPSE /
  subcontratación / CSD / retenciones) y YA está indexada (07-index/LABORAL, ~4,604 vec).
  Da un buen efecto "leyes cruzadas" en demo con costo marginal casi nulo.
  Caveat: está PARCIAL (ver §6). Para blindarla faltan 3-4 PDFs + reindex.
- NO incluir todavía **CORPORATIVO**. Es la rama de MÁS valor B2B (contratos/notarías) pero
  su índice está VACÍO (corpus listo, sin 07-index/CORPORATIVO). Meterla exige FASE 2 de la
  auditoría (descarga + embeddings, GASTA). Va para después del MVP.

Conclusión: MVP = **COMEX (sólido) + FISCAL-SAT (sólido) + LABORAL (opcional, cruzada)**.

---

## 6. DOCUMENTOS QUE FALTAN PARA UN MVP "BLINDADO" (corpus/librería)

Síntesis de CHECKLIST_COMPLETITUD_MVP + AUDITORIA_LIBRERIA + memoria de gaps COMEX.

### 6.1 COMEX — corpus COMPLETO. Blindaje casi total.
- 34 catálogos Carta Porte 3.1 completos (131/131 campos). c_ClaveUnidad + NICO + padrones CERRADOS.
- Faltantes OPCIONALES (no bloquean demo):
  - Cap. 23 T-MEC (laboral del tratado) en español — refuerza cruce laboral-comercio.
  - Decisión ya tomada: excluir T-MEC.pdf monolítico del reindex (evitar doble conteo).

### 6.2 FISCAL-SAT — corpus COMPLETO para el caso IVA-transporte + CSD. Blindaje ok.
- CFF, LIVA, LIEPS, LFD, LISR, RMF_2026, LFPIORPI + reglamentos (RCFF, RLIVA, RLIEPS,
  RLISR vigente 08-10-2015, LSAT) — todos presentes e indexados.
- Gap documentado (NO error): impuestos LOCALES (ISIM/IE por maniobras carga/descarga) no
  están en corpus federal. Anotar en UI, no bloquea MVP.

### 6.3 LABORAL — PARCIAL. Para blindar la 3ª rama faltan:
- LISSSTE.pdf, LINFONAVIT.pdf, LFTSE.pdf (diputados.gob.mx/LeyesBiblio/pdf/…).
- NOM-035-STPS-2018 (DOF 23-10-2018) — requiere reindex parcial.
- Verificar LIFNVT ya indexado (confirmado = Ley INFONAVIT, correcto).
- Reindex LABORAL con estos 3-4 docs → GASTA embeddings locales, pedir OK.
  (Si no se blinda a tiempo, arrancar MVP con COMEX+FISCAL y LABORAL en "beta".)

### 6.4 CARTA PORTE — el gap NO es de catálogos, es de "cerebro" e insumos de prueba:
- [CEREBRO] Capa de extracción documento→orden (OCR + LLM). ES LO QUE FALTA CONSTRUIR
  para cumplir "el usuario sube sus documentos". Sin esto, solo hay Carril A (JSON).
- [DICCIONARIO] c_ClaveProdServ como JSON reverse-lookup con descripciones, para que la
  extracción resuelva descripciones humanas ("cerveza en botella") → clave SAT. (sig-paso
  documentado, handoff COMEX #7).
- [GOLD] Set de órdenes reales (anonimizadas) + XML esperado, para validar la extracción de
  punta a punta (hoy: sin gold real).
- [PRODUCCIÓN, fuera de MVP] PAC real + CSD real para timbrado válido (MVP usa fake).

### 6.5 Resumen accionable de descargas/insumos para blindar el MVP
```
BLOQUEA MVP:        (nada; COMEX+FISCAL responden hoy)
BLINDA 3ª RAMA:     LISSSTE, LINFONAVIT, LFTSE, NOM-035 + reindex LABORAL (GASTA)
BLINDA CARTA PORTE: construir extractor doc→orden (cerebro) + c_ClaveProdServ JSON + gold set
OPCIONAL:           Cap.23 T-MEC (español)
FUERA DE MVP:       PAC/CSD real (timbrado válido); CORPORATIVO (índice nuevo, GASTA)
```

---

## 7. PLAN DE CONSTRUCCIÓN (para el handoff #82)

Fase 1 — `app_legal.py` esqueleto + MÓDULO A (RAG) con selector de rama. $0 de código;
         probar RAG GASTA (Sonnet). COMEX+FISCAL desde el día 1; LABORAL como 3ª opción.
Fase 2 — MÓDULO B: absorber `app_comex.py` como wizard (Carril A JSON). $0.
Fase 3 — Carril B (carga de documentos + extractor-cerebro). Construcción nueva.
Fase 4 — Blindaje de corpus (LABORAL reindex; c_ClaveProdServ JSON). GASTA, pedir OK.

Detalle ejecutable en HANDOFF_2026-07-29_82.md.
