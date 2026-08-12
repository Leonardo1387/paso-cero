#!/usr/bin/env python3
"""P3 COMEX: catalogos .xls/.xlsx -> JSON determinista. $0.
ESTE es el activo mas valioso: claves de pedimento, INCOTERM, pais, moneda,
fraccion/NICO, catalogos Carta Porte 3.1. NUNCA van a FAISS: lookup exacto.
Cada hoja -> un JSON {columnas, filas:[{col:val}], meta}. Tambien un indice."""
import os, csv, json, sys, re

ROOT = "/home/leoncio13_/code/paso-cero"
SRC = f"{ROOT}/01-ocr/input/comex"
MANIFEST = f"{SRC}/_MANIFIESTO_COMEX.csv"
OUT = f"{ROOT}/data/comex/catalogos"
os.makedirs(OUT, exist_ok=True)

def read_xls(path):
    """Devuelve dict {hoja: [ [celdas...], ... ]}"""
    ext = os.path.splitext(path)[1].lower()
    sheets = {}
    if ext == ".xlsx":
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        for ws in wb.worksheets:
            rows = []
            for row in ws.iter_rows(values_only=True):
                rows.append(["" if c is None else str(c).strip() for c in row])
            sheets[ws.title] = rows
        wb.close()
    else:  # .xls
        import xlrd
        wb = xlrd.open_workbook(path)
        for ws in wb.sheets():
            rows = []
            for ri in range(ws.nrows):
                rows.append([str(ws.cell_value(ri, ci)).strip() for ci in range(ws.ncols)])
            sheets[ws.name] = rows
    return sheets

def find_header(rows):
    """Heuristica: primera fila con >=2 celdas no vacias que parezca encabezado."""
    for i, r in enumerate(rows[:15]):
        nonempty = [c for c in r if c]
        if len(nonempty) >= 2:
            return i
    return 0

def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:60] or "hoja"

rows = list(csv.DictReader(open(MANIFEST, encoding="utf-8")))
targets = [r for r in rows if r["naturaleza"] == "B" and r["ext"] in (".xls", ".xlsx")]

indice = []
ok = err = 0
for r in targets:
    sp = os.path.join(SRC, r["ruta_rel"])
    base = slug(os.path.splitext(r["nombre"])[0])
    try:
        sheets = read_xls(sp)
    except Exception as e:
        err += 1
        print(f"ERROR {r['nombre']}: {e}", file=sys.stderr)
        continue
    for sheet_name, data in sheets.items():
        if not data:
            continue
        hi = find_header(data)
        header = [c or f"col{j}" for j, c in enumerate(data[hi])]
        # dedup headers
        seen = {}
        cols = []
        for c in header:
            if c in seen:
                seen[c] += 1
                cols.append(f"{c}_{seen[c]}")
            else:
                seen[c] = 0
                cols.append(c)
        registros = []
        for dr in data[hi + 1:]:
            if not any(dr):
                continue
            rec = {cols[j]: (dr[j] if j < len(dr) else "") for j in range(len(cols))}
            registros.append(rec)
        if not registros:
            continue
        fname = f"{base}__{slug(sheet_name)}.json"
        payload = {
            "meta": {
                "fuente": r["ruta_rel"], "sha256": r["sha256"],
                "hoja": sheet_name, "columnas": cols,
                "n_registros": len(registros),
                "tipo": "catalogo_determinista",
            },
            "registros": registros,
        }
        json.dump(payload, open(os.path.join(OUT, fname), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        indice.append({"archivo": fname, "fuente": r["nombre"], "hoja": sheet_name,
                       "columnas": cols, "n_registros": len(registros)})
        ok += 1

json.dump(indice, open(os.path.join(OUT, "_INDICE_CATALOGOS.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
print(f"JSON generados: {ok} hojas | ERRORES: {err}")
print(f"Salida: {OUT}")
print(f"Indice: {OUT}/_INDICE_CATALOGOS.json ({len(indice)} entradas)")
tot = sum(e["n_registros"] for e in indice)
print(f"Total registros deterministas: {tot}")
for e in sorted(indice, key=lambda x: -x["n_registros"])[:12]:
    print(f"  {e['n_registros']:>7} reg  {e['archivo']}")
