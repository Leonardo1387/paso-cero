from search import buscar_con_evaluacion
import os
from dotenv import load_dotenv
load_dotenv()
api_key = os.getenv('ANTHROPIC_API_KEY','')

chunks, meta = buscar_con_evaluacion(
    '¿Cuál es la sanción completa por estacionar mi carro en un cajón exclusivo para personas con discapacidad si no tengo las placas especiales?',
    top_k=8, filtro_ciudad='', api_key=api_key
)
print('Suficiente:', meta.get('suficiente'))
print('Iteraciones:', meta.get('iteraciones'))
print()
print('=== CHUNKS FINALES ===')
for c in chunks[:5]:
    art = c.get('chunk',{}).get('articulo')
    frac = c.get('chunk',{}).get('fraccion')
    inj = c.get('_inyectado_keyword','')
    texto = c.get('chunk',{}).get('texto','')[:120]
    print(f"  Art={art} Frac={frac} inyectado={inj}")
    print(f"  {texto}")
    print()
print()
print('=== RESPUESTA ===')
print(meta.get('respuesta','')[:800])
