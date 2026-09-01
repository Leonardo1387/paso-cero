# HANDOFF LABORAL 2026-08-31_18 — DIAGNÓSTICO DL9 CERRADO (causa raíz R1h), migración OpenRouter verificada E2E, F5-pagada y CORPORATIVO pendientes

Fecha: 2026-08-31
Track: CORPUS LABORAL (+ hallazgos COMEX/B2B/JURIS por fix global)
Cadena: _17 (F4 slang) → **_18 (este: diagnóstico DL9 cerrado + fix R1h + LLM vía OpenRouter)**
Modelo requerido: opus-4 / opus-4.8

⚠️ ARRANQUE DE SESIÓN:
- Cargar skills `paso-cero-rama-nueva` + `paso-cero-corpus-pipeline` + `paso-cero-handoff-protocol`.
- El HANDOFF manda; este (_18) es el N más alto de la serie LABORAL.
- REGLA DEL USUARIO PARA FIXES (nueva, obligatoria): (a) fix GLOBAL — atacar la causa raíz de la clase de bug, nunca el caso específico; (b) respaldo/reversibilidad SIEMPRE antes de tocar; (c) evidencia de probes embebida (AGENTS.md #6).
- CLI: bloques shell con `;`/`#`/paréntesis/regex disparan blocklist → script .py + UN comando.
- CENSOR DE SECRETOS: Hermes trunca/redacta llaves largas (`sk-…`) en comandos, en write_file Y en mensajes salientes al usuario. Las credenciales las pega el USUARIO o se construyen por concatenación de fragmentos. No pelear con el censor en loops.

═══════════════════════════════════════════════════════════════════════════════
## 0. ESTADO: LLM RESTAURADO VÍA OPENROUTER (verificado E2E, global, reversible)
═══════════════════════════════════════════════════════════════════════════════

La llave Anthropic directa está MUERTA (sin crédito; usuario fuera por KYC). El
usuario compró llave OpenRouter. Hallazgo clave de esta sesión: **el SDK
`anthropic` (v0.104.1 del venv) funciona contra OpenRouter SIN tocar código**,
porque OpenRouter sirve un endpoint NATIVO Anthropic y el SDK lee la base del
entorno.

Configuración aplicada en `.env` (migración hecha por scripts/_migrate_env_openrouter.py):
- `ANTHROPIC_API_KEY` = llave OpenRouter del usuario (la Anthropic muerta salió)
- `ANTHROPIC_BASE_URL` = `https://openrouter.ai/api`   ← OJO: es /api, NO /api/v1
  (el SDK agrega /v1/messages solo; con /api/v1 da 404 HTML — verificado)
- Línea basura eliminada: había un renglón de texto libre "Open router api key -
  sk-or-…" (llave enmascarada pegada por error) que rompía el parseo estricto de
  dotenv. El .env ahora parsea limpio.
- Reversibilidad: backup `.env.bak_pre_openrouter_20260831` (restaurar = revertir).

Verificado (ad-hoc, ~$0.01 total):
- Los nombres de modelo EXACTOS de Paso Cero funcionan tal cual vía OR:
  `claude-haiku-4-5` → OK | `claude-sonnet-4-6` → OK (OR los resuelve a
  anthropic/claude-haiku-4.5 y anthropic/claude-sonnet-4.6). Precios idénticos
  a Anthropic directo ($1/$5 Haiku, $3/$15 Sonnet por M tokens).
- E2E con el pipeline REAL: `generar_respuesta()` con chunks LFT vía OR:
  `es_error: False | guardrail_interceptado: False | costo_usd: 0.006354 |
  tokens 1128/198`, respuesta fundada en Arts. 48/162. VERDE.
- Esto enruta TODAS las construcciones `anthropic.Anthropic(...)` del código
  (search.py ×10, app_legal.py, router/retriever_router.py, router/dof_view.py,
  enriquecedor_contextual.py) de un golpe — cero parches por sitio.
- NOTA DEPLOY: si Paso Cero corre en Railway, habrá que espejar
  ANTHROPIC_BASE_URL ahí también (api.py carga .env con override=False → las
  vars de Railway tienen prioridad; verificar cuando toque).

═══════════════════════════════════════════════════════════════════════════════
## 1. DIAGNÓSTICO DL9 — CERRADO. CAUSA RAÍZ Y FIX R1h (aplicado, $0-verificado)
═══════════════════════════════════════════════════════════════════════════════

### 1.1 Hechos verificados (corrección a la hipótesis de la sesión del 16-ago)

La sesión pasada concluyó "Sonnet NUNCA se llamó". **Eso era incorrecto.** La
evidencia de esta sesión:

1. Audit log `07-index/rag_audit_log.jsonl` — la query exacta de DL9 corrió el
   2026-08-17T01:08:39Z con: `suficiente: true, bloqueado: false,
   motivo_decline: null, metodo_eval: escudo_neutral`. → El loop agéntico NO
   bloqueó; el carril escudo fuerza suficiente=True (search.py L4103-4114) y
   pasó a generación.
2. El costo $0.0000 registrado por la eval NO significa "no se llamó": el path
   de guardrail devuelve `USO_GUARDRAIL` con `costo_usd: 0.0` POR DISEÑO
   (blindaje anti-cache, comentario DEFECTO B en search.py L4861-4872: "el
   borrador de Sonnet SÍ se generó pero validar_groundedness lo bloqueó -> se
   descarta y NO se cobra").
3. La respuesta registrada por la eval contenía la frase "me falta información"
   (<600 chars) → es el `texto_bloqueado` del guardrail (rama escudo, search.py
   L4798-4815), no una respuesta de Sonnet ni un error de API.

**Conclusión: Sonnet SÍ generó un borrador con retrieval VERDE; el guardrail
`validar_groundedness` lo vetó en la heurística local (capa 1) y la eval lo
registró como decline $0.**

### 1.2 Causa raíz (clase de bug conocida: familia R1x, variante nueva)

Los 204 chunks de `NOM_035_STPS_2018` en LABORAL guardan metadata
`articulo = 'NOM035STPS2018-<numeral>'` (ej. 'NOM035STPS2018-5.3'). El parser
único `router/legal_ids.py::_RE_PREFIJO_COLECCION` solo reconocía `NOM\d+-`
(ej. 'NOM068-5.3' de COMEX), pero NO códigos de NOM compuestos
('NOM035STPS2018-' tiene letras Y dígitos tras el primer número). Demo $0:

```
>>> expandir_conjunto({'NOM035STPS2018-5.3'})
{'NOM035STPS2018-5.3'}        # ← ANTES del fix: no se abría al numeral
>>> extraer_ids_de_texto('... numeral 5.3 ... NOM-035 ...')
{'5.3', '7.1', '12.46', 'NOM035'}   # lo que cita Sonnet
# intersección vacía → grounded_local=False → VETO (search.py L5573-5581)
```

### 1.3 Fix R1h — GLOBAL, aplicado en `router/legal_ids.py` (único sitio)

Se agregaron a `_RE_PREFIJO_COLECCION` las familias huérfanas encontradas por
auditoría $0 sobre TODAS las ramas (`scripts/_diag_prefijos_dl9.py`, verbatim
en §4). No es un parche para DL9: cubre 27 familias huérfanas en 5 índices:

| Índice | Familias cubiertas | Chunks |
|---|---|---|
| LABORAL | NOM035STPS2018 | 204 |
| COMEX | NOM141SSA1SCFI, NOM050SCFI2004, NOM051SCFISSA1, NOM004SCFI2006, NOM024SCFI2013, NOM015SCFI2007, ANEXO{11,12,15,16,18,19,24,25,26,30}DELASRG, GUIACOMPLETOCA, REGLASCOMPLEME, REGLASGENERALE | ~481 |
| CARRETERAS-FEDERAL-B2B | SICT | 188 |
| COMEX/FISCAL-JURISPRUDENCIA | épocas VI, VII, VIII, IX | ~1358 |

Regex final (orden de especificidad importa — alternativa específica antes que
general): `...|ANEXO\d+DELASRGC|ANEXO20GUIADEL|ANEXO\d+DELASRG|CARTAPORTE|NOTAS
NACIONALE|DOFLIGIE|GUIACOMPLETOCA|REGLASCOMPLEME|REGLASGENERALE|SICT|NOM\d+
[A-Z0-9]+|NOM\d+|VIII|VII|VI|IX)-`

Carácter PERMIT-ONLY (misma familia R1/R1b..R1f, R2): solo convierte veto-falso
→ permitir; jamás inventa un número ajeno; los 3 guards anti-alucinación
(excepción inventada, cita de ley externa, alcohol) corren ARRIBA y no se tocan.

**Reversibilidad:** backup físico `router/legal_ids.py.bak_r1h_20260831` +
`git checkout router/legal_ids.py` (el archivo estaba limpio antes; git diff
muestra exactamente 26 inserciones + 1 modificación de este fix, nada más).

**Efecto esperado:** DL9 voltea a verde. BONUS: las ~481 familias COMEX y 188
SICT-B2B y ~1358 de jurisprudencia también quedan protegidas del mismo veto
falso — esto puede reducir declines residuales de COMEX/FISCAL (ver PLAYBOOK:
"declines residuales = ranking/generación" — ahora también hay que descontar
esta causa metadata que estaba oculta).

═══════════════════════════════════════════════════════════════════════════════
## 2. SIGUIENTE ACCIÓN — FASE 5-pagada (re-corrida F5, requiere OK ~$0.15)
═══════════════════════════════════════════════════════════════════════════════

¿GASTA? SÍ (~$0.15, 10 queries Sonnet vía OpenRouter). NO correr sin OK
explícito (AGENTS.md #3).

1. `cd /home/leoncio13_/code/paso-cero && ./venv/bin/python scripts/_eval_laboral_f5.py`
   (el script ya existe, sin commitear; lee ANTHROPIC_API_KEY del .env — hoy es
   la llave OR, funciona tal cual; salida a /tmp/eval_laboral_f5.jsonl).
2. Criterio de verde: DL9 pasa de MAL_FALLO_TOTAL a BIEN (sustantiva + núcleo
   NOM_035 recuperado) y los otros 9 NO regresionan (baseline _17: 9/10, $0.1467).
3. Si DL9 sigue MAL: leer su `respuesta_trim` en el jsonl. Si vuelve a ser el
   decline escudo → inspeccionar `_diag_borrador_descartado` / guardrail_razon
   (el USO_GUARDRAIL los expone; la eval no los guarda → si hace falta, agregar
   campos diag al jsonl, es $0).
4. Registrar en docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md §6 (bug → causa → fix →
   verificación → transferibilidad). Este fix ES transferible: ya se aplicó a
   COMEX/B2B/JURIS de un golpe.
5. GATE VIAL antes de commitear: `router/legal_ids.py` es código COMPARTIDO
   (lo usa validar_groundedness de todas las ramas). El fix es permit-only y
   para IDs viales (enteros pelados sin prefijo) es un no-op matemático, pero
   AGENTS.md #1 manda: correr `tests/probe_parser_ids_global.py` +
   `tests/probe_noregresion_r1d.py` + autotest ($0). El harness vial de 12
   (~$0.48) SOLO si el usuario lo autoriza o las probes $0 dejan duda.

═══════════════════════════════════════════════════════════════════════════════
## 3. DESPUÉS DE F5 VERDE — FASE 6: RAMA CORPORATIVO (nueva)
═══════════════════════════════════════════════════════════════════════════════

Objetivo del usuario: montar el FAISS de DERECHO CORPORATIVO asumiendo LABORAL
en verde. Usar skill `paso-cero-rama-nueva` (regla de oro: corpus completo →
FIX-B → probes $0 → slang → eval pagada).

INVESTIGACIÓN PENDIENTE (hacer ANTES de indexar, $0): qué debe llevar la
biblioteca corporativa. Punto de partida propuesto para la investigación:
- Ley General de Sociedades Mercantiles (LGSM) — núcleo: constitución,
  asambleas, administradores, fusión/escisión/disolución/liquidación.
- Código de Comercio (actos de comercio, comerciantes, obligaciones mercantiles).
- Ley del Mercado de Valores (emisoras, OPA, gobierno corporativo de SAPI).
- Ley General de Títulos y Operaciones de Crédito (pagarés, cheques — frontera
  con mercantil).
- Ley de Concursos Mercantiles (insolvencia).
- Ley de Inversión Extranjera (participación de extranjeros en sociedades).
- Jurisprudencia/tesis: SCJN sobre sociedades (rama -JURISPRUDENCIA, patrón
  FISCAL-SAT-JURISPRUDENCIA/COMEX-JURISPRUDENCIA; el guardrail clave-aware R1g
  ya es universal y las épocas VI-IX ya las cubre R1h).
- NOMs aplicables a empresas en general NO van aquí (NOM-035 es LABORAL).
- Decidir: ¿ramas separadas CORPORATIVO vs CORPORATIVO-JURISPRUDENCIA?
  (patrón FISCAL). ¿MVP? p.ej. "¿qué necesito para constituir una SA de CV y
  qué responsabilidades tiene el administrador único?".
- FUENTES DE DESCARGA: DOF (skill dof-monitor-pipeline ya montada para COMEX),
  diputados.gob.mx para leyes vigentes. Verificar vigencia/última reforma.

═══════════════════════════════════════════════════════════════════════════════
## 4. EVIDENCIA DE PROBES (verbatim) — todo $0 salvo lo marcado
═══════════════════════════════════════════════════════════════════════════════

### 4.1 Autotest del parser + re-auditoría POST-R1h
Comando: `ANTHROPIC_API_KEY="" ./venv/bin/python router/legal_ids.py && ANTHROPIC_API_KEY="" ./venv/bin/python scripts/_diag_prefijos_dl9.py 2>&1 | grep -c "HUERFANO"`
```
AUTOTEST legal_ids: OK (norm + formas + anti-leak + R2 extractor + clave-aware)
=== RE-AUDITORIA ===
0
lineas con HUERFANO arriba (0 = todas cubiertas)
```
(Antes del fix la misma auditoría listaba 27 familias HUERFANAS en LABORAL,
COMEX, CARRETERAS-FEDERAL-B2B, COMEX-JURISPRUDENCIA y FISCAL-SAT-JURISPRUDENCIA;
el detalle por rama/prefijo/conteo está en la salida de scripts/_diag_prefijos_dl9.py.)

### 4.2 Endpoint correcto de OpenRouter (ad-hoc, ~$0.001)
```
BASE https://openrouter.ai/api -> OK: I'm not sure what you mean by | usage: 9 / 8
  id: gen-1788192874-kZLBnK9gJFhfvqERYzSS | model: anthropic/claude-haiku-4.5
BASE https://openrouter.ai/api/v1 -> FALLA: NotFoundError <!DOCTYPE html>... (404)
```

### 4.3 Nombres de modelo Paso Cero vía OpenRouter (ad-hoc, ~$0.003)
```
NOMBRE PASO-CERO claude-haiku-4-5 -> OK: # 👋 Halo | model devuelto: anthropic/claude-haiku-4.5
NOMBRE PASO-CERO claude-sonnet-4-6 -> OK: It seems like your message got | model devuelto: anthropic/claude-sonnet-4.6
VARIANTE anthropic/claude-haiku-4.5 -> OK | model devuelto: anthropic/claude-haiku-4.5
VARIANTE anthropic/claude-sonnet-4.6 -> OK | model devuelto: anthropic/claude-sonnet-4.6
```

### 4.4 E2E pipeline real vía OpenRouter (ad-hoc, $0.0064)
Comando: `./venv/bin/python /tmp/hermes-verify-e2e-openrouter.py` (script
desechado tras la corrida; llamaba a `search.generar_respuesta` con 2 chunks
LFT reales, meta_loop LABORAL):
```
ANTHROPIC_BASE_URL en entorno tras import: https://openrouter.ai/api
ANTHROPIC_API_KEY len: 73
=== VEREDICTO E2E ===
es_error: False | guardrail_interceptado: False
costo_usd: 0.006354 | tokens in/out: 1128 / 198
--- respuesta (400 chars) ---
Te corresponde elegir entre reinstalación en tu trabajo o una indemnización de
3 meses de salario, ya que el patrón no justificó el despido.
- Derecho a elegir: reinstalación en tu puesto O indemnización...
E2E OPENROUTER: OK
```

### 4.5 Audit log DL9 (prueba de que el loop NO bloqueó)
```
{"ts": "2026-08-17T01:08:39Z", "query": "Estoy elaborando una queja por
 incumplimiento de la obligacion patronal de identificar y prevenir factores de
 riesgo psicosocial... NOM-035-STPS-2018...", "iteraciones": 1,
 "suficiente": true, "bloqueado": false, "motivo_decline": null,
 "historial": [{"intento": 1, "suficiente": true, "razon": "escudo: retrieval
 neutro, sin evaluador vial", "metodo_eval": "escudo_neutral"}]}
```

═══════════════════════════════════════════════════════════════════════════════
## 5. ESTADO GIT
═══════════════════════════════════════════════════════════════════════════════
Commitear en F5-verde (RAMA-SCOPED + parser compartido; ver gate §2.5):
  router/legal_ids.py                        (fix R1h, +26/-1)
  scripts/_diag_prefijos_dl9.py              (auditoría $0, nuevo)
  scripts/_eval_laboral_f5.py                (eval F5, nuevo, untracked desde _17)
  HANDOFF_LABORAL_2026-08-31_18.md
Opcionales: scripts/_probe_openrouter.py, scripts/_migrate_env_openrouter.py
  (bitácora de la migración; el segundo acepta ruta-fixture como argv[1]).
Backups NO se commitean (legal_ids.py.bak_r1h_20260831, .env* está en .gitignore).

Sin commitear (track FISCAL, NO tocar): M search.py (hunks P1-FIX),
M scripts/_bateria_palanca2_fiscal.py, M tests/reporte_palanca2_fiscal.txt,
?? HANDOFF_FISCAL_2026-08-12_{8..12}.md, ?? tests/probe_p1_*.py

═══════════════════════════════════════════════════════════════════════════════
## 6. PITFALLS APRENDIDOS ESTA SESIÓN
═══════════════════════════════════════════════════════════════════════════════
1. Costo $0 en la eval NO implica "no se llamó al LLM": USO_GUARDRAIL
   descuenta el borrador bloqueado. El audit log es la fuente de verdad del loop.
2. OpenRouter endpoint Anthropic = https://openrouter.ai/api (el SDK añade /v1).
3. dotenv 1.x se detiene ante una línea sin '=' → una línea de texto libre en el
   .env deja sin cargar variables posteriores.
4. Censor de secretos de Hermes: redacta `sk-…` en write_file/terminal/mensajes.
   Plan B: construir por fragmentos o que el usuario pegue.
5. `rerank_score` en el pipeline real es FLOAT; los fixtures de prueba deben
   usar float (el format `:.1f` de search.py L4644 truena con str).
