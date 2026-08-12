# HANDOFF_FIX_GLOBAL_2026-08-07_19 — FASE 3 (ejes $0) y FASE 4 (batería Sonnet) EJECUTADAS. Parser único R2 CONFIRMADO en producción. Siguiente: pulir GENERACIÓN (2 defectos concretos del template de decline + corto-circuito $0).

> Para retomar: sesión NUEVA y di **"lee HANDOFF_FIX_GLOBAL_2026-08-07_19 y arranca la FASE 5 (fix del template de decline que mete claves de tesis dentro de 'los Art.' + diagnóstico del corto-circuito $0 en F2/C4/C5). Diagnóstico $0 primero, pídeme OK antes de re-correr la batería Sonnet."**
> Autocontenido. Sucede a HANDOFF_FIX_GLOBAL_2026-08-07_18 (FASES 1–3) y _17 (FASES 1–2). Handoffs numerados: el número más alto manda (AGENTS.md §2).

---

## 0. LEE ESTO PRIMERO (reglas de la casa)
- **$0 primero (AGENTS.md §3):** editar archivos/skills NO gasta. FASE 5 diag es $0. Re-correr batería Sonnet GASTA (~$0.12) → pedir OK explícito ANTES.
- **NO tocar vial.** Verificado de nuevo esta sesión (probe global 18/18 + e2e 6/6): `extraer_ids_de_texto("art 62") == {"62"}`, CDMX grounded sin regresión.
- **NO reindexar ninguna rama.** El fix R2 es de lectura (guardrail). `pipeline.py` fase5/7 hace REBUILD por ciudad (BORRA+reconstruye) → peligro.
- **NO guardar en memoria** (llena).
- **NO celebrar métricas parciales.** Estándar: 10/10 fundado + citó tesis + 0 alucinación. Declinar honesto es piso, no techo.
- **AGENTS.md §6 (NUEVO, esta sesión):** todo handoff con veredicto verde/rojo DEBE embeber comando exacto + salida verbatim de cada probe. Ver §7 de este doc (cumple la regla).

---

## 1. QUÉ SE HIZO EN ESTA SESIÓN (FASES 3–4 EJECUTADAS)

### FASE 3 — Diagnóstico $0 de ejes (NUEVO `scripts/_diag_fase3_ejes.py`)
Objetivo (#18 §3): separar DÓNDE está el trabajo real en las 10 queries de jurisprudencia
(5 FISCAL-SAT + 5 COMEX) SIN gastar. Por query mide 3 ejes usando SOLO FAISS+BM25+RRF +
tesis gated (`_recuperar_tesis_juris`), key en blanco:
  1. **RETRIEVAL** — ¿el pool trae ≥1 tesis (el criterio a citar)?
  2. **GUARDRAIL** — ¿`validar_groundedness` valida por método LOCAL una respuesta que cita lo que SÍ está en el pool, sin falso-bloqueo?
  3. **SONNET** — resto: hueco genuino de generación.

**RESULTADO: 10/10 → eje SONNET.** Retrieval verde en las 10 (12 ley + 6 tesis por query),
guardrail verde en las 10 (100% método LOCAL: heuristica_local + clave_aware_local, 0
falso-bloqueo). CONCLUSIÓN: la infra (recuperación + guardrail R2) YA NO es el cuello de
botella. El trabajo restante es de GENERACIÓN. Salida completa en §7-C.

Ruta $0 confirmada: `S.buscar(query, filtro_ciudad, api_key="", _skip_reranker=True)` (key
vacía → QE estático sin Haiku; skip_reranker → sin reranker Haiku) + `S._recuperar_tesis_juris`
(embeddings locales). CERO llamadas API — verificado por invariante "todos los veredictos por
método LOCAL" (verificador ad-hoc 6/6, §7-D).

### FASE 4 — Batería Sonnet acotada (`scripts/_spotcheck_tesis_10.py`, GASTÓ ~$0.1218)
Corrida UNA vez con OK del usuario. RESUMEN crudo: 10/10 queries con ≥1 tesis en pool, 26
chunks-tesis totales. PERO el análisis fila-por-fila (§7-E) destapa que el resumen crudo
ESCONDE matices — NO es 10/10 fundado-y-citando todavía:

| tag | costo | tesis_pool | citó_tesis | declinó | veredicto real |
|-----|-------|-----------|-----------|---------|----------------|
| F1-EFOS | $0.0144 | 2 | S | N | fundado, cita XXIII.1o.1 A; menciona 2a./J.78/2019 PERO marcada "no transcrita en contexto" (honesto, no fundamento) |
| F2-congelamiento | $0.0000 | 2 | (S) | **S** | **DEFECTO**: decline con $0.0000 pese a suficiente=True; template mete claves DENTRO de "los Art. PR.A.C.CN. J/7 A…" |
| F3-CSD | $0.0155 | 2 | S | N | fundado |
| F4-IVA | $0.0161 | 2 | S | N | fundado |
| F5-resp-solidaria | $0.0126 | 2 | S | N | fundado |
| C1-PAMA | $0.0231 | 4 | **N** | N | fundado en LEY (Art.150/153 LA), NO citó ninguna de las 4 tesis del pool |
| C2-IMMEX | $0.0156 | 2 | **N** | N | decline parcial honesto, no citó tesis |
| C3-origen-TMEC | $0.0245 | 6 | S | N | fundado, cita PR.CRT. J/8 A |
| C4-clasif-NOMs | $0.0000 | 2 | (S) | **S** | **DEFECTO**: mismo corto-circuito $0.0000 + claves en "los Art." |
| C5-regularización | $0.0000 | 2 | (S) | **S** | **DEFECTO**: idem |

**Meta 10/10 NO alcanzada aún.** 0 alucinaciones presentadas como fundamento (bien: el
guardrail sostiene), pero: 3 queries (F2/C4/C5) caen en un decline con **costo $0.0000**
pese a `suficiente=True` → hay un corto-circuito que NO llega a Sonnet; y ese template de
decline concatena CLAVES DE TESIS dentro de la frase "verifícalo en **los Art.** X" (F2:
"los Art. PR.A.C.CN. J/7 A (11a.) y VI.1o.A.31 A (10a.)"), lo cual es incorrecto: una clave
de tesis no es un artículo. Además 2 queries (C1/C2) responden fundadas en LEY pero NO
aprovechan las tesis que sí tienen en el pool.

---

## 2. LOS 2 DEFECTOS CONCRETOS A ARREGLAR (FASE 5, $0 diag primero)

### DEFECTO A — Template de decline mezcla claves de tesis en "los Art."
`search.py` L~4606-4617: `_arts_fuente` cosecha `chunk["articulo"]` de TODOS los
`chunks_seguros`. En ramas con jurisprudencia, los chunks-tesis tienen `articulo` == la
CLAVE de la tesis (verificado: JURIS `articulo`==`clave`, p.ej. "PR.A.C.CN. J/24 A (12a.)").
Así el template arma "los Art. PR.A.C.CN. J/7 A (11a.) y VI.1o.A.31 A (10a.) de el Código
Fiscal…" → absurdo. Fix propuesto ($0, aislado): al cosechar `_arts_fuente`, EXCLUIR los
items cuyo chunk sea tesis (`tipo=='tesis'` o `_es_tesis`), o separar en "artículos: …" y
"criterios: …". NO tocar el carril vial (vial no tiene tesis → comportamiento idéntico).

### DEFECTO B — Corto-circuito con costo $0.0000 pese a suficiente=True
F2/C4/C5: `suficiente=True bloqueado=False iter=1` pero costo $0.0000 y respuesta = template
de decline. Sonnet NO se llamó (costo 0) → hay una ruta que intercepta ANTES de generar y
devuelve el fallback aunque el contexto se juzgó suficiente. Diagnóstico pendiente: rastrear
en `generar_respuesta` / `validar_groundedness` por qué devuelve `texto_bloqueado` con
USO_GUARDRAIL (costo 0) en estas 3. Hipótesis: el guardrail bloquea la respuesta de Sonnet
(no el pool) y cae al fallback — pero entonces Sonnet SÍ se llamó y el costo no sería 0.
Confirmar leyendo el JSON `scripts/_diag_tesis_10_out.json` (campos por query) y añadiendo
trazas $0. Este es el hueco de generación real que FASE 3 predijo.

### (menor) C1/C2 no citan tesis disponibles
Tienen 4 y 2 tesis en pool pero la respuesta se funda solo en ley. No es alucinación ni
falso-bloqueo; es que Sonnet no las teje como criterio. Evaluar si es prompt (pedir que
cite el criterio cuando exista) o ranking (la tesis quedó fuera de los chunks enviados al
generador). Baja prioridad frente a A y B.

---

## 3. FASE 5 — PLAN (siguiente sesión)
1. **$0 diag** del DEFECTO B: leer `scripts/_diag_tesis_10_out.json`, localizar la rama de
   `generar_respuesta` que devuelve costo 0 con suficiente=True. Mapear con `grep`/AST.
2. **Fix DEFECTO A** ($0, aislado en el bloque L~4606-4617): excluir tesis de `_arts_fuente`
   o separar artículos vs criterios en el template. Escribir probe $0 nuevo
   `tests/probe_decline_no_mezcla_tesis.py` (arma chunks_seguros con 1 ley + 1 tesis, ciudad
   COMEX/FISCAL, fuerza el fallback, asserta que la clave NO aparece tras "los Art.").
3. **Fix DEFECTO B** según diag: que suficiente=True realmente llegue a Sonnet.
4. **Re-correr batería** (GASTA ~$0.12, con OK) y comparar contra el baseline embebido en §7-E.
   Meta: reducir declines $0.0000 y que F2/C4/C5 respondan fundadas.
5. **Bitácora + skill** (pendiente de #18 §6): registrar R2 en PLAYBOOK; crear skill
   "indexar-nueva-area-legal". Hacer tras verde de FASE 5.

---

## 4. COMANDO DE VERIFICACIÓN RÁPIDA (al retomar, confirma verde $0)
```
cd /home/leoncio13_/code/paso-cero
./venv/bin/python router/legal_ids.py
./venv/bin/python tests/probe_parser_ids_global.py
ANTHROPIC_API_KEY= ./venv/bin/python tests/probe_noregresion_r1d.py
ANTHROPIC_API_KEY= ./venv/bin/python tests/probe_parser_cableado_e2e.py
ANTHROPIC_API_KEY= ./venv/bin/python scripts/_diag_fase3_ejes.py
```
Esperado: autotest OK + 18/18 + 13/13 + 6/6 + (FASE 3) 10/10 SONNET. Salida verbatim de
referencia en §7.

---

## 5. ARCHIVOS CLAVE
- `router/legal_ids.py` — parser único R2. `extraer_ids_de_texto`, `claves_citadas_en_pool` (permit-only). Autotest inline. INTACTO esta sesión.
- `search.py::validar_groundedness` (L~5013–5350) — guardrail R2. INTACTO esta sesión.
- `search.py::generar_respuesta` (L~4341–4830) — generador + fallback de decline. **L~4606-4617 = DEFECTO A** (cosecha `_arts_fuente` mete tesis). Zona a tocar en FASE 5.
- `scripts/_diag_fase3_ejes.py` — NUEVO, $0. Diagnóstico de ejes. Import dinámico del spotcheck con key placeholder-solo-import, luego blanquea antes de recuperar.
- `scripts/_diag_fase3_ejes_out.json` — salida FASE 3 (10 filas).
- `scripts/_spotcheck_tesis_10.py` — batería E2E que GASTA (~$0.12). Solo con OK.
- `scripts/_diag_tesis_10_out.json` — salida FASE 4 (baseline para comparar en FASE 5).
- `docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md` — bitácora. Registrar R2 tras FASE 5 verde.

---

## 6. NO-HACER (explícito)
- ❌ NO reindexar ninguna rama.
- ❌ NO tocar el carril vial (verificado: {"62"} y CDMX grounded).
- ❌ NO re-correr batería Sonnet sin OK (GASTA ~$0.12).
- ❌ NO volver a gatear el parser por rama.
- ❌ NO meter claves de tesis al set numérico (viven en claves_citadas_en_pool).
- ❌ NO guardar en memoria (llena).
- ❌ NO `git add -A`.
- ✅ SÍ correr las 5 verificaciones de §4 al retomar.
- ✅ SÍ embeber comando+salida verbatim de todo probe en el próximo handoff (AGENTS.md §6).

---

## 7. EVIDENCIA DE PROBES (VERBATIM — AGENTS.md §6)
Todo lo de abajo es salida LITERAL de corridas reales de esta sesión (2026-08-07), no resúmenes.

### 7-A. `./venv/bin/python router/legal_ids.py`
```
AUTOTEST legal_ids: OK (norm + formas + anti-leak + R2 extractor + clave-aware)
[exit 0]
```

### 7-B. `./venv/bin/python tests/probe_parser_ids_global.py`
```
================================================================================
PROBE FASE 1 — parser único de IDs (extraer_ids_de_texto)   [$0, sin API]
================================================================================

[1] Captura de los 5 tipos en PROSA (lado-respuesta):
  [PASS] numeral entero: '59' en 'La sanción se establece en el artículo 59 del'...
  [PASS] numeral entero: '167' en 'Los ingresos por regalías se rigen por el Art'...
  [PASS] ordinal: '6o' en 'El derecho está en el artículo 6o constitucio'...
  [PASS] ordinal: '1o' en 'Conforme al artículo 1o de la Ley Aduanera.'...
  [PASS] sufijo alfabético: '29-A' en 'La deducción procede según el artículo 29-A d'...
  [PASS] bis: '137 bis' en 'Aplica lo previsto en el artículo 137 bis.'...
  [PASS] punteado sin 'art' (C5): '2.5.1' en 'Conforme a la Regla 2.5.1 de las RGCE.'...
  [PASS] punteado con guía 'regla': '7.1.2' en 'El certificado se solicita bajo la regla 7.1.'...
  [PASS] numeral sin 'art': '5.3' en 'Debe cumplir el numeral 5.3 aplicable.'...
  [PASS] NOM: cosecha NOM068 y 5.3

[2] Captura en TEXTO DE CHUNK (lado-contexto, mismo parser):
  [PASS] chunk contiene '167'
  [PASS] chunk contiene '13-A'
  [PASS] chunk contiene '7.1.2'
  [PASS] chunk contiene '6o'

[3] ANTI-FUGA — número/clave inventado NO matchea contexto real:
  [PASS] Art. 999 inventado NO matchea contexto
  [PASS] números sin guía (año/monto/días) NO se cosechan

[4] NO-REGRESIÓN VIAL — el path vial ve el mismo '62' de antes:
  [PASS] extraer('...artículo 62...') == {'62'}
  [PASS] multi-art vial {'44','62'}
--------------------------------------------------------------------------------
RESUMEN: 18/18 checks PASS
VEREDICTO: VERDE — el parser único cosecha los 5 tipos en prosa y en chunk,
no deja pasar IDs inventados, y no altera el comportamiento del carril vial.
[exit 0]
```

### 7-C. `ANTHROPIC_API_KEY= ./venv/bin/python tests/probe_noregresion_r1d.py`
```
================================================================================
PROBE NO-REGRESION R1d (#93) — normalizacion ID articulo COMEX/FISCAL  [$0, key en blanco]
  ANTHROPIC_API_KEY = ''  (debe ser vacio)
================================================================================
  [PASS] FISCAL punto-final '167.' matchea Art.167 citado: grounded=True (esperado=True) metodo=heuristica_local
  [PASS] COMEX dotted 'RGCE-7.1.2' entero-base matchea Art.7: grounded=True (esperado=True) metodo=heuristica_local
  [PASS] COMEX sufijo 'IMMEX-s19' matchea Art.19 citado: grounded=True (esperado=True) metodo=heuristica_local
  [PASS] COMEX cita FABRICADA Art.999 SIGUE bloqueada (sin fuga): grounded=False (esperado=False) metodo=heuristica_local
  [PASS] FISCAL cita FABRICADA Art.168 SIGUE bloqueada (sin fuga): grounded=False (esperado=False) metodo=heuristica_local
  [PASS] CDMX vial intacto (R1d no corre para CDMX): grounded=True (esperado=True) metodo=heuristica_local
  [PASS] T-MEC 'TMEC4-4.5' matchea Art.4.5 citado (R1e #96): grounded=True (esperado=True) metodo=heuristica_local
  [PASS] T-MEC cita capitulo AUSENTE Art.9 SIGUE bloqueada (sin fuga): grounded=False (esperado=False) metodo=heuristica_local
  [PASS] R1f COMEX 'CARTAPORTE-s1' matchea Art.1 citado (producto C): grounded=True (esperado=True) metodo=heuristica_local
  [PASS] R1f COMEX 'ANEXO20GUIADEL-s3' matchea Art.3 citado: grounded=True (esperado=True) metodo=heuristica_local
  [PASS] R1f COMEX 'ANEXO5DELASRGC-s2' matchea Art.2 (patron ANEXO\\dDELASRGC): grounded=True (esperado=True) metodo=heuristica_local
  [PASS] R1f COMEX 'DOFLIGIE-s5' matchea Art.5 citado: grounded=True (esperado=True) metodo=heuristica_local
  [PASS] R1f COMEX cita FABRICADA Art.777 SIGUE bloqueada (sin fuga): grounded=False (esperado=False) metodo=heuristica_local
--------------------------------------------------------------------------------
RESUMEN: 13/13 casos PASS
VEREDICTO: VERDE — R1d elimina falsos-bloqueos COMEX/FISCAL por formato de ID,
NO deja pasar citas fabricadas, y no altera otras ramas. Todo por metodo LOCAL ($0).
[exit 0]
```

### 7-D. `ANTHROPIC_API_KEY= ./venv/bin/python tests/probe_parser_cableado_e2e.py`
```
================================================================================
PROBE FASE 2 — parser único CABLEADO en validar_groundedness  [$0, key en blanco]
================================================================================
  [PASS] A) 'Regla 2.5.1' sin 'art' matchea RGCE-2.5.1 (C5): grounded=True (esp=True) metodo=heuristica_local
  [PASS] B) 'numeral 5.3' sin 'art' matchea NOM068-5.3: grounded=True (esp=True) metodo=heuristica_local
  [PASS] C) 'NOM-068 numeral 5.3' matchea NOM068-5.3: grounded=True (esp=True) metodo=heuristica_local
  [PASS] D) rama NO-COMEX (LABORAL) punteado ahora valida (gate eliminado): grounded=True (esp=True) metodo=heuristica_local
  [PASS] E) 'Regla 9.9.9' fabricada SIGUE bloqueada (sin fuga): grounded=False (esp=False) metodo=heuristica_local
  [PASS] F) CDMX vial 'art 62' sigue grounded (no-regresión): grounded=True (esp=True) metodo=heuristica_local
--------------------------------------------------------------------------------
RESUMEN: 6/6 casos PASS
VEREDICTO: VERDE — el parser único cableado valida los formatos que el regex
viejo no veía, sin gate por rama, sin fuga, y sin tocar el carril vial. Todo LOCAL ($0).
[exit 0]
```

### 7-E. FASE 3 — `ANTHROPIC_API_KEY= ./venv/bin/python scripts/_diag_fase3_ejes.py`
```
[F1-EFOS-materialidad         FISCAL-SAT] ley=12 tesis=6 retr=S guard=S -> SONNET
[F2-congelamiento-cuentas     FISCAL-SAT] ley=12 tesis=6 retr=S guard=S -> SONNET
[F3-CSD-sellos                FISCAL-SAT] ley=12 tesis=6 retr=S guard=S -> SONNET
[F4-IVA-buenafe               FISCAL-SAT] ley=12 tesis=6 retr=S guard=S -> SONNET
[F5-resp-solidaria            FISCAL-SAT] ley=12 tesis=6 retr=S guard=S -> SONNET
[C1-PAMA-caducidad            COMEX     ] ley=12 tesis=6 retr=S guard=S -> SONNET
[C2-IMMEX-certificacion       COMEX     ] ley=12 tesis=6 retr=S guard=S -> SONNET
[C3-origen-TMEC               COMEX     ] ley=12 tesis=6 retr=S guard=S -> SONNET
[C4-clasif-NOMs               COMEX     ] ley=12 tesis=6 retr=S guard=S -> SONNET
[C5-regularizacion-maquinaria COMEX     ] ley=12 tesis=6 retr=S guard=S -> SONNET
RESUMEN POR EJE: {'SONNET': 10}
```
Verificador ad-hoc (/tmp/hermes-verify-fase3.py, ya borrado): `AD-HOC VERIFY: VERDE — 6/6
invariantes OK (10 filas, todo LOCAL, 0 falso-bloqueo, pool poblado, resumen coherente,
permit-only sin fuga)`. metodos distintos observados: {'clave_aware_local','heuristica_local'}.

### 7-F. FASE 4 — `./venv/bin/python scripts/_spotcheck_tesis_10.py` (GASTÓ ~$0.1218)
Resumen final impreso:
```
RESUMEN: 10/10 queries con >=1 tesis en pool | 26 chunks-tesis totales
COSTO TOTAL ~$0.1218
Guardado: /home/leoncio13_/code/paso-cero/scripts/_diag_tesis_10_out.json
[exit 0]
```
Análisis fila-por-fila (del JSON, ver tabla §1). Datos crudos por query:
```
F1-EFOS-materialidad         cost=$0.0144 tesis_pool=2 cito_tesis=S declino=N bloq=False suf=True  claves_pool=['1a./J. 174/2025 (11a.)','XXIII.1o.1 A (11a.)']
F2-congelamiento-cuentas     cost=$0.0000 tesis_pool=2 cito_tesis=S declino=S bloq=False suf=True  claves_pool=['PR.A.C.CN. J/7 A (11a.)','VI.1o.A.31 A (10a.)']
F3-CSD-sellos                cost=$0.0155 tesis_pool=2 cito_tesis=S declino=N bloq=False suf=True  claves_pool=['2a./J. 31/2025 (11a.)','XVII.1o.C.T.38 C (10a.)']
F4-IVA-buenafe               cost=$0.0161 tesis_pool=2 cito_tesis=S declino=N bloq=False suf=True  claves_pool=['II.3o.A.12 A (11a.)','XVI.1o.A. J/52 (10a.)']
F5-resp-solidaria            cost=$0.0126 tesis_pool=2 cito_tesis=S declino=N bloq=False suf=True  claves_pool=['PC.IV.A. J/27 A (10a.)','V.2o.P.A.25 A (10a.)']
C1-PAMA-caducidad            cost=$0.0231 tesis_pool=4 cito_tesis=N declino=N bloq=False suf=True  claves_pool=['I.11o.A.24 A (11a.)','I.1o.C.2 C (11a.)','P./J. 3/2026 (12a.)','PR.L.CN. J/18 L (11a.)']
C2-IMMEX-certificacion       cost=$0.0156 tesis_pool=2 cito_tesis=N declino=N bloq=False suf=True  claves_pool=['I.22o.A.9 A (11a.)','I.24o.A.27 A (11a.)']
C3-origen-TMEC               cost=$0.0245 tesis_pool=6 cito_tesis=S declino=N bloq=False suf=True  claves_pool=['I.22o.A.9 A (11a.)','I.4o.A.10 A (11a.)','PC.XXVII. J/4 A (11a.)','PR.A.C.CN. J/8 (11a.)','PR.C.CS.4 K (11a.)','PR.CRT. J/8 A (11a.)']
C4-clasif-NOMs               cost=$0.0000 tesis_pool=2 cito_tesis=S declino=S bloq=False suf=True  claves_pool=['I.4o.A.10 A (11a.)','I.4o.A.39 A (11a.)']
C5-regularizacion-maquinaria cost=$0.0000 tesis_pool=2 cito_tesis=S declino=S bloq=False suf=True  claves_pool=['I.24o.A.26 A (11a.)','VII.2o.A.3 A (12a.)']
```
Evidencia textual del DEFECTO A (F2, respuesta verbatim):
```
Sobre este punto me falta información para confirmártelo con total certeza a partir de la
fuente disponible, así que prefiero no afirmar algo que pueda no ser exacto. Te recomiendo
verificarlo directamente en los Art. PR.A.C.CN. J/7 A (11a.) y VI.1o.A.31 A (10a.) de el
Código Fiscal de la Federación / Ley del IVA / Ley del IEPS / RMF, o consultarlo con la
autoridad correspondiente (PROFECO, la autoridad laboral o el SAT/PRODECON según tu caso)
antes de actuar.
```
("los Art. PR.A.C.CN. J/7 A…" = clave de tesis metida como artículo → DEFECTO A confirmado.)
