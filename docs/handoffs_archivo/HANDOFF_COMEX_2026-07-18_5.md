# HANDOFF COMEX #5 — B2.4 CERRADO (extractor orden-cliente → dict + reverse-lookup). Arranca B2.5 (Streamlit MVP).

> Fecha: 2026-07-18. Dominio: COMEX / agencia aduanal. AISLADO del dominio vial.
> Regla del proyecto: $0 primero. Pedir OK antes de embeddings/evals/Sonnet.
> Handoff previo: HANDOFF_COMEX_2026-07-18_4.md (cerró B2.3 motor + harness_comex).
> TODO lo de esta sesión fue $0 (solo lectura JSON/XSD local + lxml, sin red ni LLM).

═══════════════════════════════════════════
## LO QUE SE EJECUTÓ EN ESTA SESIÓN (todo $0)
═══════════════════════════════════════════

**B2.4 ✅ Extractor de datos del cliente** — `router/comex_extractor.py`
- API: `extraer_datos(orden: dict) -> (datos: dict, reporte: dict)`.
- Toma una ORDEN DE OPERACIÓN PLANA (humana, tal como sale de una orden de
  servicio de la agencia) y arma el dict ANIDADO que consume `generar_xml()` (B2.3).
- **Tolerante a descripciones**: el cliente puede escribir la DESCRIPCIÓN en vez
  de la CLAVE de catálogo (ej. "Operador"→TipoFigura "01"). Usa reverse-lookup
  EXACTO (no fuzzy/semántico). Contrato de entrada documentado en el docstring.
- **No inventa claves**: si un valor no resuelve, lo deja tal cual y lo anota en
  `reporte["sin_resolver"]`; la REGLA DURA del motor B2.3 lo veta (una sola fuente
  de verdad para la validación dura — evita doble criterio).
- **Auto-genera IdCCP** válido (uuid4 → `CCC[5hex]-[4hex]-[4hex]-[4hex]-[12hex]`)
  si la orden no lo trae. Fecha default = now si falta.
- Traslado (TipoComp=T) → fuerza Moneda=XXX, SubTotal/Total/ValorUnitario/Importe=0
  y omite FormaPago/MetodoPago (regla cfdv40). Ingreso (I) → los incluye.
- `reporte = {resoluciones, sin_resolver, notas}` para trazabilidad completa.

**Reverse-lookup en el loader** — `router/comex_catalogos.py` (ADITIVO, no rompe API)
- Nuevo: `CATALOGOS.buscar_por_descripcion(catalogo, texto) -> (clave|None, motivo, candidatas)`.
- Match EXACTO normalizado (minúsculas + sin acentos + espacios colapsados).
- Passthrough si el texto YA es clave válida (`motivo="ya-es-clave"`).
- **Anti-ambigüedad**: si una descripción mapea a >1 clave, NO adivina → devuelve
  None + lista de candidatas (el caller decide). Índice inverso lazy+cacheado.
- Helpers internos nuevos: `_norm_desc()` y `_Catalogo._desc_index()`.

**B2.6 (ampliación) ✅ Harness extractor** — `tests/harness_comex_extractor.py`
- 4 asserts VERDES: (1) orden con CLAVES → extractor → XML+XSD verde,
  (2) orden con DESCRIPCIONES ("Operador") → resuelve a "01" → XML+XSD verde,
  (3) IdCCP autogenerado con formato válido, (4) descripción inexistente →
  sin_resolver + motor VETA (regla dura).
- Correr: `python tests/harness_comex_extractor.py` → `TODO VERDE` (exit 0).

**Verificación de no-regresión ✅ (los 3 harness verdes)**
- `python tests/harness_comex_extractor.py`  → TODO VERDE (B2.4 nuevo)
- `python tests/harness_comex.py`            → TODO VERDE (B2.3 motor intacto)
- `python scripts/test_comex_catalogos.py`   → TODOS VERDES (loader intacto)

═══════════════════════════════════════════
## PITFALLS / DECISIONES DE ESTA SESIÓN
═══════════════════════════════════════════
1. **CSD son entrada, no default**: NoCertificado tiene facet length=20 + pattern
   `[0-9]{20}` en cfdv40. El extractor los deja vacíos si la orden no los trae y
   el XSD veta → CORRECTO (el CSD real lo pone el cliente). El harness los inyecta
   como parte de la orden (no son responsabilidad del extractor inventarlos).
2. **Validación dura vive SOLO en el motor B2.3**, no en el extractor. El extractor
   traduce lo que puede sin ambigüedad; el veto Art.184-A es del motor. Evita dos
   criterios divergentes sobre "clave válida".
3. **Ejecutar SIEMPRE como módulo**: `python -m router.comex_extractor` (no
   `python router/comex_extractor.py` → ModuleNotFoundError 'router').

═══════════════════════════════════════════
## ESTADO EN EL PLAN BLOQUE 2
═══════════════════════════════════════════
- B2.1 (mapa de campos): ✅
- B2.2 (loader catálogos): ✅  (+ reverse-lookup añadido esta sesión)
- B2.3 (motor plantilla → XML + XSD): ✅
- **B2.4 (extractor orden-cliente → dict): ✅ ← CERRADO ESTA SESIÓN**
- B2.6 (harness): ✅ 2 harness verdes (motor + extractor). Ampliable.
- **B2.5 (Streamlit MVP): ❌ ← SIGUIENTE PASO**

═══════════════════════════════════════════
## SIGUIENTE PASO — B2.5 Streamlit MVP (arranca $0)
═══════════════════════════════════════════
Objetivo: UI que cierre el ciclo orden → XML pre-timbre, visible para demo a clientes.
- Crear `app_comex.py` SEPARADO (NO tocar app.py vial). Puerto distinto de :8501.
- Flujo UI:
  1. Formulario (o carga de un JSON de orden) con los campos del contrato de
     `router/comex_extractor.py` (ver docstring — es el esquema de entrada).
  2. Llamar `extraer_datos(orden)` → mostrar `reporte`: resoluciones (verde),
     sin_resolver (rojo, con candidatas), notas (IdCCP generado, etc.).
  3. Llamar `generar_xml(datos)` → mostrar tabla de trazabilidad por atributo
     (ruta/atributo/valor/catálogo/ok/motivo) verde/rojo.
  4. Si `reporte["ok"]` → botón descargar el XML pre-timbre.
- Todo $0 (sin LLM). El extractor determinista cubre el MVP; la extracción difusa
  desde PDF/factura (LLM) es fase posterior → pedir OK antes de gastar.

═══════════════════════════════════════════
## PENDIENTES / DECISIONES ABIERTAS (heredadas + estado)
═══════════════════════════════════════════
1. **[ABIERTO] Ejemplo GOLD real timbrado anonimizado**. Sin él no hay harness
   end-to-end fino de timbrado. Las plantillas T01–T07 son estructurales, no gold.
2. **[ABIERTO] Extraer c_ClaveUnidad (catCFDI ~2400 claves)** — hueco B2.1.
   Mercancia@ClaveUnidad sigue como ADVERTENCIA (no veto).
3. **[ABIERTO] Integración PAC para timbrado** — el motor produce CFDI PRE-TIMBRE;
   el TimbreFiscalDigital (UUID + SelloSAT) lo agrega un PAC vía su API. Se
   REQUIERE contratar un PAC (ej. el mismo SPR190613I52 de las plantillas, o
   Finkok/SW/Facturama). Sin PAC no hay CFDI válido ante el SAT. Decidir proveedor
   y credenciales de sandbox → fase de integración (con costo → pedir OK).
4. **[HEREDADO] TFD v11 reconstruido** (no descargado). Compila, es estándar.
5. **[HEREDADO] P5 (chunking+embeddings normativo)** pendiente (con costo → OK).

═══════════════════════════════════════════
## UBICACIONES CLAVE (rutas absolutas dentro de paso-cero/)
═══════════════════════════════════════════
- Extractor B2.4:       router/comex_extractor.py     (extraer_datos)
- Harness extractor:    tests/harness_comex_extractor.py  (4 asserts, exit 0)
- Reverse-lookup:       router/comex_catalogos.py     (CATALOGOS.buscar_por_descripcion)
- Motor B2.3:           router/comex_cartaporte.py    (generar_xml)
- Harness motor:        tests/harness_comex.py
- Insumos: data/comex/cartaporte31_campos.json, data/comex/catalogos/*,
  xsd/_cfdi40_cartaporte31_agg.xsd, data/comex/templates/plantillas_cartaporte31/*

═══════════════════════════════════════════
## REGLAS QUE EL SIGUIENTE AGENTE NO DEBE OLVIDAR
═══════════════════════════════════════════
- $0 primero; pedir OK antes de embeddings/evals/Sonnet/PAC.
- COMEX aislado del vial: NO tocar app.py vial, índices viales, search.py de prod.
- Catálogos = JSON determinista, lookup EXACTO, JAMÁS FAISS ni fuzzy. Clave mal = Art.184-A.
- La validación dura vive en el MOTOR B2.3, no en el extractor.
- El motor NUNCA emite XML con clave inválida (devuelve None + reporte).
- Ejecutar módulos con `python -m router.xxx` desde la raíz.
- Ningún fix es válido sin harness verde (los 3: extractor, motor, loader).
- app.py vial NO se toca; B2.5 crea app_comex.py separado en otro puerto.
