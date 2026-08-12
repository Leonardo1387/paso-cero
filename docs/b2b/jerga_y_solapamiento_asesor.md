# JERGA POR NOM + SOLAPAMIENTO NORMATIVO — fuente curada por asesor (B2B)

> Aportado por Leon (HANDOFF #54->#55). Sirve como capa de ENRIQUECIMIENTO de
> recuperacion (tags_contextuales / lexico), NO como trigger de gate. Ver analisis
> en HANDOFF_2026-07-08_55.md seccion "ANALISIS: jerga y silo-vectores".
> Grep-verificar cada termino formal contra fuente_norm.txt antes de inyectarlo.

## Tabla jerga -> NOM (concepto central + triggers formales + coloquial)

### NOM-087-SCT-2-2017 — Tiempos de conduccion y descanso
- Formales: bitacora, horas de manejo, pausa, descanso, fatiga, 14 horas, 30 minutos.
- Coloquial: la libreta, el papel de las horas, el libro de viaje, horas al volante,
  echarme un coyotito, tirar la hueva, el break, el pestañazo, la manejada corrida,
  horas colgadas, la tarjetita (tacografo).

### NOM-014-SCT-2-2021 — Defensas traseras
- Formales: defensa trasera, estribo, parachoques trasero, anti-empotramiento, placa de la defensa.
- Coloquial: el parachoques de atras, el fierro de atras, el tumba-burros trasero, el escalon
  de atras, la barra de fierro trasera, la plaquita de la defensa, el sello metalico, el bumper.

### NOM-015-SCT-2-2022 — Estiba y sujecion de carga
- Formales: sujecion, estiba, amarre, rachet, correas sinteticas, constancia de sujecion, bandas flojas.
- Coloquial: amarrado, estibado, cinchos, bandas, mecates, eslingas, cadenas, matraca, los raches,
  banda colgada, banda floja, el papel de amarre del cliente, caja sellada, los candados, los sellos.

### NOM-012-SCT-2-2017 — Pesos y dimensiones
- Formales: bascula, pesaje, peso bruto, exceso de dimensiones, largo maximo, ancho, alto,
  madrina/gondola, conectividad, T3-S2-R4.
- Coloquial: la romana, las pesas de la federal, las toneladas, me pase de largo, el copete,
  el tumba-viento, el aleron, galibo, puentazo, el mosquito, madrina, nodriza, permiso de ruta,
  permiso de conectividad, el full, el doble semi, sencillo, rabon, torton, el dolly, el convertidor.

### NOM-068-SCT-2-2014 — Condiciones fisico-mecanicas
- Formales: balatas, frenos, fuga de aire, direccion hidraulica, muelles, amortiguador,
  parabrisas estrellado, holgura, juego de volante.
- Coloquial: las pastas, las zapatas, los forros, tirando aire, el chiflido, silbido de manguera,
  el pedal duro, volante guango, direccion dura, tirando aceite, hojas de muelle, muelle quebrado,
  suspension caida, bolsa de aire ponchada, vidrio rajado/astillado, grieta en el parabrisas,
  juego de ruedas, rueda bailando, balero flojo.

## SOLAPAMIENTO NORMATIVO (por que NO aislar por una sola NOM)

El informe del asesor advierte del "silo vectores": un RAG con enrutamiento rigido a UNA NOM
crea brechas de defensa legal, porque las NOM estan interconectadas. Casos:

1. **Carga (NOM-015) vs. estructura (NOM-068)**: "amarres flojos" o "daño en lona" no solo es
   NOM-015; la NOM-068 (Cap. LXI) sanciona puntos de sujecion agrietados/rotos y da limites de
   gravedad fisica de la plataforma. Aislar en NOM-015 pierde esa defensa.
2. **Ejes retractiles (NOM-012 peso) vs. seguridad fisica (NOM-068)**: la legalidad del peso es
   NOM-012, pero los criterios fisicos de operacion del eje ajustable (pasadores de bloqueo) son
   NOM-068. En una bascula, validar peso sin la NOM-068 omite si la detencion fisica era ilegal.
3. **Defensa trasera (NOM-014) vs. Fuera de Servicio (NOM-068)**: NOM-014 tiene el escudo "no se
   verifica en transito" (7.5), pero si un oficial manda al corralon por defensa golpeada, la
   defensa contra el OOS esta en NOM-068 (solo se retira si la porcion rota sobresale peligrosa).

**IMPLICACION DE DISEÑO (ya resuelta en este proyecto)**: la coleccion `CARRETERAS-FEDERAL-B2B`
es UNA sola FAISS+BM25 con las 5 NOMs + SICT juntas, y el gate es SOLO de entitlement (es_b2b),
sin routing por-NOM. Por lo tanto cada consulta federal de un cliente B2B recupera a lo largo de
TODAS las NOMs simultaneamente -> el solapamiento se resuelve por diseño (no hay silo). La jerga
es capa de RECALL (recuperar el chunk correcto pese al vocabulario de chofer), NO un enrutador.
