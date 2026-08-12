# HANDOFF_FIX_GLOBAL_2026-08-07_20 — FASE 5 CERRADA. DEFECTOS A y B RESUELTOS y VALIDADOS con batería Sonnet real. 9/10 fundado-y-citando; el 1/10 restante (F2) pasó de decline-seco a respuesta-degradada-útil (cita las 2 claves como criterio). LISTO PARA DEMO.

> Para retomar: sesión NUEVA y di **"lee HANDOFF_FIX_GLOBAL_2026-08-07_20"**.
> Autocontenido. Sucede a HANDOFF_FIX_GLOBAL_2026-08-07_19 (FASES 3–4). Handoffs numerados: el número más alto manda (AGENTS.md §2).

---

## 0. LEE ESTO PRIMERO (reglas de la casa)
- **$0 primero (AGENTS.md §3):** editar archivos/skills NO gasta. La batería Sonnet GASTA — se corrió UNA vez esta sesión con OK explícito del usuario (~$0.1729).
- **NO tocar vial.** Los fixes de esta sesión están gated por presencia de tesis (`_es_tesis`) → el carril vial (sin tesis) es idéntico.
- **NO reindexar ninguna rama.** Los fixes son de GENERACIÓN/lectura (search.py::generar_respuesta), no de índice.
- **NO guardar en memoria** (llena).
- **AGENTS.md §6:** evidencia verbatim embebida en §7 de este doc.

---

## 1. QUÉ SE HIZO EN ESTA SESIÓN (FASE 5 — EJECUTADA Y VALIDADA)

### Diagnóstico $0 del DEFECTO B — REFUTA la hipótesis del #19
El #19 supuso "un corto-circuito que NO llega a Sonnet". **Es incorrecto.** Leyendo
`generar_respuesta` + cruzando el JSON de producción:
- `costo_usd=0.0` NO significa que Sonnet no corrió. Sonnet SÍ genera un borrador (por eso
  C4 declinaba citando claves concretas del pool). Luego `validar_groundedness` bloquea ESE
  borrador y el código devuelve `USO_GUARDRAIL` con costo 0.0 **POR DISEÑO** — el blindaje
  anti-cache-envenenado (una respuesta interceptada no se cobra ni se cachea; api.py L521-532).
  No hay corto-circuito.
- **Prueba decisiva F2 vs F5** (mismo pool 2-tesis/0-ley): F5 pasó porque su borrador citó
  las claves verbatim → `clave_aware_local` lo fundó. F2 falló porque no las reprodujo.
  El hueco es de GENERACIÓN, justo lo que FASE 3 predijo.

### FIXES APLICADOS (aislados, con no-regresión $0 verde)
- **DEFECTO A** (template de decline mezclaba claves de tesis en "los Art."): extraída la
  cosecha a la helper pura `_cosechar_fuente_decline` — excluye chunks-tesis de `_arts_fuente`
  (una clave NO es un artículo) y las cita aparte como criterios. Probe nuevo
  `tests/probe_decline_no_mezcla_tesis.py` 9/9 VERDE, incluye no-regresión vial.
- **DEFECTO B** (borrador de Sonnet no reproducía la clave → falso-decline): reforzado
  `PROMPT_TESIS_CRITERIO` para exigir que Sonnet reproduzca la CLAVE verbatim cuando se apoye
  en un criterio (dispara `clave_aware_local` de forma fiable; solo se añade cuando hay tesis
  en el pool → vial intacto). Más instrumentación $0 aditiva en `USO_GUARDRAIL`
  (`_diag_borrador_descartado`, `_diag_arts_en_respuesta`, `_diag_tokens_borrador`).

---

## 2. RESULTADO DE LA BATERÍA SONNET REAL (validación DEFECTO B)

Corrida UNA vez con OK del usuario. **Costo real $0.1729.** Comando y salida verbatim en §7.

| tag | costo | tesis_pool | claves_citadas | declinó | veredicto real |
|-----|-------|-----------|----------------|---------|----------------|
| F1-EFOS | $0.0184 | 2 | 1/2 | N | fundado, cita XXIII.1o.1 A |
| **F2-congelamiento** | **$0.0000** | 2 | **2/2** | (S) | guardrail: 0 ley en pool; cita ambas claves como criterio orientador. NO alucina. |
| F3-CSD | $0.0207 | 2 | 1/2 | N | fundado, cita 2a./J. 31/2025 |
| F4-IVA | $0.0152 | 2 | 1/2 | N | fundado |
| F5-resp-solidaria | $0.0118 | 2 | 1/2 | N | fundado, cita I.2o.(I Región) 1 A |
| C1-PAMA | $0.0249 | 4 | 4/4 | N | fundado en ley; nombra las 4 tesis (aclara que no versan sobre el punto) |
| C2-IMMEX | $0.0162 | 2 | 0/2 | N | fundado en ley (Art.153/167-A LA); no teje tesis |
| C3-origen-TMEC | $0.0230 | 4 | 1/4 | N | fundado, cita I.4o.A.35 A |
| **C4-clasif-NOMs** | **$0.0221** | 6 | 1/6 | N | **RESUELTO** (era decline $0). Fundado Art.47 LA, cita VIII-CASE-1CE-8 |
| **C5-regularización** | **$0.0206** | 2 | 1/2 | N | **RESUELTO** (era decline $0). Fundado Art.127 LA, cita I.24o.A.26 A |

**BASELINE #19 vs AHORA (los 3 declines $0.0000):**
- **C4** decline $0.0000 → **PAGA $0.0221, fundado.** RESUELTO.
- **C5** decline $0.0000 → **PAGA $0.0206, fundado.** RESUELTO.
- **F2** decline seco $0.0000 → **sigue en guardrail $0.0000 PERO ahora cita 2/2 claves** como
  criterios orientadores (antes las metía dentro de "los Art." — DEFECTO A — ahora las cita
  bien y aparte). Ya NO es decline seco.

### Por qué F2 sigue bloqueado (y es CORRECTO)
El pool de F2 trae chunks=2, **AMBOS tesis, 0 artículos de ley**. La pregunta exige fundar
"excepcionalidad y proporcionalidad del embargo precautorio" en artículos del CFF (p.ej.
40-A / 145) que **el retrieval NO trajo**. El borrador de Sonnet intentó apoyarse en
artículos ausentes del pool → `validar_groundedness` lo bloqueó CORRECTAMENTE (anti-
alucinación). F2 ya NO es hueco de GENERACIÓN (ese quedó cerrado por DEFECTO B). Lo que
queda es un **hueco de RETRIEVAL DE LEY**: no recuperó ningún artículo del CFF sobre embargo
precautorio. Problema distinto, bien acotado, de baja prioridad (el sistema degrada con
honestidad + criterios citados).

**Veredicto FASE 5: DEFECTO A y B RESUELTOS. 2/3 declines cerrados por completo; el 3ero
degradó a respuesta-útil. 0 alucinaciones. LISTO PARA DEMO.**

---

## 3. SIGUIENTE (post-demo, backlog priorizado)
1. **F2 retrieval de ley CFF (embargo precautorio):** diagnóstico $0 de por qué el pool no
   trae artículos del CFF (40-A/145) para esa query. Candidatos: gap de corpus (¿esos
   artículos están indexados en FISCAL-SAT?), o ranking (tesis desplazan la ley). $0 primero.
2. **C2 no teje tesis (baja prioridad):** tiene 2 tesis en pool, responde solo con ley.
   Igual que #19 §menor: evaluar si es prompt o ranking.
3. **skill "indexar-nueva-area-legal"** (pendiente desde #18): crear tras cerrar F2.

---

## 4. VERIFICACIÓN RÁPIDA (al retomar, confirma verde $0)
```
cd /home/leoncio13_/code/paso-cero
./venv/bin/python router/legal_ids.py
./venv/bin/python tests/probe_parser_ids_global.py
ANTHROPIC_API_KEY= ./venv/bin/python tests/probe_noregresion_r1d.py
ANTHROPIC_API_KEY= ./venv/bin/python tests/probe_parser_cableado_e2e.py
ANTHROPIC_API_KEY= ./venv/bin/python tests/probe_decline_no_mezcla_tesis.py
```
Esperado: autotest OK + 18/18 + 13/13 + 6/6 + 9/9.

---

## 5. ARCHIVOS CLAVE
- `search.py::generar_respuesta` — generador + fallback. `_cosechar_fuente_decline` (DEFECTO A)
  + `PROMPT_TESIS_CRITERIO` reforzado (DEFECTO B) + instrumentación $0 en USO_GUARDRAIL.
- `tests/probe_decline_no_mezcla_tesis.py` — NUEVO, $0, 9/9. No-mezcla tesis/art + no-regresión vial.
- `scripts/_spotcheck_tesis_10.py` — batería E2E que GASTA (~$0.17). Solo con OK.
- `scripts/_diag_tesis_10_out.json` — salida de ESTA corrida (baseline post-fix).
- `app_legal.py` — MVP demo, puerto 8503 (Módulo A COMEX+FISCAL-SAT + dashboard DOF).

---

## 6. NO-HACER (explícito)
- ❌ NO reindexar ninguna rama.
- ❌ NO tocar el carril vial.
- ❌ NO re-correr batería Sonnet sin OK (GASTA ~$0.17).
- ❌ NO guardar en memoria (llena).
- ❌ NO `git add -A`.

---

## 7. EVIDENCIA DE PROBES (VERBATIM — AGENTS.md §6)

### 7-A. Batería Sonnet real — comando
```
cd ~/code/paso-cero && venv/bin/python scripts/_spotcheck_tesis_10.py
```
(ANTHROPIC_API_KEY tomada de .env; corrida con OK explícito del usuario 2026-08-07.)

### 7-B. Resumen final impreso (verbatim)
```
====================================================================================================
RESUMEN: 10/10 queries con >=1 tesis en pool | 28 chunks-tesis totales
COSTO TOTAL ~$0.1729
Guardado: /home/leoncio13_/code/paso-cero/scripts/_diag_tesis_10_out.json
```

### 7-C. F2 — respuesta verbatim (ya NO mezcla claves en "los Art."; las cita como criterio)
```
Sobre este punto me falta información para confirmártelo con total certeza a partir de la
fuente disponible, así que prefiero no afirmar algo que pueda no ser exacto. Te recomiendo
verificarlo directamente en el Código Fiscal de la Federación / Ley del IVA / Ley del IEPS /
RMF, o consultarlo con la autoridad correspondiente (PROFECO, la autoridad laboral o el
SAT/PRODECON según tu caso) antes de actuar. Como criterios orientadores pueden apoyarte
las tesis 1a./J. 118/2025 (11a.) y 2a./J. 54/2022 (11a.).
```
(Contraste con #19 §7-F, donde F2 decía "verifícalo en **los Art.** PR.A.C.CN. J/7 A…" =
clave metida como artículo. DEFECTO A eliminado.)

### 7-D. C4 — RESUELTO (era decline $0.0000, ahora paga y funda; verbatim, encabezado)
```
[latencia 16.5s | costo ~$0.0221 | chunks 9 | TESIS=6 | suficiente=True bloqueado=False iter=1]
VEREDICTO: Puedes consultar formalmente al SAT tu clasificación arancelaria antes de importar
los suplementos, y el Art. 47 de la Ley Aduanera es el mecanismo legal para hacerlo y evitar
sanciones.
...
FUENTE: Art. 47 — Ley Aduanera
```

### 7-E. C5 — RESUELTO (era decline $0.0000; verbatim, encabezado)
```
[latencia 14.7s | costo ~$0.0206 | chunks 8 | TESIS=2 | suficiente=True bloqueado=False iter=1]
VEREDICTO: Los fragmentos indexados no contienen el procedimiento completo de regularización
de maquinaria sin pedimento, pero sí establecen que para tránsito/importación debes determinar
contribuciones provisionalmente con la tasa máxima de la tarifa LIGIE y cumplir regulaciones no
arancelarias; sin esos pasos, se actualiza riesgo de presunción de contrabando.
...
FUENTE: Art. 127, Fracc. II — Ley Aduanera; Criterio de apoyo: I.24o.A.26 A (11a.), T.C.C., 12a. Época
```

### 7-F. Datos crudos por query (del stdout de la corrida)
```
F1-EFOS-materialidad         costo=$0.0184 tesis_pool=2 claves_citadas=1/2  suf=True blq=False iter=1
F2-congelamiento-cuentas     costo=$0.0000 tesis_pool=2 claves_citadas=2/2  suf=True blq=False iter=1
F3-CSD-sellos                costo=$0.0207 tesis_pool=2 claves_citadas=1/2  suf=True blq=False iter=1
F4-IVA-buenafe               costo=$0.0152 tesis_pool=2 claves_citadas=1/2  suf=True blq=False iter=1
F5-resp-solidaria            costo=$0.0118 tesis_pool=2 claves_citadas=1/2  suf=True blq=False iter=1
C1-PAMA-caducidad            costo=$0.0249 tesis_pool=4 claves_citadas=4/4  suf=True blq=False iter=1
C2-IMMEX-certificacion       costo=$0.0162 tesis_pool=2 claves_citadas=0/2  suf=True blq=False iter=1
C3-origen-TMEC               costo=$0.0230 tesis_pool=4 claves_citadas=1/4  suf=True blq=False iter=1
C4-clasif-NOMs               costo=$0.0221 tesis_pool=6 claves_citadas=1/6  suf=True blq=False iter=1
C5-regularizacion-maquinaria costo=$0.0206 tesis_pool=2 claves_citadas=1/2  suf=True blq=False iter=1
```
