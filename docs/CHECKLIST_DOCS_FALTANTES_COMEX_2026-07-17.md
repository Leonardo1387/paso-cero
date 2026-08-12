# CHECKLIST — Documentación FALTANTE para completar el corpus COMEX
> Fecha: 2026-07-17. Estado: lista de compras (qué buscar y dónde).
> Contexto: se comparó el corpus actual (93 PDFs) contra los 7 puntos del programa
> (Pedimento, Carta Porte, MVE, Certificados de Origen, Anexo 24, Clasificación).
>
> CORRECCIÓN DE DISEÑO (indicada por el usuario 2026-07-17): las VERSIONES ANTICIPADAS
> de la RMF/RGCE NO son ruido. Se conservan TODAS con su fecha y hash. Motivo: Regla 1.3
> RMF — los beneficios aplican desde el Portal SAT antes del DOF. La trazabilidad temporal
> ("qué regla estaba vigente el día X que mi cliente timbró") es un activo legal.
> Implicación: el corpus guarda el HISTÓRICO versionado + marca cuál está VIGENTE hoy.

---

## LEYENDA DE FUENTES OFICIALES (dónde descargar)
- **DOF** = Diario Oficial de la Federación (dof.gob.mx) — texto publicado oficial.
- **SAT** = Portal SAT (sat.gob.mx) — versiones anticipadas, catálogos, instructivos.
- **VUCEM** = Ventanilla Única (ventanillaunica.gob.mx) — manuales MVE, guías.
- **SNICE** = Sistema Nacional de Información de Comercio Exterior (snice.gob.mx) — TIGIE, RRNAs.
- **DGCE/SE** = Secretaría de Economía — reglas de origen, permisos.
- **Cámara de Diputados** = diputados.gob.mx/LeyesBiblio — leyes federales vigentes (PDF).

---

## 🔴 PRIORIDAD 1 — CRÍTICO (sin esto el programa NO puede validar nada)

### 1. Ley Aduanera (LA) — EL HUECO MÁS GRAVE
- Tienes `Reg_LAdua.pdf` (el REGLAMENTO) pero NO la LEY.
- Tu propio documento cita Art. 6, 16-A, 36, 37-A, 59-V, 81, 112, 184-A de la Ley Aduanera.
- Buscar: **"Ley Aduanera"** vigente 2026 (última reforma, incluye reforma aduanera 2026).
- Fuente: Cámara de Diputados (LeyesBiblio) o DOF.

### 2. TIGIE — Tarifa de la Ley de los Impuestos Generales de Importación y Exportación
- Indispensable para el punto 7 (clasificación arancelaria / perito merciológico).
- Sin la TIGIE NO se puede clasificar una mercancía ni validar fracción/NICO.
- Buscar: **"Ley de los Impuestos Generales de Importación y de Exportación (LIGIE)"**
  + su **Tarifa (TIGIE)** vigente 2026.
- Fuente: DOF / SNICE.

### 3. Notas Explicativas de la TIGIE (NENALADI / Notas del Sistema Armonizado)
- Requeridas para aplicar las Reglas Generales de clasificación (secuencia TIGIE).
- Buscar: **"Notas Explicativas de la Tarifa de la Ley de los Impuestos Generales de
  Importación y de Exportación"**.
- Fuente: DOF / SNICE.

### 4. Catálogos oficiales del Complemento Carta Porte (c_*)
- Para el punto 5 (Carta Porte). Son las tablas deterministas (van a JSON lookup, NO FAISS).
- Buscar: **"Catálogos del Complemento Carta Porte"** versión 3.1 (archivo .xls/.xlsx del SAT):
  c_ClaveProdServCP, c_ClaveUnidad, c_TipoEmbalaje, c_MaterialPeligroso, c_ConfigAutotransporte,
  c_FiguraTransporte, c_Municipio, c_Localidad, c_Colonia, c_CodigoPostal, c_Estaciones, etc.
- Fuente: SAT (sección Factura Electrónica → Carta Porte).

### 5. Estándar técnico + Instructivo de llenado del Complemento Carta Porte 3.1
- Define nodos como RemolquesCCP, PesoBrutoVehicular, criterio 30 km tramos federales.
- Buscar: **"Estándar del Complemento Carta Porte"** y **"Instructivo de llenado del CFDI con
  Complemento Carta Porte"** (Autotransporte / Ferroviario / Marítimo / Aéreo), versión vigente.
- Fuente: SAT.

---

## 🟠 PRIORIDAD 2 — ALTO (necesarios para blindaje fiscal y CFDI)

### 6. Anexo 20 de la RMF — Estándar técnico del CFDI 4.0
- Base del punto 1 (ingesta de CFDI de ingreso/traslado). El Anexo 22 que tienes es de RGCE
  (pedimento), NO el Anexo 20 de RMF (CFDI). Confirmar que lo tienes; en el inventario no aparece.
- Buscar: **"Anexo 20 RMF 2026 CFDI 4.0"** (estándar + guía de llenado).
- Fuente: SAT / DOF.

### 7. Guía de llenado del CFDI 4.0 (comprobante base) + catálogos c_ del CFDI
- c_ClaveProdServ, c_ClaveUnidad, c_Moneda, c_Pais, c_RegimenFiscal, c_UsoCFDI, c_FormaPago.
- Fuente: SAT.

### 8. Manual de Operación / VUCEM — Manifestación de Valor Electrónica (MVE / "BUSEM")
- Punto 1 y punto "MVE Automatizada". Define el acuse electrónico de la MVE, campos y layout.
- Ojo: tu documento menciona "BUSEM"; el nombre oficial suele ser MVE en VUCEM. Confirmar cuál
  usa tu cliente/agencia. Buscar: **"Manifestación de Valor VUCEM manual"** +
  **"Instructivo Manifestación de Valor"** + reglas Art. 59 fracc. III LA.
- Fuente: VUCEM.

### 9. Manual Técnico SAAI M3 (layout de transmisión del pedimento)
- Punto 3 (sintaxis M3, CR/LF por campo, validador). El Anexo 22 da el FORMATO impreso del
  pedimento; el manual M3 da el ARCHIVO de intercambio electrónico (estructura de registros).
- Buscar: **"Manual SAAI M3"** / **"Manual Técnico del Sistema Automatizado Aduanero Integral"**
  / lineamientos de la Ventanilla Digital para el pedimento electrónico.
- Fuente: SAT/AGA (Administración General de Aduanas). NOTA: puede no ser público; a veces se
  obtiene vía prevalidador/agente aduanal. Marcar si hay que pedirlo a un tercero.

### 10. Apéndices del Anexo 22 (confirmar completos)
- El Anexo 22 que tienes (133 pp) debe incluir Apéndices 1-16 (país, moneda, unidad de medida,
  método de valoración, incrementables, transporte, etc.). P4 de la ingesta lo verificará; si
  faltan apéndices sueltos, conseguirlos del DOF. (No es documento nuevo si ya vienen dentro.)

---

## 🟡 PRIORIDAD 3 — MEDIO (impuestos, origen y RRNAs)

### 11. Ley del IVA + Ley del IEPS
- Para calcular contribuciones de importación en el pedimento (bloque de impuestos).
- Fuente: Cámara de Diputados.

### 12. Ley Federal de Derechos (LFD)
- Para el DTA (Derecho de Trámite Aduanero) y derechos de prevalidación.
- Fuente: Cámara de Diputados.

### 13. Ley de Comercio Exterior (LCE) + su Reglamento
- Marco de RRNAs, cupos, permisos SE (claves C1, C2), cuotas compensatorias.
- Fuente: Cámara de Diputados / DOF.

### 14. Tratados y Reglas de Origen (punto 6 — Certificados de Origen)
- **T-MEC**: texto del Capítulo de Reglas de Origen + Reglamentaciones Uniformes + formato de
  certificación de origen.
- **ALADI**: acuerdos aplicables + certificado de origen ALADI + tabla de correlación NALADISA/
  NALADINA vs Sistema Armonizado.
- Otros TLC que use tu cliente (según sus mercados). Formatos: EUR.1, e-CO.
- Fuente: SE / SNICE / Secretaría de Economía (Tratados).

### 15. Decreto IMMEX + Anexos 24 y 31 (control de inventarios)
- Punto 4 (blindaje IMMEX / materialidad Art. 112 LA). Tienes `Anexo24delasRGCEpara2026.pdf`
  (RGCE) — confirmar si es el Anexo 24 de control de inventarios IMMEX o un anexo distinto de RGCE.
- Buscar: **"Decreto IMMEX"** vigente + **"Anexo 24 control de inventarios"** +
  **"Anexo 31 IMMEX"** (VAT/IEPS certification).
- Fuente: DOF / SAT.

### 16. NOMs de etiquetado / información comercial (RRNAs frecuentes)
- Según giro del cliente: NOM-050-SCFI, NOM-051-SCFI, NOM-004-SCFI, etc.
- Fuente: DOF / SNICE. (Solo las aplicables al giro del cliente piloto.)

---

## 🟢 PRIORIDAD 4 — DESEABLE (ejemplos reales para validar extracción)

### 17. Documentos de ejemplo ANONIMIZADOS (2-5 de cada uno)
- CFDI de ingreso/traslado (XML), Bill of Lading / guía aérea / carta porte terrestre,
  acuse MVE de VUCEM, un pedimento pagado real, un DODA con QR, un certificado de origen.
- No son "ley", pero son ORO para probar que la ingesta extrae bien los campos (punto 1-2).
- Fuente: tu propia agencia / cliente piloto (anonimizados).

---

## 📡 FUENTES A MONITOREAR EN CONTINUO (no un PDF, sino un feed)
Por la corrección de las versiones anticipadas, el sistema debe vigilar estas fuentes de forma
recurrente (esto es fase posterior, pero lo anoto para que lo tengas presente):
- Portal SAT → sección "Versiones anticipadas de las RM a la RMF/RGCE" (semanal).
- DOF → buscador de RMF/RGCE/Anexos.
- SNICE → cambios a TIGIE / RRNAs.
- VUCEM → avisos de MVE y catálogos.

---

## RESUMEN EJECUTIVO — qué conseguir YA (top 5 que desbloquean todo)
1. **Ley Aduanera** (la ley, no solo el reglamento). ← el hueco más grave.
2. **TIGIE + Notas Explicativas**. ← sin esto no hay clasificación arancelaria.
3. **Catálogos Carta Porte 3.1 (c_*)** + Estándar + Instructivo de llenado.
4. **Anexo 20 RMF (CFDI 4.0)** + guía de llenado + catálogos c_ del CFDI.
5. **Manual/Instructivo MVE (VUCEM)** + **Manual SAAI M3** (este último quizá vía prevalidador).

Con estos 5 + lo que ya tienes, se cubre el 90% de los 7 puntos. El resto (impuestos, TLCs,
IMMEX, NOMs) se agrega por prioridad según el cliente piloto.
