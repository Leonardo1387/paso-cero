#!/usr/bin/env bash
# levantar_todo.sh — UN SOLO COMANDO: backend + frontend + tunel publico.
# Imprime al final la URL https que se abre en el CELULAR (la unica que sirve
# desde fuera de WSL). Deja todo corriendo; para detener todo: Ctrl+C.
#
# Uso:   bash scripts/levantar_todo.sh
set -u
cd "$(dirname "$0")/.." || exit 1
ROOT="$(pwd)"
mkdir -p data bin

log() { echo "==> $*"; }

# --- limpieza: matar procesos viejos para no acumular puertos ocupados ---
log "Limpiando procesos viejos (uvicorn / vite / cloudflared)..."
pkill -f "uvicorn api:app" 2>/dev/null
pkill -f "cloudflared tunnel" 2>/dev/null
pkill -f "vite" 2>/dev/null
sleep 1
for P in 8000 5173; do
  PIDS="$(lsof -ti:$P 2>/dev/null)"
  [ -n "$PIDS" ] && echo "$PIDS" | xargs -r kill -9 2>/dev/null
done
sleep 1

# --- backend :8000 ---
log "1/3 Backend (uvicorn :8000)..."
# shellcheck disable=SC1091
source venv/bin/activate 2>/dev/null
export RATE_LIMIT_PER_MIN="${RATE_LIMIT_PER_MIN:-600}"
nohup uvicorn api:app --port 8000 > data/uvicorn.log 2>&1 &
BACK_PID=$!

# esperar a que el backend este listo (max ~40s)
for i in $(seq 1 40); do
  curl -s -o /dev/null --max-time 2 http://localhost:8000/salud && break
  sleep 1
done
if curl -s -o /dev/null --max-time 2 http://localhost:8000/salud; then
  log "    backend OK (/salud responde)."
else
  echo "!! backend NO respondio. Revisa data/uvicorn.log"; exit 1
fi

# --- frontend :5173 ---
log "2/3 Frontend (Vite :5173)..."
if [ ! -d frontend/node_modules ]; then
  log "    instalando node_modules (una vez)..."
  ( cd frontend && npm install ) || { echo "!! npm install fallo"; exit 1; }
fi
( cd frontend && nohup npm run dev -- --host > "$ROOT/data/vite.log" 2>&1 & )

for i in $(seq 1 30); do
  curl -s -o /dev/null --max-time 2 http://localhost:5173/ && break
  sleep 1
done
if curl -s -o /dev/null --max-time 2 http://localhost:5173/; then
  log "    frontend OK (:5173 responde)."
else
  echo "!! frontend NO respondio. Revisa data/vite.log"; exit 1
fi

# --- tunel publico ---
log "3/3 Tunel publico (cloudflared)..."
BIN="./bin/cloudflared"
if [ ! -x "$BIN" ]; then
  log "    descargando cloudflared (una vez)..."
  ARCH="$(uname -m)"; case "$ARCH" in x86_64|amd64) A=amd64;; aarch64|arm64) A=arm64;; *) echo "!! arch $ARCH"; exit 1;; esac
  curl -L -s -o "$BIN" "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-${A}" || { echo "!! descarga fallo"; exit 1; }
  chmod +x "$BIN"
fi
rm -f data/tunel.log
nohup "$BIN" tunnel --url http://localhost:5173 > data/tunel.log 2>&1 &
TUN_PID=$!

# esperar la URL publica (max ~30s)
URL=""
for i in $(seq 1 30); do
  URL="$(grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' data/tunel.log | head -1)"
  [ -n "$URL" ] && break
  sleep 1
done

echo ""
echo "==================================================================="
if [ -n "$URL" ]; then
  # verificacion real de extremo a extremo a traves del tunel
  if curl -s -o /dev/null --max-time 15 "$URL/salud"; then
    echo "  LISTO. Abre ESTA URL en el CELULAR (verificada, /salud OK):"
    echo ""
    echo "      $URL"
    echo ""
  else
    echo "  Tunel arriba pero /salud no respondio aun por el tunel."
    echo "  Espera 5s y abre:  $URL"
  fi
else
  echo "  !! No se obtuvo URL del tunel. Revisa data/tunel.log"
fi
echo "  (localhost NO sirve en el celular desde WSL — usa la URL de arriba.)"
echo "  Logs: data/uvicorn.log  data/vite.log  data/tunel.log"
echo "  Para DETENER todo:  bash scripts/bajar_todo.sh   (o Ctrl+C aqui)"
echo "==================================================================="

# mantener vivo en primer plano siguiendo el log del tunel
echo ""
echo "Dejando todo corriendo. Ctrl+C para salir (esto baja el tunel; backend/front siguen)."
tail -f data/tunel.log
