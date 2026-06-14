# HANDOFF PARA SONNET — Caché Semántico con Audio MP3 (capa de aplicación)

> Documento de traspaso. Lo escribe Opus (sesión de arquitectura) para que Sonnet
> continúe la integración. Self-contained: asume que Sonnet NO vio la conversación.

---

## 0. CONTEXTO MÍNIMO DEL PROYECTO

**Paso Cero** = app de abogado vial para México (CDMX primero). El usuario habla
("me paró un policía, no traigo licencia"), el sistema responde en segundos con
veredicto legal + monto + qué hacer + FUENTE (Art./Frac. del reglamento). Va a ser
un **AGENTE DE VOZ** (STT entrada + TTS salida); hoy es texto en Streamlit (:8501).
El texto SIEMPRE se muestra en pantalla aunque conteste por voz, porque el usuario
se lo enseña al oficial como evidencia.

**Pipeline actual (search.py, entry point `buscar_con_evaluacion`):**
Router Haiku → fetch local FAISS+BM25 → Sonnet generador → Capa A (verificador
determinista $0) → Capa G (grounding $0). El blindaje anti-alucinación de junio
(verificador_caso.py + verificador_grounding.py + reglas_caso.json) es SAGRADO:
ninguna optimización puede saltárselo.

**Stack:** venv en `paso-cero/venv`, embeddings locales
`paraphrase-multilingual-MiniLM-L12-v2` (cacheado, $0/query), LLM = Anthropic
`claude-sonnet-4-6` (librería `anthropic`, NO openai). Índice = 876 chunks CDMX,
campo de id es `'id'` (no `'chunk_id'`).

---

## 1. POR QUÉ ESTE COMPONENTE (unit economics, ya modelado)

Modelado en `_sim_unit_economics.py` (correr: `python3 _sim_unit_economics.py`).
Números reales del negocio:

- Tiers: **Básico** $50 MXN / 20 queries (público); **Pro** $175 MXN / 80 queries
  (transportistas, taxistas, choferes de app).
- Cobro vía IAP Apple/Google (NO Stripe dentro de la app móvil; Apple/Google
  obligan a su compra in-app). Programa 15% aplica por facturar <1M USD/año.
- Costo/query LLM real = **2.2¢ USD** (sube a ~4.9¢ cuando la Capa A regenera).
- STT ≈ 0.07¢ (insignificante). TTS ≈ 1.05¢ con respuesta concisa (OpenAI tts-1).

**Margen en frío (caché vacío, día de lanzamiento de un reglamento):** ~70%.
**Margen con caché al 70% de hits:** ~90%.

### EL HALLAZGO CLAVE QUE DEFINE ESTE DISEÑO
En un HIT de caché NO se llama a Sonnet (LLM = $0). PERO si el caché guarda **solo
texto**, hay que RE-generar el audio TTS en cada hit, y el margen apenas sube
(72%→85%). Si el caché guarda **el MP3 junto a la respuesta**, el hit cuesta solo
el STT y el margen se dispara (72%→91%). **Por eso cacheamos el audio, no solo el
texto.** Esta es la razón de existir del componente.

### CÓMO SE CALIENTA EL CACHÉ (negocio)
El caché es COMPARTIDO por reglamento/jurisdicción. Se necesitan ~1000 queries por
reglamento para llegar a hit-rate estable. Con 1 suscriptor Pro = 12.5 meses; con
10 suscriptores = 1.2 meses. **Densidad geográfica = margen.** Vender 20 clientes
en CDMX rinde más que 1 en 20 ciudades. Implicación técnica: la clave de caché
DEBE incluir el identificador de reglamento/ciudad para que el hit sea compartido.

---

## 2. QUÉ HAY QUE CONSTRUIR (alcance)

Una **capa de caché semántico ANTES del router**, con audio. NO toca search.py
(el cerebro RAG) salvo el punto de inserción (un wrapper alrededor de
`buscar_con_evaluacion`). NO toca el blindaje anti-alucinación.

### Flujo objetivo

```
query de voz
   │
   ├─ STT (Whisper) ──► texto query           [SIEMPRE corre, ~0.07¢]
   │
   ├─ embedding local del query ($0)
   │
   ├─ ¿match semántico en caché del MISMO reglamento, similitud >= UMBRAL?
   │       │
   │   SÍ (HIT)──► devuelve {texto_cacheado, mp3_cacheado}   [LLM=$0, TTS=$0]
   │       │
   │   NO (MISS)─► pipeline normal (router→Sonnet→CapaA→CapaG)
   │                  │
   │                  ├─ SOLO si la respuesta PASÓ Capa A y Capa G:
   │                  │     genera TTS una vez → MP3
   │                  │     guarda en caché {query_norm, embedding, ciudad/reglamento,
   │                  │         texto, mp3_blob/ruta, citas Art/Frac, ts, ver_status}
   │                  └─ devuelve {texto, mp3}
   │
   └─ reproduce mp3 (voz) + muestra texto en pantalla
```

---

## 3. DECISIONES DE DISEÑO (no negociables — vienen del blindaje y del modelo)

1. **CACHEAR EL MP3, NO SOLO EL TEXTO.** Es el 100% de la razón del margen alto.
   Guardar el binario (o ruta a archivo/objeto) junto a la respuesta.

2. **SOLO CACHEAR RESPUESTAS QUE PASARON EL BLINDAJE.** Si `correccion_determinista`
   se aplicó o el verificador marcó violación, cachea la versión YA corregida y
   verificada — nunca un borrador sucio. Si una respuesta no pasa grounding, NO se
   cachea. El caché jamás debe servir una alucinación congelada.

3. **CLAVE DE CACHÉ INCLUYE REGLAMENTO/CIUDAD.** El hit se comparte entre
   suscriptores del mismo reglamento. Dos ciudades distintas = cachés distintos.

4. **UMBRAL DE SIMILITUD ALTO Y CONSERVADOR.** Un falso hit = responder con la ley
   equivocada = catastrófico legalmente. Mejor un MISS de más (cuesta 2.2¢) que un
   HIT erróneo. Sugerencia inicial: coseno >= 0.93-0.95, calibrar contra
   `eval_generacion.jsonl`. Casos numéricos distintos (ej. "iba a 80" vs "iba a
   120") NO deben colisionar aunque el texto sea casi idéntico — considerar
   incluir features numéricas/hechos detectados en la clave, no solo el embedding.

5. **INVALIDACIÓN POR VERSIÓN DE REGLAMENTO.** Cuando se reindexa o actualiza un
   reglamento, hay que purgar (o versionar) el caché de esa jurisdicción. Guardar
   un `reglamento_version` en cada entrada y comparar al leer.

6. **NO ROMPER EL DISCLAIMER / RUTA HUMANA.** Si la respuesta original llevaba
   advertencia (degradación, ruta a abogado humano), el MP3 y el texto cacheados
   deben conservarla.

---

## 4. INTEGRACIÓN CON EL FUTURO STT/TTS Y FRONTEND

- **STT (Whisper):** ya previsto en el stack. Corre SIEMPRE (incluso en hit) porque
  el usuario habla. Su salida (texto) es la entrada al caché.
- **TTS:** modelo elegido = OpenAI **tts-1** (NO ElevenLabs — descartado por el
  usuario, rompe el margen). tts-1 = $15/1M chars, voz natural suficiente,
  soporta español. Se invoca UNA vez por MISS, nunca en HIT.
- **Formato de respuesta ya es TTS-friendly:** el fix de respuesta concisa (ver §6)
  dejó frases cortas, una idea por línea, sin símbolos raros. No hay que rehacer el
  prompt para voz. La línea FUENTE y la [Nota] pueden leerse o no por voz — decisión
  de UX del frontend, pero el TEXTO en pantalla SIEMPRE las muestra.
- **Streaming (Palanca 1, diferida):** queda pendiente decidir flujo
  generar→verificar→TTS-por-frases. El caché es ortogonal: un hit no necesita
  streaming porque ya tiene el MP3 completo listo.

---

## 5. RIESGOS / PITFALLS

- **Falso hit semántico** = el riesgo #1. Calibrar umbral con la suite GEN antes de
  confiar. Mejor pecar de MISS.
- **Tamaño del caché de audio:** los MP3 pesan. Definir política de almacenamiento
  (¿blob en disco/objeto S3 con ruta en DB? ¿TTL? ¿LRU por jurisdicción?).
- **Costo de calentar:** el primer ~1000 queries/reglamento se pagan a precio MISS.
  Es esperado y ya está en el modelo. No es un bug, es el CAC del caché.
- **Coherencia con el blindaje:** cualquier cambio en reglas_caso.json o en los
  verificadores debería invalidar entradas afectadas (su veredicto pudo cambiar).

---

## 6. ESTADO ACTUAL (lo ya hecho en esta sesión, NO rehacer)

- **FIX RESPUESTA CONCISA — APLICADO** en `search.py` (SYSTEM_PROMPT, bloque de
  formato ~líneas 911-935). Cambió de "máximo 4 líneas" (verboso) a "concisión sin
  pérdida": una idea por línea, sin preámbulos, PERO con todos los elementos
  decisivos obligatorios (veredicto, comparación numérica, monto, remisión, FUENTE).
  `max_tokens` se quedó en **400** a propósito (red anti-truncamiento; bajarlo NO
  ahorra dinero porque solo se cobra lo generado, y arriesga cortar la respuesta).
  Validado E2E con el query "sin licencia + placas foráneas": 889 chars (~222 tok),
  respuesta completa y correcta. Driver de validación: `_e2e_un_query.py`.
- **NO se ha tocado** nada de STT/TTS/caché todavía. Eso es el trabajo de Sonnet.
- Archivos de tooling creados (borrables, no son core): `_sim_unit_economics.py`,
  `_e2e_un_query.py`, `_diag_latencia.py`.

---

## 7. REGLAS DE TRABAJO DEL USUARIO (CRÍTICAS)

- **NUNCA tocar archivos .py del core sin aprobación EXPLÍCITA.** Presentar
  propuesta con impacto + riesgos, esperar el OK. Esta regla es dura.
- **Odia el over-análisis y los parches palabra-por-palabra.** Proponer arquitectura
  GLOBAL, no micro-fixes.
- **Costo importa en dos presupuestos:** (A) tokens de desarrollo del agente =
  ESCASOS, no quemar; (B) costo/query en la app = importa para unit economics.
  Prioridad: app perfecta (cero alucinación + recall) > costo/query > ahorro dev.
- **Validar barato:** cambios deterministas se prueban OFFLINE ($0). Suite GEN
  completa (~$2) SOLO antes de cerrar commit, avisando el costo. Un E2E suelto ≈ 2-5¢.
- Salida en **español**.

---

## 8. PRÓXIMO PASO INMEDIATO PARA SONNET

El usuario quiere, después del caché: integrar la app con el **frontend** y evaluar
una **versión corriendo localmente para conseguir inversión**. Orden sugerido:
1. Diseñar el esquema de almacenamiento del caché (DB + audio) y el punto de
   inserción wrapper antes del router. PRESENTAR PROPUESTA, esperar OK.
2. Calibrar umbral de similitud contra eval_generacion.jsonl.
3. Integrar STT (Whisper) y TTS (tts-1) como capa de I/O.
4. Frontend + demo local para inversión.

**Antes de escribir una línea de código del caché, presentar la propuesta de
arquitectura completa y esperar aprobación explícita del usuario.**
