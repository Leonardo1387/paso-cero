#!/usr/bin/env python3
"""validar_router_5.py — Valida retriever_router contra los 5 casos canonicos.
Solo recuperacion (NO genera respuesta con Sonnet, para ahorrar tokens).
Reporta: articulos del router, articulos finales, y si el Top-8 contiene el
articulo esperado y en que posicion.
"""
import sys, os, time, json
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
os.chdir(_ROOT)
from dotenv import load_dotenv
load_dotenv()
sys.path.insert(0, os.path.join(_ROOT, "router"))
import retriever_router as R

api = os.getenv("ANTHROPIC_API_KEY", "")

QUERIES = {
 "Q1 polarizado": "Me pararon por los vidrios polarizados de mi coche. Que multa me toca?",
 "Q2 nino moto":  "Llevaba a mi nino de 5 anos en la moto sin casco, que sancion hay?",
 "Q3 cochera":    "Me estacione frente a una cochera y se llevaron el carro al corralon. Que hago?",
 "Q4 claxon":     "Modifique el claxon de mi camioneta para que suene mas fuerte. Es multa?",
 "Q5 peaton":     "No le di el paso a un peaton en una esquina sin semaforo. Que dice el reglamento?",
}
# Articulos que DEBEN aparecer (al menos uno del set) en el Top-8
ESPERADO = {
 "Q1 polarizado": {"43"},
 "Q2 nino moto":  {"37", "39"},        # casco=37, menores=39
 "Q3 cochera":    {"30", "67", "58"},  # estacionar prohibido + remision/deposito
 "Q4 claxon":     {"43"},              # bocina/claxon modificado
 "Q5 peaton":     {"6", "10"},         # preferencia peatonal
}

print("="*82)
print("VALIDACION ROUTER (Opcion A) — solo recuperacion")
print("="*82)
resumen = []
for label, q in QUERIES.items():
    t0 = time.time()
    chunks, meta = R.buscar_con_router(q, api_key=api, verbose=False)
    dt = time.time() - t0
    top8 = chunks[:8]
    arts_top8 = []
    for c in top8:
        a = str(c["chunk"].get("articulo","")).strip()
        if a not in arts_top8: arts_top8.append(a)
    # posicion del primer chunk de un articulo esperado
    esperados = ESPERADO[label]
    pos = next((i+1 for i,c in enumerate(top8)
                if str(c["chunk"].get("articulo","")).strip() in esperados), None)
    ok = pos is not None
    resumen.append((label, ok, pos))
    print(f"\n{label}  ({dt:.1f}s)  ::  {q}")
    print(f"  esperado (uno de): {sorted(esperados)}")
    print(f"  router  : {meta['articulos_router']}")
    print(f"  bm25 red: {meta['articulos_bm25_red']}")
    print(f"  union   : {meta['articulos_final']}")
    print(f"  arts en Top-8: {arts_top8}")
    print(f"  >>> {'✓ OK' if ok else '✗ FALLA'}  (articulo esperado en posicion {pos} del Top-8)")
    if ok:
        c = top8[pos-1]; ch = c["chunk"]
        print(f"      chunk: art={ch.get('articulo')} frac={ch.get('fraccion','')!r} | {str(ch.get('texto',''))[:80].strip()}")

print("\n" + "="*82)
n_ok = sum(1 for _,ok,_ in resumen if ok)
print(f"RESULTADO: {n_ok}/5 casos con el articulo correcto en el Top-8")
for label, ok, pos in resumen:
    print(f"  {'✓' if ok else '✗'} {label}: pos={pos}")
print("="*82)
