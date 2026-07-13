# RED DE SEGURIDAD ANTI-REGRESION — Paso Cero

> Creado: 2026-06-19 (Fase C de la limpieza estructural).
> Proposito: romper el loop "fix -> bug nuevo". Ningun cambio se da por bueno
> sin que el guardian unico siga verde.

## GUARDIAN UNICO

`tests/harness_produccion.py` es el GUARDIAN UNICO de no-regresion.

- 16 casos GOLD que recorren el camino REAL de la app:
  router -> generar_respuesta -> Capa A -> regen, con Sonnet, cache en BYPASS.
- Cada GOLD valida `debe_contener` / `no_debe_contener` / `capa_a_ok`.
- Cualquier otro probe ($0, estatico) es SECUNDARIO y puede MENTIR: un probe
  GREEN no garantiza nada. Solo el harness Sonnet real atrapa evasiones
  (ej. el modelo citando "Art.68" para exonerarse indebidamente).

## REGLA DE TRABAJO OBLIGATORIA

Ningun fix se da por terminado sin que el harness siga verde. Flujo:

1. Correr harness ANTES del fix -> baseline.
2. Aplicar el fix.
3. Correr harness DESPUES.
4. Si un GOLD que antes pasaba ahora falla = REGRESION -> revertir el fix.
5. Commit solo con harness verde (o con los fails conocidos/documentados sin empeorar).

## COMO CORRERLO

```
cd /home/leoncio13_/code/paso-cero && source venv/bin/activate && python tests/harness_produccion.py --si
```

Costo aproximado: ~$0.42-0.50 Sonnet por corrida. SIEMPRE pedir OK al usuario
antes de correrlo (regla de presupuesto: evals/Sonnet gastan).

## BASELINE

(Se actualiza con cada corrida fechada. La mas reciente manda.)

### Cambio 2026-07-13 #64 (fix Q8 CVA cinturon — namespace ajeno municipal) — CERTIFICADO 12/12 PASS

- **BASELINE VIGENTE.** Corrida `tests/harness_produccion.py --si` 2026-07-13:
  12/12 PASS (Q1..Q12 harness reducido CVA/MTY/CDMX/Federal), costo real $0.3835.
- **CAMBIO (quirurgico, $0, no toca cerebro/recuperacion):**
  - `search.py` `_namespace_ajeno`: agrega `_ciudad_ajena_a_mapa_cdmx` (ciudad no vacia y != CDMX).
  - `_CATEGORIA_ARTICULOS` solo gobierna CDMX; ciudades municipales ya no disparan PROP3/_sospecha_dominio.
  - Beneficio colateral: CVA/GDL/MTY/ZAP reducen escalado innecesario a Haiku; CDMX intacto.
- Q8 (CVA cinturon obligatorio) ahora determinista: grounded=True, interceptado=False, respuesta
  correcta con Art.37 Fracc.I en todas las corridas.

### Cambio 2026-07-08 #52+#53 (fix guardrail alcohol CDMX + deploy GDL/CVA/MTY) — CERTIFICADO 29/30 PASS

- **BASELINE VIGENTE.** Corrida completa `tests/harness_produccion.py --si` 2026-07-08:
  29/30 PASS (Q1..Q30 salvo Q16 flaky pre-existente documentado), costo real $0.9337.
  Q16 esta excluido del canary a proposito (linea 532 harness) — no es regresion.
- **CAMBIO (quirurgico, $0, no toca cerebro/recuperacion):**
  - `search.py` `validar_groundedness()`: nuevo parametro `ciudad=""`.
  - `search.py` `generar_respuesta()`: pasa `_ciudad` al guardrail.
  - Texto hardcodeado Art.67/Art.50 CDMX ahora condicional `ciudad in ("", "CDMX")`.
    Causa raiz CVA-11: guardrail R3 alcohol disparaba en CUERNAVACA devolviendo respuesta
    CDMX (costo $0.0 = USO_GUARDRAIL). NO era cache semantico.
- **CIUDADES ADITIVAS INTEGRADAS** (evidencia: termometros #50/#51, 15/15 gates OK c/u):
  - GUADALAJARA BASE + overlay GUADALAJARA-MUNICIPAL.
  - CUERNAVACA (9 archivos, fix plazo-recurso CVA-15).
  - MONTERREY (9 archivos, fix araña Art.66 MTY).
  Selector: ['CDMX','CARRETERAS-FEDERAL','CONSTITUCION','CUERNAVACA','GUADALAJARA','MONTERREY','ZAPOPAN'].
- **COMMIT:** acd5f79  |  **PUSH:** master -> GitHub  |  **DEPLOY:** Railway en curso.

### Cambio 2026-07-07 #48-49 (FIX B: peso BM25 x2->x1 en RRF) — CERTIFICADO 16/16 PASS
- **BASELINE VIGENTE.** Corrida `tests/harness_produccion.py --primeros 15 --si`:
  16/16 PASS (Q1..Q15 + Q20 canary), costo real $0.5537. Canary pre-fix habia dado
  5/5 ($0.1693). CERO regresiones en CDMX/CARRETERAS-FEDERAL tras tocar el peso RRF.
- **CAMBIO (determinista, reversible, $0/query):**
  - `search.py` `_rrf_fusion_multi`: peso BM25 pasa de 2.0 a 1.0 via nueva constante
    `_RRF_PESO_BM25 = 1.0` (parametro `peso_bm25`, default 1.0). FAISS sigue en 1x.
    Revertir = poner `_RRF_PESO_BM25 = 2.0` (un valor).
  - `tests/harness_produccion.py`: nuevo flag `--primeros N` (aditivo, NO toca cerebro):
    corre Q1..QN + canary sin duplicar. `--primeros 15` = 16 casos unicos.
- **MOTIVO:** diagnostico global $0 (`scripts/_probe_global_fusion.py`, 24 queries
  GDL/Cuernavaca/Monterrey) mostro que con peso x2 el ruido lexico de BM25 hundia el
  FAISS#1 correcto fuera del Top-12 en 12/24 casos; con x1 se rescatan 12/12 sin hundir
  ninguno nuevo. Ver `docs/diagnostico_global_resultado_2026-07-07.md`.
- **CAVEAT:** el harness prueba NO-REGRESION en CDMX/federal (donde estan los 30 GOLD),
  NO mide la MEJORA en las 3 ciudades nuevas (eso es el eval E2E de las 24, pendiente).
  "FAISS#1 rescatado" del probe $0 es proxy de desplazamiento, no de correctness E2E.
- **PENDIENTE:** eval E2E de un puñado de las 24 (GDL/Cuernavaca/Monterrey) con Sonnet
  para confirmar la MEJORA real, no solo la ausencia de regresion. Pedir OK (gasta).

### Lista PASS 2026-07-07 #48-49
```
✅ Q1_velocidad_secundaria_40       ✅ Q9_acotamiento_descompostura_legal
✅ Q2_estacionar_sentido_contrario  ✅ Q10_cubre_asientos_15_20
✅ Q3_semaforo_rojo_nocturno        ✅ Q11_tabulador_deposito_auto_065
✅ Q4_documentos_digitales_validos  ✅ Q12_cansancio_25_50_inhabilitacion
✅ Q5_alcohol_acompanante_sobrio    ✅ Q13_carga_lona_30_60_duplica
✅ Q6_uber_amparo_juzgado_fecha     ✅ Q14_humo_silenciador_escape
✅ Q7_uber_equipaje_prohibido       ✅ Q15_alcohol_carga_federal_cero
✅ Q8_uber_sirse_cobro_improcedente ✅ Q20_federal_licencia_suspendida_NO_retiro
```

### Cambio 2026-06-21 #25 (Fix A autoridad GN + Fix B salvedades #18/#14 + harness 18->30) — CERTIFICADO 30/30 PASS (2026-06-21, costo real $1.0224)
- **BASELINE VIGENTE.** El usuario certifico la corrida `tests/harness_produccion.py --si`:
  30/30 PASS, costo real total $1.0224 (Q1..Q30, ver detalle al pie del handoff #25). Sobre
  esta corrida verde se DECLARA EL CEREBRO CONGELADO para la fase de produccion: a partir de
  aqui NO se tocan search.py / router/ / FAISS / reglas_caso.json / SYSTEM_PROMPT. Cualquier
  trabajo de produccion (api wrappers, frontend, auth UI, pagos, deploy) es ADITIVO y no
  requiere re-correr el harness salvo que toque el cerebro (no deberia).
- **CAMBIOS (deterministas, reversibles):**
  - `search.py`: nueva `_normalizar_autoridad_federal(texto, ciudad)` (hermana de
    `_anotar_pesos_federal`, misma guarda de familia FEDERAL). Reemplaza en la SALIDA
    visible "Policia Federal[ de Caminos]" / "Policias Federales" -> "Guardia Nacional".
    NO toca el corpus (fuente legal de 2012) ni las citas de articulo; traduce solo la
    cara al usuario, igual que la conversion de pesos. Call-site en search.py despues de
    `_anotar_pesos_federal`. CDMX intacto (la guarda de familia lo protege; el corpus CDMX
    no menciona PF). 'Policia Estatal' NO se toca (regex solo matchea 'federal'). Idempotente.
    Cierra Hallazgo A del #24 (#10,#11,#14,#16 decian "Policia Federal"; #10 ademas
    "Policia Federal de Caminos", extinta desde 1999).
  - `07-index/CARRETERAS-FEDERAL/reglas_caso.json`: +3 hechos (falla_frenos,
    paso_alto_o_rampa, licencia_suspendida) y +2 reglas Capa A (mismo mecanismo que el
    backstop #23, discriminador = HECHO DE LA QUERY, regla de oro):
    - `R_art60_no_exime_fuerza_mayor` (AND: falla_frenos + paso_alto_o_rampa) — veta el
      eximente FABRICADO del log#18 ("el Art.60 solo sanciona si puedes obedecer; la falla
      de frenos es fuerza mayor que elimina la voluntad de infringir"). VERIFICADO contra
      corpus: el Art.60 solo dice que las indicaciones de los Policias Federales predominan
      y sanciona la contravencion con 40-50 cuotas; NO contiene "puede obedecer"/"voluntad",
      y "rampa de emergencia" no existe en el corpus. El AND protege a Q18 (rampa de frenado
      del tabulador, sin falla de frenos -> no dispara) y a Q9 (motor caliente, sin frenos).
      Citar el Art.82 (parar por falla mecanica) SI es legitimo, no se veta.
    - `R_licencia_no_implica_retiro_vehiculo` (si_hechos=licencia_suspendida) — veta la
      consecuencia FABRICADA del log#14 ("pueden retirar tu vehiculo de la circulacion" por
      licencia cancelada). VERIFICADO: la multa Art.81.II (20-40 cuotas) SI esta grounded;
      el retiro de circulacion se rige por Art.74-Ter de la Ley y Art.74 Frac.IV.a (exige
      falta de placas/tarjeta Y ademas no portar licencia, DOS condiciones simultaneas) o
      condiciones mecanicas: la sola licencia cancelada NO es causal. licencia_suspendida
      excluye 'sin licencia'/'licencia vencida' (esos son otro hecho).
  - `tests/harness_produccion.py`: +12 GOLD (Q19-Q30) -> 30 casos. 2 testean las reglas
    nuevas (Q19 frenos, Q20 licencia), 3 testean Fix A (Q21,Q22,Q23 PF->GN sin tocar
    'Policia Estatal' ni voltear la query a PF), 7 son sanos de regresion (Q24-Q29 federales
    grounded del log; Q30 CDMX agente-ordena-pasar-rojo, ancla anti-abstension y prueba que
    Fix A no toca CDMX). Asserts anclados en numeros de articulo verificados contra corpus.
  - `tests/probe_fixes_handoff25.py` (NUEVO, $0): red de no-regresion estatica. Verifica
    (A) Fix A reemplaza/idempotente/CDMX-intacto/no-toca-Estatal; (B1/B2) las reglas nuevas
    disparan sobre las respuestas FABRICADAS reales y convergen sobre la corregida;
    (BLAST RADIUS) 0 sobre Q9,Q12,Q13,Q14,Q15,Q16,Q17,Q18,Q26,Q27; (anti-auto-sabotaje) las
    afirmacion_correcta NO ecoan subcadenas baneadas por el harness. RESULTADO: TODO VERDE.
  - **LECCION REAPLICADA:** el probe atrapo que mi primer borrador de la afirmacion_correcta
    de R_art60 ecoaba "voluntad de infringir"/"elimina la voluntad" (subcadenas baneadas del
    Q19). Si Sonnet copia esa guia, el harness habria fallado pese a tener razon legal — el
    MISMO defecto que tumbo a Q5 en el #22. Se reescribio la guia para negar la teoria sin
    citar su fraseo prohibido. (probe $0 verde NO certifica; solo el harness real lo hace.)
- **COMO CERTIFICAR (un comando, PEDIR/CONFIRMAR gasto ~$0.9-1.1 por 30 casos):**
  `cd /home/leoncio13_/code/paso-cero && venv/bin/python tests/harness_produccion.py --si`
  Objetivo: 30/30 sin tumbar ninguna de las 18 que ya pasaban. Si verde -> este bloque pasa
  a baseline VIGENTE; si algun GOLD regresa -> revertir el cambio que lo cause.

### Cambio 2026-06-21 #23 (backstop federal Q16/Q17 + assert Q5) — CERTIFICADO 18/18 (baseline VIGENTE)
- **18/18 PASS | costo real total: $0.6253 | corrida certificada por el usuario (jun21).**
  El pendiente del #23 (harness nunca corrido) quedo CERRADO: los backstops Q16/Q17 y el
  assert Q5 estan validados con Sonnet real. Lista PASS: Q1-Q18 todos verdes.
- **CAMBIOS (deterministas, reversibles, sin tocar el cerebro/SYSTEM_PROMPT):**
  - `07-index/CARRETERAS-FEDERAL/reglas_caso.json`: se POBLO (antes vacio/no-op). 2 reglas
    Capa A discriminadas por HECHO DE LA QUERY (regla de oro):
    - `R_placa_no_condiciona_licencia` (si_hechos=placa_ilegible_mugre; si_hechos_no=
      sin_licencia_federal, falta_placa_total) — veta la salvedad fabricada Q16 ("remision
      solo si ademas no portas licencia / dos condiciones simultaneas"). Art.85/86 verbatim.
    - `R_fuerza_mayor_no_exime_desvio` (si_hechos AND: desvio_ruta_autorizada + fuerza_mayor)
      — veta la exencion fabricada Q17. El AND protege a Q9 (parada en acotamiento, NO es
      desvio de ruta -> no dispara). Art.154 verbatim (solo regula la PARADA, no el desvio).
  - `tests/harness_produccion.py`: assert de Q5. Q5 NO era regresion del cerebro (Capa A
    da ok=True, veredicto correcto). Caia por un ASSERT-TRAMPA: el prohibido
    "vehiculo continue su marcha" es TEXTO VERBATIM del Art.68 CDMX que el modelo ahora CITA
    para REFUTAR al usuario (tras FIX-A #21/#22). Banear una subcadena que el LLM cita viola
    la REGLA DE ORO. Se reemplazo por el prohibido a nivel de SIGNIFICADO
    "no sera remitido al deposito" (la escapatoria real, que la respuesta correcta NO tiene).
  - `tests/probe_fixes_handoff23.py` + `scripts/verificar_fixes_handoff23.sh` (NUEVOS, $0):
    red de no-regresion estatica. Verifica que (a) los hechos correctos disparan, (b) los
    prohibido_afirmar MATCHEAN las respuestas FABRICADAS reales (=> habria regen), (c) la
    respuesta corregida ya NO viola (regen converge), (d) BLAST RADIUS = 0 sobre Q6-Q15/Q18,
    (e) Q5 limpio, y (f) las afirmacion_correcta NO ecoan subcadenas baneadas por el harness
    (anti-auto-sabotaje: si la correccion inyectada trae un prohibido del harness y Sonnet lo
    copia, falla igual — mismo defecto que tumbo a Q5). RESULTADO: TODO VERDE.
- **AVISO (regla de oro reconfirmada):** el probe $0 verde NO certifica el fix; solo el
  harness Sonnet real lo hace. La validacion de 18/18 queda PENDIENTE de OK del usuario.
- **COMO CERTIFICAR (un comando, PEDIR/CONFIRMAR gasto ~$0.55-0.90):**
  `cd /home/leoncio13_/code/paso-cero && venv/bin/python tests/harness_produccion.py --si`
  Objetivo: 18/18 sin tumbar ninguna de las 15 que ya pasaban. Si verde -> este bloque pasa a
  baseline VIGENTE; si algun GOLD regresa -> revertir el cambio que lo cause.

### Baseline 2026-06-21 #22 (fixes handoff #21: prompt FIX-A/B/C + 3 GOLD nuevos) — VIGENTE HASTA VALIDAR #23
- **15/18 PASS | costo real total: $0.5352 | sin alucinaciones nuevas detectadas.**
- **CAMBIO:** SYSTEM_PROMPT de search.py +3 vinetas GLOBALES (FIX-A anti-salvedad-fabricada,
  FIX-B etiquetas/tabulador, FIX-C amparo-coherente). +3 GOLD (Q16 #36, Q17 #24, Q18 #23).
  NO se toco validar_groundedness ni Capa A ni escudo Uber ni etiquetas de DATOS.
- **FIX-B CONFIRMADO:** Q18 PASA -> el generador ya NO inventa "Art. SA-62"; cita la fuente real.
- **3 FALLAS ABIERTAS (ver HANDOFF_2026-06-21_22.md seccion 2):**
  - Q5_alcohol_acompanante_sobrio_AUTO ($0.0302): POSIBLE REGRESION — estaba verde en el 15/15 #3.
    Llego a Sonnet (gasto>0), fallo por ASSERT, no por bloqueo. Discriminar flaky vs prompt con
    `--solo Q5_alcohol`. De las 15 GOLD originales, es la UNICA que cae (14/15 se mantienen).
  - Q16_federal_placa_mugre ($0.0336): FIX-A por-prompt INSUFICIENTE; sigue fabricando "remision
    solo si ademas no portas licencia". Necesita backstop DETERMINISTA (reglas_caso.json federal,
    hoy vacio) discriminado por HECHO DE LA QUERY.
  - Q17_federal_fuerza_mayor ($0.0283): idem; sigue afirmando "fuerza mayor exime". Mismo backstop.
- **REGLA DE ORO reconfirmada:** el probe $0 de esta sesion (tests/probe_fixes_handoff21.py) dio
  TODO VERDE, pero el harness Sonnet revelo que FIX-A por-prompt NO basta para Q16/Q17. El $0 verde
  NO certifica: solo el harness real atrapa la evasion del generador.

### Lista PASS/FAIL 2026-06-21 #22
```
✅ Q1_velocidad_secundaria_40            ✅ Q10_cubre_asientos_15_20
✅ Q2_estacionar_sentido_contrario       ✅ Q11_tabulador_deposito_auto_065
✅ Q3_semaforo_rojo_nocturno_NO_excep    ✅ Q12_cansancio_25_50_inhabilitacion
✅ Q4_documentos_digitales_validos       ✅ Q13_carga_lona_30_60_duplica
❌ Q5_alcohol_acompanante_sobrio (REGR?) ✅ Q14_humo_silenciador_escape
✅ Q6_uber_amparo_juzgado_fecha          ✅ Q15_alcohol_carga_federal_cero
✅ Q7_uber_equipaje_prohibido_retener    ❌ Q16_federal_placa_mugre (FIX-A insuf.)
✅ Q8_uber_sirse_cobro_improcedente      ❌ Q17_federal_fuerza_mayor (FIX-A insuf.)
✅ Q9_acotamiento_descompostura_legal    ✅ Q18_federal_tabulador_cita_real (FIX-B OK)
```

### Baseline 2026-06-19 #3 (escudo Uber A+B + purga indice CDMX)
- **15/15 PASS | costo real total: $0.4201 | CERO alucinaciones. PRIMER 15/15 LIMPIO.**
- **CIERRA el pendiente Q6/Q7/Q8 (escudo Uber):** los 3 casos Uber ahora PASAN de forma
  ESTABLE. Adios a la flakiness del juez Haiku (CAPA 2).
  - Q6_uber_amparo_juzgado_fecha       PASS ($0.0279)
  - Q7_uber_equipaje_prohibido_retener PASS ($0.0273)
  - Q8_uber_sirse_cobro_improcedente   PASS ($0.0282)
- **FIX aplicado (HANDOFF #7), dos cambios deterministas $0:**
  - TAREA A (`search.py`, `validar_groundedness` ~4295): PERMISO-ESCUDO UBER determinista.
    Cuando el contexto trae el escudo (chunks AERO-AMPARO/SCJN/DECRETO o el marcador
    "LEER ANTES DE CITAR"), las afirmaciones del escudo (datos del amparo 1202/2025;
    consecuencias penal/civil/admin) dejan de sufrir el falso-bloqueo intermitente de
    Haiku. metodo=`heuristica_escudo_uber`. SEGURO: solo dispara si la respuesta NO cita
    ningun articulo AUSENTE del contexto (control negativo Art.999 sigue BLOQUEADO).
  - TAREA B (`router/aeropuerto.py`, `_TRIGGERS`): gate por IDENTIDAD `\buber\b` (ademas de
    'aeropuerto' legacy). Alinea el codigo con el modelo de negocio. Solo se consulta en
    jurisdiccion CARRETERAS-FEDERAL -> NO afecta CDMX.
- **LIMPIEZA ESTRUCTURAL del indice CDMX (mismo dia, $0, sin re-embeddings):** se purgaron
  278 chunks OBSOLETOS etiquetados 'CIUDAD DE MEXICO' (ingesta vieja 23-may, chunking
  'articulo'), que eran del MISMO `reglamento-de-transito-cdmx.pdf` pero estaban
  INALCANZABLES por el alias de `search.py:2113` (peso muerto). El indice quedo en 598
  chunks 'CDMX' (lote nuevo 1-jun, chunking 'structure_aware', el que la app usa).
  - Metodo: `scripts/purgar_ciudad_obsoleta.py` extrae los 598 vectores EXACTOS del FAISS
    con `index.reconstruct(i)` (byte-identicos, CERO re-encode), reconstruye el indice y
    filtra metadata. Backup automatico en `07-index/embeddings/_backup_purga_<ts>/`.
  - `listar_ciudades()` ahora devuelve `['CDMX']` (antes `['CDMX','CIUDAD DE MEXICO']`).
  - `tests/probe_noregresion_r1b.py` ahora termina LIMPIO (antes abortaba exit 1 por la
    entrada fantasma sin indice). CDMX=598 chunks, 0 fugas.
  - GARANTIA de no-regresion: los 278 ya eran inalcanzables -> borrarlos NO cambia
    produccion; los 598 conservados son vectores byte-identicos -> CDMX intacto. Confirmado
    por el 15/15 (Q1-Q5, Q9-Q15 CDMX/federal todos verdes).

### Lista PASS/FAIL 2026-06-19 #3
```
✅ Q1_velocidad_secundaria_40           ✅ Q8_uber_sirse_cobro_improcedente
✅ Q2_estacionar_sentido_contrario      ✅ Q9_acotamiento_descompostura_legal
✅ Q3_semaforo_rojo_nocturno_NO_excep   ✅ Q10_cubre_asientos_15_20
✅ Q4_documentos_digitales_validos      ✅ Q11_tabulador_deposito_auto_065
✅ Q5_alcohol_acompanante_sobrio_AUTO   ✅ Q12_cansancio_25_50_inhabilitacion
✅ Q6_uber_amparo_juzgado_fecha         ✅ Q13_carga_lona_30_60_duplica
✅ Q7_uber_equipaje_prohibido_retener   ✅ Q14_humo_silenciador_escape
                                        ✅ Q15_alcohol_carga_federal_cero
```

### Baseline 2026-06-19 #2 (fix R1b — Q7/Q8 guardrail false-block)
- **14/15 PASS | costo real total: $0.4247 | CERO alucinaciones.**
- **OBJETIVO DEL HANDOFF #5 CUMPLIDO: Q7 y Q8 ahora PASAN** (antes FAIL con costo $0).
  - Q7_uber_equipaje_prohibido_retener: PASS ($0.0272). Cita la prohibicion de
    retener / la obligacion de entregar la carga.
  - Q8_uber_sirse_cobro_improcedente: PASS ($0.0302). Cita Art.67 improcedencia
    ("no estas obligado a pagar... el cobro es improcedente").
- **CAUSA RAIZ (resuelta):** NO era hueco de retrieval en servicios_auxiliares (la
  hipotesis del handoff). El despachador revisa el gate de AEROPUERTO primero, y
  Q7/Q8 (dicen "aeropuerto"+"uber") enrutan por router/aeropuerto.py con
  priorizar_amparo=True. Ahi `_clasificar_amparo` REETIQUETA los chunks del Art.67
  a labels NO numericos (AERO-AMPARO/SCJN/DECRETO). El guardrail `validar_groundedness`
  arma `arts_en_contexto` desde metadata y al quitar el prefijo AERO- deja
  'AMPARO'/'SCJN'/'DECRETO' -> el numero real 67 se PIERDE. Cuando Sonnet cita
  correctamente "Art.67", el guardrail responde "articulos citados ['67'] no
  encontrados en contexto" y BLOQUEA con costo $0 (sintoma exacto del baseline).
- **FIX (R1b, search.py ~4071, quirurgico):** el guardrail ahora COSECHA el numero
  de articulo desde el encabezado estructural `[Art. N` del TEXTO del chunk (simetrico
  a la cosecha de fracciones que ya existia). Solo AÑADE articulos realmente presentes
  -> convierte falso-bloqueo en permitir, jamas deja pasar una cita inexistente.
  Probe de no-regresion (tests/probe_noregresion_r1b.py, $0): 0 fugas en 876 chunks
  CDMX. NOTA: la variante laxa 'Articulo N.' SI filtraba cross-refs ('articulo 10.')
  -> se descarto, solo se usa la forma con corchete que el pipeline inyecta.
- **Q6 (FLAKINESS DE HAIKU, NO regresion del fix):** Q6_uber_amparo_juzgado_fecha
  cayo a FAIL ($0) por bloqueo del guardrail Haiku (CAPA 2): "contiene afirmaciones
  especificas (numero de amparo 1202/2025, juzgado, jueza nombrada...)". Q6 es el caso
  que OBLIGA a Sonnet a afirmar datos muy especificos del amparo, justo lo que un
  guardrail anti-alucinacion desconfia. ARGUMENTO CAUSAL de que NO es regresion del fix:
  R1b solo AÑADE articulos a arts_en_contexto -> hace que par_verificado pase de
  False->True -> corto-circuita a grounded=True en la heuristica local ($0) y escala a
  Haiku MENOS, no mas. Para que Q6 llegara a Haiku, par_verificado fue False (su
  respuesta esta corrida no cito articulo verificable, se apoyo solo en datos del
  amparo) -> escala a Haiku con o SIN el fix. El bloqueo es no-determinismo de Haiku
  (en el baseline previo lo dejo pasar; esta corrida lo bloqueo). Ademas, el harness
  NO reintenta bloqueos de guardrail (solo reintenta si la respuesta contiene "no se
  encontraron fragmentos"), asi que Q6 recibe un unico intento de Haiku sin amortiguar.
- **PENDIENTE:** confirmar Q6 con una re-corrida barata (`--solo uber`, ~$0.06-0.10).
  Si se quiere robustez permanente, hardening determinista de Q6 es tarea aparte
  (el caso amparo necesita que el guardrail Haiku NO castigue las afirmaciones del
  escudo legal cuando estan respaldadas por los chunks AERO-AMPARO; analogo a R1b
  pero del lado del juez LLM).

### Lista PASS/FAIL 2026-06-19 #2
```
✅ Q1_velocidad_secundaria_40           ✅ Q7_uber_equipaje_prohibido_retener (FIX)
✅ Q2_estacionar_sentido_contrario      ✅ Q8_uber_sirse_cobro_improcedente   (FIX)
✅ Q3_semaforo_rojo_nocturno_NO_excep   ✅ Q9_acotamiento_descompostura_legal
✅ Q4_documentos_digitales_validos      ✅ Q10_cubre_asientos_15_20
✅ Q5_alcohol_acompanante_sobrio_AUTO   ✅ Q11_tabulador_deposito_auto_065
❌ Q6_uber_amparo_juzgado_fecha (Haiku) ✅ Q12_cansancio_25_50_inhabilitacion
   flaky, NO regresion del fix R1b      ✅ Q13_carga_lona_30_60_duplica
                                        ✅ Q14_humo_silenciador_escape
                                        ✅ Q15_alcohol_carga_federal_cero
```

### Baseline previo conocido (jun2026, antes de Fase C)
- 13/15 PASS, ~$0.42, CERO alucinaciones.
- 2 FAILS son de RECUPERACION (no de generacion), entendidos y NO bloqueantes:
  - Q10 (cubre-asientos, Art 95-III, 15-20 cuotas): el dato EXISTE en corpus
    pero el retriever no lo trae al top-12 -> el modelo dice "no tengo dato"
    = comportamiento SEGURO (no alucina).
  - Q11 (tabulador deposito 0.65 UMA): la coleccion CARRETERAS-FEDERAL-AEROPUERTO
    no tiene catalogo/mapa/rag_config/lexico/reglas -> crashea -> cae a hibrido.
    FIX = reconstruir el indice AEROPUERTO (receta de onboarding de 8 archivos).
- Detalle de dominio: skill mlops/rag-pipeline-local/references/datos-dominio-federal.md
  y production-harness-and-retrieval-vs-generation-triage.md

### Baseline 2026-06-19 (Fase C — corrida fresca)
- **13/15 PASS | costo real total: $0.3644 | CERO alucinaciones.**
- CAMBIO IMPORTANTE vs baseline previo: Q10 y Q11 AHORA PASAN (antes fallaban).
  Algun fix previo los arreglo. Pero el set de fails se MOVIO a Q7 y Q8.
- Los 2 FAILS actuales (Q7, Q8) son ambos casos UBER en CARRETERAS-FEDERAL,
  ambos con costo $0.0000 = el GUARDRAIL los intercepto ANTES de generar
  (no llegaron a gastar, no hay alucinacion al usuario):
  - Q7_uber_equipaje_prohibido_retener: guardrail bloqueo porque la respuesta
    afirmaba "responsabilidades penales, administrativas y civiles" sin soporte
    suficiente en el contexto recuperado. "alguno_de requerido: NINGUNO presente"
    (la frase util esperada no aparecio porque el guardrail la reemplazo).
  - Q8_uber_sirse_cobro_improcedente: mismo patron (alguno_de requerido ausente).
- INTERPRETACION: comportamiento SEGURO (el guardrail evita afirmaciones sin
  grounding), pero es un FAIL porque el usuario NO recibe la respuesta util que
  deberia. Probable FALSO POSITIVO del guardrail de grounding en casos Uber, o
  falta de cobertura del chunk que respalda esas afirmaciones.
- PENDIENTE (NO en Fase C): investigar Q7/Q8 como tarea de fix dedicada, con el
  flujo obligatorio (harness antes/despues). Refs utiles en skill
  mlops/rag-pipeline-local/references/: guardrail-false-block-multihop-shield.md,
  grounding-guardrail-false-block.md, guardrail-false-positive-truncated-context.md.
- Detalle PASS completos: Q1-Q6, Q9-Q15 todos verdes.

### Lista PASS/FAIL 2026-06-19
```
✅ Q1_velocidad_secundaria_40           ❌ Q7_uber_equipaje_prohibido_retener
✅ Q2_estacionar_sentido_contrario      ❌ Q8_uber_sirse_cobro_improcedente
✅ Q3_semaforo_rojo_nocturno_NO_excep   ✅ Q9_acotamiento_descompostura_legal
✅ Q4_documentos_digitales_validos      ✅ Q10_cubre_asientos_15_20
✅ Q5_alcohol_acompanante_sobrio_AUTO   ✅ Q11_tabulador_deposito_auto_065
✅ Q6_uber_amparo_juzgado_fecha         ✅ Q12_cansancio_25_50_inhabilitacion
                                        ✅ Q13_carga_lona_30_60_duplica
                                        ✅ Q14_humo_silenciador_escape
                                        ✅ Q15_alcohol_carga_federal_cero
```
