#!/usr/bin/env bash
# _build_juris.sh — Ingesta completa de un indice JURISPRUDENCIA (HANDOFF_CORPUS_2026-08-06_1 TAREA B).
# Uso: bash scripts/_build_juris.sh COMEX
#      bash scripts/_build_juris.sh FISCAL-SAT
#
# NOTA vs handoff: una tesis es unidad atomica corta -> 1 tesis = 1 chunk. El convertidor
# jsonl_to_pipeline_input.py escribe los chunks DIRECTO en 04-chunk-enrich/output/chunks/
# (Fase 1..5 del pipeline solo procesan PDFs y trocearian criterios). Luego Fase 7
# (que corre Fase 6 quality gates internamente) genera embeddings LOCALES + FAISS.
# El indice sale en 07-index/<RAMA>-JURISPRUDENCIA/ (paths_ciudad ya lo resuelve, sin tocar router).
# GASTA: embeddings LOCALES paraphrase-multilingual-MiniLM-L12-v2 (sin API). Indice NUEVO y AISLADO.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PY="$ROOT/venv/bin/python"
RAMA="${1:?Uso: _build_juris.sh <COMEX|FISCAL-SAT>}"
CIUDAD="${RAMA}-JURISPRUDENCIA"

echo ">>> 1) Limpiar chunks intermedios (dir compartido del pipeline)"
rm -f "$ROOT/04-chunk-enrich/output/chunks/"*.json 2>/dev/null || true
rm -rf "$ROOT/05-quality-gates/output/validated/"* 2>/dev/null || true

echo ">>> 2) Convertir JSONL de tesis -> chunks ($CIUDAD)"
"$PY" scripts/jsonl_to_pipeline_input.py --rama "$RAMA"

echo ">>> 3) Fase 7 (Fase 6 quality gates + embeddings LOCALES + FAISS) -> 07-index/$CIUDAD/"
"$PY" pipeline.py --fase 7 --ciudad "$CIUDAD"

echo ">>> 4) Artefactos $CIUDAD"
ls -la "$ROOT/07-index/$CIUDAD/" 2>/dev/null || echo "!!! NO se creo $CIUDAD"
cat "$ROOT/07-index/$CIUDAD/index_info.json" 2>/dev/null || true
echo ""
echo ">>> BUILD $CIUDAD OK"
