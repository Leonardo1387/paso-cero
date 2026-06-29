import json, re, uuid
from pathlib import Path
from datetime import datetime
import numpy as np, faiss
from sentence_transformers import SentenceTransformer

BASE = Path.home()/"code/paso-cero"
MD   = BASE/"derechos_ciudadanos.md"
OUT  = BASE/"07-index/DERECHOS-CIUDADANOS"
OUT.mkdir(parents=True, exist_ok=True)
MODEL = "paraphrase-multilingual-MiniLM-L12-v2"

texto = MD.read_text(encoding="utf-8")
# partir por headers de articulo (descarta el preambulo y la tabla final)
partes = re.split(r"\n##\s+CPEUM Art[íi]culo\s+", texto)
secciones = partes[1:]  # [0] es el preambulo
chunks = []
for i, sec in enumerate(secciones, start=1):
    # corta la "Tabla de referencia" si se colo en la ultima seccion
    sec = sec.split("\n## Tabla de referencia")[0].strip()
    # numero de articulo = primer token (1o, 8o, 11, 109, 115, 133...)
    m = re.match(r"([0-9]+o?)", sec)
    art = m.group(1) if m else str(i)
    cuerpo = "CPEUM Artículo " + sec
    chunks.append({"articulo": art, "texto": cuerpo})

EXPECTADO = ['1o','8o','11','14','16','17','21','22','109','115','133']
arts = [c["articulo"] for c in chunks]
assert len(chunks) == 11, f"esperaba 11 articulos, hay {len(chunks)}: {arts}"
assert arts == EXPECTADO, f"orden/arts inesperado: {arts}"

modelo = SentenceTransformer(MODEL)
vecs = modelo.encode([c["texto"] for c in chunks], convert_to_numpy=True,
                     normalize_embeddings=True).astype("float32")
index = faiss.IndexFlatIP(vecs.shape[1])
index.add(vecs)
faiss.write_index(index, str(OUT/"faiss_index.bin"))

now = datetime.now().isoformat()
meta = []
for n, c in enumerate(chunks, start=1):
    meta.append({
        "id": str(uuid.uuid4()),
        "documento": "derechos_ciudadanos",
        "tipo_documento": "constitucion",
        "source_path": str(MD),
        "ciudad": "DERECHOS-CIUDADANOS",
        "num_chunk": n, "total_chunks": len(chunks),
        "articulo": c["articulo"], "fraccion": "", "capitulo": "",
        "chunking_strategy": "structure_aware",
        "contexto_global": f"Documento: derechos_ciudadanos\nTipo: constitucion\nArticulo CPEUM: {c['articulo']}",
        "owner": "Equipo Paso Cero", "version": "1.0", "sensitivity": "interno",
        "tags": ["constitucion","derechos","transito"], "tags_contextuales": [],
        "language": "es", "fecha_creacion": now,
        "texto": c["texto"],
    })
(OUT/"metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
(OUT/"index_info.json").write_text(json.dumps({
    "modelo_embedding": MODEL, "dimension": int(vecs.shape[1]),
    "tipo_indice": "IndexFlatIP", "normalizacion": "L2 (coseno)",
    "total_vectores": len(chunks), "total_documentos": 1,
    "ciudades": ["DERECHOS-CIUDADANOS"], "chunk_size_config": 1400,
    "overlap_config": 160, "quality_gates": "ok",
    "busqueda_hibrida": "FAISS vectorial + BM25 en search.py",
    "cache_semantico": "pendiente",
    "faiss_bin": str(OUT/"faiss_index.bin"),
    "metadata_json": str(OUT/"metadata.json"),
    "fecha_indexacion": now,
}, ensure_ascii=False, indent=2), encoding="utf-8")
print("OK DERECHOS-CIUDADANOS:", len(chunks), "chunks; arts:", arts)
