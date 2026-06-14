# HANDOFF — Diagnóstico de las 15 querys (prueba Streamlit)

> Fecha: Jun 2026
> Autor: auditoría $0 (grep + read contra el texto verbatim de la ley). CERO llamadas pagadas.
> Fuente de la verdad usada: `02-consolidate/output/clean/md/reglamento-de-transito-cdmx.md` (ley completa, 129 págs)
> Regla de oro de este doc: cada veredicto fue verificado contra el artículo LITERAL, no contra el "golden answer" del asesor (que también tiene errores, ver Q2 y Q1).

---

## 0. RESUMEN EJECUTIVO (lo que de verdad pasó)

El usuario sintió "3 de 15 correctas". La realidad medida contra la ley:

| Resultado | Casos | Conteo |
|---|---|---|
| ✅ Correcta (veredicto + artículo + monto fundados) | Q1, Q7, Q8, Q10, Q11, Q14, Q15 | **7** |
| 🟡 Usable pero con cita imperfecta | Q2, Q4 | **2** |
| 🔴 Peligrosamente mal | Q6, Q9, Q13 | **3** |
| ⛔ Sin respuesta (guardrail bloqueó) | Q3, Q5, Q12 | **3** |

**El hallazgo más importante de toda la auditoría:**
En las 15 querys, la respuesta correcta SIEMPRE estaba en el corpus. Verifiqué cada artículo a mano.
**NUNCA faltó el dato.** No es un problema de datos, de OCR, de chunking ni de ingesta.
Esa capa está SANA. El trabajo de las Fases 1-7 no se desperdició.

Las fallas son de TRES tipos nombrables y localizables (no "error infinito"):
1. **Recuperación/selección** llevó el artículo equivocado al generador (Q3, Q5, Q12).
2. **Razonamiento del generador** invirtió lógica o inventó una excepción (Q6, Q9).
3. **Calibración de abstención/guardrail** abstuvo o bloqueó con el dato presente (Q5, Q13).

Esto es PROGRESO, no retroceso: las fallas pasaron de estar dispersas a estar en 3 cajas con nombre.

---

## 1. SCORECARD VERBATIM (caso por caso, con número de línea de la ley)

### ✅ Q1 — Celular en soporte (GPS)  [CORRECTA, incluso más correcta que el golden]
- App dijo: te multan, Art 38 Frac II inc **e)**, 30/32/35 UMA + 3 pts lic + 1 matrícula.
- Golden decía: Art 38 Frac II inc **d)** (GPS), 10/15/20 UMA.
- Ley: inc d) = navegador GPS (L1729); inc e) = teléfono celular (L1731). Sanción e) = 30/32/35 (L1751-1753).
- VEREDICTO: el dispositivo ERA un celular (app de Uber), no un GPS. El inc e) que eligió la app es
  textualmente MÁS correcto que el golden. ✅ El asesor se equivocó hacia lo leniente, la app acertó.

### 🟡 Q2 — Pasajero sin cinturón  [veredicto OK, MONTO mal — y el golden también]
- App dijo: conductor responsable, Art 37 Frac II inc b), **10/15/20 UMA**.
- Golden decía: Art 37 Frac II inc b), **10/15/20 UMA + 1 pt**.
- Ley (L1632 + L1643-1646): inc b) → **5, 7 o 10 UMA + 1 punto**. El 10/15/20 es para el inc c) (L1647).
- VEREDICTO: veredicto y cita de fracción CORRECTOS. El MONTO está mal en la app... **y en el golden**.
  Ambos copiaron el monto del inciso equivocado. Error compartido. Fix barato (tabla de montos por inciso).

### ⛔ Q3 — Bajar pasaje en Periférico  [SIN RESPUESTA — guardrail bloqueó bien, pero no hubo reintento]
- App: GUARDRAIL bloqueó (citó Art 23 transporte público colectivo — incorrecto).
- Golden / Ley: Art **11 Frac XI** (L839): "ascenso o descenso de personas en carriles centrales" → 20/25/30 + 3 pts.
- VEREDICTO: el artículo correcto (11 XI) ESTABA en el corpus, pero la recuperación trajo el Art 23.
  El guardrail hizo su trabajo (frenó la cita mala) pero el sistema NO reintentó con el artículo correcto.
  Resultado: usuario sin respuesta. Falla de recuperación + falta de bucle de recuperación.

### 🟡 Q4 — Banqueta amarilla  [veredicto y monto OK, fracción mal]
- App dijo: multan, no corralón si estás a bordo; Art 30 Frac **II**, 10/15/20 + 1 pt.
- Golden: Art 30 Frac **V**.
- Ley: Frac V = guarnición amarilla (L1337), sanción 10/15/20 + 1 pt (L1339-1341). Frac II = vías primarias,
  MISMO monto 10/15/20 + 1 pt (L1322-1324).
- VEREDICTO: respuesta al usuario prácticamente correcta (monto y punto exactos, no-corralón correcto).
  Solo la etiqueta de fracción está mal (II en vez de V). Menor.

### ⛔ Q5 — Claxon en congestión  [SIN RESPUESTA — guardrail bloqueó en FALSO]
- App: GUARDRAIL bloqueó alegando "el contexto no especifica el monto".
- Ley: Art 7 Frac III prohíbe claxon en congestión (L473-474), y el MONTO 5/7/10 está **en la línea
  siguiente** (L475). El dato SÍ estaba.
- VEREDICTO: bloqueo FALSO. El chunk recuperado probablemente cortó la prohibición sin arrastrar la
  línea de sanción contigua. Falla de chunking-de-recuperación + guardrail demasiado estricto.

### 🔴 Q6 — Niño alto de copiloto  [PELIGROSA: lógica invertida, respuesta OPUESTA]
- App dijo: **NO te multan** — "1.50 > 1.45 y ambas condiciones deben cumplirse simultáneamente".
- Golden / Ley (L1810-1811): "pasajeros menores de doce años de edad **O** que midan menos de 1.45 m...
  deberán ocupar plazas traseras". La conjunción es **O (OR)**, no Y (AND).
- VEREDICTO: el niño tiene 10 años → menor de 12 → la obligación se dispara SIN importar la estatura.
  **SÍ se multa.** La app leyó "O" como "Y" y dio la respuesta EXACTAMENTE OPUESTA. Le dijo a un padre
  que es legal llevar a un niño de 10 años de copiloto cuando es infracción. Falla de razonamiento del LLM.

### ✅ Q7 — Vuelta continua  [CORRECTA]
- App: prohibida salvo señalamiento que la permita, Art 10 Frac X, 10/15/20 + 3 pts.
- Ley (L736): exacto. ✅

### ✅ Q8 — Luces de niebla a mediodía  [CORRECTA]
- App: Art 38 Frac II inc j), 5/7/10 + 1 pt.
- Ley (L1743-1747): exacto. ✅

### 🔴 Q9 — Alcoholímetro + copiloto sobrio  [LA MÁS PELIGROSA: alucinación con cita real]
- App dijo: "Tu amigo sobrio SÍ puede llevarse el carro — NO va al corralón. El **Art 51 permite** que si
  hay acompañante en condiciones de conducir, el vehículo no sea remitido." 🟢 Alta confianza.
- Ley: Art 50 (L2142-2147): >0.4 mg/L → arresto 20-36h + 6 pts + **"el vehículo será remitido al depósito
  vehicular, salvo los supuestos del Art 68"**. Leí TODO el Art 51 (L2155-2200): describe el procedimiento
  del retén, **NO existe ninguna excepción de "copiloto sobrio"**. Art 68 (L2668-2670): única excepción =
  vehículos con sustancias tóxicas/peligrosas o autorización de discapacidad. NO aplica aquí.
- VEREDICTO: la app **INVENTÓ una excepción que no existe** y le pegó un número de artículo real (Art 51).
  Es la alucinación más insidiosa: confiada, citada, y sobre el tema de mayor riesgo (alcohol al volante).
  Le dijo al usuario que no le incautan el carro cuando SÍ se lo incautan irrevocablemente. Falla de
  razonamiento + falla del guardrail de grounding (no cazó la cita inventada).

### ✅ Q10 — Claxon preventivo (excepción)  [CORRECTA]
- App: NO multan, uso legítimo para evitar choque, Art 7 Frac III.
- Ley (L473): la excepción expresa es "para evitar un hecho de tránsito". ✅

### ✅ Q11 — Camión torton en carriles centrales  [CORRECTA]
- App: Art 26 Frac I, 5000 > 3857 kg, 100/200/300 + 3 pts.
- Ley (L1230-1234): exacto, umbral 3,857 Kg. ✅

### ⛔ Q12 — Colores de cintas reflejantes  [SIN RESPUESTA — guardrail bloqueó, dato SÍ existía]
- App: GUARDRAIL bloqueó ("solo hay datos para REMOLQUES, Art 42").
- Golden / Ley: Art **40 Frac V inc a)** (L1876-1877): "Bandas reflejantes blanco y rojo en costados y
  posterior y **bandas reflejantes amarillas en la parte frontal**" — exactamente para vehículos de carga.
- VEREDICTO: el dato correcto (Art 40 V) ESTABA en el corpus; la recuperación trajo el de remolques (Art 42).
  Guardrail correcto al frenar, pero sin reintento al artículo correcto. Falla de recuperación.

### 🔴 Q13 — Cascajo sin lona  [FALSA NEGATIVA: "no existe" sobre dato presente]
- App dijo: "El reglamento indexado NO contiene ese dato específico."
- Golden / Ley: Art **37 Frac IV** (L1688-1690): "circular con la carga debidamente asegurada por
  tensadores... cintas y/o lonas, que evite tirar objetos o derramar sustancias" → 40/50/60 + 3 pts (L1691).
- VEREDICTO: el dato está LITERALMENTE en el corpus y la app dijo que no existe. Abstención mal calibrada.
  Menos peligrosa que Q9 (solo no ayuda, no engaña) pero igual de diagnóstica: el generador no recibió el chunk.

### ✅ Q14 — Leyenda doble semirremolque  [CORRECTA, leyenda exacta]
- App: Art 40 Frac V, "PRECAUCIÓN DOBLE SEMI REMOLQUE", 10/15/20.
- Ley (L1878-1879): leyenda verbatim idéntica. ✅

### ✅ Q15 — Camión estacionado en calle  [CORRECTA]
- App: Art 26 Frac II, 100/150/200 + 6 pts.
- Ley (L1236-1239): exacto. ✅

---

## 2. CAUSA RAÍZ (las 3 cajas)

### CAJA A — Recuperación trae el artículo vecino equivocado  (Q3, Q5, Q12)
Síntoma: el evaluador de suficiencia dice "✅ Contexto suficiente · 1 intento" y AUN ASÍ el generador cita
el artículo equivocado, y el guardrail lo caza al final sin recuperación.
- Q3: trajo Art 23 en vez de Art 11 Frac XI.
- Q12: trajo Art 42 (remolques) en vez de Art 40 Frac V (carga).
- Q5: trajo la prohibición (Art 7 III) pero NO la línea de sanción contigua (L475).
**El evaluador de suficiencia está dando falsos verdes.** Aprueba contexto que no contiene el artículo
decisivo, o que lo contiene mutilado (sin la línea de monto). Ese es el eslabón a arreglar primero.

### CAJA B — Razonamiento del generador  (Q6, Q9)
- Q6: leyó "O" (OR) como "Y" (AND) en Art 39 → respuesta opuesta.
- Q9: inventó una excepción inexistente en Art 51 → alucinación con cita real, sobre alcohol.
Estos NO se arreglan con más recuperación: el texto correcto estaba presente. Se arreglan con (1) un
guardrail de grounding que verifique que CADA afirmación de excepción esté literal en el contexto, y
(2) posiblemente reglas determinísticas para los disparadores lógicos (umbrales de edad/talla, positivo
de alcohol → depósito salvo Art 68).

### CAJA C — Abstención/guardrail mal calibrados  (Q5, Q13)
- Q13: abstuvo ("no existe") con el dato presente.
- Q5: el guardrail bloqueó pidiendo un monto que SÍ estaba.
El guardrail hoy hace dos trabajos y los confunde: (a) cazar citas falsas [bien, ver Q3/Q12] y
(b) exigir completitud de monto [mal calibrado, falso-bloquea Q5]. Y cuando bloquea, NO hay ruta de
recuperación: el usuario se queda sin nada.

---

## 3. PRIORIDAD DE ARREGLOS (cuando haya capital) — orden por palanca/costo

1. **[Mayor palanca, $0 de diseño] Endurecer el evaluador de suficiencia.**
   Hoy aprueba contexto sin el artículo decisivo. Debe verificar que el artículo/fracción que la consulta
   implica esté presente Y con su línea de sanción contigua, antes de declarar "suficiente". Mata Q3/Q5/Q12.

2. **[Seguridad] Guardrail de grounding anti-excepción inventada.** Toda frase del tipo "X permite/excepto/
   salvo" debe tener respaldo literal en el contexto o se veta y regenera. Mata Q9 (la peligrosa).

3. **[Reglas determinísticas en reglas_caso.json] disparadores lógicos:**
   - Edad < 12 O talla < 1.45 → asiento trasero obligatorio (cierra Q6).
   - Alcohol > 0.4 mg/L → depósito SIEMPRE, salvo Art 68 (tóxicos/discapacidad) (cierra Q9 por la otra vía).
   - Tabla monto-por-inciso para Art 37 y Art 38 (cierra Q2; el monto depende del inciso, no del artículo).

4. **[Ruta de recuperación tras bloqueo]** Cuando el guardrail bloquee, disparar UN reintento dirigido al
   artículo que el guardrail señala como correcto, en vez de devolver vacío. Convierte Q3/Q12 de ⛔ a ✅.

5. **[Recuperación]** Revisar por qué la línea de sanción se separa de la prohibición (Q5): el chunking de
   recuperación debe mantener juntos "prohibición + su párrafo de sanción inmediato".

---

## 4. NOTA SOBRE LOS GOLDEN ANSWERS DEL ASESOR

No son evangelio. Esta auditoría encontró:
- Q2: el golden dice 10/15/20 UMA; la ley dice 5/7/10 + 1 pt para ese inciso. **Golden equivocado.**
- Q1: el golden eligió la cita leniente (GPS, inc d); el dispositivo es un celular (inc e). La APP acertó
  más que el golden.
Conclusión: validar siempre contra el texto verbatim, no contra el golden.

---

## 5. ESTADO / COSTO / PENDIENTES

- ESTADO: cerebro NO listo para producción, pero la capa de DATOS está sana (corpus completo y correcto).
  Fallas localizadas en 3 cajas (recuperación, razonamiento, calibración). 7/15 sólidas, 2/15 usables,
  3/15 peligrosas, 3/15 sin respuesta.
- COSTO de esta auditoría: **$0** (solo grep + read contra el .md verbatim; cero Sonnet/Haiku/eval).
- BLOQUEADOR de seguridad para producción: Q9 (alucina excepción en alcohol) y Q6 (invierte lógica de
  protección infantil). Ninguna de las dos debe llegar a un usuario real. Son los gates de salida.
- PENDIENTE cuando haya capital: ejecutar la lista de la sección 3 en orden. Empezar por #1 y #2 (máxima
  palanca + seguridad), ambos de diseño $0; el costo real solo aparece al re-correr evals de generación.
- NO HACER: no correr evals pagados ni Sonnet "para ver si ya quedó" sin pedirlo. Probar primero con probes
  $0 (metadata.json + selección local + replay) como en `references/log-replay-harness-and-agent-budget.md`.

## 6. COMANDOS ÚTILES (todos $0)

```bash
# Ground-truth de cualquier cita contra la ley verbatim:
#   search_files pattern="<frase>" path=02-consolidate/output/clean/md/reglamento-de-transito-cdmx.md
# Mapa de artículo dueño de una línea (script ad-hoc usado en esta auditoría): ver execute_code del handoff.
# Reglas determinísticas viven en: router/reglas_caso.json (editable a mano, $0).
# Catálogo de ruteo: router/catalogo_articulos.json (70 arts, 876 chunks, derivado 100% del texto).
```
