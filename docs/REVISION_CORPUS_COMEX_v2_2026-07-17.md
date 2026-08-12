# REVISIÓN EXHAUSTIVA DEL CORPUS COMEX — 2ª pasada (2026-07-17)
> Estado tras la 2ª integración del usuario. 206 entradas: 145 PDF, 21 DOCX, 16 XLS,
> 4 XLSX, 6 ZIP, 11 carpetas (WSDL/XSD), 3 TXT.
> Veredicto general: **el corpus pasó de ~40% a ~90% de cobertura.** Casi todos los
> huecos críticos quedaron cerrados. Falta poco (§C). NO es demasiado ruido: casi todo
> es señal útil. Sí hay que ordenar/desduplicar (§D).

---

## A) HUECOS CRÍTICOS — AHORA RESUELTOS ✅

| Antes faltaba | Ahora está | Archivo |
|---|---|---|
| Ley Aduanera (la LEY) | ✅ | `LAdua.pdf` (2.4 MB) |
| TIGIE / LIGIE | ✅✅ | `LIGIE-UNIFICADA-...20250728.pdf` (34.5 MB) + `DOF...LIGIE.pdf` |
| Fracciones arancelarias (catálogo) | ✅ | `FRACCIONESARANCELARIAS-LIGIE_20260420.xlsx` + `c_FraccionArancelaria_20240513.xls` |
| Reglas Generales/Complementarias clasificación | ✅ | `REGLASGENERALES-FEB24-LIGIE`, `REGLASCOMPLEMENTARIAS-LIGIE` |
| Notas Explicativas TIGIE | ✅ (parcial) | 21 DOCX `NNSECCION...` (Secciones I-XXI de las Notas) |
| Catálogos Carta Porte 3.1 | ✅✅ | `CatalogosCartaPorte31.xls` (21 MB) + `Matriz_Errores_CCP_V31.xls` |
| Estándar Carta Porte 3.1 | ✅ | `Carta_Porte_31.pdf` + `esquema carta porte.txt` (XSD) + `secuencia cadena de origen...txt` (XSLT) |
| Instructivos Carta Porte (4 modos) | ✅✅ | Aéreo, Autotransporte, Ferroviario, Marítimo `_31.pdf` |
| Anexo 20 CFDI 4.0 | ✅ | `SHCP_130122_anexo20.pdf` (9.2 MB) + `Anexo_20_Guia_de_llenado_CFDI.pdf` |
| Manual SAAI M3 | ✅ | `manual saai m3.pdf` (1.3 MB) |
| Manuales MVE / VUCEM | ✅ | `MU_VUCEM_App_Manual_Usuario.pdf` + serie `vucem0*.pdf` |
| Ley IVA / IEPS / LFD | ✅ | `LIVA.pdf`, `LIEPS.pdf`, `LFD.pdf` |
| Ley de Comercio Exterior | ✅ | `LCE.pdf` |
| Tratado T-MEC | ✅ | `T-MEC.pdf` (17 MB) |
| ALADI / correlación NALADISA | ✅ | `Caja_062_001_aladi.pdf`, `Mexico_en_ALADI.pdf`, `tabla-correlacion-...2025_TIGIE.xlsx` |
| Decreto IMMEX + Anexo 31 | ✅ | `DIMMEXPDF-D-IMMEX...pdf` + `Anexo_31_RMF2024-22012024.pdf` |
| NOMs etiquetado | ✅ | NOM-004, 015, 024, 050, 051, 141 |
| Catálogos pedimento (claves) | ✅✅ | `c_ClavePedimento20`, `c_INCOTERM20`, `c_Moneda20`, `c_Pais20`, `c_MotivoTraslado20`, `c_RegimenFiscal20`, `c_TipoOperacion20`, `c_UnidadAduana20`, `c_Municipio/Localidad/Colonia/CodigoPostal` |
| Web services pedimento (VUCEM) | ✅ BONUS | WSDL/XSD: ConsultarPedimentoCompleto, ConsultarPartida, ConsultarRemesas, ListarPedimentos, ConsultarEstadoPedimentos |

**Nota fuerte:** los WSDL/XSD de VUCEM (carpetas `consultar*`, `xsds`, `comunes`) son un
activo TÉCNICO de primera: definen el contrato exacto de los web services para consultar
pedimentos/partidas/remesas. Eso alimenta directo el punto 3 (integración SEA) y el punto
de trazabilidad. NO es ruido.

---

## B) VERSIONES ANTICIPADAS — CONSERVADAS Y AMPLIADAS ✅
Ahora hay más versiones (Cuarta 14abr, Décima Sexta 02jul) + los ZIP originales con su
Anexo 1/2/15 correspondiente. Correcto según la corrección de diseño (Regla 1.3 RMF:
trazabilidad temporal = activo). Se conservan TODAS con fecha; en ingesta se marca la VIGENTE.

---

## C) LO QUE TODAVÍA FALTA / CONVIENE CONSEGUIR

### 🔴 Verificar (puede que sí esté, hay que abrir para confirmar):
1. **Notas Explicativas TIGIE — ¿completas?** Hay 21 DOCX `NNSECCION I…XXI`, pero el
   Sistema Armonizado tiene **22 secciones**. Falta confirmar si está la **Sección XXII**
   (objetos de arte/antigüedades) o si el conteo real cubre todo. Verificable en $0.
2. **Instructivo de llenado del PEDIMENTO** (el instructivo del Anexo 22 propiamente).
   Tienes el Anexo 22 (formato) y el manual M3 (transmisión), pero el *instructivo de
   llenado campo por campo* del pedimento conviene tenerlo explícito. Confirmar si viene
   dentro del `Anexo22delasRGCEpara2026.pdf`.

### 🟠 Falta (recomendado conseguir):
3. **Manifestación de Valor (MVE) — instructivo/estándar específico.** Hay manuales VUCEM
   genéricos (`vucem0*.pdf`) pero conviene identificar CUÁL es el de MVE. Ahora mismo los
   nombres `vucem009046`, `vucem022139`, etc. son crípticos — hay que abrirlos para saber
   cuál corresponde a MVE. (Verificable en $0; ver §D.)
4. **DODA (Documento de Operación para Despacho Aduanero) — layout/instructivo.** No veo un
   archivo claramente DODA. Es clave para el punto 4 (QR del transportista, semáforo fiscal).
   Buscar: "Instructivo DODA" / "Documento de Operación para el Despacho Aduanero" (SAT/AGA).
5. **Apéndice 4 (claves de país del pedimento) y demás apéndices del Anexo 22** — confirmar
   completos dentro del Anexo 22 (P4 lo hará).

### 🟡 Deseable (según cliente piloto):
6. **Otros TLCs** además de T-MEC si tu cliente exporta a otros mercados (UE-TLCUEM,
   Alianza del Pacífico, CPTPP). Solo los que use.
7. **Ejemplos reales anonimizados**: `Datos_Prueba.xlsx` existe (bien), pero conviene sumar
   1 CFDI XML real, 1 BL, 1 pedimento pagado, 1 DODA con QR, 1 certificado de origen.

---

## D) RUIDO / ORDEN (no falta, pero hay que limpiar en ingesta — $0)
No es "demasiado ruido", pero sí hay que gestionar:
- **ZIP ya extraídos duplicados**: `vucem011188.zip`, `vucem011188 (1).zip`,
  `1aRM_...cuarta...zip` y `...DecimaSexta...zip` contienen lo mismo que ya está suelto o en
  su carpeta. En ingesta: extraer una vez, dedup por hash, archivar el zip.
- **Duplicados `(1)`**: `1raRMRGCEpara2026 (1).pdf`, `1ra_modificacionAnexo29...(1).pdf`,
  `Anexo28...(1).pdf` → dedup por hash.
- **Archivos VUCEM crípticos** (`vucem009046.pdf`, `ucm040422.pdf`, etc.): hay que abrirlos
  y renombrarlos con su título real para saber qué es cada uno (MVE, cuenta aduanera, etc.).
- **Histórico vs vigente**: `Anexo22delasRGCEpara2025.pdf` (histórico) vs `...2026.pdf`
  (vigente), `NIVELESARANCELARIOS-ABRIL24` vs `FRACCIONES...20260420`. Se conservan ambos
  pero se marca cuál es vigente.
- **`.XLS`/`.xlsx` pesados** (`CatalogosCartaPorte31.xls` 21MB, `c_CodigoPostal` 18.7MB,
  `c_Colonia` 11.4MB): NO van a FAISS. Van a JSON lookup determinista (catálogos). Confirmado.

---

## E) VEREDICTO
- Cobertura de los 7 puntos: **~90%.** Todos los huecos 🔴 críticos de la 1ª revisión están
  cerrados. Lo que falta es puntual: DODA, identificar el manual MVE exacto, confirmar Notas
  Sección XXII, e instructivo de llenado del pedimento.
- ¿Demasiado ruido? **No.** ~85% es señal directa. El 15% restante son duplicados/zips/nombres
  crípticos que se resuelven en la fase de limpieza (Fase 4), sin perder nada.
- **Siguiente decisión tuya:** ¿quiero que (1) abra los `vucem*.pdf` crípticos y los DOCX de
  Notas para inventariar exactamente qué son y renombrar (todo $0), y (2) confirme las 2
  verificaciones 🔴? Con eso cierro el inventario al 100% antes de que consigas DODA + MVE.
