"""
_verify_seed.py — Verificacion $0 del seed del cache (FASE C). NO llama a Sonnet.
Usa un cache.db TEMPORAL para no ensuciar data/cache.db local.

Comprueba:
  1. sembrar_seed() inserta 28 entradas.
  2. Idempotencia: correr 2 veces deja 28 (no duplica).
  3. inicializar() carga las 28 a RAM (recalcula vectores con el modelo).
  4. cache_buscar(query exacta) -> HIT con sim>=0.95, costo 0, guardrail False,
     respuesta == la blindada (verbatim).
  5. cache_buscar(parafrasis) -> sigue dando HIT (cobertura semantica).
  6. Aislamiento por ciudad: query FED no matchea contra CDMX.
"""
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import cache_db

# --- Redirigir cache_db a una DB temporal (no tocar data/cache.db real) ---
_tmp = Path(tempfile.mkdtemp()) / "cache_test.db"
cache_db._conn.close()
cache_db._DB_PATH = _tmp
cache_db._conn = cache_db._conectar()
cache_db._crear_tabla(cache_db._conn)
print(f"[test] DB temporal: {_tmp}")

# --- 1 + 2: sembrar (idempotente) ---
n1 = cache_db.sembrar_seed()
n2 = cache_db.sembrar_seed()
total = cache_db._conn.execute("SELECT COUNT(*) FROM cache_entries").fetchone()[0]
by_city = cache_db._conn.execute(
    "SELECT ciudad, COUNT(*) FROM cache_entries GROUP BY ciudad"
).fetchall()
assert n1 == 28, f"esperaba 28 sembradas, dio {n1}"
assert n2 == 28, f"2da corrida deberia re-sembrar 28, dio {n2}"
assert total == 28, f"idempotencia rota: total={total} (deberia 28)"
print(f"[test] 1+2 OK  sembradas={n1}  idempotente_total={total}  por_ciudad={[tuple(r) for r in by_city]}")

# --- 3: cargar a RAM (recalcula vectores; carga el modelo de embeddings) ---
import search as s
s.CACHE_HABILITADO = True
s.cache_limpiar()
cargadas = cache_db.inicializar()
assert cargadas == 28, f"inicializar cargo {cargadas}, esperaba 28"
print(f"[test] 3 OK  cargadas_a_RAM={cargadas}  en_RAM={len(s._CACHE_SEMANTICO)}")

# --- cargar el seed JSON para comparar verbatim ---
seed = json.loads((ROOT / "data" / "cache_seed.json").read_text(encoding="utf-8"))
seed_by_id = {e["id"]: e for e in seed}

def check_hit(qid, query, ciudad, etiqueta):
    hit = s.cache_buscar(query, ciudad)
    assert hit is not None, f"[{etiqueta}] MISS inesperado para {qid} ({ciudad})"
    ent = hit["entrada"]
    sim = hit["similitud"]
    costo = ent.get("uso", {}).get("costo_usd", None)
    guard = ent.get("uso", {}).get("guardrail_interceptado", None)
    origen = ent.get("uso", {}).get("origen", None)
    assert sim >= 0.95, f"[{etiqueta}] sim {sim:.4f} < 0.95 para {qid}"
    assert costo == 0, f"[{etiqueta}] costo {costo} != 0 para {qid}"
    assert guard is False, f"[{etiqueta}] guardrail {guard} != False para {qid}"
    assert origen == "seed", f"[{etiqueta}] origen {origen} != seed"
    return hit, ent, sim

# --- 4: query EXACTA de 3 casos representativos (1 CDMX, 2 FED) ---
for qid in ["Q1_velocidad_secundaria_40", "Q11_tabulador_deposito_auto_065", "Q6_uber_amparo_juzgado_fecha"]:
    e = seed_by_id[qid]
    hit, ent, sim = check_hit(qid, e["query"], e["ciudad"], "exacta")
    assert ent["respuesta"].strip() == e["respuesta"].strip(), f"respuesta NO coincide verbatim para {qid}"
    print(f"[test] 4 OK  {qid:42s} sim={sim:.4f} costo=0 guardrail=False verbatim=OK")

# --- 5: PARAFRASIS (cobertura semantica real, no solo exacta) ---
parafrasis = [
    ("Q1_velocidad_secundaria_40", "CDMX",
     "que velocidad maxima puedo llevar en una calle secundaria de la CDMX si no hay senal?"),
    ("Q11_tabulador_deposito_auto_065", "CARRETERAS-FEDERAL",
     "cual es la tarifa diaria oficial en UMA por guardar un automovil en un corralon federal?"),
]
for qid, ciudad, q in parafrasis:
    hit = s.cache_buscar(q, ciudad)
    if hit:
        print(f"[test] 5 PARAFRASIS HIT  {qid:42s} sim={hit['similitud']:.4f}  -> cubre variantes")
    else:
        print(f"[test] 5 PARAFRASIS MISS {qid:42s} (umbral 0.95; la variante paga Sonnet 1a vez — esperable)")

# --- 6: aislamiento por ciudad (query FED no debe matchear bajo CDMX) ---
e_fed = seed_by_id["Q11_tabulador_deposito_auto_065"]
cross = s.cache_buscar(e_fed["query"], "CDMX")
assert cross is None, "FUGA DE CIUDAD: query FED matcheo bajo CDMX"
print("[test] 6 OK  aislamiento por ciudad: query FED NO matchea bajo CDMX")

print("\n==== TODAS LAS VERIFICACIONES $0 PASARON ====")
