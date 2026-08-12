#!/usr/bin/env python3
"""P2 COMEX: extraccion de texto. $0, sin OCR (corpus texto nativo).
Extrae naturaleza A (PDF/DOCX) a .md en 02-consolidate/output/comex/.
Detecta PDFs que salgan casi vacios (candidatos a OCR en el futuro)."""
import os, csv, sys, json, re

ROOT = "/home/leoncio13_/code/paso-cero"
SRC = f"{ROOT}/01-ocr/input/comex"
MANIFEST = f"{SRC}/_MANIFIESTO_COMEX.csv"
OUT = f"{ROOT}/02-consolidate/output/comex"
os.makedirs(OUT, exist_ok=True)

def extract_pdf(path):
    try:
        import pdfplumber
        parts = []
        with pdfplumber.open(path) as pdf:
            for pg in pdf.pages:
                parts.append(pg.extract_text() or "")
        return "\n\n".join(parts)
    except Exception:
        try:
            import PyPDF2
            r = PyPDF2.PdfReader(path)
            return "\n\n".join((p.extract_text() or "") for p in r.pages)
        except Exception as e:
            return f"__ERROR__ {e}"

def extract_docx(path):
    try:
        import docx
        d = docx.Document(path)
        return "\n".join(p.text for p in d.paragraphs)
    except Exception as e:
        return f"__ERROR__ {e}"

rows = list(csv.DictReader(open(MANIFEST, encoding="utf-8")))
targets = [r for r in rows if r["naturaleza"] == "A" and r["ext"] in (".pdf", ".docx")]

report = []
ok = err = sparse = 0
for i, r in enumerate(targets, 1):
    safe0 = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.splitext(r["nombre"])[0])[:120]
    outp = os.path.join(OUT, safe0 + ".md")
    if os.path.exists(outp) and os.path.getsize(outp) > 200:
        print(f"[{i}/{len(targets)}] SKIP (ya existe) {r['nombre']}", flush=True)
        ok += 1
        continue
    print(f"[{i}/{len(targets)}] extrayendo {r['nombre']} ({r['bytes']} bytes)...", flush=True)
    sp = os.path.join(SRC, r["ruta_rel"])
    text = extract_pdf(sp) if r["ext"] == ".pdf" else extract_docx(sp)
    if text.startswith("__ERROR__"):
        err += 1
        report.append({"nombre": r["nombre"], "estado": "ERROR", "chars": 0, "detalle": text[:120]})
        continue
    chars = len(text.strip())
    pages = int(r["paginas"]) if r["paginas"].isdigit() else 0
    density = (chars / pages) if pages else chars
    flag = "OK"
    if r["ext"] == ".pdf" and pages and density < 80:
        flag = "SPARSE_OCR?"  # muy poco texto por pagina -> posible escaneo
        sparse += 1
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.splitext(r["nombre"])[0])[:120]
    with open(os.path.join(OUT, safe + ".md"), "w", encoding="utf-8") as f:
        f.write(f"<!-- fuente: {r['ruta_rel']} sha256={r['sha256'][:16]} paginas={r['paginas']} -->\n\n")
        f.write(text)
    ok += 1
    report.append({"nombre": r["nombre"], "estado": flag, "chars": chars,
                   "paginas": r["paginas"], "dens_char_pag": round(density, 1)})

json.dump(report, open(f"{OUT}/_REPORTE_EXTRACCION.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
print(f"EXTRAIDOS OK: {ok} | ERRORES: {err} | SPARSE(posible OCR): {sparse}")
print(f"Salida .md en {OUT}")
if sparse:
    print("SPARSE:", [x["nombre"] for x in report if x["estado"] == "SPARSE_OCR?"])
if err:
    print("ERRORES:", [(x["nombre"], x["detalle"]) for x in report if x["estado"] == "ERROR"])
