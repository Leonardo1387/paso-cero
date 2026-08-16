#!/usr/bin/env python3
"""$0 probe: verifica header 'Ultima Reforma DOF' + estructura de los 3 PDFs RAW LABORAL."""
import fitz, re, os
base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "corpus", "LABORAL", "raw_pdfs")
ART_MX = re.compile(r"(?im)^\s*Art(?:i|\u00ed)culo\s+\d+")
for fn in ["LFTSE.pdf", "LISSSTE.pdf", "NOM-035-STPS-2018.pdf"]:
    d = fitz.open(os.path.join(base, fn))
    p0 = d[0].get_text()
    full = "".join(d[i].get_text() for i in range(min(3, d.page_count)))
    body = "".join(d[i].get_text() for i in range(d.page_count))
    m = re.findall(r"(?i)(?:[u\u00fa]ltima reforma|reforma)[^\n]{0,50}DOF[^\n]{0,25}", full)
    arts = len(ART_MX.findall(body))
    print("=" * 25, fn, "| pags:", d.page_count, "| chars:", len(body), "| Art.N heads:", arts)
    print("HEADER:", " | ".join(p0.split("\n")[:6]).strip()[:220])
    print("REFORMA:", (m[:2] or ["<none found>"]))
    print()
