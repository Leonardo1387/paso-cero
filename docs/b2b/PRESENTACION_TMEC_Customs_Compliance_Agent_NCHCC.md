# T-MEC Customs & Trade Compliance AI Agent
## Documento base para presentación — North Carolina Hispanic Chamber of Commerce

---

## 1. Qué hace y para qué (explicación breve)

Es un **asistente de inteligencia artificial especializado en cumplimiento aduanero y de comercio exterior México–EE.UU. bajo el T-MEC/USMCA**. El exportador, importador o su equipo le hace una pregunta en lenguaje natural (inglés o español) y recibe en segundos una respuesta **fundamentada en la normativa mexicana vigente, con cita del artículo o regla exacta**, más el checklist de datos y documentos que necesita para cumplir.

**Para qué sirve:** evita multas por subvaluación, clasificación inexacta o falta de padrón; acelera el despacho; y le da a la empresa de Carolina del Norte una respuesta de nivel experto sin pagar cada consulta a un agente aduanal o abogado. No sustituye al agente aduanal — lo prepara: llega a la mesa sabiendo exactamente qué pedir y qué papel firmar.

**Lo importante:** el agente **no inventa**. Solo responde con base en los textos legales cargados; si no hay evidencia suficiente en la norma, lo dice en lugar de arriesgar una respuesta falsa (guardrail anti-alucinación). Las respuestas de datos duros (aranceles, catálogos) son **deterministas**: salen de tablas oficiales, no de una estimación del modelo.

---

## 2. Ejemplos de consultas que resuelve (flujo completo)

A continuación, 4 casos reales que muestran el rango del agente. En cada uno se indica **qué entrega** y **sobre qué documentación** basa la respuesta.

---

### Ejemplo 1 — ¿Mi embarque a México necesita Carta Porte?
> *"Does my shipment to Mexico need a Carta Porte?"*

**Qué entrega el agente:**
- **Sí / No** con la razón (regla general: el traslado de mercancías en territorio nacional por autotransporte, ferroviario, marítimo o aéreo requiere CFDI con Complemento Carta Porte 3.1).
- **Explicación**: quién debe emitirlo (transportista vs. dueño de la mercancía), cuándo aplica el tramo internacional y cuándo no.
- **Qué datos necesitas** para generarlo: RFC/figura de transporte, clave de producto/servicio (c_ClaveProdServCP), clave de unidad, origen-destino con código postal y localidad, tipo de permiso SCT, datos del autotransporte, mercancía y peso.

**Base documental:** `Carta_Porte_31.md`, `Instructivo_ComplementoCartaPorte_Autotransporte_31.md` (y variantes aéreo/marítimo/ferroviario), `guia-completo-carta-porte.md`, `Anexo_20_Guia_de_llenado_CFDI.md`, y los **catálogos deterministas** de Carta Porte 3.1 (c_ClaveProdServCP, c_TipoPermiso, c_FiguraTransporte, c_Localidad, c_CodigoPostal, matriz de errores de validación).

---

### Ejemplo 2 — Transferencia virtual entre empresas IMMEX sin pagar impuestos
> *"How do I legally transfer temporarily imported goods to another IMMEX company (virtual transfer) without paying import duties, and what pedimento codes are required?"*

**Qué entrega el agente:**
- **Procedimiento paso a paso** de la transferencia virtual entre empresas con Programa IMMEX (operaciones virtuales), citando las **reglas 1.6.17 y 4.3.21 de las RGCE** y el marco del **Decreto IMMEX**.
- **Códigos de pedimento exactos** (p. ej. clave **V1**), la obligación de **transmitir el acuse de valor / pedimentos virtuales de exportación e importación de forma simultánea** y los **plazos de presentación**.
- Advertencia de compliance: la mercancía sigue en régimen temporal; no se paga IGI si se cumplen forma y plazos.

**Base documental:** `ReglasGeneralesComercioExteriorpara2026.md` y `DOF_RGCE_2026.md` (RGCE 2026 completas), `Decreto_IMMEX_reforma_2020.md`, `IMMEX.md`, `Ley_Aduanera_vigente.md`, `Reglamento_Ley_Aduanera.md`.

---

### Ejemplo 3 — Valor en aduana e incrementables bajo Incoterm FOB (MVE)
> *"If I buy goods FOB from a supplier in NC, do I include inland freight, insurance and packaging in the Customs Value (Valor en Aduana) for the MVE?"*

**Qué entrega el agente:**
- Qué conceptos son **incrementables obligatorios** al valor de transacción (**Art. 65 de la Ley Aduanera**): fletes, seguros, embalajes, comisiones, regalías, etc., hasta el lugar de introducción a México.
- Cómo, bajo **FOB**, el flete internacional y el seguro **deben sumarse** a la base gravable y **declararse en la Manifestación de Valor Electrónica (MVE)** para evitar multas por **subvaluación**.
- Checklist de soportes: factura, póliza de seguro, contrato, documento de transporte.

**Base documental (lo tenemos):** `Ley_Aduanera_vigente.md` (Art. 64–78), `Reglamento_Ley_Aduanera.md`, RGCE 2026 (secciones de valoración y MVE).

---

### Ejemplo 4 — Clasificación arancelaria y regla de origen T-MEC (lookup determinista)
> *"My product is HS 6309.00.01 — what tariff applies, and what is the T-MEC rule of origin for my category?"*

**Qué entrega el agente:**
- **Lookup determinista** de la fracción en la TIGIE: p. ej. **6309.00.01 — "Artículos de prendería" — Arancel de importación 25%, exportación exenta** (dato tomado tal cual del catálogo oficial, no estimado).
- **Regla de origen T-MEC** aplicable a la categoría, con cita del capítulo/anexo del Tratado, y qué se necesita para el **certificado de origen** (los 9 elementos de certificación).
- Nota clara: la **tasa preferencial T-MEC** (normalmente 0% si se cumple el origen) frente a la **tasa general (NMF)** que muestra la TIGIE.

**Base documental:** catálogo determinista **`fraccionesarancelarias_ligie_...json` (8,184 fracciones con % de arancel)**, `LIGIE_Unificada_TIGIE_20250728.md`, `DOF_LIGIE.md`, `T-MEC.md` (reglas de origen y certificación), `Tratado_de_Montevideo_1980_ALADI.md`, notas nacionales TIGIE.

---

> Otros casos que el mismo motor resuelve con la base actual: **cuotas compensatorias / antidumping y prueba de origen no-chino** (Ley de Comercio Exterior), **cambio de régimen y desperdicios/scrap** (regla 1.6.9 RGCE), **Padrón de Sectores Específicos — calzado y textiles, Sectores 10 y 11 del Anexo 10, causales de suspensión regla 1.3.3**, y **PAMA / defensa por embargo precautorio** (Reglamento LA + RGCE 1.6.21).

---

## 3. Sobre qué documentación se basa el agente

### 3.1 
**Leyes y reglamentos:** Ley Aduanera vigente, Reglamento de la Ley Aduanera, Ley de Comercio Exterior, Código Fiscal de la Federación, Ley Federal de Derechos, Ley del IVA, Ley del IEPS, Ley de Caminos, Puentes y Autotransporte Federal.

**Reglas y anexos:** Reglas Generales de Comercio Exterior 2026 (RGCE completas + modificaciones anticipadas), Anexos 1 al 31 de las RGCE, Resolución Miscelánea Fiscal 2026 y anexos, RFA 2026.

**T-MEC / origen:** Tratado T-MEC completo, Tratado de Montevideo (ALADI), correlación SCIAN-TIGIE.

**Clasificación / aranceles (deterministas):** LIGIE/TIGIE unificada, **8,184 fracciones arancelarias con arancel de imp/exp**, niveles arancelarios, notas nacionales.

**Carta Porte / CFDI:** Complemento Carta Porte 3.1, instructivos por modo de transporte (auto, aéreo, marítimo, ferroviario), Anexo 20 (guía de llenado CFDI), guía completa Carta Porte, y **~40 catálogos oficiales** (claves de producto/servicio, unidades, localidades, códigos postales, incoterms, países, monedas, figuras de transporte, materiales peligrosos, matriz de validación de errores).

**IMMEX / operación:** Decreto IMMEX, manuales VUCEM (registro de usuarios, sellos digitales, transmisión electrónica, pedimentos-COVE), lineamientos técnicos de registros.

**NOMs de etiquetado/comercial:** NOM-004, 015, 024, 050, 051, 141.




---

## 4. Inversión

**Pago único de $35,000 MXN**, que **incluye 12 meses de mantenimiento** (actualizaciones normativas, corrección de respuestas y soporte del agente durante el primer año).

---

## 5. Mensaje de cierre

> "Sus empresas afiliadas que exportan de Carolina del Norte a México dejan de adivinar el cumplimiento aduanero. Con este agente, cualquier miembro pregunta en inglés o español y obtiene, en segundos, la respuesta fundamentada en la ley mexicana — con el artículo citado, el checklist de documentos y las claves de pedimento exactas — antes de siquiera hablar con su agente aduanal. Menos multas, despachos más rápidos, y conocimiento experto disponible 24/7 por una fracción del costo de una asesoría tradicional."
