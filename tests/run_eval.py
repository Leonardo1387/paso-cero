#!/usr/bin/env python3
"""
run_eval.py — Prueba de regresion de RECUPERACION para el abogado vial.

QUE HACE
  Corre una lista de queries coloquiales (tests/eval_gold.jsonl) por el MISMO
  path que usa la app de Streamlit y verifica, para cada una, que los articulos
  que DEBEN salir realmente aparezcan en los fragmentos recuperados.
  No genera la respuesta de Sonnet: solo mide RECUPERACION (que es donde estan
  los bugs como "no trajo el Art.62"). Asi una sola corrida te muestra los 30+
  problemas de golpe, en vez de descubrirlos uno por uno.

COSTO (presupuesto B, por-query)
  Path router (lo que usa la app): ~1 llamada Haiku por query.
  ~30 queries  ->  aprox 10-20 centavos USD en total. Barato y repetible.
  El modo --dry NO llama a ninguna API (cuesta $0): valida que todo cargue.

USO
  1) Validar sin gastar nada:      python tests/run_eval.py --dry
  2) Prueba chica (5 queries):     python tests/run_eval.py --limit 5
  3) Prueba completa:              python tests/run_eval.py
  4) Probar el otro motor:         ESTRATEGIA_RAG=hibrido python tests/run_eval.py

SALIDA
  - Tabla PASS/FAIL en pantalla (resumen).
  - Reporte completo en tests/_eval_report.txt (que articulos faltaron en cada fallo).
  - Exit code != 0 si hay fallos (sirve para CI).
"""
import os
import sys
import json
import argparse
import io
import contextlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CASES_DEFAULT = ROOT / "tests" / "eval_gold.jsonl"
REPORT_PATH = ROOT / "tests" / "_eval_report.txt"


def cargar_casos(path):
    casos = []
    with open(path, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln or ln.startswith("#"):
                continue
            casos.append(json.loads(ln))
    return casos


def arts_presentes(chunks):
    """Extrae el conjunto de numeros de articulo presentes en los chunks,
    tolerando las dos formas (router: {'chunk': reg}; hibrido: reg o {'chunk':reg})."""
    out = set()
    for it in chunks or []:
        reg = it.get("chunk", it) if isinstance(it, dict) else {}
        a = str(reg.get("articulo", "")).strip()
        if a:
            out.add(a)
    return out


def recuperar(query, api_key, estrategia):
    """Despacha por la MISMA logica que app.py (_recuperar)."""
    if estrategia == "router":
        from router import retriever_router
        return retriever_router.buscar_con_router(query, api_key=api_key)
    import search
    return search.buscar_con_evaluacion(
        query, top_k=12, filtro_ciudad="CDMX", verbose=False, api_key=api_key
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=str(CASES_DEFAULT))
    ap.add_argument("--limit", type=int, default=0, help="0 = todos")
    ap.add_argument("--estrategia", default=os.environ.get("ESTRATEGIA_RAG", "router"))
    ap.add_argument("--dry", action="store_true", help="No llama API; solo valida carga")
    args = ap.parse_args()

    estrategia = args.estrategia.strip().lower()
    casos = cargar_casos(args.cases)
    if args.limit > 0:
        casos = casos[: args.limit]

    print(f"Motor (ESTRATEGIA_RAG) : {estrategia}")
    print(f"Casos a probar         : {len(casos)}")
    print(f"Archivo de casos       : {args.cases}")

    if args.dry:
        print("\n[DRY] Validacion sin API. Casos cargados OK:")
        for c in casos:
            print(f"  - {c['id']:<22} must={c.get('must')} should={c.get('should')} ({c.get('conf','?')})")
        print("\n[DRY] Todo carga bien. Quita --dry para correr de verdad.")
        return 0

    # cargar API key
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except Exception:
        pass
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if not api_key:
        print("\n[ERROR] No hay ANTHROPIC_API_KEY en .env. Aborto para no fallar a medias.")
        return 2

    lineas_reporte = []
    n_pass = 0
    fallidos = []

    for i, c in enumerate(casos, 1):
        q = c["query"]
        must = [str(a) for a in c.get("must", [])]
        should = [str(a) for a in c.get("should", [])]
        try:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                chunks, _meta = recuperar(q, api_key, estrategia)
            pres = arts_presentes(chunks)
        except Exception as e:
            pres = set()
            chunks = []
            err = f"EXCEPCION: {type(e).__name__}: {e}"
            lineas_reporte.append(f"[{c['id']}] ERROR -> {err}")
            fallidos.append(c["id"])
            print(f"  {i:2d}. {c['id']:<22} ERROR  {err[:60]}")
            continue

        faltan_must = [a for a in must if a not in pres]
        faltan_should = [a for a in should if a not in pres]
        ok = len(faltan_must) == 0
        estado = "PASS" if ok else "FAIL"
        if ok:
            n_pass += 1
        else:
            fallidos.append(c["id"])

        print(f"  {i:2d}. {c['id']:<22} {estado}"
              + ("" if ok else f"  faltan MUST={faltan_must}"))

        lineas_reporte.append(
            f"[{c['id']}] {estado} ({c.get('conf','?')})\n"
            f"    query   : {q}\n"
            f"    must    : {must}   faltan: {faltan_must}\n"
            f"    should  : {should} faltan: {faltan_should}\n"
            f"    arts recuperados ({len(pres)}): {sorted(pres, key=lambda x: (len(x), x))}\n"
        )

    total = len(casos)
    n_fail = total - n_pass
    resumen = f"\nRESULTADO: {n_pass}/{total} PASS  |  {n_fail} FAIL"
    if fallidos:
        resumen += f"\nFALLAN: {fallidos}"
    print(resumen)

    cabecera = (
        f"REPORTE DE RECUPERACION — motor={estrategia} — {n_pass}/{total} PASS\n"
        f"{'='*70}\n"
        "FAIL = un articulo que DEBIA recuperarse (must) no llego al contexto.\n"
        "Revisa los FAIL de conf=alta primero (esos son bugs reales seguros).\n"
        "Los conf=media/baja: confirma TU (eres el experto) que el 'must' sea correcto.\n"
        f"{'='*70}\n\n"
    )
    REPORT_PATH.write_text(cabecera + "\n".join(lineas_reporte) + resumen + "\n", encoding="utf-8")
    print(f"\nReporte completo -> {REPORT_PATH}")

    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
