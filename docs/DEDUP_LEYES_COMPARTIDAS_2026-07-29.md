# DEDUP de leyes compartidas — 2026-07-29 (PASO 1, HANDOFF #73)

> Generado por auditoría automática (md5 + fecha DOF leída del PDF). $0, sin LLM.
> Objetivo: garantizar que las leyes duplicadas intencionalmente entre ramas sean el
> MISMO archivo/versión, y marcar riesgos de doble conteo antes del reindex (Paso 2b).

## 1. Leyes compartidas FISCAL ↔ COMEX (duplicación por diseño autosuficiente)

Todas verificadas byte-a-byte (md5 idéntico). Misma versión en ambas ramas. ✓

| Ley        | Ramas          | ¿Misma versión? | Tamaño (bytes) | Fecha DOF (header) |
|------------|----------------|-----------------|----------------|--------------------|
| CFF.pdf    | FISCAL, COMEX  | IDÉNTICO ✓      | 3,134,465      | 09-04-2026         |
| LFD.pdf    | FISCAL, COMEX  | IDÉNTICO ✓      | 5,171,154      | 07-11-2025         |
| LIEPS.pdf  | FISCAL, COMEX  | IDÉNTICO ✓      | 1,775,862      | 07-11-2025         |
| LIVA.pdf   | FISCAL, COMEX  | IDÉNTICO ✓      | 1,249,332      | 12-11-2021         |
| RMF_2026.pdf | FISCAL, COMEX | IDÉNTICO ✓     | 4,688,799      | (RMF anual 2026)   |

**Acción para el reindex (Paso 2b):** en la metadata de cada chunk marcar `rama_origen`
para NO contar doble ni mezclar versiones. Como el archivo es idéntico, basta indexar una
vez y etiquetar `ramas=[FISCAL,COMEX]`, o indexar en cada rama con su propio `rama` pero
tratando la ley como recurso compartido (no como dos documentos distintos).

## 2. RIESGO DE DOBLE CONTEO — T-MEC monolítico vs troceado ⚠

- `corpus/COMEX/raw_pdfs/T-MEC.pdf` = monolítico, 17,010,328 bytes (todo el tratado).
- `corpus/COMEX/raw_pdfs/T-MEC/` = 66 PDFs troceados (34 caps + 8 cartas + anexos I-IV +
  6 tariff schedules + protocolos/ambiental).
- **Ambos contienen el MISMO contenido.** Si se indexan los dos → cada artículo T-MEC
  aparece 2 veces en el índice COMEX (ruido + doble conteo + posible dominancia en RRF).

**DECISIÓN PENDIENTE (para Paso 2b COMEX):** indexar SOLO los troceados (mejor chunking,
metadata por capítulo) y EXCLUIR `T-MEC.pdf` monolítico del pipeline, o moverlo a
`corpus/COMEX/raw_pdfs/_originales/`. Recomendado: excluir el monolítico.

## 3. Sin duplicados problemáticos en LABORAL
Ninguna ley laboral se comparte con FISCAL/COMEX. NOM-035 es única de LABORAL.
