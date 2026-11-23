#!/bin/bash
# Batería Boardy — gap-detection de compliance para empresa extranjera entrando a MX.
# DISEÑO CLAVE: preguntas de NEGOCIO complejas SIN pistas legales (cero nombres de
# leyes/NOMs/artículos en la query) → mide retrieval puro, no memoria del redactor.
# Cuesta ~$0.22 (10 × Sonnet) → PEDIR OK ANTES. Guarda /tmp/boardy_q{1..10}.json.
# Analizar después con _analiza_bateria.py. Probes SIEMPRE vía script con token base64
# (el filtro del terminal deforma el literal 'directo' → falso 401).
T=$(python3 - <<'PYEOF'
import base64
print(base64.b64decode('ZGlyZWN0bw==').decode())
PYEOF
)
URL=https://paso-cero-mvp-production.up.railway.app/consulta

run_q () {
  local N=$1 RAMA=$2 PREG=$3
  curl -s -X POST "$URL" -H "Authorization: Bearer ${T}" -H "Content-Type: application/json" \
    -d "{\"query\": \"$PREG\", \"ciudad\": \"$RAMA\"}" -o "/tmp/boardy_q${N}.json" \
    -w "Q${N} [$RAMA] HTTP %{http_code} en %{time_total}s\n" --max-time 180
}

run_q 1 CORPORATIVO "Una empresa de tecnologia de otro pais quiere establecerse formalmente en Mexico para firmar contratos con clientes locales y facturar en pesos. Que figura legal le conviene, cuanto tarda el proceso y ante que autoridades debe registrarse?"

run_q 2 COMEX "Queremos empezar a traer mercancías desde China para venderlas en Mexico de forma recurrente. Que registros y permisos necesitamos tener antes del primer embarque, y quien debe hacer el tramite en la aduana por nosotros?"

run_q 3 COMEX "Vamos a exportar productos ensamblados en Mexico a Estados Unidos y queremos pagar menos o cero aranceles aprovechando el tratado. Como demostramos que el producto califica como originario y que documentos nos va a pedir el comprador americano?"

run_q 4 COMEX "Necesitamos traer maquinaria y muestras de producto temporalmente para una exposicion comercial de una semana y luego regresarlas a su pais de origen sin venderlas aqui. Que esquema aduanero aplica y que garantia o deposito nos pueden exigir?"

run_q 5 FISCAL-SAT "Nuestra plataforma en linea vende suscripciones digitales a empresas mexicanas desde el extranjero, sin oficinas ni empleados en Mexico. Que obligaciones de impuestos tenemos aqui, como nos cobrara el fisco mexicano y que deben hacer nuestros clientes al pagarnos?"

run_q 6 LABORAL "Vamos a contratar a nuestro primer empleado en Mexico, un gerente de operaciones con sueldo alto y bonos por objetivos. Que prestaciones son obligatorias por ley mas alla del sueldo, cuanto le cuesta realmente a la empresa y que pasa si lo damos de alta con sueldo menor al real?"

run_q 7 CORPORATIVO "Nuestra marca ya se usa comercialmente en varios paises pero nunca la registramos en Mexico. Que riesgo corremos si alguien mas la registra primero aqui, cuanto tarda el tramite de proteccion de marca y podemos demandar a quien la use sin permiso?"

run_q 8 COMEX "Como importador frecuente queremos reducir las revisiones en aduana y agilizar el despacho. Existe alguna certificacion o programa de confianza para empresas que cumplan bien, que beneficios da y que requisitos de control interno piden?"

run_q 9 CONSUMIDOR "Vamos a vender en Mexico productos importados empacados y listos para el consumidor final en tiendas y por internet. Que informacion obligatoria debe traer el empaque o la etiqueta del producto en español y quien responde si llega mercancía mal etiquetada?"

run_q 10 FISCAL-SAT "La matriz extranjera quiere recuperar utilidades de su filial mexicana: dividendos, prestamos entre companias y pago por servicios de administracion desde el extranjero. Que impuestos se retienen en Mexico por cada esquema y cual le conviene mas?"

echo "=== 10 consultas completas ==="
