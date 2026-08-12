#!/usr/bin/env bash
# Despliega 2 fixes a produccion (abogadovial.app):
#   1. Constitucion agregada al selector de reglamentos
#   2. Fix bug iPhone: font-size 16px evita el auto-zoom que descuadraba la pantalla
set -e
cd /home/leoncio13_/code/paso-cero

git add frontend/src/App.jsx frontend/src/App.css
git add frontend/dist/index.html frontend/dist/sw.js
git add frontend/dist/assets/index-BvlQo6cy.js frontend/dist/assets/index-DkIGfd5B.css
git rm --cached --ignore-unmatch frontend/dist/assets/index-CjcFdO0N.js frontend/dist/assets/index-BfpvG-zO.css >/dev/null 2>&1 || true
git add -u frontend/dist/assets

git commit -m "fix(frontend): agregar Constitucion al selector + font-size 16px (anti auto-zoom iOS)"
git push origin master

echo ""
echo "PUSH OK. Railway va a reconstruir (~3-8 min). Cuando termine, verifica en el celular:"
echo "  - El menu de reglamentos ya muestra 'Constitucion Politica (CPEUM)'"
echo "  - Al tocar el cuadro de texto la pantalla YA NO se descuadra"
