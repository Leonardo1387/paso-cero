#!/usr/bin/env python3
"""HANDOFF _32 §3.1 — Re-probe SOLO V5+V6 tras fix max_tokens 300->700 + parse parcial.

ÉXITO: metodo_eval=escudo_neutral_haiku (sin [SUFICIENCIA_FALLBACK] ValueError).
[GASTA-APROBADO ~$0.10]
"""
import json, os, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

import search  # noqa: E402

API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
LOGS = "/tmp/logs_28sep_full.json"

CASES = [
    ("V5", 7, "FISCAL-SAT", ["17-H", "2.2.4"]),
    ("V6", 4, "LABORAL", ["035"]),
]


def main():
    with open(LOGS) as f:
        logs = json.load(f)

    print("=" * 78)
    print("RE-PROBE V5+V6 — post fix max_tokens 700 + parse parcial (_32 §1.4)")
    print("=" * 78)
    resumen = []
    for etiqueta, idx, rama, arts_objetivo in CASES:
        row = logs[idx]
        query = row["query"]
        assert row["ciudad"].upper() == rama, f"{etiqueta}: rama mismatch {row['ciudad']} != {rama}"
        print(f"\n--- {etiqueta} [{rama}] (log idx {idx}) ---")
        print(f"Q: {query[:110]}...")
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
            print(f"    it{p.get('intento')}: suficiente={p.get('suficiente')} metodo={p.get('metodo_eval')} razon={str(p.get('razon'))[:120]!r}")
        t1 = time.time()
        texto, _uso = search.generar_respuesta(query, chunks, api_key=API_KEY, meta_loop=meta)
        t_gen = time.time() - t1
        texto = str(texto)
        citas = [a for a in arts_objetivo if a.lower() in texto.lower()]
        declina = "no contiene" in texto.lower() or "no encontr" in texto.lower()
        print(f"  generacion: {t_gen:.1f}s | total={time.time()-t0:.1f}s | declina={declina} | citas={citas or 'NINGUNO'}")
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
        sin_fallback = r["metodo"] != "escudo_fallback"
        print(f"  {r['caso']} [{r['rama']}] it={r['iteraciones']} metodo={r['metodo']} declina={r['declina']} citas={r['citas']} lat={r['latencia_total']}s -> {'OK' if sin_fallback else 'FALLBACK-SIGUE'}")


if __name__ == "__main__":
    main()
