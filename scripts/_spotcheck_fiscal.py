import json, re
meta = json.load(open("/home/leoncio13_/code/paso-cero/07-index/FISCAL-SAT/metadata.json"))
print("total registros:", len(meta))

# Documentos presentes
from collections import Counter
docs = Counter(r.get("documento","") for r in meta)
print("\n=== documentos ===")
for d,n in sorted(docs.items()):
    print(f"  {d:40s} {n}")

# Calidad global: corte a media frase, ruido, sin articulo
def corta(t):
    t=(t or "").rstrip()
    t=re.sub(r"(?i)\s*(?:art[íi]culo|p[áa]rrafo|fracci[óo]n|inciso)?\s*(?:reformad[oa]|adicionad[oa]|derogad[oa])?(?:\s+(?:mediante|por)\s+[^\n]*?)?\s*DOF\s*[\d./-]+\.?\s*$","",t).rstrip()
    return bool(t) and t[-1] not in ".;:!?)]\"'\u00bb"
# metadata no guarda 'texto' completo? revisar campos
sample = meta[0]
print("\n=== campos de un registro ===")
print(list(sample.keys()))

# articulo poblado?
sin_art = sum(1 for r in meta if not r.get("articulo"))
print(f"\nsin articulo: {sin_art} ({sin_art/len(meta)*100:.1f}%)")
camara = sum(1 for r in meta if "CAMARA DE DIPUTADOS DEL H" in (r.get("contexto_global","")+r.get("texto_embedding","")).upper())
print("ruido CAMARA header:", camara)

# spot checks: articulos clave por documento
def buscar(doc_sub, art):
    hits=[r for r in meta if doc_sub.lower() in r.get("documento","").lower() and str(r.get("articulo",""))==art]
    return hits
for doc, art, label in [("Codigo_Fiscal","69","69-B CFF (contexto)"),
                        ("Ley_ISR","27","Art.27 LISR"),
                        ("Ley_IVA","2","Art.2 LIVA"),
                        ("Reglamento_LIVA","","RLIVA (existe doc)")]:
    hits=[r for r in meta if doc.lower() in r.get("documento","").lower()]
    con_art=[r for r in hits if str(r.get("articulo",""))==art] if art else hits
    print(f"\n[{label}] doc chunks={len(hits)}  art'{art}' chunks={len(con_art)}")
    if con_art:
        print("   ejemplo articulo:", repr(con_art[0].get("articulo")), "| tipo:", con_art[0].get("tipo"))
