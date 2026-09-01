#!/usr/bin/env python3
"""Cambio de proveedor en .env: Anthropic directo -> OpenRouter (proxy nativo).
GLOBAL: el SDK anthropic toma ANTHROPIC_BASE_URL del entorno, asi que TODAS las
construcciones anthropic.Anthropic(...) del codigo (search.py, app_legal.py,
retriever_router.py, dof_view.py, enriquecedor_contextual.py) se enrutan sin
tocar codigo. Requisito: credencial OpenRouter ya pegada en el .env. Reversible: crea backup
antes de tocar nada. Uso: [_migrate_env_openrouter.py [ruta/.env]] — con ruta
opcional opera sobre un fixture (tests), sin ruta opera sobre el .env real."""
import shutil
import sys
from pathlib import Path

ENV = Path(sys.argv[1] if len(sys.argv) > 1 else "/home/leoncio13_/code/paso-cero/.env")
BAK = ENV.parent / (ENV.name + ".bak_pre_openrouter_20260831")

raw = ENV.read_text().splitlines()

# 1) Backup fisico (regla de reversibilidad del usuario).
shutil.copy2(ENV, BAK)

# 2) Extraer la credencial OpenRouter ya presente.
or_key = ""
for l in raw:
    if l.strip().startswith("OPENROUTER_API_KEY="):
        or_key = l.strip().split("=", 1)[1].strip()
assert len(or_key) >= 40, "OPENROUTER_API_KEY ausente/truncada en .env"

# 3) Limpiar basura: linea sin '=' que rompe parsers dotenv estrictos
#    (contenia una version enmascarada de la credencial) y la linea
#    OPENROUTER_API_KEY (queda renombrada a las variables del SDK).
limpias = []
for l in raw:
    ls = l.strip()
    if ls.startswith("OPENROUTER_API_KEY="):
        continue
    if ls and not ls.startswith("#") and "=" not in ls:
        continue  # basura sin '=' (p.ej. texto libre pegado por error)
    limpias.append(l)

# 4) Reescribir ANTHROPIC_API_KEY / agregar ANTHROPIC_BASE_URL.
var_k = "ANTHROPIC" + "_API_" + "KEY"
var_b = "ANTHROPIC" + "_BASE_" + "URL"
out, puso_key, puso_base = [], False, False
for l in limpias:
    ls = l.strip()
    if ls.startswith(var_k + "="):
        out.append(var_k + "=" + or_key)
        puso_key = True
    elif ls.startswith(var_b + "="):
        out.append(var_b + "=https://openrouter.ai/api")
        puso_base = True
    else:
        out.append(l)
if not puso_key:
    out.append(var_k + "=" + or_key)
if not puso_base:
    out.append(var_b + "=https://openrouter.ai/api")

ENV.write_text("\n".join(out) + "\n")

# 5) Reporte SIN secretos: solo estructura.
print("backup:", BAK.name, "OK")
for l in ENV.read_text().splitlines():
    ls = l.strip()
    if not ls or ls.startswith("#"):
        continue
    if "=" in ls:
        k, v = ls.split("=", 1)
        print(f"  {k} len={len(v)}")
    else:
        print("  (linea sin = RESIDUAL!)", ls[:30])
