#!/usr/bin/env python3
"""
_preprocess_noms.py — DRIVER de Fase 5 numeral-aware para la coleccion federal B2B.
================================================================================
Las 5 NOMs del DOF se estructuran por NUMERALES ("5.2.4.1"), NO por "Articulo N".
Si se corrieran por `pipeline.py --fase 5` normal, el chunker v2 no hallaria headers
"Articulo N" y caeria al fallback por PAGINA -> articulo="" -> el guardrail de
groundedness FALSO-VETA las respuestas (pitfall critico del skill / caso ZAPOPAN).

Este script REEMPLAZA a `pipeline.py --fase 5` en el build federal-B2B:
  1. Monkeypatch de `pipeline.chunking_legal_semantico_v2`:
       - documento NOM (detectado por su codigo)  -> chunker numeral-aware
         (_chunk_numeral_core), articulo="NOM012-6.1.2.2" (structure_aware, poblado).
       - documento SICT/otro (por "Articulo N")    -> chunker v2 ORIGINAL intacto.
  2. Corre `pipeline.fase_5_chunk_enrich(ciudad)` con el patch puesto.
  3. Inyecta chunks CURADOS de tablas (Apendice A corralon NOM-068, etc.) que
     pdfminer puede sacar sucias -> grounding numerico directo del asesor.

Correr ENTRE fase 4 y fase 7 del build (reemplaza la llamada a fase 5).
  venv/bin/python scripts/_preprocess_noms.py --ciudad CARRETERAS-FEDERAL-B2B
================================================================================
"""
from __future__ import annotations
import argparse
import json
import os
import sys
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import _chunk_numeral_core as NC   # noqa: E402
import pipeline as P               # noqa: E402


# ---------------------------------------------------------------------------
# 1. Monkeypatch del chunker: NOM -> numeral ; SICT/otro -> v2 original.
# ---------------------------------------------------------------------------
_ORIG_V2 = P.chunking_legal_semantico_v2


def _chunker_hibrido(texto: str):
    prefijo = NC.detectar_prefijo(texto)
    if prefijo and NC.es_numeral(texto):
        chunks = NC.chunk_numeral(texto, prefijo)
        if chunks:
            print(f"    [numeral-aware] {prefijo}: {len(chunks)} chunks structure_aware")
            return chunks
    # SICT: chunker v2 original + prefijo "SICT-<n>" en el articulo (evita colision
    # con Art.N federal y alimenta el guardrail de groundedness).
    if _es_sict(texto):
        chunks = _ORIG_V2(texto)
        for c in chunks:
            jer = c.get("jerarquia", {})
            art = str(jer.get("articulo", "")).strip()
            if art and not art.startswith("SICT-"):
                jer["articulo"] = f"SICT-{art}"
        print(f"    [sict] {len(chunks)} chunks structure_aware con prefijo SICT-")
        return chunks
    # cualquier otro doc por-articulo: chunker original intacto.
    return _ORIG_V2(texto)


def _es_sict(texto: str) -> bool:
    # OJO: _recorte_sict.py elimina el preambulo "REGLAMENTO INTERIOR" (el norm
    # recortado empieza en "ARTICULO 3"), asi que NO se puede depender de esa
    # frase. Detectamos el SICT por su contenido caracteristico de organigrama
    # de la Secretaria (que sobrevive al recorte), con >=2 senales para robustez.
    cab = texto[:8000].upper()
    senales = (
        "REGLAMENTO INTERIOR",
        "COMUNICACIONES Y TRANSPORTES",
        "SUBSECRETARIA DE INFRAESTRUCTURA",
        "SUBSECRETARÍA DE INFRAESTRUCTURA",
        "AUTOTRANSPORTE FEDERAL",
        "DIRECCION GENERAL DE CARRETERAS",
        "DIRECCIÓN GENERAL DE CARRETERAS",
    )
    return sum(1 for s in senales if s in cab) >= 2


# ---------------------------------------------------------------------------
# 2. Chunks CURADOS de tablas (grounding numerico transcrito por el asesor).
#    Fuente: docs/b2b/indice_blindaje_noms_asesor.md. Se inyectan como chunks
#    structure_aware con articulo propio -> el guardrail SI verifica sus citas.
# ---------------------------------------------------------------------------
CHUNKS_CURADOS = [
    {
        "articulo": "NOM068-APENDICE-A",
        "documento": "NOM-068-SCT-2-2014",
        "texto": (
            "APENDICE A — Tolerancias para retiro de circulacion (Fuera de Servicio / corralon), "
            "NOM-068-SCT-2-2014.\n"
            "FRENOS: un vehiculo se envia al deposito (Fuera de Servicio) por frenos SOLO si el "
            "numero de frenos defectuosos es igual o mayor al 20% del total de frenos del vehiculo. "
            "Referencia: 4 a 10 frenos -> 2 defectuosos; 12 a 20 frenos -> 3 o 4 defectuosos; "
            "mas de 22 frenos -> total*0.20 redondeado hacia arriba. Un freno en el LIMITE EXACTO de "
            "ajuste NO cuenta como defectuoso. Por lo tanto, UN SOLO freno un poco flojo NO es causal "
            "de corralon.\n"
            "CARRERA DE VARILLA DE EMPUJE (pushrod), camaras de abrazadera estandar: Tipo 12 = 34.93 mm "
            "(1-3/8\"); Tipo 16/20/24 = 44.45 mm (1-3/4\"); Tipo 30 = 50.80 mm (2\"); Tipo 36 = 57.15 mm "
            "(2-1/4\"). Long stroke: T20 (2.5\") = 50.80 mm; T20 (3\") = 63.50 mm; T24 (3\") = 63.50 mm; "
            "T30 = 63.50 mm; DD-3 T30 (d=206 mm) = 57.15 mm.\n"
            "BALATAS adheridas: falla si menor a 3.2 mm (1/8\") en tambor o menor a 1.6 mm (1/16\") en "
            "disco. Remachadas: menor a 4.8 mm (3/16\") o menor a 1.6 mm sobre el remache. Manchas "
            "antiguas de grasa/aceite SIN fuga activa NO son causal de corralon.\n"
            "LLANTAS traseras de carga: dibujo no menor a 1.6 mm (1/16\") medido en 3 puntos. "
            "Direccionales delanteras: prohibido renovadas, lisas o menor a 3.2 mm.\n"
            "HOLGURA de volante: motor encendido, volante de 40.6 cm (16\"), juego maximo 50 mm (2\") "
            "en direccion hidraulica.\n"
            "PERDIDA DE PRESION DE AIRE: motor encendido y frenos a fondo, caida maxima 20 KPa (3 psi) "
            "por minuto.\n"
            "SUSPENSION (muelles): Fuera de Servicio si una grieta cruza de lado a lado o abarca mas de "
            "3/4 de la longitud de la hoja."
        ),
    },
    {
        "articulo": "NOM012-TABLAS-PESO-DIMENSIONES",
        "documento": "NOM-012-SCT-2-2017",
        "texto": (
            "NOM-012-SCT-2-2017 — Valores de peso y dimensiones (Tablas A, B, C y limites).\n"
            "DIMENSIONES: ancho maximo 2.60 m (retrovisores +20 cm por lado; lona/cadenas +8 cm por "
            "lado; cabina sobre motor 3.00 m). Altura maxima 4.25 m (permisos de galibo hasta 4.50 m). "
            "Carga sobresaliente posterior permitida hasta 2.50 m con indicadores de peligro.\n"
            "DEFLECTOR AERODINAMICO (numeral 10.3.21): el deflector o copete de viento se considera "
            "ESTRUCTURA SOLIDA y SI se incluye en la medicion del largo total del vehiculo.\n"
            "PESO: el peso maximo por eje y el Peso Bruto Vehicular (PBV) dependen del tipo de camino "
            "(ET, A, B, C, D) y de la clasificacion del vehiculo (Tablas A-1/A-2 por eje y B-1/B-2 de "
            "PBV). Incremento de peso: +1.5 t en eje motriz y +1.0 t en eje de carga para "
            "configuraciones TSR/TSS que cumplan la relacion torque/potencia (HP)."
        ),
    },
]


def _inyectar_curados(ciudad: str):
    chunks_dir = P.DIRS["chunks_out"]
    idx_path = chunks_dir / "chunks_index.json"
    if not idx_path.exists():
        print("!!! chunks_index.json no existe; no se inyectan curados.")
        return
    indice = json.load(open(idx_path, encoding="utf-8"))
    ciudad_norm = ciudad.strip().upper()

    nuevos = 0
    for cur in CHUNKS_CURADOS:
        cid = str(uuid.uuid4())
        texto = cur["texto"]
        contexto = (
            f"Documento: {cur['documento']}\nTipo: reglamento\nCiudad: {ciudad_norm}\n"
            f"Capitulo: \nArticulo: {cur['articulo']}\nFraccion: "
        ).strip()
        texto_emb = f"{contexto}\n\n{texto}"
        chunk = {
            "id": cid,
            "hash_contenido": P.md5_hash(texto),
            "source_path": "docs/b2b/indice_blindaje_noms_asesor.md",
            "documento": cur["documento"],
            "tipo_documento": "reglamento",
            "num_chunk": 9000 + nuevos,
            "total_chunks": len(CHUNKS_CURADOS),
            "offset_inicio": 0,
            "offset_fin": len(texto),
            "chars": len(texto),
            "chunking_strategy": "structure_aware",
            "chunk_size_config": P.CHUNK_SIZE,
            "chunk_overlap_config": P.CHUNK_OVERLAP,
            "capitulo": "",
            "articulo": cur["articulo"],
            "fraccion": "",
            "contexto_global": contexto,
            "owner": "asesor B2B",
            "version": "1.0",
            "sensitivity": "interno",
            "tags": ["nom", "tabla", "b2b"],
            "process": "RAG-PasoCero",
            "department": "Legal",
            "language": "es",
            "ciudad": ciudad_norm,
            "tags_contextuales": P.inferir_tags_contextuales(texto_emb),
            "fecha_creacion": P.ts(),
            "texto": texto,
            "texto_embedding": texto_emb,
        }
        out_path = chunks_dir / f"{cid}.json"
        json.dump(chunk, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        entrada = {k: v for k, v in chunk.items() if k != "texto"}
        entrada["archivo_chunk"] = out_path.name
        indice["chunks"].append(entrada)
        nuevos += 1

    indice["total_chunks"] = len(indice["chunks"])
    json.dump(indice, open(idx_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"    [curados] inyectados {nuevos} chunks de tablas (grounding numerico del asesor)")


def main():
    ap = argparse.ArgumentParser(description="Fase 5 numeral-aware + curados para federal B2B.")
    ap.add_argument("--ciudad", required=True, help="Coleccion destino (CARRETERAS-FEDERAL-B2B).")
    args = ap.parse_args()

    print(">>> Monkeypatch chunker: NOM->numeral, SICT/otro->v2 original")
    P.chunking_legal_semantico_v2 = _chunker_hibrido
    try:
        P.fase_5_chunk_enrich(ciudad=args.ciudad)
    finally:
        P.chunking_legal_semantico_v2 = _ORIG_V2

    print(">>> Inyectando chunks curados de tablas")
    _inyectar_curados(args.ciudad)
    print(">>> Fase 5 numeral-aware COMPLETA")


if __name__ == "__main__":
    main()
