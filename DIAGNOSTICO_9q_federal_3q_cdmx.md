# DIAGNÓSTICO — 9 querys CARRETERAS-FEDERAL + 3 CDMX (1ª corrida real federal)

Fecha: 16-jun-2026. Costo de este diagnóstico: **$0** (solo lectura de código + 1 grep a la
fuente federal; NINGÚN eval pagado, NINGÚN Sonnet). NO re-derivar: este archivo es la fuente de verdad.

## SÍNTOMA REPORTADO
- 9 querys del Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal:
  **6 bloqueadas por guardrail**, **1 sin encontrar el monto** (Q8 cubre asientos), 2 OK.
- 3 querys CDMX: pasaron; el "asesor externo" alega omisiones.

## REGLA DE ORO APLICADA: no creerle al asesor
Verifiqué cada golden answer del asesor contra la fuente real `07-index/CARRETERAS-FEDERAL/fuente_norm.txt`:
- Q1 volante Art.95 / Q3 diésel Art.73 100-150 / Q6 arena Art.75 30-60 + Art.65 10-15 / Q7 orinar
  Art.94 5-10: **el asesor acierta y coincide con la fuente.**
- **Q9 federal (claxon en manifestación): el asesor se EQUIVOCA / es menos preciso.** Cita Art.45
  (dispositivos acústicos) + Art.53. El modelo citó **Art.100** ("usar innecesariamente la bocina",
  fuente línea 1474) — que es el artículo on-point y trae su sanción co-localizada. El modelo está mejor.
- CDMX Q10/Q11/Q12: las respuestas del modelo COINCIDEN con el golden. Las "omisiones" que alega el
  asesor en CDMX son **infundadas**. (Único defecto real CDMX: Q12 inventó conversión a pesos
  "~$535, 749, $1,070" que NO está en el reglamento — fuga de grounding menor, ver Familia C.)

## CAUSA RAÍZ — DOS FAMILIAS DE FALLA (ambas son CALIBRACIÓN-A-CDMX, no errores de recuperación de artículo)

### FAMILIA A — Guardrail anti-excepción dispara FALSO POSITIVO en infracciones federales "solo multa"
Afecta: **Q1 (volante), Q2 (bultos), Q4 (grúa+perro)** — las 3 bloqueadas con razón
"afirma una excepcion/exencion sin respaldo textual… (posible alucinacion de salvedad)".

Mecánica exacta (search.py):
- `_PAT_EXENCION_RESPUESTA` (líneas 159-168) marca como "exención inventada" CUALQUIER aseveración de
  que una consecuencia NO aplica, incluyendo **"no se remite" / "no va al corralón" / "no procede
  remisión"** (líneas 160-162, 166).
- El guardrail (línea 3772) bloquea si esa frase aparece en la respuesta Y el CONTEXTO no contiene
  lenguaje literal de exención (`_PAT_EXENCION_CONTEXTO`, líneas 170-173: salvo/excepto/exento/"para
  evitar"/"a menos que").
- PROBLEMA: las infracciones del Art.95 federal (volante, bultos, animales) son **solo multa, sin
  remisión**. La respuesta CORRECTA dice naturalmente "solo multa, no hay corralón". Eso matchea
  `_PAT_EXENCION_RESPUESTA`. Y el texto legal federal de esas conductas **no usa** "salvo/excepto/
  exento" → `_PAT_EXENCION_CONTEXTO` no matchea → **BLOQUEO de una respuesta correcta.**
- Por qué Q7 (orinar) y Q9 (claxon) SÍ pasaron con el mismo tipo de frase:
  - Q7 dijo "no **hay** remisión" — fraseo que NO está en el regex de respuesta → no dispara.
  - Q9 (claxon): el texto del Art.100 contiene **"para evitar"** (la bocina se permite para evitar un
    hecho de tránsito) → `_PAT_EXENCION_CONTEXTO` matchea → no bloquea.
  Es decir: el guardrail solo "perdona" por accidente de fraseo/corpus, no por lógica. Por eso es
  inconsistente y bloquea correctas.
- Agravante estructural: `07-index/CARRETERAS-FEDERAL/mapa_reglamento.json` tiene
  **`remision_enumeracion` VACÍA** (curado pendiente). Por eso `verificador_grounding` NO puede
  validar/exonerar afirmaciones de remisión en federal (su Patrón 5/6 requiere la lista taxativa del
  Art.67). Queda solo el guardrail de texto romo como árbitro → bloquea por defecto.

### FAMILIA B — Verificación de montos rechaza montos CORRECTOS por mismatch de formato "N-M" vs "N a M"
Afecta: **Q3 (diésel), Q6 (arena)** bloqueadas, y es la misma causa del **Q8 (cubre asientos, "no
especifica monto")**.

Evidencia (consistente en las 3): el modelo escribe los rangos con **guion** mientras la fuente usa
**"a"**:
- Q3: respuesta "multa de **100-150** veces" vs fuente "Multa de **100 a 150** veces" (línea 1233).
- Q6: respuesta "**30-60** veces, **10-15** veces" vs fuente "**30 a 60** veces" (1248) y "**10 a 15**
  veces" (1184).
El montos/grounding judge (self-check en `validar_groundedness` / verificador de montos) no equipara
"100-150" con "100 a 150" → concluye "el monto NO aparece en el contexto" → bloquea una cita correcta.
En Q8 el modelo directamente no halló el monto co-localizado y prefirió omitirlo ("no especifica monto").

NOTA estructural secundaria a confirmar barato en la sesión de fix: el segundo salto dirigido a la
línea de sanción (FIX #1 histórico) vive en la ruta HÍBRIDA; la ruta VIVA es ROUTER. Si la sanción
quedó en otro chunk que el de la prohibición, el router no la trae. En federal Art.73/75/65 la sanción
está a ~6-8 líneas del encabezado (probablemente mismo chunk) → la hipótesis #1 (mismatch "N-M"/"N a M")
explica los 3 casos sin re-chunkear. Verificar primero la normalización antes de tocar recuperación.

### FAMILIA C — CDMX (menor, NO bloquea)
Q12 inventó conversión a pesos de la UMA ("~$535, 749, $1,070") que no está en la fuente. Fuga de
grounding numérico que el guardrail no caza. Fix global: prohibir en SYSTEM_PROMPT convertir UMA/cuota
a pesos salvo que el monto en pesos esté literal en el contexto. Baja prioridad.

## VEREDICTO
Ninguna falla es de recuperación del artículo (el modelo cita el artículo CORRECTO en todos los casos).
Las 6 "guardrail" + 1 "monto faltante" son **dos bugs de calibración del guardrail/verificador heredados
de CDMX que no contemplan (A) infracciones solo-multa sin remisión y (B) el formato "N a M" de montos
federal**. El asesor externo acierta en montos pero **se equivoca en Q9** y **exagera omisiones en CDMX**.
