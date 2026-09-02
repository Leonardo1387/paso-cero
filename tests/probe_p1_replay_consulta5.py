#!/usr/bin/env python3
"""
probe_p1_replay_consulta5.py  ($0, sin API)

PROPOSITO (FIX #29 / HANDOFF _8, PATRON 1): validar EMPIRICAMENTE el falso-grounding
por referencia cruzada antes de tocar validar_groundedness. Replay de la consulta 5
del log real (deduccion marketing / art.27 LISR) que estampo "FUENTE: Art. 80 Ley ISR".

METODO ($0): reconstruye el pool exacto de chunks desde 07-index/FISCAL-SAT/metadata.json
usando chunks_ids del log, y reproduce SOLO la Capa 1 local de validar_groundedness
(extraer_ids_de_texto + expandir_conjunto + interseccion), SIN llamar a Haiku/Sonnet.

Imprime:
  - la respuesta real y los IDs que cita,
  - de que (documento, articulo) sale cada numero citado,
  - si el "80" que se cita como FUENTE existe SOLO como cita-cruzada en OTRO documento.
"""
import json, re, sys

REPO = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, REPO)
from router.legal_ids import extraer_ids_de_texto, expandir_conjunto, formas_comparables

def cargar_consulta5():
    rows = [json.loads(l) for l in open(f"{REPO}/logs/consultas_legal.jsonl") if l.strip()]
    return rows[-13:][4]  # consulta 5 del handoff

def cargar_metadata_fiscal():
    with open(f"{REPO}/07-index/FISCAL-SAT/metadata.json") as fh:
        data = json.load(fh)
    # metadata.json puede ser lista de chunks o dict; indexar por id
    if isinstance(data, dict) and "chunks" in data:
        items = data["chunks"]
    elif isinstance(data, dict):
        # dict id->chunk o dict con lista
        items = list(data.values()) if all(isinstance(v, dict) for v in data.values()) else data
    else:
        items = data
    idx = {}
    for c in items:
        if isinstance(c, dict):
            cid = c.get("id") or c.get("chunk_id") or c.get("uuid")
            if cid:
                idx[str(cid)] = c
    return idx

def main():
    r = cargar_consulta5()
    resp = r.get("respuesta", "")
    cids = r.get("chunks_ids", [])
    idx = cargar_metadata_fiscal()

    print("="*78)
    print("PROBE P1 — replay consulta 5 (falso-grounding por referencia cruzada)")
    print("="*78)
    print(f"QUERY: {r.get('query','')[:140]}")
    print(f"chunks_ids: {len(cids)} | encontrados en metadata: {sum(1 for c in cids if str(c) in idx)}")
    print()
    print("--- RESPUESTA (verbatim) ---")
    print(resp)
    print("--- FIN RESPUESTA ---\n")

    # 1) IDs que cita la respuesta
    ids_resp = extraer_ids_de_texto(resp)
    print(f"IDs citados por la respuesta (extraer_ids_de_texto): {sorted(ids_resp)}")

    # 2) reconstruir arts_en_contexto TAL COMO lo hace validar_groundedness:
    #    (a) labels 'articulo' de cada chunk  (b) numeros [art N] en el texto
    _PAT_ART_TEXTO = re.compile(r"\[\s*art\.?\s*(\d+)", re.I)
    arts_ctx = set()
    art_origen = {}  # articulo-label -> (documento, articulo)
    for cid in cids:
        c = idx.get(str(cid))
        if not c:
            continue
        art = str(c.get("articulo", "")).strip()
        doc = str(c.get("documento", "")).strip()
        if art:
            arts_ctx.add(art)
            art_origen.setdefault(art, (doc, art))
        for m in _PAT_ART_TEXTO.finditer(c.get("texto", "") or ""):
            arts_ctx.add(m.group(1))

    arts_ctx_exp = expandir_conjunto(arts_ctx)
    ids_resp_exp = expandir_conjunto(ids_resp)
    inter = ids_resp_exp & arts_ctx_exp
    print(f"arts_en_contexto (labels+[artN], SIN documento): {sorted(arts_ctx)}")
    print(f"interseccion respuesta∩contexto (expandida): {sorted(inter)}")
    print()

    # 3) EL PUNTO DE P1: buscar el '80' citado como FUENTE. ¿De donde sale?
    print("--- ANALISIS DEL '80' (la FUENTE afirmada) ---")
    cita_80 = bool(re.search(r"\b80\b", resp))
    print(f"la respuesta menciona '80': {cita_80}")
    label_80 = "80" in arts_ctx
    print(f"'80' es LABEL articulo de algun chunk recuperado: {label_80}")
    # buscar '80' como cita-cruzada dentro del TEXTO de algun chunk
    cruzados = []
    for cid in cids:
        c = idx.get(str(cid))
        if not c:
            continue
        txt = c.get("texto", "") or ""
        for m in re.finditer(r"art[íi]culo\s+80\b", txt, re.I):
            frag = txt[max(0, m.start()-30):m.start()+80].replace("\n", " ")
            cruzados.append((str(cid), c.get("documento",""), c.get("articulo",""), frag))
    if cruzados:
        print("'80' aparece como CITA-CRUZADA dentro del texto de:")
        for cid, doc, art, frag in cruzados:
            print(f"  chunk {cid[:8]} doc={doc} art={art}")
            print(f"    …{frag}…")
    else:
        print("'80' NO aparece como cita-cruzada en el texto (revisar).")
    print()

    # 4) VEREDICTO del probe
    print("="*78)
    art27_recuperado = "27" in arts_ctx
    print(f"¿Se recupero el Art. 27 LISR (lo que pedia la query)? {art27_recuperado}")
    if cita_80 and not label_80 and cruzados:
        print("VEREDICTO P1 CONFIRMADO: la FUENTE '80' que la respuesta afirma NO es el")
        print("label de ningun chunk; solo existe como referencia cruzada dentro de")
        print("OTRO documento/articulo. Es MAL-ATRIBUCION de fuente, no alucinacion pura.")
    elif cita_80 and label_80:
        print("MATIZ: '80' SI es label de un chunk recuperado — revisar si es el doc correcto.")
    else:
        print("NO reproducido con estos datos — revisar extraccion.")
    print("="*78)

if __name__ == "__main__":
    main()
