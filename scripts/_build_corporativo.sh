#!/usr/bin/env bash
# _build_corporativo.sh — Build FAISS CORPORATIVO LIMPIO (FASE 6, handoff _19 PASO D).
# Corpus: 11 PDFs vigentes de Cámara de Diputados ya en 01-ocr/input
# (montados por scripts/_prep_input_corporativo.py; los COMEX previos están en
# 01-ocr/_parqueo_pre_corporativo_*). Patrón: scripts/_build_fiscal_sat.sh.
# GASTA: embeddings LOCALES (sin API) — $0 en dinero, tiempo de CPU.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PY="$ROOT/venv/bin/python"
CIUDAD="CORPORATIVO"

echo ">>> 0) Input CORPORATIVO ($(ls -1 "$ROOT/01-ocr/input"/*.pdf | wc -l) PDFs):"
ls -1 "$ROOT/01-ocr/input"/*.pdf | xargs -n1 basename

echo ">>> 1) Limpiar directorios intermedios (artefactos del build COMEX previo)"
rm -rf "$ROOT/01-ocr/output/extracted"/* 2>/dev/null || true
rm -rf "$ROOT/02-consolidate/input/extracted"/* 2>/dev/null || true
rm -rf "$ROOT/02-consolidate/output"/* 2>/dev/null || true
rm -rf "$ROOT/03-clean-normalize/input/clean"/* 2>/dev/null || true
rm -rf "$ROOT/03-clean-normalize/output"/* 2>/dev/null || true
rm -rf "$ROOT/04-chunk-enrich/output/chunks"/* 2>/dev/null || true
rm -rf "$ROOT/04-chunk-enrich/metadata"/* 2>/dev/null || true
rm -rf "$ROOT/05-quality-gates/output/validated"/* 2>/dev/null || true

echo ">>> 2) Fases 1->3->4 (extraer, consolidar, normalizar/limpiar)"
"$PY" pipeline.py --fase 1 --ciudad "$CIUDAD"
"$PY" pipeline.py --fase 3 --ciudad "$CIUDAD"
"$PY" pipeline.py --fase 4 --ciudad "$CIUDAD"

echo ">>> 3) Fase 5 (chunking structure_aware v2 para leyes/códigos)"
"$PY" pipeline.py --fase 5 --ciudad "$CIUDAD"

echo ">>> 4) Fase 7 (embeddings locales + FAISS)"
"$PY" pipeline.py --fase 7 --ciudad "$CIUDAD"

echo ">>> 5) Artefactos CORPORATIVO"
ls -la "$ROOT/07-index/CORPORATIVO/" 2>/dev/null || echo "!!! NO se creo CORPORATIVO"
cat "$ROOT/07-index/CORPORATIVO/index_info.json" 2>/dev/null || true
echo ""
echo ">>> BUILD CORPORATIVO OK"
