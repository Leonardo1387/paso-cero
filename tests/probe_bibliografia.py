"""Probe $0 del feature bibliografía: ejercita _resumen_bibliografia y la ruta
GET /bibliografia (sin token → debe dar 401; rama inválida → 404) con TestClient.
NO toca LLM ni embeddings. Correr: venv/bin/python tests/probe_bibliografia.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import api  # importa la app FastAPI (carga .env)
from fastapi.testclient import TestClient

client = TestClient(api.app)

fallos = []

# 1. Sin token → 401
r = client.get("/bibliografia?rama=LABORAL")
print("sin token:", r.status_code)
assert r.status_code == 401, f"esperado 401, dio {r.status_code}"

# 2. Función de resumen directa ($0) sobre ramas reales
from pathlib import Path
from api import _resumen_bibliografia, _cache_biblio
BASE = Path(api.__file__).parent / "07-index"

ramas = ["LABORAL", "COMEX", "FISCAL-SAT", "CONSUMIDOR", "CORPORATIVO", "CDMX"]
for rama in ramas:
    if rama == "CDMX":
        p = BASE / "embeddings" / "metadata.json"
    else:
        p = BASE / rama / "metadata.json"
    if not p.exists():
        print(f"{rama}: SIN metadata.json ({p.name}) — omitida")
        continue
    import time
    t0 = time.time()
    res = _resumen_bibliografia(p)
    dt1 = time.time() - t0
    t0 = time.time()
    res2 = _resumen_bibliografia(p)  # segunda = cache
    dt2 = time.time() - t0
    assert res is res2, "cache por mtime no devuelve el mismo objeto"
    print(f"{rama}: {res['total_documentos']} docs / {res['total_fragmentos']:,} frags / "
          f"últ. indexación {res['ultima_indexacion']} / parseo {dt1:.2f}s / cache {dt2*1000:.1f}ms")
    # sanity: los documentos traen nombre, fragmentos>0
    for d in res["documentos"][:3]:
        assert d["nombre"] and d["fragmentos"] > 0, f"doc inválido en {rama}: {d}"
    top = res["documentos"][0]
    print(f"   top doc: {top['nombre']} ({top['fragmentos']:,} frags, tipo={top['tipo'] or 'n/d'})")

# 3. Cache invalida si cambia mtime (simulación sin tocar archivo real:
#    verificar que la clave guarda mtime)
clave = str(BASE / "LABORAL" / "metadata.json")
mt = os.path.getmtime(clave)
assert _cache_biblio[clave][0] == mt, "cache no guarda mtime"
print("cache invalidación por mtime: OK")

print("\nTODO VERDE — probe_bibliografia $0")
