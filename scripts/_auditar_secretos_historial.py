#!/usr/bin/env python3
"""Auditoria de secretos en TODO el historial de git. $0.
Distingue placeholders (cortos / con 'xxx','ejemplo') de keys REALES (largas).
NO imprime la key completa: solo longitud + extremos enmascarados + ubicacion."""
import subprocess, re, sys

# Patrones de keys reales (largas). Anthropic real ~108 chars; OpenAI sk- ~48-51.
PATS = [
    re.compile(r'sk-ant-[A-Za-z0-9_-]{40,}'),     # Anthropic real
    re.compile(r'sk-proj-[A-Za-z0-9_-]{40,}'),    # OpenAI proyecto real
    re.compile(r'sk-[A-Za-z0-9]{40,}'),           # OpenAI clasico real
    re.compile(r'eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}'),  # JWT (supabase service key)
]

def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout

# 1) Todos los commits
commits = run(["git", "rev-list", "--all"]).split()
hits = {}  # (commit,file) -> list de (pat, masked, len)

for c in commits:
    # listar archivos del commit
    files = run(["git", "ls-tree", "-r", "--name-only", c]).splitlines()
    for f in files:
        # solo archivos de texto razonables (evitar binarios grandes / faiss)
        if f.endswith((".bin", ".png", ".mp3", ".pdf", ".pyc", ".db")):
            continue
        blob = run(["git", "show", f"{c}:{f}"])
        if not blob or "sk-" not in blob and "eyJ" not in blob:
            continue
        for pat in PATS:
            for m in pat.findall(blob):
                low = m.lower()
                if any(x in low for x in ["xxx", "ejemplo", "example", "tu-key", "tu_key", "aqui", "placeholder", "<", "..."]):
                    continue  # placeholder obvio
                masked = m[:8] + "..." + m[-4:]
                hits.setdefault((c[:8], f), []).append((masked, len(m)))

if not hits:
    print(">>> RESULTADO: 0 keys REALES en todo el historial de git. LIMPIO ✓")
else:
    print(">>> ⚠️  KEYS REALES ENCONTRADAS EN EL HISTORIAL:")
    for (c, f), lst in hits.items():
        for masked, ln in lst:
            print(f"    commit {c}  archivo {f}  ->  {masked}  (len={ln})")
    print("\n>>> ACCION REQUERIDA: rotar esas keys + reescribir historial antes de subir.")
