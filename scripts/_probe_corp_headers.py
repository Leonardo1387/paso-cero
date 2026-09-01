#!/usr/bin/env python3
"""Fase 0/1 CORPORATIVO — verificacion de vigencia de los 11 PDFs raw ($0, sin API)."""
import re, sys
import fitz

PDFS = {
    "CCom":   ("Código de Comercio", None),
    "CFPC":   ("Código Federal de Procedimientos Civiles", None),
    "LCM":    ("Ley de Concursos Mercantiles", None),
    "LFCE":   ("Ley Federal de Competencia Económica", None),
    "LFPPI":  ("Ley Federal de Protección a la Propiedad Industrial", None),
    "LGSC":   ("Ley General de Sociedades Cooperativas", None),
    "LGSM":   ("Ley General de Sociedades Mercantiles", None),
    "LGTOC":  ("Ley General de Títulos y Operaciones de Crédito", None),
    "LIC":    ("Ley de Instituciones de Crédito", None),
    "LIE":    ("Ley de Inversión Extranjera", None),
    "LMV":    ("Ley del Mercado de Valores", None),
}

BASE = "/home/leoncio13_/code/paso-cero/corpus/CORPORATIVO/raw_pdfs/"
PAT = re.compile(
    r'(?:[ÚU]ltima\s+Reforma|TEXTO\s+VIGENTE\s+[ÚU]ltima\s+Reforma|Nueva\s+Ley\s+DOF|DOF)[:\s-]*'
    r'(\d{2}[-/]\d{2}[-/]\d{4}|\d{4})',
    re.I)
PAT_NUEVA = re.compile(r'(Nueva\s+Ley\s+DOF)[:\s-]*(\d{2}[-/]\d{2}[-/]\d{4})', re.I)

print(f"{'DOC':6} {'pp':>5}  VIGENCIA ENCONTRADA")
for clave, (nombre, _) in PDFS.items():
    path = BASE + clave + ".pdf"
    try:
        doc = fitz.open(path)
    except Exception as e:
        print(f"{clave:6} ERROR: {e}")
        continue
    texto = ""
    for i in range(min(4, len(doc))):
        texto += doc[i].get_text()
    m_ult = None
    for m in PAT.finditer(texto[:6000]):
        m_ult = m.group(0)
    print(f"{clave:6} {len(doc):>5}  {m_ult if m_ult else '!! SIN FECHA DOF EN PRIMERAS 4pp'}")
    # primera linea util para identificar el titulo real del doc
    lineas = [l.strip() for l in texto.split("\n") if l.strip()]
    titulo = " | ".join(lineas[:3])[:140]
    print(f"       header: {titulo}")
    doc.close()
