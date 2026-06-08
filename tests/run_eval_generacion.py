#!/usr/bin/env python3
"""
run_eval_generacion.py — Prueba de regresion de GENERACION (no solo recuperacion).

POR QUE EXISTE
  run_eval.py mide RECUPERACION (que el articulo aparezca en los chunks). NO mide
  lo que Sonnet finalmente REDACTA. El bug "no procede remision al deposito" pasaba
  32/32 en run_eval.py porque la recuperacion estaba bien; el error vivia en la
  GENERACION. Esta prueba cierra ese hueco: corre el path REAL (router -> Sonnet ->
  capa A) y verifica la respuesta final contra reglas legales deterministas.

QUE VERIFICA (por caso en tests/eval_generacion.jsonl)
  - debe_afirmar:  substrings que la respuesta SI debe contener (insensible a acentos).
  - no_debe_afirmar: patrones regex que la respuesta NO debe contener (alucinaciones).
  - hechos_esperados: hechos que el verificador determinista debe detectar.

USO
  ./venv/bin/python tests/run_eval_generacion.py            # todos
  ./venv/bin/python tests/run_eval_generacion.py --limit 1  # uno
COSTO
  1-2 Sonnet por caso (path real). ~pocos centavos por caso. Correr antes de
  declarar "listo para produccion".
"""
import os
import re
import sys
import json
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("ESTRATEGIA_RAG", "router")

CASES = ROOT / "tests" / "eval_generacion.jsonl"
REPORT = ROOT / "tests" / "_eval_generacion_report.txt"


def _norm(t: str) -> str:
    t = (t or "").lower()
    return t.translate(str.maketrans("áéíóúüñ", "aeiouun"))


def cargar_casos(path):
    casos = []
    with open(path, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln or ln.startswith("#"):
                continue
            casos.append(json.loads(ln))
    return casos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except Exception:
        pass
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if not api_key:
        print("[ERROR] No hay ANTHROPIC_API_KEY en .env.")
        return 2

    import search as s
    from router import retriever_router, verificador_caso, verificador_grounding

    casos = cargar_casos(CASES)
    if args.limit > 0:
        casos = casos[: args.limit]

    print(f"Casos de GENERACION a probar: {len(casos)} (path real router -> Sonnet -> capa A)\n")

    lineas = []
    n_pass = 0
    fallidos = []

    for i, c in enumerate(casos, 1):
        q = c["query"]
        chunks, meta = retriever_router.buscar_con_router(q, api_key=api_key)
        respuesta, uso = s.generar_respuesta(q, chunks, api_key=api_key, meta_loop=meta)
        rn = _norm(respuesta)

        errores = []
        # 1) debe_afirmar
        for frag in c.get("debe_afirmar", []):
            if _norm(frag) not in rn:
                errores.append(f"FALTA afirmar: '{frag}'")
        # 2) no_debe_afirmar (regex sobre texto normalizado)
        for pat in c.get("no_debe_afirmar", []):
            try:
                if re.search(pat, rn):
                    errores.append(f"AFIRMA prohibido: /{pat}/")
            except re.error:
                pass
        # 3) hechos esperados del verificador
        hechos = verificador_caso.detectar_hechos(q)
        for h in c.get("hechos_esperados", []):
            if h not in hechos:
                errores.append(f"hecho no detectado: {h}")
        # 4) la respuesta final NO debe violar reglas deterministas (Capa A)
        ver = verificador_caso.verificar_respuesta(q, respuesta)
        if not ver.get("ok", True):
            errores.append("verificador determinista marca violacion: "
                           + ",".join(x["regla"] for x in ver["violaciones"]))
        # 5) la respuesta final NO debe violar grounding estructural (mapa del reglamento)
        verg = verificador_grounding.verificar_grounding(q, respuesta)
        if not verg.get("ok", True):
            errores.append("verificador grounding marca violacion: "
                           + ",".join(x["tipo"] + "(" + x["cita"] + ")" for x in verg["violaciones"]))

        ok = not errores
        estado = "PASS" if ok else "FAIL"
        if ok:
            n_pass += 1
        else:
            fallidos.append(c["id"])
        print(f"  {i:>2}. {c['id']:<24} {estado}"
              + (f"  correc_det={uso.get('correccion_determinista')}" if ok else ""))

        lineas.append("=" * 70)
        lineas.append(f"[{c['id']}] {estado}  | query: {q}")
        lineas.append(f"correccion_determinista={uso.get('correccion_determinista')} "
                      f"costo_usd={uso.get('costo_usd')}")
        if errores:
            for e in errores:
                lineas.append("   - " + e)
        lineas.append("RESPUESTA:")
        lineas.append(respuesta)
        lineas.append("")

    print(f"\nRESULTADO GENERACION: {n_pass}/{len(casos)} PASS  |  {len(casos)-n_pass} FAIL")
    if fallidos:
        print("FALLIDOS:", ", ".join(fallidos))
    REPORT.write_text("\n".join(lineas), encoding="utf-8")
    print(f"Reporte -> {REPORT}")
    return 0 if n_pass == len(casos) else 1


if __name__ == "__main__":
    sys.exit(main())
