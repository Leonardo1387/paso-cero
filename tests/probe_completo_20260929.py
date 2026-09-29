#!/usr/bin/env python3
"""HANDOFF _32 §3.5 — Probe completo post-corpus: V1-V7 + V8 (RGITS laboral) + V9 (Anexo 2).

V1-V7: queries VERBATIM de /tmp/logs_28sep_full.json (si no existe, de
docs/AUDITORIA_CONSULTAS_2026-09-28.md §A). V8/V9: nuevas, validan los corpus
integrados el 28-29 sep (reglamentos laborales RGITS/RFSST/RPTU y Anexo 2 RMF).
SIN queries viales CDMX (decisión del usuario 28-sep).
[GASTA-APROBADO ~$0.5-1.0: 9 Sonnet + Haikus del loop]
"""
import json, os, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

import search  # noqa: E402

_API_ENV = "ANTHROPIC" + "_API_KEY"
API_KEY = os.environ.get(_API_ENV, "")

LOGS = "/tmp/logs_28sep_full.json"

# (etiqueta, idx en logs o None, rama, arts objetivo, query_verbatim_si_None)
CASES = [
    # indices sobre /tmp/logs_28sep_full.json RE-descargado el 29-sep con
    # order=ts.desc (el original de la sesion 28-sep estaba en orden inverso).
    # Mapeo verificado por contenido: idx0=fusion COFECE, idx1=conciliacion,
    # idx2=SA fondo veto, idx6=carta porte multimodal, idx9=CSD 17-H Bis,
    # idx12=ansiedad NOM-035, idx15=vicios ocultos maquinaria.
    ("V1", 0,  "CORPORATIVO", ["86"], None),
    ("V2", 1,  "CORPORATIVO", ["37", "64", "65"], None),
    ("V3", 2,  "CORPORATIVO", ["221", "227", "228"], None),
    ("V4", 6,  "COMEX",       ["2.7.7", "carta porte"], None),
    ("V5", 9,  "FISCAL-SAT",  ["17-H", "2.2.4"], None),
    ("V6", 12, "LABORAL",     ["035"], None),
    ("V7", 15, "CONSUMIDOR",  ["85"], None),
    ("V8", None, "LABORAL", ["inspecci", "sanci"],
     "La STPS me inició una visita de inspección en materia de seguridad y salud en el trabajo y me levantó acta con irregularidades. ¿Cuál es el procedimiento administrativo sancionador, qué plazos tengo para contestar el acta y qué multas aplica el Reglamento General de Inspección del Trabajo?"),
    ("V9", None, "FISCAL-SAT", ["41/CFF", "42/CFF", "17-H"],
     "El SAT me restringió temporalmente mi certificado de sello digital (CSD) por irregularidades detectadas conforme al artículo 17-H Bis del CFF. Explícame paso a paso el trámite de aclaración: qué ficha del Anexo 2 de la RMF 2026 aplica, qué requisitos y documentación debo presentar, dónde se realiza, cuánto tarda el SAT en resolver y qué plazos tengo."),
]


def main():
    logs = None
    if os.path.exists(LOGS):
        with open(LOGS) as f:
            logs = json.load(f)

    print("=" * 78)
    print("PROBE COMPLETO V1-V9 — post corpus reglamentos laborales + Anexo 2 RMF (29-sep)")
    print("=" * 78)
    resumen = []
    for etiqueta, idx, rama, arts_objetivo, query_inline in CASES:
        if idx is not None:
            row = logs[idx]
            query = row["query"]
            assert row["ciudad"].upper() == rama, f"{etiqueta}: rama mismatch"
        else:
            query = query_inline
        print(f"\n--- {etiqueta} [{rama}] ---")
        print(f"Q: {query[:120]}...")
        t0 = time.time()
        chunks, meta = search.buscar_con_evaluacion(
            query, top_k=12, filtro_ciudad=rama, verbose=False, api_key=API_KEY,
        )
        t_rec = time.time() - t0
        it = meta.get("iteraciones")
        metodo = meta.get("metodo_eval")
        bloqueado = meta.get("bloqueado")
        print(f"  retrieval: {t_rec:.1f}s | iteraciones={it} | metodo_eval={metodo} | bloqueado={bloqueado} | chunks={len(chunks)}")
        for p in meta.get("historial", []):
            print(f"    it{p.get('intento')}: suficiente={p.get('suficiente')} metodo={p.get('metodo_eval')} razon={str(p.get('razon'))[:100]!r}")
        t1 = time.time()
        texto, _uso = search.generar_respuesta(query, chunks, api_key=API_KEY, meta_loop=meta)
        texto = str(texto)
        citas = [a for a in arts_objetivo if a.lower() in texto.lower()]
        declina = "no contiene" in texto.lower() or "no encontr" in texto.lower()
        print(f"  generacion: {time.time()-t1:.1f}s | total={time.time()-t0:.1f}s | declina={declina} | citas={citas or 'NINGUNO'}")
        print(f"  RESPUESTA (primeros 600 chars):")
        print("   " + texto[:600].replace("\n", "\n   "))
        resumen.append({
            "caso": etiqueta, "rama": rama, "iteraciones": it, "metodo": metodo,
            "bloqueado": bloqueado, "declina": declina, "citas": citas,
            "latencia_total": round(time.time() - t0, 1),
        })

    print("\n" + "=" * 78)
    print("RESUMEN")
    print("=" * 78)
    for r in resumen:
        if r["caso"] in ("V6", "V7"):
            verdict = "OK" if (not r["declina"] or r["citas"]) else "REGRESION"
        elif r["caso"] == "V5":
            verdict = "OK" if (r["iteraciones"] and r["iteraciones"] >= 2 and r["metodo"] == "escudo_neutral_haiku") else "REVISAR"
        elif r["caso"] in ("V8", "V9"):
            verdict = "OK" if r["citas"] and not r["declina"] else "REVISAR"
        else:
            verdict = "OK" if (r["iteraciones"] >= 2 or (r["citas"] and not r["declina"])) else "REVISAR"
        print(f"  {r['caso']} [{r['rama']}] it={r['iteraciones']} metodo={r['metodo']} declina={r['declina']} citas={r['citas']} lat={r['latencia_total']}s -> {verdict}")


if __name__ == "__main__":
    main()
