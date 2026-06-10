#!/usr/bin/env bash
# ============================================================================
# gate_predeploy.sh - Gate de pre-deploy de Paso Cero  ($0 de API, determinista)
# ============================================================================
# QUE HACE
#   Corre las dos redes deterministas ($0, sin LLM) que blindan el cerebro:
#     1. probe_nivel1.py          - las 3 trampas reales + regresion (sin over-fire)
#     2. blindaje_deterministic.py - fuzzing de parafrasis + invariantes legales
#   Si CUALQUIERA falla, sale con codigo != 0  ->  el deploy debe BLOQUEARSE.
#
# POR QUE
#   El desastre "6 de 7 fallan en la UI real" NO era la cola larga: era un agujero
#   de cobertura, y eso es 100% prevenible. Este gate impide volver a publicar una
#   regresion de cobertura. Es la base ($0) de la piramide de blindaje; corre en
#   cada commit y antes de cada deploy a Railway.
#
# USO
#   bash tests/gate_predeploy.sh            # usa ./venv/bin/python si existe, si no python3
#   PYTHON=python3 bash tests/gate_predeploy.sh   # forzar interprete (CI sin venv)
#
# COSTO: $0. No llama al LLM. Solo la capa determinista (router/verificador_caso).
# ============================================================================
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || { echo "[GATE] no pude entrar a $ROOT"; exit 2; }

# Elegir interprete: PYTHON explicito > venv del proyecto > python3 del sistema.
PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  if [ -x "./venv/bin/python" ]; then PY="./venv/bin/python"; else PY="python3"; fi
fi

echo "======================================================================"
echo " GATE PRE-DEPLOY  (\$0, determinista)   interprete: $PY"
echo "======================================================================"

fail=0

echo
echo "[1/2] probe_nivel1.py  (trampas reales + regresion exacta)"
echo "----------------------------------------------------------------------"
"$PY" tests/probe_nivel1.py || fail=1

echo
echo "[2/2] blindaje_deterministic.py  (fuzzing parafrasis + invariantes legales)"
echo "----------------------------------------------------------------------"
"$PY" tests/blindaje_deterministic.py || fail=1

echo
echo "======================================================================"
if [ "$fail" -ne 0 ]; then
  echo " RESULTADO: GATE ROJO  --  el blindaje determinista FALLO."
  echo " ACCION: DEPLOY BLOQUEADO. No publicar hasta restaurar el verde."
  echo "======================================================================"
  exit 1
fi
echo " RESULTADO: GATE VERDE  --  blindaje determinista intacto."
echo " ACCION: deploy permitido."
echo "======================================================================"
exit 0
