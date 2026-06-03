import time, os, sys
from dotenv import load_dotenv
load_dotenv()

query = 'no tengo licencia, mis placas son de fuera y me paro un policia'

print('='*70)
print('QUERY:', query)
print('='*70)

t_start = time.time()
import search as s
t_load = time.time()
print(f'[LOAD] search.py en {t_load - t_start:.2f}s\n')

# Paso 1: busqueda + loop agentico
t_search = time.time()
resultados, meta_loop = s.buscar_con_evaluacion(query, top_k=12, filtro_ciudad='CDMX', verbose=True)
t_search_end = time.time()

print(f'\n[RETRIEVAL] {len(resultados)} chunks recuperados en {t_search_end - t_search:.2f}s')
print(f'[META_LOOP] suficiente={meta_loop.get("suficiente")} | iteraciones={meta_loop.get("iteraciones")} | metodo={meta_loop.get("metodo_eval")}')
print(f'[META_LOOP] razon={str(meta_loop.get("razon","N/A"))[:120]}')

# Chunks recuperados
print('\n--- CHUNKS RECUPERADOS (top 5) ---')
for i, ch in enumerate(resultados[:5]):
    art = ch.get('articulo','?')
    score = ch.get('score', ch.get('rrf_score', 0))
    try:
        score_f = float(score)
        score_str = f'{score_f:.4f}'
    except:
        score_str = str(score)
    titulo = str(ch.get('titulo',''))[:60]
    print(f'  [{i+1}] art={art} score={score_str} | {titulo}')
if len(resultados) > 5:
    print(f'  ... y {len(resultados)-5} mas')

# Paso 2: generacion con Sonnet
print('\n[GEN] Generando respuesta con Claude Sonnet...')
t_gen = time.time()
respuesta, uso = s.generar_respuesta(query, resultados, meta_loop=meta_loop)
t_gen_end = time.time()

t_total = t_gen_end - t_start
t_gen_elapsed = t_gen_end - t_gen

print(f'[GEN] Generacion completada en {t_gen_elapsed:.2f}s')
print()
print('='*70)
print('RESPUESTA DEL ABOGADO VIAL:')
print('='*70)
print(respuesta)
print()
print('='*70)
print('ESTADISTICAS DE COSTO Y TIEMPO:')
print('='*70)
print(f'  Tiempo de carga       : {t_load - t_start:.2f}s')
print(f'  Tiempo de retrieval   : {t_search_end - t_search:.2f}s')
print(f'  Tiempo de generacion  : {t_gen_elapsed:.2f}s')
print(f'  TIEMPO TOTAL WALL     : {t_total:.2f}s')
print()
if uso:
    print('  TOKENS / COSTO:')
    for k, v in uso.items():
        print(f'    {k}: {v}')
