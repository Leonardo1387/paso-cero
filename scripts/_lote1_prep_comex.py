#!/usr/bin/env python3
"""LOTE 1 COMEX (#84) — prepara SOLO material de PROSA para FAISS.
Dato duro (tarifas/fracciones/catalogos) NO entra aqui: ruta determinista.
- Copia PDFs prosa de la carpeta fuente Windows a corpus/COMEX/raw_pdfs/
- Convierte las 21 Notas Nacionales .DOCX a PDF de texto (la fase 1 solo lee *.pdf)
- Emite manifiesto JSON con los nombres para ROOT_INCLUDE.
$0: sin API, solo archivos.
"""
import os, json, shutil, glob
from pathlib import Path
import fitz
from docx import Document

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "corpus/COMEX/raw_pdfs"
SRC = Path("/mnt/c/Users/Admin/Documents/leyes para genera carta porte")
RAW.mkdir(parents=True, exist_ok=True)

# --- PDFs PROSA -> FAISS (copiar tal cual desde la fuente) ---
PROSA_PDFS = [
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
    # Anexos RGCE 2026 clasificados PROSA (dato duro excluido)
    "Anexo1delasRGCEpara2026.pdf", "Anexo2delasRGCEpara2026.pdf",
    "Anexo3delasRGCEpara2026.pdf", "Anexo4delasRGCEpara2026.pdf",
    "Anexo5delasRGCEpara2026.pdf", "Anexo6delasRGCEpara2026.pdf",
    "Anexo11delasRGCEpara2026.pdf", "Anexo12delasRGCEpara2026.pdf",
    "Anexo15delasRGCEpara2026.pdf", "Anexo16delasRGCEpara2026.pdf",
    "Anexo18delasRGCEpara2026.pdf", "Anexo19delasRGCEpara2026.pdf",
    "Anexo22delasRGCEpara2026.pdf", "Anexo25delasRGCEpara2026.pdf",
    "Anexo26delasRGCEpara2026.pdf", "Anexo30delasRGCEpara2026.pdf",
]

# --- Notas Nacionales TIGIE (.DOCX -> PDF de texto) -> FAISS ---
DOCX_NN = sorted(glob.glob(str(SRC / "NNSECCION*.DOCX")) + glob.glob(str(SRC / "NNSECCION*.docx")))

def slug_nn(fname: str) -> str:
    """Nombre PDF limpio y estable para una Nota Nacional."""
    base = os.path.basename(fname)
    up = base.upper()
    # extraer romano de seccion
    import re
    m = re.search(r"NNSECCION[_]?([IVX]+)", up)
    rom = m.group(1) if m else "X"
    return f"NotasNacionalesTIGIE_Seccion{rom}.pdf"

def docx_to_pdf(src_docx: str, dst_pdf: Path):
    d = Document(src_docx)
    paras = [p.text for p in d.paragraphs]
    # incluir texto de tablas si las hay
    for t in d.tables:
        for row in t.rows:
            cells = [c.text.strip() for c in row.cells]
            if any(cells):
                paras.append(" | ".join(cells))
    texto = "\n".join(x for x in paras if x is not None)
    doc = fitz.open()
    fontsize = 10
    margin = 50
    page_w, page_h = 595, 842  # A4
    rect = fitz.Rect(margin, margin, page_w - margin, page_h - margin)
    # paginar: insert_textbox devuelve <0 si no cupo; troceamos por bloques
    remaining = texto
    while True:
        page = doc.new_page(width=page_w, height=page_h)
        rc = page.insert_textbox(rect, remaining, fontsize=fontsize, fontname="helv")
        if rc >= 0:
            break
        # no cupo todo: reducir mitad hasta que quepa, insertar y continuar
        lo, hi = 0, len(remaining)
        fit = 0
        while lo < hi:
            mid = (lo + hi) // 2
            doc.delete_page(len(doc) - 1)
            page = doc.new_page(width=page_w, height=page_h)
            r2 = page.insert_textbox(rect, remaining[:mid], fontsize=fontsize, fontname="helv")
            if r2 >= 0:
                fit = mid; lo = mid + 1
            else:
                hi = mid
        # page ahora tiene remaining[:fit] (ultimo intento con lo=fit+1 pudo fallar) -> re-render seguro
        doc.delete_page(len(doc) - 1)
        page = doc.new_page(width=page_w, height=page_h)
        page.insert_textbox(rect, remaining[:fit], fontsize=fontsize, fontname="helv")
        remaining = remaining[fit:]
        if not remaining.strip():
            break
    doc.save(str(dst_pdf))
    doc.close()
    return len(paras)

report = {"copied_pdf": [], "missing_pdf": [], "docx_to_pdf": [], "root_include": []}

for name in PROSA_PDFS:
    s = SRC / name
    if not s.exists():
        report["missing_pdf"].append(name); continue
    shutil.copy2(s, RAW / name)
    report["copied_pdf"].append(name)
    report["root_include"].append(name)

for dx in DOCX_NN:
    out = slug_nn(dx)
    npar = docx_to_pdf(dx, RAW / out)
    # verificar legibilidad
    rt = fitz.open(str(RAW / out))
    chars = len(rt[0].get_text())
    rt.close()
    report["docx_to_pdf"].append({"src": os.path.basename(dx), "pdf": out, "paras": npar, "pg0_chars": chars})
    report["root_include"].append(out)

print(json.dumps(report, ensure_ascii=False, indent=2))
