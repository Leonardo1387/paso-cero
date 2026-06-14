#!/usr/bin/env python3
"""validar_5_queries.py — Validacion end-to-end de las PROP 1-4 sobre los 5 casos."""
import sys, os, time, json
# Este archivo vive en tests/; apuntar al raiz del proyecto (padre de tests/)
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
os.chdir(_ROOT)
from dotenv import load_dotenv
load_dotenv()
import search as s

api = os.getenv("ANTHROPIC_API_KEY", "")

QUERIES = {
 "Q1 polarizado": "Me pararon por los vidrios polarizados de mi coche. Que multa me toca?",
 "Q2 nino moto":  "Llevaba a mi nino de 5 anos en la moto sin casco, que sancion hay?",
 "Q3 cochera":    "Me estacione frente a una cochera y se llevaron el carro al corralon. Que hago?",
 "Q4 claxon":     "Modifique el claxon de mi camioneta para que suene mas fuerte. Es multa?",
 "Q5 peaton":     "No le di el paso a un peaton en una esquina sin semaforo. Que dice el reglamento?",
}

ESPERADO = {
 "Q1 polarizado": "Art.43 (Frac.VII polarizado/vidrios >20%)",
 "Q2 nino moto":  "Art.20/21 moto + Art.39 menores (no regresion)",
 "Q3 cochera":    "Art.30 + corralon Art.58/67 (no regresion)",
 "Q4 claxon":     "Art.43 (Frac.VI bocina/claxon modificado) — NO Art.7/48",
 "Q5 peaton":     "Art.6/10 preferencia peatonal — badge NO rojo",
}

for label, q in QUERIES.items():
    print("=" * 78)
    print(f"{label}  ::  {q}")
    print(f"ESPERADO: {ESPERADO[label]}")
    print("-" * 78)
    t0 = time.time()
    try:
        docs, meta = s.buscar_con_evaluacion(q, top_k=12, filtro_ciudad="CDMX", api_key=api, verbose=False)
        arts_pool = []
        for c in docs:
            a = str(c.get("chunk", {}).get("articulo", "")).strip()
            if a and a not in arts_pool:
                arts_pool.append(a)
        print(f"  suficiente={meta.get('suficiente')} | bloqueado={meta.get('bloqueado')} | iter={meta.get('iteraciones')}")
        print(f"  categoria={meta.get('categoria')}")
        print(f"  arts en pool final: {arts_pool[:15]}")
        resp, uso = s.generar_respuesta(q, docs, api_key=api, meta_loop=meta)
        dt = time.time() - t0
        print(f"  guardrail_interceptado={uso.get('guardrail_interceptado', False)} | razon={uso.get('guardrail_razon','')}")
        print(f"  --- RESPUESTA ({dt:.1f}s) ---")
        for line in resp.strip().splitlines():
            print(f"    {line}")
    except Exception as e:
        import traceback
        print(f"  ERROR: {type(e).__name__}: {e}")
        traceback.print_exc()
    print()
