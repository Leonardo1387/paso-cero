#!/bin/bash
set -e

REPO=/home/leoncio13_/code/paso-cero
PYTHON=$REPO/venv/bin/python
PORT=8765
MAX_WAIT=60

echo "=== FASE 0: verificacion de base ==="
echo ""

echo "[1/3] Levantando api.py en puerto $PORT (puede tardar ~20s cargando modelos)..."
cd "$REPO"
"$PYTHON" -m uvicorn api:app --host 127.0.0.1 --port $PORT --log-level warning > /tmp/fase0_api.log 2>&1 &
SERVER_PID=$!

echo "Esperando que /salud responda (max ${MAX_WAIT}s)..."
ELAPSED=0
until curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:$PORT/salud | grep -q "200"; do
    sleep 2
    ELAPSED=$((ELAPSED + 2))
    echo "  ${ELAPSED}s esperados..."
    if [ $ELAPSED -ge $MAX_WAIT ]; then
        echo "TIMEOUT: el servidor no respondio en ${MAX_WAIT}s"
        echo "--- ultimas lineas del log ---"
        tail -20 /tmp/fase0_api.log
        kill $SERVER_PID 2>/dev/null
        exit 1
    fi
done

echo ""
echo "[2/3] Servidor listo. Probando GET /salud..."
RESPONSE=$(curl -s http://127.0.0.1:$PORT/salud)
echo "Respuesta /salud: $RESPONSE"

kill $SERVER_PID 2>/dev/null
wait $SERVER_PID 2>/dev/null || true
echo "Servidor apagado."
echo ""

echo "[3/3] Compilando frontend..."
cd "$REPO/frontend"
npm run build 2>&1 | tail -25

echo ""
echo "=== FASE 0 COMPLETADA ==="
echo "Criterio OK: /salud incluye auth_bypass:true  Y  build sin 'error'"
