#!/usr/bin/env bash
# verificar_fixes_handoff23.sh — UN comando, $0 (sin LLM ni red).
# Corre el probe de no-regresion del HANDOFF #23 (backstop federal Q16/Q17 + assert Q5).
set -euo pipefail
cd "$(dirname "$0")/.."
venv/bin/python tests/probe_fixes_handoff23.py
