#!/usr/bin/env python3
"""P1 COMEX: ingesta fisica + manifiesto. $0. Copia corpus fuente al proyecto y
genera manifiesto CSV con sha256, paginas, naturaleza (A/B/C) y flags."""
import os, csv, hashlib, shutil, re, sys

SRC = "/mnt/c/Users/Admin/Documents/leyes para genera carta porte"
DST = "/home/leoncio13_/code/paso-cero/01-ocr/input/comex"
MANIFEST = "/home/leoncio13_/code/paso-cero/01-ocr/input/comex/_MANIFIESTO_COMEX.csv"

os.makedirs(DST, exist_ok=True)

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def pdf_pages(path):
    try:
        import PyPDF2
        return len(PyPDF2.PdfReader(path).pages)
    except Exception:
        return ""

CAT_EXT = {".xls", ".xlsx"}
PLANTILLA_EXT = {".xsd", ".wsdl", ".xslt", ".txt"}

def naturaleza(name, ext):
    n = name.lower()
    # B: catalogos/claves -> JSON determinista
    if ext in CAT_EXT:
        return "B"
    if n.startswith("c_") or "catalogo" in n or "apendice" in n or "apéndice" in n:
        return "B"
    # C: plantillas/esquemas de salida
    if ext in PLANTILLA_EXT:
        return "C"
    if "modelo_m1" in n or "estandar" in n or "estándar" in n or "matriz" in n or "layout" in n:
        return "C"
    # A: normativo (leyes, reglas, boletines, manuales, guias, tratados)
    return "A"

def es_anticipada(name):
    n = name.lower()
    return bool(re.search(r"(rmf|rgce|rmrgce|resolucion.*miscelanea|resolucion.*general)", n))

def fecha_en_nombre(name):
    m = re.search(r"(20\d{6}|20\d{2}[-_]\d{2}[-_]\d{2}|20\d{2})", name)
    return m.group(1) if m else ""

rows = []
copied = 0
for root, dirs, files in os.walk(SRC):
    for fn in files:
        sp = os.path.join(root, fn)
        rel = os.path.relpath(sp, SRC)
        # preserva subcarpetas (WSDL/XSD VUCEM)
        dp = os.path.join(DST, rel)
        os.makedirs(os.path.dirname(dp), exist_ok=True)
        try:
            shutil.copy2(sp, dp)
            copied += 1
        except Exception as e:
            print("ERR copiando", rel, e, file=sys.stderr)
            continue
        ext = os.path.splitext(fn)[1].lower()
        nat = naturaleza(fn, ext)
        pages = pdf_pages(dp) if ext == ".pdf" else ""
        rows.append({
            "ruta_rel": rel,
            "nombre": fn,
            "ext": ext,
            "bytes": os.path.getsize(dp),
            "paginas": pages,
            "naturaleza": nat,
            "anticipada": "SI" if es_anticipada(fn) else "NO",
            "fecha_nombre": fecha_en_nombre(fn),
            "vigente": "REVISAR",  # se decide en P4
            "sha256": sha256(dp),
        })

rows.sort(key=lambda r: (r["naturaleza"], r["ruta_rel"].lower()))
with open(MANIFEST, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

from collections import Counter
cnt = Counter(r["naturaleza"] for r in rows)
ext_cnt = Counter(r["ext"] for r in rows)
print(f"COPIADOS: {copied} archivos a {DST}")
print(f"MANIFIESTO: {MANIFEST} ({len(rows)} filas)")
print("NATURALEZA:", dict(cnt), "(A=normativo B=catalogo C=plantilla)")
print("ANTICIPADAS:", sum(1 for r in rows if r["anticipada"] == "SI"))
print("EXT:", dict(ext_cnt.most_common()))
print("PDFs sin paginas (posible cifrado/da\u00f1o):",
      [r["nombre"] for r in rows if r["ext"] == ".pdf" and r["paginas"] == ""][:10])
