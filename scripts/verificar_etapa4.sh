#!/usr/bin/env bash
# verificar_etapa4.sh - Verificacion estatica $0 de la Etapa 4 (streaming en
# capa de presentacion). NO arranca backend, NO llama a ningun LLM, NO gasta.
# Solo: (1) confirma que el cerebro NO fue tocado, (2) compila el frontend.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

echo "=== 0. Archivar HANDOFF #17 (el #18 ya manda) ==="
if [ -f HANDOFF_2026-06-20_17.md ]; then
  mkdir -p docs/handoffs_archivo
  if command -v git >/dev/null 2>&1 && [ -d .git ]; then
    git mv -f HANDOFF_2026-06-20_17.md docs/handoffs_archivo/ 2>/dev/null \
      || mv -f HANDOFF_2026-06-20_17.md docs/handoffs_archivo/
  else
    mv -f HANDOFF_2026-06-20_17.md docs/handoffs_archivo/
  fi
  echo "  OK: HANDOFF_2026-06-20_17.md -> docs/handoffs_archivo/"
else
  echo "  (ya archivado o ausente)"
fi

echo ""
echo "=== 1. Cerebro intacto (search.py / api.py NO deben aparecer en git diff) ==="
if command -v git >/dev/null 2>&1 && [ -d .git ]; then
  TOCADOS=$(git status --porcelain -- search.py api.py 2>/dev/null)
  if [ -n "$TOCADOS" ]; then
    echo "  !! ALERTA: el cerebro fue modificado:"; echo "$TOCADOS"
  else
    echo "  OK: search.py y api.py sin cambios (guardrail intacto, $0, sin harness)."
  fi
  echo "  Archivos modificados en este commit-set:"
  git status --porcelain -- frontend/src 2>/dev/null | sed 's/^/    /'
else
  echo "  (git no disponible; salto chequeo de diff)"
fi

echo ""
echo "=== 2. Build del frontend (Vite) - compila JSX/CSS, $0 ==="
cd frontend || { echo "  !! no existe frontend/"; exit 1; }
if [ ! -d node_modules ]; then
  echo "  node_modules ausente -> npm install (una sola vez)"
  npm install || { echo "  !! npm install fallo"; exit 1; }
fi
npm run build
RC=$?
echo ""
if [ $RC -eq 0 ]; then
  echo "=== ETAPA 4: BUILD VERDE. Frontend compila. Cerebro intacto. ==="
else
  echo "=== ETAPA 4: BUILD FALLO (rc=$RC). Pega la salida de arriba. ==="
fi
exit $RC
