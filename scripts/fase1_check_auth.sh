#!/bin/bash
set -e
REPO=/home/leoncio13_/code/paso-cero
PYTHON=$REPO/venv/bin/python
PORT=8766

cd "$REPO"
"$PYTHON" -m uvicorn api:app --host 127.0.0.1 --port $PORT --log-level warning > /tmp/fase1_debug.log 2>&1 &
SERVER_PID=$!

ELAPSED=0
until curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:$PORT/salud | grep -q "200"; do
    sleep 2
    ELAPSED=$((ELAPSED + 2))
    if [ $ELAPSED -ge 60 ]; then
        echo "TIMEOUT"; kill $SERVER_PID 2>/dev/null; exit 1
    fi
done

echo "=== /salud ==="
curl -s http://127.0.0.1:$PORT/salud | python3 -m json.tool

echo ""
echo "=== log de arranque (primeras 20 lineas) ==="
head -20 /tmp/fase1_debug.log

kill $SERVER_PID 2>/dev/null
wait $SERVER_PID 2>/dev/null || true
