#!/usr/bin/env bash
# _build_zapopan_municipal.sh — Construye 07-index/ZAPOPAN-MUNICIPAL/ ($0, embeddings locales).
# Aisla el PDF de Zapopan (pitfall PLAN_GDL §5: pipeline hace glob de TODOS los *.pdf del input),
# limpia intermedios, corre pipeline por FASES con el pre-proceso ROMANO entre fase 4 y 5,
# persiste fuente_norm.txt, y RESTAURA los PDFs pase lo que pase (trap).
#
# FIX HANDOFF #41/#42: el PDF de Zapopan es un "Manual-Tabla/Romano" (secciones I..XII +
# tablas de funciones). El chunker v2 anclaba en 3 falsos headers "Articulo N" (citas a
# otros reglamentos) y perdia el 65% del doc. _preprocess_romano.py de-ancla esos headers
# ANTES de fase 5 -> v2 cae al fallback por pagina -> 100% de cobertura (21 -> ~162 chunks).
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PY="$ROOT/venv/bin/python"
INPUT="$ROOT/01-ocr/input"
STASH="$ROOT/01-ocr/_stash_otros_pdfs"
ZAP_PDF="Gaceta_Vol_XXXII_No_168_Dir_de_Movilidad_Transporte.pdf"
NORM_TXT_DIR="$ROOT/03-clean-normalize/output/normalized/txt"
OVERLAY_DIR="$ROOT/07-index/ZAPOPAN-MUNICIPAL"

restore() {
  echo ">>> [trap] restaurando PDFs al input..."
  if [ -d "$STASH" ]; then
    mv "$STASH"/* "$INPUT"/ 2>/dev/null || true
    rmdir "$STASH" 2>/dev/null || true
  fi
  echo ">>> input restaurado:"
  ls -1 "$INPUT"/*.pdf 2>/dev/null || true
}
trap restore EXIT

echo ">>> 1) Aislar input: dejar SOLO $ZAP_PDF"
mkdir -p "$STASH"
for f in "$INPUT"/*.pdf; do
  base="$(basename "$f")"
  if [ "$base" != "$ZAP_PDF" ]; then
    mv "$f" "$STASH"/
  fi
done
echo ">>> input aislado:"
ls -1 "$INPUT"/*.pdf

echo ">>> 2) Limpiar directorios intermedios (entre colecciones)"
rm -rf "$ROOT/01-ocr/output/extracted"/* 2>/dev/null || true
rm -rf "$ROOT/02-consolidate/input/extracted"/* 2>/dev/null || true
rm -rf "$ROOT/02-consolidate/output"/* 2>/dev/null || true
rm -rf "$ROOT/03-clean-normalize/input/clean"/* 2>/dev/null || true
rm -rf "$ROOT/03-clean-normalize/output"/* 2>/dev/null || true
rm -rf "$ROOT/04-chunk-enrich/output/chunks"/* 2>/dev/null || true
rm -rf "$ROOT/04-chunk-enrich/metadata"/* 2>/dev/null || true
rm -rf "$ROOT/05-quality-gates/output/validated"/* 2>/dev/null || true

echo ">>> 3) Pipeline fases 1->4 (extraer, consolidar, normalizar)"
"$PY" pipeline.py --fase 1 --ciudad ZAPOPAN-MUNICIPAL
"$PY" pipeline.py --fase 3 --ciudad ZAPOPAN-MUNICIPAL
"$PY" pipeline.py --fase 4 --ciudad ZAPOPAN-MUNICIPAL

echo ">>> 4) PRE-PROCESO ROMANO/MANUAL-TABLA (auto-detect; de-ancla falsos headers Articulo)"
"$PY" scripts/_preprocess_romano.py

echo ">>> 5) Persistir fuente_norm.txt del overlay (lo usa el grep de las reglas del Paso E)"
mkdir -p "$OVERLAY_DIR"
NORM_SRC="$(ls -1 "$NORM_TXT_DIR"/*_norm.txt | head -1)"
cp "$NORM_SRC" "$OVERLAY_DIR/fuente_norm.txt"
echo ">>> fuente_norm.txt guardado: $OVERLAY_DIR/fuente_norm.txt ($(wc -c < "$OVERLAY_DIR/fuente_norm.txt") bytes)"

echo ">>> 6) Pipeline fases 5 y 7 (chunk-enrich, luego indexar FAISS; fase 7 corre quality-gates internamente)"
"$PY" pipeline.py --fase 5 --ciudad ZAPOPAN-MUNICIPAL
"$PY" pipeline.py --fase 7 --ciudad ZAPOPAN-MUNICIPAL

echo ">>> 7) Verificar artefactos del overlay"
ls -la "$OVERLAY_DIR"/ 2>/dev/null || echo "!!! NO se creo la carpeta ZAPOPAN-MUNICIPAL"
echo ">>> BUILD OK (trap restaura input a continuacion)"
