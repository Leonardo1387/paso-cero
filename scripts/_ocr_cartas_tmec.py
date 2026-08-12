#!/usr/bin/env python
"""OCR de las 8 cartas paralelas MX-US del T-MEC (PDFs escaneados, 0 chars nativos).
Genera:
  - PDF con capa de texto INVISIBLE buscable (sobre la imagen original) -> el pipeline
    lo lee con fitz.get_text() igual que un PDF nativo.
  - sidecar .txt por carta (para verificacion humana).
Respalda los originales en T-MEC/_sin_ocr/ (NO borra nada).
EasyOCR GPU, idiomas es+en (cartas bilingues). $ = computo local, sin API.
"""
import fitz  # PyMuPDF
import easyocr
import glob, os, shutil, sys, time

BASE = "/home/leoncio13_/code/paso-cero/corpus/COMEX/raw_pdfs/T-MEC"
BACKUP = os.path.join(BASE, "_sin_ocr")
TXTDIR = os.path.join(BASE, "_ocr_txt")
DPI = 300
ZOOM = DPI / 72.0  # matriz de render

os.makedirs(BACKUP, exist_ok=True)
os.makedirs(TXTDIR, exist_ok=True)

cartas = sorted(glob.glob(os.path.join(BASE, "*Carta*MXUS*.pdf")))
print(f"Cartas a procesar: {len(cartas)}")

print("Inicializando EasyOCR (es+en, GPU)...", flush=True)
reader = easyocr.Reader(['es', 'en'], gpu=True, verbose=False)

total_chars = 0
for pdf_path in cartas:
    name = os.path.basename(pdf_path)
    t0 = time.time()
    # respaldar original una sola vez
    bkp = os.path.join(BACKUP, name)
    if not os.path.exists(bkp):
        shutil.copy2(pdf_path, bkp)

    src = fitz.open(pdf_path)
    out = fitz.open()  # nuevo PDF de salida
    carta_text_parts = []

    for pno in range(src.page_count):
        page = src[pno]
        rect = page.rect  # puntos PDF
        # render a imagen alta resolucion
        pix = page.get_pixmap(matrix=fitz.Matrix(ZOOM, ZOOM))
        img_bytes = pix.tobytes("png")

        # OCR con bounding boxes (coords en pixeles de la imagen)
        results = reader.readtext(img_bytes)  # [(bbox, text, conf), ...]

        # crear pagina de salida del mismo tamano, con la imagen de fondo
        newpage = out.new_page(width=rect.width, height=rect.height)
        newpage.insert_image(rect, pixmap=pix)

        sx = rect.width / pix.width   # escala px->pt
        sy = rect.height / pix.height
        page_lines = []
        for bbox, text, conf in results:
            if not text.strip():
                continue
            xs = [p[0] for p in bbox]; ys = [p[1] for p in bbox]
            x0, y0 = min(xs) * sx, min(ys) * sy
            x1, y1 = max(xs) * sx, max(ys) * sy
            h_pt = max(4.0, (y1 - y0) * 0.9)
            # texto INVISIBLE (render_mode=3) posicionado sobre la imagen -> buscable
            try:
                newpage.insert_text(
                    fitz.Point(x0, y1 - (y1 - y0) * 0.2),
                    text, fontsize=h_pt, color=(0, 0, 0),
                    render_mode=3, overlay=True,
                )
            except Exception:
                pass
            page_lines.append(text)
        carta_text_parts.append("\n".join(page_lines))

    # guardar sidecar txt
    full_text = ("\n\n----- PAGINA -----\n\n".join(carta_text_parts)).strip()
    total_chars += len(full_text)
    txt_path = os.path.join(TXTDIR, name.replace(".pdf", ".txt"))
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(full_text)

    # sobrescribir el PDF in situ con la version buscable
    tmp = pdf_path + ".tmp"
    out.save(tmp, deflate=True, garbage=4)
    out.close(); src.close()
    os.replace(tmp, pdf_path)

    # verificar que ahora SI extrae texto
    chk = fitz.open(pdf_path)
    got = len("".join(pg.get_text() for pg in chk).strip())
    chk.close()
    print(f"  {name:42s} chars_ocr={len(full_text):6d} chars_verif={got:6d}  {time.time()-t0:5.1f}s", flush=True)

print(f"\nTOTAL chars OCR: {total_chars}")
print(f"Originales respaldados en: {BACKUP}")
print(f"Sidecars txt en: {TXTDIR}")
