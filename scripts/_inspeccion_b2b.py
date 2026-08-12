"""$0 — Inspecciona los PDFs B2B (NOM-014, NOM-015) y el modelo de usuario.
Solo lee archivos locales. NINGUNA llamada a LLM. Uso: venv/bin/python scripts/_inspeccion_b2b.py
"""
import re
from pathlib import Path
from pdfminer.high_level import extract_text

BASE = Path(__file__).resolve().parent.parent

for f in ["NOM-014-sct-2-2021", "NOM-015-SCT-2-2022"]:
    p = BASE / "01-ocr" / "input" / f"{f}.pdf"
    print(f"=== {f} ===")
    if not p.exists():
        print("  NO EXISTE:", p)
        continue
    t = extract_text(str(p)) or ""
    print("  chars_txt =", len(t))
    print("  sample    :", repr(t[:180]))
    print("  numerales x.y(.z):", len(re.findall(r'\b\d+\.\d+(?:\.\d+)+', t)))

# Modelo de usuario / plan / familia (para blindaje B2B)
print("\n=== auth.py: plan / familia / ciudad ===")
ap = BASE / "auth.py"
if ap.exists():
    txt = ap.read_text(encoding="utf-8", errors="ignore")
    for i, line in enumerate(txt.splitlines(), 1):
        if re.search(r'familia|plan|ciudad|class Usuario|@dataclass', line, re.I):
            print(f"  {i}: {line.strip()[:120]}")
else:
    print("  auth.py no encontrado")
