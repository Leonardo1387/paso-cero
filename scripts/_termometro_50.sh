#!/usr/bin/env bash
# _termometro_50.sh — HANDOFF #50/#51: corre los 3 termometros de las ciudades
# nuevas (GDL / CUERNAVACA / MONTERREY) en UN solo comando. GASTA (~$1 total).
# Cada termometro reusa el camino real del harness (retrieval + derechos + Sonnet)
# y ya carga .env por si mismo. Salida por ciudad + resumen al final de cada bloque.
set -u
cd /home/leoncio13_/code/paso-cero || exit 1
PY=venv/bin/python

echo "################################################################"
echo "# TERMOMETRO GDL (Guadalajara BASE + overlay MUNICIPAL)"
echo "################################################################"
"$PY" scripts/_consultas_gdl.py

echo
echo "################################################################"
echo "# TERMOMETRO CUERNAVACA (BASE seleccionable)"
echo "################################################################"
"$PY" scripts/_consultas_cuernavaca.py

echo
echo "################################################################"
echo "# TERMOMETRO MONTERREY (BASE seleccionable)"
echo "################################################################"
"$PY" scripts/_consultas_monterrey.py

echo
echo "################################################################"
echo "# FIN. Revisar arriba: GDL-10(arania) debe traer 'reincid'/'158';"
echo "# MTY-04 no debe decir '15 a 20 cuotas' (correcto: 5 a 10, Art.66);"
echo "# CVA recurso no debe inventar 'N dias habiles' (remite a Ley Morelos)."
echo "################################################################"
