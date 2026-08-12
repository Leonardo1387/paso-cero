# REPORTE DE SEGURIDAD + LIMPIEZA DEL CORPUS COMEX — 2026-07-17
> Ejecutado tras la 2ª integración. Todo verificado antes de tocar nada.

## 1) ESCANEO DE SEGURIDAD (¿virus / prompt malicioso?)

### Amenaza A: código ejecutable en PDF (el "virus" clásico)
- Escaneo byte-level de 146 PDFs: 23 dieron "hit" en marcadores /JS, /AA, /OpenAction.
- **Verificación con parser estructural real (PyPDF2 a nivel de catálogo/páginas):**
  **0 (CERO) PDFs con acciones activas reales.** Los 23 hits eran FALSOS POSITIVOS:
  bytes que coinciden por azar DENTRO de streams comprimidos (FlateDecode), no sintaxis
  PDF de una acción. No hay JavaScript ejecutable, ni OpenAction, ni /Launch, ni
  EmbeddedFile reales en ningún documento.
- 1 PDF cifrado (`Manual_SAAI_M3_tesis_UNAM.pdf`) abre con contraseña VACÍA → es solo
  restricción de permisos de edición (típico de gobierno), NO protección/malware.

### Amenaza B: inyección de prompt (texto oculto que me dé instrucciones)
- Escaneo de patrones ("ignore previous", "you are an AI", "act as", comandos shell,
  base64, <script>, etc.) sobre el TEXTO EXTRAÍDO de los 146 PDFs.
- **Resultado: 0 inyecciones.** Solo 2 coincidencias, ambas texto legal legítimo:
  - "ignora las características de las mercancías" (Art. 42 Ley Aduanera)
  - "las act·as que al efecto se levanten" (partición casual de "actas")

### VEREDICTO DE SEGURIDAD: ✅ CORPUS LIMPIO
No hay virus, código ejecutable ni inyección de prompts. El bloqueo de Brave era el
comportamiento normal del navegador ante descargas masivas de sitios .gob (heurística de
"descargas sospechosas por volumen"), NO porque los archivos sean maliciosos.

## 2) LIMPIEZA EJECUTADA
### Duplicados exactos eliminados (mismo sha256):
- `1ra_modificacionAnexo29delasRGCEpara2026 (1).pdf`
- `Anexo28delasRGCEpara2026 (1).pdf`
- `vucem011188 (1).zip` + carpeta `vucem011188 (1)/` (vacía, idéntica)

### Renombrados crípticos → descriptivos (29 archivos):
vucem*/ucm* → `VUCEM_<función>.pdf`; leyes → nombre legible
(`Ley_Aduanera_vigente.pdf`, `Codigo_Fiscal_Federacion.pdf`, `LIGIE_Unificada_TIGIE...`,
`Decreto_IMMEX_reforma_2020.pdf`, `Tratado_de_Montevideo_1980_ALADI.pdf`, etc.).
Lista completa en el log de la sesión.

## 3) HALLAZGOS QUE REQUIEREN TU ATENCIÓN
1. ⚠️ **`Manual_SAAI_M3_tesis_UNAM.pdf` NO es el manual oficial del SAT.** Es una TESIS
   de la FES Acatlán (UNAM) que habla del SAAI M3. Sirve como referencia académica, pero
   para la sintaxis oficial de transmisión (CR/LF por campo, layout de registros) conviene
   conseguir el **Manual SAAI M3 oficial del SAT/AGA** (a veces solo vía prevalidador).
2. ⚠️ **`VUCEM_documento_SIN_IDENTIFICAR_revisar.pdf`** (antes `ucm040422.pdf`): solo tiene
   pie de página institucional en las primeras hojas; no pude identificar su contenido.
   Ábrelo tú un momento y dime qué es, o lo abro con más páginas.

## 4) LO QUE SIGUE FALTANDO (de la revisión v2, sin cambios)
- **DODA** (instructivo/layout del QR del transportista) — no aparece.
- **Manual SAAI M3 OFICIAL** (lo que hay es la tesis, ver arriba).
- Confirmar Sección XXII de Notas Explicativas TIGIE (hay 21 DOCX de 22 secciones).
- Instructivo de llenado del pedimento (confirmar si viene en el Anexo 22).

## 5) ESTADO FINAL DEL CORPUS
193 archivos + 10 carpetas: 144 PDF, 21 DOCX (Notas TIGIE), 16 XLS + 4 XLSX (catálogos),
5 ZIP, 3 TXT (XSD/XSLT Carta Porte). Cobertura de los 7 puntos: ~90%.
