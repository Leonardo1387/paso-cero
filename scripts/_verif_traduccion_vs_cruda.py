#!/usr/bin/env python3
"""_verif_traduccion_vs_cruda.py — CORRIDA CON API KEY (autorizada por el usuario).
Aisla si la TRADUCCION Haiku (query_juridica_loop) degrada el retrieval de tesis.
Para cada query real:
  1. Traduce con Haiku (_traducir_query_a_juridico_escudo)  [GASTA ~1 Haiku]
  2. Recupera tesis con la query CRUDA y con la query TRADUCIDA (ambas $0 tras traducir)
  3. Compara las claves/rubros de las 2 tesis dentro de CUOTA en cada caso.
Veredicto: si la CRUDA trae la tesis correcta y la TRADUCIDA no -> culpable = traduccion.
Requiere ANTHROPIC_API_KEY en el entorno.
"""
import os, sys
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
KEY = os.environ.get("ANTHROPIC_API_KEY", "")
assert KEY, "FALTA ANTHROPIC_API_KEY"
import search

def top2_tesis(rama, q):
    t = search._recuperar_tesis_juris(rama, q)
    out = []
    for x in t[:2]:
        r = x["chunk"]
        out.append((r.get("clave",""), r.get("texto","")[:75].replace(chr(10)," ")))
    return out

CASOS = [
    ("FISCAL-SAT", "embargo precautorio",
     "Estoy redactando un amparo indirecto contra un embargo precautorio de cuentas bancarias realizado durante una visita domiciliaria. Con base en el CFF, su reglamento y las tesis o jurisprudencias del Tribunal Federal de Justicia Administrativa (TFJA) aplicables, que criterios demuestran que la autoridad violo el principio de excepcionalidad y proporcionalidad de esta medida?"),
    ("FISCAL-SAT", "materialidad 69-B",
     "Estoy preparando un recurso de revocacion por un credito fiscal donde el SAT rechazo nuestras deducciones alegando que el proveedor es un EFO. Con base en el Codigo Fiscal de la Federacion y citando explicitamente los criterios jurisprudenciales recientes de la SCJN o del TFJA sobre la materialidad de las operaciones, que pruebas documentales son indispensables para desvirtuar la presuncion del articulo 69-B?"),
    ("COMEX", "cancelacion IVA/IEPS Anexo 24",
     "Estoy en auditoria preventiva para una maquiladora con retornos fuera de tiempo, proxima a renovar su Certificacion IVA/IEPS. Con base en la Ley Aduanera, el Anexo 24 y los criterios de los tribunales colegiados sobre la cancelacion de programas de fomento, cuales son las causales exactas de cancelacion y como me defiendo legalmente antes del inicio de facultades?"),
]
for rama, etiqueta, q in CASOS:
    print("\n" + "="*100)
    print(f"[{rama}] {etiqueta}")
    trad = search._traducir_query_a_juridico_escudo(q, KEY)
    print(f"  QUERY CRUDA     : {q[:80]}...")
    print(f"  QUERY TRADUCIDA : {trad[:110]}")
    print(f"  {'-'*40}")
    print(f"  TESIS con query CRUDA (lo que el path $0 usa):")
    for cl, tx in top2_tesis(rama, q):
        print(f"      + {cl!r}  {tx}")
    print(f"  TESIS con query TRADUCIDA (lo que PRODUCCION usa):")
    for cl, tx in top2_tesis(rama, trad):
        print(f"      + {cl!r}  {tx}")
print("\n" + "="*100)
