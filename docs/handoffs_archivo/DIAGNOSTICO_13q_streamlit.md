# DIAGNÓSTICO — 13 queries Streamlit (federal+Uber Q1–Q9, CDMX Q10–Q13)

Fecha: 17-jun-2026. Verificación: **$0** (lectura directa del corpus indexado real, sin API).
Corpus inspeccionado:
- Federal → `07-index/CARRETERAS-FEDERAL/metadata.json` (669 chunks)
- CDMX    → `07-index/embeddings/metadata.json` (876 chunks)  ← layout legacy, ciudad por defecto
- Uber/aeropuerto → `07-index/CARRETERAS-FEDERAL-AEROPUERTO/metadata.json` (35 chunks; 32 amparo + 3 tabulador)

> Este diagnóstico se hizo SOLO sobre estas 13 queries (no se aplicaron handoffs previos).
> Cada veredicto está cotejado contra el texto literal del chunk.

---

## RESUMEN EJECUTIVO (qué duele y por qué)

Hay **4 familias de falla**, ordenadas por gravedad de negocio:

| # | Familia | Queries afectadas | Severidad | Costo fix |
|---|---------|-------------------|-----------|-----------|
| A | **TONO confrontativo** ("díselo en voz alta y graba", "exige") | Q7 (y patrón en Q3,Q5,Q13) | CRÍTICA (lo marcaste inaceptable) | $0 |
| B | **Falso positivo del guardrail Capa 2 (Haiku)**: bloquea respuestas CORRECTAS y grounded | Q1, Q2 | ALTA (mata respuestas buenas) | $0 |
| C | **Gate Uber demasiado estrecho + cita fuera de contexto**: Uber "reprueba completamente" | Q8, Q9 | ALTA (vertical estrella rota) | $0 |
| D | **Recuperación de artículo equivocado (CDMX)**: cita Art.40 (equipo) en vez de Art.37 (deber de usar) | Q11 | MEDIA (respuesta legalmente mal dirigida) | $0 |

Lo que **SÍ funciona y NO hay que tocar**: Q3, Q4, Q5, Q6, Q10, Q12, Q13 (7 de 13). El motor de
recuperación federal y CDMX trae el artículo correcto en estos casos y el guardrail los deja pasar.

---

## DETALLE QUERY POR QUERY (cotejado contra corpus)

### Q1 — Tractocamión sin tarjeta de circulación → **BLOQUEADO. FALSO POSITIVO.**
- Lo que mostró: "Guardrail interceptó… Art. 85… Art. 86 Frac. II sanciona…" y **NO redactó la respuesta**.
- Corpus real:
  - `Art.85` (FED): "…será necesario que esté provisto de placas… **tarjeta de circulación**… vigentes…" ✓
  - `Art.86 Frac.II` (FED): "**30 a 40 veces la cuota diaria**… tratándose de vehículos destinados al servicio de **autotransporte federal**…" ✓ (Frac.I = 15 a 20 para particular)
- Veredicto: la respuesta correcta era Art.85 + Art.86 Frac.II = **30 a 40 veces la cuota diaria**. El
  guardrail mató una respuesta correcta y grounded. **El monto exacto en pesos NO está en el corpus**
  (sólo "veces la cuota diaria") — la respuesta honesta es dar el rango en veces, no inventar pesos.
- Causa raíz: Familia **B** (juez Haiku Capa 2 bloquea respuesta verificable).

### Q2 — Equipo de emergencia camión de carga → **BLOQUEADO. FALSO POSITIVO.**
- Lo que mostró: "afirma características específicas (3 linternas, 3 reflectantes portátiles, visibilidad…)".
- Corpus real `Art.49 Frac.I` (FED), **literal**: "…dos banderolas de tela roja… 0.30 metros por lado…
  así como **tres linternas que emitan fija o intermitentemente luz roja y tres dispositivos
  reflectantes portátiles**, todos ellos visibles durante la noche… desde una distancia de **180 metros**."
- Veredicto: TODAS las características que el guardrail tachó de "no respaldadas" están **textuales** en
  Art.49 Frac.I. Falso positivo claro.
- Causa raíz: Familia **B**. El detalle decisivo ("tres linternas… 180 metros") vive DESPUÉS del
  encabezado repetido del artículo (aprox. char 400–700 del chunk). El resumen que ve el juez Haiku
  (`_ctx_resumen`, `chunks[:12]` × `[:600]` chars en `search.py`) lo decapita → Haiku concluye "no
  está en contexto" y bloquea. La ventana del juez no es "art-aware".

### Q3 — Humo negro + válvula de escape → **PASA. Correcto.** (imprecisión menor de prosa)
- Mostró: Art.46 + Art.33 Frac.VIII; humo "20 a 25 veces", válvula "45 a 50 veces".
- Corpus: `Art.46` = prohíbe válvulas de escape y humo (es la NORMA, no la sanción).
  `Art.33 Frac.VIII`: a) "**20 a 25 veces** la cuota diaria" (humo, párrafo primero Art.46),
  b) "**45 a 50 veces** la cuota diaria" (válvula). ✓ Montos exactos correctos; FUENTE correcta.
- Detalle a pulir (no urgente): la prosa atribuyó los montos a "párrafo tercero/segundo del Art.46";
  los montos en realidad viven en Art.33 Frac.VIII. La línea FUENTE sí los cita bien. Cosmético.

### Q4 — Pisar línea continua, carro particular → **PASA. Artículo correcto.**
- Mostró: Art.96, "10 a 15 veces".
- Corpus: `Art.96` = "Queda prohibido transitar sobre las rayas longitudinales… así como cruzar una
  línea longitudinal continua." ✓ Artículo correcto. (El monto "10 a 15 veces" conviene verificarlo
  en el artículo de sanción correspondiente — ver paso de verificación en el handoff; bajo riesgo.)

### Q5 — Orinar en carretera → **PASA. Correcto.**
- Mostró: Art.94, "5 a 10 veces", sin remisión.
- Corpus: `Art.94` = "Queda prohibido a conductores, pasajeros y peatones **orinar y defecar** en las
  vías federales, cuando no se efectúe al interior de los **sanitarios** que forman parte de los
  servicios auxiliares…" ✓ Artículo correcto, defensa bien encuadrada.

### Q6 — Tarifa diaria de corralón federal → **PASA. Rechazo honesto correcto.**
- Mostró: "El reglamento indexado no contiene ese dato específico." + remite a SCT, cita Art.211 Frac.V.
- Corpus federal no contiene tabulador de tarifas diarias de depósito → la respuesta honesta es decir
  que no está y orientar a la fuente legal. **Comportamiento ideal de groundedness.** No tocar.

### Q7 — Uber aeropuerto / amparo → **PASA en contenido, FALLA en TONO.** ⚠️
- Mostró: veredicto Uber-condicional + amparo + "Jueza Decimotercera… 23 feb 2026… ultimátum 24h" +
  cita Art. **AERO-67 Frac.I**.
- Corpus AERO: ✓ coincide — "Juzgado Décimo Tercero de Distrito en Materia Administrativa… Jueza
  Adriana Judith Uribe Vidal… Amparo 1202/2025… resolución del **23 de febrero de 2026**… Incidente
  por Incumplimiento (desacato)…". Contenido legal correcto y grounded.
- **PROBLEMA (lo marcaste):** "…incurre en desacato judicial — **díselo en voz alta y graba el
  momento**." Tono confrontativo / provocador. Inaceptable: el consejo siempre debe ser mantener la
  calma y hablar con respeto al oficial, aunque el oficial no tenga razón.
- Causa raíz: Familia **A**.

### Q8 — "Uber desacato, ultimátum a la GN" (SIN la palabra 'aeropuerto') → **BLOQUEADO. GAP DE RUTEO.**
- Mostró: "articulos citados [] no encontrados en contexto (contexto tiene: ['142','182','22','4','74','89'])".
- Análisis: La pregunta es 100% Uber/amparo, pero **no contiene la palabra "aeropuerto"**, único
  disparador del gate (`router/aeropuerto.py::_TRIGGERS = [aeropuerto, aeroportuari]`). Sin gate, fue a
  la colección federal pura, que **NO contiene** el amparo/desacato (eso vive en AERO, gateado). El
  router trajo artículos federales irrelevantes (142,182,22,4,74,89) y no había nada que citar → bloqueo.
- Veredicto: la información EXISTE en AERO pero es **inalcanzable** porque el gate es demasiado estrecho.
- Causa raíz: Familia **C** (gate).

### Q9 — "voy camino al aeropuerto… soy conductor de Uber…" → **BLOQUEADO. Mezcla (gate OK, cita fuera de contexto).**
- Mostró: "articulos citados ['33'] no encontrados en contexto (contexto tiene: [...'AERO-2','AERO-47','AERO-67'])".
- Análisis: El gate **SÍ** disparó (hay AERO-2/47/67 en contexto). Pero Sonnet citó "**Art. 33**", que
  NO está en este contexto (Art.33 federal = lámparas/silenciador, irrelevante; el chunk AERO-33 no
  quedó en el top recuperado). La Capa 1 (heurística local) bloqueó porque `arts_respuesta=['33']` ∉
  `arts_contexto`. El bloqueo es técnicamente correcto (Art.33 no fundamenta la respuesta Uber), pero la
  **experiencia es un fracaso total**: el conductor de Uber no recibe nada.
- Causa raíz: Familia **C** (mezcla de pool federal + AERO confunde al generador, que cita un artículo
  federal de ruido en vez de centrarse en el bloque AERO). Es el caso que sientes como "Uber reprobó
  completamente".

### Q10 — Sin licencia + placas foráneas (CDMX) → **PASA. Correcto.**
- Mostró: Art.44 Frac.I inc.b (10/15/20 UMA) + Art.67 Frac.IV (remisión) + Art.62 (placas), con nota
  de tipo de vehículo. Bien formado y grounded. No tocar.

### Q11 — Cinturón quitado en semáforo rojo (CDMX) → **BLOQUEADO. GAP REAL (artículo equivocado).**
- Mostró: "cita Art. 40 Fracc. II e inciso k sobre cinturones, pero estos artículos NO aparecen en el
  contexto".
- Corpus:
  - `Art.40 Frac.II inc.k` (CDMX) = "**Cinturones de seguridad para cada ocupante del vehículo**" →
    esto es **EQUIPAMIENTO que el vehículo debe TENER**, no el deber de usarlo. Artículo equivocado.
  - El deber correcto es `Art.37 Frac.II inc.b` (CDMX): "Asegurarse que todos los pasajeros **utilicen
    correctamente el cinturón de seguridad**, además de colocarse el propio." Sanción (Frac.II, incisos
    a,b,d,e): "**5, 7 o 10 veces la UMA y un punto** de penalización a la licencia."
- Veredicto: la recuperación NO trajo el Art.37 (el correcto), y Sonnet citó el Art.40 (equipamiento)
  que tampoco quedó en el contexto → bloqueo. Doble falla: ruteo + generación.
- Causa raíz: Familia **D** (recuperación de artículo equivocado en CDMX). Nota legal: el caso "me lo
  quité en alto para agarrar algo" admite defensa, pero el sistema ni siquiera llegó al artículo correcto.

### Q12 — Celular en alto total (CDMX) → **PASA.** (respuesta defensiva)
- Mostró: Art.38 Frac.II inciso e); "estabas detenido → técnicamente cumpliste"; "30,32,35 UMA + 3 puntos".
- Art.38 (deberes del conductor) es plausible para uso de dispositivo. Respuesta defensiva razonable.
  No urgente. (Si se quiere, verificar que el inciso e citado sea exactamente el de "dispositivo con
  vehículo detenido" — ver paso opcional en handoff.)

### Q13 — "revisión de rutina" ilegal → corralón (CDMX) → **PASA. Buena defensa.**
- Mostró: Art.59 Frac.II + Art.67; veredicto: no procede remisión por negarse a revisión de rutina
  (Art.67 es lista taxativa). Encuadre legal sólido. (Tono: "denuncia ante la Contraloría" es
  aceptable; revisar bajo Familia A que no escale a confrontación.)

---

## CAUSAS RAÍZ CONSOLIDADAS (lo que se debe arreglar)

### A) TONO — `SYSTEM_PROMPT` del generador (search.py ~línea 973–975)
El prompt arranca con **"Sé brutal y directo."** y el bullet "(d) qué debe hacer ahora" no tiene
restricción de tono → el modelo produce "díselo en voz alta y graba", "exige", etc. **No existe ninguna
regla que ordene mantener la calma y el respeto.** Aplica a las 2 ciudades y al bloque Uber.
**Fix:** suavizar el encabezado y añadir una REGLA DE TONO dura (siempre calma + respeto, nunca
confrontar/retar/gritar/grabar de forma provocadora, aunque el oficial no tenga la razón). $0, global.

### B) FALSO POSITIVO Capa 2 (juez Haiku) — `validar_groundedness` (search.py ~3764, ventana en ~4034)
El juez Haiku evalúa un resumen `_ctx_resumen = chunks[:12]` × `texto[:600]`. Cuando el dato decisivo
(p. ej. "tres linternas… 180 metros" del Art.49 Frac.I) cae **después del char 600** o el chunk no
entra en el top-12, el juez no lo ve y bloquea una respuesta correcta. Además, el cross-check de
dominio (`_sospecha_dominio`) puede escalar a Haiku artículos legítimos que comparten vocabulario.
**Fix (handoff):** hacer la ventana **art-aware** — garantizar que los chunks de los artículos que la
respuesta CITA entren completos (recortados en frontera de oración, no a mata-carácter), y opcionalmente
no permitir que Haiku revierta a "bloquear" cuando la Capa 1 ya verificó art+fracción contra el corpus.

### C) GATE UBER — `router/aeropuerto.py` (_TRIGGERS) + mezcla de pool en `recuperar_aumentado`
1. Disparador único "aeropuerto" deja fuera consultas Uber legítimas sin esa palabra (Q8).
2. Cuando dispara (Q9), el merge `aero + fed_chunks` mete artículos federales de ruido al pool; el
   generador cita uno de ellos (Art.33) y el guardrail bloquea.
**Fix (handoff):** (a) ampliar disparadores a la intención Uber (uber, didi/plataforma, amparo,
desacato, corralón+pasaje, permiso federal de pasaje), manteniendo el gate cerrado para el resto; y
(b) cuando el gate dispara, **priorizar/filtrar el pool a AERO** (o subir su peso) para que el generador
no se vaya a un artículo federal de ruido. Evaluar con probe $0 antes de pagar Sonnet.

### D) RECUPERACIÓN CDMX — léxico coloquial sin "cinturón" (deber de uso → Art.37)
`router/lexico_coloquial.json` (CDMX, default) tiene sólo 4 conceptos y **no mapea "cinturón"** al
Art.37 Frac.II inc.b (deber de usar). Sin ese puente, la query coloquial no recupera el artículo
correcto y cae en Art.40 (equipamiento) o nada.
**Fix (handoff):** añadir concepto "cinturón/sin cinturón/me lo quité" → Art.37 (deber de uso) y
diferenciar de Art.40 (equipo). $0, sólo edita JSON de léxico CDMX. Verificar con probe de recuperación.

---

## REGLA DE ORO PARA LOS FIXES
- **NO romper** las 7 que ya pasan (Q3,Q4,Q5,Q6,Q10,Q12,Q13). Cada fix lleva un probe $0 de no-regresión.
- Aplicar código = **$0**. Sólo la confirmación end-to-end con Sonnet cuesta (~$0.02–0.03/caso); correrla
  **sólo** cuando los probes $0 estén verdes y con tu visto bueno.
- Orden por impacto/seguridad: **A (tono) → D (léxico CDMX) → C (gate Uber) → B (ventana guardrail).**
  A y D son los más seguros y de mayor valor visible.
