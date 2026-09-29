#!/usr/bin/env python3
"""_append_fiscal_anexo2.py — APPEND Anexo 2 RMF 2026 (Trámites Fiscales) a FISCAL-SAT.

Handoff _32 §3.4 / resumen de sesión 28-sep: la RMF 2026 (9608 chunks) ya está
indexada, pero su ANEXO 2 (fichas de trámite 1/CFF..200/CFF, 670 págs, DOF
29-12-2025 ed. vespertina) NO — por eso V5 declinaba el "paso a paso" de la
ficha 41/CFF / 42/CFF (17-H Bis).

Origen: https://dof.gob.mx/2025/SHCP/SHCP_291225_VES.pdf (curl -k, TLS expirado DOF).
Texto nativo extraído con fitz y sin encabezados repetidos de página →
corpus/FISCAL/raw_pdfs/Anexo2_RMF_2026_texto.txt (2.86M chars, 670 págs).

CHUNKING POR FICHA (NO camino ley_mx — el doc no tiene "Artículo N"):
  - 314 fichas detectadas con el orden del TOC + scan secuencial (rechazando
    cross-references: línea con “ ” o "del presente Anexo").
  - Cada ficha se parte en sub-chunks de ~2400 chars en frontera de párrafo.
  - articulo = id de ficha (ej "42/CFF"); capitulo = título de la ficha.
  - contexto_global incluye Documento/Tipo/Ciudad/Ficha/Título (mismo formato
    que el resto de FISCAL-SAT para que el reranker/guardrails no se confundan).

NUNCA rebuild. Dry-run por defecto; --commit aplica.
Gates: 314 fichas == 314; ntotal==len(metadata) antes/después;
articulo_vacio=0; backup .bak_anexo2_<ts>.
"""
from __future__ import annotations
import os, sys, re, json, uuid, shutil, datetime, argparse
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pipeline as P
import faiss
from sentence_transformers import SentenceTransformer

RAMA = "FISCAL-SAT"
TXT = os.path.join(ROOT, "corpus", "FISCAL", "raw_pdfs", "Anexo2_RMF_2026_texto.txt")
PDF = os.path.join(ROOT, "corpus", "FISCAL", "raw_pdfs", "Anexo2_RMF_2026.pdf")
IDX = os.path.join(ROOT, "07-index", "FISCAL-SAT")
DOC_ID = "Anexo2_RMF_2026"
MAX_CHUNK = 2400

# cuerpo empieza tras el TOC (primera ficha real 1/CFF...Trámite en pos ~57346)
CUERPO_INI_PAT = re.compile(r"\n\s*(\d{1,3}/[A-Z]{2,6})\s+[^\n]+\n\s*Trámite\s*\n")


def detectar_fichas(texto: str):
    """Devuelve [(ficha_id, titulo, inicio, fin)] en orden de documento."""
    m = CUERPO_INI_PAT.search(texto)
    if not m:
        raise RuntimeError("no se encontró el inicio del cuerpo (patrón N/SUF + Trámite)")
    cuerpo_ini = m.start()
    cuerpo = texto[cuerpo_ini:]
    toc = list(dict.fromkeys(re.findall(r"\n\s*(\d{1,3}/[A-Z]{2,6})\s*\n", texto[:cuerpo_ini])))
    pos_prev = 0
    headers = []
    for fid in toc:
        pat = re.compile(r"(?:^|\n)\s*" + re.escape(fid) + r"\s+(\S[^\n]*)")
        ok = None
        for mm in pat.finditer(cuerpo, pos_prev):
            title_line = mm.group(1)
            # rechazar cross-references (no son inicio de ficha)
            if "\u201c" in title_line or "\u201d" in title_line or "del presente Anexo" in title_line:
                continue
            ok = mm
            break
        if not ok:
            raise RuntimeError(f"GATE: ficha {fid} no localizada en el cuerpo")
        titulo = ok.group(1).strip().rstrip(".")
        headers.append((fid, titulo, cuerpo_ini + ok.start()))
        pos_prev = ok.start() + 10
    # fin de cada ficha = inicio de la siguiente (o EOF)
    out = []
    for i, (fid, titulo, ini) in enumerate(headers):
        fin = headers[i + 1][2] if i + 1 < len(headers) else len(texto)
        out.append((fid, titulo, ini, fin))
    return out


def partir_ficha(texto_ficha: str):
    """Parte el texto de una ficha en sub-chunks <= MAX_CHUNK en frontera de párrafo."""
    parrafos = [p for p in re.split(r"\n\s*\n", texto_ficha) if p.strip()]
    piezas, actual = [], ""
    for p in parrafos:
        candidato = (actual + "\n\n" + p) if actual else p
        if len(candidato) <= MAX_CHUNK:
            actual = candidato
        else:
            if actual:
                piezas.append(actual)
            # párrafo gigante: cortarlo duro
            while len(p) > MAX_CHUNK:
                piezas.append(p[:MAX_CHUNK])
                p = p[MAX_CHUNK:]
            actual = p
    if actual:
        piezas.append(actual)
    return piezas


def limpiar(texto: str) -> str:
    texto = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", texto)
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return "\n".join(l.rstrip() for l in texto.splitlines()).strip()


def build_chunks():
    with open(TXT, encoding="utf-8") as f:
        texto = f.read()
    fichas = detectar_fichas(texto)
    assert len(fichas) == 314, f"GATE: se esperaban 314 fichas, hay {len(fichas)}"
    registros = []
    ts = datetime.datetime.utcnow().isoformat()
    for fid, titulo, ini, fin in fichas:
        texto_ficha = limpiar(texto[ini:fin])
        piezas = partir_ficha(texto_ficha)
        for j, pieza in enumerate(piezas):
            cg = (f"Documento: {DOC_ID}\nTipo: anexo_rmf\nCiudad: {RAMA}\n"
                  f"Ficha: {fid}\nTitulo: {titulo}\nParte: {j+1}/{len(piezas)}")
            reg = {
                "id": str(uuid.uuid4()),
                "documento": DOC_ID,
                "tipo_documento": "anexo_rmf",
                "tipo": "ficha_tramite",
                "source_path": PDF,
                "ciudad": RAMA,
                "num_chunk": len(registros),
                "total_chunks": None,  # se fija al final
                "offset_inicio": ini,
                "offset_fin": fin,
                "chars": len(pieza),
                "chunking_strategy": "ficha_anexo2",
                "capitulo": "",
                "articulo": fid,
                "fraccion": "",
                "contexto_global": cg,
                "owner": "Equipo Paso Cero",
                "version": "1.0",
                "sensitivity": "interno",
                "tags": ["fiscal", "tramite", "rmf2026", "anexo2"],
                "tags_contextuales": [],
                "language": "es",
                "fecha_creacion": ts,
                "texto": pieza,
            }
            registros.append(reg)
    for r in registros:
        r["total_chunks"] = len(registros)
    return registros


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit", action="store_true")
    args = parser.parse_args()

    faiss_path = os.path.join(IDX, "faiss_index.bin")
    meta_path = os.path.join(IDX, "metadata.json")
    info_path = os.path.join(IDX, "index_info.json")
    index = faiss.read_index(faiss_path)
    with open(meta_path) as f:
        metadata = json.load(f)
    with open(info_path) as f:
        info = json.load(f)

    print(f"ESTADO PREVIO: faiss ntotal={index.ntotal} | metadata regs={len(metadata)}")
    docs_previos = sorted({r.get("documento") for r in metadata})
    print(f"  docs previos ({len(docs_previos)}): {docs_previos}")
    assert index.ntotal == len(metadata), "INTEGRIDAD FALLA antes de empezar"
    if DOC_ID in docs_previos:
        print(f"[SKIP] {DOC_ID} ya indexado. Nada que hacer.")
        return

    nuevos = build_chunks()
    art_vacios = sum(1 for r in nuevos if not r["articulo"].strip())
    txt_cortos = sum(1 for r in nuevos if r["chars"] < 50)
    print(f"  [{DOC_ID}] fichas=314 chunks={len(nuevos)} | articulo_vacio={art_vacios} | chunks<50chars={txt_cortos}")
    if art_vacios > 0:
        raise ValueError(f"GATE: {art_vacios} chunks con articulo vacio")

    if not args.commit:
        print("\nDRY-RUN — pasa --commit para aplicar el APPEND.")
        return

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    for ext in ("faiss_index.bin", "metadata.json", "index_info.json"):
        src = os.path.join(IDX, ext)
        shutil.copy(src, src + f".bak_anexo2_{ts}")
    print(f"\nbackup creado: *.bak_anexo2_{ts}")

    model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
    textos_emb = [
        P._normalizar_texto_corpus(r["contexto_global"] + "\n\n" + r["texto"])
        for r in nuevos
    ]
    vecs = model.encode(textos_emb, normalize_embeddings=True,
                        batch_size=64, show_progress_bar=True).astype("float32")
    print(f"vectores nuevos: {vecs.shape}")
    index.add(vecs)
    metadata.extend(nuevos)

    assert index.ntotal == len(metadata), \
        f"INTEGRIDAD FALLA post-APPEND: faiss={index.ntotal} != meta={len(metadata)}"
    print(f"OK APPEND: faiss ntotal={index.ntotal} | metadata regs={len(metadata)}")

    docs_final = sorted({r.get("documento") for r in metadata})
    print(f"  docs={len(docs_final)}: {docs_final}")

    faiss.write_index(index, faiss_path)
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    info["total_vectores"] = index.ntotal
    info["total_documentos"] = len(docs_final)
    info["fecha_indexacion"] = datetime.datetime.utcnow().isoformat()
    with open(info_path, "w") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)

    print(f"\nINTEGRIDAD FINAL OK. Backup: 07-index/FISCAL-SAT/*.bak_anexo2_{ts}")


if __name__ == "__main__":
    main()
