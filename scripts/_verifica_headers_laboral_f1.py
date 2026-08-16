#!/usr/bin/env python3
"""Verifica vigencia y estructura de los PDFs nuevos de LABORAL."""
import os, sys, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import fitz

RAW = os.path.join(ROOT, "corpus", "LABORAL", "raw_pdfs")
PDFS_NUEVOS = [
    "OIT_C029_TrabajoForzoso.pdf",
    "OIT_C087_LibertadSindical.pdf",
    "OIT_C098_NegociacionColectiva.pdf",
    "OIT_C100_IgualdadRemuneracion.pdf",
    "OIT_C105_AbolicionTrabajoForzoso.pdf",
    "OIT_C111_NoDiscriminacion.pdf",
    "OIT_C138_EdadMinima.pdf",
    "OIT_C182_PeoresFormasTrabajoInfantil.pdf",
    "LFPED.pdf",
    "LFPDPPP.pdf",
]

PAT_REFORMA = re.compile(r'(última reforma|DOF)[:\s]+(\d{2}-\d{2}-\d{4}|\d{4})', re.I)
PAT_ART     = re.compile(r'art[ií]culo\s+\d+', re.I)
PAT_NUM     = re.compile(r'^\d+\.\d+', re.M)  # para convenios OIT con numerales

print(f"{'PDF':<45} {'pp':>5}  {'arts/nums':>9}  vigencia")
print("-" * 80)
for fn in PDFS_NUEVOS:
    path = os.path.join(RAW, fn)
    if not os.path.exists(path):
        print(f"  {fn:<45} FALTA")
        continue
    doc = fitz.open(path)
    texto3 = "".join(doc[i].get_text() for i in range(min(3, len(doc))))
    texto_todo = "".join(page.get_text() for page in doc)
    m_vig = PAT_REFORMA.search(texto3)
    vigencia = m_vig.group(0) if m_vig else "(buscar manual)"
    n_arts = len(PAT_ART.findall(texto_todo))
    n_nums = len(PAT_NUM.findall(texto_todo))
    indicador = f"{n_arts} art" if n_arts > 5 else f"{n_nums} num (OIT-style)"
    print(f"  {fn:<45} {len(doc):>5}  {indicador:>9}  {vigencia}")
