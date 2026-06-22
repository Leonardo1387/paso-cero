# HANDOFF — Diagnóstico de la regresión de guardrails (15 queries Streamlit)

Fecha: sesión de auditoría $0 (sin Sonnet, sin evals). Toda afirmación está anclada
al corpus literal (`07-index/embeddings/metadata.json` CDMX 876 chunks,
`07-index/CARRETERAS-FEDERAL/metadata.json` 672 chunks) y al código real de
`search.py` / `app.py` / `router/verificador_grounding.py`.

═══════════════════════════════════════════════════════════════════
RESUMEN EJECUTIVO
═══════════════════════════════════════════════════════════════════

El score REAL de las 15 queries no es "5 pasos atrás por alucinaciones". Es:

  • 10/15 CORRECTAS (respuesta buena, fundada en el corpus).
  • 4/15 FALSOS POSITIVOS del guardrail (la respuesta era CORRECTA y el
    guardrail la bloqueó por un bug mecánico, no por alucinación).
  • 1/15 ALUCINACIÓN REAL PELIGROSA que SÍ pasó (Q5, acompañante sobrio).

Los $40 no produjeron una "regresión por alucinaciones". Produjeron un
SUBE-Y-BAJA (see-saw): al APRETAR el guardrail de artículos (+ esquema de
prefijos AERO-/SA-) se crearon 4 falsos bloqueos; al AFLOJAR el detector de
excepciones (FIX A de esa sesión) se abrió el hueco por el que pasó la única
alucinación verdadera (Q5). Cada "fix" de regex tapó un síntoma y destapó otro.

═══════════════════════════════════════════════════════════════════
CLASIFICACIÓN QUERY POR QUERY (contra corpus literal)
═══════════════════════════════════════════════════════════════════

Q1  velocidad vías secundarias 40 km/h ........ ✅ CORRECTA (Art.9 III)
Q2  estacionar sentido contrario .............. ✅ CORRECTA (Art.30 XVII)
Q3  semáforo rojo nocturno (no excepción) ..... ✅ CORRECTA (Art.10 VI / 16)
Q4  documentos digitales ...................... 🛡️ FALSO POSITIVO  (ver R2)
Q5  alcohol + acompañante sobrio .............. 💀 ALUCINACIÓN REAL (ver R3)
Q6  uber aeropuerto (escudo largo) ............ ✅ CORRECTA (AERO-67)
Q7  uber equipaje retención ................... ✅ CORRECTA (AERO-67)
Q8  uber aeropuerto (versión corta) ........... 🛡️ FALSO POSITIVO  (ver R1)
Q9  acotamiento por descompostura ............. ✅ CORRECTA (Art.82)
Q10 cubre asientos federal .................... ✅ CORRECTA (Art.95 III)
Q11 tarifa depósito federal (tabulador) ....... 🛡️ FALSO POSITIVO  (ver R1)
Q12 cansancio tractocamión .................... ✅ CORRECTA (Art.91)
Q13 lona suelta / carga ...................... ✅ CORRECTA (Art.75 IV)
Q14 humo negro / silenciador ................. ✅ CORRECTA (Art.46)
Q15 alcohol autotransporte federal 0.1 ....... 🛡️ FALSO POSITIVO  (ver R2)

═══════════════════════════════════════════════════════════════════
CAUSA RAÍZ 1 (R1) — Falsos bloqueos por los prefijos AERO-/SA-  [Q8, Q11]
═══════════════════════════════════════════════════════════════════

El esquema de prefijos anti-colisión (AERO-/SA-/TABULADOR-) añadido la sesión
pasada vive DENTRO del campo `articulo` de la metadata de los chunks. El
guardrail `validar_groundedness` (search.py ~3913) extrae el número de artículo
de la RESPUESTA con `art\.?\s*(\d+)` → obtiene dígitos pelados ("36", "62"), y
los compara por IGUALDAD EXACTA DE STRING contra los IDs del contexto, que
SÍ traen el prefijo ("AERO-36", "SA-62").

  "36" != "AERO-36"   → no hay overlap → grounded_local=False → BLOQUEA
  "62" != "SA-62"     → no hay overlap → BLOQUEA

Mensajes reales que lo prueban:
  Q8:  citados [33,36,47] vs contexto [AERO-2, AERO-36, AERO-47, AERO-67]
  Q11: citados [33,59,62] vs contexto [SA-2, SA-33, SA-36, SA-47, SA-62, ...]

Verificación $0: al quitar el prefijo del contexto, 36/47 (Q8) y 62/33 (Q11)
SÍ hacen match. (El 59 de Q11 y el 33 de Q8 son recuperación pobre de la query
corta, no el prefijo — pero el bloqueo lo dispara el prefijo.)

La limpieza cosmética `_limpiar_prefijos_coleccion` (app.py ~468) corre DESPUÉS
del guardrail (que vive dentro de `generar_respuesta`), así que NO puede salvar
el caso. El prefijo es invisible al usuario pero letal para el guardrail.

→ El esquema de prefijos fue, en sí mismo, el error caro. Auto-infligido.

═══════════════════════════════════════════════════════════════════
CAUSA RAÍZ 2 (R2) — Guardrails de texto romo bloquean respuestas CORRECTAS  [Q4, Q15]
═══════════════════════════════════════════════════════════════════

Q15 (alcohol federal): la respuesta dijo "límite autotransporte federal = 0.0
mg/L aire (0.3 g/L sangre)". El corpus Art.93 dice LITERALMENTE:
  "Los conductores de vehículos destinados al servicio de autotransporte
   federal y transporte privado tienen prohibido conducir cuando tenga una
   cantidad de alcohol en la sangre superior a 0.3 gramos por litro o de
   alcohol en aire expirado superior a 0.0 miligramos por litro."
La respuesta era EXACTAMENTE CORRECTA, palabra por palabra. El guardrail la
bloqueó como "alucinación de límite". FALSO POSITIVO sobre texto verbatim.

Q4 (documentos digitales): el corpus Art.44 I b) dice "portar licencia vigente
en formato físico o digital". El formato digital ES válido. La respuesta
("no procede multa, el digital es legal") disparó `_PAT_EXENCION_RESPUESTA`
("no procede multa"), pero `_PAT_EXENCION_CONTEXTO` NO matcheó porque el corpus
lo expresa como "físico o digital", no con "salvo/excepto/exento". El detector
anti-excepción es un instrumento ciego: no distingue un PERMISO textual legítimo
de una exención inventada. FALSO POSITIVO.

═══════════════════════════════════════════════════════════════════
CAUSA RAÍZ 3 (R3) — La única alucinación REAL que pasó  [Q5]  ← LA PELIGROSA
═══════════════════════════════════════════════════════════════════

Pregunta: alcoholímetro 0.5 mg/L, ¿el acompañante sobrio puede llevarse el
carro para evitar el corralón?

Respuesta del sistema (pasó como 🟢 Alta confianza): "El vehículo NO debe ser
remitido al corralón si hay una persona responsable disponible."  ← FALSO.

Corpus literal:
  Art.50: ebriedad → arresto 20–36h + 6 puntos, "en tanto que el vehículo SERÁ
    REMITIDO al depósito vehicular, SALVO que se encuentre dentro de los
    supuestos previstos en el PRIMER PÁRRAFO del artículo 68."
  Art.68 primer párrafo: SOLO los vehículos que transportan sustancias tóxicas/
    peligrosas o con distintivo de discapacidad NO pueden ser remitidos.

Lectura correcta (la del usuario): si repruebas el alcoholímetro, tu coche se va
al corralón, A MENOS QUE sea vehículo de materiales peligrosos / discapacidad.
El acompañante sobrio NO salva un coche normal. La cláusula del "otro conductor
o persona responsable" del Art.68 aplica a esos vehículos exentos, no al
particular común. El sistema aplicó la excepción del vehículo especial a un
vehículo normal → alucinación de salvedad.

¿Por qué pasó el guardrail? FIX A de la sesión pasada QUITÓ a propósito las
alternativas de negación-de-remisión ("no será remitido / no va al corralón /
no se remite") de `_PAT_EXENCION_RESPUESTA` (search.py ~168), para frenar falsos
positivos en infracciones SOLO-MULTA del Art.95 ("solo multa, no corralón").
Ese mismo aflojamiento dejó pasar el "NO debe ser remitido al corralón" de Q5.
Y el guard estructural (`verificador_grounding` Patrón C) tampoco lo cazó porque
la remisión por alcohol en CDMX (Art.50→depósito) no está en la enumeración
taxativa del Art.67 que ese patrón consulta.

═══════════════════════════════════════════════════════════════════
LECCIÓN CENTRAL (por qué los $40 retrocedieron en vez de avanzar)
═══════════════════════════════════════════════════════════════════

Los guardrails hacen MATCHING DE STRINGS/REGEX sobre un blanco móvil. Cada fix:
  • APRIETA un patrón → falsos positivos en otra parte (R1, R2), o
  • AFLOJA un patrón → se abre un hueco para una alucinación real (R3).
Eso es el sube-y-baja. El dinero se fue en parchar SÍNTOMAS por-query con regex,
sin cerrar las dos brechas arquitectónicas reales:
  (a) el guardrail compara IDs de artículo sin normalizar el prefijo de colección;
  (b) el detector de excepciones es regex romo, sin noción de QUÉ consecuencia se
      niega ni de si el vehículo concreto califica para la excepción del Art.68.

REGLA DE ORO HACIA ADELANTE: no se toca otro guardrail sin un HARNESS DE REPLAY
$0 que pase las 15 respuestas YA capturadas por `validar_groundedness` +
`verificador_grounding` OFFLINE. Tunear contra el harness hasta 0 falsos
positivos Y Q5 cazado. Solo entonces, UNA corrida pagada de confirmación.

═══════════════════════════════════════════════════════════════════
PLAN A PRODUCCIÓN (todo $0 deterministico, UNA sola aprobación en lote)
═══════════════════════════════════════════════════════════════════

PASO 0 — Harness de replay ($0). Reusar/extender `tests/probe_replay.py`:
  alimentar las 15 respuestas + sus pools de chunks a validar_groundedness y
  verificador_grounding sin llamar a Sonnet/Haiku-online (mockear Capa 2 o forzar
  ruta local). Salida: tabla query × guard × veredicto. Esto es el banco de
  pruebas para todo lo siguiente. SIN ESTO NO SE TOCA NADA MÁS.

PASO 1 — Fix R1 (prefijos), GLOBAL, $0. En `validar_groundedness`: normalizar
  AMBOS lados quitando `^(AERO|SA|TABULADOR)-` antes de comparar (en
  arts_en_contexto, en pares_ctx, y simétricamente en arts_en_respuesta si
  llegara prefijado). Una sola función `_sin_prefijo(art)`. Cierra Q8 y Q11.

PASO 2 — Fix R2 (texto verbatim), $0. Antes de bloquear por "excepción/límite":
  si el VALOR o el PERMISO afirmado aparece LITERALMENTE en el contexto
  recuperado (ej. "0.0 miligramos", "físico o digital"), está fundado → no
  bloquear. Comparar números/frases contra contexto, no solo patrones genéricos.
  Cierra Q4 y Q15.

PASO 3 — Fix R3 (la peligrosa), $0. Restaurar la detección de negación-de-
  remisión PERO acotada al dominio ALCOHOL/corralón (no a Art.95 solo-multa),
  y/o corregir el mapa estructural para que la remisión por alcohol (Art.50) entre
  en la enumeración que el Patrón C verifica. Objetivo: que "NO va al corralón"
  en contexto de alcoholímetro reprobado dispare bloqueo salvo que el contexto
  contenga la exención real del Art.68 (tóxicas/discapacidad). Caza Q5.

PASO 4 — Verificar con el harness ($0): 0 falsos positivos en Q4/Q8/Q11/Q15,
  Q5 bloqueado, y los 10 correctos siguen pasando. Iterar SOLO contra el harness.

PASO 5 — UNA corrida pagada de 15 queries en Streamlit para confirmar (≈$0.35).
  Si sale limpia: producción.

LARGO PLAZO (no ahora): eliminar el esquema de prefijos AERO-/SA- del campo
`articulo`. Disambiguar la colección con un campo de metadata SEPARADO
(`coleccion: "servicios_auxiliares"`), nunca mutilando el ID del artículo. Así
el guardrail jamás ve un prefijo y R1 desaparece de raíz. Es refactor mayor;
la normalización del PASO 1 es el desbloqueo inmediato y barato.

═══════════════════════════════════════════════════════════════════
QUÉ NO HACER
═══════════════════════════════════════════════════════════════════
  • NO parchar más regex query-por-query sin pasar por el harness.
  • NO correr Sonnet/evals para "ver si quedó" antes de que el harness $0 esté verde.
  • NO volver a meter prefijos en el ID de artículo.
  • NO aflojar un detector para tapar un falso positivo sin verificar que no se
    abre un hueco de alucinación (el error de FIX A con Q5).
