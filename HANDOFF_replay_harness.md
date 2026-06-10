# HANDOFF — Replay Harness + 2 Fixes de Fraseo

**Fecha de cierre:** 2026-06-09
**Sesión:** capa determinista ($0) — fixes de fraseo + harness de replay del tráfico real
**Estado:** ✅ CERRADO Y VERIFICADO. Cambios persistidos. $0.00 gastados en la API de la app.

---

## 1. ESTADO AL CIERRE (qué quedó hecho)

### A) Cerebro parcheado — `router/reglas_caso.json` (ADITIVO, no se borró nada)
Tres patrones nuevos para cerrar 2 fallas silenciosas que aparecían con el fraseo
REAL de los usuarios (la suite canónica usaba el fraseo del autor y por eso pasaba
verde mientras Streamlit fallaba):

| hecho                  | patrón agregado        | por qué (query real que lo destapó)                          |
|------------------------|------------------------|--------------------------------------------------------------|
| `sin_licencia`         | `"no traer licencia"`  | "me pueden quitar el carro por **no traer licencia**?" (infinitivo, antes solo había "no traigo/tengo licencia") |
| `sin_luces_ni_sirena`  | `"sin las luces"`      | ambulancia: "**sin las luces** ni la sirena" — el artículo "las" rompía el match de substring |
| `sin_luces_ni_sirena`  | `"sin la sirena"`      | misma query; reactiva la regla compuesta de la ambulancia    |

**Backup del cerebro (reversión de 1 comando):**
`.backups/reglas_caso.json.pre_fraseo_20260609_134655`

### B) Harness de replay NUEVO — `tests/probe_replay.py`
Read-only, **sin API, sin LLM, $0**. Cosecha cada query real de
`07-index/generacion_log.jsonl`, la pasa por la capa determinista y la clasifica:

- **VERDE**  = hechos detectados; ninguna regla compuesta quedó a medias.
- **ROJO**   = disparo PARCIAL N-1 en regla compuesta → **FALLA SILENCIOSA REAL**
  (la red casi dispara pero un fraseo rompió el match). Esto **sí** hay que arreglar.
- **AMARILLO** = CERO hechos → **SIN COBERTURA determinista**. ⚠️ **NO es respuesta mala.**
  El generador Sonnet puede contestarla 10/10 por su cuenta. Es material de **triage
  humano**, no un fallo automático.

Solo ROJO rompe el gate (`exit 1`). Cierra el bucle: el tráfico real de Streamlit
se vuelve, solo, el banco de pruebas.

---

## 2. RESULTADOS VERIFICADOS (esta sesión)

```
probe_nivel1 (suite canónica): exit 0 ANTES y exit 0 DESPUÉS  -> CERO regresión (35/35 intactos)
Replay 15 queries reales:
   ANTES:  verde≈8  parcial(ROJO)=1  cero(AMARILLO)=6
   AHORA:  VERDE=10  ROJO=0  AMARILLO=5
```

Movidos a VERDE en esta sesión:
- "me pueden quitar el carro por no traer licencia?" → detecta `sin_licencia` ✓
- ambulancia carril confinado → dispara regla compuesta completa
  (`carril_confinado_exclusivo` + `vehiculo_emergencia` + `sin_luces_ni_sirena`) ✓

---

## 3. COSTO REAL — LECCIÓN CLAVE (no volver a olvidar)

**Lo caro NO es Streamlit. Lo caro es el AGENTE (Hermes/Opus) programando.**

- App en vivo por query: Haiku (~500–10k tok) + Sonnet (~7k tok) = **centavos**.
- Agente codificando: requests `claude-opus-4-8` de **150k–184k tokens de input
  CADA UNO** (re-envía todo el contexto en cada paso de herramienta). Eso fue lo
  que quemó los ~$45 — NO la app, NO `run_eval_generacion` por sí solo.

**Regla operativa derivada:** cuando se trabaje con presupuesto bajo, el agente debe
hacer TODO en UN solo bloque de código (un paso de modelo): leer + parchear +
escribir + probar + decidir KEEP/REVERT. No ida y vuelta.

- Esta sesión (harness + 2 fixes + verificación): **$0.00 en API de la app** (Python local).
- Keys: la app y el agente usan keys Anthropic DISTINTAS (hash 4b38… vs 784e…).

---

## 4. PENDIENTES (en orden, todos esperan a que regreses)

### 4.1 — Triage de los 5 AMARILLO (escenarios SIN regla determinista)
NO son fallos. Varios ya contestan 10/10 vía Sonnet (CONFIRMADO por el usuario para
los 2 marcados ✅). Decidir caso por caso si merecen una regla determinista o si se
dejan al LLM:

1. "choqué con un árbol, no le pasó nada, nadie me vio, ya me fui" (¿fuga/daño a bien?)
2. "me pararon para una revisión de rutina" (genérico, probablemente NO necesita regla)
3. coche estacionado/abandonado 20 días frente a casa → **✅ ya PASA 10/10** (apercibimiento + 3 días hábiles)
4. chofer de microbús + fotomulta 40 km/h zona escolar → **✅ ya PASA 10/10** (puntos a matrícula, no licencia)
5. estacionado frente a hidrante + araña/inmovilizador + grúa

**Criterio:** agregar regla determinista SOLO si el LLM falla el cruce multi-hop de
forma repetible. Si Sonnet ya lo borda, NO meter regla (cada regla es superficie de
mantenimiento). La capa determinista es red de seguridad, no obligación por query.

### 4.2 — Validación end-to-end por Sonnet de los 2 fixes (CUESTA API, ~$0.05)
La detección de hechos ($0) ya quedó verde. Falta confirmar que la RESPUESTA FINAL
de Sonnet también mejora en esos 2 casos. **NO correr hasta tener créditos.**
Recomendación: correr `run_eval_generacion` acotado SOLO a esos 2 casos, no la suite completa.

---

## 5. WORKFLOW PARA CUANDO REGRESES (después de probar queries nuevas en Streamlit)

> Streamlit ya escribe cada query nueva en `07-index/generacion_log.jsonl`.
> Cuando vuelvas, primero corre el harness **$0** y lee el reporte antes de pagar nada.

```bash
cd /home/leoncio13_/code/paso-cero

# (1) $0 — triage del tráfico real acumulado. Lee VERDE/ROJO/AMARILLO.
venv/bin/python tests/probe_replay.py

# (2) $0 — confirmar que la suite canónica sigue intacta (debe dar exit 0).
venv/bin/python tests/probe_nivel1.py
```

Interpretación del reporte:
- **¿Aparece algo en ROJO?** → falla silenciosa real por fraseo. Es el caso de
  arreglo barato: ampliar `patrones` del hecho que faltó en `router/reglas_caso.json`
  (aditivo). Re-correr el harness para confirmar VERDE. Todo $0.
- **¿Algo nuevo en AMARILLO?** → triage humano. ¿Sonnet ya lo contesta bien en
  Streamlit? Si sí, dejarlo. Si no, evaluar regla nueva (decisión, no automático).
- **Validación end-to-end (Sonnet)** → SOLO cuando haya créditos, y acotada.

---

## 6. COMANDOS DE EMERGENCIA

```bash
# Revertir el cerebro al estado pre-sesión (si algo te incomoda):
cp .backups/reglas_caso.json.pre_fraseo_20260609_134655 router/reglas_caso.json

# Ver qué patrones tiene un hecho hoy (sin API):
venv/bin/python -c "import json;d=json.load(open('router/reglas_caso.json'));import pprint;pprint.pprint(d['hechos']['sin_licencia']['patrones'])"
```

El harness `tests/probe_replay.py` permanece aunque revirtieras el JSON.

---

## 7. ARQUITECTURA RELEVANTE (recordatorio)

- Capa determinista = `router/verificador_caso.py` (motor genérico) +
  `router/reglas_caso.json` (perilla por cliente/ciudad). **No usa LLM, $0/query.**
  `detectar_hechos()` = substring match normalizado (minúsculas, sin acentos).
- Es red de seguridad para cruces multi-hop que el LLM falla (sin licencia→corralón,
  ambulancia sin privilegio→Art.11 vs Art.13). NO es obligatoria por query.
- Pipeline de pago (lo barato): Step-Back (Haiku) + FAISS+BM25 + Reranker (Haiku)
  + Evaluador suficiencia (Haiku) + generador Sonnet. Entry point:
  `search.py::buscar_con_evaluacion()`, llamado por `app.py`.
