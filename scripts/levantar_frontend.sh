#!/usr/bin/env bash
# Levanta el frontend (Vite dev) para probar en localhost:5173.
# El proxy de vite manda /consulta, /salud, /audio al backend en :8000.
# Uso:  bash scripts/levantar_frontend.sh
set -u
cd "$(dirname "$0")/../frontend" || exit 1

if [ ! -d node_modules ]; then
  echo "==> node_modules no existe; instalando una vez (puede tardar, \$0)..."
  npm install || { echo "!! npm install fallo"; exit 1; }
fi

echo "==> Arrancando Vite dev en http://localhost:5173 (dejalo corriendo aqui)."
echo "    Abre esa URL en el navegador. Para detener: Ctrl+C."
echo "    OJO: necesitas el BACKEND corriendo en otra terminal (bash scripts/levantar_server.sh)."
echo "-------------------------------------------------------------------"
exec npm run dev -- --host
