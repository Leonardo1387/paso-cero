#!/usr/bin/env python3
"""VERIFICACION POST-INGESTA del tabulador federal. LOCAL, $0 Anthropic (regex + FAISS,
sin llamadas a Claude). Correr DESPUES de scripts/reingestar_tabulador_federal.py:

    cd /home/leoncio13_/code/paso-cero
    ./venv/bin/python scripts/verificar_tabulador_federal.py

Confirma:
  P1) metadata federal = 672, con 3 chunks TABULADOR-CORRALON structure_aware.
  P2) faiss_index.bin ntotal = 672 (alineado con metadata).
  P3) catalogo: entrada TABULADOR-CORRALON con 3 chunk_ids reales.
  P4) red coloquial federal: query 'se llevaron mi coche al corralon...' ->
      ['211','TABULADOR-CORRALON','210','218','219','74'] y TABULADOR alcanzable en by_art.
  P5) helper de pesos federal (_anotar_pesos_federal) anota en federal y NO en CDMX.
"""
import json
import sys
from pathlib import Path

BASE = Path("/home/leoncio13_/code/paso-cero")
FED  = BASE / "07-index/CARRETERAS-FEDERAL"
sys.path.insert(0, str(BASE))

ok_all = True
def check(label, cond, extra=""):
    global ok_all
    ok_all = ok_all and bool(cond)
    print(f"  [{'PASS' if cond else 'FAIL'}] {label}" + (f"  {extra}" if extra else ""))

# ---------- P1: metadata ----------
print("P1) metadata.json federal")
meta = json.loads((FED / "metadata.json").read_text(encoding="utf-8"))
tab = [r for r in meta if str(r.get("articulo", "")).strip() == "TABULADOR-CORRALON"]
tab_sa = [r for r in tab if r.get("chunking_strategy") == "structure_aware"]
check("672 registros totales", len(meta) == 672, f"(real={len(meta)})")
check("3 chunks TABULADOR-CORRALON", len(tab) == 3, f"(real={len(tab)})")
check("3 con structure_aware", len(tab_sa) == 3, f"(real={len(tab_sa)})")
check("ciudad=CARRETERAS-FEDERAL en los 3", all(r.get("ciudad") == "CARRETERAS-FEDERAL" for r in tab))
check("encabezado Art.62 neutralizado", not any("# Artículo 62." in str(r.get("texto","")) for r in tab))

# ---------- P2: faiss alineado ----------
print("P2) faiss_index.bin alineado")
import faiss
idx = faiss.read_index(str(FED / "faiss_index.bin"))
check("ntotal == len(metadata)", idx.ntotal == len(meta), f"(faiss={idx.ntotal}, meta={len(meta)})")

# ---------- P3: catalogo ----------
print("P3) catalogo_articulos.json")
cat = json.loads((FED / "catalogo_articulos.json").read_text(encoding="utf-8"))
ent = next((e for e in cat["articulos"] if e.get("articulo") == "TABULADOR-CORRALON"), None)
check("entrada TABULADOR-CORRALON existe", ent is not None)
if ent:
    ids_meta = {r["id"] for r in tab}
    check("chunk_ids = 3 ids reales de metadata",
          len(ent.get("chunk_ids", [])) == 3 and set(ent["chunk_ids"]) == ids_meta,
          f"(catalogo={ent.get('chunk_ids')})")

# ---------- P4: red coloquial federal ----------
print("P4) red coloquial federal (regex, $0)")
from router import retriever_router as rr
est = rr.obtener_estado("CARRETERAS-FEDERAL")
tok = rr._ESTADO_VAR.set(est)
try:
    arts = rr._red_coloquial("se llevaron mi coche al corralon cuanto cuesta la grua y el deposito")
    esperado = ["211", "TABULADOR-CORRALON", "210", "218", "219", "74"]
    check("coloquial devuelve el set corralon", arts == esperado, f"(real={arts})")
    check("TABULADOR-CORRALON en by_art", "TABULADOR-CORRALON" in est["by_art"],
          f"(n chunks={len(est['by_art'].get('TABULADOR-CORRALON', []))})")
finally:
    rr._ESTADO_VAR.reset(tok)

# ---------- P5: helper de pesos ----------
print("P5) _anotar_pesos_federal (post-proceso, $0)")
import search as S
fed = S._anotar_pesos_federal("Multa de 100 a 150 veces la cuota diaria.", "CARRETERAS-FEDERAL")
cdmx = S._anotar_pesos_federal("Multa de 100 a 150 veces la cuota diaria.", "CDMX")
check("federal anota pesos", "≈ $11,731 MXN a $17,597 MXN" in fed, f"({fed})")
check("CDMX NO anota (FIX C intacto)", "≈" not in cdmx, f"({cdmx})")

print("-" * 60)
print("RESULTADO GLOBAL:", "TODO VERDE ✓" if ok_all else "HAY FALLOS ✗ (revisa arriba)")
raise SystemExit(0 if ok_all else 1)
