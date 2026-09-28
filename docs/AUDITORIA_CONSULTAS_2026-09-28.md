# AUDITORÍA DE CONSULTAS 2026-09-28 — 17 consultas (5 ramas escudo + CONSTITUCION)
Fecha análisis: 2026-09-28. Fuentes: Supabase consultas_log (17 filas 19:07-19:22 UTC) cruzadas
contra 07-index/*/metadata.json (verificación $0, sin llamadas LLM).

## VEREDICTO GENERAL
De 17 consultas: 10 respondidas con fundamento sólido, 7 declararon "el reglamento indexado
no contiene ese dato" — y de esas 7, en **5 la respuesta SÍ estaba en el corpus**.
El problema dominante NO es falta de documentos: es RETRIEVAL (la búsqueda no los trajo).
Señal clave: las 17 consultas tienen `iteraciones: 1` — el bucle agéntico NUNCA reintentó,
ni siquiera cuando el evaluador de suficiencia detectó vacío. Eso es el bug #1 a atacar.

## A. RESPUESTA ESTABA EN EL CORPUS PERO NO LA ENCONTRÓ (falsos negativos)
1. [CORPORATIVO] Fusión farmacéutica / umbrales COFECE
   → LFCE Art. 86 SÍ indexado (30 chunks con umbrales de notificación; verificado verbatim:
   "Las siguientes concentraciones deberán ser autorizadas por la Comisión...").
   → LFPI (930 chunks) también está para transmisión de patentes/marcas.
   FALLO: retriever no conectó "parámetros económicos... notificación obligatoria" con art 86 LFCE.
2. [CORPORATIVO] Conciliación concursal / suspensión de ejecución de pagarés
   → Ley_de_Concursos_Mercantiles SÍ indexada (782 chunks): art 37 fracc II "suspensión de todo
   procedimiento de ejecución" verificado; arts 64-65 con "suspensión" (13 hits).
   FALLO: la respuesta pidió "consultar arts 65-87 de la LCM" que ESTÁN en el índice.
3. [CORPORATIVO] y [COMEX] SA + fondo extranjero / series con veto
   → LGSM arts 221, 227, 228 (transformación) SÍ indexados; LMV 1561 chunks presente.
   FALLO: retriever trajo solo material bursátil/capital variable, no LGSM transformación.
4. [FISCAL-SAT] CSD restringido por EFOS / ficha 41/CFF
   → RMF con "41/CFF" SÍ indexada (17 hits verificados); la respuesta de hecho citó la regla
   2.2.4 y la ficha 41/CFF pero declaró "no detalla requisitos documentales" — el Anexo 2
   completo no está como documento propio (ver C.2), aunque fichas clave sí aparecen en RMF.
5. [COMEX] Carta Porte multimodal (marítimo→ferro→auto)
   → RMF_2026 reglas 2.7.7.x SÍ indexadas (42 hits) + Anexo 20 (99 hits) + instructivos.
   La respuesta dijo "instructivos marítimo/ferroviario indexados parcialmente, sin momentos
   de emisión ni sanciones" — parcialmente cierto: los momentos de emisión están en 2.7.7.1.x;
   la TABLA DE SANCIONES de carta porte (arts 89/90 LFD + IVA/ISR multas) es hueco real.
   Además "carta porte marítimo" literal: 0 hits en COMEX (ver C.3).

## B. RESPUESTAS CORRECTAS Y BIEN FUNDAMENTADAS (10)
- CONSUMIDOR vicios ocultos/cláusula abusiva (LFPC 85 + CCF) ✓
- CONSUMIDOR incendio por producto defectuoso (CCF 2107/2145/2147) ✓
- LABORAL NOM-035 + despido (NOM-035 4.7, LFT 684, LSS 58) ✓
- LABORAL embarazo/discriminación (LFT 133-XV, 857-III) ✓ — nota: monto de multa patronal no
  lo trajo; los arts 992+ de multas SÍ están indexados (89 hits "multa") → retrieval parcial.
- LABORAL responsabilidad solidaria REPSE (LFT 14 + juris 2a./J. 94/2023) ✓ — "plazos del
  procedimiento IMSS/INFONAVIT" es hueco real (ver C.4).
- FISCAL-SAT digitales extranjeros (LIVA 18-D) ✓
- FISCAL-SAT híbridos/bebidas: citó bien lo indexado y confesó el hueco real del RLISR obsequios
  (verificado: "obsequio" solo 3 hits, ninguno en RLISR; RLISR arts 132/135 hablan de
  regalo/promoción pero el retriever no los trajo → mitad falso negativo, mitad hueco).
- COMEX etiquetado NOM-051 depósito fiscal (LA 25, LIEPS 17-III, Anexo 26) ✓ excelente.
- COMEX verificación de origen T-MEC (cap 5, arts 5.10/5.11) ✓ — hueco real: procedimiento de
  liquidación de cuotas compensatorias/aranceles omitidos (ver C.5).
- CONSTITUCION: la misma pregunta de vicios ocultos devolvió "no contiene el dato" — CORRECTO
  (CPEUM no regula vicios ocultos); buen comportamiento del guardrail de alcance.

## C. HUECOS REALES DE CORPUS (qué SÍ falta integrar a FAISS por rama)
1. CONSUMIDOR: nada crítico. (CCF+LFPC cubrieron; el % de retención por cancelación de
   servicios profesionales no existe como número en la ley — la respuesta correcta era la que dio.)
2. FISCAL-SAT: Anexo 2 de la RMF (fichas de trámite completas, esp. 41/CFF, 5/CFF, 33/CFF)
   como documento propio; RLISR completo está (699 chunks) pero el chunking no expone bien
   "obsequios/regalos/promociones" (arts 132/135) → revisar enriquecimiento, no re-indexar.
3. COMEX: Instructivo de llenado Carta Porte MARÍTIMO y FERROVIARIO (0 hits "carta porte
   marítimo"); tabla de sanciones/infracciones de carta porte (LFD arts 89-90 y 184 CFF aplicable).
4. LABORAL: Reglamento de la LFT (no está entre los 18 docs) — plazos y procedimiento de
   cobro IMSS/INFONAVIT a patrones solidarios; Reglamento de la LSS; Ley INFONAVIT completa.
5. COMEX/CORPORATIVO: procedimiento de determinación y liquidación de contribuciones omitidas
   post-verificación de origen (PAMA/crédito fiscal aduanero) — cubrir con RCFF arts 185+ o
   apéndice en COMEX.
6. CORPORATIVO: nada estructural — LGSM/LCM/LFCE/LMV/LFPI están completas. El fallo fue 100%
   retrieval. Prioridad aquí: arreglar búsqueda, NO agregar docs.

## D. ACCIONES RECOMENDADAS (orden de impacto)
1. [BUG] Investigar por qué iteraciones=1 SIEMPRE: el evaluador de suficiencia (Haiku) detectó
   vacío ("no contiene el dato") y aún así no disparó retry del bucle agéntico. Revisar
   search.py buscar_con_evaluacion() — sospecha: las respuestas "no indexado" se generan cuando
   el evaluador pasa el contexto como suficiente-o-bloqueado sin segundo intento.
2. [RETRIEVAL] Queries largas multi-ley (estilo "caso práctico") pierden al retriever:
   5 falsos negativos fueron preguntas de 40-60 palabras con 2-3 leyes pedidas explícitamente.
   Evaluar: descomposición de query por ley pedida (la pregunta ya NOMBRA los ordenamientos)
   y búsqueda por cada uno, o boost por mención de documento en el query.
3. [CORPUS] Integrar lo listado en C (orden: LABORAL RLFT+LINFONAVIT > COMEX instructivos
   carta porte marítimo/ferro + sanciones > FISCAL Anexo 2 RMF). Usar APPEND incremental
   + backup (NUNCA rebuild: fases 5/7 borran rama). Pedir OK antes (gasta embeddings).
4. [GUARDRAIL BIEN] El "no contiene el dato" honesto funciona — pero debe ir acompañado del
   retry agéntico antes de rendirse (punto 1).

## EVIDENCIA (comandos reproducibles, $0)
- Logs: GET /rest/v1/consultas_log?ts=gte.2026-09-28T19:00:00 (17 filas) → /tmp/logs_28sep_full.json
- Corpus: 07-index/{rama}/metadata.json escaneados con grep de términos clave (python, sin LLM).
  Verbatim LFCE-86 y LCM-37-II citados arriba. Índices FAISS presentes en las 6 ramas
  (CORPORATIVO 18MB, FISCAL 32MB, COMEX 32MB, LABORAL 10MB, CONSUMIDOR 6.9MB, CONSTITUCION 1.7MB).
