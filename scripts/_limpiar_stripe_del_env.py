#!/usr/bin/env python3
"""Limpia del .env las lineas del codigo de recuperacion de Stripe (credencial
personal que no pertenece a un archivo de proyecto). NO imprime el contenido
del .env: solo confirma cuantas lineas se quitaron. $0."""
from pathlib import Path
import shutil, re

env = Path("/home/leoncio13_/code/paso-cero/.env")
if not env.exists():
    print("No existe .env"); raise SystemExit(0)

# Respaldo (queda fuera de git: .gitignore ignora .env.*)
shutil.copy2(env, env.with_suffix(".env.bak_pre_limpieza_stripe"))

lineas = env.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
patron_stripe = re.compile(r"stripe", re.IGNORECASE)
patron_codigo = re.compile(r"fluv-gclu-fhti-lxlu-syll")

quitadas = 0
conservadas = []
for ln in lineas:
    if patron_stripe.search(ln) or patron_codigo.search(ln):
        quitadas += 1
        continue
    conservadas.append(ln)

env.write_text("".join(conservadas), encoding="utf-8")
print(f">>> Lineas relacionadas con Stripe quitadas del .env: {quitadas}")
print(">>> Respaldo guardado en .env.bak_pre_limpieza_stripe (ignorado por git)")
print(">>> Variables que QUEDAN en .env (solo nombres):")
for ln in conservadas:
    s = ln.strip()
    if s and not s.startswith("#") and "=" in s:
        print("    - " + s.split("=", 1)[0].strip())
