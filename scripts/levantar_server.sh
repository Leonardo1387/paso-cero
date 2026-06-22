#!/usr/bin/env bash
# Levanta el server de Paso Cero limpio en el puerto 8000 (modo pruebas).
# Mata cualquier uvicorn viejo, libera el puerto, confirma el .env y arranca.
# Uso:  bash scripts/levantar_server.sh
set -u
cd "$(dirname "$0")/.." || exit 1

echo "==> 1/4 Matando cualquier server viejo de uvicorn..."
pkill -f "uvicorn api:app" 2>/dev/null
sleep 1

echo "==> 2/4 Liberando el puerto 8000 (si quedo ocupado)..."
PIDS="$(lsof -ti:8000 2>/dev/null)"
if [ -n "$PIDS" ]; then
  echo "    matando PID(s): $PIDS"
  echo "$PIDS" | xargs -r kill -9 2>/dev/null
  sleep 1
else
  echo "    puerto 8000 libre."
fi

echo "==> 3/4 Activando venv y confirmando modo pruebas (.env)..."
# shellcheck disable=SC1091
source venv/bin/activate 2>/dev/null
grep -E "^CACHE_MODO|^LOG_CONSULTAS" .env || echo "    (ojo: no encontre CACHE_MODO/LOG_CONSULTAS en .env)"

# MODO MASS-TEST: con tunel publico, los 30 testers comparten la IP del proxy,
# asi que el rate-limit por-IP (default 30/min) los estrangularia en conjunto.
# Lo subimos SOLO para esta sesion de pruebas (export temporal, no toca .env).
export RATE_LIMIT_PER_MIN="${RATE_LIMIT_PER_MIN:-600}"
echo "    RATE_LIMIT_PER_MIN=$RATE_LIMIT_PER_MIN (modo mass-test)"

echo "==> 4/4 Arrancando el server NUEVO en :8000 (dejalo corriendo aqui)..."
echo "    Cuando veas 'Application startup complete', ve a la app y haz tus consultas."
echo "    Para detenerlo: Ctrl+C."
echo "-------------------------------------------------------------------"
exec uvicorn api:app --port 8000 2>&1 | tee -a data/uvicorn.log
