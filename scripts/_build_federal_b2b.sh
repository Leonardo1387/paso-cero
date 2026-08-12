#!/usr/bin/env bash
# _build_federal_b2b.sh — Construye 07-index/CARRETERAS-FEDERAL-B2B/ ($0, embeddings locales).
# Overlay INTERNO gateado (clon del patron aeropuerto) para clientes B2B transportistas:
# 5 NOMs + recorte del Reglamento Interior de la SICT. Cuelga de CARRETERAS-FEDERAL.
#
# Aisla los 6 PDFs federales-B2B (pipeline hace glob de TODOS los *.pdf del input),
# corre fases 1->3->4, RECORTA el SICT, corre Fase 5 NUMERAL-AWARE (_preprocess_noms.py
# reemplaza a `pipeline --fase 5`), persiste fuente_norm.txt, indexa (fase 7) y RESTAURA
# los PDFs pase lo que pase (trap).
#
# NOMs se estructuran por NUMERALES (5.2.4.1), no por "Articulo N" -> el chunker numeral
# evita el fallback pagina que dejaria articulo="" y dispararia el guardrail FALSO-VETO
# (mismo pitfall que aparto a ZAPOPAN). SICT va por su chunker v2 con prefijo SICT-<n>.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PY="$ROOT/venv/bin/python"
INPUT="$ROOT/01-ocr/input"
STASH="$ROOT/01-ocr/_stash_no_b2b"
CIUDAD="CARRETERAS-FEDERAL-B2B"
NORM_TXT_DIR="$ROOT/03-clean-normalize/output/normalized/txt"
OVERLAY_DIR="$ROOT/07-index/CARRETERAS-FEDERAL-B2B"

# Los 6 PDFs que forman el corpus federal-B2B (deben quedarse en el input).
B2B_PDFS=(
  "NOM-012-SCT-2-2017.pdf"
  "NOM-014-sct-2-2021.pdf"
  "NOM-015-SCT-2-2022.pdf"
  "NOM-068-SCT-2-2014.pdf"
  "NOM-87-SCT-2-2017.pdf"
  "reglamento_sict.pdf"
)

is_b2b() {
  local base="$1"
  for keep in "${B2B_PDFS[@]}"; do
    [ "$base" == "$keep" ] && return 0
  done
  return 1
}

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

echo ">>> 1) Aislar input: dejar SOLO los 6 PDFs federales-B2B"
mkdir -p "$STASH"
for f in "$INPUT"/*.pdf; do
  base="$(basename "$f")"
  if ! is_b2b "$base"; then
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
"$PY" pipeline.py --fase 1 --ciudad "$CIUDAD"
"$PY" pipeline.py --fase 3 --ciudad "$CIUDAD"
"$PY" pipeline.py --fase 4 --ciudad "$CIUDAD"

echo ">>> 3b) Guard de integridad Fase 4 (NOM-068 grande falla intermitente -> self-heal)"
intentos=0
until "$PY" scripts/_verificar_norm.py; do
  intentos=$((intentos+1))
  if [ "$intentos" -ge 4 ]; then
    echo "!!! Fase 4 no se estabilizo tras $intentos reintentos. Abortando."
    exit 1
  fi
  echo ">>> Re-corriendo Fase 4 (intento $intentos)..."
  "$PY" pipeline.py --fase 4 --ciudad "$CIUDAD"
done

echo ">>> 4) RECORTE SICT (deja solo Art. 3,15,18,19,20,22,23,24,40 del asesor)"
"$PY" scripts/_recorte_sict.py

echo ">>> 5) Fase 5 NUMERAL-AWARE (NOMs por numeral + SICT-<n> + tablas curadas)"
"$PY" scripts/_preprocess_noms.py --ciudad "$CIUDAD"

echo ">>> 6) Persistir fuente_norm.txt del overlay (lo usa el grep de reglas/gold)"
mkdir -p "$OVERLAY_DIR"
: > "$OVERLAY_DIR/fuente_norm.txt"
for nt in "$NORM_TXT_DIR"/*_norm.txt; do
  echo "===== $(basename "$nt") =====" >> "$OVERLAY_DIR/fuente_norm.txt"
  cat "$nt" >> "$OVERLAY_DIR/fuente_norm.txt"
  echo "" >> "$OVERLAY_DIR/fuente_norm.txt"
done
echo ">>> fuente_norm.txt guardado ($(wc -c < "$OVERLAY_DIR/fuente_norm.txt") bytes)"

echo ">>> 7) Fase 7 (quality-gates interno + embeddings + FAISS)"
"$PY" pipeline.py --fase 7 --ciudad "$CIUDAD"

echo ">>> 8) Verificar artefactos del overlay"
ls -la "$OVERLAY_DIR"/ 2>/dev/null || echo "!!! NO se creo la carpeta $CIUDAD"
echo ">>> BUILD OK (trap restaura input a continuacion)"
