#!/usr/bin/env python3
"""_smoke_gdl.py — Smoke test $0 del build Guadalajara (HANDOFF #37, PASO I).

Verifica SIN gastar (cero llamadas Haiku/Sonnet, cero harness):
  1. router.ciudades.ciudades_disponibles() LISTA 'GUADALAJARA' (seleccionable).
  2. NO lista 'GUADALAJARA-MUNICIPAL' (es interna, overlay gateado).
  3. router.guadalajara.existe() es True (coleccion municipal en disco).
  4. gate() dispara con vocabulario municipal y NO con vocabulario estatal.
  5. search.cargar_indice() carga GUADALAJARA y GUADALAJARA-MUNICIPAL sin error.

Uso: source venv/bin/activate && python scripts/_smoke_gdl.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

fallos = []


def check(nombre, cond, detalle=""):
    estado = "OK  " if cond else "FALLO"
    print(f"  [{estado}] {nombre}" + (f"  ({detalle})" if detalle else ""))
    if not cond:
        fallos.append(nombre)


print("== SMOKE $0 — build Guadalajara ==")

# 1 + 2 — ciudades disponibles
from router import ciudades as ci
disp = ci.ciudades_disponibles()
print(f"  ciudades_disponibles(): {disp}")
check("GUADALAJARA listada (seleccionable)", "GUADALAJARA" in disp)
check("GUADALAJARA-MUNICIPAL NO listada (interna)", "GUADALAJARA-MUNICIPAL" not in disp)

# 3 — overlay existe
from router import guadalajara as gdl
check("guadalajara.existe() == True", gdl.existe() is True)

# 4 — gate: dispara con municipal, NO con estatal
municipales = ["me pusieron una araña por el parquimetro",
               "el valet parking me robo la laptop",
               "multa en zona escolar municipal",
               "salir del estacionamiento sin pagar hora completa"]
estatales = ["me quitaron la licencia como garantia",
             "alcoholimetro marco 0.05 manejo uber",
             "la grua ya levantaba mi camioneta",
             "cuantos dias para el 50% de descuento por velocidad"]
disp_muni = [q for q in municipales if gdl.gate(q)]
disp_est = [q for q in estatales if gdl.gate(q)]
check("gate dispara en TODAS las municipales", len(disp_muni) == len(municipales),
      f"{len(disp_muni)}/{len(municipales)}")
check("gate NO dispara en ninguna estatal", len(disp_est) == 0,
      f"disparo en: {disp_est}" if disp_est else "0")

# 5 — carga de indices (read-only, sin API)
import search as S
for col in ("GUADALAJARA", "GUADALAJARA-MUNICIPAL"):
    try:
        idx, regs, info = S.cargar_indice(col)
        check(f"cargar_indice('{col}')", bool(regs), f"{len(regs)} chunks")
    except Exception as e:
        check(f"cargar_indice('{col}')", False, f"{type(e).__name__}: {e}")

# BASE grounding artefactos presentes
base_dir = ROOT / "07-index" / "GUADALAJARA"
for f in ("metadata.json", "faiss_index.bin", "index_info.json",
          "catalogo_articulos.json", "mapa_reglamento.json", "fuente_norm.txt",
          "rag_config.json", "lexico_coloquial.json", "reglas_caso.json"):
    check(f"BASE tiene {f}", (base_dir / f).exists())

muni_dir = ROOT / "07-index" / "GUADALAJARA-MUNICIPAL"
for f in ("metadata.json", "faiss_index.bin", "index_info.json"):
    check(f"OVERLAY tiene {f}", (muni_dir / f).exists())

print()
if fallos:
    print(f"RESULTADO: {len(fallos)} FALLO(S) -> {fallos}")
    sys.exit(1)
print("RESULTADO: SMOKE $0 VERDE (todo pasa).")
