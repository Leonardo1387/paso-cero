# HANDOFF LABORAL 2026-08-31_19 — LABORAL 10/10 VERDE (R1i: extractor + montos), commit selectivo y PLAYBOOK pendientes, FASE 6 CORPORATIVO lista para arrancar

Fecha: 2026-08-31
Track: CORPUS LABORAL (cerrado en verde) + FASE 6 CORPORATIVO (sigue)
Cadena: _17 (F4 slang) → _18 (diag DL9 + fix R1h + OpenRouter) → **_19 (este: fix R1i, F5 10/10)**
Modelo requerido: opus-4 / opus-4.8

⚠️ ARRANQUE DE SESIÓN:
- Cargar skills `paso-cero-rama-nueva` + `paso-cero-corpus-pipeline` + `paso-cero-handoff-protocol`.
- El HANDOFF manda; este (_19) es el N más alto de la serie LABORAL.
- REGLA DEL USUARIO PARA FIXES: (a) fix GLOBAL (causa raíz de la clase, nunca el caso); (b) respaldo/reversibilidad SIEMPRE antes de tocar; (c) evidencia embebida (AGENTS.md #6).
- CLI: bloques shell con `;`/`#`/paréntesis/regex disparan blocklist → script .py + UN comando.
- CENSOR DE SECRETOS: Hermes trunca llaves largas (`sk-…`) en comandos/write_file/mensajes. Credenciales las pega el USUARIO.
- LLM vía OpenRouter: `.env` ya migrado (ANTHROPIC_BASE_URL=https://openrouter.ai/api, SDK anthropic nativo). Backup `.env.bak_pre_openrouter_20260831`. Detalle en _18 §0.

═══════════════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════════════
Paso Cero: RAG agéntico legal multi-rama en producción (español). MVP por rama:
corpus completo → FIX-B metadata → probes $0 → slang → eval pagada (Fase 5) →
verde → siguiente rama. LABORAL YA ESTÁ VERDE (10/10). El objetivo inmediato es
la FASE 6: montar la rama CORPORATIVO (FAISS nuevo, skill paso-cero-rama-nueva)
y antes commitear + registrar en PLAYBOOK el fix R1h/R1i que cerró LABORAL.

═══════════════════════════════════════════════════════════════════════════════
## 1. LO QUE SE HIZO EN ESTA SESIÓN (todo verificado, evidencia §5)
═══════════════════════════════════════════════════════════════════════════════

### 1.1 F5 pre-fix (baseline de esta sesión)
`./venv/bin/python scripts/_eval_laboral_f5.py` → **9/10 BIEN, $0.1446**.
DL9 = MAL_FALLO_TOTAL pero con cobertura 1.00: R1h (handoff _18) YA arregló el
retrieval (NOM-035 sí se recupera); el fallo restante era un VETO del guardrail
(costo $0) sobre el borrador de Sonnet.

### 1.2 Diagnóstico DL9 ($0 + ~$0.02)
- Se agregaron campos `diag_guard` (guardrail_interceptado/razon/metodo/
  arts_en_respuesta/_diag_borrador_descartado) a scripts/_eval_laboral_f5.py
  (jsonl ahora los guarda; handoff _18 §2.3 anticipó esto).
- Script nuevo scripts/_diag_dl9_guardrail.py: re-corre SOLO DL9 y expone el
  borrador descartado + la razón del veto (~$0.015/corrida).
- Hallazgo: el borrador SÍ citaba bien — `FUENTE: Art. NOM035STPS2018-7.1, 5.3,
  5.8, 7.6, 7.8, 7.9 — NOM-035-STPS-2018` (todo en contexto) — pero el extractor
  solo cosechó {'NOM035','NOM030','035','030'} → intersección vacía → veto.

### 1.3 FIX R1i — DOS capas, GLOBAL, ambas aplicadas (familia R1x, permit-only)

**CAPA 1 — router/legal_ids.py (extractor), backup `.bak_r1i_20260831`:**
- (a) `_RE_CITA_ID` ahora acepta ID con prefijo de colección tras la
  palabra-guía (`Art. NOM035STPS2018-7.1`): nueva alternativa `_TOK_PREFIJADO`
  = `[A-Z]{2,}[A-Z0-9]*-(?:\d+(?:\.\d+)*|s\d+)` al inicio de la lista.
- (b) LISTA DE CITA: grupo opcional `((?:\s*[,y]\s*(?:_TOK_ID_LISTA))*)` cosecha
  los hermanos tras coma ('..., 5.3, 5.8, 7.6'). En lista SOLO formas
  distintivas (prefijo/punteado/sufijo/bis/ordinal), SIN entero pelado: un
  entero suelto tras coma puede ser año/monto de prosa (anti-leak).
- (a+) `_RE_ID_COLECCION`: los tokens con prefijo de colección son inequívocos
  → se cosechan GLOBALMENTE sin palabra-guía (cubre 'FUENTE: NOM035...' y prosa).
- Autotest ampliado: fixture = borrador REAL de DL9 (mayúsculas y minúsculas),
  E2E vs metadata NOM035, anti-leak (entero tras coma no cosechado; NOM-030 no
  matchea contexto NOM035; Art.999 inventado sigue bloqueado).

**CAPA 2 — search.py `_PAT_RANGO_DASH` (~L1728), la causa raíz ESCONDIDA:**
El pipeline pasa la respuesta por `_normalizar_montos()` ANTES de extraer IDs.
El patrón viejo `(\d+)\s*[-–—]\s*(\d+)` matcheaba '2018-5' DENTRO del token y
reescribía 'NOM035STPS2018-5.3' → 'NOM035STPS2018 a 5.3' → el extractor jamás
veía el ID (por eso la capa 1 sola funcionaba offline pero no en el pipeline).
Fix: lookbehind negativo `(?<![A-Za-z0-9])`. OJO: con solo `(?<![A-Za-z])` el
regex arrancaba en '018' (precedido del dígito '2') y seguía destruyendo; el
lookbehind DEBE incluir dígitos. Los rangos de monto reales ('100-150 veces')
siempre vienen precedidos de espacio/puntuación → siguen colapsándose igual
(probe tests/probe_montos_r1i.py, nueva, $0).

Carácter: permit-only, misma familia R1/R1b..R1h: solo convierte veto-falso →
permitir; jamás inventa un número ajeno; los 3 guards anti-alucinación
(excepción inventada, ley externa, alcohol) corren ARRIBA y no se tocan.

### 1.4 Verificación $0 (todo VERDE, verbatim §5)
- Autotest router/legal_ids.py: OK (incluye fixtures R1i).
- tests/probe_parser_ids_global.py: 18/18 PASS (no-regresión vial '62' intacta).
- tests/probe_noregresion_r1d.py: 13/13 PASS.
- tests/probe_montos_r1i.py (nueva): OK — rangos reales colapsan, IDs intactos.
- Re-auditoría prefijos (scripts/_diag_prefijos_dl9.py): 0 huérfanos.

### 1.5 E2E DL9 + F5 post-fix (pagado, con permiso del usuario)
- scripts/_diag_dl9_guardrail.py post-fix: guardrail_interceptado=FALSE,
  respuesta sustantiva fundada en NOM-035, costo $0.0157.
- **F5 completa: 10/10 BIEN, INDICE 100.00%, costo $0.1593** (baseline _17/_18
  era 9/10; los otros 9 NO regresionaron). DL9: BIEN, núcleo NOM_035 recuperado.

### 1.6 FASE 6 CORPORATIVO — investigación $0 avanzada
- corpus/CORPORATIVO/raw_pdfs/ tiene 11 PDFs de Cámara de Diputados, TODOS
  vigentes (verificado leyendo headers, §5.7): CCom 291pp (últ. ref. 14-11-2025),
  CFPC 129pp (07-06-2021), LCM 103pp (14-11-2025), LFCE 86pp (14-11-2025),
  LFPPI 116pp (03-04-2026), LGSC 39pp (16-04-2025), LGSM 63pp (20-10-2023),
  LGTOC 118pp (26-03-2024), LIC 321pp (14-11-2025), LIE 57pp (27-05-2024),
  LMV 234pp (14-11-2025). Probes: scripts/_probe_corp_headers.py y
  scripts/_probe_corp_vigencia.py.
- CONSTITUCION chunks disponibles para cross-APPEND: Art 25→8, Art 26→4,
  Art 27→170, Art 28→6 (pattern skill paso-cero-rama-nueva §1.4: filtrar por
  articulo, re-etiquetar ciudad/tags, APPEND con backup).
- NOTA: el skill sugiere Arts 25-28 para corporativo; Art 27 (170 chunks) es
  mayormente tenencia de la tierra/expropiación — revisar si conviene completo
  o filtrado (decisión de la próxima sesión, $0).

═══════════════════════════════════════════════════════════════════════════════
## 2. SIGUIENTE ACCIÓN (orden)
═══════════════════════════════════════════════════════════════════════════════

### PASO A — Commit selectivo ($0, NO gasta). ⚠️ OJO con search.py.
search.py TIENE HUNKS SIN COMMITTEAR DEL TRACK FISCAL (P1-FIX, handoff _18 §5:
"NO tocar"). Commitear SOLO el hunk R1i (buscar `(?<![A-Za-z0-9])` / bloque de
comentario "R1i (Ago 2026, DL9 LABORAL)"; está en la región ~L1719-1740, lejos
de los hunks FISCAL). Usar `git add -p search.py` o generar un patch del hunk.
Archivos a commitear:
  router/legal_ids.py          (R1h + R1i, +~120 líneas)
  search.py                    (SOLO hunk _PAT_RANGO_DASH R1i)
  scripts/_diag_prefijos_dl9.py      (auditoría $0, venía de _18)
  scripts/_eval_laboral_f5.py        (eval F5 con diag_guard)
  scripts/_diag_dl9_guardrail.py     (diag DL9, nuevo)
  tests/probe_montos_r1i.py          (probe nueva)
  HANDOFF_LABORAL_2026-08-31_19.md
Opcionales: scripts/_probe_openrouter.py, scripts/_migrate_env_openrouter.py
(bitácora migración OR, de _18), scripts/_probe_corp_headers.py,
scripts/_probe_corp_vigencia.py (investigación F6).
NO commitear: backups (*.bak_*), HANDOFF_FISCAL_*, tests/probe_p1_*, nada del
track FISCAL.

### PASO B — PLAYBOOK §6 ($0, obligatorio AGENTS.md #5): registrar R1h + R1i
en docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md sección 6 (bug → causa raíz → fix →
verificación → transferibilidad). R1h ya cubrió COMEX/B2B/JURIS de un golpe
(27 familias); R1i es universal (extractor + montos). Plantilla de entrada en §4.

### PASO C — GATE VIAL (decisión de usuario): legal_ids.py + search.py son
código COMPARTIDO. Las probes $0 salieron verdes (18/18, 13/13, montos OK);
AGENTS.md #1 dice que el harness vial de 12 casos (~$0.48) SOLO es obligatorio
si las probes $0 dejan duda. Preguntar al usuario: ¿commitear directo con
probes verdes o correr el harness vial primero? Default sugerido: commitear.

### PASO D — FASE 6: montar rama CORPORATIVO (skill paso-cero-rama-nueva).
Regla de oro: corpus COMPLETO primero → FIX-B → probes $0 → slang → eval pagada.
Ya adelantado: 11 PDFs vigentes en raw (§1.6). Secuencia:
1. Decidir rama(s): ¿CORPORATIVO base + CORPORATIVO-JURISPRUDENCIA separado?
   (patrón FISCAL-SAT). MVP propuesto: "¿qué necesito para constituir una
   SA de CV y qué responsabilidades tiene el administrador único?"
2. Crear 07-index/CORPORATIVO/ (6 JSON, router/ciudades.py::paths_ciudad).
3. APPEND de los 11 PDFs vía pipeline.py fases 1/3/4/5/7 (chunker
   chunking_legal_semantico_v2 para leyes/códigos; embeddings locales $0).
   NO usar nunca _preprocess_noms.py/_chunk_numeral_core (VIALES).
4. Cross-APPEND Constitución Arts 25-28 (revisar Art 27).
5. FIX-B (re-derivar articulo SOLO del encabezado [Art. N], nunca del cuerpo),
   tags ["corporativo","ley"], tipo_documento por doc.
6. Probes $0 (integridad ntotal, recuperabilidad, mismatch <4%, determinismo).
7. Slang corporativo (~5-10 entradas).
8. Eval pagada F5 (~$0.15, pedir OK).
Jurisprudencia corporativa = fase aparte (índice -JURISPRUDENCIA), SOLO con el
FAISS base verde. NOMs NO van aquí (NOM-035 es LABORAL).

¿GASTA? Pasos A/B/C $0. Paso D: fases 1-7 $0 salvo la eval final (~$0.15) y el
harness vial opcional (~$0.48). Pedir OK antes de cada gasto (AGENTS.md #3).

═══════════════════════════════════════════════════════════════════════════════
## 3. CÓMO VERIFICAR SIN GASTAR (tras el arranque)
═══════════════════════════════════════════════════════════════════════════════
ANTHROPIC_API_KEY="" ./venv/bin/python router/legal_ids.py            # autotest
ANTHROPIC_API_KEY="" ./venv/bin/python tests/probe_parser_ids_global.py  # 18/18
ANTHROPIC_API_KEY="" ./venv/bin/python tests/probe_noregresion_r1d.py    # 13/13
./venv/bin/python tests/probe_montos_r1i.py                              # montos
ANTHROPIC_API_KEY="" ./venv/bin/python scripts/_diag_prefijos_dl9.py | tail -2  # 0 huérfanos
(Todo lo anterior sin llave = $0. La re-corrida DL9 sola cuesta ~$0.015.)

═══════════════════════════════════════════════════════════════════════════════
## 4. PLANTILLA ENTRADA PLAYBOOK (para PASO B, copy-paste y adaptar)
═══════════════════════════════════════════════════════════════════════════════
### R1h/R1i (2026-08-31) — veto-falso del guardrail sobre IDs de colección
- BUG: LABORAL DL9 declinaba con retrieval verde. Dos capas: (1) el extractor
  no cosechaba IDs con prefijo tras palabra-guía ni hermanos de lista de cita;
  (2) _normalizar_montos reescribía 'NOM035STPS2018-5.3' → '...2018 a 5.3'
  ANTES de la extracción.
- CAUSA RAÍZ: clase R1x (formato de ID); variante extractor + normalizador.
- FIX: router/legal_ids.py (R1i extractor: _TOK_PREFIJADO, lista de cita,
  _RE_ID_COLECCION global) + search.py (_PAT_RANGO_DASH lookbehind
  (?<![A-Za-z0-9])). Permit-only; guards anti-alucinación intactos.
- VERIFICACIÓN: autotest + 18/18 parser + 13/13 R1d + probe montos nueva;
  E2E DL9 verde ($0.0157); F5 LABORAL 10/10 ($0.1593).
- TRANSFERIBLE: SÍ — R1h ya cubrió 27 familias en LABORAL/COMEX/B2B/JURIS;
  R1i es universal. Lección: cualquier normalizador de texto que corra ANTES
  del extractor puede destruir tokens; el lookbehind debe excluir letras Y
  dígitos (el regex puede arrancar a mitad de número).

═══════════════════════════════════════════════════════════════════════════════
## 5. EVIDENCIA DE PROBES (verbatim) — todo $0 salvo lo marcado
═══════════════════════════════════════════════════════════════════════════════

### 5.1 F5 PRE-fix (baseline de esta sesión, $0.1446)
Comando: `./venv/bin/python scripts/_eval_laboral_f5.py`
```
Total: 10 | BIEN(1.0): 9 | RETRIEVAL_POBRE(0.5): 0 | MAL(0.0): 1
Puntos: 9.0/10  INDICE: 90.00%  Costo: $0.1446
DL1..DL8,DL10 BIEN | DL9 MAL_FALLO_TOTAL 0.0 Cob 1.00 $0.0000
MAL: ['DL9']
```

### 5.2 Diag DL9 — razón del veto (scripts/_diag_dl9_guardrail.py, ~$0.015)
```
guardrail_razon: "articulos citados ['030', '035', 'NOM030', 'NOM035'] no
encontrados en contexto (contexto tiene: ['12', '12.46', '5', '5.3', '5.8',
'7', '7.1', '7.5', '7.6', '7.8', '7.9', 'NOM035STPS2018-12.46',
'NOM035STPS2018-5.3', ...])"
BORRADOR DESCARTADO: "... FUENTE: Art. NOM035STPS2018-7.1, 5.3, 5.8, 7.6, 7.8,
7.9 — NOM-035-STPS-2018"   ← cita CORRECTA, extractor la perdía
```

### 5.3 Demo causa raíz capa 2 ($0)
Comando: `./venv/bin/python /tmp/_diag_montos_destruye.py`
```
tras _normalizar_montos:
   fuente: art. nom035stps2018 a 5.3, 5.8, 7.1, 7.8, 7.9 — nom-035-stps-2018
DESTRUYE el ID compuesto: True
```

### 5.4 Probes $0 post-fix (una sola corrida tras el fix final)
```
COMPILE-OK
PROBE MONTOS R1i: OK — rangos reales colapsan, IDs compuestos intactos
AUTOTEST legal_ids: OK (norm + formas + anti-leak + R2 extractor + clave-aware)
RESUMEN: 18/18 checks PASS  (probe_parser_ids_global, no-regresión vial)
RESUMEN: 13/13 casos PASS   (probe_noregresion_r1d)
```

### 5.5 E2E DL9 post-fix (~$0.0157)
Comando: `./venv/bin/python scripts/_diag_dl9_guardrail.py`
```
=== USO ===
 "input_tokens": 3368, "output_tokens": 376, "costo_usd": 0.015744,
 "guardrail_interceptado": false
=== RESPUESTA ENTREGADA (extracto) ===
VEREDICTO: El patrón incumple obligaciones diferenciadas por tamaño: centros de
16–50 trabajadores deben identificar y analizar factores de riesgo psicosocial;
los de más de 50 trabajadores deben además evaluar el entorno organizacional...
```

### 5.6 F5 POST-fix (pagada, con permiso del usuario, $0.1593)
Comando: `./venv/bin/python scripts/_eval_laboral_f5.py`
```
Total: 10 | BIEN(1.0): 10 | RETRIEVAL_POBRE(0.5): 0 | MAL(0.0): 0
Puntos: 10.0/10  INDICE: 100.00%  Costo: $0.1593
DL1  BIEN $0.0167 | DL2  BIEN $0.0171 | DL3  BIEN $0.0133 | DL4 BIEN $0.0163
DL5  BIEN $0.0159 | DL6  BIEN $0.0163 | DL7  BIEN $0.0138 | DL8 BIEN $0.0188 (cob 0.50)
DL9  BIEN $0.0148 | DL10 BIEN $0.0164
MAL: []   RETRIEVAL_POBRE: []
```
DL9 en jsonl: veredicto BIEN, guardrail_interceptado false, núcleo
['NOM_035_STPS_2018'], respuesta fundada (STPS/PROFEDET, obligaciones por tamaño).

### 5.7 Vigencia CORPORATIVO ($0, scripts/_probe_corp_vigencia.py)
```
CCom   291pp  Última Reforma DOF 14-11-2025
CFPC   129pp  Última Reforma DOF 07-06-2021
LCM    103pp  Última Reforma DOF 14-11-2025
LFCE    86pp  Última Reforma DOF 14-11-2025
LFPPI  116pp  Última Reforma DOF 03-04-2026
LGSC    39pp  Última Reforma DOF 16-04-2025
LGSM    63pp  Última Reforma DOF 20-10-2023
LGTOC  118pp  Última Reforma DOF 26-03-2024
LIC    321pp  Última Reforma DOF 14-11-2025
LIE     57pp  Última Reforma DOF 27-05-2024
LMV    234pp  Última Reforma DOF 14-11-2025
```
Todos headers "CÁMARA DE DIPUTADOS DEL H. CONGRESO DE LA UNIÓN" (fuente oficial).

═══════════════════════════════════════════════════════════════════════════════
## 6. ESTADO GIT
═══════════════════════════════════════════════════════════════════════════════
Sin commitear (este track, commitear en PASO A):
  M router/legal_ids.py  (R1h + R1i, ~+120/-1)
  M search.py            (⚠️ MEZCLADO: hunk R1i ~L1719-1740 + hunks FISCAL P1-FIX)
  ?? scripts/_eval_laboral_f5.py, scripts/_diag_prefijos_dl9.py,
     scripts/_diag_dl9_guardrail.py, tests/probe_montos_r1i.py,
     scripts/_probe_corp_headers.py, scripts/_probe_corp_vigencia.py,
     scripts/_probe_openrouter.py, scripts/_migrate_env_openrouter.py,
     HANDOFF_LABORAL_2026-08-31_18.md, HANDOFF_LABORAL_2026-08-31_19.md
Track FISCAL (NO tocar, NO commitear): M scripts/_bateria_palanca2_fiscal.py,
  M tests/reporte_palanca2_fiscal.txt, ?? HANDOFF_FISCAL_2026-08-12_{8..12}.md,
  ?? tests/probe_p1_*.py, y los hunks P1-FIX dentro de search.py.
Backups físicos (NO commitear): router/legal_ids.py.bak_r1h_20260831 (copia
  POST-fix, la reversibilidad real es git checkout), router/legal_ids.py.bak_r1i_20260831.

═══════════════════════════════════════════════════════════════════════════════
## 7. PITFALLS APRENDIDOS ESTA SESIÓN
═══════════════════════════════════════════════════════════════════════════════
1. TRAMPA offline-vs-pipeline: las probes offline del extractor daban verde pero
   el pipeline vetaba, porque validar_groundedness pasa la respuesta por
   _normalizar_montos() ANTES de extraer. SIEMPRE probar el texto YA NORMALIZADO
   como lo ve validar_groundedness (respuesta_n).
2. Lookbehind `(?<![A-Za-z])` INSUFICIENTE contra tokens alfanuméricos: el regex
   puede arrancar a mitad del número ('NOM...2018-5' → match en '018-5'). El
   lookbehind debe excluir letras Y dígitos: `(?<![A-Za-z0-9])`.
3. En listas de cita ('Art. X, 5.3, 5.8'), NO cosechar entero pelado tras coma
   (años/montos/días de prosa) — solo formas distintivas.
4. La eval F5 ahora guarda diag_guard en el jsonl: ante un decline $0, leer ahí
   la razón y el borrador descartado antes de re-gastar.
5. search.py acumula cambios sin committear de VARIOS tracks: verificar SIEMPRE
   `git diff` antes de commitear; este track solo posee el hunk R1i.
6. Notificaciones de background pueden llegar tarde (la notif de la F5 pre-fix
   llegó cuando ya corría la post-fix): guiarse por session_id, no por orden de
   llegada.
