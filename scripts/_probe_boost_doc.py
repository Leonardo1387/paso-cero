# -*- coding: utf-8 -*-
"""Verificación $0 del BOOST POR DOCUMENTO NOMBRADO (handoff #11, §6).
No gasta API: solo import, detección de docs, y efecto sobre un `registros` real.
Uso: venv/bin/python scripts/_probe_boost_doc.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
from router import documentos_nombrados as dn

FALLOS = 0
def check(nombre, cond, extra=""):
    global FALLOS
    ok = "OK  " if cond else "FALLO"
    if not cond:
        FALLOS += 1
    print(f"  [{ok}] {nombre}{('  ' + extra) if extra else ''}")

print("=" * 70)
print("(a) import search")
import search  # noqa
check("import search sin error", True)

print("(b) detección query -> docs esperados")
CASOS = [
    # (query, rama, matcher que DEBE aparecer)
    ("Con base en la Ley del Impuesto al Valor Agregado y el Código Fiscal de la Federación", "FISCAL-SAT", "Ley_IVA"),
    ("recurso donde el SAT rechazó deducciones alegando EFO artículo 69-B del Código Fiscal", "FISCAL-SAT", "Codigo_Fiscal_Federacion"),
    ("plazo para restablecer los sellos según la Resolución Miscelánea Fiscal RMF vigente", "FISCAL-SAT", "RMF_2026-DOF-28122025"),
    ("responsabilidad solidaria socio liquidador Código Fiscal de la Federación", "FISCAL-SAT", "Codigo_Fiscal_Federacion"),
    ("devolución de saldo a favor de IVA Ley del Impuesto al Valor Agregado", "FISCAL-SAT", "Ley_IVA"),
    ("PAMA subvaluación Ley Aduanera su Reglamento y las Reglas Generales de Comercio Exterior RGCE", "COMEX", "Ley_Aduanera"),
    ("certificación IVA/IEPS Anexo 24 de las RGCE causales de cancelación", "COMEX", "Anexo24delasRGCEpara2026"),
    ("verificación de origen T-MEC autopartes valor de contenido regional", "COMEX", "TMEC_*"),
    ("clasificación arancelaria dudosa LIGIE Notas Explicativas Ley Aduanera", "COMEX", "DOF_LIGIE"),
    ("regularización de maquinaria Ley Aduanera y las RGCE vigentes", "COMEX", "Ley_Aduanera"),
]
for q, rama, esperado in CASOS:
    docs = dn.detectar_docs_nombrados(q, rama)
    check(f"[{rama}] '{q[:45]}...'", esperado in docs, f"-> {sorted(docs)}")

print("(c) gate: rama vial u otra -> set vacío (pipeline idéntico)")
for rama in ["CDMX", "GUADALAJARA", "MONTERREY", "CARRETERAS-FEDERAL", ""]:
    docs = dn.detectar_docs_nombrados("me multaron por exceso de velocidad en la carretera", rama)
    check(f"rama '{rama}' -> vacío", docs == set(), f"-> {sorted(docs)}")

print("(c2) gate: query FISCAL que NO nombra ley -> set vacío")
docs = dn.detectar_docs_nombrados("tengo un problema con una autoridad y no sé qué hacer", "FISCAL-SAT")
check("query sin ley nombrada -> vacío", docs == set(), f"-> {sorted(docs)}")

print("(d) doc_coincide: exacto / prefijo / contiene")
check("exacto Ley_IVA", dn.doc_coincide("Ley_IVA", {"Ley_IVA"}))
check("prefijo TMEC_*", dn.doc_coincide("TMEC_04_ESP_Reglas_de_Origen_CLEAN_Junio_2020", {"TMEC_*"}))
check("contiene *delasRGCEpara2026*", dn.doc_coincide("Anexo1delasRGCEpara2026", {"*delasRGCEpara2026*"}))
check("NO coincide RMF con Ley_IVA", not dn.doc_coincide("RMF_2026", {"Ley_IVA"}))

print("(e) efecto real sobre registros: idx del doc nombrado existen en la rama")
for rama, matcher_query, matcher in [
    ("FISCAL-SAT", "Ley del Impuesto al Valor Agregado", "Ley_IVA"),
    ("COMEX", "Ley Aduanera", "Ley_Aduanera"),
]:
    meta = json.load(open(f"07-index/{rama}/metadata.json", encoding="utf-8"))
    regs = meta if isinstance(meta, list) else meta.get("registros") or meta.get("chunks") or meta
    docs_boost = dn.detectar_docs_nombrados(matcher_query, rama)
    n = sum(1 for r in regs if dn.doc_coincide(r.get("documento", ""), docs_boost))
    check(f"[{rama}] '{matcher}' -> {n} chunks priorizables", n > 0, f"docs_boost={sorted(docs_boost)}")

print("=" * 70)
print(f"RESULTADO: {'TODO VERDE' if FALLOS == 0 else str(FALLOS) + ' FALLOS'}")
sys.exit(1 if FALLOS else 0)
