"""
Baseline test — 3 queries diagnostico.
Corre con: python baseline_test.py
"""
import os, json

# Parse .env (strips quotes)
with open('.env') as f:
    for line in f:
        line = line.strip()
        if '=' in line and not line.startswith('#'):
            k, v = line.split('=', 1)
            os.environ[k] = v.strip().strip('"').strip("'")

import search

QUERIES = [
    ('Q1_CELULAR_CARRO',
     '¿Cuánto me multan por usar el celular mientras manejo un carro?',
     ['30', '32', '35', 'UMA', 'inciso e', 'tres puntos']),
    ('Q2_ANIMALES_BRAZOS',
     '¿Qué sanción hay si llevo animales o personas entre mis brazos al manejar?',
     ['10', '15', '20', 'UMA', 'inciso c', 'tres puntos']),
    ('Q3_CELULAR_BICI',
     '¿Me pueden multar con UMA si uso el celular manejando una bicicleta?',
     ['amonestado', 'verbal', 'amonestación', 'no motorizado']),
]

SEP = '=' * 70

for qid, q, señales in QUERIES:
    print(SEP)
    print(f'[{qid}]')
    print(f'QUERY: {q}')
    print()

    try:
        chunks, meta = search.buscar_con_evaluacion(q, top_k=8, filtro_ciudad='cdmx', verbose=False)
    except Exception as e:
        print(f'ERROR: {e}')
        continue

    print(f'Chunks recuperados: {len(chunks)}')
    print()

    # Show top 5 chunks
    for i, c in enumerate(chunks[:5]):
        inner = c.get('chunk', c)
        art   = inner.get('articulo', '?')
        score = c.get('score', c.get('score_final', 0))
        texto = inner.get('texto', inner.get('content', ''))
        preview = texto[:120].replace('\n', ' ')
        print(f'  [{i+1}] Art={art} score={score:.3f} | {preview}')

    print()

    # Check if expected signals appear in ANY retrieved chunk
    all_texto = ' '.join(c.get('chunk', c).get('texto', c.get('chunk', c).get('content', '')) for c in chunks)
    hits = [s for s in señales if s.lower() in all_texto.lower()]
    misses = [s for s in señales if s.lower() not in all_texto.lower()]
    print(f'Señales esperadas encontradas : {hits}')
    print(f'Señales AUSENTES (problema)   : {misses}')

    # Show respuesta final if meta has it
    resp = meta.get('respuesta', meta.get('answer', ''))
    if resp:
        print()
        print('RESPUESTA GENERADA:')
        print(resp[:600])

    print()

print(SEP)
print('BASELINE COMPLETE')
