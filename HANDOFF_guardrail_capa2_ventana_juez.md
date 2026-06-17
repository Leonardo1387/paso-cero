# HANDOFF — Guardrail Capa-2 (juez Haiku) angosto bloquea 3 federales correctas

Fecha: 16-jun-2026. Sesión: corrida EN VIVO de las 12 queries (gastó $0.1981 Sonnet) + diagnóstico
$0 de las 4 federales que quedaron bloqueadas. **DIAGNOSTICADO, NO aplicado.** Aplicar código = $0;
solo re-correr en vivo gasta Sonnet. Regla de oro: NO tocar core .py sin OK del usuario.

Predecesor: `HANDOFF_FIX_9q_federal.md` (FIX A/B/C). Esos 3 fixes YA están aplicados y VERIFICADOS en
vivo esta sesión (ver abajo). Este handoff cubre lo que quedó DESPUÉS de ellos.

> Regla de sesión: aplicar cada edición por ANCLA DE TEXTO (no por nº de línea — el archivo se mueve),
> AST-parse / lint $0 tras cada edición, marcar cada cambio DONE aquí mismo. Si un cambio ya está DONE,
> NO lo re-revises (incluida esta línea). NO correr evals/Sonnet "para ver si quedó".

---

## 0. ESTADO DE LO QUE YA FUNCIONA (no re-derivar, no re-verificar)

Corrida en vivo real por el path de producción (ESTRATEGIA_RAG=router →
`retriever_router.buscar_con_router(query, ciudad)` → `search.generar_respuesta(...)`), caché vacío
(cache.db = 0 filas) y runner que NO pasa por `cache_buscar` → cero enmascaramiento. Resultado:

  Q1  FED  maquillaje/una mano   PASA   ← FIX A OK (antes bloqueada por exención-fantasma)
  Q2  FED  bultos/maletas        BLOQ   ← ver §2, TRUE POSITIVE (Sonnet citó monto equivocado)
  Q3  FED  diésel pasajeros      BLOQ   ← ver §1, FALSO POSITIVO (ventana juez)
  Q4  FED  grúa+perro            PASA   ← FIX A OK
  Q5  FED  alcohol tráiler       PASA   ← regresión OK
  Q6  FED  arena 30-60/10-15     PASA   ← FIX B OK (montos N-M ↔ N a M)
  Q7  FED  orinar                BLOQ   ← ver §1, FALSO POSITIVO (ventana juez)
  Q8  FED  cubre asientos        PASA   ← regresión OK
  Q9  FED  claxon manifestación  BLOQ   ← ver §1, FALSO POSITIVO (ventana juez)
  Q10 CDMX zona escolar          PASA   ← regresión OK
  Q11 CDMX hidrante              PASA   ← regresión OK
  Q12 CDMX claxon tráfico        PASA   ← FIX C OK (ya NO inventa "(~535,749,$1,070 pesos)")

LOS 3 FIXES ESTÁN VIVOS Y FUNCIONAN:
- FIX A `_PAT_EXENCION_RESPUESTA` (search.py ~línea 168) ya no caza la negación benigna de remisión.
- FIX B `_normalizar_montos` (search.py ~línea 1104), aplicado en `validar_groundedness` a respuesta y
  contexto antes de comparar. Además el GUARDRAIL_SYSTEM_PROMPT ya trae regla de equivalencia de montos.
- FIX C regla anti UMA→pesos en SYSTEM_PROMPT (search.py ~líneas 923 y 996).

NO los re-edites ni los re-verifiques. Los 6 PASA-objetivo + 6 regresiones quedaron como se esperaba.

---

## 1. CAUSA RAÍZ PRINCIPAL — la ventana del juez Haiku (Capa 2) es demasiado angosta  [FALSO POSITIVO ×3]

Las 4 bloqueadas las emite **la Capa 2 (juez Haiku LLM)**, NO las capas deterministas A/B/C. Se ve en
que la razón es texto largo en lenguaje natural y `metodo=haiku_guardrail`. Las capas A/B/C ya las dejaron
pasar; el portero que ahora bloquea es el juez Haiku de `validar_groundedness`.

EL BUG: lo que el juez Haiku evalúa NO es el contexto recuperado completo, sino un resumen recortado:

  ARCHIVO: `search.py`, dentro de `validar_groundedness`, ancla de texto:
    `_ctx_resumen = "\n".join(`
  El resumen se arma como:  `for i, c in enumerate(chunks[:6])`  y  `...get("texto","")[:300]...`
  → SOLO los primeros 6 chunks, SOLO los primeros 300 caracteres de cada uno.

Diagnóstico $0 (re-corrí solo el retriever, reproduciendo EXACTAMENTE ese `_ctx_resumen`).
Probe reproducible: `tests/_probe_4_bloqueadas.py` (solo router Haiku, ~$0.0004 total, sin Sonnet):

- **Q3 (Art.73 Frac.II "100 a 150 veces")**: el monto correcto SÍ se recuperó, pero el chunk de Frac.II
  está en **posición 10** del pool (39–42 chunks totales). El juez solo vio los 6 primeros → vio Frac.I
  ("20 a 25 veces") y NO Frac.II, así que dijo "el contexto SOLO contiene Frac.I". Dato presente, ventana
  lo escondió.
- **Q7 (Art.94 "5 a 10 veces")**: el chunk está en posición 1, pero el monto aparece **después del
  carácter 300** (el Art.94 es largo y la sanción viene al final). El recorte `texto[:300]` lo decapitó.
- **Q9 (Art.100 "10 a 15 veces")**: el corpus del Art.100 está COMPLETO (345 chars, termina en "...este
  Reglamento."). Pero `texto[:300]` lo parte en "...10 a 15 veces **l**" → el juez ve ese colgajo y
  concluye "Art.100 incompleto, corte abrupto" y bloquea. El recorte FABRICA la apariencia de truncado.

Los 3 comparten la misma raíz: la ventana `chunks[:6]` / `texto[:300]`. Una sola corrección los desbloquea.

### FIX D (propuesto, riesgo BAJO, $0 aplicar) — ampliar y hacer "art-aware" la ventana del juez
Objetivo: que el juez vea el contexto suficiente para confirmar el monto, sin inflar tokens de Haiku
de forma irresponsable (el juez es Haiku, barato; max_tokens=200 salida; la entrada sube algo).

Editar SOLO el armado de `_ctx_resumen` (ancla `_ctx_resumen = "\n".join(`). Dos palancas combinadas:
  1. Subir el corte por-chunk de `[:300]` → `[:600]`  (cubre Q7 y Q9; una fracción legal cabe en ~600).
  2. Subir el nº de chunks de `[:6]` → `[:12]`  (cubre Q3: trae Frac.II que estaba en pos.10).
Mejora opcional (más robusta, más trabajo): en vez de `chunks[:N]` plano, GARANTIZAR que entren TODOS
los chunks de los artículos que la respuesta CITA (parsear arts de `respuesta`, incluir sus chunks del
pool aunque estén en pos>12), y recortar cada texto en frontera de oración (no a mata-carácter) para no
fabricar cortes abruptos. Eso mata la clase entera de FALSO POSITIVO "parece truncado".

ANCLA EXACTA actual (para el replace):
```
        _ctx_resumen = "\n".join(
            f"[{i+1}] Art.{c.get('chunk', {}).get('articulo', '?')}: "
            + c.get("chunk", {}).get("texto", "")[:300].replace("\n", " ")
            for i, c in enumerate(chunks[:6])
        )
```
Reemplazo mínimo sugerido (palancas 1+2):  `chunks[:6]` → `chunks[:12]`  y  `[:300]` → `[:600]`.

VERIFICACIÓN: el probe `tests/_probe_4_bloqueadas.py` ya imprime "monto VISIBLE para Haiku". Tras editar,
re-ejecutarlo ($0, solo router) y confirmar que Q3/Q7/Q9 pasan a `monto VISIBLE = True`. SOLO cuando los
tres den True, correr en vivo esas 3 (gasta Sonnet) para confirmar que el juez ya las deja pasar.

PITFALL: no subas la ventana a "todo el pool" (39–76 chunks × texto completo). Eso mete ruido al juez y
puede DEGRADAR su criterio (y sube tokens). 12 chunks × 600 chars es el punto medido que basta para estas.

---

## 2. Q2 — NO es bug del guardrail: Sonnet citó un monto equivocado  [TRUE POSITIVE, dejar bloqueado]

Q2 (Art.72 "bultos que obstruyen visibilidad"): el corpus dice **"20 a 25 veces"** y el juez lo TENÍA
visible (chunk 1, dentro de 300 chars). Pero **Sonnet generó "15 a 20 veces"** — monto inventado. El
juez bloqueó CORRECTAMENTE. Esto NO se arregla ampliando la ventana; es un error de GENERACIÓN, no del
portero. El guardrail hizo su trabajo (cero-alucinación, principio #1).

Acción: NINGUNA urgente — el bloqueo es deseable (mejor bloquear que dar monto falso). Si se quiere que
Q2 además RESPONDA bien (no solo que no mienta), la palanca es de generación, no de guardrail:
  - Endurecer SYSTEM_PROMPT del generador para que copie el rango textual del fragmento sin recalcular, o
  - Capa A determinista: si la query mapea a un Art. con monto único en el mapa, forzar ese monto.
Es trabajo aparte (familia "Sonnet copia mal el monto"), MENOR prioridad que FIX D. No mezclar con FIX D.

---

## 3. ORDEN SUGERIDO Y COSTO
1. FIX D (ventana del juez) — $0 aplicar; verificar con `tests/_probe_4_bloqueadas.py` ($0). Desbloquea
   Q3, Q7, Q9 (3 de 4). MAYOR palanca.
2. (Solo si el usuario lo pide) correr en vivo Q3/Q7/Q9 para confirmar end-to-end (gasta ~$0.07 Sonnet).
3. Q2 (Sonnet copia mal el monto) — familia distinta, menor prioridad. NO tocar junto con FIX D.
4. Curado pendiente federal (heredado del handoff previo): `mapa_reglamento.json` federal tiene
   `remision_enumeracion` VACÍA → `verificador_grounding` no valida remisiones federales estructuralmente.
   Trabajo de curado legal (no código). No bloquea FIX D.

NINGÚN paso de aplicación cuesta. Solo la confirmación en vivo gasta Sonnet, y solo si se pide.

---

## 4. ARTEFACTOS DE ESTA SESIÓN (reusar, no recrear)
- `tests/_run_12_live.py` — runner en vivo de las 12 (router→Sonnet, bypass caché). Reusar para regresión
  completa end-to-end. Imprime VEREDICTO por familia. CUESTA Sonnet (~$0.20 las 12). No correr sin pedirlo.
- `tests/_probe_4_bloqueadas.py` — probe $0 (solo router Haiku) que reconstruye el `_ctx_resumen` real del
  juez y dicta FALSO POSITIVO vs HUECO vs corpus. Reusar tras aplicar FIX D para confirmar a $0.

## 5. NO TOCAR / VERDADES VERIFICADAS ESTA SESIÓN
- Recuperación del ARTÍCULO correcto: OK en las 12 (el router trae el art correcto siempre).
- cache.db = 0 filas; el caché NO está enmascarando nada. La corrida en vivo reflejó el código actual.
- FIX A/B/C: vivos y funcionando (Q1,Q4 / Q6 / Q12,Q10,Q11). No re-aplicar, no re-verificar.
- El bloqueo de Q2 es CORRECTO (Sonnet citó "15 a 20" vs "20 a 25" real). No lo cuentes como falso positivo.
- Las 4 bloqueadas salen TODAS de Capa 2 (juez Haiku), no de A/B/C. El fix vive en el armado de
  `_ctx_resumen` dentro de `validar_groundedness`, NO en los patrones deterministas.
