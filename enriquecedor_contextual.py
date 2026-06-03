"""
enriquecedor_contextual.py — Fase 5.4: RAG Contextual
======================================================
Enriquece cada chunk del indice con metadatos cruzados:
  "articulos_relacionados": ["44", "67", "33"]

ARQUITECTURA DE COSTOS:
  - TODO el procesamiento usa EXCLUSIVAMENTE Claude Haiku.
  - Sonnet/Opus nunca se invoca aqui.
  - Costo estimado: ~$0.0001 por chunk x 278 chunks = ~$0.028 total.

FLUJO:
  1. Lee metadata.json del indice actual.
  2. Construye un catalogo compacto de articulos (numero -> titulo/tema).
  3. Para cada chunk: llama a Haiku con su texto + catalogo.
     Haiku devuelve los numeros de articulos directamente relacionados.
  4. Escribe "articulos_relacionados" en cada chunk del metadata.json.
  5. Re-vectoriza FAISS con el texto_embedding enriquecido.

USO:
  source venv/bin/activate
  python enriquecedor_contextual.py [--dry-run] [--batch 20] [--max 50]

FLAGS:
  --dry-run   Muestra lo que haria sin escribir ni llamar a la API.
  --batch N   Chunks por lote (default 20). Reduce si hay rate-limit.
  --max N     Limita a N chunks (util para pruebas rapidas).
  --force     Re-procesa chunks que ya tienen articulos_relacionados.
"""

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

BASE_DIR  = Path(__file__).parent
META_JSON = BASE_DIR / "07-index" / "embeddings" / "metadata.json"
FAISS_BIN = BASE_DIR / "07-index" / "embeddings" / "faiss_index.bin"
INFO_JSON = BASE_DIR / "07-index" / "embeddings" / "index_info.json"

HAIKU_MODEL = "claude-haiku-4-5"
# Maximo de articulos que Haiku puede relacionar por chunk
MAX_RELACIONADOS = 5
# Caracteres del texto del chunk que se envian a Haiku (no mas para ahorrar tokens)
MAX_TEXTO_HAIKU  = 600
# Pausa entre llamadas para respetar rate-limits (segundos)
PAUSA_ENTRE_LOTES = 1.0

# ---------------------------------------------------------------------------
# Prompts (solo Haiku)
# ---------------------------------------------------------------------------

CATALOGO_SYSTEM = (
    "Eres un indexador legal especializado en el Reglamento de Tránsito de la CDMX. "
    "Tu tarea es identificar qué artículos de la ley están directamente relacionados "
    "con un fragmento dado, para mejorar la recuperación de información en un sistema RAG. "
    "Responde ÚNICAMENTE con un array JSON de números de artículo (strings). "
    "Sin explicaciones, sin markdown, sin texto extra."
)

CATALOGO_USER_TEMPLATE = (
    "Catálogo de artículos disponibles:\n{catalogo}\n\n"
    "Fragmento del Artículo {articulo_propio}:\n\"{texto}\"\n\n"
    "¿Cuáles artículos del catálogo están directamente relacionados con este fragmento? "
    "(máximo {max_rel}, solo los más relevantes, "
    "no incluyas el artículo {articulo_propio} en la lista)\n"
    "Responde SOLO con el array JSON. Ejemplo: [\"44\", \"67\", \"33\"]"
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _construir_catalogo(chunks: List[dict]) -> str:
    """
    Genera un catalogo compacto: 'Art.44: multa por licencia, remision'
    Solo articulos numericos, sin duplicados, maximo 120 entradas.
    El catalogo se inyecta en cada prompt para que Haiku pueda elegir.
    """
    vistos = {}
    for c in chunks:
        art = c.get("articulo", "").strip()
        if not art or not art.isdigit():
            continue
        if art in vistos:
            continue
        # Resumen del chunk: primeras 80 chars del texto
        resumen = c.get("texto", "")[:80].replace("\n", " ").strip()
        vistos[art] = resumen

    lineas = [
        f"Art.{art}: {resumen}"
        for art, resumen in sorted(vistos.items(), key=lambda x: int(x[0]))
    ]
    # Limitar a 120 articulos para no saturar el contexto de Haiku
    return "\n".join(lineas[:120])


def _llamar_haiku(
    texto: str,
    articulo_propio: str,
    catalogo: str,
    api_key: str,
    dry_run: bool = False,
) -> List[str]:
    """
    Llama a Claude Haiku para obtener los articulos relacionados.
    Retorna lista de strings con numeros de articulo.
    En dry_run, simula sin llamar a la API.
    """
    if dry_run:
        return ["__dry_run__"]

    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)

        texto_truncado = texto[:MAX_TEXTO_HAIKU]

        response = client.messages.create(
            model=HAIKU_MODEL,
            max_tokens=80,
            system=CATALOGO_SYSTEM,
            messages=[{
                "role": "user",
                "content": CATALOGO_USER_TEMPLATE.format(
                    catalogo=catalogo,
                    articulo_propio=articulo_propio or "?",
                    texto=texto_truncado,
                    max_rel=MAX_RELACIONADOS,
                ),
            }],
            timeout=20.0,
        )
        raw = response.content[0].text.strip()

        # Extraer array JSON aunque venga con texto alrededor
        match = re.search(r"\[.*?\]", raw, re.DOTALL)
        if not match:
            return []

        parsed = json.loads(match.group(0))
        if not isinstance(parsed, list):
            return []

        # Limpiar: solo strings de numeros validos, sin el propio articulo
        resultado = []
        for item in parsed:
            s = str(item).strip()
            if s.isdigit() and s != articulo_propio:
                resultado.append(s)
        return resultado[:MAX_RELACIONADOS]

    except Exception as e:
        print(f"    [WARN] Haiku error: {type(e).__name__}: {e}", file=sys.stderr)
        return []


def _re_vectorizar(chunks: List[dict], dry_run: bool = False):
    """
    Reconstruye el indice FAISS con los textos_embedding enriquecidos.
    Agrega los articulos_relacionados al texto_embedding para que FAISS
    los tenga en cuenta en la busqueda semantica.
    """
    if dry_run:
        print("  [DRY-RUN] Re-vectorizacion omitida.")
        return

    print("\n  Re-vectorizando FAISS con metadatos cruzados...")
    try:
        import faiss
        import numpy as np
        from sentence_transformers import SentenceTransformer

        with open(INFO_JSON, "r", encoding="utf-8") as f:
            info = json.load(f)
        modelo_nombre = info.get("modelo_embedding", "paraphrase-multilingual-MiniLM-L12-v2")
        dim = info.get("dimension", 384)

        modelo = SentenceTransformer(modelo_nombre)

        textos = []
        for c in chunks:
            base = c.get("texto_embedding", c.get("texto", ""))
            relacionados = c.get("articulos_relacionados", [])
            tags = c.get("tags_contextuales", [])
            extra = ""
            if relacionados:
                extra += f"\n[Artículos relacionados: {', '.join('Art.' + r for r in relacionados)}]"
            if tags:
                extra += f"\n[Conceptos: {', '.join(tags[:8])}]"
            textos.append((base + extra).strip())

        print(f"    Encodificando {len(textos)} chunks...")
        vectores = modelo.encode(
            textos,
            batch_size=32,
            show_progress_bar=True,
            convert_to_numpy=True,
            normalize_embeddings=True,
        ).astype("float32")

        index = faiss.IndexFlatIP(dim)
        index.add(vectores)
        faiss.write_index(index, str(FAISS_BIN))
        print(f"    FAISS reconstruido: {index.ntotal} vectores -> {FAISS_BIN}")

        # Actualizar info_json
        ciudades = sorted(set(c.get("ciudad", "") for c in chunks if c.get("ciudad")))
        with open(INFO_JSON, "w", encoding="utf-8") as f:
            json.dump({
                "modelo_embedding": modelo_nombre,
                "dimension": dim,
                "tipo_indice": "IndexFlatIP",
                "total_vectores": index.ntotal,
                "ciudades": ciudades,
                "rag_contextual": True,
            }, f, ensure_ascii=False, indent=2)

    except Exception as e:
        print(f"  [ERROR] Re-vectorizacion fallo: {e}", file=sys.stderr)
        sys.exit(1)


# ---------------------------------------------------------------------------
# Entrypoint principal
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Fase 5.4 RAG Contextual — solo Haiku")
    parser.add_argument("--dry-run", action="store_true",
                        help="Simula sin llamar a la API ni escribir archivos")
    parser.add_argument("--batch",   type=int, default=20,
                        help="Chunks por lote entre pausas (default: 20)")
    parser.add_argument("--max",     type=int, default=0,
                        help="Limita a N chunks (0 = todos)")
    parser.add_argument("--force",   action="store_true",
                        help="Re-procesa chunks que ya tienen articulos_relacionados")
    args = parser.parse_args()

    # --- Cargar metadatos ---
    if not META_JSON.exists():
        print(f"[ERROR] No existe {META_JSON}. Ejecuta primero el pipeline completo.")
        sys.exit(1)

    with open(META_JSON, "r", encoding="utf-8") as f:
        chunks = json.load(f)

    total = len(chunks)
    print(f"\n{'='*60}")
    print(f"  FASE 5.4 — RAG Contextual (solo Claude Haiku)")
    print(f"{'='*60}")
    print(f"  Chunks en indice : {total}")
    print(f"  Modelo           : {HAIKU_MODEL}")
    print(f"  Costo estimado   : ~${total * 0.0001:.3f} USD ({total} x $0.0001)")
    print(f"  Dry-run          : {'SI' if args.dry_run else 'NO'}")
    print(f"{'='*60}\n")

    # --- API key ---
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key and not args.dry_run:
        print("[ERROR] Exporta tu ANTHROPIC_API_KEY antes de ejecutar.")
        print("  export ANTHROPIC_API_KEY=sk-ant-...")
        sys.exit(1)

    # --- Catalogo compacto de articulos ---
    catalogo = _construir_catalogo(chunks)
    n_arts_catalogo = len([l for l in catalogo.splitlines() if l.strip()])
    print(f"  Catálogo: {n_arts_catalogo} artículos indexados\n")

    # --- Filtrar chunks a procesar ---
    pendientes = [
        c for c in chunks
        if args.force or not c.get("articulos_relacionados")
    ]
    if args.max > 0:
        pendientes = pendientes[:args.max]

    ya_procesados = total - len(pendientes)
    print(f"  Ya enriquecidos  : {ya_procesados}")
    print(f"  A procesar ahora : {len(pendientes)}\n")

    if not pendientes:
        print("  Nada que procesar. Usa --force para re-procesar todos.")
        return

    # Mapa id->indice para actualizar rapido
    idx_map = {c["id"]: i for i, c in enumerate(chunks)}

    # --- Procesar en lotes ---
    procesados = 0
    errores    = 0

    for lote_ini in range(0, len(pendientes), args.batch):
        lote = pendientes[lote_ini: lote_ini + args.batch]

        for chunk in lote:
            art        = chunk.get("articulo", "").strip()
            texto      = chunk.get("texto", "")
            chunk_num  = chunk.get("num_chunk", "?")
            doc        = chunk.get("documento", "")[:30]

            relacionados = _llamar_haiku(
                texto=texto,
                articulo_propio=art,
                catalogo=catalogo,
                api_key=api_key,
                dry_run=args.dry_run,
            )

            # Actualizar el chunk en la lista maestra
            i = idx_map.get(chunk["id"])
            if i is not None:
                chunks[i]["articulos_relacionados"] = relacionados

            procesados += 1
            estado = "dry" if args.dry_run else f"→ {relacionados}"
            print(f"  [{procesados:3d}/{len(pendientes)}] "
                  f"Art.{art or '?':>3} chunk {chunk_num:>3} | {doc} | {estado}")

        # Pausa entre lotes para no saturar rate-limit
        if not args.dry_run and lote_ini + args.batch < len(pendientes):
            time.sleep(PAUSA_ENTRE_LOTES)

    # --- Guardar metadata.json actualizado ---
    if not args.dry_run:
        print(f"\n  Guardando {META_JSON.name}...")
        with open(META_JSON, "w", encoding="utf-8") as f:
            json.dump(chunks, f, ensure_ascii=False, indent=2)
        print("  Guardado OK.")

        # --- Re-vectorizar FAISS ---
        _re_vectorizar(chunks, dry_run=False)
    else:
        print("\n  [DRY-RUN] metadata.json NO modificado.")

    # --- Resumen final ---
    n_enriquecidos = sum(1 for c in chunks if c.get("articulos_relacionados"))
    print(f"\n{'='*60}")
    print(f"  COMPLETADO")
    print(f"  Chunks enriquecidos : {n_enriquecidos}/{total}")
    print(f"  Errores             : {errores}")
    if not args.dry_run:
        costo_real = procesados * 0.0001
        print(f"  Costo estimado real : ~${costo_real:.4f} USD")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
