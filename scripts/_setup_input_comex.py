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

# --- LOTE 1 COMEX (#84): SOLO PROSA -> FAISS. Dato duro (tarifas/fracciones/
#     catalogos c_*/tabuladores .xlsx) NO va aqui: ruta determinista. ---
LOTE1_COMEX = [
    # LIGIE en prosa (Notas Nacionales DOF + Reglas Grales/Complementarias).
    # OJO: LIGIE_Unificada_TIGIE (tarifa 1315pg) queda FUERA = dato duro.
    "DOF_LIGIE.pdf",
    "REGLASGENERALES-FEB24-LIGIE_20240228-20240228.pdf",
    "REGLASCOMPLEMENTARIAS-LIGIE_20240228-20240228.pdf",
    "Ley_Comercio_Exterior.pdf",
    "Instructivo_ComplementoCartaPorte_Aereo_31.pdf",
    "Instructivo_ComplementoCartaPorte_Autotransporte_31.pdf",
    "Instructivo_ComplementoCartaPorte_Ferroviario_31.pdf",
    "Instructivo_ComplementoCartaPorte_Maritimo_31.pdf",
    "guia-completo-carta-porte.pdf",
    "Anexo_20_Guia_de_llenado_CFDI.pdf",
    "Anexo24delasRGCEpara2026.pdf",
    # Anexos RGCE 2026 clasificados PROSA (los de tablas de fracciones se excluyen)
    "Anexo1delasRGCEpara2026.pdf", "Anexo2delasRGCEpara2026.pdf",
    "Anexo3delasRGCEpara2026.pdf", "Anexo4delasRGCEpara2026.pdf",
    "Anexo5delasRGCEpara2026.pdf", "Anexo6delasRGCEpara2026.pdf",
    "Anexo11delasRGCEpara2026.pdf", "Anexo12delasRGCEpara2026.pdf",
    "Anexo15delasRGCEpara2026.pdf", "Anexo16delasRGCEpara2026.pdf",
    "Anexo18delasRGCEpara2026.pdf", "Anexo19delasRGCEpara2026.pdf",
    "Anexo22delasRGCEpara2026.pdf", "Anexo25delasRGCEpara2026.pdf",
    "Anexo26delasRGCEpara2026.pdf", "Anexo30delasRGCEpara2026.pdf",
    # 21 Notas Nacionales TIGIE (convertidas .DOCX -> PDF de texto por _lote1_prep_comex.py)
    "NotasNacionalesTIGIE_SeccionI.pdf", "NotasNacionalesTIGIE_SeccionII.pdf",
    "NotasNacionalesTIGIE_SeccionIII.pdf", "NotasNacionalesTIGIE_SeccionIV.pdf",
    "NotasNacionalesTIGIE_SeccionV.pdf", "NotasNacionalesTIGIE_SeccionVI.pdf",
    "NotasNacionalesTIGIE_SeccionVII.pdf", "NotasNacionalesTIGIE_SeccionVIII.pdf",
    "NotasNacionalesTIGIE_SeccionIX.pdf", "NotasNacionalesTIGIE_SeccionX.pdf",
    "NotasNacionalesTIGIE_SeccionXI.pdf", "NotasNacionalesTIGIE_SeccionXII.pdf",
    "NotasNacionalesTIGIE_SeccionXIII.pdf", "NotasNacionalesTIGIE_SeccionXIV.pdf",
    "NotasNacionalesTIGIE_SeccionXV.pdf", "NotasNacionalesTIGIE_SeccionXVI.pdf",
    "NotasNacionalesTIGIE_SeccionXVII.pdf", "NotasNacionalesTIGIE_SeccionXVIII.pdf",
    "NotasNacionalesTIGIE_SeccionXIX.pdf", "NotasNacionalesTIGIE_SeccionXX.pdf",
    "NotasNacionalesTIGIE_SeccionXXI.pdf",
]
# --- NOMs SCFI de etiquetado/info comercial (HANDOFF_CORPUS_2026-08-06_1 TAREA A).
#     6 NOMs -> se suman al indice COMEX (122 -> 128 docs). El chunker COMEX
#     (_chunk_comex_core.clasificar) las rutea a 'rgce' (numeral-aware) o 'prosa'
#     con articulo SIEMPRE poblado (NOM050SCFI2004-<num> / NOM024SCFI2013-sN), asi
#     que NO requieren el _preprocess_noms.py vial (ese solo detecta SCT 012/014/015/068/087).
NOMS_SCFI_COMEX = [
    "NOM_004_SCFI_2006.pdf", "NOM_015_SCFI_2007.pdf", "NOM_024_SCFI_2013.pdf",
    "NOM_050_SCFI_2004.pdf", "NOM_051_SCFI_SSA1_2010.pdf", "NOM_141_SSA1_SCFI_2012.pdf",
]
ROOT_INCLUDE = ROOT_INCLUDE + LOTE1_COMEX + NOMS_SCFI_COMEX

# LIGIE_TIGIE.pdf / LIGIE_DOF.pdf = TARIFA tabular (dato duro) -> siguen excluidos.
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
