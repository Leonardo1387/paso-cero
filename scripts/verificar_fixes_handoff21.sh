#!/usr/bin/env bash
# Red de seguridad $0 (sin Anthropic, sin gasto) para los fixes del HANDOFF #21.
# Corre los 3 probes deterministas en orden y se detiene en el primer fallo.
# UN comando, a prueba de copy-paste: bash scripts/verificar_fixes_handoff21.sh
set -e
cd /home/leoncio13_/code/paso-cero
PY=venv/bin/python

echo "########## A) Probe consolidado fixes #21 (prompt + guardrail + corpus) ##########"
"$PY" tests/probe_fixes_handoff21.py

echo
echo "########## B) Probe FIX-A/FIX-B federal (anti-excepcion + montos) ##########"
"$PY" tests/_probe_fixA_fixB_federal.py

echo
echo "########## C) Probe no-regresion R1b (cosecha de articulo, 0 fugas) ##########"
"$PY" tests/probe_noregresion_r1b.py

echo
echo "================================================================"
echo "TODOS LOS PROBES \$0 EN VERDE. Falta SOLO la certificacion real con"
echo "Sonnet (cuesta dinero): tests/harness_produccion.py --si"
echo "================================================================"
