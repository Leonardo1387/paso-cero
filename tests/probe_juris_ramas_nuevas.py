#!/usr/bin/env python3
"""
probe_juris_ramas_nuevas.py — Verifica $0 (embeddings locales, sin API) que los
índices <RAMA>-JURISPRUDENCIA nuevos (CORPORATIVO / LABORAL / CONSUMIDOR)
responden a queries de su materia y que el filtro _es_tesis_solo_laboral NO
aniquila el índice LABORAL (fix 2026-09-01).

Cada rama es GATED por existencia del índice: si falta, se reporta SKIP
(no FAIL) para poder correr el probe antes de que todos los builds terminen.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import search  # noqa: E402

RAMAS = {
    "CORPORATIVO": [
        ("voto restringido accionistas control sociedad anonima", None),
        ("acta constitutiva inscripcion registro publico de comercio", None),
    ],
    "LABORAL": [
        ("despido injustificado indemnizacion ley federal del trabajo", None),
        ("subcontratacion registro REPSE obligaciones patronales", None),
    ],
    "CONSUMIDOR": [
        ("contrato de adhesion clausulas abusivas PROFECO", None),
        ("error en el precio oferta publica comercio electronico", None),
    ],
}


def main():
    print("=" * 74)
    print("PROBE JURIS RAMAS NUEVAS ($0, sin API)")
    print("=" * 74)
    ok_all = True
    resumen = {}
    for rama, queries in RAMAS.items():
        jdir = ROOT / "07-index" / f"{rama}-JURISPRUDENCIA"
        if not (jdir / "faiss_index.bin").exists() or not (jdir / "metadata.json").exists():
            print(f"  [SKIP] {rama}: índice {rama}-JURISPRUDENCIA aún no existe")
            resumen[rama] = "SKIP"
            continue
        ok_rama = True
        for q, _ in queries:
            tesis = search._recuperar_tesis_juris(rama, q)
            n = len(tesis)
            es_tesis = all(str(t.get("chunk", {}).get("tipo", "")).lower() == "tesis"
                           for t in tesis)
            ok_q = n > 0 and es_tesis
            if not ok_q:
                ok_rama = False
            print(f"  [{'OK  ' if ok_q else 'FAIL'}] {rama} | n={n} tesis | q='{q[:52]}...'")
            if tesis:
                ej = tesis[0].get("chunk", {})
                print(f"        top: clave={ej.get('clave','')!r} "
                      f"organo={ej.get('organo','')!r} epoca={ej.get('epoca','')!r}")
        resumen[rama] = "OK" if ok_rama else "FAIL"
        if not ok_rama:
            ok_all = False
    print("-" * 74)
    print(f"RESUMEN: {resumen}")
    print(f">>> {'TODO OK' if ok_all else 'HAY FALLOS (o índices pendientes)'}")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
