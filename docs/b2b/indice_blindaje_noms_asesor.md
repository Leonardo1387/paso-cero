# INDICE DE BLINDAJE NOMs — fuente curada por asesor externo (B2B transportistas)

> Fuente: 5 PDFs en `01-ocr/input/` (todos texto nativo DOF, CERO OCR necesario).
> Este archivo es la GUIA de que numerales conservar y — mas importante — que ESCUDOS LEGALES marcar
> como chunks de alto valor (analogo al escudo Uber de `router/aeropuerto.py`).
> Las FIGURAS (dibujos de camiones) fueron descritas por el asesor como texto -> NO se necesitan las
> imagenes; se indexan las descripciones. Las TABLAS de valores (pesos, frenos) las transcribio el
> asesor -> se inyectan como chunks curados si pdfminer no las extrae limpias.

Chars por PDF (verificado): NOM-012=136,774 | NOM-014=29,992 | NOM-015=29,576 | NOM-068=377,374 | NOM-087=25,694.
Metadata por chunk: `articulo = "NOM012-<numeral>"` etc. (numeral-aware, ver handoff #54).

═══════════════════════════════════════════════════════════════════
## NOM-012-SCT-2-2017 — Peso y dimensiones (LA GRANDE en tablas)
═══════════════════════════════════════════════════════════════════
1. Clasificacion/nomenclatura/equipamiento:
   - 5.1 nomenclatura (B, C, T, D, C-R, T-S, T-S-R, T-S-S)
   - 5.2 (+ Tablas 5.2.1-5.2.4) clasificacion por clase/ejes/llantas
   - 5.2.4.1 prohibicion semirremolques/remolques 3 ejes con eje retractil en TSR
   - 5.2.5.1 prohibicion tractocamion-semirremolque con dolly sin semirremolque enganchado
   - 5.2.6-5.2.11 freno auxiliar, ABS, camaras doble accion, ajuste automatico, espejos, cintas reflejantes
   - 5.3 / 5.3.1 restricciones en periodos vacacionales
2. Pesos y distribucion de ejes:
   - 6.1.1 / 6.1.1.1 peso maximo por eje segun tipo de camino
   - **Tablas A-1 y A-2** concentraciones maximas por eje/llanta/clasificacion
   - 6.1.1.1.1 excepcion 7.5 t eje delantero autobuses con suspension neumatica
   - 6.1.1.1.2 obligacion de no exceder PBV por eje/configuracion
   - 6.1.2 / 6.1.2.1 peso bruto vehicular maximo; **Tablas B-1 y B-2** PBV por clase/camino
   - 6.1.2.1.1 tractocamiones doblemente articulados solo caminos ET y A (salvo conectividad)
   - 6.1.2.2 / 6.1.2.2.1 incremento peso (1.5 t eje motriz, 1.0 t eje carga TSR/TSS) + tabla torque/potencia HP
3. Transito/conductor/operacion TSR-TSS:
   - 6.1.2.2.2 Fracc.I (a-d): 80 km/h max, carril derecho, luces, distancia 100 m
   - 6.1.2.2.2 Fracc.II: licencia federal + bitacora de horas
   - 6.1.2.2.2 Fracc.III: contrato privado, carta de porte, responsabilidad solidaria
   - 6.1.2.2.3/.4/.6/.7/.8 espejos punto ciego, GPS, convertidor con placa/permiso, motor gobernado 80 km/h, ajustadores auto
   - 6.1.2.3 / 6.1.2.4 verificacion tarjeta circulacion + corresponsabilidad por exceso de peso
4. Dimensiones y tolerancias de largo:
   - 6.2.1.1 ancho max 2.60 m (retrovisores +20cm/lado, lona/cadenas +8cm/lado, cabina sobre motor 3.00 m)
   - 6.2.1.2 altura max 4.25 m
   - 6.2.1.3 / 6.2.1.4 largo autobuses/camiones unitarios/camion-remolque; **Tablas C-1 y C-2** largo por clase/carretera
   - 6.2.1.4.1 excepcion 15.0 m clase B3 tercer eje direccional en ET y A
   - 6.2.1.4.2 restriccion dobles remolques TSR en caminos menores sin autorizacion
   - 6.2.1.5/.1/.2 T-S: +30 cm para semirremolques hasta 53 pies/16.16 m + letrero "PRECAUCION AL REBASAR"
   - 6.2.1.6(+.1/.2/.2.1/.2.2) T-S-R: +50 cm hasta 40 pies/12.19 m, acople hasta 12.81 m, camion-remolque 13.70 m,
     letrero "PRECAUCION DOBLE SEMIRREMOLQUE"
   - 6.2.1.7 / 6.2.1.8 hasta 2.50 m carga sobresaliente posterior (varillas/tubos/laminas/postes) + indicadores peligro
5. Conectividad/alturas/config especiales:
   - 6.4.1.1 Fracc.I,II,III,V autorizaciones conectividad, dictamen viabilidad, corresponsabilidad, itinerarios
   - 6.4.1.1 Fracc.XIX (A,B) carta porte, bitacora, luces, prohibicion convoy
   - **Tabla D** velocidades max por config/carretera en conectividad
   - **Tabla E** senalamiento, torretas (SAE Clase 1 / UNECE R-65), carros piloto
   - 6.4.4 / 6.4.4.1 permisos alturas hasta 4.50 m (galibos)
   - 6.5.1-6.5.1.2.16 vehiculos nuevos en mancuernas/tricuernas/cuatricuernas
   - 6.5.2-6.5.2.2.2.10 vocacionales 3-4 ejes (revolvedora/bomba), 9.0 t eje direccional, llantas 5.0 t
   - 6.5.3-6.5.3.5 gondolas/madrinas (autos sin rodar; +1.00 m sobresaliente; lanza 1.52 m)
6. Sanciones/vigilancia/inspeccion (PEC):
   - Num.8 y 9 marco sancionatorio + coordinacion Policia Federal
   - 9 (parr.4) basculas con informe de calibracion + dictamen PROFECO anual
   - 10.3.1/.2/.3 metodologia medicion exacta alto/ancho/largo
   - 10.3.4/.5/.7 verificacion peso/dimensiones PBV>4t por personal identificable
   - 10.3.8 excluye ejes retractiles que no rueden
   - 10.3.9/.10/.11 metrologia basculas (calibracion anual, escala 0.5% NOM-010-SCFI-1994, dictamen vigente)
   - 10.3.15 dictamen fisico-mecanico + baja emision vigentes TSR/TSS sin importar ano modelo
   - 10.3.19/.20 sancion por exceder largos (semirremolques 40 y 53 pies)
   - 10.3.21 deflectores aerodinamicos = estructura solida para medir largo
   - 10.3.23-.26 medicion carga sobresaliente frontal/posterior gondolas/madrinas
   - 10.3.27/.29 validez autorizaciones en copia simple verificable en base de datos SCT
   - 10.3.32/.33 "configuracion no autorizada" TSR con retractiles; desglose fisico de ejes en observaciones
   - 10.3.34/.35 quinta rueda canadiense T-S; prohibicion arrastrar solo dolly
   - 10.3.36 excepcion distancia 100 m durante rebase
   - **10.4 Pasajeros (a,b) — ESCUDO PROCESAL**: verificacion de autobuses SOLO en instalaciones del
     transportista/terminales, previa notificacion escrita con 5 dias habiles de anticipacion.
7. Metodos de prueba/anexos PEC:
   - 11.3-11.6 verificacion metrologica pesaje estatico, escala 0.5%, basculas fijas en sitio de uso
   - 11.7 personal debe demostrar capacidad tecnica de operacion
   - Apendice A tabla verificacion tecnico-documental en operacion
   - Apendice B tabla verificacion licencia B/B-E/E, bitacora, contrato/carta de porte
   - Apendice C casos practicos tolerancia largo madrinas/gondolas
   - Apendice D casos practicos config dobles semirremolques TSR

═══════════════════════════════════════════════════════════════════
## NOM-014-SCT-2-2021 — Defensas traseras
═══════════════════════════════════════════════════════════════════
- 1.1 objetivo (PBVD > 4,536 kg, remolques < 14,000 kg)
- 2.1 obligatoriedad para fabricados/importados desde entrada en vigor
- **2.2 ESCUDO DE EXCLUSIONES (no sujetos)**: midibuses/autobuses integrales; camiones/remolques con ruedas
  hacia atras; casas rodantes; chasis marco perimetral bajo alrededor del eje trasero; pick-up/van
  pasajeros o carga; vehiculos incompletos sin carroceria (chasis-cabina).
- 2.3 supletoriedad materiales peligrosos (NOM-020-SCT-2-1995)
- Referencias: NOM-035-SCT2-2010, NOM-020, NOM-068-SCT-2-2014, NMX-D-225, NMX-EC-17050-1
- 3.1/3.5/3.6/3.10/3.12/3.13/3.14 definiciones (ruedas traseras <=305mm, estribo, PBVD/GVWR, chasis bajo, incompleto)
- 4.1-4.4, 4.8 geometria (ancho estribo >= vehiculo-200mm centrado; peralte >=100mm; altura al suelo <=560mm;
  posicion longitudinal max 300mm al frente; facia plastica permitida)
- Figuras 1-4 (descritas como texto: ancho/centrado/altura; posicion longitudinal; puntos P1/P2/P3 3/8L; autobuses)
- **4.5 Tabla fuerzas/deformaciones P1-P2**: FMVSS 50,000 N / CMVSS 50,000 N / UNECE 100,000 N (o 50% PBVD);
  deformacion FMVSS 125 / CMVSS 125 / UNECE 400 mm.
- **4.5 Punto P3**: FMVSS 100,000 / CMVSS 175,000 / UNECE 100,000 N (<=8,000 kg) o 180,000 N (o 85% PBVD >8t);
  deformacion FMVSS 125 / CMVSS 125 / UNECE 300 mm.
- 4.6 absorcion energia P3: FMVSS 5,650 J / CMVSS 10,000 J / UNECE por curva
- 5.1-5.3 metodos de prueba (bloque acero 203x203x25mm, <=90 mm/min, <5 min/punto, curva Fuerza-Deformacion)
- 6.1-6.2 placa tecnica (espanol, texto >=2.5mm, nombre/direccion fabricante, fecha, leyenda literal
  "Esta defensa trasera cumple con la NOM-014-SCT-2-2021") + manual/kit instalacion en espanol
- 7.1-7.4 PEC (declaracion 1a parte NMX-EC-17050; laboratorios acreditados; equivalencias FMVSS 223/224,
  CMVSS 223, UNECE R58/03; placa espanol junto a extranjera; frontera; prohibicion importar con golpes; auditorias SICT)
- **7.5 ESCUDO DE PROCESO (literal)**: "Esta Norma Oficial Mexicana no se verifica en los vehiculos en
  transito." -> toda detencion/infraccion por esta NOM en carretera abierta es ILEGAL.
- 8.1 / 9.1 vigilancia SICT + sanciones (Ley Infraestructura de la Calidad, Vias Generales, Aduanera, RAF)

═══════════════════════════════════════════════════════════════════
## NOM-015-SCT-2-2022 — Estiba y sujecion de carga
═══════════════════════════════════════════════════════════════════
- 1.1/1.2 aplicabilidad (permisionarios autotransporte federal + transporte privado)
- 2 leyes indispensables (Regl. Peso y Dimensiones, Regl. Transito Federal, NOM-068, NMX-D-314-IMNC-2014)
- 3.1-3.5 definiciones (conductor, constancia de cumplimiento de sujecion, sistema de sujecion, transportista, usuario)
- 4.1/4.2 contencion (impedir derrame/caida/desplazamiento/oscilacion; resistir sin exceder carga limite)
- **Tabla 1 aceleraciones de diseno**: 0.8 g adelante (frenado panico), 0.5 g atras, 0.5 g lateral (curvas)
- Figuras 1-3 vectores horizontales; 4.3 + Figura 4 vertical (>= 20% del peso de la carga hacia abajo)
- 4.4 remision a NMX-D-314-IMNC-2014
- **4.5 MATRIZ DE RESPONSABILIDADES**:
  - 4.5.1 Usuario/Embarcador: estibar/empacar/distribuir/sujetar bajo NMX-D-314; procedimientos escritos
  - 4.5.2 Transportista: informar capacidad, equipar, capacitar, prohibir salida si inestable, no romper sellos
  - 4.5.3 Conductor: revisar equipo, comprobar distribucion, galibos, salida cabina, reapretar en ruta, detener ante riesgo
- 5.1-5.3 constancia de cumplimiento (capitulo NMX-D-314, placas, fecha, nombre/firma) + rotulado resistencia
- 6.1/6.3 PEC (estructura constancia; procedimientos fisicos; capacitacion; dispositivos cumplen NOM-068)
- 7.1/7.3-7.5 inspeccion via publica (constancia solo si sujecion la hizo tercero; amarres impiden movimiento manual)
- **7.6 ESCUDO DE CAJA CERRADA (literal)**: "No se verificara la sujecion de la carga en vehiculos
  completamente cerrados..." salvo abultamientos/danos visibles por desplazamiento.
- **7.7 REPARACION EN CARRETERA SIN SANCION**:
  - 7.7.1 amarres flojos -> se permite reapretar en sitio, SIN sancion
  - 7.7.2 faltan amarres NMX-D-314 -> se permite adicionar bandas/cadenas en sitio, SIN sancion
- 8 sanciones limitadas al Regl. Transito Federal y Regl. Pesos y Dimensiones

═══════════════════════════════════════════════════════════════════
## NOM-068-SCT-2-2014 — Condiciones fisico-mecanicas (LA GRANDE: 377K)
═══════════════════════════════════════════════════════════════════
- 1 objetivo/campo (fisico-mecanicas autotransporte federal pasaje/turismo/carga + auxiliares + privado)
- 3.25 "Fuera de Servicio" (riesgo extremo -> retiro de circulacion)
- **4.4.2/4.4.3 ESCUDO DEL DESENGANCHE AUTORIZADO**: si el tractocamion no tiene verificacion, se permite
  desenganchar semirremolques para continuar con otra tractiva aprobada; si falla el remolque, solo se detiene
  esa unidad de arrastre.
- Referencias (2): NOM-012, NOM-008-SCFI, NOM-011-SECRE, NOM-100-STPS, NMX-D-225-IMNC-2013
- PEC/intervalos:
  - 5.3.1 I periodicidad anual
  - **5.3.1 II ESCUDO VEHICULOS NUEVOS**: exencion completa 2 anos desde fabricacion
  - **5.3.1 IV PRORROGA**: +2 anos (total 4 sin verificar) si aprueba prueba en 1er bimestre del 3er ano
  - 5.3.1 V vehiculos >= 5 anos: verificacion anual
  - 5.2.1.2 materiales peligrosos/perecederos en puntos fijos
- Vigilancia y nulidad en carretera:
  - **6.2 ESCUDO DESCRIPCION TECNICA OBLIGATORIA**: toda infraccion por falla mecanica requiere descripcion
    detallada y tecnica. Conceptos genericos ("fallas mecanicas", "tirando aire", "luces rotas") = boleta NULA.
  - **7.2 ESCUDO SIN FILAS DE ESPERA**: operativos fluidos, prohibido crear colas de camiones.
  - **7.2.1 ESCUDO AUTOBUSES**: verificacion solo en terminales/instalaciones, con pasajeros abajo, sin interferir.
- **APENDICE A — TOLERANCIAS DE CORRALON (OOS)** [valores transcritos por asesor, INYECTAR como chunk curado
  si pdfminer no extrae la tabla]:
  - Frenos: OOS si defectuosos >= 20% del total. 4-10 frenos -> 2; 12-20 -> 3-4; >22 -> total*0.20 redondeo arriba.
    Freno en limite exacto de ajuste NO cuenta como defectuoso.
  - Carrera varilla empuje (pushrod) camaras abrazadera estandar: Tipo12=34.93mm(1-3/8"); Tipo16/20/24=44.45mm(1-3/4");
    Tipo30=50.80mm(2"); Tipo36=57.15mm(2-1/4"). Long stroke: T20(2.5")=50.80; T20(3")=63.50; T24(3")=63.50; T30=63.50.
    DD-3 T30 (d=206mm)=57.15mm(2-1/4").
  - Balatas adheridas: falla si <3.2mm(1/8") tambor o <1.6mm(1/16") disco. Remachadas: <4.8mm(3/16") o <1.6mm sobre remache.
    Grasa/aceite: esmerilados, fisuras >1.6mm ancho o >38.1mm largo. Manchas antiguas sin fuga NO son corralon.
  - Llantas traseras (carga): dibujo no menor a 1.6mm(1/16") en 3 puntos. Direccionales delanteras: prohibido renovadas
    (lisa o <3.2mm).
  - Holgura volante: motor encendido, volante 40.6cm(16") juego <=50mm(2") hidraulico.
  - Perdida presion aire: motor encendido frenos a fondo, caida max 20 KPa (3 psi)/min.
  - Suspension muelles: OOS si grieta cruza lado-a-lado o >3/4 de la longitud.

═══════════════════════════════════════════════════════════════════
## NOM-087-SCT-2-2017 — Tiempos de conduccion y pausas
═══════════════════════════════════════════════════════════════════
- 1 obligatoriedad total autotransporte federal + auxiliares + privado en caminos federales
- 2 supletoriedad Regl. Transito Federal, RAF, NOM-012
- 3.1 bitacora (Art.83 Regl. Transito Federal + Num.4.2 NOM-012)
- **3.4 ESCUDO EXCEPCIONES TEMPORALES**: prolongar conduccion/reducir descanso ante percances, averias,
  perturbacion del servicio u otras circunstancias documentables + urgencias de interes publico.
- 3.5 otras actividades auxiliares (carga/descarga, asistencia pasaje, mantenimiento, tramites, combustible)
- 3.6 pausa
- Limites de conduccion:
  - 4.1 (a,b) pausa 30 min por cada 5 h continuas, distribuible en 5.5 h
  - 4.2 prohibicion de acumular pausas
  - 4.3 portacion personal e intransferible de bitacora
  - 4.4 tacografo/apps permitidos
  - **4.5 (a,b,c) SEGUNDO CONDUCTOR + EXCEPCION PASAJE**: 2o conductor en pasaje/turismo si ruta > 9 h;
    excepcion: servicios directos 5-7 h pueden omitir pausa 30 min si luego hay descanso >= 4 h continuas.
  - 4.6 (a) carga: rutas hasta 14 h de conduccion exigen pausa/descanso >= 8 h continuas
  - **4.7 LIMITE DIARIO**: conduccion acumulada en 24 h NO puede exceder 14 h.
- 6.1/7.1 vigilancia SICT + Guardia Nacional
- PEC/bitacora:
  - **8.2.1 ESCUDO NULIDAD POR DATOS OBLIGATORIOS — lista CERRADA de 10 puntos**:
    I razon social/domicilio permisionario; II tipo servicio/modalidad; III marca/modelo/placas;
    IV fecha; V nombre conductor; VI numero/vigencia licencia federal; VII origen/destino/ruta;
    VIII desglose horas (a salida/llegada, b conduciendo, c paradas no programadas, d fuera de servicio, e descanso);
    IX casos de excepcion; X firmas conductor y permisionario.
    Blindaje: exigir datos/bitacoras fuera de esta lista = acto de molestia ILEGAL.
  - 8.3.2 inspeccion vial solo verifica: portacion, los 10 puntos, no exceder 14 h/24h, pausas 30 min, descanso 8 h
  - 8.3.2.1/.2 replican 2o conductor y omision de pausa 5-7 h
  - **8.5 ESCUDO FORMATO/CONSERVACION**: bitacora impresa o electronica; conservar registros >= 2 anos.

═══════════════════════════════════════════════════════════════════
## ESCUDOS LEGALES (resumen para marcado tipo "guard" — alto valor B2B)
═══════════════════════════════════════════════════════════════════
Estos son los chunks que MAS valor dan al transportista y deben priorizarse en recuperacion
(analogo a como `router/aeropuerto.py` prioriza las columnas del amparo Uber):
1. NOM-068 6.2  — boleta NULA si la falla mecanica se describe en terminos genericos.
2. NOM-068 4.4.2/4.4.3 — desenganche autorizado (no inmoviliza toda la combinacion).
3. NOM-068 7.2.1 / NOM-012 10.4 — autobuses SOLO se verifican en terminal, no en carretera.
4. NOM-068 5.3.1 II/IV — exencion 2-4 anos vehiculos nuevos.
5. NOM-014 7.5 — defensas traseras NO se verifican en transito (infraccion en carretera = ilegal).
6. NOM-015 7.6 — caja cerrada no se abre salvo dano visible.
7. NOM-015 7.7 — reapretar/adicionar amarres en sitio SIN sancion.
8. NOM-087 8.2.1 — lista cerrada de 10 datos de bitacora; exigir mas = ilegal.
9. NOM-087 3.4 — excepciones temporales documentables.
