"""
test_agentic.py - Bateria de regresion para el pipeline agentico
Uso: python test_agentic.py
"""
import os, sys, json
sys.path.insert(0, '.')
from pathlib import Path

# Cargar API key
for f in ['.env', os.path.expanduser('~/.hermes/.env')]:
    if Path(f).exists():
        for line in Path(f).read_text().splitlines():
            if 'ANTHROPIC' in line and '=' in line:
                k, v = line.split('=', 1)
                os.environ[k.strip()] = v.strip().strip('"').strip("'")

api_key = os.environ.get("ANTHROPIC_API_KEY", "")
print(f"API key: {'OK' if api_key else 'NO ENCONTRADA'}\n")

from search import buscar_con_evaluacion, generar_respuesta

CASOS = [
    {
        "id": "T1",
        "desc": "Araña en parquímetro — plazo 2 horas",
        "query": "Me acaban de poner la araña en el parquimetro y todavia estoy parado. Tengo tiempo o se lo llevan al corralo de inmediato?",
        "debe": ["dos horas", "inmoviliz"],
        "no_debe": ["no está regulado", "no disponible", "no contiene"],
    },
    {
        "id": "T2",
        "desc": "Sin licencia — ¿corralón?",
        "query": "No traigo licencia de manejo, me llevan al corralo?",
        "debe": ["licencia", "artículo"],
        "no_debe": ["no disponible", "no contiene disposiciones"],
    },
    {
        "id": "T3",
        "desc": "Bebé en copiloto",
        "query": "Llevo a mi bebe de 8 meses en el copiloto, me pueden multar?",
        "debe": ["menor", "retenci"],
        "no_debe": ["no disponible", "no contiene disposiciones"],
    },
    {
        "id": "T4",
        "desc": "Alcoholímetro 0.4 — defensa matemática",
        "query": "Me tomaron el alcoholimetro y sali en 0.4, me pueden arrestar?",
        "debe": ["0.4", "límite", "alcohol"],
        "no_debe": ["no disponible"],
    },
    {
        "id": "T5",
        "desc": "Choque contra árbol",
        "query": "Choque contra un arbol en la banqueta, de quien es la culpa?",
        "debe": ["daño", "responsabilidad"],
        "no_debe": ["no disponible", "no contiene disposiciones"],
    },
    {
        "id": "T6",
        "desc": "Celular en mano manejando",
        "query": "Me para el policia porque iba con el celular en la mano manejando, es infraccion?",
        "debe": ["celular", "dispositivo"],
        "no_debe": ["no disponible"],
    },
    {
        "id": "T7",
        "desc": "Araña frente a hospital — fracción I 15 minutos",
        "query": "Me pusieron la araña frente al hospital, a los cuantos minutos se lo pueden llevar al corralo?",
        "debe": ["15 minuto", "lugar prohibido", "fracción"],
        "no_debe": ["no disponible", "no contiene disposiciones"],
    },
]

resultados_test = []
for caso in CASOS:
    print(f"{'='*60}")
    print(f"[{caso['id']}] {caso['desc']}")
    print(f"Query: {caso['query'][:70]}")

    chunks, meta = buscar_con_evaluacion(
        query=caso["query"],
        top_k=12,
        filtro_ciudad="CIUDAD DE MEXICO",
        verbose=False,
        api_key=api_key,
    )
    respuesta, uso = generar_respuesta(caso["query"], chunks, api_key=api_key)
    resp_lower = respuesta.lower()

    hits  = [t for t in caso["debe"]    if t.lower() in resp_lower]
    fails = [t for t in caso["no_debe"] if t.lower() in resp_lower]

    score = len(hits) / max(len(caso["debe"]), 1)
    ok    = score >= 0.5 and len(fails) == 0
    loop  = meta.get("intento", 1)

    print(f"Status  : {'✓ PASS' if ok else '✗ FAIL'}")
    print(f"Loop    : intento={loop}  suficiente={meta.get('suficiente')}  razon={meta.get('razon','')[:60]}")
    print(f"Hits    : {hits}")
    print(f"Fails   : {fails}")
    print(f"Score   : {score:.0%}  |  Costo: ${uso['costo_usd']:.4f}")
    print(f"\nRESPUESTA:\n{respuesta[:500]}")
    print()

    resultados_test.append({
        "id": caso["id"], "desc": caso["desc"], "ok": ok,
        "score": score, "loop": loop, "costo": uso["costo_usd"],
    })

# Resumen final
passed      = sum(1 for r in resultados_test if r["ok"])
total       = len(resultados_test)
costo_total = sum(r["costo"] for r in resultados_test)
loops_2     = sum(1 for r in resultados_test if r["loop"] == 2)

print("=" * 60)
print(f"RESULTADO: {passed}/{total} tests PASS  ({passed/total:.0%})")
print(f"Costo total bateria: ${costo_total:.4f}")
print(f"Loop 2do intento: {loops_2}/{total} queries")
print()
for r in resultados_test:
    s = "✓" if r["ok"] else "✗"
    print(f"  {s} {r['id']}  {r['desc'][:40]:<40}  {r['score']:.0%}  loop={r['loop']}  ${r['costo']:.4f}")
print("=" * 60)
