#!/usr/bin/env bash
# _build_fiscal_sat_b.sh — FASE B rebuild FISCAL-SAT con linaje jerarquico.
# Input YA preparado por _setup_input_fiscal_b.sh (12 PDFs descriptivos).
# Limpia intermedios, fases 1->3->4->5(chunker v2 con pila)->7(embeddings $0).
# Luego re-apende Anexo2_RMF_2026 con su script dedicado (NO lo produce el rebuild).
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PY="$ROOT/venv/bin/python"
CIUDAD="FISCAL-SAT"

echo ">>> 0) Input FISCAL ($(ls -1 "$ROOT/01-ocr/input"/*.pdf | wc -l) PDFs):"
ls -1 "$ROOT/01-ocr/input"/*.pdf | xargs -n1 basename

echo ">>> 1) Limpiar directorios intermedios"
rm -rf "$ROOT/01-ocr/output/extracted"/* 2>/dev/null || true
rm -rf "$ROOT/02-consolidate/input/extracted"/* 2>/dev/null || true
rm -rf "$ROOT/02-consolidate/output"/* 2>/dev/null || true
rm -rf "$ROOT/03-clean-normalize/input/clean"/* 2>/dev/null || true
rm -rf "$ROOT/03-clean-normalize/output"/* 2>/dev/null || true
rm -rf "$ROOT/04-chunk-enrich/output/chunks"/* 2>/dev/null || true
rm -rf "$ROOT/04-chunk-enrich/metadata"/* 2>/dev/null || true
rm -rf "$ROOT/05-quality-gates/output/validated"/* 2>/dev/null || true

echo ">>> 2) Fases 1->3->4"
"$PY" pipeline.py --fase 1 --ciudad "$CIUDAD"
"$PY" pipeline.py --fase 3 --ciudad "$CIUDAD"
"$PY" pipeline.py --fase 4 --ciudad "$CIUDAD"

echo ">>> 3) Fase 5 (chunker v2 + linaje jerarquico)"
"$PY" pipeline.py --fase 5 --ciudad "$CIUDAD"

echo ">>> 4) Fase 7 (embeddings + FAISS)"
"$PY" pipeline.py --fase 7 --ciudad "$CIUDAD"

echo ">>> 5) Re-append Anexo2_RMF_2026 (no lo produce el rebuild)"
"$PY" scripts/_append_fiscal_anexo2.py --commit

echo ">>> 6) Artefactos FISCAL-SAT"
cat "$ROOT/07-index/FISCAL-SAT/index_info.json" 2>/dev/null || true
echo ""
echo ">>> BUILD FISCAL-SAT OK"
