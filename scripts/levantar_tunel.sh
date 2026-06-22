#!/usr/bin/env bash
# levantar_tunel.sh — Expone tu app local a internet con un link publico https
# para compartir con tus testers (cloudflared "quick tunnel", $0, sin registro).
#
# Importante: el tunel apunta al FRONTEND (Vite, :5173). Vite ya hace proxy de
# /consulta /salud /audio al backend (:8000). Asi que solo necesitas UN tunel.
#
# Requisitos antes de correr esto (en OTRAS terminales, dejarlas abiertas):
#   Terminal 1:  bash scripts/levantar_server.sh      (backend  :8000)
#   Terminal 2:  bash scripts/levantar_frontend.sh    (frontend :5173)
#   Terminal 3 (esta): bash scripts/levantar_tunel.sh
#
# Uso:  bash scripts/levantar_tunel.sh
set -u
cd "$(dirname "$0")/.." || exit 1

BIN="./bin/cloudflared"
mkdir -p bin

if [ ! -x "$BIN" ]; then
  echo "==> cloudflared no encontrado; descargando binario local (una vez, \$0)..."
  ARCH="$(uname -m)"
  case "$ARCH" in
    x86_64|amd64) CF_ARCH="amd64" ;;
    aarch64|arm64) CF_ARCH="arm64" ;;
    *) echo "!! arquitectura no soportada: $ARCH"; exit 1 ;;
  esac
  URL="https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-${CF_ARCH}"
  if command -v curl >/dev/null 2>&1; then
    curl -L -o "$BIN" "$URL" || { echo "!! descarga fallo"; exit 1; }
  else
    wget -O "$BIN" "$URL" || { echo "!! descarga fallo"; exit 1; }
  fi
  chmod +x "$BIN"
  echo "==> cloudflared instalado en $BIN"
fi

echo "-------------------------------------------------------------------"
echo "==> Abriendo tunel publico hacia http://localhost:5173 ..."
echo "    Busca abajo la linea con la URL  https://XXXX.trycloudflare.com"
echo "    ESA es la que compartes con tus 30 testers. Para detener: Ctrl+C."
echo "-------------------------------------------------------------------"
exec "$BIN" tunnel --url http://localhost:5173
