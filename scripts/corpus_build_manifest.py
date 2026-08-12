#!/usr/bin/env python3
"""corpus_build_manifest.py — Genera/regenera corpus/manifest.yaml (E1 del handoff CORPUS).

FUENTE ÚNICA DE LA VERDAD del corpus. Estrategia:
  1. SIEMBRA los docs YA indexados leyendo 07-index/<RAMA>/metadata.json  (estado: indexado)
  2. AÑADE los gaps reales CURADOS a mano (NOMs, catálogos, tesis)         (estado: pendiente)

Idempotente y NO destructivo: si manifest.yaml ya existe, PRESERVA los sha256/estados
que ya estén puestos para claves que reaparezcan (por `documento`+rama dueña).

Uso: venv/bin/python scripts/corpus_build_manifest.py
"""
from __future__ import annotations
import json
from pathlib import Path
import yaml

BASE = Path(__file__).resolve().parent.parent
INDEX_ROOT = BASE / "07-index"
MANIFEST = BASE / "corpus" / "manifest.yaml"

# Ramas objetivo de ESTA fase (solo COMEX + FISCAL-SAT completos)
RAMAS_OBJETIVO = ["FISCAL-SAT", "COMEX"]


def _chunks(p: Path):
    m = json.load(open(p, encoding="utf-8"))
    if isinstance(m, dict):
        return m.get("chunks") or m.get("metadata") or list(m.values())
    return m


def sembrar_indexados(rama: str) -> list[dict]:
    p = INDEX_ROOT / rama / "metadata.json"
    if not p.exists():
        return []
    docs = sorted({c.get("documento", "?") for c in _chunks(p) if isinstance(c, dict)})
    out = []
    for d in docs:
        out.append({
            "clave": d,
            "nombre": d.replace("_", " "),
            "tipo": "indexado",
            "ramas": [rama],
            "documento": d,
            "url": "",
            "fuente": "ya_en_faiss",
            "sha256": "",
            "estado": "indexado",
        })
    return out


# ─────────────────────────────────────────────────────────────────────────────
# GAPS REALES CURADOS (lo que de verdad falta para COMEX + FISCAL-SAT completos)
# tipo: ley|reglamento|regla|nom|anexo|catalogo|arancel|tesis
# fuente: diputados|url_directa (HTTP directo)  |  dof|economia|scjn|tfja (browser, lote aparte)
# ─────────────────────────────────────────────────────────────────────────────
GAPS = [
    # --- FISCAL-SAT: núcleo completo; solo versión final opcional ---
    {"clave": "1aRM_RMF2026", "nombre": "Primera Resolución de Modificaciones a la RMF 2026 (versión DOF final)",
     "tipo": "regla", "ramas": ["FISCAL-SAT"], "documento": "1aRM_RMF_2026",
     "url": "", "fuente": "dof", "sha256": "", "estado": "pendiente",
     "nota": "Solo si el negocio la requiere; hay 18+ versiones anticipadas, indexar SOLO la publicada en DOF."},

    # --- COMEX grupo I: NOMs (NO están en diputados; catálogo economía / DOF) ---
    {"clave": "NOM-004-SCFI-2006", "nombre": "NOM-004-SCFI-2006 Información comercial etiquetado textiles",
     "tipo": "nom", "ramas": ["COMEX"], "documento": "NOM_004_SCFI_2006",
     "url": "", "fuente": "dof", "sha256": "", "estado": "pendiente"},
    {"clave": "NOM-015-SCFI-2007", "nombre": "NOM-015-SCFI-2007 Información comercial etiquetado juguetes",
     "tipo": "nom", "ramas": ["COMEX"], "documento": "NOM_015_SCFI_2007",
     "url": "", "fuente": "dof", "sha256": "", "estado": "pendiente"},
    {"clave": "NOM-024-SCFI-2013", "nombre": "NOM-024-SCFI-2013 Información comercial productos electrónicos",
     "tipo": "nom", "ramas": ["COMEX"], "documento": "NOM_024_SCFI_2013",
     "url": "", "fuente": "dof", "sha256": "", "estado": "pendiente"},
    {"clave": "NOM-050-SCFI-2004", "nombre": "NOM-050-SCFI-2004 Información comercial etiquetado general",
     "tipo": "nom", "ramas": ["COMEX"], "documento": "NOM_050_SCFI_2004",
     "url": "", "fuente": "dof", "sha256": "", "estado": "pendiente"},
    {"clave": "NOM-051-SCFI-SSA1-2010", "nombre": "NOM-051-SCFI/SSA1-2010 Etiquetado alimentos y bebidas",
     "tipo": "nom", "ramas": ["COMEX"], "documento": "NOM_051_SCFI_SSA1_2010",
     "url": "", "fuente": "dof", "sha256": "", "estado": "pendiente"},
    {"clave": "NOM-141-SSA1-SCFI-2012", "nombre": "NOM-141-SSA1/SCFI-2012 Etiquetado productos cosméticos",
     "tipo": "nom", "ramas": ["COMEX"], "documento": "NOM_141_SSA1_SCFI_2012",
     "url": "", "fuente": "dof", "sha256": "", "estado": "pendiente"},

    # --- COMEX grupo B/D: catálogos .xls y aranceles .xlsx ---
    # OJO: son DATOS TABULARES, no texto legal. Decisión de arquitectura pendiente:
    # el patrón del proyecto es structured-data -> JSON lookup determinista, NO FAISS.
    {"clave": "c_FraccionArancelaria", "nombre": "Catálogo Fracciones Arancelarias (SAT carta porte)",
     "tipo": "catalogo", "ramas": ["COMEX"], "documento": "cat_FraccionArancelaria",
     "url": "", "fuente": "economia", "sha256": "", "estado": "pendiente",
     "nota": "TABULAR -> evaluar JSON lookup, NO FAISS (ver structured-data-lookup-pattern)."},
    {"clave": "FRACCIONESARANCELARIAS-LIGIE", "nombre": "Fracciones arancelarias LIGIE (tabla vigente)",
     "tipo": "arancel", "ramas": ["COMEX"], "documento": "arancel_FRACCIONES_LIGIE",
     "url": "", "fuente": "economia", "sha256": "", "estado": "pendiente",
     "nota": "TABULAR -> evaluar JSON lookup, NO FAISS."},

    # --- JURISPRUDENCIA / TESIS (corpus NUEVO; requiere metadata tesis!=ley p/ groundedness) ---
    {"clave": "TESIS_SCJN_COMEX", "nombre": "Tesis y jurisprudencias SCJN materia aduanera/comercio exterior",
     "tipo": "tesis", "ramas": ["COMEX"], "documento": "tesis_scjn_comex",
     "url": "https://sjf2.scjn.gob.mx/busqueda-principal-tesis", "fuente": "scjn",
     "sha256": "", "estado": "pendiente",
     "nota": "DECIDIR: ¿FAISS JURISPRUDENCIA separado o por-rama? METADATA debe marcar tesis vs ley."},
    {"clave": "TESIS_TFJA_COMEX", "nombre": "Precedentes TFJA (Tribunal Fed. Justicia Administrativa) comercio exterior",
     "tipo": "tesis", "ramas": ["COMEX"], "documento": "tesis_tfja_comex",
     "url": "https://www.tfja.gob.mx/", "fuente": "tfja",
     "sha256": "", "estado": "pendiente"},
    {"clave": "TESIS_SCJN_FISCAL", "nombre": "Tesis y jurisprudencias SCJN materia fiscal/tributaria",
     "tipo": "tesis", "ramas": ["FISCAL-SAT"], "documento": "tesis_scjn_fiscal",
     "url": "https://sjf2.scjn.gob.mx/busqueda-principal-tesis", "fuente": "scjn",
     "sha256": "", "estado": "pendiente"},
    {"clave": "TESIS_TFJA_FISCAL", "nombre": "Precedentes TFJA materia fiscal",
     "tipo": "tesis", "ramas": ["FISCAL-SAT"], "documento": "tesis_tfja_fiscal",
     "url": "https://www.tfja.gob.mx/", "fuente": "tfja",
     "sha256": "", "estado": "pendiente"},
]


def main():
    # preservar sha/estado previos si el manifiesto ya existe
    previos = {}
    if MANIFEST.exists():
        data_old = yaml.safe_load(open(MANIFEST, encoding="utf-8")) or {}
        for reg in data_old.get("documentos", []):
            k = (reg.get("documento"), tuple(reg.get("ramas", [])))
            previos[k] = reg

    documentos = []
    for rama in RAMAS_OBJETIVO:
        documentos.extend(sembrar_indexados(rama))
    documentos.extend(GAPS)

    # merge de estado/sha previos
    for reg in documentos:
        k = (reg.get("documento"), tuple(reg.get("ramas", [])))
        if k in previos:
            if previos[k].get("sha256"):
                reg["sha256"] = previos[k]["sha256"]
            if reg["estado"] != "indexado" and previos[k].get("estado") in ("descargado", "indexado"):
                reg["estado"] = previos[k]["estado"]

    data = {
        "_meta": {
            "descripcion": "Fuente única de la verdad del corpus. E1 del HANDOFF_CORPUS_2026-08-05_1.",
            "fase_actual": "COMEX + FISCAL-SAT completos (librería + NOMs + jurisprudencia/tesis)",
            "esquema": "clave, nombre, tipo, ramas[dueña primero], documento(=metadata), url, "
                       "fuente, sha256, estado(indexado|descargado|pendiente), nota?",
            "actualizacion": "sha256 dispara reindex; ver corpus_descargar.py y monitor DOF.",
        },
        "documentos": documentos,
    }
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    yaml.safe_dump(data, open(MANIFEST, "w", encoding="utf-8"),
                   allow_unicode=True, sort_keys=False, width=120)

    total = len(documentos)
    idx = sum(1 for d in documentos if d["estado"] == "indexado")
    pend = sum(1 for d in documentos if d["estado"] == "pendiente")
    print(f">>> manifest.yaml escrito: {total} docs  (indexado={idx}, pendiente={pend})")
    print(f"    -> {MANIFEST}")
    for d in documentos:
        if d["estado"] != "indexado":
            print(f"    PENDIENTE [{d['fuente']:10s}] {d['documento']}")


if __name__ == "__main__":
    main()
