#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PASO 8 (ULTIMO del refactor multi-ciudad) — Probe E2E $0, sin red, determinista.

Demuestra END-TO-END que UNA MISMA pregunta devuelve normativa DISTINTA segun la
ciudad, atravesando la RECUPERACION real (search.buscar: filtro de ciudad en memoria
-> FAISS+BM25 -> RRF). Es un archivo de TEST nuevo y aditivo: NO toca ningun .py del
cerebro.

POR QUE ES $0 Y DETERMINISTA (sin una sola llamada a la API):
  - _registros_precargados=(index, registros, info): inyecta un corpus sintetico de
    DOS ciudades (A art 500 / B art 999), evitando cargar_indice() y la red.
  - _query_override="...": salta traduccion juridica + Step-Back + HyDE (cero Haiku).
  - _skip_reranker=True: salta reranker_haiku (cero Haiku). Queda solo FAISS+BM25+RRF,
    todo en memoria, con el modelo de embeddings YA cacheado localmente ($0).

NIVEL 1 (este probe): RECUPERACION E2E aislada por ciudad.
NIVEL 2 (CACHE E2E):   ya cubierto y VERDE en tests/_probe_cache_multiciudad.py
                       (misma pregunta, 2 respuestas distintas por ciudad). Aqui se
                       REFERENCIA — no se re-implementa.
NIVEL 3 (Sonnet):      documentado y DESACTIVADO por defecto. Solo con aprobacion
                       explicita del usuario (cuesta ~$0.027/caso).
"""
import os
import sys

# Permitir importar search.py desde la raiz del repo aunque se corra desde tests/
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import numpy as np
import faiss

from search import buscar, _get_modelo, EMBEDDING_MODEL

FALLOS = 0


def _fallo(msg: str):
    global FALLOS
    FALLOS += 1
    print(f"  [FALLO] {msg}")


def _ok(msg: str):
    print(f"  [OK] {msg}")


def _registro(ciudad: str, articulo: str, texto: str, n: int, total: int) -> dict:
    """Registro sintetico con los campos minimos que lee el pipeline de buscar()."""
    return {
        "ciudad": ciudad,
        "articulo": articulo,
        "texto": texto,
        "contenido": texto,
        "tags_contextuales": "",   # _bm25_search lo lee; "" evita ruido
        "sensitivity": "publico",  # pasa el filtro RBAC por defecto
        "num_chunk": n,
        "total_chunks": total,
        "documento": f"reglamento-sintetico-{ciudad.lower()}",
    }


def _construir_corpus_sintetico():
    """Dos ciudades, articulo decisivo distinto, mas distractores para que la
    recuperacion tenga algo que rankear. Devuelve (index, registros, info)."""
    registros = [
        # --- CIUDAD_A: la multa vale 5 UMA, articulo 500 ---
        _registro("CIUDAD_A", "500",
                  "Articulo 500. La multa por circular sin verificacion es de 5 UMA en la Ciudad A.",
                  1, 3),
        _registro("CIUDAD_A", "501",
                  "Articulo 501. El estacionamiento en doble fila se sanciona con amonestacion en la Ciudad A.",
                  2, 3),
        _registro("CIUDAD_A", "502",
                  "Articulo 502. Las senales de alto son obligatorias en todas las vialidades de la Ciudad A.",
                  3, 3),
        # --- CIUDAD_B: la MISMA infraccion vale 12 UMA, articulo 999 ---
        _registro("CIUDAD_B", "999",
                  "Articulo 999. La multa por circular sin verificacion es de 12 UMA en la Ciudad B.",
                  1, 3),
        _registro("CIUDAD_B", "998",
                  "Articulo 998. El estacionamiento en doble fila se sanciona con remolque al corralon en la Ciudad B.",
                  2, 3),
        _registro("CIUDAD_B", "997",
                  "Articulo 997. Las senales de alto son obligatorias en todas las vialidades de la Ciudad B.",
                  3, 3),
    ]

    modelo = _get_modelo(EMBEDDING_MODEL)  # ya cacheado localmente -> $0
    textos = [r["texto"] for r in registros]
    embs = modelo.encode(textos, convert_to_numpy=True, normalize_embeddings=True).astype("float32")
    dim = embs.shape[1]
    index = faiss.IndexFlatIP(dim)
    index.add(embs)

    info = {"modelo_embedding": EMBEDDING_MODEL, "total_vectores": len(registros)}
    return index, registros, info


def main():
    print("=" * 60)
    print("  PASO 8 — E2E multi-ciudad (RECUPERACION, $0, determinista)")
    print("=" * 60)

    index, registros, info = _construir_corpus_sintetico()
    PRE = (index, registros, info)
    PREGUNTA = "cuanto es la multa por circular sin verificacion"

    # Misma pregunta, dos ciudades. Sin red: override de query + sin reranker.
    ra = buscar(PREGUNTA, top_k=5, filtro_ciudad="CIUDAD_A", api_key="",
                verbose=False, usuario_nivel="publico",
                _query_override=PREGUNTA, _skip_reranker=True,
                _registros_precargados=PRE)
    rb = buscar(PREGUNTA, top_k=5, filtro_ciudad="CIUDAD_B", api_key="",
                verbose=False, usuario_nivel="publico",
                _query_override=PREGUNTA, _skip_reranker=True,
                _registros_precargados=PRE)

    ciudades_a = {r["chunk"].get("ciudad", "").upper() for r in ra}
    ciudades_b = {r["chunk"].get("ciudad", "").upper() for r in rb}
    arts_a = {r["chunk"].get("articulo", "") for r in ra}
    arts_b = {r["chunk"].get("articulo", "") for r in rb}

    print(f"\n  Pregunta unica: \"{PREGUNTA}\"")
    print(f"  CIUDAD_A -> {len(ra)} chunk(s); ciudades={sorted(ciudades_a)}; articulos={sorted(arts_a)}")
    print(f"  CIUDAD_B -> {len(rb)} chunk(s); ciudades={sorted(ciudades_b)}; articulos={sorted(arts_b)}")
    print()

    # --- ASSERTS de aislamiento por ciudad ---
    if not ra:
        _fallo("CIUDAD_A no devolvio ningun chunk")
    if not rb:
        _fallo("CIUDAD_B no devolvio ningun chunk")

    if ciudades_a and ciudades_a == {"CIUDAD_A"}:
        _ok("CIUDAD_A devuelve SOLO chunks de CIUDAD_A (cero fuga de B)")
    else:
        _fallo(f"CIUDAD_A trajo ciudades ajenas: {sorted(ciudades_a)}")

    if ciudades_b and ciudades_b == {"CIUDAD_B"}:
        _ok("CIUDAD_B devuelve SOLO chunks de CIUDAD_B (cero fuga de A)")
    else:
        _fallo(f"CIUDAD_B trajo ciudades ajenas: {sorted(ciudades_b)}")

    # --- ASSERTS de normativa DISTINTA (la causa raiz del negocio) ---
    if "500" in arts_a:
        _ok("CIUDAD_A recupera su articulo decisivo 500 (multa 5 UMA)")
    else:
        _fallo("CIUDAD_A no recupero el articulo 500")

    if "999" not in arts_a:
        _ok("El articulo 999 (Ciudad B) NUNCA aparece en la respuesta de CIUDAD_A")
    else:
        _fallo("CONTAMINACION: articulo 999 de CIUDAD_B se filtro en CIUDAD_A")

    if "999" in arts_b:
        _ok("CIUDAD_B recupera su articulo decisivo 999 (multa 12 UMA)")
    else:
        _fallo("CIUDAD_B no recupero el articulo 999")

    if "500" not in arts_b:
        _ok("El articulo 500 (Ciudad A) NUNCA aparece en la respuesta de CIUDAD_B")
    else:
        _fallo("CONTAMINACION: articulo 500 de CIUDAD_A se filtro en CIUDAD_B")

    if arts_a and arts_b and arts_a.isdisjoint(arts_b):
        _ok("Conjuntos de articulos A y B son DISJUNTOS: misma pregunta -> normativa distinta")
    else:
        _fallo(f"Solape de articulos entre ciudades: A={sorted(arts_a)} B={sorted(arts_b)}")

    # --- NIVEL 2 (CACHE E2E): referenciado, ya VERDE en otro probe ---
    print("\n  [NIVEL 2] Cache E2E por ciudad: ya cubierto y VERDE en")
    print("            tests/_probe_cache_multiciudad.py (no se re-implementa aqui).")

    # --- NIVEL 3 (Sonnet): documentado y DESACTIVADO ($0 por defecto) ---
    print("  [NIVEL 3] Generacion real (Sonnet ~$0.027/caso): DESACTIVADA.")
    print("            Solo con aprobacion explicita del usuario. El Nivel 1 ya prueba")
    print("            que el generador recibiria CONTEXTO DISTINTO por ciudad (causa raiz).")

    print()
    print("=" * 60)
    if FALLOS == 0:
        print("RESULTADO: OK  [PASO 8 E2E MULTICIUDAD CORRECTO]")
        return 0
    else:
        print(f"RESULTADO: {FALLOS} FALLO(S)  [PASO 8 REVISAR]")
        return 1


if __name__ == "__main__":
    sys.exit(main())
