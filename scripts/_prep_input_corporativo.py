"""Prepara 01-ocr/input para el build CORPORATIVO ($0).

1. Aparca TODOS los PDFs actuales del input (build COMEX/FISCAL previo) a
   01-ocr/_parqueo_comex_<ts>/ (gitignored).
2. Copia los 11 PDFs de corpus/CORPORATIVO/raw_pdfs con nombres descriptivos
   (el stem del PDF se convierte en el campo `documento` de la metadata,
   igual que el patrón FISCAL).
3. Imprime el inventario final.

Idempotente: si ya hay PDFs corporativos con esos nombres, no los duplica.
NO toca ningún índice FAISS vivo.
"""
import shutil
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent
INPUT = ROOT / "01-ocr" / "input"
CORPUS = ROOT / "corpus" / "CORPORATIVO" / "raw_pdfs"
PARQUEO = ROOT / "01-ocr" / f"_parqueo_pre_corporativo_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

# acrónimo raw -> nombre descriptivo (stem = campo `documento`)
MAP = {
    "CCom.pdf":   "Codigo_de_Comercio.pdf",
    "CFPC.pdf":   "Codigo_Federal_de_Procedimientos_Civiles.pdf",
    "LCM.pdf":    "Ley_de_Concursos_Mercantiles.pdf",
    "LFCE.pdf":   "Ley_Federal_de_Competencia_Economica.pdf",
    "LFPPI.pdf":  "Ley_Federal_de_Proteccion_a_la_Propiedad_Industrial.pdf",
    "LGSC.pdf":   "Ley_General_de_Sociedades_Cooperativas.pdf",
    "LGSM.pdf":   "Ley_General_de_Sociedades_Mercantiles.pdf",
    "LGTOC.pdf":  "Ley_General_de_Titulos_y_Operaciones_de_Credito.pdf",
    "LIC.pdf":    "Ley_de_Instituciones_de_Credito.pdf",
    "LIE.pdf":    "Ley_de_Inversion_Extranjera.pdf",
    "LMV.pdf":    "Ley_del_Mercado_de_Valores.pdf",
}

# 1. Aparcar lo que haya en input
pdfs_actuales = sorted(INPUT.glob("*.pdf"))
if pdfs_actuales:
    PARQUEO.mkdir(parents=True, exist_ok=True)
    for p in pdfs_actuales:
        shutil.move(str(p), str(PARQUEO / p.name))
    print(f"[1] Aparcados {len(pdfs_actuales)} PDFs previos -> {PARQUEO.name}/")
else:
    print("[1] Input ya estaba vacío, nada que aparcar")

# 2. Copiar corporativos con nombres descriptivos
copiados, saltados = 0, 0
for src_name, dst_name in MAP.items():
    src = CORPUS / src_name
    dst = INPUT / dst_name
    if not src.exists():
        print(f"    !! FALTA en raw_pdfs: {src_name}")
        continue
    if dst.exists():
        saltados += 1
        continue
    shutil.copy2(str(src), str(dst))
    copiados += 1
    print(f"    + {dst_name}")
print(f"[2] Corporativos: {copiados} copiados, {saltados} ya presentes")

# 3. Inventario final
final = sorted(INPUT.glob("*.pdf"))
print(f"[3] Input final: {len(final)} PDFs")
for p in final:
    print(f"    {p.stem}  ({p.stat().st_size//1024} KB)")
