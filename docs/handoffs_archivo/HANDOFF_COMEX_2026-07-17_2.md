# HANDOFF COMEX #2 — Bloque 1 CERRADO. Corpus ingerido, extraído, catálogos deterministas listos. Arranca Bloque 2 (motor Carta Porte).

> Fecha: 2026-07-17. Dominio: COMEX / agencia aduanal. AISLADO del dominio vial.
> Regla del proyecto: $0 primero. Pedir OK antes de embeddings/evals/Sonnet.
> Handoff previo: HANDOFF_COMEX_2026-07-17_1.md (inventario). Este cierra la ejecución P1–P4.

═══════════════════════════════════════════
## VISIÓN (el "para qué" — no perder de vista)
═══════════════════════════════════════════
Sistema agéntico para agencia aduanal que, dado (a) corpus normativo COMEX vigente y
(b) documentación del cliente para una operación, GENERE los documentos oficiales
(Carta Porte / CFDI+complemento, pedimento, DODA) correctos, fundamentados y auditables.
Mismo MOTOR que el dominio vial (RAG agéntico grounded + 3 naturalezas), distinto DOMINIO.

**MVP objetivo inmediato:** Streamlit donde se cargan los documentos de la operación →
el sistema extrae campos → mapea contra catálogos deterministas → arma el Complemento
Carta Porte 3.1 → valida contra XSD → entrega XML + reporte de qué campos rellenó y de dónde.

**Conexión con la firma de abogados (confirmada):** el MOTOR es compartido y domain-agnostic.
- Fase 12 (generación de documentos) que construimos aquí = corazón del "Motor de
  Estructuración Fiduciaria" de la firma.
- El validador "claves/estructura contra norma" = mismo músculo que "Auditoría Masiva /
  Due Diligence Circular 1/2005" (el nicho de $5M), pero invertido (auditar en vez de generar).
- Monitor DOF + Agente Redactor = "Módulo Galicia" (boletín normativo).
COMEX no aleja de la firma: le fabrica la mitad del motor. La firma necesitará corpus nuevo
(financiero/civil/mercantil) + modo "auditoría por lotes", pero el pipeline se reusa.

═══════════════════════════════════════════
## LO QUE SE EJECUTÓ EN ESTA SESIÓN (Bloque 1, todo $0)
═══════════════════════════════════════════
Scripts creados (reejecutables, idempotentes) en `scripts/`:
- comex_p1_ingesta.py, comex_p2_extraccion.py, comex_p3_catalogos.py, comex_p4_limpieza.py

**P1 ✅ Ingesta física + manifiesto**
- 209 archivos copiados de `C:\Users\Admin\Documents\leyes para genera carta porte`
  → `01-ocr/input/comex/` (292 MB, preserva subcarpetas WSDL/XSD VUCEM).
- Manifiesto: `01-ocr/input/comex/_MANIFIESTO_COMEX.csv` (sha256, páginas, naturaleza, etc.).
- Naturaleza: A=172 normativo / B=20 catálogo / C=17 plantilla. 0 PDF dañados.

**P2 ✅ Extracción de texto** (pdfplumber + PyPDF2 fallback + python-docx; SIN OCR)
- 167/167 normativos (PDF+DOCX, incl. 21 Notas TIGIE) → `.md` en `02-consolidate/output/comex/` (33 MB).
- 0 errores. 2 SPARSE (poco texto/pág, NO críticos): Manual_SAAI_M3_tesis_UNAM.pdf (archivable)
  y ReportesporPortal.pdf. Reporte: `02-consolidate/output/comex/_REPORTE_EXTRACCION.json`.

**P3 ✅ Catálogos → JSON determinista** (openpyxl + xlrd) — EL ACTIVO MÁS VALIOSO
- 63 hojas → 64 JSON en `data/comex/catalogos/` (102 MB). **507,608 registros deterministas.**
- Índice: `data/comex/catalogos/_INDICE_CATALOGOS.json`.
- Joyas: c_FraccionArancelaria (11,521), NICO LIGIE (11,507), c_ClaveProdServCP Carta Porte
  (48,759), c_Colonia (60,102), c_CodigoPostal (95,755 en 2 partes), + correlación TIGIE-SCIAN.
- Formato: cada JSON = {meta:{fuente,sha256,hoja,columnas,n_registros}, registros:[{col:val}]}.
- REGLA DURA: estos NUNCA van a FAISS. Lookup exacto. Una clave mal = Art.184-A, multa.

**P4 ✅ Limpieza/normalización**
- Manifiesto enriquecido: `01-ocr/input/comex/_MANIFIESTO_COMEX_v2.csv` (usar ESTE de aquí en adelante).
- 0 duplicados exactos (sha256). Flag 'anticipada' afinado: 27 reales (antes 92 falsos positivos).
- Vigencia marcada por familia/año: 208 vigentes, 1 SUPERSEDED (Anexo22 RGCE 2025, conservado
  como histórico por Regla 1.3 RMF). 24 .md normalizados (whitespace).

**Docs nuevos integrados y verificados:**
- `Modelo_M1-7_2daRMRGCE2024_doda.pdf` (3 pp) = INSTRUCTIVO OFICIAL campo-por-campo del DODA
  (layout + tabla Campo/Descripción + contenido del QR ISO/IEC 18004). **Cierra DODA al 100%**
  (el Boletín 30 solo tenía el concepto). Naturaleza C (plantilla) + A (norma de referencia).
- `guia-completo-carta-porte.pdf` (31 pp) = guía didáctica Carta Porte 2023. Oro para el
  mapeo de campos del motor (Bloque 2). Naturaleza A.

═══════════════════════════════════════════
## ESTADO EN EL MAPA DE 12 FASES (dominio COMEX)
═══════════════════════════════════════════
- Fases 1–2 (inventario/fuentes): ✅
- Fase 3 (extracción/conversión): ✅ (P1–P2)
- Fase 4 (limpieza/normalización): ✅ (P4)
- Fase 5 (chunking/enriquecimiento): ❌ pendiente (P5 del handoff #1 — normativo → chunks)
- Fases 6–11 (quality gate, índice híbrido, query transform, retrieval, loop agéntico, guardrails): ❌
- Fase 12 (generación de documentos = el MVP): ❌ ← objetivo del Bloque 2

═══════════════════════════════════════════
## BLOQUE 2 — PLAN PROPUESTO (motor Carta Porte antes que el RAG normativo)
═══════════════════════════════════════════
Racional: la Carta Porte 3.1 es un formato ESTRUCTURADO con validación estricta (XSD). Para
el MVP el valor es "lleno los campos correctos y valido contra el esquema", no "razono sobre
la ley". El RAG normativo entra DESPUÉS (fundamentar / clasificación dudosa). No construir el
generador sin catálogos deterministas (ya listos ✅) ni validación XSD = generador de multas.

Pasos sugeridos (confirmar con el usuario antes de codear):
- **B2.1 [$0] Mapa de campos Carta Porte 3.1.** Del XSD + Estándar + Matriz de Errores +
  guia-completo-carta-porte.pdf, extraer la lista de campos obligatorios/opcionales del
  Complemento y a qué catálogo determinista mapea cada uno (ClaveProdServCP, ClaveUnidad,
  c_Colonia, c_CodigoPostal, c_Pais, etc.). Entregable: `data/comex/cartaporte31_campos.json`.
- **B2.2 [$0] Loader determinista de catálogos.** Módulo `router/comex_catalogos.py` con
  funciones lookup exactas (validar fracción, resolver ClaveProdServ, validar CP↔colonia).
  Patrón: igual que `router/autoridad_multa.py` del vial (JSON lookup, NO FAISS).
- **B2.3 [$0] Motor de plantilla Carta Porte.** Genera el XML del Complemento Carta Porte 3.1
  a partir de un dict de datos de operación; valida contra el XSD (lxml). Sin extracción aún:
  primero que arme y valide un XML correcto desde datos manuales/de prueba.
- **B2.4 [$0] Extractor de datos del documento del cliente** (factura/packing → dict de campos).
  Empezar simple (parsing estructurado / regex); IA de extracción sólo si hace falta (pedir OK).
- **B2.5 [$0] Streamlit MVP.** Página: subir docs → extraer → mapear catálogos → generar XML →
  validar XSD → mostrar resultado + trazabilidad de campos. AISLADO de la app vial.
- **B2.6 [$0] harness_comex.py** con casos GOLD del dominio (sin tocar harness vial).

Orden recomendado: B2.1 → B2.2 → B2.3 (aquí ya hay un generador que valida) → B2.5 (vitrina)
→ B2.4 (extracción real) → B2.6. El RAG normativo (P5/Fase 5–11) puede ir en paralelo/después.

═══════════════════════════════════════════
## PENDIENTES / DECISIONES ABIERTAS
═══════════════════════════════════════════
1. **Falta ejemplo real anonimizado** (factura + su Carta Porte XML ya emitida). No se encontró.
   Sin él, B2.3/B2.4 se validan contra el XSD pero "a ciegas" en el mapeo fino. Conseguir 1 caso
   GOLD desbloquea harness_comex de punta a punta. NO bloquea arrancar B2.1–B2.3.
2. **P5 (chunking+embeddings normativo)** sigue pendiente y es la única parte con costo (local,
   ~$0 pero pedir OK). No es prerrequisito del MVP Carta Porte; sí lo es para "fundamentar en ley".
3. Menores (no bloquean): borrar `VUCEM_documento_SIN_IDENTIFICAR_revisar.pdf` (1 pág vacía);
   archivar tesis UNAM como material didáctico.
4. Instructivo técnico DODA vigente para AUTOMATIZAR su generación (Fase 12) — el Modelo M1.7 ya
   da el layout; para generación real convendría un ejemplo de DODA con QR.

═══════════════════════════════════════════
## UBICACIONES CLAVE (rutas absolutas)
═══════════════════════════════════════════
- Corpus fuente:        01-ocr/input/comex/ (+ _MANIFIESTO_COMEX_v2.csv ← usar este)
- Texto normativo:      02-consolidate/output/comex/*.md (167) + _REPORTE_EXTRACCION.json
- Catálogos JSON:       data/comex/catalogos/*.json (64) + _INDICE_CATALOGOS.json
- Scripts P1–P4:        scripts/comex_p{1,2,3,4}_*.py (reejecutables)
- Docs diseño previos:  docs/*COMEX*2026-07-17.md
- Handoff inventario:   HANDOFF_COMEX_2026-07-17_1.md

═══════════════════════════════════════════
## REGLAS QUE EL SIGUIENTE AGENTE NO DEBE OLVIDAR
═══════════════════════════════════════════
- $0 primero; pedir OK antes de embeddings/evals/Sonnet.
- COMEX aislado del vial: NO tocar índices viales, search.py de prod, ni harness vial.
- Catálogos (fracción/NICO/claves/CP/colonia) = JSON determinista, JAMÁS a FAISS.
- Versiones anticipadas/superseded = se CONSERVAN con fecha+hash (trazabilidad Regla 1.3 RMF).
- Nada de fixes superficiales; diagnosticar causa raíz antes de tocar código.
- Guardián de no-regresión: si se toca el sistema vial, harness vial debe quedar verde.
