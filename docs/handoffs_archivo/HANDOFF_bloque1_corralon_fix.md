# HANDOFF — BLOQUE 1 CERRADO (Patron C corralon + Q2 root cause) -> ARRANCAR BLOQUE 2

> Estado: **BLOQUE 1 HECHO Y VERIFICADO. COSTO $0** (solo lectura de fuente + patch + probes
> deterministas en venv, CERO llamadas a la API). Este handoff ES la fuente de verdad del bloque.
> Si reabres: **LEE Y APLICA, NO re-derives ni re-revises** (re-derivar en Opus quema el credito).
> NO re-revisar el diagnostico de 15 querys (ya esta en HANDOFF_diagnostico_15q_v2_bloques.md).
>
> ANTECEDENTES VIGENTES (no re-leer salvo necesidad puntual):
>   - HANDOFF_diagnostico_15q_v2_bloques.md  (diagnostico maestro, marcador 6 bien / 9 fallas)
>   - HANDOFF_fix1_suficiencia_fix2_anti_excepcion.md  (FIX #1 / FIX #2 previos)
> RUTA EN VIVO = ROUTER. Chokepoint COMPARTIDO real = `search.py::generar_respuesta` (linea ~3158),
> que llama a `router/verificador_caso.verificar_respuesta` (Capa A) Y
> `router/verificador_grounding.verificar_grounding` (Capa G) y fusiona sus correcciones en UNA
> regeneracion dirigida (1 Sonnet extra SOLO si hubo violacion). Ambas rutas (router+hibrido)
> pasan por aqui. `validar_groundedness` corre despues como guardrail final.

---

## 0. QUE SE HIZO EN BLOQUE 1 (2 tareas del plan)

### TAREA 1 — Fix Patron C (corralon mal NEGADO). Q11 doble fila + Q15 banqueta amarilla. HECHO.
**Hallazgo clave (ahorra trabajo):** la tabla de referencia cruzada Art67-FracII <-> Art30 YA EXISTIA.
  - Vive en `router/construir_mapa_reglamento.py::_REMISION_CURADA`, horneada en
    `router/mapa_reglamento.json` bajo `remision_enumeracion`. Anclada a la fuente (anclas literales
    que el build valida). Art30 = {I,II,III,V,VI,VIII,IX,X,XI,XII,XIV,XV,XVI,XIX} — coincide EXACTO
    con el diagnostico. (Art21 = {II,III}, NO incluye V — anti-regresion Q1 ya protegida.)
  - `verificador_grounding.verificar_grounding` YA consumia esa lista, pero SOLO en la direccion
    POSITIVA: violacion tipo 5 `remision_no_fundada` (afirma remision sin sustento). El **espejo**
    (Patron C: NEGAR remision para un (art,frac) que SI esta en la lista) **no existia** -> Q11/Q15
    pasaban silenciosos (probe baseline lo confirmo: ok=True, sin violacion).

**Fix aplicado (additivo, $0, GLOBAL) en `router/verificador_grounding.py`:**
  - Backup: `router/verificador_grounding.py.bak_bloque1`.
  - Nuevos helpers: `_RE_REMISION_NIEGA` (espejo conservador de `_RE_REMISION_AFIRMA`),
    `_RE_COND_CONDUCTOR_ABORDO` + `_cond_conductor_abordo` (excluye la negacion LEGITIMA del
    Art.67 Frac II: conductor a bordo que retira el vehiculo), `niega_remision`,
    `_remision_en_lista_estricta` (exige FRACCION EXPLICITA en lista; "Art.30" sin fraccion NO acusa).
  - Nueva **violacion tipo 6 `remision_indebidamente_negada`** tras la tipo 5. Dispara SOLO si:
    (a) niega remision fuerte, (b) NO invoca conductor-a-bordo, (c) NO afirma remision a la vez,
    (d) cita (art,frac) con fraccion explicita que SI esta en la lista taxativa. Emite correccion
    que ordena al generador corregir el veredicto (procede corralon en terminos del Art.67).
  - La correccion entra al mismo merge de `generar_respuesta` -> regeneracion dirigida. $0 salvo que
    haya violacion real (entonces 1 Sonnet extra, igual que las demas capas).

**Verificacion $0 (suite de 9 casos, ALL GREEN):**
  - Q11 (30-XII) y Q15 (30-V) y variante "art 67 no incluye" -> AHORA cazados (tipo 6).
  - Anti-regresion (NO disparan, correcto): Q21V (Frac V fuera de lista), conductor-a-bordo,
    Art.30 SIN fraccion, Art.38-I amonestacion (38-I no en lista).
  - Anti-regresion violacion 5 sigue viva (afirma Art.7 sin sustento -> remision_no_fundada).
  - Afirmacion FUNDADA (44-I) sigue PASA-OK.
  - `tests/blindaje_deterministic.py` -> BLINDAJE_RESULT: ALL_GREEN (sin regresion).

### TAREA 2 — Investigar Q2 (extractor de citas devolvio []). HECHO (solo investigacion, sin fix).
**Veredicto: el regex de citas NO es el culpable y NO es retrieval.** Es generacion/formato.
  - Regex en `validar_groundedness` (search.py ~3738): `(?:art(?:iculo)?\.?\s*)(\d+)`.
  - Probado contra 8 formas de la respuesta Q2 (Art 11 VIII). Parsea BIEN todas las citas
    bien formadas: "Art. 11", "Articulo 11", "Art.11", "Art 11", "articulo 11",
    "fraccion VIII del articulo 11". Solo devuelve [] cuando el GENERADOR:
      (E) escribe el numero sin prefijo "Art" (ej. "el 11"),
      (G) corta la linea FUENTE a la mitad ("FUENTE: Art." sin numero), o
      (H) usa ordinal deletreado ("articulo decimo primero").
  - => Q2 fue un fallo de cumplimiento de formato del LLM (no emitio "Art. 11" parseable en la
    FUENTE), no del retrieval ni del verificador. Pertenece a BLOQUE 2 (ajuste de guardrails/prompt).
    NO se toco core sin aprobacion: queda documentado como insumo del Bloque 2.

---

## 1. ESTADO DEL CODIGO AL CERRAR BLOQUE 1
- MODIFICADO: `router/verificador_grounding.py` (additivo; API publica intacta; backup .bak_bloque1).
- NO modificado: search.py, app.py, verificador_caso.py, mapa_reglamento.json, reglas_caso.json.
- Presupuesto: intacto ($0 gastado en este bloque).

---

## 2. BLOQUE 2 — AJUSTE DE GUARDRAILS, $0 (LO SIGUIENTE A EJECUTAR)

Objetivo: 3 sub-tareas, todas $0 de codigo. NO cambiar core .py sin aprobacion: presentar
impacto+riesgo y esperar OK. Usar probes $0 (regex/local, sin API) antes de cualquier eval pagado.

### Q1 — retrieval del chunk del INCISO (Art.38-II-c, "sostener animales").
- El modelo CITO BIEN Art.38 II c (10/15/20 UMA, lineas ~1727 y 1748-1750 del .md) pero el RETRIEVAL
  no trajo el chunk de ESE inciso -> `validar_groundedness` bloqueo una respuesta correcta.
- Linea de ataque: granularidad de chunk del inciso vs estrictez del verificador de par (art,frac).
  Revisar `validar_groundedness` CAPA 2 (`pares_resp` vs `pares_ctx`, search.py ~3824-3873) y si el
  inciso "c)" del Art.38 II queda como par (38, II) recuperable. Probe $0: cargar el index/chunks del
  Art.38 y ver si existe un chunk con (articulo=38, fraccion=II) cuyo texto contenga el inciso c).
- Posible fix barato: que el guardrail acepte (art,frac) cuando el ARTICULO+FRACCION estan en
  contexto aunque el inciso exacto no sea un chunk propio (no exigir granularidad de inciso).

### Q4 — falso positivo anti-excepcion sobre "amonestacion verbal" (Art.38 I d, monopatin/no-motorizado).
- El modelo dijo correctamente "amonestacion verbal" (no multa) para usar celular en vehiculo
  no-motorizado (Art.38 I d, lineas ~1716-1723). La amonestacion SI esta respaldada en contexto pero
  se BLOQUEO. Causa probable: falso positivo del anti-excepcion (`_PAT_EXENCION_RESPUESTA` en
  search.py ~159-168) o del verificador de cita. "no aplica la multa/sancion" matchea
  `_PAT_EXENCION_RESPUESTA` -> exige lenguaje de exencion en contexto que quiza no esta literal.
- Probe $0: correr `validar_groundedness`/`_PAT_EXENCION_RESPUESTA` contra la respuesta de amonestacion
  con el contexto real del Art.38 y ver si dispara. Si si: afinar el patron para NO tratar
  "amonestacion verbal en vez de multa" como exencion-corralon inventada (es una sancion MENOR
  legitima, no una salvedad). Mantener conservador (no abrir hueco a alucinaciones de exencion).

### Q7 — bloqueo del caso complejo (zona escolar 20km/h + >40% exceso + fotomulta -> puntos a matricula).
- FIX #2 / verificador bloqueo un caso multi-condicion. Puede ser bloqueo CORRECTO (retrieval no
  trajo el parrafo especial del Art.9) o falso positivo. PRIMERO verificar que llegaron los parrafos
  penultimo/final del Art.9 (linea base Art9=583 en el .md). Probe $0: inspeccionar los chunks del
  Art.9 en el index y confirmar si el parrafo de zona escolar / >40% / fotomulta es recuperable.
  Si NO llega -> es problema de retrieval (escala a BLOQUE 3, no forzar). Si SI llega -> ajustar
  guardrail. NO inventar la respuesta; reportar honesto si es no-coverage.

### Insumo heredado de BLOQUE 1 para Q2 (relacionado con guardrails de formato):
- Q2 falla por formato del generador (no emite "Art. 11" parseable en FUENTE). Candidato de BLOQUE 2:
  endurecer el SYSTEM_PROMPT (search.py ~953) para EXIGIR "FUENTE: Art. <numero>[, Fracc. <romano>]"
  con numero arabigo y prefijo "Art." literal, y/o un post-check $0 que, si `arts_en_respuesta==[]`
  pero el cuerpo menciona un articulo recuperable, reintente formato. Presentar impacto+riesgo antes
  de tocar el prompt.

---

## 3. REGLAS DE EJECUCION (recordatorio)
- NO cambiar core `.py` (search.py/app.py) sin aprobacion: presentar impacto+riesgo, esperar OK.
- Aplicar codigo = $0; solo evals/Sonnet cuestan. Probes $0 (regex/local, sin API) ANTES de pagar.
- Backups antes de patch additivo a verificadores: `<archivo>.bak_<bloque>`.
- Al cerrar cada bloque: escribir HANDOFF_<bloque>.md con "no re-revisar lo anterior".
- Lineas del reglamento ya verificadas (no re-buscar): Art9=583, Art11=759 (U/VIII=811),
  Art12=884 (VEMEPE IV=902), Art30=1315 (I=1316,V=1337,XII=1384), Art38=1709 (I d=1716, II c=1727,
  sancion=1748), Art50=2130 (60UMA=2151), Art67=2616 (FracII lista=2623, VII/VIII derogadas).
- Tabla corralon (Art67) ya en `router/mapa_reglamento.json::remision_enumeracion` — NO re-derivar.
- Suite $0 de regresion del verificador: re-correr `tests/blindaje_deterministic.py` (debe dar
  ALL_GREEN) tras cualquier cambio a verificador_grounding / verificador_caso.
