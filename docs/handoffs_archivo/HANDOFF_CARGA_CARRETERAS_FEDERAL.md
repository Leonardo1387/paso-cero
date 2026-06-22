# HANDOFF — Carga reglamento CARRETERAS-FEDERAL (2ª colección real) — DONE

Fecha: 14-jun-2026. Estado: CARGA COMPLETA Y VERIFICADA. **Si ya leíste esto, NO re-derives.**

## QUÉ SE HIZO
Se cargó el 2º reglamento real (Reglamento de Tránsito en Carreteras y Puentes de
Jurisdicción Federal, DOF 22-nov-2012, Calderón) como colección `CARRETERAS-FEDERAL`,
aislada de CDMX. Es la PRIMERA carga real multi-ciudad por el pipeline (antes solo CDMX
+ corpus sintético en probes).

## RESULTADO (verificado, $0)
- Índice: `07-index/CARRETERAS-FEDERAL/` → faiss_index.bin (669 vectores, dim 384) +
  metadata.json (669 chunks) + index_info.json.
- Aislamiento: metadata SOLO contiene ciudad `CARRETERAS-FEDERAL` (Counter = {CARRETERAS-FEDERAL: 669}).
- CDMX INTACTO byte-idéntico: faiss md5=904400446464818997532a2a597a7b7c,
  metadata md5=385e09a7b25d6aac9a53037505368c49 (antes y después de la corrida).
- `router.ciudades.ciudades_disponibles()` → ['CDMX', 'CARRETERAS-FEDERAL'] (selector UI ya las ofrece).
- Integridad del PDF: 264 KB, 53 páginas, 191,076 chars. Texto íntegro de Art.1 →
  ARTÍCULOS TRANSITORIOS PRIMERO–SÉPTIMO → firma Calderón/García Luna/Pérez-Jácome.
  (Usuario confirmó inicio y fin verbatim. El "0 KB / 200kb" que vio era el archivo
  fantasma :Zone.Identifier de Windows — Mark of the Web ZoneId=3, inofensivo, ya borrado.)

## DETALLE DE INGESTA — IMPORTANTE PARA LA PRÓXIMA CIUDAD
El fix Modelo B (commit 5ffd13e) SOLO aisló la Fase 7 (índice final por carpeta dedicada
vía paths_ciudad). Las fases 2–6 usan carpetas intermedias COMPARTIDAS y el pipeline
ESTAMPA el `--ciudad` que le pases sobre TODO PDF presente en 01-ocr/input/, ignorando
su origen real (pipeline.py:392 y :1378). Fase 5 borra chunks viejos (líneas 1359-1360)
pero Fase 3 consolida TODOS los JSON de 01-ocr/output/extracted/ (línea 1145).

=> RIESGO: si dejas 2+ PDFs en input/ y corres `--ciudad X`, TODOS entran etiquetados
como X (contaminación cruzada dentro de la colección nueva). El índice de la otra ciudad
en 07-index/ NO se daña (Fase 7 escribe en carpeta propia), pero la colección nueva nace envenenada.

### PROCEDIMIENTO SEGURO PARA CARGAR UNA CIUDAD (receta probada, $0)
1. `git add -A && git commit -m "snapshot pre-carga <CIUDAD>"` (red de seguridad).
2. md5sum del índice de las otras ciudades (baseline para probar que no se tocan).
3. Dejar en 01-ocr/input/ SOLO el PDF de la ciudad nueva. Mover los demás a un holding temporal.
4. Limpiar scratch intermedio:
   `rm -f 01-ocr/output/extracted/*.json 02-consolidate/output/clean/*/* \
          03-clean-normalize/output/normalized/*/* 04-chunk-enrich/output/chunks/*.json \
          04-chunk-enrich/metadata/* 05-quality-gates/output/validated/*`
5. Verificar Ollama vivo: `curl -s http://localhost:11434/api/tags`. El pipeline busca
   `llama3.2:latest` por DEFAULT pero en disco está `llama3.2:3b` → pasar
   `LLM_LOCAL_MODEL=llama3.2:3b`. (Si Ollama está caído solo degrada el enriquecimiento, no rompe.)
6. `LLM_LOCAL_MODEL=llama3.2:3b python pipeline.py --ciudad <CIUDAD>` (todo el pipeline es
   $0: Ollama local + embeddings paraphrase-multilingual cacheados. NINGUNA API pagada).
7. Verificar: metadata SOLO la ciudad nueva (Counter), índices viejos byte-idénticos (md5),
   ciudades_disponibles() los lista, primeros/últimos chars del JSON extraído = doc correcto.
8. Devolver los PDFs del holding a input/. Commit de cierre.

## PENDIENTE DE PRODUCTO (curado fino de CARRETERAS-FEDERAL) — NO bloquea la carga
La colección recupera ya, pero le faltan los JSON de curado del router que CDMX sí tiene
(catalogo_articulos.json, lexico_coloquial.json, mapa_reglamento.json, reglas_caso.json en
07-index/CARRETERAS-FEDERAL/). Sin ellos el router degrada a estructura vacía segura (no
crashea). En particular, la regla coloquial "Guardia Nacional/SICT/Policía Federal →
artículos" debe escribirse en 07-index/CARRETERAS-FEDERAL/lexico_coloquial.json CON
evidencia_verbatim real contra el texto YA indexado (que ahora sí existe). Ese es el
ÚLTIMO paso del curado, no el primero — antes era imposible porque no había corpus anclado.

## DIAGNÓSTICO OBSOLETO
DIAGNOSTICO_dos_modelos_disco.md describía el problema ANTES del fix. La Opción 1 que
recomendaba YA se aplicó (commit 5ffd13e: pipeline.py:1656 escribe por paths_ciudad,
app.py:87 pasa ciudad al router, app.py:294 lista por ciudades_disponibles). Marcado RESUELTO.
