#!/usr/bin/env python3
"""_poc_build_isr_v2.py — variante refinada del enriquecedor jerarquico ($0).
Cambios vs v1:
  (a) inyecta SOLO el nivel-hoja (Seccion, o Capitulo si no hay Seccion) — el nivel
      DISCRIMINATIVO — no la cadena generica Titulo/Capitulo (que es ruido comun a
      miles de chunks y diluye).
  (b) repite el titulo-hoja 2x al frente del texto (peso BM25 sin cambiar el modelo).
Reusa vectores prod para todo lo no-ISR. Reescribe 07-index/FISCAL-SAT-POC/.
"""
import json, re, unicodedata, shutil
from pathlib import Path
import faiss
from sentence_transformers import SentenceTransformer
ROOT=Path("/home/leoncio13_/code/paso-cero")
SRC=ROOT/"07-index"/"FISCAL-SAT"; DST=ROOT/"07-index"/"FISCAL-SAT-POC"
PDF=ROOT/"01-ocr"/"_input_bak_fiscal"/"Ley_ISR.pdf"
MODEL="paraphrase-multilingual-MiniLM-L12-v2"; DIM=384
def norm(s):
    s=unicodedata.normalize("NFKD",str(s)); return "".join(c for c in s if not unicodedata.combining(c)).lower()

def mapa_hoja():
    import pdfplumber
    with pdfplumber.open(str(PDF)) as p:
        full="\n".join((pg.extract_text() or "") for pg in p.pages)
    hdr=re.compile(r"(?im)^\s*(SECCI[OÓ]N|CAP[IÍ]TULO|T[IÍ]TULO)\s+([IVXLCDM]+|\d+)\b[ \t]*\n+([A-ZÁÉÍÓÚÑ][^\n]{3,120})")
    heads=[]
    for m in hdr.finditer(full):
        tipo=m.group(1).upper().translate(str.maketrans("ÍÓ","IO"))
        tit=re.sub(r"\s+"," ",m.group(3)).strip()
        tit=re.split(r"\b(Secci|Cap|T[ií]tul|Art)[a-z]*\s+(adicionad|reformad|derogad)",tit)[0].strip()
        heads.append((tipo,tit,m.start()))
    art=re.compile(r"(?im)^Art(?:i|í)culo\s+(\d+[oO°]?\.?(?:-[A-Za-z])?(?:\s+(?:Bis|Ter))?)")
    mp={}
    for m in art.finditer(full):
        lbl=re.sub(r"\s+"," ",m.group(1).strip().rstrip(".").replace("o.","").replace("O.","")).strip()
        pos=m.start(); vig={}
        for tipo,tit,hp in heads:
            if hp<pos: vig[tipo]=tit
        hoja=vig.get("SECCION") or vig.get("CAPITULO") or vig.get("TITULO")
        if lbl and lbl not in mp and hoja: mp[lbl]=hoja
    return mp

def variants(a):
    a=str(a).strip(); return {x for x in (a,a.rstrip("."),a.replace(" ","")) if x}

def main():
    regs=json.load(open(SRC/"metadata.json")); info=json.load(open(SRC/"index_info.json"))
    index=faiss.read_index(str(SRC/"faiss_index.bin")); n=index.ntotal
    mp=mapa_hoja(); print("articulos con hoja:",len(mp),"| 113-G ->",mp.get("113-G"))
    vect=index.reconstruct_n(0,n).astype("float32")
    nr=[dict(r) for r in regs]
    isr=[i for i,r in enumerate(nr) if norm(r.get("documento",""))=="ley_isr"]
    txts=[]; rows=[]; ap=0
    for i in isr:
        r=nr[i]; hoja=None
        for v in variants(r.get("articulo","")):
            if v in mp: hoja=mp[v]; break
        if not hoja: continue
        ap+=1
        r["texto"]=f"{hoja}. {hoja}.\n{r['texto']}"           # hoja repetida 2x (peso BM25)
        r["contexto_global"]=f"{r.get('contexto_global','')}\nTema: {hoja}".strip()
        base=r["contexto_global"].strip()
        te=f"{base}\n\n{r['texto']}".strip()
        tags=r.get("tags_contextuales",[])
        if tags: te+="\n\n[Conceptos relacionados: "+", ".join(tags)+"]"
        txts.append(te); rows.append(i)
    print("ISR con hoja aplicada:",ap)
    modelo=SentenceTransformer(MODEL)
    nv=modelo.encode(txts,batch_size=32,convert_to_numpy=True,normalize_embeddings=True,show_progress_bar=False).astype("float32")
    for row,vec in zip(rows,nv): vect[row]=vec
    for r in nr: r["ciudad"]="FISCAL-SAT-POC"
    if DST.exists(): shutil.rmtree(DST)
    DST.mkdir(parents=True)
    idx2=faiss.IndexFlatIP(DIM); idx2.add(vect)
    faiss.write_index(idx2,str(DST/"faiss_index.bin"))
    json.dump(nr,open(DST/"metadata.json","w"),ensure_ascii=False,indent=2)
    info2=dict(info); info2["nota_poc"]="v2 hoja-only x2"
    json.dump(info2,open(DST/"index_info.json","w"),ensure_ascii=False,indent=2)
    if (SRC/"rag_config.json").exists(): shutil.copy(SRC/"rag_config.json",DST/"rag_config.json")
    print("OK v2 escrito:",idx2.ntotal,"vectores")
if __name__=="__main__": main()
