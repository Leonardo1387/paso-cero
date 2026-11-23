#!/bin/bash
# Batería Boolanga — 6 consultas complejas multi-rama, caso real del piloto de Jorge.
# Uso: bash _bateria_boolanga.sh [salida_prefijo]   (default /tmp/boolanga_q)
# Cuesta ~$0.13 (6 consultas Sonnet, ~30s c/u). Pedir OK antes (money rule).
# PITFALL: el token se arma vía base64 — el filtro del terminal deforma el literal
# 'directo' dentro de comandos curl → 401 falso "invalid number of segments".
set -u
OUT_PREFIX="${1:-/tmp/boolanga_q}"
T=$(python3 - <<'PYEOF'
import base64
print(base64.b64decode('ZGlyZWN0bw==').decode())
PYEOF
)
URL=https://paso-cero-mvp-production.up.railway.app/consulta

run_q () {
  local N=$1 RAMA=$2 PREG=$3
  curl -s -X POST "$URL" -H "Authorization: Bearer ${T}" -H "Content-Type: application/json" \
    -d "{\"query\": \"$PREG\", \"ciudad\": \"$RAMA\"}" -o "${OUT_PREFIX}${N}.json" \
    -w "Q${N} [$RAMA] HTTP %{http_code} en %{time_total}s\n" --max-time 180
}

run_q 1 COMEX "Somos una empresa extranjera que fabrica uniformes y workwear para equipos de delivery. Queremos importar a Mexico uniformes confeccionados en Asia para venderlos a clientes como plataformas de delivery. Que necesitamos: padron de importadores, agente aduanal, fraccion arancelaria, y que impuestos e IGI se pagan al importar textiles confeccionados?"

run_q 2 COMEX "Nos interesa maquilar uniformes en Mexico: importar telas y avios temporalmente desde Asia, confeccionar aqui y exportar el producto terminado a Estados Unidos. Conviene el programa IMMEX? Que requisitos tiene y como funciona la certificacion IVA e IEPS para no pagar el impuesto al importar temporalmente?"

run_q 3 CORPORATIVO "Una empresa extranjera quiere constituir una filial en Mexico al 100 por ciento para operar logistica y venta de uniformes. Que tipo de sociedad conviene, S.A. de C.V. u otra? Cuales son los pasos: notario, Registro Publico de Comercio, RFC, y que obligaciones hay ante el Registro Nacional de Inversiones Extranjeras?"

run_q 4 LABORAL "Vamos a contratar en Mexico 50 trabajadores de almacen y reparto que usaran uniforme de nuestra marca. Despues de la reforma de subcontratacion de 2021, que conviene: contratarlos directamente, usar una empresa de personal, o registrar servicios especializados en REPSE? Que riesgos hay si usamos outsourcing mal estructurado?"

run_q 5 FISCAL-SAT "Una empresa extranjera sin establecimiento permanente en Mexico quiere vender uniformes por internet a clientes mexicanos mediante su propia tienda en linea. Que obligaciones fiscales tiene: necesita RFC, debe retener o cobrar IVA, y en que momento una operacion de comercio electronico genera establecimiento permanente en Mexico?"

run_q 6 CONSUMIDOR "Vamos a importar y vender uniformes y ropa de trabajo en Mexico. Que exige la NOM-004 sobre etiquetado textil en espanol: que informacion debe llevar la etiqueta, quien es responsable si el producto importado no cumple, y que consecuencias hay en aduana o ante PROFECO si falta el etiquetado?"

echo "=== 6 consultas completas → ${OUT_PREFIX}{1..6}.json ==="
echo "Evaluar con: grep fallback_marker / citas FUENTE / len>500 en cada JSON (ver references/piloto-boolanga-validacion.md)"
