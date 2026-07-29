#!/usr/bin/env bash
# _build_comex.sh — Build LIMPIO del brazo FAISS COMEX (#77, PASO 3).
# Corpus: 13 raiz (Ley Aduanera, RLA, LCE, LCPAF, IMMEX, Decreto, RGCE_2026,
# CFF, LFD, LIEPS, LIVA, RMF, Carta_Porte_31) + 61 T-MEC (sin TariffSchedule).
# Fase 5 usa el driver COMEX-aware (4 caminos: ley_mx/rgce/tmec_cap/prosa).
# GASTA: embeddings LOCALES paraphrase-multilingual-MiniLM-L12-v2 (sin API).
# COMEX es indice NUEVO y AISLADO -> NO se corre harness (autorizado, handoff #77 §1).
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PY="$ROOT/venv/bin/python"
CIUDAD="COMEX"

echo ">>> 0) Preparar input COMEX (aparta FISCAL, copia set INDEXA)"
"$PY" scripts/_setup_input_comex.py

echo ">>> 1) Limpiar directorios intermedios"
rm -rf "$ROOT/01-ocr/output/extracted"/* 2>/dev/null || true
rm -rf "$ROOT/02-consolidate/output"/* 2>/dev/null || true
rm -rf "$ROOT/03-clean-normalize/output"/* 2>/dev/null || true
rm -rf "$ROOT/04-chunk-enrich/output/chunks"/* 2>/dev/null || true
rm -rf "$ROOT/05-quality-gates/output/validated"/* 2>/dev/null || true

echo ">>> 2) Fases 1->3->4 (extraer, consolidar, normalizar/limpiar)"
"$PY" pipeline.py --fase 1 --ciudad "$CIUDAD"
"$PY" pipeline.py --fase 3 --ciudad "$CIUDAD"
"$PY" pipeline.py --fase 4 --ciudad "$CIUDAD"

echo ">>> 3) Diagnostico de troceo (\$0) — debe salir VERDE antes de embeddear"
"$PY" scripts/_diag_chunker_comex.py | tail -6

echo ">>> 4) Fase 5 COMEX-aware (chunking 4-caminos con monkeypatch)"
"$PY" scripts/_build_comex_fase5.py --ciudad "$CIUDAD"

echo ">>> 5) Fase 7 (embeddings LOCALES + FAISS) -> 07-index/COMEX/"
"$PY" pipeline.py --fase 7 --ciudad "$CIUDAD"

echo ">>> 6) Artefactos COMEX"
ls -la "$ROOT/07-index/COMEX/" 2>/dev/null || echo "!!! NO se creo COMEX"
cat "$ROOT/07-index/COMEX/index_info.json" 2>/dev/null || true
echo ""
echo ">>> BUILD COMEX OK"
