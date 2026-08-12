#!/usr/bin/env bash
# _build_fiscal_sat.sh — Reindex FISCAL-SAT LIMPIO con chunker arreglado (PASO 2b #74).
# Corpus FISCAL completo (12 PDFs): CFF, LFD, LIEPS, LIVA, RMF, LISR, LSAT, LFPIORPI,
# RCFF, RLIVA, RLIEPS, RLISR. Article-based -> chunker v2 estandar (fase 5), NO numeral.
# El input ya es FISCAL-only; se completa con los 7 PDFs faltantes desde corpus.
# GASTA: embeddings locales (sin API). Harness ya salio VERDE (12/12) antes de esto.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PY="$ROOT/venv/bin/python"
INPUT="$ROOT/01-ocr/input"
CORPUS="$ROOT/corpus/FISCAL/raw_pdfs"
CIUDAD="FISCAL-SAT"

echo ">>> 0) Completar input con los 7 PDFs FISCAL faltantes (nombres descriptivos)"
declare -A MAP=(
  ["LISR.pdf"]="Ley_ISR.pdf"
  ["LSAT.pdf"]="Ley_del_SAT.pdf"
  ["LFPIORPI.pdf"]="Ley_Antilavado.pdf"
  ["RCFF.pdf"]="Reglamento_CFF.pdf"
  ["RLIVA.pdf"]="Reglamento_LIVA.pdf"
  ["RLIEPS.pdf"]="Reglamento_LIEPS.pdf"
  ["RLISR.pdf"]="Reglamento_LISR.pdf"
)
for src in "${!MAP[@]}"; do
  dst="${MAP[$src]}"
  if [ ! -f "$INPUT/$dst" ]; then
    cp "$CORPUS/$src" "$INPUT/$dst"
    echo "    + $dst"
  fi
done
echo ">>> input FISCAL ($(ls -1 "$INPUT"/*.pdf | wc -l) PDFs):"
ls -1 "$INPUT"/*.pdf | xargs -n1 basename

echo ">>> 1) Limpiar directorios intermedios"
rm -rf "$ROOT/01-ocr/output/extracted"/* 2>/dev/null || true
rm -rf "$ROOT/02-consolidate/input/extracted"/* 2>/dev/null || true
rm -rf "$ROOT/02-consolidate/output"/* 2>/dev/null || true
rm -rf "$ROOT/03-clean-normalize/input/clean"/* 2>/dev/null || true
rm -rf "$ROOT/03-clean-normalize/output"/* 2>/dev/null || true
rm -rf "$ROOT/04-chunk-enrich/output/chunks"/* 2>/dev/null || true
rm -rf "$ROOT/04-chunk-enrich/metadata"/* 2>/dev/null || true
rm -rf "$ROOT/05-quality-gates/output/validated"/* 2>/dev/null || true

echo ">>> 2) Fases 1->3->4 (extraer, consolidar, normalizar/limpiar con fixes 2a)"
"$PY" pipeline.py --fase 1 --ciudad "$CIUDAD"
"$PY" pipeline.py --fase 3 --ciudad "$CIUDAD"
"$PY" pipeline.py --fase 4 --ciudad "$CIUDAD"

echo ">>> 3) Fase 5 (chunking structure_aware con chunker arreglado)"
"$PY" pipeline.py --fase 5 --ciudad "$CIUDAD"

echo ">>> 4) Fase 6 (quality gates) + Fase 7 (embeddings + FAISS)"
"$PY" pipeline.py --fase 7 --ciudad "$CIUDAD"

echo ">>> 5) Artefactos FISCAL-SAT"
ls -la "$ROOT/07-index/FISCAL-SAT/" 2>/dev/null || echo "!!! NO se creo FISCAL-SAT"
cat "$ROOT/07-index/FISCAL-SAT/index_info.json" 2>/dev/null || true
echo ""
echo ">>> BUILD FISCAL-SAT OK"
