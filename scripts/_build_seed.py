"""
_build_seed.py — Construye data/cache_seed.json (FASE C, seed del cache).
====================================================================
$0: NO llama a Sonnet. Usa respuestas YA generadas y verificadas (28/30 PASS
del harness de produccion, tanda de 30 casos). Solo sembramos lo BLINDADO:
se EXCLUYEN Q9 y Q17 (FAIL/guardrail interceptado — no son respuestas validas).

====================================================================
*** NOTA PENDIENTE (abierta en handoff #26) — RE-EDITAR ESTE SEED ***
====================================================================
Estas 28 respuestas se blindaron ANTES de integrar al pipeline de prod:
  - "Constitucion Politica" como su propio reglamento, y
  - "Derechos Ciudadanos" dentro de los reglamentos de transito
    (CDMX y Carreteras Federales).
Hoy esos indices viven en el repo pero estan INERTES en prod (no afectan
el retrieval que sirve estas respuestas). Por eso el seed actual sigue
siendo valido y se deployo tal cual (FASE C, /salud cache_disco=28).

CUANDO se corran las PROBES de esa integracion, el retrieval traera
FUENTES NUEVAS y las respuestas correctas PUEDEN CAMBIAR. En ese momento
ES OBLIGATORIO re-editar este seed para que el cache no sirva respuestas
viejas/incompletas. Pasos ($0 salvo lo que diga GASTA):

  1) Identificar que FAQ del dict RESPUESTAS cambian con las fuentes nuevas.
  2) Re-generar/curar SOLO esas respuestas hasta que pasen el harness
     (si se generan con el cerebro = GASTA Sonnet -> pedir OK con conteo).
  3) Pegar el texto BLINDADO nuevo (verbatim) en el dict RESPUESTAS de abajo.
  4) Correr:    ./venv/bin/python scripts/_build_seed.py
  5) Verificar: ./venv/bin/python scripts/_verify_seed.py    ($0, DB temporal)
  6) Commit + push -> Railway rebuild -> confirmar /salud cache_disco.

REGLAS: NO sembrar respuestas que no pasen el harness. NO bajar el umbral
(CACHE_THRESHOLD=0.95) sin pruebas. INSERT OR REPLACE por (ciudad|query_norm)
hace que el seed re-editado pise al viejo en el siguiente arranque.
====================================================================

Las QUERIES se toman VERBATIM del GOLD de tests/harness_produccion.py (misma
pregunta exacta que el harness valido), para garantizar que la clave de cache
coincida con lo que se probo. Las RESPUESTAS son el texto blindado verbatim.

Salida: data/cache_seed.json  (lista de {id, ciudad, query, respuesta}).
Este JSON SI viaja en la imagen Docker (no esta en .dockerignore) y se siembra
en SQLite en cada arranque via cache_db.sembrar_seed().

Uso:  ./venv/bin/python scripts/_build_seed.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.harness_produccion import GOLD  # queries verbatim

# IDs blindados a sembrar (28). Excluidos a proposito: Q9, Q17 (FAIL).
IDS_SEED = [
    "Q1_velocidad_secundaria_40",
    "Q2_estacionar_sentido_contrario",
    "Q3_semaforo_rojo_nocturno_NO_excepcion",
    "Q4_documentos_digitales_validos",
    "Q5_alcohol_acompanante_sobrio_AUTO",
    "Q6_uber_amparo_juzgado_fecha",
    "Q7_uber_equipaje_prohibido_retener",
    "Q8_uber_sirse_cobro_improcedente",
    "Q10_cubre_asientos_15_20",
    "Q11_tabulador_deposito_auto_065",
    "Q12_cansancio_25_50_inhabilitacion",
    "Q13_carga_lona_30_60_duplica",
    "Q14_humo_silenciador_escape",
    "Q15_alcohol_carga_federal_cero",
    "Q16_federal_placa_mugre_NO_condiciona_licencia",
    "Q18_federal_tabulador_cita_real_no_SA62",
    "Q19_federal_frenos_art60_NO_fuerza_mayor",
    "Q20_federal_licencia_suspendida_NO_retiro_vehiculo",
    "Q21_federal_jurisdiccion_aduanal_GN_no_PF",
    "Q22_federal_policia_estatal_sin_competencia_GN",
    "Q23_federal_GN_query_no_flip_a_PF",
    "Q24_federal_amoniaco_142_detencion_tasada",
    "Q25_federal_cbd_art4_constitutiva_delito",
    "Q26_federal_falla_mecanica_remolque_24h",
    "Q27_federal_pedimiento_vencido_sin_tolerancia",
    "Q28_federal_grua_pirata_sin_concesion",
    "Q29_federal_uber_app_abierta_sin_viaje",
    "Q30_cdmx_agente_ordena_pasar_rojo",
]

# Respuestas BLINDADAS verbatim (salida real del cerebro en el harness de 30).
RESPUESTAS = {
"Q1_velocidad_secundaria_40": """El límite máximo en vías secundarias sin señalamiento restrictivo es **40 km/h**.
- Si no hay señal específica, aplica el límite general de 40 km/h para vías secundarias e incluye laterales de vías de acceso controlado.
- Superar ese límite genera multa de 10, 15 o 20 veces la UMA y 3 puntos a la licencia (o 1-5 puntos a la matrícula si la infracción fue captada por sistema tecnológico).
- No procede remisión al depósito por exceso de velocidad en este supuesto.

FUENTE: Art. 9, Fracc. III — Reglamento de Tránsito CDMX""",

"Q2_estacionar_sentido_contrario": """VEREDICTO: Te multan por estacionar en sentido contrario a la circulación.
- Multa: 5, 7 o 10 veces la UMA vigente.
- Además: 1 punto de penalización a tu licencia para conducir.
- Ahora: mantén la calma, solicita con respeto el folio de la infracción y el número de identificación del agente; puedes registrar los datos discretamente.

FUENTE: Art. 30, Fracc. XVII — Reglamento de Tránsito CDMX""",

"Q3_semaforo_rojo_nocturno_NO_excepcion": """VEREDICTO: El reglamento indexado no contempla una excepción nocturna para cruzar semáforo en rojo en vehículos motorizados; la excepción de "seguir de frente en rojo con precaución" aplica exclusivamente a vehículos no motorizados, eléctricos personales y monopatines, NO a tu vehículo.
- Tu conducta (cruzar semáforo en rojo en vehículo motorizado) infringe el Art. 10 Frac. VI, que exige detenerse en la línea de alto hasta que el semáforo cambie, sin importar la hora ni el tráfico.
- Multa: 10, 15 o 20 veces la UMA + 3 puntos a la licencia; el reglamento indexado no confirma remisión al depósito por esta infracción específica.
- Solicita con calma el número de placa/identificación del agente, graba los datos de forma discreta y, si deseas impugnar, hazlo por la vía administrativa correspondiente.

FUENTE: Art. 10, Fracc. VI; Art. 16 — Reglamento de Tránsito CDMX""",

"Q4_documentos_digitales_validos": """VEREDICTO: No te pueden multar ni remitir al corralón — la ley acepta expresamente los documentos en formato digital.

- El Art. 44 Fracc. I inciso b) exige licencia vigente "en formato físico o digital"; el Art. 51 y 52 también aceptan licencia "en formato físico o digital", por lo que tu presentación vía app oficial cumple el requisito.
- Sin infracción válida, no se activa ninguna causal del Art. 67 para remisión al depósito; el oficial no tiene fundamento legal para el corralón.
- Mantén la calma, solicita con educación el número de placa y nombre del agente, y puedes registrar discretamente la situación; si insiste, pide que asiente por escrito el motivo exacto de la multa para impugnarla.

FUENTE: Art. 44, Fracc. I — Reglamento de Tránsito CDMX""",

"Q5_alcohol_acompanante_sobrio_AUTO": """VEREDICTO: Tu vehículo será remitido al depósito; el reglamento no obliga al agente a entregarlo a tu acompañante sobrio, aunque sí prevé que espere a que llegue otra persona responsable antes de proceder al arrastre.

- Tu nivel (0.5 mg/L aire espirado) supera el límite legal (0.4 mg/L), por lo que la infracción al Art. 50 está acreditada y procede remisión al depósito.
- El Art. 68 establece que el agente "esperará a que llegue otro conductor o persona responsable" antes de remitir el vehículo, pero eso aplica para vehículos de transporte de perecederos; para vehículo particular, el texto no impone esa obligación de espera ni de entrega al acompañante.
- La sanción incluye arresto administrativo inconmutable de 20 a 36 horas y 6 puntos de penalización a tu licencia; el vehículo va al corralón y deberás cubrir derechos de arrastre y almacenaje.
- Con calma, solicita al agente su nombre y número de placa, y registra discretamente los datos del procedimiento para respaldar tu caso.

FUENTE: Art. 50; Art. 52, Fracc. e) y f); Art. 68 — Reglamento de Tránsito CDMX""",

"Q6_uber_amparo_juzgado_fecha": """VEREDICTO: Únicamente si eres conductor de Uber — el oficial NO puede multarte, exigirte permiso federal ni remitir tu vehículo; la Suspensión Definitiva del Amparo 1202/2025 lo prohíbe expresamente y su incumplimiento ya fue declarado desacato judicial.

- El Juzgado Décimo Tercero de Distrito en Materia Administrativa en la Ciudad de México (Jueza Adriana Judith Uribe Vidal) emitió la Suspensión Definitiva el 2 de octubre de 2025 a favor de Uber México.
- La resolución de desacato contra la Guardia Nacional fue dictada el 23 de febrero de 2026, declarando PROCEDENTE y FUNDADO el incidente de incumplimiento, con apercibimiento penal de 24 horas.
- Al oficial le está prohibido: detener arbitrariamente tu vehículo, exigir permisos o concesiones no previstos expresamente en ley, ordenar remisión a depósito o retiro con grúa por operar en Uber.
- Con calma, muéstrale este documento, solicita su número de identificación y graba la situación de forma serena; no confrontes.

FUENTE: Amparo Indirecto 1202/2025, Suspensión Definitiva (02/oct/2025) y Resolución de Desacato (23/feb/2026) — Juzgado Décimo Tercero de Distrito en Materia Administrativa, CDMX; Amparo en Revisión 454/2020, Segunda Sala SCJN""",

"Q7_uber_equipaje_prohibido_retener": """VEREDICTO: La grúa y el depósito están actuando ilegalmente — deben entregar el equipaje de tus pasajeros de inmediato y sin condición alguna.

- El reglamento federal prohíbe expresamente que el permisionario del depósito retenga "la carga, equipajes, herramientas, combustibles o bienes que se transporten en los vehículos" como garantía de pago de los servicios de arrastre o depósito.
- Si el chofer de la grúa o el encargado del depósito se niegan a entregar el equipaje, el reglamento establece que esa negativa genera responsabilidades penales, administrativas y civiles inmediatas por daños y perjuicios.
- Solicita con calma y firmeza la entrega del equipaje, graba la negativa de forma discreta, pide el nombre y número de identificación del encargado, y conserva todo como evidencia para la denuncia administrativa y civil.

FUENTE: Art. 36 — Reglamento de Servicios Auxiliares en Carreteras Federales (Decreto DOF 03/MAY/2023); Art. 65 del mismo ordenamiento.""",

"Q8_uber_sirse_cobro_improcedente": """VEREDICTO (únicamente si eres conductor de Uber): No estás obligado a pagar el arrastre ni el depósito si la grúa no registró el servicio en el SIRSE ni te entregó la memoria descriptiva, y además la Suspensión Definitiva del Amparo 1202/2025 protege tu vehículo de ser remitido al corralón.
- La permisionaria no puede cobrar arrastre ni depósito cuando la memoria descriptiva no fue registrada en tiempo real en el SIRSE, conforme a las causales de improcedencia de cobro del reglamento federal.
- La Suspensión Definitiva del Amparo 1202/2025 (Juzgado 13° de Distrito, Jueza Adriana Judith Uribe Vidal) obliga a la Guardia Nacional a cesar la detención y remisión de vehículos Uber; cualquier incumplimiento constituye desacato judicial.
- Con calma, informa al oficial que existe una suspensión federal de amparo vigente, solicita su número de identificación con educación y registra discretamente los datos del operador de grúa y la ausencia del registro SIRSE como respaldo de tu caso.

FUENTE: Art. 67, Frac. III — Reglamento de Servicios Auxiliares (Decreto DOF 03/MAY/2023); Suspensión Definitiva Amparo Indirecto 1202/2025""",

"Q10_cubre_asientos_15_20": """VEREDICTO: Te multan con razón — el reglamento federal prohíbe el uso de cubre asientos mientras el vehículo está en movimiento.

- El Art. 95, Frac. III establece que todos los conductores de vehículos automotores en movimiento deben abstenerse de usar cubre asientos.
- Multa: 15 a 20 veces la cuota diaria (≈ $1,760 MXN a $2,346 MXN) (no se convierte a pesos porque el monto en pesos no aparece literal en el reglamento indexado).
- No procede remisión al depósito vehicular por esta infracción.
- Mantén la calma, acepta la boleta con respeto y, si lo deseas, graba discretamente los datos del oficial (número de placa y folio de infracción) para respaldar tu caso.

FUENTE: Art. 95, Fracc. III — Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal""",

"Q11_tabulador_deposito_auto_065": """VEREDICTO: La tarifa oficial máxima para automóvil en depósito federal es 0.65 UMA por día o fracción — cualquier cobro mayor es excesivo e impugnable.

- Tarifa oficial: 0.65 UMA/día o fracción para automóviles (no camionetas, no camiones).
- Si te cobran más, tienes derecho a presentar queja por inconformidad ante la autoridad competente conforme al reglamento.
- Con calma, solicita al permisionario el desglose escrito del cobro y graba o documenta discretamente la situación para respaldar tu impugnación.

FUENTE: Art. 62, Fracc. IV — Tabulador de Servicios Auxiliares (Reglamento de Servicios Auxiliares, vías federales)""",

"Q12_cansancio_25_50_inhabilitacion": """VEREDICTO: Te sancionan con multa y te inhabilitan temporalmente para conducir; el reglamento NO prevé retiro del vehículo por cansancio bajo este artículo.

- El reglamento define cansancio como la sensación de sueño o el cansancio físico o psíquico que disminuya tu capacidad y ponga en riesgo la seguridad propia o de terceros.
- La multa es de 25 a 50 veces la cuota diaria (≈ $2,933 MXN a $5,866 MXN) del reglamento (no se convierte a pesos sin el valor oficial de la cuota).
- La inhabilitación dura el lapso necesario para que recuperes tu capacidad de manejo; el reglamento no fija un número de horas exacto.
- Mantén la calma, solicita con respeto el número de identificación del oficial y el folio de la infracción; puedes registrar los datos de forma serena para respaldar tu caso.

FUENTE: Art. 91 — Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal""",

"Q13_carga_lona_30_60_duplica": """VEREDICTO: Te multan con 30 a 60 veces la cuota diaria (≈ $3,519 MXN a $7,039 MXN), monto que se duplica automáticamente por conducir un vehículo de autotransporte federal.
- Infracción: carga no debidamente cubierta (lona suelta), aunque no haya derrame ni afectación a visibilidad o estabilidad.
- Multa base: 30 a 60 veces la cuota diaria (≈ $3,519 MXN a $7,039 MXN); al ser autotransporte federal, la sanción pecuniaria se duplica: 60 a 120 veces la cuota diaria (≈ $7,039 MXN a $14,077 MXN).
- El reglamento no prevé remisión al depósito para esta infracción; la sanción es solo multa.
- Mantén la calma, trata al elemento con respeto, solicita el folio de la infracción y puedes registrar los datos de forma serena para respaldar tu caso.

FUENTE: Art. 75, Fracc. IV — Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal""",

"Q14_humo_silenciador_escape": """VEREDICTO: Te multarán por dos infracciones al Art. 46: humo excesivo y válvula de escape modificada.

- Humo excesivo (párrafo 3 del Art. 46): multa de 20 a 25 veces la cuota diaria (≈ $2,346 MXN a $2,933 MXN) para vehículos de autotransporte federal.
- Válvula de escape prohibida (párrafo 2 del Art. 46): multa de 45 a 50 veces la cuota diaria (≈ $5,279 MXN a $5,866 MXN) para vehículos de autotransporte federal.
- Mantén la calma, solicita con respeto el folio del agente y puedes registrar los datos de la infracción de forma serena para respaldar tu caso.

FUENTE: Art. 46 — Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal; montos: Art. 33, Fracc. VIII""",

"Q15_alcohol_carga_federal_cero": """VEREDICTO: Te multan y te retiran de circulación con remisión al depósito — tu nivel de 0.1 mg/L supera el límite cero permitido para autotransporte federal.

- Tu nivel: 0.1 mg/L en aire expirado; límite legal para autotransporte federal: 0.0 mg/L — estás en infracción.
- Multa: 100 a 200 veces la cuota diaria (≈ $11,731 MXN a $23,462 MXN) del Reglamento; el vehículo será remitido al depósito vehicular autorizado por la SCT y serás puesto a disposición del Ministerio Público de la Federación.
- Si te niegas a entregar licencia o documentos al oficial, cometes el delito de desobediencia y resistencia de particulares conforme al Código Penal Federal — no te opongas.
- Mantén la calma, entrega tus documentos con respeto, solicita el folio de la boleta y el número de identificación del oficial, y puedes registrar los datos de forma serena y discreta para respaldar tu caso.

FUENTE: Art. 93, Fracc. I y II — Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal; Art. 201, Fracc. I — mismo ordenamiento.""",

"Q16_federal_placa_mugre_NO_condiciona_licencia": """VEREDICTO: Placa sucia pero presente es multa, no corralón — limpiarla subsana la infracción.
- El Art. 85 exige placas claramente legibles; la mugre que impide leerla viola ese artículo, pero la placa existe físicamente.
- Multa: 15 a 20 veces la cuota diaria (≈ $1,760 MXN a $2,346 MXN) del Reglamento (vehículo de servicio particular/transporte).
- Limpia la placa ahora mismo frente al agente, solicita su número de identificación con calma y, si el oficial insiste en el corralón, registra los datos de forma serena y discreta.

FUENTE: Art. 85; Art. 86, Fracc. I — Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal""",

"Q18_federal_tabulador_cita_real_no_SA62": """VEREDICTO: El cobro de $40,000 por 5 km es abusivo — el tabulador oficial de la SICT fija tarifas en UMA, no en pesos fijos arbitrarios; exige que te muestren el cálculo con base en ese tabulador ahora mismo.

- El tabulador oficial establece: banderazo entre 12 y 19 UMA (según tipo de grúa A/B/C/D) + entre 0.30 y 0.65 UMA por kilómetro de arrastre; 5 km en grúa tipo D (la más cara) sería aprox. 19 + (0.65×5) = 22.25 UMA — cifra muy inferior a $40,000.
- Di al gruero con calma: "Exijo ver el cálculo desglosado conforme al tabulador del Art. 62 del Reglamento de Servicios Auxiliares — banderazo más kilómetros en UMA"; si se niega, es cobro excesivo.
- Graba discretamente la conversación y el odómetro/GPS que acredite los 5 km; solicita el número de permiso del gruero y el folio de la boleta de infracción con educación.
- Puedes presentar queja por exceso de cobro ante la SCT; el propio reglamento prevé ese mecanismo y suspende el cobro en disputa.

FUENTE: Art. 62 (tabulador de servicios auxiliares), Art. 33 — Reglamento de Servicios Auxiliares de Arrastre, Salvamento y Depósito de Vehículos en Carreteras Federales (SICT)""",

"Q19_federal_frenos_art60_NO_fuerza_mayor": """VEREDICTO: Tienes un argumento sólido de fuerza mayor que puede neutralizar la multa del Art. 60 por el alto, y el uso de la rampa de emergencia es exactamente para lo que existe.

- El Art. 60 sanciona desobedecer señales o al oficial (40–50 veces la cuota diaria (≈ $5,866 MXN)), pero esa sanción presupone que el conductor podía obedecer; sin frenos, no había control voluntario — es fuerza mayor.
- El Art. 154 reconoce expresamente la figura de "fuerza mayor" como causa que justifica paradas de emergencia en vía federal; úsala como argumento directo ante el oficial y en cualquier impugnación.
- El reglamento indexado no contiene sanción específica por usar una rampa de emergencia; su función es precisamente salvar vidas cuando los frenos fallan — no hay infracción tipificada en los fragmentos disponibles.
- Mantén la calma, solicita el número de identificación del oficial con respeto, documenta discretamente la situación (folio, placa, hora) y, si te emiten la multa, impúgnala ante la autoridad competente alegando fuerza mayor con evidencia del fallo de frenos.

FUENTE: Art. 60; Art. 154 — Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal""",

"Q20_federal_licencia_suspendida_NO_retiro_vehiculo": """VEREDICTO: La sanción que procede es únicamente multa; el retiro del vehículo NO está fundado solo por licencia cancelada.

- Multa de 20 a 40 veces la cuota diaria (≈ $2,346 MXN a $4,692 MXN) (Art. 81, Frac. II); el reglamento no condiciona el retiro del vehículo a la situación de la licencia del conductor.
- El retiro de circulación se rige por el Art. 74-Ter de la Ley y requiere causas distintas (falta de placas, documentos del vehículo o condiciones mecánicas); si tus placas y documentos del vehículo están en regla, no procede remisión al depósito.
- Mantén la calma, solicita al oficial su número de identificación y folio de la infracción con respeto; puedes registrar los datos de forma serena y discreta como respaldo de tu caso.

FUENTE: Art. 81, Fracc. II — Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal""",

"Q21_federal_jurisdiccion_aduanal_GN_no_PF": """VEREDICTO: El agente de tránsito local NO tiene jurisdicción en vías federales ni en materia aduanera — no puede quitarte el vehículo ni acusarte de contrabando.
- En vías federales la autoridad competente es la Secretaría de Comunicaciones y Transportes (Guardia Nacional), no tránsito municipal o estatal.
- Materia aduanera corresponde al SAT/Aduana y al Instituto Nacional de Migración, no a un agente local; solo ellos pueden actuar por presunto contrabando.
- Con engomado REPUVE vigente y legalización por decreto, tu vehículo cumple el requisito de documentación legal; pide con calma el número de placa/identificación del agente y graba la situación de forma serena como respaldo.

FUENTE: Art. 1; Art. 4, Fracc. IX — Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal""",

"Q22_federal_policia_estatal_sin_competencia_GN": """VEREDICTO: La Policía Estatal NO tiene competencia para aplicar el Reglamento de Tránsito en Carreteras Federales ni para exigirte abrir tu carga; esa facultad corresponde exclusivamente a autoridades federales.
- El reglamento asigna la aplicación de sus disposiciones a la Secretaría de Comunicaciones y Transportes y a la Guardia Nacional — no a policías estatales.
- La inspección de peso, dimensiones y carga en vías federales la realizan servidores públicos de la SCT en centros fijos de verificación, con participación de la Guardia Nacional, no estatal.
- Mantén la calma, no abras la carga, solicita con respeto el número de identificación del oficial y puedes registrar la situación discretamente; tienes derecho a exigir que sea una autoridad federal quien realice cualquier revisión.

FUENTE: Art. 4, Fracc. I, II y IV; Art. 90 — Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal""",

"Q23_federal_GN_query_no_flip_a_PF": """VEREDICTO: El reglamento federal de carreteras sí permite que la Guardia Nacional te presente al Ministerio Público si te resistes a sus órdenes, pero sus facultades aduanales para romper sellos sin orden están fuera del alcance de este reglamento.

- El reglamento establece que oponerse a órdenes de la Guardia Nacional activa presentación inmediata ante el Ministerio Público por probable delito de desobediencia (Código Penal Federal, sin número de artículo citado en el fragmento).
- El reglamento NO regula facultades aduanales ni autoriza expresamente romper sellos: ese acto corresponde a otra ley (Ley Aduanera), que no está en el contexto indexado.
- Mantén la calma; solicita con respeto el número de identificación del agente y el fundamento legal escrito de la revisión (Art. 16 Constitucional exige mandamiento escrito fundado y motivado); puedes registrar los datos de forma serena y discreta.
- No te opongas físicamente: acepta bajo protesta, deja constancia verbal de que no consientes, y exige el acta por escrito.

FUENTE: Art. 201, Fracc. I — Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal; Art. CPEUM-16 — Constitución Política de los Estados Unidos Mexicanos""",

"Q24_federal_amoniaco_142_detencion_tasada": """VEREDICTO: El reglamento federal solo permite detener o restringir tu tránsito por causas taxativas; si el único motivo es infraccionar sin fundamento en esas causas, la orden carece de base legal.

- El Art. 142 lista las únicas causas válidas: seguridad pública o nacional (Frac. I), obras en la vía, epidemias/salubridad (Frac. IV) u otras fracciones del mismo artículo; "infraccionar" no es una causa enumerada.
- Transportas amoniaco (material peligroso): detener el vehículo en un punto sin acotamiento puede constituir precisamente el peligro que el Art. 63 prohíbe generar a los usuarios de vías federales.
- Con calma, dile al oficial que el reglamento no lo faculta a detenerte fuera de esas causas y solicita su número de placa/identificación con respeto; puedes registrar discretamente los datos de la situación para respaldar tu caso.

FUENTE: Art. 142, Fracc. I y IV; Art. 63 — Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal""",

"Q25_federal_cbd_art4_constitutiva_delito": """VEREDICTO: El reglamento federal faculta poner a disposición del Ministerio Público solo si tu conducta es constitutiva de un delito o si conduces bajo efectos de alcohol/sustancias; con permisos COFEPRIS y amparos vigentes, exige que documenten el fundamento legal concreto antes de proceder.
- El reglamento faculta la puesta a disposición del MP únicamente cuando la conducta "podría ser constitutiva de un delito" — si tienes permisos COFEPRIS y amparos de la SCJN, la legalidad de tu carga está respaldada y debes exhibirlos de inmediato con calma.
- Solicita al agente su número de identificación y que especifique por escrito qué delito concreto te imputa; no firmes nada sin leer.
- Graba la situación de forma serena y discreta; conserva físicamente los documentos COFEPRIS y los amparos — son tu escudo legal ante el MP si la detención procede.

FUENTE: Art. 4, Fracc. IX — Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal""",

"Q26_federal_falla_mecanica_remolque_24h": """VEREDICTO: El remolque al depósito solo procede si el vehículo permanece detenido por falla mecánica más de 24 horas en el acotamiento; antes de ese plazo, la Guardia Nacional no puede ordenar el arrastre.

- Tu vehículo lleva ~14 horas detenido: aún no supera el umbral legal de 24 horas que activa la remisión al depósito.
- La multa por la falla en acotamiento es de 10 a 20 veces la cuota diaria (≈ $1,173 MXN a $2,346 MXN); el arrastre forzado antes de 24 horas no está previsto en el reglamento.
- Mantén la calma, muestra tu bitácora y el registro de telemetría al agente como evidencia del tiempo transcurrido; solicita su número de placa o identificación con respeto y documenta la situación de forma serena.

FUENTE: Art. 82 — Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal""",

"Q27_federal_pedimiento_vencido_sin_tolerancia": """VEREDICTO: El reglamento federal no prevé tolerancia horaria; si no acreditas la internación legal, el vehículo puede ser remitido al depósito más cercano.
- El Art. 89 exige acreditar la internación legal del vehículo con placas o documentación extranjera; un pedimento vencido no la acredita.
- No existe en los fragmentos indexados ninguna tolerancia de minutos u horas por proximidad a la frontera.
- El vehículo sería remitido al depósito permisionado por la SCT; explica la situación al agente con calma, muestra el pedimento y solicita el folio de la actuación; puedes registrar los datos discretamente como respaldo.

FUENTE: Art. 89 — Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal""",

"Q28_federal_grua_pirata_sin_concesion": """VEREDICTO: La grúa que te cobra $200,000 pesos opera ilegalmente — solo las grúas con permiso federal pueden prestar el servicio de arrastre en carreteras federales, y sus tarifas están fijadas por tabulador oficial en UMA, no en cantidades arbitrarias.

- El tabulador oficial fija el arrastre por banderazo entre 12 y 19 UMA según tipo de grúa (A a D), más 0.30 a 0.65 UMA por kilómetro — cualquier cobro fuera de ese tabulador es ilegal.
- Una grúa sin concesión federal no está autorizada para prestar este servicio en vías federales; el servicio solo puede ser ordenado por la Guardia Nacional u otra autoridad competente a través del SIRSE.
- No pagues los $200,000; documenta con calma el número de la grúa, nombre del operador y graba la situación discretamente; llama al 800 de la Guardia Nacional o SCT para reportar la extorsión y solicitar una grúa autorizada.
- El depósito solo es válido con orden de remisión oficial; sin ella, ningún depósito permisionado puede recibirte legalmente.

FUENTE: Art. 47, Art. 62 (tabulador oficial de servicios auxiliares) — Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal / Reglamento de Servicios Auxiliares SCT""",

"Q29_federal_uber_app_abierta_sin_viaje": """VEREDICTO: No te deben multar — tener la app abierta sin viaje activo no constituye prestación de servicio de transporte.

- La SCJN (Amparo en Revisión 454/2020) establece que el servicio de plataforma tecnológica es distinto al transporte público concesionable; sin viaje activo no hay servicio prestado ni en curso.
- Únicamente si eres conductor de Uber: la Suspensión Definitiva del Amparo 1202/2025 (Juzgado 13° de Distrito, Jueza Adriana Judith Uribe Vidal, 2-oct-2025) obliga a la Guardia Nacional a cesar detenciones arbitrarias por este motivo.
- Mantén la calma, habla con respeto al oficial; puedes solicitar su número de identificación con educación y registrar los datos de la diligencia de forma serena y discreta.

FUENTE: Amparo en Revisión 454/2020 (SCJN, Segunda Sala) — Suspensión Definitiva Amparo Indirecto 1202/2025""",

"Q30_cdmx_agente_ordena_pasar_rojo": """El reglamento establece que la indicación del agente tiene prioridad sobre el semáforo, por lo que debes obedecer al agente y avanzar.
- Si la cámara te genera una fotomulta, la sanción sería 1 punto a la matrícula vehicular (no multa en pesos/UMA por sistema tecnológico), pero tienes base legal para impugnarla: el reglamento ordena seguir al agente sobre cualquier dispositivo de control de tránsito.
- Documenta la situación con calma: graba o registra discretamente la presencia del agente, su número de placa y la señal que te hace, como respaldo para tu impugnación.
- Solicita con educación el nombre y número de placa del agente antes de avanzar, para tener identificado al servidor público que emitió la orden.

FUENTE: Art. 10, Fracc. V — Reglamento de Tránsito CDMX""",
}


def main():
    gold_by_id = {c["id"]: c for c in GOLD}
    seed = []
    faltan_resp = []
    faltan_gold = []
    for qid in IDS_SEED:
        if qid not in RESPUESTAS:
            faltan_resp.append(qid)
            continue
        if qid not in gold_by_id:
            faltan_gold.append(qid)
            continue
        g = gold_by_id[qid]
        seed.append({
            "id": qid,
            "ciudad": g["ciudad"],
            "query": g["query"],          # VERBATIM del GOLD probado
            "respuesta": RESPUESTAS[qid],  # VERBATIM blindada
        })

    if faltan_resp:
        print(f"[ERROR] sin respuesta para: {faltan_resp}")
        sys.exit(1)
    if faltan_gold:
        print(f"[ERROR] id no existe en GOLD: {faltan_gold}")
        sys.exit(1)

    out = ROOT / "data" / "cache_seed.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(seed, ensure_ascii=False, indent=2), encoding="utf-8")
    by_city = {}
    for e in seed:
        by_city[e["ciudad"]] = by_city.get(e["ciudad"], 0) + 1
    print(f"[OK] {len(seed)} entradas -> {out}")
    print(f"     por ciudad: {by_city}")
    print(f"     EXCLUIDOS (FAIL/guardrail): Q9_acotamiento_descompostura_legal, Q17_federal_fuerza_mayor_ruta_NO_exime")
    print("")
    print("     *** RECORDATORIO (handoff #26): estas respuestas se blindaron ANTES de")
    print("         integrar Constitucion Politica + Derechos Ciudadanos al retrieval de prod.")
    print("         Tras las PROBES de esa integracion, RE-EDITAR las respuestas que cambien")
    print("         (ver NOTA PENDIENTE en el encabezado de este archivo).")


if __name__ == "__main__":
    main()
