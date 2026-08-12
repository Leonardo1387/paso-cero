# HANDOFF_FIX_GLOBAL_2026-08-08_25 — EJECUTAR: la traducción Haiku envenena el retrieval de tesis. Fix de 1 línea, $0.

> Para retomar: sesión NUEVA y di **"lee HANDOFF_FIX_GLOBAL_2026-08-08_25"**.
> Autocontenido. Sucede a HANDOFF_FIX_GLOBAL_2026-08-08_24 (que apuntaba a reindexar
> jerarquía FISCAL). **ESTE HANDOFF INVALIDA LA PREMISA DEL 24 para el caso real de tesis:**
> la evidencia (abajo, verbatim, con API key) prueba que el retrieval base NO es el cuello —
> el cuello es que alimentamos el retrieval de JURISPRUDENCIA con la query TRADUCIDA por Haiku,
> que desvía el match hacia tesis de otro tema. Reindexar NO lo habría arreglado.
> NUMERACIÓN: contador temático (…22 → 23 → 24 → **este 25**).
> Este handoff es de EJECUCIÓN PURA: 1 edit, su prueba de alcance $0, y verificación. NO requiere
> re-diagnóstico: la causa raíz ya está probada. Solo ejecutar TAREA 1.

---

## 0. REGLAS DE LA CASA (leer sí o sí)
- **$0 primero (AGENTS.md §3):** editar archivos NO gasta. Retrieval con `api_key=""` = camino
  determinista $0 (NO Haiku/Sonnet). La ÚNICA corrida que gasta es la verificación final con API
  key (~2-3 centavos, 3 queries Haiku) → PIDE OK antes. Sonnet intocable.
- **Prod INTACTO:** NO se reindexa nada. El fix es una edición de FLUJO en `search.py`, no toca
  ningún `faiss_index.bin` ni `metadata.json`. `07-index/FISCAL-SAT/faiss_index.bin` byte-idéntico.
- **Los `M` en `git status`** (search.py/pipeline.py/FISCAL-SAT/metadata.json) son PRE-EXISTENTES
  de semanas (skill "commit minefield"). **NUNCA `git add -A`.** Memoria 99% llena: no guardar ahí.
- **Rutas ABSOLUTAS** para file tools. Nada de heredoc/`;`/paréntesis en shell (blocklist) →
  escribir `.py` y correr `venv/bin/python ruta.py`. Exportar la key en su propio comando.

---

## 1. CAUSA RAÍZ (probada, no de fe)
El usuario probó en Streamlit 6 queries expertas (COMEX×2, FISCAL×4). Síntoma: en las que piden
TESIS/JURISPRUDENCIA, el sistema respondió honestamente "no hay tesis en los fragmentos" o citó
tesis IRRELEVANTES — **pese a que las tesis correctas SÍ están indexadas y SÍ se recuperan bien
con la query cruda.** El sistema NO alucina (groundedness OK) y donde la LEY está indexada responde
correcto (p.ej. PAMA 10 días Art.153 Fr.II; responsabilidad solidaria Art.26 Fr.X). El único
subsistema roto es el retrieval de JURISPRUDENCIA.

**Mecanismo exacto (localizado en código):**
1. `buscar_con_evaluacion` (rama escudo FISCAL/COMEX) traduce la query del usuario con Haiku:
   `search.py` **L3632** `query_juridica_loop = _traducir_query_a_juridico_escudo(query, api_key)`.
2. Esa `query_juridica_loop` (TRADUCIDA) se pasa a `_recuperar_tesis_juris` en **L3763**:
   `_tesis = _recuperar_tesis_juris(filtro_ciudad, query_juridica_loop)`.
3. La traducción está diseñada para lenguaje COLOQUIAL→jurídico (útil en vial: "me pararon los
   tránsitos"). Pero las queries FISCAL/COMEX YA vienen en lenguaje jurídico experto. Traducirlas
   sólo mete ruido y **desplaza el match del índice de tesis hacia otro tema**.
4. El índice `-JURISPRUDENCIA` funciona; la CUOTA_TESIS=2 y el reranker-determinista escudo
   entregan bien las tesis al generador — PERO reciben las tesis EQUIVOCADAS porque la query de
   entrada ya venía desviada.

**Por qué el handoff 24 (reindex jerárquico) NO aplica aquí:** el reindex cambia cómo se indexan
los chunks de LEY (herencia de Sección). No toca el índice de tesis ni la query con que se busca.
El cuello real es la QUERY de entrada al retrieval de tesis, no la indexación. El trabajo del 24
(recall FISCAL-LEY 2/7 en POC) sigue siendo válido como mejora de LEY, pero es ORTOGONAL a esto y
NO es lo que el usuario vio romperse. Prioridad: primero ESTE fix (barato, alto impacto en la demo
de tesis), luego evaluar si el reindex del 24 aún vale.

---

## 2. EVIDENCIA VERBATIM (regla §6 — comando + salida real, con API key, autorizada)
Script: `scripts/_verif_traduccion_vs_cruda.py` (ya existe en el repo, dejado por la sesión 24-b).
Compara, para cada query real, las 2 tesis dentro de CUOTA recuperadas con la query CRUDA vs la
TRADUCIDA por Haiku. Comando:
```
cd /home/leoncio13_/code/paso-cero
export ANTHROPIC_API_KEY=$(grep -E '^ANTHROPIC_API_KEY=' .env | head -1 | cut -d= -f2- | tr -d '"'"' )
venv/bin/python scripts/_verif_traduccion_vs_cruda.py
```
Salida real (recortada a lo esencial):
```
[FISCAL-SAT] embargo precautorio
  QUERY TRADUCIDA : Embargo precautorio de cuentas bancarias en visita domiciliaria: violación...
  TESIS con query CRUDA (path $0, CORRECTAS):
      + 'PR.A.C.CN. J/7 A (11a.)'  SUSPENSIÓN DEFINITIVA EN AMPARO INDIRECTO... ASEGURAMIENTO PRECAUTORIO
      + 'XI.1o.A.T. J/46 (9a.)'    MEDIDA CAUTELAR... EMBARGO PRECAUTORIO DE CUENTAS BANCARIAS
  TESIS con query TRADUCIDA (lo que PRODUCCIÓN usa, IRRELEVANTES):
      + '1a./J. 118/2025 (11a.)'   RESERVA DE DATOS DE LOS CONTRIBUYENTES
      + '2a./J. 54/2022 (11a.)'    AVISO DE INICIO DE LIQUIDACIÓN FISCAL

[FISCAL-SAT] materialidad 69-B
  TESIS con query CRUDA (CORRECTAS):
      + '2a./J. 133/2015 (10a.)'   PRESUNCIÓN DE INEXISTENCIA DE OPERACIONES
      + 'III.7o.A.1 A (11a.)'      LISTADO 69-B... MATERIALIDAD
  TESIS con query TRADUCIDA (PRODUCCIÓN, desviadas):
      + '1a./J. 174/2025 (11a.)'   CANCELACIÓN DEL RFC POR FUSIÓN DE SOCIEDADES
      + 'XXIII.1o.1 A (11a.)'      ACREDITAMIENTO DE OPERACIONES PRESUNTAMENTE INEXISTENTES

[COMEX] cancelación IVA/IEPS Anexo 24
  TESIS con query CRUDA:      PR.A.C.CN. J/24 A (12a.) COMPETENCIA... AMPARO INDIRECTO  (+1 laboral ruido)
  TESIS con query TRADUCIDA:  VII.2o.T.40 L / I.22o.A.9 A  (ambas LABORAL / contencioso genérico — peor)
```
Lectura: en los 3 casos la CRUDA ≥ TRADUCIDA. En FISCAL la CRUDA es claramente correcta y la
TRADUCIDA claramente rota. En COMEX ambas son flojas (ver TAREA 2, cuello secundario COMEX).

Probes $0 de apoyo (mismo repo, sin API key, reproducibles):
- `scripts/_poc_diag_tesis_reales.py` → target-tesis está en top-6 del índice (recuperación OK).
- `scripts/_poc_diag_contenido_tesis.py` → los chunks-tesis traen CUERPO completo (texto
  1375–4605 chars, RUBRO+hechos). No es problema de contenido vacío.
- `scripts/_poc_diag_query_exacta.py` → con la query verbatim del usuario, el path $0 entrega las
  tesis CORRECTAS al generador (2 tesis sobreviven a `_seleccionar_chunks_para_generador`).
- `scripts/_poc_diag_tesis_sobrevive.py` → confirma que las tesis sobreviven CUOTA + reranker.

---

## 3. TAREA 1 — EL FIX (1 edit, $0, gated escudo, VIAL-safe). HAZ ESTO.
**Archivo:** `/home/leoncio13_/code/paso-cero/search.py`  **Línea:** 3763.
**Cambio:** el retrieval de tesis debe usar la query CRUDA del usuario (`query`), NO la traducida.

Edición exacta (patch old→new, único en el archivo):
```
# ANTES (L3762-3763):
        if intento == 1 and not query_dirigida:
            _tesis = _recuperar_tesis_juris(filtro_ciudad, query_juridica_loop)
# DESPUÉS:
        if intento == 1 and not query_dirigida:
            # FIX #25: el retrieval de tesis usa la query CRUDA, no la traducida por
            # Haiku. La traducción coloquial->jurídico (pensada para vial) DESVÍA el match
            # del índice -JURISPRUDENCIA en queries ya-jurídicas (FISCAL/COMEX). Evidencia:
            # HANDOFF_FIX_GLOBAL_2026-08-08_25 §2. Gated: vial no tiene índice -JURISPRUDENCIA
            # -> _recuperar_tesis_juris devuelve [] sea cual sea la query (inerte para vial).
            _tesis = _recuperar_tesis_juris(filtro_ciudad, query)
```
`query` es el parámetro original de `buscar_con_evaluacion` (está en scope en ese punto; se usa
p.ej. en L3822 `_inyectar_celular(query, ...)`). No hay que declarar nada.

**Prueba de alcance VIAL-safe (AGENTS.md §1, $0, obligatoria ANTES de dar por bueno):**
`_recuperar_tesis_juris` (search.py L2478-2494) hace gate por existencia de
`07-index/<RAMA>-JURISPRUDENCIA/faiss_index.bin`. Ramas con índice de tesis (verificado):
`FISCAL-SAT-JURISPRUDENCIA`, `COMEX-JURISPRUDENCIA`. Vial (CDMX, GUADALAJARA, MONTERREY,
CUERNAVACA, CARRETERAS-FEDERAL) NO tienen → la función retorna `[]` independientemente de la query.
Comando de prueba de gate ($0):
```
cd /home/leoncio13_/code/paso-cero
ANTHROPIC_API_KEY="" venv/bin/python -c "import search; print('vial->', len(search._recuperar_tesis_juris('CUERNAVACA','x')), '| fiscal->', len(search._recuperar_tesis_juris('FISCAL-SAT','embargo precautorio cuentas bancarias')))"
```
Esperado: `vial-> 0 | fiscal-> >0`. Eso prueba que el arg de query es irrelevante para vial → el
carril vial es byte-idéntico. No hace falta el harness vial de $0.48.

---

## 4. VERIFICACIÓN DEL FIX (2 pasos)
**(a) $0, obligatorio primero:** el path determinista `api_key=""` YA busca tesis con query cruda
(porque `_traducir_query_a_juridico_escudo` con key vacía devuelve la query tal cual). Por eso los
probes $0 arriba ya muestran el comportamiento CORRECTO. Re-corre para confirmar que el edit no
rompió imports/sintaxis:
```
cd /home/leoncio13_/code/paso-cero
ANTHROPIC_API_KEY="" venv/bin/python scripts/_poc_diag_query_exacta.py
```
Esperado: en las 2 queries FISCAL, "TESIS que ve el generador" lista las tesis de embargo
precautorio y de materialidad/69-B (RUBROs correctos). Si sale eso → el edit está sano.

**(b) Con API key, PIDE OK (gasta ~3-4 centavos):** prueba end-to-end que en producción (con
traducción Haiku ACTIVA para la LEY, pero tesis con query cruda) las tesis correctas llegan.
Re-corre `_verif_traduccion_vs_cruda.py` DESPUÉS del edit NO sirve (compara funciones aisladas);
en su lugar corre el pipeline completo con key y grep de la clave esperada:
```
cd /home/leoncio13_/code/paso-cero
export ANTHROPIC_API_KEY=$(grep -E '^ANTHROPIC_API_KEY=' .env | head -1 | cut -d= -f2- | tr -d '"'"' )
venv/bin/python scripts/_verif_fix25_e2e.py     # (crear: llama buscar_con_evaluacion con key para las 2 FISCAL y verifica tipo=tesis correcta en el set final)
```
Criterio de éxito: el set final de cada query FISCAL contiene la tesis con RUBRO de "embargo
precautorio" / "materialidad 69-B". Pegar salida verbatim en el handoff sucesor (regla §6).

---

## 5. TAREA 2 (cuello SECUNDARIO, COMEX) — solo tras TAREA 1 verde
La query cruda arregla FISCAL limpiamente. En COMEX es sólo parcial: la cruda aún trae 1 tesis
laboral de ruido y la tesis Anexo-24 correcta cae en tesis#4 (fuera de CUOTA_TESIS=2). Evidencia:
`scripts/_poc_diag_tesis_reales.py` (COMEX target 'anexo 24' en tesis#4). Dos palancas $0, probar
con el mismo probe antes de tocar código:
1. **Subir `CUOTA_TESIS`** (search.py L2476) de 2 → 3 o 4, GATED a rama escudo. Riesgo: desplaza
   1-2 chunks de LEY del set final. Medir con harness que la LEY no regrese.
2. **Mejorar el peso BM25 o el pool del índice de tesis** en `_recuperar_tesis_juris` (L2501-2505)
   para que la clave-tema suba. Menos invasivo.
No tocar sin baseline verde (AGENTS.md §4). COMEX-tesis es refinamiento, no bloqueante de la demo
FISCAL.

---

## 6. TAREA 3 (opcional) — registrar y limpiar
- Registrar el fix en `docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md` (regla §5): bug=traducción Haiku
  desvía retrieval de tesis en queries ya-jurídicas; causa=query_juridica_loop alimenta
  `_recuperar_tesis_juris`; fix=usar query cruda (L3763); verificado=§2/§4; transferible=cualquier
  rama con índice -JURISPRUDENCIA (FISCAL, COMEX, y futuras LABORAL/CORPORATIVO).
- Los `scripts/_poc_diag_*.py` y `_verif_*.py` son andamiaje $0; conservar hasta cerrar TAREA 2,
  luego archivar en `tests/_archivo/`.

## 7. SÍNTESIS EN UNA FRASE
La traducción Haiku coloquial→jurídico (correcta para vial) ENVENENA el retrieval de tesis en
queries FISCAL/COMEX ya-jurídicas: alimentar `_recuperar_tesis_juris` con la query CRUDA (search.py
L3763, `query_juridica_loop` → `query`) es el fix — $0, gated escudo, VIAL-safe (vial no tiene
índice -JURISPRUDENCIA → inerte), probado con API key en §2. Reindexar (handoff 24) NO era esto.
