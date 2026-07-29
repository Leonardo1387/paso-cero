#!/usr/bin/env python3
"""Prepara 01-ocr/input para el build COMEX (#77). $0.
 1) Aparta los PDFs FISCAL actuales a 01-ocr/_input_bak_fiscal/.
 2) Copia el set INDEXA de COMEX (13 raiz + T-MEC sin TariffSchedule) al input.
Idempotente: si input ya no tiene FISCAL, no re-aparta.
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INPUT = ROOT / "01-ocr/input"
BAK = ROOT / "01-ocr/_input_bak_fiscal"
RAW = ROOT / "corpus/COMEX/raw_pdfs"
TMEC = RAW / "T-MEC"

# --- set raiz INDEXA (§1 handoff #77) ---
ROOT_INCLUDE = [
    "Ley_Aduanera.pdf", "Reglamento_Ley_Aduanera.pdf", "LCE.pdf", "LCPAF.pdf",
    "IMMEX.pdf", "Decreto_IMMEX_reforma_2020.pdf", "RGCE_2026.pdf",
    # compartidas FISCAL<->COMEX (re-indexar en COMEX)
    "CFF.pdf", "LFD.pdf", "LIEPS.pdf", "LIVA.pdf", "RMF_2026.pdf",
    "Carta_Porte_31.pdf",
]
ROOT_EXCLUDE = {"RGCE_2026_compilado.pdf", "LIGIE_TIGIE.pdf", "LIGIE_DOF.pdf"}

INPUT.mkdir(parents=True, exist_ok=True)
BAK.mkdir(parents=True, exist_ok=True)

# 1) apartar FISCAL actual
apartados = 0
for p in sorted(INPUT.glob("*.pdf")):
    shutil.move(str(p), str(BAK / p.name))
    apartados += 1
print(f">>> apartados {apartados} PDFs FISCAL -> {BAK}")

# 2a) copiar raiz
copiados = 0
faltan = []
for name in ROOT_INCLUDE:
    src = RAW / name
    if not src.exists():
        faltan.append(name); continue
    shutil.copy2(src, INPUT / name)
    copiados += 1
print(f">>> copiados {copiados}/{len(ROOT_INCLUDE)} PDFs raiz COMEX")
if faltan:
    print("    !!! FALTAN raiz:", faltan)

# 2b) copiar T-MEC (todos los *.pdf EXCEPTO *TariffSchedule*)
tmec_cop = 0
tmec_skip = []
for src in sorted(TMEC.glob("*.pdf")):
    if "TariffSchedule" in src.name:
        tmec_skip.append(src.name); continue
    # prefijo TMEC_ para trazabilidad y evitar colisiones de nombre
    dst = INPUT / f"TMEC_{src.name}"
    shutil.copy2(src, dst)
    tmec_cop += 1
print(f">>> copiados {tmec_cop} PDFs T-MEC (excluidos {len(tmec_skip)} TariffSchedule)")
print("    TariffSchedule excluidos:", tmec_skip)

total = len(list(INPUT.glob("*.pdf")))
print(f">>> INPUT final: {total} PDFs")
