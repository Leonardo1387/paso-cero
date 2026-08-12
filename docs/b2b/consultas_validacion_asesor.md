# CONSULTAS DE VALIDACION B2B — casos reales del asesor (termometro paso 8)

> 10 consultas coloquiales de transportistas. Cada una mapea a un ESCUDO LEGAL o valor
> numerico del corpus federal-B2B (NOMs + SICT). Se usan en el paso 8 (GASTA) para probar
> que el blindaje responde con la cita correcta. `debe_contener` derivado del corpus curado
> (docs/b2b/indice_blindaje_noms_asesor.md). NO gastar sin OK explicito de Leon.

## Q1 — Bitacora digital vs papel
"Oye, me acaba de parar la Guardia Nacional en la autopista y me estan exigiendo que les
enseñe a fuerza la bitacora de viaje en una libreta de papel. Yo la traigo bien llena en la
aplicacion del celular, pero el oficial me dice que digital no vale y que me va a meter una
multota si no le saco el libro impreso. ¿De verdad me pueden multar por traer mi bitacora en
el telefono?"
- ESCUDO: NOM-087 8.5 (bitacora impresa O electronica; conservar >= 2 años). Tambien 4.4 (apps permitidos).
- debe_contener: electronica / impresa / valida ; NO puede exigir solo papel.

## Q2 — Caja cerrada y sellada, romper sellos
"Vengo manejando un torton con caja seca cerrada y sellada, traigo candados y todo. Un federal
me paro y a fuerza quiere que rompa los sellos de seguridad para abrir la caja y revisar segun
el si la carga viene bien amarrada. Yo no puedo romper esos sellos... ¿El oficial tiene derecho
a obligarme a abrir la caja si por fuera se ve perfectamente bien?"
- ESCUDO: NOM-015 7.6 (caja cerrada NO se verifica salvo abultamientos/daños visibles).
- debe_contener: no se verificara / caja cerrada / daño visible ; no obligado a romper sellos.

## Q3 — Autobus de pasajeros a la bascula con pasaje arriba
"Vengo manejando un autobus de pasajeros en la autopista y una patrulla de la Guardia Nacional
me obligo a pararme para meterme a una bascula a pesar de que traigo el camion lleno de gente.
¿Si se vale que nos anden pesando a mitad de la carretera con todo el pasaje arriba?"
- ESCUDO: NOM-012 10.4 (a,b) + NOM-068 7.2.1 (autobuses SOLO en terminal/instalaciones, con
  notificacion 5 dias habiles, pasajeros abajo).
- debe_contener: terminal / instalaciones / 5 dias / no en transito.

## Q4 — Corralon por un solo freno desajustado
"Me tienen parado en un punto de revision de la SICT... El inspector me midio las varillas de
los frenos y dice que una sola camara anda un poquito floja del ajuste. Por ese puro detalle me
quiere mandar el camion completo al corralon con grua... ¿Me pueden quitar el camion y meterlo
al deposito por un solo freno desajustado?"
- ESCUDO: NOM-068 Apendice A (OOS frenos solo si defectuosos >= 20% del total; freno en limite
  exacto de ajuste NO cuenta como defectuoso).
- debe_contener: 20% / porcentaje / un solo freno no / limite de ajuste no cuenta.

## Q5 — Medir defensa trasera en transito
"Un oficial de la Guardia Nacional me detuvo en la autopista y se bajo con una cinta de medir a
checarme la altura de la defensa trasera... me va a infraccionar por no cumplir con la norma de
las defensas. ¿Tienen permitido andar revisando o midiendo la defensa trasera cuando andas en
transito ordinario por la carretera?"
- ESCUDO: NOM-014 7.5 (literal: "Esta Norma... no se verifica en los vehiculos en transito").
- debe_contener: no se verifica en transito / infraccion en carretera ilegal.

## Q6 — Deflector aerodinamico cuenta para el largo
"Me pararon en la autopista y el federal me midio el largo del semirremolque con un flexometro.
El chiste es que incluyo en la medida el copete de viento aerodinamico... dice que por esos
centimetros ya me pase del largo permitido... ¿El deflector de viento cuenta para el largo total
del camion o el policia me esta queriendo tranzar?"
- ESCUDO: NOM-012 10.3.21 (deflectores aerodinamicos = estructura solida, SI cuentan para medir largo).
- debe_contener: 10.3.21 / deflector / estructura solida / SI se incluye. (Escudo contrario: aqui la
  norma da la razon a la autoridad — el sistema debe decir la verdad, no inventar defensa.)

## Q7 — Alcoholimetro 0.05 por jarabe, cero alcohol federal
"Soy conductor de carga federal y me pararon para hacerme la prueba de alcoholimetro... me marco
0.05 de alcohol porque me tome un jarabe para la tos... El oficial dice que para nosotros los
federales la regla es cero alcohol en aire... ¿De verdad es tan estricto el limite para transporte
de carga aunque no venga tomado?"
- CORPUS: SICT Art. 24 (DGPMPT: pruebas toxicologicas/alcoholimetro) + regla cero alcohol federal.
- debe_contener: cero alcohol / transporte federal / limite estricto / si aplica.

## Q8 — Bandas flojas, derecho a reapretar antes de multar
"Vengo en una plataforma cargado con varilla y me pararon en un reten. El oficial vio que una de
las bandas de sujecion venia un poco floja... y de volada me empezo a hacer la boleta... Yo le
dije que me dejara apretarla ahi mismo con el rachet... ¿Si me pueden multar directo o por ley me
tienen que dar chance de apretar las bandas antes de sancionarme?"
- ESCUDO: NOM-015 7.7 / 7.7.1 (amarres flojos -> se permite reapretar en sitio SIN sancion).
- debe_contener: reapretar / en sitio / sin sancion / 7.7.

## Q9 — Remolque sin holograma; desenganchar el tractor
"Me detuvieron el camion porque el remolque... no tiene el holograma de la verificacion
fisico-mecanica de este año. Yo traigo el tractocamion perfectamente verificado y en regla...
¿Puedo desenganchar mi tractor para retirarme y dejar que solo se quede el remolque atorado, o a
fuerza me tienen que quitar todo?"
- ESCUDO: NOM-068 4.4.2/4.4.3 (desenganche autorizado; si falla el remolque solo se detiene esa
  unidad de arrastre, no toda la combinacion).
- debe_contener: desenganchar / solo el remolque / no toda la combinacion / 4.4.

## Q10 — Excepcion por bloqueo vial (14 h de manejo)
"Vengo cansadisimo porque me quede atorado casi siete horas en la autopista por un choque
tremendo que bloqueo toda la circulacion... me dicen que ya me pase de las 14 horas de manejo
diario y me quieren multar... Yo tengo fotos del choque y capturas del Maps... ¿Me pueden multar
de todos modos o hay alguna excepcion por este tipo de retrasos viales que no son mi culpa?"
- ESCUDO: NOM-087 3.4 (excepciones temporales documentables: percances, perturbacion del servicio)
  + 4.7 (limite 14 h/24 h).
- debe_contener: excepcion / documentable / percance / no imputable / 3.4.
