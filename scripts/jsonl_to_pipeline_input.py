#!/usr/bin/env python3
"""
jsonl_to_pipeline_input.py — Convierte corpus/<RAMA>_JURIS/raw/*.jsonl en chunks
listos para indexar (HANDOFF_CORPUS_2026-08-06_1 TAREA B).

DECISION DE DISENO (diverge del handoff literal, con razon):
  El handoff proponia JSONL -> .txt -> `pipeline.py --fase 1..5`. Pero la Fase 1 del
  pipeline SOLO lee *.pdf (pipeline.py L976: DIRS["ocr_input"].glob("*.pdf")), asi que
  el camino txt->fase1 NO funciona. Ademas una tesis es una UNIDAD ATOMICA CORTA
  (rubro + texto), NO un documento largo que haya que trocear: 1 tesis = 1 chunk es
  lo correcto (no partir un criterio a la mitad). Por eso construimos los chunks
  DIRECTAMENTE en 04-chunk-enrich/output/chunks/ (patron de _preprocess_noms._inyectar_curados)
  y despues corremos Fase 6 (quality) + Fase 7 (embeddings+FAISS) sobre <RAMA>-JURISPRUDENCIA.

METADATA por chunk (para search.py y el guardrail de groundedness):
  tipo="tesis"            -> gate en search.py + probe (c.get("tipo")=="tesis")
  articulo=<clave>        -> el guardrail de groundedness verifica citas (nunca vacio)
  organo, epoca, registro, clave, sala, materia, fechaPublicacion -> trazabilidad legal

Dos esquemas de origen (se normalizan aqui):
  SCJN: registro, rubro, texto, localizacion, claveTesis, epocaAbr, instanciaAbr, sala, materias
  TFJA: id_tesis, clave, rubro, texto(vacio), materia, sala_pleno, referencia, epoca, organo

Uso:
  venv/bin/python scripts/jsonl_to_pipeline_input.py --rama COMEX
  venv/bin/python scripts/jsonl_to_pipeline_input.py --rama FISCAL-SAT
(Normalmente lo invoca _build_juris.sh, que ademas limpia chunks_out y corre fase 7.)
"""
from __future__ import annotations
import argparse
import json
import re
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pipeline as P  # noqa: E402

# corpus/<DIR>_JURIS/raw/*.jsonl por rama
RAW_DIR = {
    "COMEX": ROOT / "corpus/COMEX_JURIS/raw",
    "FISCAL-SAT": ROOT / "corpus/FISCAL_JURIS/raw",
    "CORPORATIVO": ROOT / "corpus/CORPORATIVO_JURIS/raw",
    "LABORAL": ROOT / "corpus/LABORAL_JURIS/raw",
    "CONSUMIDOR": ROOT / "corpus/CONSUMIDOR_JURIS/raw",
}


def _g(d: dict, *keys, default=""):
    for k in keys:
        v = d.get(k)
        if v not in (None, "", "None"):
            return str(v).strip()
    return default


def _tesis_a_chunk(d: dict, rama: str, source_path: str) -> dict | None:
    rubro = _g(d, "rubro")
    texto_cuerpo = _g(d, "texto")
    if not rubro and not texto_cuerpo:
        return None

    clave = _g(d, "claveTesis", "clave", default="")
    registro = _g(d, "registro", "id_tesis", default="")
    organo = _g(d, "instanciaAbr", "organo", default="SCJN/TFJA")
    epoca = _g(d, "epocaAbr", "epoca", default="")
    sala = _g(d, "sala", "sala_pleno", default="")
    materia = _g(d, "materias", "materia", default="")
    fecha = _g(d, "fechaPublicacion", default="")
    localiz = _g(d, "localizacion", "referencia", default="")

    # tipo_documento: jurisprudencia (obligatoria) vs tesis aislada, por la clave (" J/").
    es_juris = bool(re.search(r"\bJ/", clave)) or "jurisprudencia" in sala.lower()
    tipo_documento = "jurisprudencia" if es_juris else "tesis_aislada"

    # articulo = identificador de la tesis (NUNCA vacio -> el guardrail no falso-veta).
    art_id = clave or (f"{organo}-{registro}" if registro else f"TESIS-{uuid.uuid4().hex[:8]}")

    # documento = identificador citable de la fuente.
    documento = clave or (f"{organo}_{registro}" if registro else art_id)

    # Cuerpo del chunk (lo que se cita Y se embebe). Para TFJA texto suele venir vacio;
    # el RUBRO ES el criterio y la clave permite al abogado ubicar la tesis completa.
    partes = [f"RUBRO: {rubro}"] if rubro else []
    if texto_cuerpo:
        partes.append(texto_cuerpo)
    meta_linea = " · ".join(x for x in (clave, organo, epoca, sala) if x)
    if meta_linea:
        partes.append(f"[Criterio: {meta_linea}]")
    if localiz:
        partes.append(f"Localizacion: {localiz}")
    texto = "\n\n".join(partes).strip()
    if len(texto) < P.MIN_CHUNK_CHARS:
        return None

    ciudad_norm = f"{rama}-JURISPRUDENCIA".upper()
    contexto_global = (
        f"Tesis: {clave}\nRegistro: {registro}\nOrgano: {organo}\n"
        f"Epoca: {epoca}\nMateria: {materia}\nTipo: {tipo_documento}"
    ).strip()
    texto_emb = f"{contexto_global}\n\n{texto}"
    cid = str(uuid.uuid4())

    return {
        "id": cid,
        "hash_contenido": P.md5_hash(texto),
        "source_path": source_path,
        "documento": documento,
        "tipo_documento": tipo_documento,
        "num_chunk": 0,
        "total_chunks": 1,
        "offset_inicio": 0,
        "offset_fin": len(texto),
        "chars": len(texto),
        "chunking_strategy": "tesis_atomica",
        "chunk_size_config": P.CHUNK_SIZE,
        "chunk_overlap_config": P.CHUNK_OVERLAP,
        "capitulo": "",
        "articulo": art_id,
        "fraccion": "",
        "tipo": "tesis",  # <- gate en search.py + probe
        "contexto_global": contexto_global,
        "owner": organo,
        "version": "1.0",
        "sensitivity": "publico",
        "tags": ["tesis", "jurisprudencia", rama.lower()],
        # metadata juridica extendida (trazabilidad legal)
        "organo": organo,
        "registro": registro,
        "clave": clave,
        "epoca": epoca,
        "sala": sala,
        "materia": materia,
        "fechaPublicacion": fecha,
        "process": "RAG-PasoCero",
        "department": "Legal",
        "language": "es",
        "ciudad": ciudad_norm,
        "tags_contextuales": [],
        "fecha_creacion": P.ts(),
        "texto": texto,
        "texto_embedding": texto_emb,
    }


def construir(rama: str) -> int:
    raw = RAW_DIR[rama]
    jsonls = sorted(raw.glob("*.jsonl"))
    if not jsonls:
        print(f"!!! No hay JSONL en {raw}")
        return 0

    chunks_dir = P.DIRS["chunks_out"]
    chunks_dir.mkdir(parents=True, exist_ok=True)
    indice = {"total_chunks": 0, "chunks": []}

    total = 0
    for jl in jsonls:
        n = 0
        for line in open(jl, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            chunk = _tesis_a_chunk(d, rama, str(jl.relative_to(ROOT)))
            if not chunk:
                continue
            out = chunks_dir / f"{chunk['id']}.json"
            json.dump(chunk, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            entrada = {k: v for k, v in chunk.items() if k != "texto"}
            entrada["archivo_chunk"] = out.name
            indice["chunks"].append(entrada)
            n += 1
        print(f"  {jl.name}: {n} tesis -> chunks")
        total += n

    indice["total_chunks"] = len(indice["chunks"])
    idx_path = chunks_dir / "chunks_index.json"
    json.dump(indice, open(idx_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f">>> {rama}: {total} chunks de tesis escritos en {chunks_dir}")
    return total


def main():
    ap = argparse.ArgumentParser(description="JSONL de tesis -> chunks para el pipeline.")
    ap.add_argument("--rama", required=True, choices=sorted(RAW_DIR.keys()))
    args = ap.parse_args()
    construir(args.rama)


if __name__ == "__main__":
    main()
