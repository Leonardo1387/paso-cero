# HANDOFF — cargar_indice() por-ciudad (4 cambios quirurgicos en search.py)

Fecha: jun 2026. Objetivo: que el cerebro lea el indice FAISS de la CIUDAD que pidio
el usuario, no siempre el de CDMX. Ultimo tramo de tuberia que vuelve real el
"agregar ciudad = soltar archivos, CERO codigo". 100% retrocompatible con CDMX.

═══════════════════════════════════════════════════════════════
## REGLA DE HANDOFF (LEER PRIMERO — ahorra credito)
═══════════════════════════════════════════════════════════════
1. Este archivo permite arrancar una sesion DESDE CERO sin re-derivar nada.
2. NO re-auditar ni re-leer los cambios YA marcados DONE abajo. Estan verificados
   (lint OK + AST OK). Re-revisarlos quema credito de Opus sin agregar valor.
3. Continuar SOLO con el siguiente cambio marcado PENDIENTE.
4. Aplicar codigo = $0. Solo evals/Sonnet/Haiku cuestan. NO correr evals pagados.
5. Al terminar cada cambio: marcar DONE aqui + verificar AST OK ($0). Nada mas.
6. Cuando los 4 esten DONE: correr la suite $0 del final UNA vez y cerrar.

═══════════════════════════════════════════════════════════════
## EL DIFF (4 cambios, todos en search.py) — fuente de verdad
═══════════════════════════════════════════════════════════════
CAMBIO 1 [DONE] — cargar_indice() acepta `ciudad=""` y resuelve la ruta por-ciudad
  via router.ciudades.paths_ciudad(ciudad)["index_dir"]. CDMX -> 07-index/embeddings/
  (legacy, identico a antes). Otra ciudad -> 07-index/<CIUDAD>/. Fallback a INDEX_DIR
  si el resolver fallara. Verificado: lint OK + AST OK.

CAMBIO 2 [DONE] — L~1880 dentro de buscar(): cargar_indice(filtro_ciudad).
  Verificado: lint OK + AST OK.

CAMBIO 3 [DONE] — L~2611 dentro de buscar_con_evaluacion(): cargar_indice(filtro_ciudad).
  Verificado: lint OK + AST OK.

CAMBIO 4 [DONE] — L~3417 dentro de generar_respuesta() self-check: cargar_indice(_ciudad).
  Verificado: lint OK + AST OK.

## ESTADO: LOS 4 CAMBIOS DONE + SUITE $0 VERDE (jun 14 2026)
  AST OK | IMPORTS OK | E2E multiciudad OK | contaminacion SIN CONTAMINACION |
  cache SIN CONTAMINACION | regresion grounded 5/5 | regresion presupuesto 6/6.
  CDMX intacto (resuelve a 07-index/embeddings/). Bloque CERRADO — no re-revisar.

NOTA: los numeros de linea se corren al editar. Anclar por el TEXTO, no por la linea.

═══════════════════════════════════════════════════════════════
## POR QUE ES SEGURO (no re-derivar)
═══════════════════════════════════════════════════════════════
- RETROCOMPAT: paths_ciudad("")["index_dir"] == 07-index/embeddings/ (verificado en
  router/ciudades.py L94-106). CDMX no se entera, cero migracion.
- El filtro en memoria por "ciudad" sigue intacto (defensa en profundidad / RBAC).
- Parametro opcional (ciudad=""): cualquier llamada vieja sin arg sigue funcionando.
- No toca busqueda, RRF, reranker ni generacion. Solo el ORIGEN del indice.

## RIESGOS CONOCIDOS (NO ampliar alcance sin aprobacion)
- Cada ciudad nueva necesita SUS 3 archivos en 07-index/<CIUDAD>/: faiss_index.bin +
  metadata.json + index_info.json (no solo metadata.json).
- sys.exit(1) si falta un archivo: se deja IGUAL que hoy. Hardening (raise en vez de
  sys.exit, para que solo falle ESA request y no tire el server) = aprobacion aparte,
  se hara al integrar la 2a ciudad real. NO incluir ahora.
- Sin cache de indice (lee disco por request): comportamiento existente, no se toca.

═══════════════════════════════════════════════════════════════
## VERIFICACION $0 FINAL (correr UNA vez cuando los 4 esten DONE)
═══════════════════════════════════════════════════════════════
cd /home/leoncio13_/code/paso-cero && source venv/bin/activate
python -c "import ast; ast.parse(open('search.py').read()); print('AST OK')"
python -c "import search, app, api, cache_db; from router import \
  verificador_grounding, verificador_caso, retriever_router, ciudades; print('IMPORTS OK')"
python tests/_probe_bloque_e2e_multiciudad.py    | grep RESULTADO  # OK [PASO 8 ...]
python tests/_probe_multiciudad_contaminacion.py | grep RESULTADO  # SIN CONTAMINACION
python tests/_probe_cache_multiciudad.py         | grep RESULTADO  # SIN CONTAMINACION
python tests/_probe_bloque2_e2e.py        | grep -c grounded=True  # 5
python tests/_probe_bloque3_presupuesto.py| grep -c SOBREVIVE      # 6
