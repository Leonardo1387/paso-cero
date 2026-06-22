#!/usr/bin/env python3
"""
limpiar_cache_correctas.py — Borra el cache de respuestas (promovidas/correctas).
$0: no llama a ningun LLM. Hace BACKUP antes de borrar (reversible).

Que borra:
  - Todas las filas de cache_entries en data/cache.db (las respuestas cacheadas).
Que NO toca:
  - Los logs de consultas (data/logs_consultas/*.jsonl) — ahi caen las pruebas.
  - El corpus / indices / search.py (el cerebro).

Uso:  python scripts/limpiar_cache_correctas.py
"""
import shutil
import sqlite3
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "data" / "cache.db"

if not DB.exists():
    print(f"[limpiar_cache] No existe {DB} — nada que borrar.")
    raise SystemExit(0)

# 1 — Backup con timestamp (reversible)
stamp = time.strftime("%Y%m%d_%H%M%S")
bak = DB.with_suffix(f".db.bak_{stamp}")
shutil.copy2(DB, bak)
print(f"[limpiar_cache] Backup creado: {bak.name}")

# 2 — Contar y borrar
conn = sqlite3.connect(str(DB))
cur = conn.cursor()
try:
    antes = cur.execute("SELECT COUNT(*) FROM cache_entries").fetchone()[0]
except sqlite3.OperationalError:
    antes = 0
print(f"[limpiar_cache] Entradas antes: {antes}")

cur.execute("DELETE FROM cache_entries")
conn.commit()
cur.execute("VACUUM")
conn.commit()

despues = cur.execute("SELECT COUNT(*) FROM cache_entries").fetchone()[0]
conn.close()
print(f"[limpiar_cache] Entradas despues: {despues}")
print(f"[limpiar_cache] LISTO. Cache de respuestas vaciado ({antes} -> {despues}). Backup: {bak.name}")
