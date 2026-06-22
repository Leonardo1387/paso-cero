#!/usr/bin/env bash
# bajar_todo.sh — detiene backend, frontend y tunel de una sola vez.
# Uso:  bash scripts/bajar_todo.sh
set -u
echo "==> Deteniendo backend / frontend / tunel..."
pkill -f "uvicorn api:app" 2>/dev/null && echo "    backend detenido."
pkill -f "vite" 2>/dev/null && echo "    frontend detenido."
pkill -f "cloudflared tunnel" 2>/dev/null && echo "    tunel detenido."
for P in 8000 5173; do
  PIDS="$(lsof -ti:$P 2>/dev/null)"
  [ -n "$PIDS" ] && echo "$PIDS" | xargs -r kill -9 2>/dev/null
done
echo "==> Todo detenido."
