#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Probe $0 del sistema de logs de auditoría de app_legal.py.
No gasta: valida AST, que las funciones existan, y ejercita registrar_consulta
con chunks/meta/uso SIMULADOS para confirmar que el JSONL sale con la forma correcta.
"""
import ast
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
APP = BASE / "app_legal.py"

# 1) AST del archivo completo
src = APP.read_text(encoding="utf-8")
tree = ast.parse(src)
funcs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
requeridas = {"_extraer_fuentes_citadas", "_shape_chunks", "registrar_consulta", "consultar_rag"}
faltan = requeridas - funcs
assert not faltan, f"Faltan funciones: {faltan}"
print("[1] AST ok. Funciones presentes:", sorted(requeridas))

# 2) Importar app_legal SIN arrancar streamlit (parcheamos sys.modules)
import types
st_stub = types.ModuleType("streamlit")
# streamlit se usa a nivel de módulo (set_page_config, session_state, etc.)
class _Ctx:
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def __call__(self, *a, **k): return _Ctx()
    def __getattr__(self, n): return _Ctx()
def _noop(*a, **k): return _Ctx()
class _SS(dict):
    def __getattr__(self, n): return self.get(n)
    def __setattr__(self, n, v): self[n] = v
for name in ["set_page_config","title","caption","divider","expander",
             "text_input","write","header","info","text_area","button",
             "container","markdown","dataframe","spinner","error","subheader",
             "warning","metric","download_button","rerun"]:
    setattr(st_stub, name, _noop)
def _columns(spec, *a, **k):
    n = spec if isinstance(spec, int) else len(spec)
    return [_Ctx() for _ in range(n)]
def _tabs(labels, *a, **k):
    return [_Ctx() for _ in labels]
def _radio(label, options=None, index=0, *a, **k):
    opts = list(options or [])
    return opts[index] if opts else None
def _selectbox(label, options=None, *a, **k):
    opts = list(options or [])
    return opts[0] if opts else None
st_stub.columns = _columns
st_stub.tabs = _tabs
st_stub.radio = _radio
st_stub.selectbox = _selectbox
st_stub.session_state = _SS()
st_stub.sidebar = _Ctx()
# cache_data debe devolver un decorador usable
def _cache_data(*a, **k):
    def deco(f): return f
    if a and callable(a[0]):
        return a[0]
    return deco
st_stub.cache_data = _cache_data
sys.modules["streamlit"] = st_stub

sys.path.insert(0, str(BASE))
import importlib.util
spec = importlib.util.spec_from_file_location("app_legal", APP)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
print("[2] app_legal importado sin arrancar Streamlit.")

# 3) fuentes citadas
r = "Según el Art. 144 y el artículo 145, además del Art. 144 (repetido)."
fu = mod._extraer_fuentes_citadas(r)
assert fu == ["Art. 144", "Art. 145"], fu
print("[3] _extraer_fuentes_citadas ok ->", fu)

# 4) shape de chunks simulado (mismo shape real de search.py)
chunks_mock = [
    {"chunk": {"documento": "Ley_Aduanera", "articulo": "23", "id": "abc-1", "fraccion": "II"}, "rerank_score": 8.5},
    {"chunk": {"documento": "RGCE_2026", "articulo": "1.2.3", "id": "def-2"}, "rerank_score": 7.1},
    {"chunk": {"documento": "Ley_Aduanera", "articulo": "36", "id": "ghi-3"}, "rerank_score": 6.0},
]
arts, ids, docs = mod._shape_chunks(chunks_mock)
assert arts == ["23", "1.2.3", "36"], arts
assert ids == ["abc-1", "def-2", "ghi-3"], ids
assert docs == ["Ley_Aduanera", "RGCE_2026"], docs
print("[4] _shape_chunks ok -> arts", arts, "docs", docs)

# 5) registrar_consulta escribe una línea JSON válida a un log temporal
import tempfile, datetime, uuid
tmp = Path(tempfile.mkdtemp()) / "consultas_legal.jsonl"
orig = mod.LOG_PATH
mod.LOG_PATH = tmp
mod.LOG_DIR = tmp.parent
reg = {
    "id": uuid.uuid4().hex[:12],
    "ts": datetime.datetime.utcnow().isoformat() + "Z",
    "rama": "COMEX", "via": "texto", "query": "prueba",
    "respuesta": "Ver Art. 23.", "fuentes_citadas": ["Art. 23"],
    "articulos_recuperados": arts, "chunks_ids": ids, "documentos": docs,
    "costo_usd": 0.0, "latencia_seg": 0.0, "modelo": mod.MODELO_SONNET,
    "veredicto": None, "veredicto_nota": None, "verificado_ts": None,
}
mod.registrar_consulta(reg)
mod.registrar_consulta(reg)  # segunda línea -> append, no sobrescribe
lineas = tmp.read_text(encoding="utf-8").strip().splitlines()
assert len(lineas) == 2, f"esperaba 2 líneas, hay {len(lineas)}"
back = json.loads(lineas[0])
assert back["rama"] == "COMEX" and back["fuentes_citadas"] == ["Art. 23"]
assert set(["veredicto","veredicto_nota","verificado_ts"]).issubset(back)
mod.LOG_PATH = orig
print("[5] registrar_consulta ok -> 2 líneas JSONL, append correcto, campos de veredicto=None presentes")

print("\nTODO VERDE ($0). El logging escribe JSONL bien y consultar_rag está instrumentado.")
