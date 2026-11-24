# HANDOFF_CORPUS_2026-11-24_7 — OPCIÓN A LÉXICO ESCENARIO→CONCEPTO SHIPPED (+ CROSS-RAMA NOM-004 + REGRESIÓN caducidad-67 CURADA)
# Serie CORPUS: sucede a HANDOFF_CORPUS_2026-11-23_6. El número más alto manda.
#
# Arranque de sesión cero-contexto:
#   "lee HANDOFF_CORPUS_2026-11-24_7 y ejecuta la SIGUIENTE ACCIÓN"
# Cargar también: skills paso-cero-corpus-pipeline + paso-cero-platform + handoff-protocol, y AGENTS.md.

═══════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════
Escudo Legal MVP (Railway, remote `mvp`, 6 ramas) con REGLA DE ORO: si está en el
corpus → contestar con fundamento; si no → declinar sin alucinar. FASE R y FASE B
(re-chunk jerárquico CORP/COMEX/FISCAL) CERRADAS en _6. Este handoff cierra la
OPCIÓN A (léxico escenario→concepto, §3.1 de _6) + fix cross-rama NOM-004 (§3.2)
+ regresión caducidad-67 (§3.3): los 3 fix $0 pendientes de la clase
ESCENARIO-vs-CONCEPTO. Piloto: Jorge (MODO_DIRECTO vivo en prod).

═══════════════════════════════════════════════════════════════════════
## 1. CONTEXTO / DE DÓNDE VENIMOS
═══════════════════════════════════════════════════════════════════════
- _6 cerró FASE B FISCAL-SAT + deploy + baterías (Boardy 7 GREEN/3 GAP, Boolanga
  5-6/6 real). Los 3 GAP Boardy y la regresión caducidad-67 quedaron pendientes
  como clase ESCENARIO-vs-CONCEPTO: la query describe negocio sin término jurídico
  → gold-chunk >60 en FAISS Y BM25 crudos aunque el doc SÍ está indexado.
- Esta sesión implementó la OPCIÓN A completa ($0, determinista), con decisión
  nueva del fundador sobre NOM-004.

═══════════════════════════════════════════════════════════════════════
## 2. LO QUE SE HIZO EN ESTA SESIÓN (todo verificado, evidencia en §7)
═══════════════════════════════════════════════════════════════════════
### OPCIÓN A — léxico escenario→concepto ✓ (commit 31bd649, pusheado a mvp)
- NUEVO módulo `router/lexico_escenarios.py`: ESCENARIOS_POR_RAMA = mapeo
  regex-escenario (sobre query normalizada sin acentos) → golds identificados por
  HUELLA DE TEXTO + doc (+ filtro `art` opcional, tope `max`). Huellas validadas
  $0 contra metadata actual (scripts/_mine_escenario_golds{,2,3}.py, _mine_nom004.py).
- search.py: `_inyectar_escenarios(query, rama, registros, pool)` (~L1132), llamada
  tras el injector celular GATEADA `if _es_escudo` (~L4155) → doble cerrojo (rama
  vial no tiene diccionario Y no pasa el gate). Items `_inyectado_keyword=
  "escenario:<tag>"` score 0.95 → sobreviven al reranker y se reinsertan al frente
  de chunks_finales (misma maquinaria existente que el injector celular). UNION
  pura: solo añade chunks YA indexados. $0, sin LLM.
- 5 entradas: COMEX `padron_importadores` (Boardy Q2 → RGCE 1.3.2); CORPORATIVO
  `rnie_establecerse` (Boardy Q1 → LIE Art.32); FISCAL `dividendos_repatriacion`
  (Boardy Q10 → LISR 164 tasa 10% + 140 + 166) y `caducidad_facultades` (CFF 67,
  cura la regresión §3.3 SIN tocar el chunker); CONSUMIDOR
  `nom004_etiquetado_textil` → COMEX (cross-rama, ver abajo).

### FIX CROSS-RAMA NOM-004 — DECISIÓN NUEVA DEL FUNDADOR (2026-11-24)
- Opción (a) duplicar NOM-004 en CONSUMIDOR fue DESCARTADA por el fundador: en la
  SEGUNDA ETAPA todo irá a un FAISS único/arquitectura multi-rama y los duplicados
  serían deuda (2 fuentes de verdad del mismo PDF).
- Opción (b) ELEGIDA: cross-inject determinista = campo `golds[].rama` en el léxico;
  el inyector carga los registros de la rama del gold vía `cargar_indice` (caché
  _INDICE_CACHE, sin recargo). UNA sola fuente de verdad (COMEX). En la 2a etapa
  el léxico se degrada a boost sin migrar duplicados.
- NOM-004 en COMEX: 68 chunks (NO 6 como decía _6 — la nota de "truncada" era
  pre-FASE B; tras el rebuild está completa). Golds: idx 19135 (4.1.1 información
  obligatoria de la etiqueta) + 19113 (1.2 incorporación antes de la internación).

### VALIDACIÓN $0 (aceptación cumplida, acceptance criteria de _3 B2)
- probe `scripts/_probe_lexico_escenarios.py` TODO VERDE (15 checks): gate vial
  (CDMX/CUERNAVACA/CARRETERAS-FEDERAL → [], query vial en rama escudo no dispara),
  detección de los 5 escenarios + 2 slang del banco, membresía final determinista
  (api_key=""): los 5 golds HIT en top-12 (pos 1,1,2,1,1; inyectado=True).
- harness_slang_recall --tag postA_lexico_escenarios: GLOBAL 13/26→17/27 (63%).
  * caducidad-67: MISS→HIT@1 (regresión FASE B CURADA).
  * Boardy Q1 RNIE: HIT@1 | Q2 padrón: HIT@1 | Q10 dividendos (caso NUEVO agregado
    al banco, FISCAL 7→8): HIT@2.
  * Sin cambios en los otros 23 casos (comparación manual vs snapshot postB).
  * Snapshot: tests/_recall_postA_lexico_escenarios.json. El postB fue restaurado
    (la 1a corrida del harness lo sobreescribió por tener tag hardcodeado en
    _run_b4_slang.sh — OJO con eso al re-correr).
- PLAYBOOK_RETRIEVAL_POR_RAMA.md: entrada 2026-11-24 con bug→causa→fix→verificación
  →transferibilidad (AGENTS.md #5). Skill paso-cero-platform actualizada (clase
  marcada RESUELTA + referencia y pitfall de idx).

### PITFALL NUEVO (P10): LOS idx NUMÉRICOS DE METADATA CAMBIAN CON CADA REBUILD
- Los CASES de scripts/_diag_escenario_gold.py (skill) tienen idx hardcodeados de
  PRE-FASE B: los de FISCAL Q10 (7110/7169/7201) ahora apuntan a LISR 188/193/202,
  NO a 156/166. Los de COMEX 7294-7301 apuntan a RGCE 1.2.9/1.3.1 basura de
  tablas. REGLA: anclar golds por HUELLA DE TEXTO (nunca idx) y re-minar con
  scripts/_mine_escenario_golds*.py tras cada rebuild.

═══════════════════════════════════════════════════════════════════════
## 3. SIGUIENTE ACCIÓN
═══════════════════════════════════════════════════════════════════════
1. ✓ HECHO (2026-11-24): deploy verificado en prod — /bibliografia 200 + Boardy Q2
   grounded con RGCE 1.3.2 citada, sin decline (E6, scripts/_verif_deploy_postA.py +
   scripts/_verif_prod_boardy_q2.py re-ejecutables).
2. BATERÍAS pagadas de validación post-fix (PEDIR OK, AGENTS.md #3):
   Boardy ~$0.19 (esperado: 10/10 o 9/10 GREEN — Q1/Q2/Q10 curados por léxico;
   Q9 CONSUMIDOR etiquetado genérico quizá aún GAP: el léxico solo cubre NOM-004
   explícita/textil, no "empacados listo para consumidor" general → NOM-050) +
   Boolanga ~$0.13 (esperado: Q6 NOM-004 curado vía cross-rama).
3. Resto de ramas FASE B (LABORAL, CONSUMIDOR, CONSTITUCION): decidir con el
   fundador si llevan re-chunk con linaje (recuerdan 3/3 y 2/2 → quizá no urgen).
4. PENDIENTE OPS (heredado): crons de Hermes caídos desde ~sep — revivir DOF
   diario + juris semanal.
5. PENDIENTE VIAL (decisión fundador): NO arreglar (CIUDAD_DEFECTO=CORPORATIVO).
6. ROTAR sb_secret de Supabase tras el piloto.
7. 2a ETAPA (visión fundador): FAISS único/arquitectura multi-rama para que no
   haya gaps por rama del derecho. El léxico cross-rama de hoy es el primer paso
   (mapeo concepto→rama); al migrar, el léxico se degrada a boost.

═══════════════════════════════════════════════════════════════════════
## 4. ¿GASTA?
═══════════════════════════════════════════════════════════════════════
- Todo lo hecho en esta sesión: $0 (léxico determinista + probes con api_key="").
- SIGUIENTE: baterías post-fix ~$0.32 → pedir OK. Verificación deploy /bibliografia
  = $0.

═══════════════════════════════════════════════════════════════════════
## 5. CÓMO VERIFICAR SIN GASTAR + PITFALLS
═══════════════════════════════════════════════════════════════════════
- venv/bin/python scripts/_probe_lexico_escenarios.py → TODO VERDE (gate vial +
  detección + membresía; ~3 min, carga índices).
- bash scripts/_run_b4_slang.sh → recall (OJO: tag hardcodeado postB_FISCAL-SAT,
  sobreescribe ese snapshot; para tag propio correr el harness directo).
- Para EXTENDER el léxico: agregar entradas a ESCENARIOS_POR_RAMA (search.py NO se
  toca), minar huellas con scripts/_mine_escenario_golds*.py como plantilla,
  re-correr el probe.
PITFALLS NUEVOS:
P10. idx numéricos de metadata cambian con rebuild → anclar por huella (ver §2).
P11. export ANTHROPIC_API_KEY=*** en terminal → el scanner de seguridad lo BLOQUEA
    (aprobación extra). Los probes ya hacen os.environ.pop() interno → correr SIN
    el export.
P12. El primer run de _inyectar_escenarios en cada proceso paga cargar_indice de
    la rama cross (COMEX ~23k regs); con caché _INDICE_CACHE solo la primera vez.

═══════════════════════════════════════════════════════════════════════
## 6. ESTADO GIT
═══════════════════════════════════════════════════════════════════════
- main local == mvp/main == 31bd649 (pusheado; Railway redeployeando al escribir
  esto — VERIFICAR en siguiente sesión).
- Commit único de lógica+tests+docs (6 archivos, cero datos — verificado con
  git diff --cached --name-only antes de commitear).
- Untracked deliberado SIN commitear: scripts/_mine_escenario_golds{,2,3}.py y
  _mine_nom004.py (scratch por convención _mine/_diag — SI se quiere durables,
  commitear; el PLAYBOOK los referencia como receta de re-minado), backups
  _bak_B_*/_bak_R_*, 01-ocr/_holding_LFD/ (cuarentena OOM, DEJAR ASÍ),
  01-ocr/_input_bak_comex_B/, _parqueo_pre_corporativo_*, NOM_004...malo_sct,
  scripts/_lee_gaps_b6.py.

═══════════════════════════════════════════════════════════════════════
## 7. EVIDENCIA DE PROBES (verbatim) — AGENTS.md #6
═══════════════════════════════════════════════════════════════════════

### E1. Minado de golds (cmd: venv/bin/python scripts/_mine_escenario_golds3.py)
```
COMEX 7303 art= RGCE-1.3.2 doc= RGCE_2026
FISCAL huella 'retener el impuesto que se obtenga de aplicar la tasa del 10' -> 1 hits [6852]
   primero art= 164. frac= I
FISCAL huella 'deberan acumular a sus demas ingresos, los percibidos por dividendos' -> 6 hits [6640, 6643, 6646, 6649, 6652, 6655]
   primero art= 140. frac= I
CORP huella 'deberan inscribirse en el registro' -> 3 hits [7753, 7754, 7755]
FISCAL huella caducidad -> 6 hits [18575, 19165, 19166, 19167, 19168, 19169]
   idx 19165 art 67. frac I ... idx 19169 art 67. frac V
```

### E2. NOM-004 completa en COMEX (cmd: venv/bin/python scripts/_mine_nom004.py)
```
NOM_004_SCFI_2006: 68 chunks (primer idx 19107)
idx=19113 art='NOM004SCFI2006-1.2'  ("debe incorporarse antes de su internacion al pais...")
idx=19135 art='NOM004SCFI2006-4.1.1' ("deben ostentar la siguiente informacion en forma legible...")
```

### E3. Probe léxico (cmd: venv/bin/python scripts/_probe_lexico_escenarios.py)
```
== 1. GATE vial (no-regresión AGENTS.md #1) ==
  OK   | CDMX sin diccionario
  OK   | CUERNAVACA sin diccionario
  OK   | CARRETERAS-FEDERAL sin diccionario
  OK   | query vial en rama escudo no dispara
== 2. Detección de escenarios ==
  OK   | Q1 corp dispara rnie_establecerse (tags=['rnie_establecerse'])
  OK   | Q2 comex dispara padron_importadores (tags=['padron_importadores'])
  OK   | Q10 fiscal dispara dividendos_repatriacion (tags=['dividendos_repatriacion'])
  OK   | caducidad fiscal dispara caducidad_facultades (tags=['caducidad_facultades'])
  OK   | NOM-004 consumidor dispara nom004_etiquetado_textil (tags=['nom004_etiquetado_textil'])
  OK   | NOM-004 no dispara en LABORAL
  OK   | slang banco Q2 dispara
  OK   | slang banco Q1 dispara
== 3. Membresía final determinista ($0, api_key='') ==
  OK   | Q1-corp [CORPORATIVO] gold HIT en top-12 (pos=1, inyectado=True)
  OK   | Q2-comex [COMEX] gold HIT en top-12 (pos=1, inyectado=True)
  OK   | Q10-fiscal [FISCAL-SAT] gold HIT en top-12 (pos=2, inyectado=True)
  OK   | caducidad-67 [FISCAL-SAT] gold HIT en top-12 (pos=1, inyectado=True)
  OK   | NOM004-cross [CONSUMIDOR] gold HIT en top-12 (pos=1, inyectado=True)

RESULTADO: TODO VERDE | $0 (retrieval local, sin API)
EXIT=0
```

### E4. Recall post-fix (cmd: harness_slang_recall --tag postA_lexico_escenarios, ANTHROPIC_API_KEY="")
```
  [HIT @#1  ] FISCAL-SAT  caducidad 67                                  <== regresión CURADA
  [HIT @#2  ] FISCAL-SAT  retencion dividendos LISR 164/140 (Boardy Q10) <== caso NUEVO
  [HIT @#1  ] COMEX       padron importadores RGCE 1.3.2 (Boardy Q2)
  [HIT @#1  ] CORPORATIVO RNIE LIE Art.32 (Boardy Q1)
  FISCAL-SAT   recall@12 = 2/8  ( 25.0%)
  COMEX        recall@12 = 1/3  ( 33.3%)
  LABORAL      recall@12 = 3/3  (100.0%)
  CONSUMIDOR   recall@12 = 2/2  (100.0%)
  CORPORATIVO  recall@12 = 9/11 ( 81.8%)   <== era 8/11
  GLOBAL       recall@12 = 17/27 ( 63.0%)  <== era 13/26 (50%)
snapshot guardado: tests/_recall_postA_lexico_escenarios.json
```
Los 10 MISS restantes = casos sin léxico todavía (RESICO slang, prescripción 146,
EFOS, devolución 22, deducciones, PAMA, concurso mercantil, marca 170) — clase
slang/ranking YA diagnosticada; extender léxico si el fundador lo pide.

### E5. Commit + push (cmd: git push mvp main)
```
To https://github.com/Leonardo1387/paso-cero-mvp.git
   163b914..31bd649  main -> main
```
Archivos del commit (git diff --cached --name-only, cero datos):
```
docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md
router/lexico_escenarios.py
scripts/_probe_lexico_escenarios.py
search.py
tests/_recall_postA_lexico_escenarios.json
tests/banco_slang.json
```

### E6. VERIFICACIÓN PROD POST-DEPLOY (OK del fundador: 1 consulta ~$0.02)
cmd: venv/bin/python scripts/_verif_deploy_postA.py → HTTP 200 | rama= COMEX |
total_fragmentos= 22854 | ultima_indexacion= 2026-11-24
cmd: venv/bin/python scripts/_verif_prod_boardy_q2.py (Boardy Q2 cruda a prod):
```
HTTP 200 en 34s
Para importar mercancías de China de forma recurrente y comercializarlas en México,
deben inscribirse en el Padrón de Importadores (y posiblemente en el Padrón de
Importadores de Sectores Específicos) antes del primer embarque, y el despacho
aduanero debe realizarlo un agente aduanal.
- Tramiten la inscripción al Padrón de Importadores mediante la ficha 5/LA, o la
  ficha 6/LA si sus mercancías están listadas en el Anexo 10 ...
FUENTE: Art. 21 — Ley de Comercio Exterior; Art. 98 — Ley Aduanera; RGCE 1.3.2 —
Reglas Generales de Comercio Exterior 2026
---- marcadores ----
menciona 'padron': True | menciona '1.3.2': True | menciona 'inscripcion': True
declina ('no contienen'/'no está indexado'): False
```
VEREDICTO: el GAP de _6 (Q2 declinaba "los fragmentos indexados no contienen el
padrón") está CURADO EN PROD — respuesta grounded con RGCE 1.3.2 citada. El
léxico escenario→concepto está VIVO en Railway. Respuesta íntegra:
/tmp/prod_boardy_q2_postA.txt (temporal; el extracto de arriba es la evidencia).

═══════════════════════════════════════════════════════════════════════
## 8. DEFINITION OF DONE de _6 §3 (estado final)
═══════════════════════════════════════════════════════════════════════
✓ §3.1 OPCIÓN A léxico escenario→concepto (3 golds Boardy HIT + criterio de
  aceptación de _3 B2 cumplido)
✓ §3.2 NOM-004 cross-rama (opción b por decisión del fundador; cross-inject shipped)
✓ §3.3 Regresión caducidad-67 curada (HIT@1, sin tocar chunker)
✓ Deploy pusheado (31bd649+f5f787c) — VERIFICADO EN PROD: /bibliografia 200 +
  Boardy Q2 grounded con RGCE 1.3.2 (E6; GAP de _6 curado en Railway)
PENDIENTE: baterías pagadas completas post-fix (§3.2), resto ramas FASE B (§3.3),
crons (§3.4), rotar sb_secret (§3.6), 2a etapa FAISS único (§3.7 — visión del fundador).
