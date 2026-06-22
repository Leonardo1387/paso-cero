#!/usr/bin/env bash
# costos.sh — Auditoria de costos UNIT ECONOMICS de un vistazo ($0, solo lectura).
# Junta Sonnet + Haiku (reales, por token) + Whisper STT ($0) + TTS (estimado).
# Lee los logs que el server escribe en vivo, asi que puedes correrlo en una
# 3a terminal CUANTAS veces quieras mientras pruebas en el celular.
#
# Uso:
#   bash scripts/costos.sh         # costos de HOY
#   bash scripts/costos.sh todo    # costos acumulados de TODOS los dias
#   bash scripts/costos.sh 2026-06-21   # una fecha concreta
set -u
cd "$(dirname "$0")/.." || exit 1
source venv/bin/activate 2>/dev/null
exec venv/bin/python scripts/auditoria_costos.py "${1:-}"
