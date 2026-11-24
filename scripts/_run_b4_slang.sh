#!/usr/bin/env bash
# B4: harness slang recall $0 (api_key vacía = modo determinista) post-rebuild FISCAL-SAT
set -euo pipefail
cd /home/leoncio13_/code/paso-cero
export ANTHROPIC_API_KEY=""
venv/bin/python tests/harness_slang_recall.py --tag postB_FISCAL-SAT 2>&1 | tail -50
