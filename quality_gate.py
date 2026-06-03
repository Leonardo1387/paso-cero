"""
quality_gate.py - Fase 6.1: Validacion del corpus antes de activar el indice
==============================================================================
Ejecutar ANTES de poner un indice en produccion para detectar:
  (1) Chunks huerfanos: articulo="" que rompen el ensamble logico.
  (2) Campos obligatorios nulos: id, texto, ciudad, documento.
  (3) Documentos duplicados por hash SHA-256 del campo 'texto'.
  (4) Cobertura de articulos: cuantos del rango esperado estan presentes.
  (5) Completitud de metadatos cruzados: articulos_relacionados_v2.

Uso:
  python quality_gate.py                          # valida 07-index/faiss_v2/
  python quality_gate.py --indice 07-index/embeddings/
  python quality_gate.py --articulos-esperados 1-89
  python quality_gate.py --umbral-cobertura 0.75  # falla si < 75% cubiertos
  python quality_gate.py --fix-huerfanos          # intenta corregir articulo=""

Codigos de salida:
  0 = corpus valido (paso todos los gates)
  1 = advertencias (hay issues pero no criticos)
  2 = fallo critico (el indice NO debe activarse)
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

BASE_DIR = Path(__file__).parent


# ============================================================
# CONFIGURACION DE CAMPOS OBLIGATORIOS
# ============================================================
CAMPOS_OBLIGATORIOS = ["id", "texto", "ciudad", "documento"]
CAMPOS_RECOMENDADOS = ["articulo", "capitulo", "tags_contextuales",
                       "articulos_relacionados_v2", "sensitivity", "num_chunk"]

# Umbral minimo de cobertura de articulos para no fallar (85% = spec Paso Cero)
UMBRAL_COBERTURA_DEFAULT = 0.85


def _cargar_metadata(indice_dir: Path) -> List[Dict]:
    meta_path = indice_dir / "metadata.json"
    if not meta_path.exists():
        print(f"[ERROR] No se encontro metadata.json en {indice_dir}")
        sys.exit(2)
    with open(meta_path, "r", encoding="utf-8") as f:
        return json.load(f)


def gate_1_huerfanos(registros: List[Dict]) -> Tuple[int, List[Dict]]:
    """Detecta chunks con articulo='' que rompen el ensamble logico."""
    huerfanos = [r for r in registros if not r.get("articulo", "").strip()]
    return len(huerfanos), huerfanos


def gate_2_campos_obligatorios(registros: List[Dict]) -> Tuple[int, List[Dict]]:
    """Detecta chunks con alguno de los campos obligatorios nulo o vacio."""
    problematicos = []
    for r in registros:
        campos_nulos = [c for c in CAMPOS_OBLIGATORIOS
                        if not r.get(c, "")]
        if campos_nulos:
            problematicos.append({**r, "_campos_nulos": campos_nulos})
    return len(problematicos), problematicos


def gate_3_duplicados(registros: List[Dict]) -> Tuple[int, List[str]]:
    """
    Detecta chunks con texto identico usando SHA-256.
    Retorna (n_duplicados, lista_de_ids_duplicados).
    """
    hashes: Dict[str, str] = {}  # hash -> primer id que lo tuvo
    duplicados: List[str] = []
    for r in registros:
        texto = r.get("texto", "")
        h = hashlib.sha256(texto.encode("utf-8")).hexdigest()
        rid = r.get("id", "sin_id")
        if h in hashes:
            duplicados.append(rid)
        else:
            hashes[h] = rid
    return len(duplicados), duplicados


def gate_4_cobertura_articulos(registros: List[Dict],
                                rango: Tuple[int, int] = (1, 89),
                                umbral: float = UMBRAL_COBERTURA_DEFAULT
                                ) -> Tuple[bool, float, Set[int], Set[int]]:
    """
    Verifica que el porcentaje de articulos cubiertos supere el umbral.
    rango: (articulo_minimo, articulo_maximo) esperado en el reglamento.
    Retorna (ok, cobertura, articulos_presentes, articulos_faltantes).
    """
    arts_en_corpus: Set[int] = set()
    for r in registros:
        art_raw = r.get("articulo", "")
        if art_raw:
            try:
                arts_en_corpus.add(int(str(art_raw).strip()))
            except (ValueError, TypeError):
                pass

    arts_esperados = set(range(rango[0], rango[1] + 1))
    arts_faltantes = arts_esperados - arts_en_corpus
    cobertura = len(arts_en_corpus & arts_esperados) / max(len(arts_esperados), 1)
    ok = cobertura >= umbral
    return ok, round(cobertura, 4), arts_en_corpus, arts_faltantes


def gate_5_metadatos_cruzados(registros: List[Dict]) -> Tuple[float, int, int]:
    """
    Verifica que los chunks tengan articulos_relacionados_v2 poblados.
    Retorna (porcentaje_con_cruzados, n_con_cruzados, n_total).
    """
    n_total = len(registros)
    n_con = sum(
        1 for r in registros
        if r.get("articulos_relacionados_v2") or r.get("articulos_relacionados")
    )
    pct = round(n_con / max(n_total, 1), 4)
    return pct, n_con, n_total


def intentar_fix_huerfanos(registros: List[Dict],
                            indice_dir: Path) -> int:
    """
    Fix de huerfanos: intenta inferir el articulo desde el texto
    usando un patron regex simple ('Articulo X' o 'Art. X').
    Solo corrige si el patron es inequivoco (un solo numero en el texto).
    Devuelve el numero de chunks corregidos.
    """
    patron = re.compile(r"art[ií]culo\s+(\d+)", re.IGNORECASE)
    corregidos = 0
    for r in registros:
        if not r.get("articulo", "").strip():
            texto = r.get("texto", "") + " " + r.get("contexto_global", "")
            matches = patron.findall(texto)
            unicos = list(dict.fromkeys(matches))
            if len(unicos) == 1:
                r["articulo"] = unicos[0]
                corregidos += 1
    if corregidos > 0:
        meta_path = indice_dir / "metadata.json"
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(registros, f, ensure_ascii=False, indent=2)
        print(f"[FIX] {corregidos} chunks huerfanos corregidos y guardados en {meta_path.name}")
    return corregidos


def _parsear_rango(s: str) -> Tuple[int, int]:
    """Parsea '1-89' -> (1, 89)."""
    partes = s.split("-")
    return int(partes[0]), int(partes[1])


def main():
    parser = argparse.ArgumentParser(
        description="Quality Gate — valida el corpus RAG antes de produccion"
    )
    parser.add_argument(
        "--indice", default="07-index/faiss_v2",
        help="Directorio del indice a validar (default: 07-index/faiss_v2)"
    )
    parser.add_argument(
        "--articulos-esperados", default="1-89",
        help="Rango de articulos esperados en el corpus, ej '1-89' (default: 1-89)"
    )
    parser.add_argument(
        "--umbral-cobertura", type=float, default=UMBRAL_COBERTURA_DEFAULT,
        help=f"Fraccion minima de cobertura de articulos (default: {UMBRAL_COBERTURA_DEFAULT})"
    )
    parser.add_argument(
        "--fix-huerfanos", action="store_true", default=False,
        help="Intenta corregir chunks con articulo='' usando regex sobre el texto"
    )
    parser.add_argument(
        "--json", action="store_true", default=False,
        help="Salida en formato JSON (para integracion con CI/CD)"
    )
    args = parser.parse_args()

    indice_dir = BASE_DIR / args.indice
    rango = _parsear_rango(args.articulos_esperados)

    registros = _cargar_metadata(indice_dir)
    n_total = len(registros)

    resultado = {
        "indice":  str(indice_dir),
        "total_chunks": n_total,
        "gates": {},
        "ok": True,
        "nivel": "ok",  # ok | advertencia | critico
    }

    fallos_criticos = 0
    advertencias    = 0

    # --- Gate 1: Chunks huerfanos ---
    n_huerfanos, huerfanos = gate_1_huerfanos(registros)
    pct_huerfanos = round(n_huerfanos / max(n_total, 1) * 100, 1)
    critico_g1 = pct_huerfanos > 30.0  # mas del 30% = critico
    resultado["gates"]["huerfanos"] = {
        "n": n_huerfanos,
        "pct": pct_huerfanos,
        "critico": critico_g1,
        "ids_muestra": [h.get("id", "") for h in huerfanos[:5]],
    }
    if critico_g1:
        fallos_criticos += 1
    elif n_huerfanos > 0:
        advertencias += 1

    # --- Gate 2: Campos obligatorios nulos ---
    n_nulos, nulos = gate_2_campos_obligatorios(registros)
    critico_g2 = n_nulos > 0
    resultado["gates"]["campos_nulos"] = {
        "n": n_nulos,
        "critico": critico_g2,
        "muestra": [{"id": c.get("id", ""), "campos": c.get("_campos_nulos", [])}
                    for c in nulos[:5]],
    }
    if critico_g2:
        fallos_criticos += 1

    # --- Gate 3: Duplicados ---
    n_dups, ids_dup = gate_3_duplicados(registros)
    critico_g3 = n_dups > 0
    resultado["gates"]["duplicados"] = {
        "n": n_dups,
        "critico": critico_g3,
        "ids_muestra": ids_dup[:5],
    }
    if critico_g3:
        advertencias += 1  # duplicados son advertencia, no critico

    # --- Gate 4: Cobertura de articulos ---
    ok_g4, cobertura, arts_presentes, arts_faltantes = gate_4_cobertura_articulos(
        registros, rango=rango, umbral=args.umbral_cobertura
    )
    critico_g4 = not ok_g4
    resultado["gates"]["cobertura_articulos"] = {
        "rango": list(rango),
        "articulos_presentes": len(arts_presentes),
        "articulos_faltantes": len(arts_faltantes),
        "cobertura": cobertura,
        "umbral": args.umbral_cobertura,
        "ok": ok_g4,
        "critico": critico_g4,
        "faltantes_muestra": sorted(arts_faltantes)[:20],
    }
    if critico_g4:
        fallos_criticos += 1

    # --- Gate 5: Metadatos cruzados ---
    pct_cruzados, n_con, _ = gate_5_metadatos_cruzados(registros)
    critico_g5 = pct_cruzados < 0.50  # menos del 50% sin metadatos cruzados = advertencia
    resultado["gates"]["metadatos_cruzados"] = {
        "n_con_cruzados": n_con,
        "pct": round(pct_cruzados * 100, 1),
        "ok": not critico_g5,
    }
    if critico_g5:
        advertencias += 1

    # --- Determinar nivel global ---
    if fallos_criticos > 0:
        resultado["ok"]    = False
        resultado["nivel"] = "critico"
    elif advertencias > 0:
        resultado["ok"]    = True
        resultado["nivel"] = "advertencia"
    else:
        resultado["ok"]    = True
        resultado["nivel"] = "ok"

    resultado["fallos_criticos"] = fallos_criticos
    resultado["advertencias"]    = advertencias

    # --- Fix opcional ---
    if args.fix_huerfanos and n_huerfanos > 0:
        n_corregidos = intentar_fix_huerfanos(registros, indice_dir)
        resultado["fix_huerfanos"] = n_corregidos

    # --- Salida ---
    if args.json:
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
    else:
        sep = "=" * 65
        print(sep)
        print("  QUALITY GATE — Validacion del corpus RAG  (Fase 6.1)")
        print(f"  Indice: {indice_dir}")
        print(f"  Total chunks: {n_total}")
        print(sep)

        g = resultado["gates"]
        print(f"\n  Gate 1 — Chunks huerfanos (articulo vacio):")
        print(f"    {n_huerfanos} chunks ({pct_huerfanos}%)  "
              f"{'[CRITICO >30%]' if critico_g1 else '[OK]' if n_huerfanos == 0 else '[ADVERTENCIA]'}")

        print(f"\n  Gate 2 — Campos obligatorios nulos:")
        print(f"    {n_nulos} chunks con campos nulos  "
              f"{'[CRITICO]' if critico_g2 else '[OK]'}")
        for item in g["campos_nulos"]["muestra"]:
            print(f"    -> id={item['id'][:20]}... campos nulos: {item['campos']}")

        print(f"\n  Gate 3 — Duplicados por hash:")
        print(f"    {n_dups} chunks duplicados  "
              f"{'[ADVERTENCIA]' if n_dups > 0 else '[OK]'}")

        print(f"\n  Gate 4 — Cobertura de articulos (rango {rango[0]}-{rango[1]}):")
        print(f"    {len(arts_presentes)} presentes / {rango[1]-rango[0]+1} esperados "
              f"= {round(cobertura*100,1)}%  "
              f"{'[CRITICO]' if critico_g4 else '[OK]'}")
        if arts_faltantes:
            falt_str = ", ".join(str(a) for a in sorted(arts_faltantes)[:15])
            if len(arts_faltantes) > 15:
                falt_str += f"... (+{len(arts_faltantes)-15} mas)"
            print(f"    Faltantes: Arts. {falt_str}")

        print(f"\n  Gate 5 — Metadatos cruzados (articulos_relacionados_v2):")
        print(f"    {n_con}/{n_total} chunks ({round(pct_cruzados*100,1)}%) tienen metadatos cruzados  "
              f"{'[ADVERTENCIA]' if critico_g5 else '[OK]'}")

        print(f"\n{sep}")
        nivel_str = {
            "ok":          "OK  — El corpus puede activarse en produccion",
            "advertencia": "ADVERTENCIA — Hay issues menores. Revisar antes de activar",
            "critico":     "CRITICO  — El corpus NO debe activarse. Corregir primero",
        }[resultado["nivel"]]
        print(f"  Resultado: {nivel_str}")
        print(f"  Fallos criticos: {fallos_criticos}  |  Advertencias: {advertencias}")
        print(sep)

        if args.fix_huerfanos:
            corr = resultado.get("fix_huerfanos", 0)
            print(f"\n  Fix huerfanos: {corr} chunks corregidos por regex.")

    # Codigo de salida
    if resultado["nivel"] == "critico":
        sys.exit(2)
    elif resultado["nivel"] == "advertencia":
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
