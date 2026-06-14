# HANDOFF — DIAGNOSTICO 15 QUERYS (run Streamlit Jun-2026) + PLAN POR BLOQUES

> Estado: **DIAGNOSTICO HECHO Y VERIFICADO CONTRA EL REGLAMENTO REAL. COSTO $0**
> (solo grep + lectura de `02-consolidate/output/clean/md/reglamento-de-transito-cdmx.md`,
> CERO llamadas a la API). Este handoff ES la fuente de verdad del diagnostico.
> Si reabres el tema: LEE Y APLICA, no re-derives (re-derivar en Opus quema el credito).
> Presupuesto al cerrar este bloque: ~$14.88 intacto.
>
> ANTECEDENTE VIGENTE: `HANDOFF_fix1_suficiencia_fix2_anti_excepcion.md` (FIX #1 gate de
> linea-de-sancion en `evaluar_contexto_local`; FIX #2 anti-excepcion en `validar_groundedness`).
> RUTA EN VIVO = ROUTER (`router/retriever_router.py::buscar_con_router`), NO el hibrido.
> Chokepoints COMPARTIDOS (protegen la ruta viva): `validar_groundedness`, `generar_respuesta`,
> verificador_caso/grounding. `evaluar_contexto_local` SOLO lo llama el hibrido.

---

## 0. METODO DEL DIAGNOSTICO
Se contrastaron los 15 logs de Streamlit (pegados por el usuario) contra el TEXTO REAL del
reglamento. NO se creyo al asesor a ciegas. Veredicto: el asesor acerto en los 15 (sola
imprecision menor en Q3, ver abajo). El que fallo fue el sistema. Lineas citadas = archivo
`02-consolidate/output/clean/md/reglamento-de-transito-cdmx.md`.

## 1. VEREDICTO POR QUERY (modelo vs reglamento)

BIEN (6): Q5 (Art 43 VII vidrios), Q6 (Art 19 I niño<12), Q10 (grua no-emergencia Art 10 VI/13),
Q12 (Art 10 VI + Art 7 III), Q13 (Art 21 IV filtrado), Q14 (Art 10 IX glorieta).

FALLAS (9) agrupadas por CAUSA RAIZ:

### PATRON C — ERROR DE CORRALON (Q11 doble fila, Q15 banqueta amarilla). TOP PRIORIDAD.
- Modelo dijo "No procede remision: no esta en la lista del Art 67". **FALSO.**
- Reglamento (linea 2623-2624): `Art 67 Frac II` lista las fracciones del Art 30:
  **I, II, III, V, VI, VIII, IX, X, XI, XII, XIV b)/c), XV, XVI, XIX** (cond: conductor no a
  bordo o se niega a retirar). Por tanto:
  - Q11 doble fila = Art 30 **XII** -> ESTA en la lista -> corralon SI procede.
  - Q15 amarillo  = Art 30 **V**   -> ESTA en la lista -> corralon SI procede.
- FIX #2 NO lo cazo: el contexto traia lenguaje de exencion generico ("salvo/siempre y cuando"
  del propio Art 67) que satisface `_PAT_EXENCION_CONTEXTO` aunque NO respalde la afirmacion
  "no corralon". => FIX #2 tiene punto ciego: aprueba si HAY exencion en contexto, sin verificar
  que respalde ESA asercion.
- Es una alucinacion de exencion NEGATIVA, determinista y GLOBAL. Mata Q11+Q15 y blinda a futuro.

### PATRON A — GUARDRAIL BLOQUEO RESPUESTAS CORRECTAS (Q1 perrito, Q2 vuelta-U, Q4 patineta).
Esto es el "encontro el articulo pero no dio el texto" que reporto el usuario.
- Q1: modelo CITO BIEN `Art 38 II c` (sostener animales entre brazos/piernas; sancion 10/15/20
  UMA +3 lic +1 matricula, lineas 1727 y 1748-1750). Pero RETRIEVAL no trajo el chunk de ese
  inciso -> `validar_groundedness` bloqueo respuesta correcta. CAUSA = retrieval miss del inciso.
- Q2: `Art 11 VIII` (vuelta U cerca de curva, 20/25/30 +3, linea 811-815) SI estaba en contexto
  (`contexto tiene ['10','11','13','29','51','52']`) pero el extractor devolvio `articulos
  citados []` -> bloqueo. CAUSA = generacion/parseo de citas: el modelo no emitio "Art. 11"
  parseable, o el regex de citas fallo. NO es retrieval.
- Q4: `Art 38 I d` (no-motorizados/monopatin: no celular -> AMONESTACION VERBAL, no multa;
  lineas 1716-1723). La amonestacion SI esta respaldada en contexto, pero se bloqueo. CAUSA =
  probable falso positivo del anti-excepcion / verificador de cita.

### PATRON D — ALUCINACION DE EXCEPCION (Q8 VEMEPE remolque). GRAVE.
- Modelo aplico `Art 12 Frac III` (excepcion general "peligro") y concluyo "no infraccion".
  **FALSO.** `Art 12 Frac IV` (lineas 902-903): "Tratandose de VEMEPE, queda prohibido remolcar
  o empujar otros vehiculos no motorizados y motorizados...". Debia saltar a Frac IV.
- FIX #2 no lo cazo porque Art 12 tiene "excepto cuando" (linea 885) en contexto.

### PATRON E — RESPUESTA INCOMPLETA / MULTI-SALTO (Q9 dueño 35d, Q7 camion fotomulta).
- Q9: omitio el PARRAFO FINAL del `Art 50` (lineas 2151-2154): si el infractor NO es el
  propietario y el conductor no cumplio la sancion en 30 dias, el propietario paga **60 UMA**
  para que le entreguen la unidad. Modelo dio respuesta generica (arrastre/almacenaje). El chunk
  del parrafo final probablemente no llego o no se sintetizo (uso 15,540 tok de entrada).
- Q7: FIX #2 bloqueo el caso complejo (zona escolar 20km/h + >40% exceso + fotomulta -> puntos a
  matricula). Posible bloqueo correcto (retrieval no trajo el parrafo especial del Art 9) o falso
  positivo. Verificar que llegaron los parrafos penultimo/final del Art 9.

### PATRON B — FRACCION EQUIVOCADA (Q3 banqueta).
- Articulo correcto (30) pero cito `Frac VIII`; es `Frac I` (linea 1316: "Sobre vias peatonales,
  especialmente banquetas"; 10/15/20 +3 puntos). El modelo admitio "fraccion no especificada en
  contexto" -> retrieval no trajo el chunk de la Frac I. Corralon: Art 67 II SI incluye Frac I ->
  corralon procede (conclusion del modelo correcta, fraccion mal). Imprecision del ASESOR: dijo
  "penultimo parrafo Art 30 ordena grua"; la autoridad real del corralon es Art 67 Frac II.

## 2. MARCADOR
6 bien · 3 bloqueos de respuesta correcta (Q1,Q2,Q4) · 1 bloqueo de caso dificil (Q7) ·
5 errores de fondo (Q3 fraccion, Q8 alucinacion, Q9 incompleto, Q11 corralon, Q15 corralon).

---

## 3. PLAN POR BLOQUES (ejecutar de a uno; cerrar cada bloque con su propio handoff "no re-revisar")

### BLOQUE 1 — DETERMINISTA, $0 DE CODIGO, MAXIMA PALANCA
1. **Fix Patron C (corralon)**: tabla de referencia cruzada determinista Art67-Frac II <-> Art30
   = {I,II,III,V,VI,VIII,IX,X,XI,XII,XIV b/c,XV,XVI,XIX}. Cuando la respuesta afirme "no procede
   remision/corralon" para una infraccion de Art 30 cuya fraccion ESTA en ese set -> FLAG/corregir.
   Tambien cubrir Art 67 Frac IV (Art 44/45), VI (Arts 50/51/52), III Bis (Art 21 II/III, Art 37,
   Art 38 III c/e). Vive como verificador determinista en el chokepoint COMPARTIDO. Mata Q11+Q15.
2. **Investigar Q2**: por que el extractor de citas devolvio `[]` con Art 11 en contexto.
   Revisar el regex/funcion de extraccion de articulos citados y el prompt del generador.
   NO aplicar fix de core sin aprobacion: presentar impacto+riesgo primero.

### BLOQUE 2 — AJUSTE DE GUARDRAILS, $0
- Q1: retrieval del chunk de inciso (Art 38-II-c) — granularidad de chunk o estrictez del verificador.
- Q4: falso positivo anti-excepcion sobre "amonestacion verbal" (respaldada).
- Q7: bloqueo del caso complejo (verificar parrafos especiales Art 9 en contexto).

### BLOQUE 3 — SEMANTICO / RETRIEVAL PROFUNDO (lo mas caro; puede requerir 1 probe pagado)
- Q8: VEMEPE — forzar salto a Art 12 Frac IV (regla especifica gana a excepcion general).
- Q9: traer/sintetizar parrafo final Art 50 (60 UMA propietario).
- Q3: granularidad de fraccion (traer chunk de la fraccion correcta del Art 30).

---

## 4. REGLAS DE EJECUCION (recordatorio para la proxima sesion)
- NO cambiar core `.py` sin aprobacion: presentar impacto+riesgo, esperar OK.
- Aplicar codigo = $0; solo evals/Sonnet cuestan. Usar probes $0 antes de cualquier eval pagado.
- Al cerrar cada bloque, escribir HANDOFF_<bloque>.md con la regla "no re-revisar lo anterior".
- Limpieza de search.py (4182 lineas) sigue EN ESPERA por decision del usuario.
- Lineas de reglamento verificadas (para no re-buscar): Art9=583, Art11=759 (U=811), Art12=884
  (VEMEPE IV=902), Art30=1315 (I=1316,V=1337,XII=1384), Art38=1709 (II c=1727, sancion=1748),
  Art50=2130 (parrafo 60UMA=2151), Art67=2616 (Frac II lista=2623).
