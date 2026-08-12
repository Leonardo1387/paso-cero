# HANDOFF COMEX #1 — Corpus completo, seguro y limpio. Listo para diseñar ingesta.
> Fecha: 2026-07-17. Dominio: COMEX / agencia aduanal (pedimentos, carta porte, MVE,
> certificados de origen, clasificación arancelaria). AISLADO del dominio vial.
> Regla del proyecto: $0 primero. Nada de embeddings/evals/Sonnet sin OK explícito.

## CONTEXTO EN UNA LÍNEA
Se completó, escaneó (seguridad) y limpió el corpus fuente COMEX. Cobertura de los 7
puntos ≈ 95%. Falta SOLO decidir arquitectura de ingesta y ejecutarla. NO se ha tocado
código ni corrido nada — puro data engineering de inventario.

## ESTADO DEL CORPUS (ubicación: C:\Users\Admin\Documents\leyes para genera carta porte)
- ~191 archivos + carpetas WSDL/XSD de VUCEM. 144 PDF, 21 DOCX (Notas TIGIE), 20 XLS/XLSX
  (catálogos c_*), 5 ZIP, 3 TXT (XSD/XSLT Carta Porte).
- Seguridad: ✅ LIMPIO. 0 JavaScript/OpenAction/Launch reales (23 hits byte-level eran
  falsos positivos en streams comprimidos), 0 inyección de prompts. Método: escaneo
  byte-level + parser estructural PyPDF2 + regex anti-inyección sobre texto extraído.
- Limpieza: 3 duplicados exactos borrados, 31 archivos crípticos renombrados a nombres
  legibles (vucem*→VUCEM_*, leyes→nombre claro, Notas III/IV corregidas).

## HUECOS: TODOS LOS CRÍTICOS CERRADOS ✅
| Punto | Documento | Estado |
|---|---|---|
| Ley Aduanera | Ley_Aduanera_vigente.pdf | ✅ |
| TIGIE/LIGIE | LIGIE_Unificada_TIGIE_20250728.pdf (34MB) | ✅ |
| Notas Explicativas TIGIE | 21 DOCX (Secciones I–XXI) | ✅ (ver nota) |
| **SAAI M3 OFICIAL** | **Lineamientos_Tecnicos_Registros_V8.3.pdf** (150pp, SAT/AGA) | ✅ CERRADO |
| Carta Porte 3.1 | Estándar+4 instructivos+CatalogosCartaPorte31.xls+Matriz Errores+XSD | ✅ |
| Anexo 20 CFDI 4.0 | SHCP_130122_anexo20.pdf + guía llenado | ✅ |
| **DODA + PITA** | **Boletin 30 Despacho Aduanero...DODA QR y PITA.pdf** | ✅ (ver nota) |
| MVE / VUCEM | serie VUCEM_Manual_*.pdf | ✅ |
| Impuestos | Ley_IVA, Ley_IEPS, Ley_Federal_de_Derechos | ✅ |
| Origen | T-MEC.pdf, Tratado_Montevideo_1980_ALADI, tabla correlación NALADISA | ✅ |
| IMMEX | Decreto_IMMEX_reforma_2020 + Anexo 31 + Anexo 24 | ✅ |
| Catálogos pedimento | c_ClavePedimento, c_INCOTERM, c_Pais, c_Moneda, etc. | ✅ |
| WS pedimento (bonus) | WSDL/XSD ConsultarPedimento/Partida/Remesas/ListarPedimentos | ✅ |

## NOTAS / PENDIENTES MENORES (no bloquean el arranque)
1. **Notas TIGIE Sección XXII (Operaciones Especiales, Cap. 98):** verificado en la LIGIE
   que la Sección XXII existe pero es "OPERACIONES ESPECIALES" — normalmente SIN notas
   nacionales de clasificación merciológica ordinaria. Las 21 secciones cubren la
   clasificación real de mercancías. NO es hueco crítico.
2. **DODA:** el Boletín 30 (2020) cubre el CONCEPTO y flujo DODA/PITA (reglas 2.4.11 y
   3.1.33 RGCE), pero no el layout campo-por-campo actual. Suficiente como referencia;
   conseguir instructivo técnico DODA vigente si se automatiza su generación (Fase 12).
3. **Manual_SAAI_M3_tesis_UNAM.pdf:** es una tesis, NO oficial. Ya tenemos el oficial
   (Lineamientos V8.3). La tesis se puede archivar o dejar como material didáctico.
4. **VUCEM_documento_SIN_IDENTIFICAR_revisar.pdf:** 1 sola página, solo pie institucional
   = descarga incompleta/separador. Se puede BORRAR (no aporta).
5. Deseable (no urgente): otros TLCs si el cliente los usa; ejemplos reales anonimizados
   (CFDI XML, BL, pedimento pagado, DODA con QR) para validar extracción.

## DECISIÓN DE ARQUITECTURA YA APROBADA (del diagnóstico, NO ejecutada)
3 naturalezas → 3 destinos:
- **Texto normativo** (Ley Aduanera, CFF, RGCE, RMF, LIGIE) → RAG FAISS+BM25 → índice `COMEX-NORMAS`.
- **Catálogos/claves** (c_*.xls, fracción/NICO, Apéndices Anexo 22) → JSON lookup
  DETERMINISTA, NUNCA FAISS (una clave mal = infracción Art.184-A, multa hasta $106,970).
- **Plantillas de salida** (pedimento, carta porte, DODA) → motor de plantillas (Fase 12).
Aislamiento total del dominio vial: índices `07-index/COMEX-*`, handoffs y harness aparte.
Versiones anticipadas RMF/RGCE = ASSET (Regla 1.3 RMF), se conservan con fecha+hash.

## SIGUIENTES PASOS CONCRETOS (en orden, con costo)
1. **[$0] P1 — Ingesta física + manifiesto.** Copiar corpus a `01-ocr/input/comex/`.
   Generar CSV: nombre, sha256, páginas, naturaleza (A normativo / B catálogo / C plantilla),
   versión-vigente sí/no. Separar anticipadas en subcarpeta con su fecha.
2. **[$0] P2 — Extracción de texto** (PyPDF2/pdfplumber, sin OCR: corpus es texto nativo).
   Consolidar normativo a .md/.json en `02-consolidate`.
3. **[$0] P3 — Catálogos → JSON determinista.** Convertir c_*.xls y Apéndices del Anexo 22
   a JSON en `data/comex/catalogos/`. ESTE es el activo más valioso (punto 2 pedimento).
4. **[$0] P4 — Limpieza/normalización** + dedup semántico + marcar versión vigente.
5. **[~$0 local] P5 — Chunking legal + embeddings** de COMEX-NORMAS (reusa
   chunking_legal_semantico_v2). Local, sin Sonnet. PEDIR OK antes por si acaso.
6. **[$0] P6 — Quality gate COMEX** + definir `tests/harness_comex.py` (casos GOLD del
   dominio) SIN tocar el harness vial.

## ARCHIVOS DE REFERENCIA (docs/)
- DIAGNOSTICO_COMEX_2026-07-17.md (arquitectura + 3 naturalezas + playbook)
- CHECKLIST_DOCS_FALTANTES_COMEX_2026-07-17.md (lista de compras, casi todo ✅)
- REVISION_CORPUS_COMEX_v2_2026-07-17.md (inventario 2ª pasada)
- REPORTE_SEGURIDAD_LIMPIEZA_COMEX_2026-07-17.md (escaneo + limpieza)
- ESTE: HANDOFF_COMEX_2026-07-17_1.md

## REGLAS QUE EL SIGUIENTE AGENTE NO DEBE OLVIDAR
- $0 primero; pedir OK antes de embeddings/evals/Sonnet.
- COMEX aislado del vial: NO tocar índices viales, search.py de prod, ni harness vial.
- Catálogos (fracción/NICO/claves) = JSON determinista, JAMÁS a FAISS.
- Versiones anticipadas = se conservan TODAS con fecha (trazabilidad Regla 1.3 RMF).
