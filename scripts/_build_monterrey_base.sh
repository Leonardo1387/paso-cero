#!/usr/bin/env bash
# _build_monterrey_base.sh — Construye 07-index/MONTERREY/ como coleccion BASE
# autocontenida ($0, embeddings locales). Reglamento de Transito y Vialidad del
# Municipio de Monterrey, N.L.
#
# MONTERREY es un reglamento MUNICIPAL AUTOCONTENIDO por articulos (no comparte
# una ley estatal comun como GDL/Zapopan compartian la Ley de Jalisco). Por eso se
# integra como BASE SELECCIONABLE (07-index/MONTERREY/), sin overlay municipal.
# DERECHOS-CIUDADANOS se auto-aplica (MONTERREY no esta en router/derechos._EXCLUIDAS).
#
# Diagnostico offline (HANDOFF #44): 58 pag, texto DIGITAL, 128 headers "ARTICULO N"
# a inicio de linea. NO patologico -> chunking structure_aware normal, NO se usa
# _preprocess_romano.py. El campo `articulo` se poblara -> guardrail podra verificar
# citas -> sin el falso-veto de Zapopan.
#
# Aisla el PDF (pipeline hace glob de TODOS los *.pdf del input), limpia intermedios,
# corre fases 1->3->4->5->6->7, persiste fuente_norm.txt, corre los 3 builders
# deterministas, y RESTAURA los PDFs pase lo que pase (trap).
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PY="$ROOT/venv/bin/python"
INPUT="$ROOT/01-ocr/input"
STASH="$ROOT/01-ocr/_stash_otros_pdfs"
CIUDAD="MONTERREY"
MTY_PDF="Transito_y_Vialidad_Monterrey.pdf"
NORM_TXT_DIR="$ROOT/03-clean-normalize/output/normalized/txt"
DEST_DIR="$ROOT/07-index/$CIUDAD"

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

echo ">>> 1) Aislar input: dejar SOLO $MTY_PDF"
mkdir -p "$STASH"
for f in "$INPUT"/*.pdf; do
  base="$(basename "$f")"
  if [ "$base" != "$MTY_PDF" ]; then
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

echo ">>> 3) Pipeline fases 1->3->4 (validar, extraer/triage, normalizar)"
"$PY" pipeline.py --fase 1 --ciudad "$CIUDAD"
"$PY" pipeline.py --fase 3 --ciudad "$CIUDAD"
"$PY" pipeline.py --fase 4 --ciudad "$CIUDAD"

echo ">>> 4) Persistir fuente_norm.txt de la ciudad (lo usan construir_mapa y el grep de cobertura)"
mkdir -p "$DEST_DIR"
NORM_SRC="$(ls -1 "$NORM_TXT_DIR"/*_norm.txt | head -1)"
cp "$NORM_SRC" "$DEST_DIR/fuente_norm.txt"
echo ">>> fuente_norm.txt guardado: $DEST_DIR/fuente_norm.txt ($(wc -c < "$DEST_DIR/fuente_norm.txt") bytes)"

echo ">>> 5) Pipeline fases 5->6->7 (chunk-enrich, quality-gates, indexar FAISS)"
"$PY" pipeline.py --fase 5 --ciudad "$CIUDAD"
"$PY" pipeline.py --fase 6 --ciudad "$CIUDAD"
"$PY" pipeline.py --fase 7 --ciudad "$CIUDAD"

echo ">>> 6) Builders deterministas (\$0): catalogo, mapa, keywords"
"$PY" router/construir_catalogo.py --ciudad "$CIUDAD"
"$PY" router/construir_mapa_reglamento.py --ciudad "$CIUDAD"
"$PY" derivar_keywords.py --ciudad "$CIUDAD"

echo ">>> 7) Verificar artefactos de la ciudad"
ls -la "$DEST_DIR"/ 2>/dev/null || echo "!!! NO se creo la carpeta $CIUDAD"
echo ">>> BUILD OK (trap restaura input a continuacion)"
