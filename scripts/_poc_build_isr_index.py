#!/usr/bin/env python3
"""_poc_build_isr_index.py — NIVEL 1 PoC step 2 ($0, prod INTACTO).
Construye un indice de PRUEBA 07-index/FISCAL-SAT-POC/ identico a FISCAL-SAT salvo
que los chunks de Ley_ISR llevan su LINAJE JERARQUICO (Titulo/Capitulo/Seccion)
heredado por POSICION, antepuesto a `texto` y a `contexto_global`. Reusa los
vectores prod (faiss.reconstruct) para todo lo NO-ISR; solo re-encoda los ~2142
chunks de Ley_ISR. NO llama API. NO toca 07-index/FISCAL-SAT/.
"""
import json, re, unicodedata, shutil
from pathlib import Path
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

ROOT = Path("/home/leoncio13_/code/paso-cero")
SRC  = ROOT / "07-index" / "FISCAL-SAT"
DST  = ROOT / "07-index" / "FISCAL-SAT-POC"
PDF  = ROOT / "01-ocr" / "_input_bak_fiscal" / "Ley_ISR.pdf"
MODEL = "paraphrase-multilingual-MiniLM-L12-v2"
DIM = 384

def norm(s):
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()

def construir_mapa_linaje():
    """Parsea Ley_ISR.pdf y devuelve {articulo_label: linaje_str} por POSICION."""
    import pdfplumber
    with pdfplumber.open(str(PDF)) as p:
        full = "\n".join((pg.extract_text() or "") for pg in p.pages)

    # encabezados estructurales: "TITULO/CAPITULO/SECCION <rom/num>\n<TITULO MAYUS>"
    hdr_pat = re.compile(
        r"(?im)^\s*(SECCI[OÓ]N|CAP[IÍ]TULO|T[IÍ]TULO)\s+"
        r"([IVXLCDM]+|\d+)\b[ \t]*\n+([A-ZÁÉÍÓÚÑ][^\n]{3,120})"
    )
    headers = []
    for m in hdr_pat.finditer(full):
        tipo = m.group(1).upper().replace("Í", "I").replace("Ó", "O")
        num = m.group(2)
        tit = re.sub(r"\s+", " ", m.group(3)).strip()
        tit = re.split(r"\b(Secci|Cap|T[ií]tulo|Art)[a-z]*\s+(adicionad|reformad|derogad)", tit)[0].strip()
        headers.append((tipo, num, tit, m.start()))

    # headers de articulo (numerico, ordinal, sufijo) — capturamos el label como en el corpus
    art_pat = re.compile(r"(?im)^Art(?:i|í)culo\s+(\d+[oO°]?\.?(?:-[A-Za-z])?(?:\s+(?:Bis|Ter))?)")
    orden = {"TITULO": 0, "CAPITULO": 1, "SECCION": 2}
    mapa = {}
    for m in art_pat.finditer(full):
        raw = m.group(1)
        # normalizar label al estilo del metadata: "113-G", "5", "27 Bis"
        lbl = raw.strip().rstrip(".").replace("o.", "").replace("O.", "")
        lbl = re.sub(r"\s+", " ", lbl).strip()
        pos = m.start()
        vig = {}
        for tipo, num, tit, hpos in headers:
            if hpos < pos:
                vig[tipo] = f"{tipo.title()} {num} - {tit}"
        linaje = " / ".join(vig[k] for k in ("TITULO", "CAPITULO", "SECCION") if k in vig)
        # primera aparicion gana (header real del articulo); no sobreescribir
        if lbl and lbl not in mapa and linaje:
            mapa[lbl] = linaje
    return mapa

def label_variants(art):
    a = str(art).strip()
    out = {a}
    out.add(a.rstrip("."))
    out.add(a.replace(" ", ""))
    return {x for x in out if x}

def main():
    print("cargando prod metadata + faiss...")
    registros = json.load(open(SRC / "metadata.json"))
    info = json.load(open(SRC / "index_info.json"))
    index = faiss.read_index(str(SRC / "faiss_index.bin"))
    n = index.ntotal
    print(f"  {len(registros)} registros | {n} vectores")
    assert len(registros) == n, "metadata/faiss desalineados"

    print("parseando linaje jerarquico de Ley_ISR.pdf...")
    mapa = construir_mapa_linaje()
    print(f"  articulos con linaje: {len(mapa)}")
    # sanity: mostrar el linaje de 113-G
    for probe in ("113-G", "113-E", "146", "1"):
        print(f"    {probe}: {mapa.get(probe, '(sin linaje)')[:90]}")

    # reconstruir todos los vectores prod
    vect = index.reconstruct_n(0, n).astype("float32")

    # identificar chunks ISR y re-encodar con linaje
    modelo = None
    isr_idx = [i for i, r in enumerate(registros) if norm(r.get("documento", "")) == "ley_isr"]
    print(f"chunks Ley_ISR a re-encodar: {len(isr_idx)}")

    nuevos_registros = [dict(r) for r in registros]
    textos_reenc = []
    filas_reenc = []
    con_linaje = 0
    for i in isr_idx:
        r = nuevos_registros[i]
        art = r.get("articulo", "")
        linaje = None
        for v in label_variants(art):
            if v in mapa:
                linaje = mapa[v]; break
        if not linaje:
            continue  # sin linaje: dejar el vector prod intacto
        con_linaje += 1
        prefijo = f"[{linaje}]"
        # anteponer a texto (BM25) y a contexto_global (embedding)
        r["texto"] = f"{prefijo}\n{r['texto']}"
        r["contexto_global"] = f"{r.get('contexto_global','')}\nLinaje: {linaje}".strip()
        # texto_embedding igual que fase_7._texto_embedding
        base = r.get("contexto_global", "").strip()
        te = f"{base}\n\n{r['texto']}".strip() if base else r["texto"]
        tags = r.get("tags_contextuales", [])
        if tags:
            te = te + "\n\n[Conceptos relacionados: " + ", ".join(tags) + "]"
        textos_reenc.append(te)
        filas_reenc.append(i)

    print(f"chunks ISR con linaje aplicado: {con_linaje}")
    if textos_reenc:
        print("cargando modelo de embeddings (local, $0)...")
        modelo = SentenceTransformer(MODEL)
        print(f"re-encodando {len(textos_reenc)} textos...")
        nv = modelo.encode(textos_reenc, batch_size=32, convert_to_numpy=True,
                           normalize_embeddings=True, show_progress_bar=True).astype("float32")
        for row, vec in zip(filas_reenc, nv):
            vect[row] = vec

    # escribir indice POC
    if DST.exists():
        shutil.rmtree(DST)
    DST.mkdir(parents=True)
    idx2 = faiss.IndexFlatIP(DIM)
    idx2.add(vect)
    faiss.write_index(idx2, str(DST / "faiss_index.bin"))
    json.dump(nuevos_registros, open(DST / "metadata.json", "w"), ensure_ascii=False, indent=2)
    info2 = dict(info); info2["nota_poc"] = "FISCAL-SAT + linaje jerarquico Ley_ISR (PoC Nivel 1)"
    json.dump(info2, open(DST / "index_info.json", "w"), ensure_ascii=False, indent=2)
    # copiar los JSON auxiliares si existen (rag_config etc.) para paridad de pipeline
    for aux in ("rag_config.json",):
        if (SRC / aux).exists():
            shutil.copy(SRC / aux, DST / aux)
    print(f"\nOK indice POC escrito: {DST}  ({idx2.ntotal} vectores)")

if __name__ == "__main__":
    main()
