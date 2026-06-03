"""
enrich_tags.py - Reindexado semantico con LLM local
====================================================
Lee los 306 chunks de metadata.json, llama al LLM local (Ollama) para
generar tags ciudadanos por chunk, y reconstruye el indice FAISS.

No requiere los archivos intermedios (PDFs, chunks JSON) porque el
texto completo ya esta almacenado en metadata.json.

Uso:
  source venv/bin/activate
  python enrich_tags.py                          # procesa todos los chunks
  python enrich_tags.py --dry-run                # prueba solo 3 chunks
  python enrich_tags.py --modelo llama3.2:3b     # modelo especifico
  python enrich_tags.py --skip-llm               # solo reconstruye FAISS
"""

import os
import re
import sys
import json
import time
import argparse
import logging
import datetime
import urllib.request
import urllib.error
from pathlib import Path

# Imports Fase 7
try:
    from sentence_transformers import SentenceTransformer
    import faiss
    FASE7_OK = True
except ImportError:
    FASE7_OK = False

# ============================================================
# CONFIG
# ============================================================

BASE_DIR   = Path(__file__).parent
META_PATH  = BASE_DIR / "07-index/embeddings/metadata.json"
FAISS_PATH = BASE_DIR / "07-index/embeddings/faiss_index.bin"
INFO_PATH  = BASE_DIR / "07-index/embeddings/index_info.json"

EMBEDDING_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"
EMBEDDING_DIM   = 384
INDEX_BATCH     = 32

LLM_LOCAL_MODEL   = os.environ.get("LLM_LOCAL_MODEL", "llama3.2:latest")
LLM_LOCAL_URLS    = [
    "http://localhost:11434/v1/chat/completions",  # Ollama
    "http://localhost:1234/v1/chat/completions",   # LM Studio
]
LLM_LOCAL_TIMEOUT = 30
LLM_RETRY_MAX     = 2   # reintentos por chunk si el LLM falla

SYSTEM_PROMPT = (
    "Eres un asistente que ayuda a conectar el lenguaje juridico con el lenguaje ciudadano. "
    "Lee el fragmento de reglamento de transito y devuelve UNICAMENTE un array JSON "
    "con 5 a 10 palabras o frases CORTAS (maximo 4 palabras cada una) que un ciudadano "
    "comun usaria al buscar informacion sobre ese tema: palabras coloquiales, sinonimos "
    "cotidianos, ejemplos medicos o del dia a dia. "
    "SOLO el array JSON, sin explicaciones ni texto adicional. "
    "Ejemplo de formato: [\"celular al manejar\", \"multa semaforo\", \"silla bebe auto\"]"
)

# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(BASE_DIR / "enrich_tags.log", encoding="utf-8"),
    ]
)
log = logging.getLogger("enrich-tags")


# ============================================================
# LLM LOCAL
# ============================================================

def llamar_llm(texto: str, modelo: str) -> list:
    """Llama al LLM local y retorna lista de tags. [] si falla."""
    texto_truncado = texto[:800]

    payload = json.dumps({
        "model": modelo,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": texto_truncado},
        ],
        "temperature": 0.3,
        "max_tokens":  200,
        "stream":      False,
    }).encode("utf-8")

    for url in LLM_LOCAL_URLS:
        try:
            req = urllib.request.Request(
                url, data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=LLM_LOCAL_TIMEOUT) as resp:
                body = json.loads(resp.read().decode("utf-8"))

            content = body["choices"][0]["message"]["content"].strip()

            match = re.search(r"\[.*?\]", content, re.DOTALL)
            if not match:
                log.debug("Sin array JSON en respuesta: %s", content[:80])
                return []

            tags_raw = json.loads(match.group(0))
            if not isinstance(tags_raw, list):
                return []

            return list(dict.fromkeys(
                str(t).strip().lower() for t in tags_raw if str(t).strip()
            ))[:10]

        except urllib.error.URLError:
            continue
        except Exception as e:
            log.debug("LLM error (%s): %s", url, e)
            return []

    return []


# ============================================================
# RECONSTRUCCION FAISS
# ============================================================

def reconstruir_faiss(registros: list):
    """Vectoriza todos los textos con tags y sobreescribe el indice FAISS."""
    if not FASE7_OK:
        log.error("sentence-transformers o faiss-cpu no instalados.")
        return False

    def texto_embedding(r: dict) -> str:
        tags = r.get("tags_contextuales", [])
        if tags:
            return r["texto"] + "\n\n[Conceptos relacionados: " + ", ".join(tags) + "]"
        return r["texto"]

    textos = [texto_embedding(r) for r in registros]

    log.info("Cargando modelo '%s'...", EMBEDDING_MODEL)
    modelo = SentenceTransformer(EMBEDDING_MODEL)
    log.info("Encodeando %d textos...", len(textos))

    vectores = modelo.encode(
        textos,
        batch_size=INDEX_BATCH,
        show_progress_bar=True,
        convert_to_numpy=True,
        normalize_embeddings=True,
    ).astype("float32")

    log.info("Embeddings: shape=%s", vectores.shape)

    index = faiss.IndexFlatIP(EMBEDDING_DIM)
    index.add(vectores)
    log.info("FAISS: %d vectores | IndexFlatIP | dim=%d", index.ntotal, EMBEDDING_DIM)

    faiss.write_index(index, str(FAISS_PATH))
    log.info("Guardado: %s (%.1f KB)", FAISS_PATH, FAISS_PATH.stat().st_size / 1024)

    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(registros, f, ensure_ascii=False, indent=2)
    log.info("metadata.json actualizado: %d registros", len(registros))

    ciudades = sorted(set(r.get("ciudad", "") for r in registros if r.get("ciudad")))
    info = {
        "modelo_embedding":  EMBEDDING_MODEL,
        "dimension":         EMBEDDING_DIM,
        "tipo_indice":       "IndexFlatIP",
        "normalizacion":     "L2 (coseno)",
        "total_vectores":    index.ntotal,
        "total_documentos":  len(set(r["documento"] for r in registros)),
        "ciudades":          ciudades,
        "chunk_size_config": 1024,
        "overlap_config":    128,
        "faiss_bin":         str(FAISS_PATH),
        "metadata_json":     str(META_PATH),
        "fecha_indexacion":  datetime.datetime.now().isoformat(),
        "tags_llm_modelo":   LLM_LOCAL_MODEL,
    }
    with open(INFO_PATH, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)

    return True


# ============================================================
# MAIN
# ============================================================

def main():
    parser = argparse.ArgumentParser(description="Enriquecer tags con LLM local y reconstruir FAISS")
    parser.add_argument("--dry-run",   action="store_true", help="Procesar solo 3 chunks de prueba")
    parser.add_argument("--skip-llm",  action="store_true", help="Saltar LLM, solo reconstruir FAISS")
    parser.add_argument("--modelo",    default=LLM_LOCAL_MODEL, help="Modelo Ollama a usar")
    parser.add_argument("--desde",     type=int, default=0, help="Indice de chunk desde donde continuar")
    args = parser.parse_args()

    modelo = args.modelo

    if not META_PATH.exists():
        log.error("No se encontro metadata.json en %s", META_PATH)
        sys.exit(1)

    with open(META_PATH, "r", encoding="utf-8") as f:
        registros = json.load(f)

    total = len(registros)
    log.info("Chunks cargados: %d | modelo LLM: %s", total, modelo)

    if args.dry_run:
        registros_a_procesar = registros[:3]
        log.info("Modo dry-run: procesando solo 3 chunks")
    else:
        registros_a_procesar = registros

    if not args.skip_llm:
        chunks_con_tags   = 0
        chunks_sin_tags   = 0
        t_inicio = time.time()

        for i, rec in enumerate(registros_a_procesar):
            if i < args.desde:
                continue

            texto = rec.get("texto", "").strip()
            if not texto:
                continue

            tags = []
            for intento in range(LLM_RETRY_MAX):
                tags = llamar_llm(texto, modelo)
                if tags:
                    break
                if intento < LLM_RETRY_MAX - 1:
                    time.sleep(1)

            rec["tags_contextuales"] = tags

            if tags:
                chunks_con_tags += 1
            else:
                chunks_sin_tags += 1

            # Progreso cada 10 chunks
            if (i + 1) % 10 == 0:
                elapsed = time.time() - t_inicio
                rate = (i + 1 - args.desde) / elapsed if elapsed > 0 else 0
                eta = (len(registros_a_procesar) - i - 1) / rate if rate > 0 else 0
                log.info(
                    "  Progreso: %d/%d | con tags: %d | sin tags: %d | %.1f chunks/s | ETA: %.0fs",
                    i + 1, len(registros_a_procesar),
                    chunks_con_tags, chunks_sin_tags,
                    rate, eta
                )

        elapsed_total = time.time() - t_inicio
        log.info("Etiquetado completado en %.1fs | con tags: %d | sin tags: %d",
                 elapsed_total, chunks_con_tags, chunks_sin_tags)

        if args.dry_run:
            log.info("=== DRY-RUN: muestra de tags generados ===")
            for rec in registros_a_procesar[:3]:
                log.info("  chunk %d: %s", rec["num_chunk"], rec["tags_contextuales"])
            log.info("Dry-run OK. Lanza sin --dry-run para procesar los %d chunks.", total)
            return

    log.info("Reconstruyendo indice FAISS...")
    ok = reconstruir_faiss(registros)
    if ok:
        log.info("Listo. Indice FAISS reconstruido con tags LLM.")
    else:
        log.error("Fallo la reconstruccion FAISS.")
        sys.exit(1)


if __name__ == "__main__":
    main()
