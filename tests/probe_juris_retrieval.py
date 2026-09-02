#!/usr/bin/env python3
"""
probe_juris_retrieval.py — TAREA E5.1 (HANDOFF_CORPUS_2026-08-06_2).

Verifica $0 (solo embeddings locales, sin API):
  1. GATE: para una rama SIN indice JURISPRUDENCIA (VIAL/CDMX), _recuperar_tesis_juris
     devuelve [] -> el pipeline vial queda byte-identico.
  2. MIXTO: para COMEX y FISCAL-SAT, _recuperar_tesis_juris trae tesis (tipo=tesis)
     y el retriever principal (buscar con _skip_reranker) trae ley (tipo!=tesis).
     Una query mixta debe poder ofrecer AMBOS.

No llama a Anthropic: usa buscar() con _skip_reranker=True y query_override para
evitar step-back/HyDE (que gastarian Haiku). El objetivo es solo comprobar que los
DOS indices responden y que el gate protege a las ramas sin jurisprudencia.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import search  # noqa: E402


def _tipos_de(items):
    return [str(it.get("chunk", {}).get("tipo", "")).strip().lower() for it in items]


def probe_gate_vial():
    """El gate debe devolver [] para ramas sin indice JURISPRUDENCIA.
    ACT 2026-09-01: CONSUMIDOR movido a probe_mixto (ya tiene indice)."""
    print("\n=== 1) GATE (ramas sin jurisprudencia -> []) ===")
    ok = True
    for rama in ["CDMX", "GUADALAJARA", "MONTERREY"]:
        tesis = search._recuperar_tesis_juris(rama, "cualquier consulta de prueba")
        estado = "OK" if tesis == [] else "FAIL"
        if tesis != []:
            ok = False
        print(f"  [{estado}] {rama}: _recuperar_tesis_juris -> {len(tesis)} (esperado 0)")
    return ok

def probe_mixto():
    """COMEX / FISCAL-SAT / CONSUMIDOR: el indice de tesis responde y el de ley responde."""
    print("\n=== 2) MIXTO (ley + tesis por rama) ===")
    casos = [
        ("COMEX", "rectificacion de pedimentos y criterio de la Ley Aduanera"),
        ("FISCAL-SAT", "caducidad de las facultades de comprobacion del SAT (CFF)"),
        ("CONSUMIDOR", "contrato de adhesion clausulas abusivas PROFECO"),
    ]
    ok = True
    for rama, q in casos:
        # Tesis (indice JURISPRUDENCIA, $0)
        tesis = search._recuperar_tesis_juris(rama, q)
        tiene_tesis = len(tesis) > 0 and all(
            str(t.get("chunk", {}).get("tipo", "")).lower() == "tesis" for t in tesis
        )
        # Ley (retriever principal, $0: override evita Haiku, skip_reranker evita Haiku)
        ley = search.buscar(
            q, top_k=8, filtro_ciudad=rama, verbose=False, api_key="",
            _query_override=q, _skip_reranker=True, _es_escudo=True,
        )
        tipos_ley = _tipos_de(ley)
        tiene_ley = any(t != "tesis" for t in tipos_ley) and len(ley) > 0

        estado = "OK" if (tiene_ley and tiene_tesis) else "FAIL"
        if not (tiene_ley and tiene_tesis):
            ok = False
        print(f"  [{estado}] {rama}: ley={tiene_ley} ({len(ley)} chunks) | "
              f"tesis={tiene_tesis} ({len(tesis)} tesis)")
        if tesis:
            ej = tesis[0].get("chunk", {})
            print(f"        ej. tesis -> clave={ej.get('clave','')!r} "
                  f"organo={ej.get('organo','')!r} epoca={ej.get('epoca','')!r}")
    return ok


def main():
    g = probe_gate_vial()
    m = probe_mixto()
    print("\n=== RESUMEN ===")
    print(f"  GATE vial intacto : {'OK' if g else 'FAIL'}")
    print(f"  Retrieval mixto   : {'OK' if m else 'FAIL'}")
    ok = g and m
    print(f"  >>> {'TODO OK' if ok else 'HAY FALLOS'}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
