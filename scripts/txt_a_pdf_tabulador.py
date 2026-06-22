"""Convierte el tabulador .txt -> PDF para que el pipeline (fase 2, glob *.pdf) lo ingiera.
Preserva las tablas como texto plano legible. $0 (reportlab local)."""
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from pathlib import Path

src = Path("tabulador_servicios_auxiliares_art62.txt")
out = Path("tabulador_servicios_auxiliares_art62.pdf")
lineas = src.read_text(encoding="utf-8").splitlines()
c = canvas.Canvas(str(out), pagesize=letter)
W, H = letter
x = 2 * cm
y = H - 2 * cm
c.setFont("Helvetica", 9)
for ln in lineas:
    if y < 2 * cm:
        c.showPage()
        c.setFont("Helvetica", 9)
        y = H - 2 * cm
    c.drawString(x, y, ln[:110])
    y -= 0.45 * cm
c.save()
print("OK ->", out, out.stat().st_size, "bytes")
