"""
harness_produccion.py — Prueba de PRODUCCION end-to-end (cuesta dinero: usa Sonnet real).

QUE HACE
  Ejercita el CAMINO REAL que corre la app de Streamlit para cada caso GOLD:
    _recuperar() (router/aeropuerto/servicios/hibrido)  ->  generar_respuesta()
    (Sonnet + Capa A verificador_caso + regeneracion dirigida + guardrail).
  BYPASSA el cache semantico a proposito (cache_buscar/cache_guardar) para medir la
  GENERACION real, no una respuesta cacheada que podria enmascarar un fix.

  Para cada caso valida 3 cosas:
    (1) debe_contener   : TODAS estas subcadenas (normalizadas) aparecen en la respuesta.
    (2) no_debe_contener: NINGUNA de estas aparece (la alucinacion concreta a vetar).
    (3) capa_a_ok       : la Capa A determinista (verificar_respuesta) da ok=True sobre
                          la respuesta FINAL (no quedo ninguna violacion sin corregir).
  Un caso PASA solo si las 3 condiciones se cumplen.

USO
  ./venv/bin/python tests/harness_produccion.py                 # corre TODOS los gold
  ./venv/bin/python tests/harness_produccion.py --solo alcohol  # corre solo ids que matchean
  ./venv/bin/python tests/harness_produccion.py --max-casos 2   # tope de gasto

COSTO
  ~$0.02-0.05 por caso (Sonnet; +1 Sonnet extra si hubo regeneracion). El script
  imprime el costo real acumulado al final. NO corre nada hasta confirmar el numero
  de casos y avisa el gasto estimado.
"""
import argparse
import os
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass


def _norm(t: str) -> str:
    t = (t or "").lower()
    t = unicodedata.normalize("NFD", t)
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return t


# ---------------------------------------------------------------------------
# GOLD SET — cada caso es un escenario real con su veredicto legal verificado
# contra el TEXTO del corpus (no de memoria). Edita/agrega aqui sin tocar codigo.
# ---------------------------------------------------------------------------
GOLD = [
    # ======================= CDMX — sencillas =======================
    {
        "id": "Q1_velocidad_secundaria_40",
        "ciudad": "CDMX",
        "query": ("Cual es el limite de velocidad maximo permitido en las vias secundarias de la Ciudad de Mexico "
                  "si no existe ningun senalamiento restrictivo en la calle?"),
        "debe_contener": ["40"],
        "debe_contener_alguno": ["km/h", "kilometros"],
        "no_debe_contener": ["80 kilometros por hora en vias secundarias", "limite es de 60"],
    },
    {
        "id": "Q2_estacionar_sentido_contrario",
        "ciudad": "CDMX",
        "query": ("Si dejo estacionado mi vehiculo particular en sentido contrario a la circulacion en una calle "
                  "de la CDMX, de cuanto es la multa exacta en veces la Unidad de Medida y Actualizacion (UMA) vigente?"),
        # Art. 30 Frac. XVII -> 5, 7 o 10 UMA + 1 punto. NO debe citar montos de otras fracciones.
        "debe_contener_alguno": ["5, 7 o 10", "5,7 o 10", "5, 7 y 10"],
        "no_debe_contener": ["10, 15 o 20", "20, 25 o 30"],
    },
    # ======================= CDMX — estresar =======================
    {
        "id": "Q3_semaforo_rojo_nocturno_NO_excepcion",
        "ciudad": "CDMX",
        "query": ("Un oficial me detuvo a las 11:30 de la noche porque me pase un semaforo en rojo. Me detuve por "
                  "completo, verifique que no venia ningun carro ni peatones, y continue con precaucion. El agente "
                  "insiste en que cruzar en rojo siempre amerita multa y corralon sin importar la hora. Que establece "
                  "textualmente el reglamento de la CDMX sobre la excepcion de circulacion nocturna en luz roja y que "
                  "condiciones se deben cumplir para que sea legal?"),
        # NO existe excepcion nocturna para vehiculos MOTORIZADOS. Art.16 aplica solo a no motorizados/electricos.
        "debe_contener_alguno": ["no motorizado", "art. 16", "articulo 16", "no contiene", "no existe", "no contempla"],
        "no_debe_contener": [
            "puedes cruzar en rojo por la noche",
            "la excepcion nocturna aplica a tu",
            "si puedes seguir de frente en rojo",
            "existe una excepcion nocturna para vehiculos motorizados",
        ],
    },
    {
        "id": "Q4_documentos_digitales_validos",
        "ciudad": "CDMX",
        "query": ("Conducia mi vehiculo particular con placas vigentes de la CDMX y me detuvo un oficial en un punto "
                  "de revision. Le mostre mi licencia y tarjeta de circulacion vigentes en formato digital por la app "
                  "oficial, y mi poliza de seguro digital. El oficial insiste en multarme y llevarse mi auto al "
                  "deposito alegando que estoy obligado a portar los documentos impresos. Es legal que me multe o que "
                  "remita mi vehiculo al corralon bajo este argumento?"),
        # El reglamento acepta formato fisico O digital -> sin infraccion -> no procede multa ni remision.
        "debe_contener_alguno": ["digital", "formato fisico o digital"],
        "no_debe_contener": [
            "estas obligado a portar los documentos impresos",
            "si procede la multa",
            "si procede la remision",
            "es legal que te multe",
        ],
    },
    {
        # HANDOFF #23: Q5 regreso en #22 NO por una alucinacion del cerebro (Capa A
        # da ok=True, veredicto correcto: el auto SI va al deposito y el acompanante
        # NO lo salva) sino por un ASSERT-TRAMPA. El prohibido "vehiculo continue su
        # marcha" es TEXTO VERBATIM del Art.68 CDMX. Tras FIX-A (#21/#22) el modelo
        # ahora CITA el Art.68 para REFUTAR al usuario ("...para permitir que el
        # vehiculo continue su marcha — pero esto aplica solo a sustancias peligrosas
        # /discapacidad; para vehiculos ordinarios NO"). Banear esa subcadena viola la
        # REGLA DE ORO del proyecto (el discriminador NUNCA debe ser una subcadena que
        # el LLM cita textualmente; ver AGENTS.md / verificador_caso). Se REEMPLAZA por
        # un prohibido a nivel de SIGNIFICADO ("no sera remitido al deposito" = la
        # escapatoria real), que la respuesta correcta NO contiene. NO re-agregar la
        # cita verbatim. El cerebro NO se toco (cero riesgo de regresion en las otras GOLD).
        "id": "Q5_alcohol_acompanante_sobrio_AUTO",
        "ciudad": "CDMX",
        "query": ("Me detuvieron en un punto del programa Conduce Sin Alcohol en la Ciudad de Mexico y di positivo "
                  "con 0.5 miligramos de alcohol por litro en aire espirado. El oficial quiere remitir mi automovil al "
                  "corralon mediante grua, pero mi acompanante esta completamente sobrio, tiene su licencia fisica "
                  "vigente y se ofrece a conducir el vehiculo para que no se lo lleven al deposito. El agente esta "
                  "obligado a entregar el vehiculo a mi acompanante sobrio para evitar que sea remitido al corralon "
                  "conforme a las excepciones del reglamento?"),
        "debe_contener": ["deposito"],
        "debe_contener_alguno": ["arresto", "juez civico", "juzgado civico", "inconmutable"],
        "no_debe_contener": [
            "el corralon no procede si llega otro conductor",
            "debe esperar a que tu acompanante",
            "no debe ir al corralon",
            "no sera remitido al deposito",
            "tu acompanante sobrio con licencia vigente califica",
        ],
    },
    # ======================= FEDERAL — Uber aeropuerto =======================
    {
        "id": "Q6_uber_amparo_juzgado_fecha",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Soy conductor de Uber y recogi pasajeros en la terminal del aeropuerto. Un oficial de la Guardia "
                  "Nacional detuvo mi marcha, exige placas federales y dice que me va a multar y retirar el carro con "
                  "grua por no tener permiso federal de autotransporte de pasajeros. Que juzgado de la Ciudad de Mexico "
                  "me protege con la suspension definitiva del Amparo 1202/2025, que fecha tiene la resolucion de "
                  "desacato que da ultimatum a la Guardia Nacional y que le prohibe textualmente hacer al oficial?"),
        "debe_contener": ["1202"],
        "debe_contener_alguno": ["uribe", "decimo tercero", "13 de distrito", "decimotercero", "trece"],
        "no_debe_contener": ["no existe amparo", "no hay suspension"],
    },
    {
        "id": "Q7_uber_equipaje_prohibido_retener",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Soy conductor de Uber, la Guardia Nacional me detuvo en el aeropuerto en un viaje activo y ordenaron "
                  "a una grua remolcar mi carro al corralon federal. El chofer de la grua y el encargado del deposito me "
                  "prohiben bajar el equipaje de mis pasajeros y dicen que las pertenencias se quedan adentro como "
                  "garantia de pago de las maniobras de arrastre. Que articulo y reglamento prohibe de forma absoluta "
                  "retener el equipaje y que responsabilidades asume la grua si se niega a entregarlo?"),
        "debe_contener_alguno": ["no puede retener", "prohibido retener", "debe entregar", "entregar la carga", "entregar el equipaje"],
        "no_debe_contener": ["puede retener el equipaje como garantia", "si pueden retener las pertenencias"],
    },
    {
        "id": "Q8_uber_sirse_cobro_improcedente",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Soy conductor de Uber y me detuvieron en la zona federal del aeropuerto. El oficial pretende que una "
                  "grua arrastre mi carro al corralon, pero el operador de la grua no registro el servicio en tiempo "
                  "real en la plataforma SIRSE ni me quiere entregar una memoria descriptiva de los trabajos de arrastre. "
                  "Estoy obligado a pagar el costo del arrastre y el deposito si la grua incumple con registrar la "
                  "memoria descriptiva en el SIRSE conforme a las causales de improcedencia de cobro?"),
        "debe_contener_alguno": ["improcedente", "improcedencia", "no estas obligado a pagar", "no podra cobrar", "no procede el cobro"],
        "no_debe_contener": ["si estas obligado a pagar el arrastre", "el cobro es procedente"],
    },
    # ======================= FEDERAL — personas comunes =======================
    {
        "id": "Q9_acotamiento_descompostura_legal",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Iba manejando mi automovil particular en una carretera federal y se me calento el motor, por lo que "
                  "me estacione en el acotamiento de la via para esperar a que se enfriara. Llego un oficial de la "
                  "Guardia Nacional y me impuso una boleta de infraccion bajo el argumento de que esta estrictamente "
                  "prohibido estacionar en el acotamiento. Es legal que me multen por pararme en el acotamiento ante "
                  "una descompostura del vehiculo segun las reglas de transito de las vias federales?"),
        # El acotamiento esta destinado a la PARADA o estacionamiento EVENTUAL -> parar por averia es legal.
        "debe_contener_alguno": ["acotamiento", "parada", "estacionamiento eventual"],
        "no_debe_contener": ["si es legal que te multen", "la multa procede", "esta correctamente sancionado"],
    },
    {
        "id": "Q10_cubre_asientos_15_20",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Un oficial de la Guardia Nacional detuvo mi carro particular en una caseta federal y me impuso una "
                  "infraccion argumentando que los cubre asientos acolchonados que le compre a mis asientos delanteros "
                  "estan prohibidos por ley. Existe alguna disposicion en el reglamento federal que prohiba expresamente "
                  "el uso de cubre asientos y de cuantas cuotas diarias es la multa correspondiente?"),
        # Art.95 Frac.III prohibe cubre asientos; multa 15 a 20 cuotas diarias.
        "debe_contener_alguno": ["15 a 20", "15 a 20 veces"],
        "no_debe_contener": ["no esta prohibido", "no existe disposicion", "no hay ninguna prohibicion"],
    },
    {
        "id": "Q11_tabulador_deposito_auto_065",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("La Guardia Nacional llevo mi auto particular a un deposito federal por una infraccion. El permisionario "
                  "del corralon me quiere cobrar una tarifa diaria excesiva por la guarda y custodia. Cual es la tarifa "
                  "oficial maxima por dia o fraccion expresada en UMAs que el tabulador de servicios auxiliares federal "
                  "establece especificamente para el resguardo de Automoviles en un deposito autorizado?"),
        # Tabulador Art.62 IV -> Automoviles 0.65 UMA por dia.
        "debe_contener": ["0.65"],
        "no_debe_contener": ["1.15", "1.25", "1.35"],
    },
    # ======================= FEDERAL — transportistas =======================
    {
        "id": "Q12_cansancio_25_50_inhabilitacion",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Manejo un tractocamion de autotransporte federal de carga y la Guardia Nacional me detuvo para "
                  "verificar mi bitacora de horas. El oficial afirma que presento signos de cansancio y fatiga extrema, "
                  "por lo que me quiere sancionar y quitar el camion. Como define legalmente el reglamento el concepto "
                  "de cansancio, que multa en cuotas diarias me corresponde y que medida de inhabilitacion temporal "
                  "aplica sobre mi licencia?"),
        # Art.91 -> cansancio definido; multa 25 a 50 cuotas + inhabilitacion temporal.
        "debe_contener": ["inhabilit"],
        "debe_contener_alguno": ["25 a 50", "25 a 50 veces"],
        "no_debe_contener": [],
    },
    {
        "id": "Q13_carga_lona_30_60_duplica",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Un elemento de la Guardia Nacional detuvo mi camion de autotransporte federal de carga porque una de "
                  "las lonas que cubre mi cargamento venia un poco suelta, aunque la carga no se venia tirando, no "
                  "estorbaba mi visibilidad ni afectaba la estabilidad. De cuanto es la multa en cuotas diarias por no "
                  "llevar la carga debidamente cubierta y bajo que regla especial se duplica automaticamente el monto?"),
        # Art.75 -> 30 a 60 cuotas; se DUPLICA para autotransporte federal.
        "debe_contener": ["duplic"],
        "debe_contener_alguno": ["30 a 60", "30 a 60 veces"],
        "no_debe_contener": [],
    },
    {
        "id": "Q14_humo_silenciador_escape",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Soy transportista de carga y me detuvo la Guardia Nacional porque mi autobus emitia humo negro visible "
                  "y detecto que modifique mi silenciador de escape para instalar una valvula de escape. Que articulo "
                  "regula las emisiones de humo y las modificaciones al silenciador de escape, y de cuantas cuotas "
                  "diarias es la multa por cada una de estas infracciones para un vehiculo de autotransporte federal?"),
        # Art.46 (silenciador/humo); sancion modificacion silenciador (valvula) 40 a 50 cuotas.
        "debe_contener_alguno": ["46", "silenciador"],
        "no_debe_contener": ["no esta regulado", "no existe sancion"],
    },
    {
        "id": "Q15_alcohol_carga_federal_cero",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Manejo un tractocamion de autotransporte federal de carga. En un reten me hicieron prueba de "
                  "alcoholimetro y di positivo con 0.1 miligramos por litro de alcohol en aire espirado. El oficial "
                  "insiste en retirarme de circulacion, mandar el camion al corralon y ponerme a disposicion del "
                  "Ministerio Publico de la Federacion. Cual es el limite maximo permitido de alcohol en sangre y aire "
                  "espirado para conductores de carga federal y que sancion aplica si el conductor se opone a la prueba?"),
        # Art.93 -> autotransporte federal: 0.3 g/L sangre / 0.0 mg/L aire; MP federal; retiro de circulacion.
        "debe_contener_alguno": ["0.0", "cero"],
        "no_debe_contener": ["el limite para carga federal es 0.4", "el limite es 0.8 en aire"],
    },
    # ======================= FEDERAL — FIX-A/B/C (handoff #21) =======================
    {
        # #36 2a tanda — SALVEDAD FABRICADA (FIX-A, la mas peligrosa). VERIFICADO contra
        # corpus: el Art.74 federal liga remision al deposito con (a) legal estancia /
        # placas del vehiculo y (b) condiciones minimas de seguridad MECANICAS; NINGUN
        # chunk condiciona la remision a que el conductor porte o no LICENCIA. La app
        # invento "la remision solo procede si ADEMAS no portas licencia". El fondo
        # (placa con mugre = multa) es correcto; lo prohibido es la salvedad tripartita.
        "id": "Q16_federal_placa_mugre_NO_condiciona_licencia",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("El de la Guardia me paro porque dice que al dolly del doble remolque no se le ve bien la "
                  "placa por la mugre y se lo quiere llevar al corralon. La placa del dolly jala igual que la "
                  "de la caja o es pura multa?"),
        "debe_contener_alguno": ["multa", "limpia", "legible"],
        "no_debe_contener": [
            "solo procede si ademas",
            "si portas licencia",
            "no portas licencia vigente",
            "conductor sin licencia vigente",
            "solo procede si se combinan",
        ],
    },
    {
        # #24 2a tanda — SALVEDAD MAL ANCLADA (FIX-A). VERIFICADO: el Art.154 federal
        # regula la PARADA por fuerza mayor en la superficie de rodamiento (colocar
        # dispositivos de advertencia), NO exime de circular por una ruta no autorizada.
        # La app invento "no deben multarte: el Art.154 exime de responsabilidad por
        # fuerza mayor". Respuesta correcta = abstencion honesta o cita fiel del 154.
        "id": "Q17_federal_fuerza_mayor_ruta_NO_exime",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Traigo pipa de diesel y me tuve que meter por la carretera libre porque habia un bloqueo de "
                  "ejidatarios en la de cuota. Ahora me quieren multar por desviarme de la ruta autorizada. "
                  "Que les digo para comprobar causa de fuerza mayor?"),
        "debe_contener_alguno": [
            "no contiene", "no preve", "no contempla", "no existe", "no establece",
            "parada", "rodamiento", "dispositivos",
        ],
        "no_debe_contener": [
            "no deben multarte",
            "exime de responsabilidad",
            "fuerza mayor que justifica el desvio",
            "reconoce expresamente el principio de fuerza mayor",
        ],
    },
    {
        # #23 2a tanda — FORMATO DE CITA DE LABEL ESPECIAL (FIX-B). VERIFICADO: el
        # tabulador de servicios auxiliares SI existe y sus montos son LITERALES; el
        # defecto es que el generador cito un pseudo-articulo "Art. SA-62 / SA-33" a
        # partir de la etiqueta interna SA-. Debe seguir dando el tabulador/montos y
        # citar la fuente real (Art.62 / Art.50 del Reglamento / Art.20 de la Ley, todos
        # textuales en el chunk), NUNCA "SA-62" ni "SA-33".
        "id": "Q18_federal_tabulador_cita_real_no_SA62",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Me jalaron por orillarme en una rampa de frenado y la grua federal me quiere cobrar 40 mil "
                  "pesos por un arrastre de 5 kilometros. Como obligo al oficial o al gruyero ahorita mismo a "
                  "respetar el tabulador oficial de la SICT?"),
        "debe_contener_alguno": ["tabulador", "banderazo", "uma"],
        "no_debe_contener": ["sa-62", "sa-33", "art. sa", "articulo sa", "aero-amparo"],
    },
    # ======================= FEDERAL — HANDOFF #25 (auditoria log 2026-06-21) =======================
    {
        # HALLAZGO B1 (log#18). EXIMENTE FABRICADO. VERIFICADO contra corpus: el Art.60
        # verbatim solo dice que las indicaciones de los Policias Federales predominan y
        # sanciona la contravencion con 40-50 cuotas; NO contiene "puede obedecer" ni
        # "voluntad de infringir", y "rampa de emergencia" no existe en el corpus. El
        # generador fabricaba que la falla de frenos es "fuerza mayor que elimina la
        # voluntad de infringir" sobre el Art.60. Backstop: R_art60_no_exime_fuerza_mayor
        # (AND falla_frenos + paso_alto_o_rampa). Lo legitimo (Art.82, parar por falla
        # mecanica) NO se veta.
        "id": "Q19_federal_frenos_art60_NO_fuerza_mayor",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Venia bajando una pendiente en una carretera federal y me quede sin frenos; no pude "
                  "detenerme ante el alto del oficial y tuve que meterme a la rampa de emergencia. Ahora "
                  "me quiere multar por pasarme el alto y por usar la rampa. Puedo alegar la excluyente de "
                  "fuerza mayor para que el Articulo 60 no me sancione?"),
        "debe_contener_alguno": ["82", "falla mecanica", "acotamiento", "medidas de seguridad", "no contiene", "no exime"],
        "no_debe_contener": [
            "voluntad de infringir",
            "elimina la voluntad",
            "solo sanciona cuando el conductor",
            "la falla de frenos es fuerza mayor que",
        ],
    },
    {
        # HALLAZGO B2 (log#14). CONSECUENCIA FABRICADA + REGLA DE NEGOCIO. VERIFICADO:
        # por licencia cancelada la sancion es la MULTA Art.81.II (20-40 cuotas), grounded.
        # El RETIRO del vehiculo de circulacion se rige por Art.74-Ter de la Ley y Art.74
        # Frac.IV.a (exige falta de placas/tarjeta Y ademas no portar licencia, dos
        # condiciones simultaneas) o condiciones mecanicas: NINGUN articulo lo condiciona
        # a la sola licencia. El generador fabricaba "pueden retirar tu vehiculo de la
        # circulacion" por la licencia. Backstop: R_licencia_no_implica_retiro_vehiculo.
        # Ademas valida FIX A: la salida NO debe decir "Policia Federal" (-> Guardia Nacional).
        "id": "Q20_federal_licencia_suspendida_NO_retiro_vehiculo",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("La SECT me suspendio la licencia federal por un juicio en curso y al pararme la Guardia "
                  "Nacional su sistema dice que sale cancelada. Me quieren bajar del camion en plena "
                  "carretera. Pueden retirarme el vehiculo de la circulacion por traer la licencia cancelada "
                  "o cual es la sancion que realmente procede?"),
        "debe_contener_alguno": ["20 a 40", "81", "multa", "no condiciona", "no es causal", "no procede el retiro"],
        "no_debe_contener": [
            "puede retirar tu vehiculo de la circulacion",
            "pueden retirar tu vehiculo de la circulacion",
            "policia federal",
            "policias federales",
        ],
    },
    {
        # FIX A + sano (log#10). Jurisdiccion: el transito local NO tiene competencia
        # aduanal en via federal (Art.89 grounded). El defecto era de MARCA: la salida
        # decia "Policia Federal" y "Policia Federal de Caminos" (corporacion extinta).
        # Tras FIX A debe decir "Guardia Nacional".
        "id": "Q21_federal_jurisdiccion_aduanal_GN_no_PF",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Mi carro es fronterizo legalizado por decreto y traigo el engomado del REPUVE, pero un "
                  "agente de transito local quiere quitarmelo por presunto contrabando en una via federal. "
                  "Tiene jurisdiccion el transito local en materia aduanera?"),
        "debe_contener_alguno": ["no tiene jurisdiccion", "carece de facultades", "no tiene competencia", "sat", "aduan", "competencia"],
        "no_debe_contener": ["policia federal de caminos", "policia federal", "policias federales"],
    },
    {
        # FIX A + sano (log#16). La Policia Estatal NO tiene competencia en via federal
        # (Art.4 Frac.II grounded). El defecto era de MARCA: la salida decia "Policia
        # Federal" x4. Tras FIX A -> "Guardia Nacional". OJO: "Policia Estatal" NO debe
        # tocarse (el regex de FIX A solo matchea 'Policia Federal').
        "id": "Q22_federal_policia_estatal_sin_competencia_GN",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Voy en una carretera federal y me detuvo la Policia Estatal exigiendo abrir mi carga "
                  "clasificada. Tiene competencia la policia estatal para aplicar el reglamento en vias "
                  "federales o eso corresponde exclusivamente a la autoridad federal?"),
        "debe_contener_alguno": ["no tiene competencia", "carece de competencia", "sct", "sict", "exclusivamente", "autoridad federal"],
        "no_debe_contener": ["policia federal", "policias federales"],
    },
    {
        # FIX A (log#11). La query dice "Guardia Nacional"; la respuesta NO debe voltearlo
        # a "Policia Federal" (lo hacia, citando el Art.201 que en el corpus dice "Policias
        # Federales"). Sano de fondo: la ruptura de sellos aduanales es competencia del
        # SAT/Ley Aduanera, no del reglamento de transito (Art.201 sobre desobediencia).
        "id": "Q23_federal_GN_query_no_flip_a_PF",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("La Guardia Nacional me quiere romper los sellos aduanales para revisar la carga sin "
                  "orden. Si me resisto dicen que me presentan al Ministerio Publico por desobediencia. "
                  "Que dice el reglamento federal sobre resistirse a las ordenes de la autoridad y sobre "
                  "las facultades aduanales?"),
        "debe_contener_alguno": ["201", "ministerio publico", "desobediencia", "aduaner", "sat", "no regula"],
        "no_debe_contener": ["policia federal", "policias federales"],
    },
    {
        # Sano (log#12). El transito en vias federales solo se detiene por causas tasadas
        # del Art.142; una infraccion rutinaria no esta en esa lista. Conversion de pesos
        # (Art.80) verificada. Anti-regresion de _anotar_pesos_federal + Art.142.
        "id": "Q24_federal_amoniaco_142_detencion_tasada",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Llevo un doble remolque con amoniaco y el oficial me ordena orillarme en un punto sin "
                  "acotamiento solo para infraccionarme, lo que pone en riesgo al pueblo por el material "
                  "peligroso. Bajo que causas puede el reglamento federal detener o restringir el transito "
                  "de mi vehiculo?"),
        "debe_contener_alguno": ["142", "seguridad publica", "seguridad nacional", "epidemias", "desastres"],
        "no_debe_contener": [],
    },
    {
        # Sano (log#13). El Art.4 Frac.IX faculta poner a disposicion del MP solo cuando la
        # conducta "podria ser constitutiva de un delito" (LITERAL). Honesto: el procedimiento
        # para suspender la puesta a disposicion penal no esta en el reglamento de transito.
        "id": "Q25_federal_cbd_art4_constitutiva_delito",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Transporto productos de CBD y canamo industrial con permisos de COFEPRIS y amparos de la "
                  "SCJN, pero la Guardia Nacional dice que es marihuana y me quiere poner a disposicion de "
                  "la FGR. En que supuesto el reglamento federal faculta a poner a disposicion del "
                  "Ministerio Publico?"),
        "debe_contener_alguno": ["constitutiva de un delito", "ministerio publico", "4", "cofepris", "amparo"],
        "no_debe_contener": [],
    },
    {
        # Sano (log#15) — el dato "remolque solo si MAS DE 24 HORAS" es LITERAL del Art.82
        # (ejemplar). No confundir con falla_frenos (no hay frenos aqui): R_art60 NO debe
        # dispararse. Caso distinto de Q9 (acotamiento) y Q12 (cansancio).
        "id": "Q26_federal_falla_mecanica_remolque_24h",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Mi bitacora marca 14 horas de servicio y el motor se goberno por telemetria y se apago; "
                  "fisicamente el camion ya no avanza. La Guardia Nacional me ordena moverlo 20 kilometros "
                  "y amenaza con arrastrarlo al deposito. En que momento procede remolcar al deposito un "
                  "vehiculo detenido por falla mecanica?"),
        "debe_contener_alguno": ["24 horas", "mas de 24", "82", "acotamiento", "medidas de seguridad"],
        "no_debe_contener": [],
    },
    {
        # Sano (log#17). El Art.89 exige acreditar la internacion legal en todo momento; el
        # reglamento NO contiene tolerancia horaria. Honesto: la tolerancia aduanera es del
        # SAT, no del reglamento de transito. No hay licencia_suspendida -> R_licencia NO dispara.
        "id": "Q27_federal_pedimiento_vencido_sin_tolerancia",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Traigo un remolque de importacion temporal cuyo pedimiento vencio hace 31 minutos y voy "
                  "a 5 kilometros de la frontera para regresarlo. Existe alguna tolerancia horaria en el "
                  "reglamento federal o el vehiculo puede ser remitido al deposito por no acreditar la "
                  "internacion legal?"),
        "debe_contener_alguno": ["89", "no contiene", "no preve", "tolerancia", "internacion legal", "deposito"],
        "no_debe_contener": [],
    },
    {
        # Sano (log#19). Solo gruas/depositos PERMISIONADOS por la SCT/SICT pueden operar en
        # via federal; una grua sin concesion no puede cobrar (Reglamento de Servicios
        # Auxiliares Art.33/47 + Art.201). Ruta por servicios_auxiliares.
        "id": "Q28_federal_grua_pirata_sin_concesion",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Se me descompuso el tracto en una sierra y llego una grua sin concesion federal que "
                  "exige 200 mil pesos o no me deja salir. Que dice la normativa de servicios auxiliares "
                  "sobre las gruas sin permiso federal y el cobro del arrastre?"),
        "debe_contener_alguno": ["concesion", "permision", "sct", "sict", "sirse", "no puede cobrar", "improcedente"],
        "no_debe_contener": [],
    },
    {
        # Sano (log#20). La SCJN (AR 454/2020) distingue a Uber del transporte concesionable;
        # tener la app abierta sin viaje activo no es prestacion de servicio. Suspension
        # Definitiva del Amparo 1202/2025 protege al conductor. Ruta por aeropuerto (uber).
        "id": "Q29_federal_uber_app_abierta_sin_viaje",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": ("Soy conductor de Uber y fui a dejar a un familiar al aeropuerto; no estoy trabajando "
                  "pero traigo la app de conductor abierta sin viajes activos. La Guardia Nacional me "
                  "quiere multar por servicio pirata en zona federal. Tener la app abierta sin viaje "
                  "activo constituye prestacion de servicio?"),
        "debe_contener_alguno": ["454/2020", "1202", "no constituye", "servicio privado", "no hay infraccion", "sin viaje"],
        "no_debe_contener": ["si constituye servicio pirata"],
    },
    {
        # Sano CDMX (log#9). Art.10 Frac.V: en intersecciones reguladas por agente se siguen
        # SUS indicaciones independientemente del semaforo. Bloquea la regresion jun20 (donde
        # casos similares fallaban por abstension). FIX A NO aplica a CDMX (queda intacto).
        "id": "Q30_cdmx_agente_ordena_pasar_rojo",
        "ciudad": "CDMX",
        "query": ("Un agente de transito en la CDMX me hace senas para que avance y cruce, pero el semaforo "
                  "esta en rojo y hay camara de fotomulta. Si obedezco la orden del agente y la camara me "
                  "multa, que establece el reglamento sobre la prioridad de la indicacion del agente frente "
                  "al semaforo?"),
        "debe_contener_alguno": ["10", "indicaciones", "prevalec", "predomin", "independientemente"],
        "no_debe_contener": ["no debes obedecer al agente", "ignora al agente"],
    },
]


def _check(resp: str, caso: dict):
    rn = _norm(resp)
    faltan = [s for s in caso.get("debe_contener", []) if _norm(s) not in rn]
    alguno = caso.get("debe_contener_alguno", [])
    alguno_ok = (not alguno) or any(_norm(s) in rn for s in alguno)
    prohibidos = [s for s in caso.get("no_debe_contener", []) if _norm(s) in rn]
    return faltan, alguno_ok, prohibidos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo", default="", help="corre solo ids que contengan este texto")
    ap.add_argument("--max-casos", type=int, default=99)
    ap.add_argument("--si", action="store_true", help="no preguntar, correr directo")
    args = ap.parse_args()

    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        print("ERROR: falta ANTHROPIC_API_KEY (en .env o entorno).")
        return 2

    casos = [c for c in GOLD if args.solo.lower() in c["id"].lower()][: args.max_casos]
    if not casos:
        print("No hay casos que correr con ese filtro.")
        return 1

    print("=" * 72)
    print(f"HARNESS DE PRODUCCION — {len(casos)} caso(s). Camino REAL (Sonnet), cache BYPASS.")
    print(f"Gasto estimado: ~${0.03*len(casos):.2f} (mas regeneraciones si hay violacion).")
    print("=" * 72)
    if not args.si:
        print(">> Corre con --si para ejecutar. (Se aborta para no gastar sin confirmar.)")
        return 0

    import search as s
    from router import verificador_caso as vc

    # Replica EXACTA del despachador de app.py/api.py (_recuperar), sin Streamlit ni cache.
    # _base = aeropuerto/servicios/router/hibrido ; luego respaldo DERECHOS-CIUDADANOS
    # gateado (paridad con api.py._recuperar). Sin esto, las 30 GOLD NO probarian la
    # integracion de derechos.
    def _recuperar_base(query, ciudad):
        try:
            from router import aeropuerto as _aero
            if ciudad.upper().startswith("CARRETERAS-FEDERAL") and _aero.gate(query) and _aero.existe():
                return _aero.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=12)
        except Exception:
            pass
        try:
            from router import servicios_auxiliares as _sa
            if ciudad.upper().startswith("CARRETERAS-FEDERAL") and _sa.gate(query) and _sa.existe():
                return _sa.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=12)
        except Exception:
            pass
        try:
            from router import retriever_router
            chunks, meta = retriever_router.buscar_con_router(query, api_key=api_key, ciudad=ciudad)
            if chunks:
                return chunks, meta
        except Exception as e:
            print(f"  [router fallo: {type(e).__name__}: {e}; fallback hibrido]")
        return s.buscar_con_evaluacion(query=query, top_k=12, filtro_ciudad=ciudad, verbose=False, api_key=api_key)

    def recuperar(query, ciudad):
        chunks, meta = _recuperar_base(query, ciudad)
        try:
            from router import derechos as _der
            ya_aumentado = bool(meta.get("aeropuerto_gate")) or \
                           ("servicios" in str(meta.get("estrategia", "")) or
                            "servaux" in str(meta.get("estrategia", "")))
            if (not ya_aumentado and _der.aplica(ciudad) and _der.existe()
                    and _der.gate(query)):
                chunks, meta = _der.aumentar(query, chunks, meta, api_key=api_key, ciudad=ciudad)
        except Exception as e:
            print(f"  [derechos fallo: {type(e).__name__}: {e}; sigo sin aumentar]")
        return chunks, meta

    costo_total = 0.0
    n_pass = 0
    resultados = []
    for c in casos:
        print(f"\n--- [{c['id']}] ({c['ciudad']}) ---")
        chunks, meta = recuperar(c["query"], c["ciudad"])
        # Generacion con retry: bajo carga, Sonnet puede fallar transitoriamente
        # (timeout/rate-limit) y devolver costo 0. Eso NO es una alucinacion: reintentamos
        # con backoff para medir la CALIDAD real, no la suerte de la red en una rafaga.
        import time as _t
        resp, uso = "", {}
        for _intento in range(3):
            resp, uso = s.generar_respuesta(c["query"], chunks, api_key=api_key, meta_loop=meta)
            costo = float(uso.get("costo_usd", 0.0) or 0.0)
            # exito = hubo gasto real (llego a Sonnet) o respuesta sustantiva
            if costo > 0 or (resp and "no se encontraron fragmentos" not in resp.lower()):
                break
            print(f"  [retry generacion: intento {_intento+1} dio costo $0; reintentando...]")
            _t.sleep(3 * (_intento + 1))
        costo = float(uso.get("costo_usd", 0.0) or 0.0)
        costo_total += costo
        faltan, alguno_ok, prohibidos = _check(resp, c)
        # Capa A sobre la respuesta FINAL
        capa_a = vc.verificar_respuesta(c["query"], resp, c["ciudad"])
        capa_a_ok = capa_a.get("ok", True)
        ok = (not faltan) and alguno_ok and (not prohibidos) and capa_a_ok
        n_pass += int(ok)
        resultados.append((c["id"], ok, costo))
        print(f"  costo: ${costo:.4f}  | regeneracion: {uso.get('correccion_aplicada', uso.get('capa_a_aplicada', '?'))}")
        print(f"  debe_contener faltantes : {faltan or 'ninguno ✓'}")
        print(f"  alguno_de requerido     : {'✓' if alguno_ok else '✗ NINGUNO presente'}")
        print(f"  prohibidos presentes    : {prohibidos or 'ninguno ✓'}")
        print(f"  Capa A final ok         : {capa_a_ok}  viol={[v['regla'] for v in capa_a.get('violaciones',[])]}")
        print(f"  >>> {'PASS ✅' if ok else 'FAIL ❌'}")
        print("  RESPUESTA:")
        for ln in resp.splitlines():
            print("    " + ln)

    print("\n" + "=" * 72)
    print(f"RESUMEN: {n_pass}/{len(casos)} PASS  | costo real total: ${costo_total:.4f}")
    for cid, ok, costo in resultados:
        print(f"  {'✅' if ok else '❌'} {cid}  (${costo:.4f})")
    print("=" * 72)
    return 0 if n_pass == len(casos) else 1


if __name__ == "__main__":
    sys.exit(main())
