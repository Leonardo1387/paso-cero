# NOTA CRÍTICA — FAISS/CHUNKS ROTOS EN TODOS LOS CEREBROS (2026-07-29)

> Registrada durante PASO 1 (HANDOFF #73) por observación del usuario + diagnóstico
> automático de los índices vigentes. $0, read-only. NO se tocó ningún índice.

## EL PROBLEMA (confirmado con evidencia, no es sospecha)

El usuario reportó que "el FAISS está completamente roto, los chunks se cortan, hay
ruido". Se corroboró midiendo los metadata.json de los índices actuales:

### FISCAL-SAT — 13,037 chunks
- **6,257 chunks (48%) terminan a media frase** (sin puntuación de cierre).
  Ej: "...realicen los actos o actividades siguientes: Párrafo reformado DOF 30-12-1980"
- 1,916 chunks contienen ruido de header "CÁMARA DE DIPUTADOS" / "Secretaría de
  Servicios Parlamentarios".
- 392 chunks basura <120 chars (puros "Artículo X (Se deroga)").
- Pies de página del PDF incrustados en el cuerpo del chunk: "1 de 128", "1 de 457".

### LABORAL — 4,604 chunks
- **2,907 chunks (63%) terminan a media frase.**
- 1,097 chunks con ruido de header CÁMARA.
- 120 chunks basura <120 chars.

Esto degrada embeddings (vectores de fragmentos sin sentido semántico completo),
recuperación (BM25 y vector matchean ruido/pies de página) y generación (Sonnet cita
fragmentos truncados). Es la causa raíz de recuperación de baja calidad.

## LA REGLA (a partir de ahora, para TODO cerebro que se diseñe)

Ningún cerebro (rama FAISS) se da por bueno sin ejecutar el **proceso PASO CERO completo**
sobre su corpus — en particular Fases 4 (limpieza/normalización) y 5 (chunking +
enriquecimiento) del AGENTS.md — ANTES de generar el índice (Fase 7). En concreto el
chunker debe:
  1. Dropear chunks basura (<120 chars tipo header "CÁMARA DE DIPUTADOS", "Se deroga" sueltos).
  2. Eliminar pies de página del PDF ("N de M") y sellos repetidos del cuerpo.
  3. Respetar fronteras semánticas (dividir por artículo/fracción/párrafo, NO a N caracteres
     ciegos que parten frases a la mitad).
  4. Etiquetar transitorios (tipo=transitorio) y derogados por separado.
  5. Inyectar contexto global en cada chunk: nombre_ley completo + jerarquía
     (Título>Capítulo>Artículo) + fecha DOF + rama (Fases 5.3 y 5.4, Contextual RAG).

Esto es lo que PASO 2a del HANDOFF #73 ya contempla para FISCAL (pipeline.py fase 5);
la nota EXTIENDE esa exigencia a TODOS los cerebros (los ~15 índices existentes bajo
07-index/ y los nuevos COMEX/FISCAL reindexados), no solo al FISCAL.

## ALCANCE — índices existentes con probable mismo defecto (auditar antes de confiar)
07-index/: DERECHOS-CIUDADANOS, GUADALAJARA(-MUNICIPAL), ZAPOPAN(-MUNICIPAL),
CARRETERAS-FEDERAL(-AEROPUERTO/-B2B), CONSUMIDOR, MONTERREY, CUERNAVACA, CONSTITUCION,
FISCAL-SAT, LABORAL, embeddings. Todos comparten el mismo chunker → mismo defecto probable.

## GASTA?
Auditar (leer metadata.json) = $0. ARREGLAR = reescribir chunker (pipeline.py fase 5) = $0.
RE-GENERAR embeddings de cada cerebro = GASTA → pedir OK explícito por cerebro, con harness
verde antes (Guardián de no-regresión).
