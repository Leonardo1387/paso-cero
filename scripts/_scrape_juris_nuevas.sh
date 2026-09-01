#!/usr/bin/env bash
# _scrape_juris_nuevas.sh — Scraper SCJN+TFJA para las ramas nuevas de jurisprudencia
# (2026-09-01). Secuencial para no martillar Incapsula/TFJA. Todo $0.
# Uso: bash scripts/_scrape_juris_nuevas.sh
set -uo pipefail
cd "$(dirname "$0")/.."
PY="$(pwd)/venv/bin/python"

echo "=== [1/6] SCJN CORPORATIVO ==="
"$PY" scripts/scrape_scjn_tesis.py --rama CORPORATIVO || echo "WARN: SCJN CORPORATIVO fallo"

echo "=== [2/6] SCJN LABORAL ==="
"$PY" scripts/scrape_scjn_tesis.py --rama LABORAL || echo "WARN: SCJN LABORAL fallo"

echo "=== [3/6] SCJN CONSUMIDOR ==="
"$PY" scripts/scrape_scjn_tesis.py --rama CONSUMIDOR || echo "WARN: SCJN CONSUMIDOR fallo"

echo "=== [4/6] TFJA CORPORATIVO ==="
"$PY" scripts/scrape_tfja_tesis.py --rama CORPORATIVO || echo "WARN: TFJA CORPORATIVO fallo"

echo "=== [5/6] TFJA LABORAL ==="
"$PY" scripts/scrape_tfja_tesis.py --rama LABORAL || echo "WARN: TFJA LABORAL fallo"

echo "=== [6/6] TFJA CONSUMIDOR ==="
"$PY" scripts/scrape_tfja_tesis.py --rama CONSUMIDOR || echo "WARN: TFJA CONSUMIDOR fallo"

echo "=== RESUMEN FINAL (lineas por jsonl) ==="
wc -l corpus/CORPORATIVO_JURIS/raw/*.jsonl corpus/LABORAL_JURIS/raw/*.jsonl corpus/CONSUMIDOR_JURIS/raw/*.jsonl 2>/dev/null || true
echo "=== DONE scrape_juris_nuevas ==="
