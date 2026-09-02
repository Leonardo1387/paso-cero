#!/usr/bin/env bash
# _scrape_tfja_paralelo.sh — TFJA en paralelo al SCJN (servidores distintos).
# Idempotente: si _scrape_juris_nuevas.sh llega a TFJA primero, el otro no-op.
set -uo pipefail
cd "$(dirname "$0")/.."
PY="$(pwd)/venv/bin/python"

echo "=== TFJA CORPORATIVO ==="
"$PY" scripts/scrape_tfja_tesis.py --rama CORPORATIVO || echo "WARN TFJA CORPORATIVO"
echo "=== TFJA LABORAL ==="
"$PY" scripts/scrape_tfja_tesis.py --rama LABORAL || echo "WARN TFJA LABORAL"
echo "=== TFJA CONSUMIDOR ==="
"$PY" scripts/scrape_tfja_tesis.py --rama CONSUMIDOR || echo "WARN TFJA CONSUMIDOR"
echo "=== DONE TFJA paralelo ==="
