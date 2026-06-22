# HANDOFF — Diagnóstico Live 7 Queries Federales (CARRETERAS-FEDERAL)

**Fecha:** 2026-06-17
**Corrida:** `tests/run_live_7.py` (camino LIVE exacto de la app, caché bypassed)
**Costo real Sonnet:** $0.1725 USD / 7 queries · EXIT=0 · 0 guardrails · 0 excepciones
**Reporte crudo:** `tests/run_live_7.stdout.log` y `tests/reporte_live_7.txt`
**Verificación:** cada cita cotejada VERBATIM contra
`07-index/CARRETERAS-FEDERAL/metadata.json` (672 chunks) y
`07-index/CARRETERAS-FEDERAL-AEROPUERTO/metadata.json` (35 chunks). $0.

---

## TABLERO DE RESULTADOS

| Q | Tema | Veredicto | Estado |
|---|------|-----------|--------|
| 1 | Uber aeropuerto, GN quiere grúa | Escudo amparo SCJN + exige orden escrita | ✅ CORRECTA |
| 2 | Uber aeropuerto, ¿retener equipaje? | Prohibido retener equipaje (cita textual) | ✅ CORRECTA |
| 3 | Tractocamión 0.1 mg/l alcohol | Art.93: límite 0.0, multa 100-200, retiro+MP | ✅ CORRECTA |
| 4 | Autotransporte sin tarjeta circulación | Art.86-II 30-40 cuotas + matiz remisión Art.74-IV | ✅ CORRECTA |
| 5 | Coche extranjero sin forma migratoria | Art.89: entrega a migración + remisión depósito | ✅ CORRECTA |
| 6 | ¿Multa por ir DENTRO del carro remolcado? | "No existe ese dato" | ❌ **FALLA REAL** |
| 7 | Grúa cobra sin SIRSE/memoria descriptiva | Art.211-V + tabulador + 219; exige inventario | 🟡 CORRECTA (con nota) |

**5 de 7 sólidas. 1 falla real (Q6). 1 con mejora menor (Q7). Más 1 cosmético global (citas AERO-*).**

---

## ✅ LO QUE FUNCIONÓ (no tocar)

- **aero_gate**: disparó SOLO en Q1/Q2 (mencionan "aeropuerto") y NO en Q3-Q7. Gate conservador OK.
- **Escudo Uber**: amparo SCJN bien fundamentado — sale de AERO-67 #27-30 (Amparo en Revisión 454/2020 + Suspensión Definitiva 1202/2025, desacato GN 23-feb-2026). NO inventó DiDi. ✓
- **Prohibición de retener equipaje (Q2)**: es CITA TEXTUAL del corpus (AERO-67 #32: *"En ningún caso... puede retener como garantía de pago... la carga, equipajes..."*) + Art.36. Groundeado. ✓
- **Q3 alcohol**: 0.1 mg/l > límite 0.0 para autotransporte federal = infracción. Art.93-I (100-200 cuotas) + Art.93-II (retiro + MP). Exacto verbatim. ✓
- **Q4**: Art.86-II (30-40 cuotas autotransporte) exacto. Matiz fino correcto: la remisión por falta de tarjeta SOLO procede si ADEMÁS falta licencia (Art.74 ap.C Frac.IV inciso a, "y" conjuntivo). Lectura legal correcta. ✓
- **Q5**: Art.89 textual — entrega a migración + remisión al depósito. Facultad confirmada. ✓
- **Q7**: se ancló a "inventario" del Art.211-V pese a que el usuario usó léxico ajeno al reglamento (SIRSE, memoria descriptiva, que son del corpus AERO/nuevo, no del federal 2012). Tabulador grúa A = 12 UMA banderazo + 0.30 UMA/km exacto. ✓
- **Tono sereno + grabación-OK**: presente en las 7. ✓
- **Pesos MXN**: anotación UMA→MXN correcta SOLO en federal (Q3 ≈$11,731-23,462; Q4 ≈$3,519-4,692; Q6 ≈$4,692-5,866). ✓

---

## ❌ FALLA REAL — Q6 (PRIORIDAD ALTA)

**Query:** *"Se descompuso mi carro... el chofer de la grúa nos dijo que nos subiéramos al carro para avanzar mientras lo remolcaba... ¿Existe alguna multa por ir dentro del carro remolcado?"*

**Respuesta del sistema:** *"El reglamento indexado no contiene ese dato específico..."* → atribuyó la multa del Art.157 (remolcar sin equipo, recae en el gruero) y dijo que al usuario no le aplica nada.

**La verdad del reglamento (VERBATIM, chunk #325, Art.74 fraccion=""):**
> "Artículo 74.- Ningún tipo de vehículo podrá llevar personas en su interior cuando sea transportado o remolcado en maniobras de arrastre. La omisión... se sancionará con multa de **50 a 60 veces la cuota diaria**."

**Esa es la respuesta EXACTA a Q6 y el sistema la tenía en el corpus.**

### Causa raíz (mecanismo)
- El router SÍ recuperó el artículo: `router=['74','82','157']`. No es falla de recall de artículo.
- El Art.74 tiene **10 chunks**. De ellos, al generador subió la **Frac.III** (`74/III` en el TOP) que habla de remisión por condiciones de seguridad — NO el chunk base #325 (`fraccion=""`) que contiene la norma + el monto "50 a 60 veces".
- Es el patrón **"sanción floor a nivel de fracción"**: el sistema garantiza ≥1 chunk por artículo prioritario, pero cuando un artículo tiene la sanción en su PÁRRAFO BASE (fraccion="") y el reranker prefiere una fracción temática, el párrafo con el monto se pierde.

### Fix recomendado (elige uno; el A es el más limpio)

**FIX A — Léxico coloquial (aditivo, $0/query, recall puro). RECOMENDADO.**
Archivo: `07-index/CARRETERAS-FEDERAL/lexico_coloquial.json`
Agregar un concepto nuevo que ancle el escenario "persona dentro del vehículo remolcado" → Art.74:
```json
{
  "concepto": "personas_dentro_de_vehiculo_remolcado_arrastre",
  "triggers": [
    "ir dentro del (carro|coche|vehiculo|auto|camioneta)",
    "subir(nos|me|se)? al (carro|coche|vehiculo|auto) (remolcado|mientras (lo )?remolca)",
    "viajar (dentro|adentro) (del|en el) (carro|coche|vehiculo) (remolcado|grua)",
    "personas (dentro|adentro|en el interior) .* (remolcado|arrastre|grua)",
    "ibamos (dentro|adentro|arriba) (del|en el) (carro|coche|vehiculo)"
  ],
  "articulos": ["74", "157"]
}
```
Evidencia verbatim a citar en el `_meta.evidencia_verbatim["74"]`: ya existe la entrada de Art.74; basta extenderla mencionando "primer párrafo = personas en el interior durante arrastre = multa 50-60 cuotas (chunk fraccion vacía)".

**PERO** el léxico solo sube el artículo al pool — NO garantiza que el chunk base #325 (no la Frac.III) llegue al generador. Por eso el fix A debe combinarse con:

**FIX B — Garantizar el chunk-base con monto en `_seleccionar_chunks_para_generador` (search.py ~L3115) / `MAX_SANCION_FLOOR` (L141).**
La lógica de "sancion floor" (`_tiene_monto`, L3201) debe priorizar, dentro de un mismo artículo prioritario, el chunk cuyo texto contenga el patrón de monto ("\d+ a \d+ veces la cuota diaria") AUNQUE sea `fraccion=""`. Hoy parece preferir el chunk con fracción temática. Verificar en `_add`/`_tiene_monto` que el párrafo base no quede excluido cuando ya entró otra fracción del mismo artículo.

**Verificación post-fix ($0):** re-correr SOLO Q6 con un probe local (no paga si usas el probe de recuperación; paga ~2.5¢ si quieres ver la respuesta Sonnet). Criterio de éxito: la respuesta debe citar **Art.74** y el monto **"50 a 60 veces la cuota diaria (≈ $5,866 a $7,037 MXN)"** y decir que SÍ existe multa (recae sobre el conductor/responsable por llevar personas en el vehículo remolcado).

---

## 🟡 MEJORA MENOR — Q7

La respuesta es correcta y bien anclada (Art.211-V + tabulador + Art.219-IV). Nota fina para el experto legal:
- El usuario usó "SIRSE" y "memoria descriptiva", que son términos del **reglamento NUEVO de servicios auxiliares** (el del corpus AERO: Art.67 "Improcedencia del cobro" — *"La persona permisionaria NO podrá cobrar... cuando la memoria descriptiva: I. No esté en el SIRSE"*). Ese artículo es **EXACTAMENTE** la respuesta ideal a Q7, pero vive en la colección AEROPUERTO, no en la federal 2012.
- El sistema respondió bien desde el federal clásico (211/219/tabulador), pero **la mejor cita disponible (AERO-67) no se usó** porque Q7 no disparó el aero_gate (no menciona "aeropuerto").
- **Decisión de producto:** ¿el corpus de servicios auxiliares nuevo (SIRSE, memoria descriptiva, improcedencia de cobro) debe ser consultable también en consultas de corralón federal NO-aeropuerto? Si sí, hay que fusionar ese reglamento nuevo a la colección CARRETERAS-FEDERAL o ampliar el gate. **No es bug, es alcance de corpus.** Dejar a criterio del experto legal + negocio.

---

## 🔧 COSMÉTICO GLOBAL — Citas "Art. AERO-47 / AERO-67"

En Q1/Q2 la FUENTE salió como *"Art. AERO-47; Art. AERO-67, Fracc. V"*. El prefijo `AERO-` es un ID interno de la colección, NO el nombre legal real. Al usuario final hay que mostrarle el nombre del ordenamiento (ej. "Reglamento de servicios auxiliares... Art. 47" / "Decreto DOF 03/05/2023"). Fix de presentación en el formateador de FUENTE (no afecta groundedness). Bajo impacto.

---

## ORDEN DE TRABAJO PARA LA PRÓXIMA SESIÓN

1. **Q6 (alta):** aplicar FIX A (léxico) + FIX B (sancion-floor a nivel de párrafo-base). Verificar con probe que Art.74 chunk #325 llegue al generador y la respuesta cite "50 a 60 veces". ~2.5¢ si se valida con Sonnet; $0 si solo se valida recuperación.
2. **Cosmético AERO-* (baja):** mapear ID interno → nombre legal en el formateador de FUENTE.
3. **Q7 (decisión, no código):** definir con negocio si el reglamento nuevo de servicios auxiliares entra al corpus federal general.
4. **NO retocar** Q1-Q5: están verbatim-correctas.

### Reglas de presupuesto (de memoria del proyecto)
- Pasos locales (léxico, probes de recuperación, AST checks) = **$0**, correrlos en terminal del usuario.
- Batchear todo lo que pida aprobación en UN script = 1 aprobación.
- NO correr evals/Sonnet sin pedir; probe $0 primero.
- Antes de dar por bueno el fix Q6: correr AMBOS evals si se toca search.py (run_eval.py = recuperación; run_eval_generacion.py = generación), porque un probe verde de recuperación NO garantiza que la generación pase.
