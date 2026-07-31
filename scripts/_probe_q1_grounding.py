import json, re, sys
sys.path.insert(0,"/home/leoncio13_/code/paso-cero")
import search as S

meta=json.load(open("/home/leoncio13_/code/paso-cero/07-index/COMEX/metadata.json"))
# construir los mismos chunks que llegan al generador (top-12 fusion Q1, ya verificados)
# reusamos la fusion: tomamos los chunks TMEC_04 art 4.5/4.19/4.2 como en el top-12 real
idxs=[]
want=[("TMEC_04","TMEC4-4.5"),("TMEC_04","TMEC4-4.19"),("TMEC_04","TMEC4-4.2"),("TMEC_04","TMEC4-4.15")]
picked=[]
for r in meta:
    art=str(r.get("articulo",""))
    if "TMEC_04" in str(r.get("documento","")) and art in ("TMEC4-4.5","TMEC4-4.19","TMEC4-4.2","TMEC4-4.15"):
        picked.append(r)
    if len(picked)>=8: break
chunks=[{"chunk":r,"rerank_score":8.0} for r in picked]
print("chunks de prueba (art):",[c["chunk"]["articulo"] for c in chunks])

# respuestas realistas que el Sonnet generaria (citando el articulo)
for resp in [
 "El VCR minimo para autopartes es 70% por costo neto. La formula es VCR=(CN-VMNO)/CN x100. FUENTE: Art. 4.5 — T-MEC",
 "Se aplica salto arancelario o VCR segun el Anexo 4-B. FUENTE: Artículo 4.19 del T-MEC.",
]:
    # extraccion cruda como la hace el guard
    arts_raw=set(re.findall(r"(?:art(?:iculo)?\.?\s*)(\d+)", S._normalizar_para_match(resp), re.I))
    g=S.validar_groundedness(query="Q1 VCR automotriz T-MEC", chunks=chunks, respuesta=resp, api_key="", ciudad="COMEX")
    print("\nRESP:",resp[:60])
    print("  arts_en_respuesta(cruda regex):",arts_raw)
    print("  guard.grounded=",g.get("grounded"),"| metodo=",g.get("metodo"))
    print("  razon:",g.get("razon"))

print("\n"+"="*70)
print("ANTI-FUGA (deben SEGUIR bloqueados tras R1e):")
# Caso A: cita un capitulo T-MEC ausente del contexto (solo hay TMEC4-* en chunks)
# Sonnet cita 'Art. 9' -> deberia NO matchear (no hay TMEC9-* en el contexto)
casos_fuga=[
 ("cita capitulo T-MEC ausente (Art. 9, contexto solo TMEC4)",
  "El requisito sanitario aplica. FUENTE: Art. 9 del T-MEC."),
 ("cita articulo inventado Art. 999",
  "El VCR es 200%. FUENTE: Art. 999 del T-MEC."),
]
for tag,resp in casos_fuga:
    g=S.validar_groundedness(query="Q1 VCR", chunks=chunks, respuesta=resp, api_key="", ciudad="COMEX")
    veredicto="OK-BLOQUEA" if not g.get("grounded") else ">>> FUGA! permitio <<<"
    print(f"\n  [{tag}]")
    print(f"    grounded={g.get('grounded')} metodo={g.get('metodo')} -> {veredicto}")
    print(f"    razon: {g.get('razon')}")
