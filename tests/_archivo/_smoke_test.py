"""
_smoke_test.py — Smoke test $0 (sin API) antes de levantar Streamlit.
Valida: (1) sintaxis de todo el stack, (2) imports reales del backend,
(3) parseo de los JSON del cerebro, (4) artefactos del indice presentes.
NO llama a ningun LLM ni servicio externo. Cero costo.
"""
import importlib
import json
import os
import py_compile
import sys
import traceback
from pathlib import Path

BASE = Path(__file__).parent
os.environ.setdefault("TQDM_DISABLE", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

ok = 0
fail = 0

def check(label, fn):
    global ok, fail
    try:
        detail = fn()
        ok += 1
        print(f"  [OK]   {label}" + (f"  -> {detail}" if detail else ""))
    except Exception as e:
        fail += 1
        print(f"  [FAIL] {label}")
        print(f"         {type(e).__name__}: {str(e)[:300]}")
        tb = traceback.format_exc().strip().splitlines()
        for line in tb[-3:]:
            print(f"         | {line}")

# --- 1. SINTAXIS: compilar todo el stack (raiz + router) ----------------------
print("\n=== 1. SINTAXIS (py_compile, $0) ===")
py_files = sorted(
    [p for p in BASE.glob("*.py") if p.name != "_smoke_test.py"]
) + sorted((BASE / "router").glob("*.py"))
for p in py_files:
    check(f"compile {p.relative_to(BASE)}",
          lambda p=p: py_compile.compile(str(p), doraise=True) and None)

# --- 2. IMPORTS REALES del backend de produccion ------------------------------
print("\n=== 2. IMPORTS BACKEND (sin llamar API) ===")
for mod in ["search", "cache_db", "auth", "tts_client",
            "telemetria_cobertura", "observabilidad", "componentes_ui", "api"]:
    check(f"import {mod}", lambda mod=mod: (importlib.import_module(mod), None)[1])

# --- 3. JSON del cerebro ------------------------------------------------------
print("\n=== 3. JSON DEL CEREBRO (parseo) ===")
json_targets = [
    "router/reglas_caso.json",
    "router/mapa_reglamento.json",
    "router/lexico_coloquial.json",
    "router/catalogo_articulos.json",
    "07-index/embeddings/rag_config.json",
    "07-index/embeddings/metadata.json",
    "07-index/embeddings/index_info.json",
    "04-chunk-enrich/output/chunks/chunks_index.json",
]
def _load_json(rel):
    path = BASE / rel
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        return f"lista[{len(data)}]"
    if isinstance(data, dict):
        return f"dict[{len(data)} claves]"
    return type(data).__name__
for t in json_targets:
    check(f"json {t}", lambda t=t: _load_json(t))

# --- 4. ARTEFACTOS DEL INDICE -------------------------------------------------
print("\n=== 4. ARTEFACTOS DEL INDICE FAISS ===")
def _check_faiss():
    binp = BASE / "07-index" / "embeddings" / "faiss_index.bin"
    if not binp.exists():
        raise FileNotFoundError(f"falta {binp}")
    return f"{binp.stat().st_size/1024:.0f} KB"
check("faiss_index.bin presente", _check_faiss)

def _check_meta_count():
    meta = json.load(open(BASE / "07-index" / "embeddings" / "metadata.json", encoding="utf-8"))
    n = len(meta) if isinstance(meta, list) else len(meta.get("chunks", meta))
    return f"{n} entradas en metadata"
check("conteo metadata", _check_meta_count)

# --- RESUMEN ------------------------------------------------------------------
print("\n" + "=" * 50)
print(f"RESULTADO: {ok} OK, {fail} FAIL")
print("=" * 50)
sys.exit(1 if fail else 0)
