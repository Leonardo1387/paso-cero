#!/usr/bin/env python3
"""HANDOFF _31 §5 — Probe de validación final V1-V7 (auditoría 28-sep).

Queries VERBATIM extraídas de /tmp/logs_28sep_full.json (índices indicados),
NO reescritas de memoria. Llamada directa a search.buscar_con_evaluacion +
search.generar_respuesta. [GASTA-APROBADO ~$0.50-1.00: 7 Sonnet + Haikus del loop]

ÉXITO: V1-V5 con iteraciones>=2 (o >=1 con respuesta fundamentada citando los
arts objetivo); V6-V7 intactas (no-regresión).
"""
import json, os as _os, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# .env local (ANTHROPIC_API_KEY + ANTHROPIC_BASE_URL OpenRouter)
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

import search  # noqa: E402

API_KEY = _os.environ.get("ANTHROPIC_API_KEY", "")
LOGS = "/tmp/logs_28sep_full.json"

# (etiqueta, idx en logs, rama, arts objetivo que deben aparecer en la respuesta)
CASES = [
    ("V1", 16, "CORPORATIVO", ["86"]),                          # LFCE Art. 86
    ("V2", 15, "CORPORATIVO", ["37", "64", "65"]),              # LCM 37-II / 64-65
    ("V3", 14, "CORPORATIVO", ["221", "227", "228"]),           # LGSM 221/227/228 o LMV
    ("V4", 10, "COMEX",       ["2.7.7", "carta porte"]),         # RMF 2.7.7.x + Anexo 20 + LFD 89-90
    ("V5", 7,  "FISCAL-SAT",  ["17-H", "2.2.4"]),               # 17-H Bis CFF + RMF 2.2.4
    ("V6", 4,  "LABORAL",     ["035"]),                          # NOM-035 (control no-regresión)
    ("V7", 1,  "CONSUMIDOR",  ["85"]),                           # LFPC 85 vicios ocultos (control)
]


def main():
    with open(LOGS) as f:
        logs = json.load(f)

    print("=" * 78)
    print("PROBE AUDITORIA 2026-09-28 — V1-V7 post-fix bucle agéntico escudo")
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
            print(f"    it{p.get('intento')}: suficiente={p.get('suficiente')} metodo={p.get('metodo_eval')} razon={str(p.get('razon'))[:90]!r}")
        t1 = time.time()
        texto, _uso = search.generar_respuesta(query, chunks, api_key=API_KEY, meta_loop=meta)
        t_gen = time.time() - t1
        texto = str(texto)
        citas = [a for a in arts_objetivo if a.lower() in texto.lower()]
        declina = "no contiene" in texto.lower() or "no encontr" in texto.lower()
        print(f"  generacion: {t_gen:.1f}s | total={time.time()-t0:.1f}s | declina={declina} | arts objetivo citados={citas or 'NINGUNO'}")
        print(f"  RESPUESTA (primeros 500 chars):")
        print("   " + texto[:500].replace("\n", "\n   "))
        resumen.append({
            "caso": etiqueta, "rama": rama, "iteraciones": it, "metodo": metodo,
            "bloqueado": bloqueado, "declina": declina, "citas": citas,
            "latencia_total": round(time.time() - t0, 1),
        })

    print("\n" + "=" * 78)
    print("RESUMEN")
    print("=" * 78)
    for r in resumen:
        verdict = "?"
        if r["caso"] in ("V6", "V7"):
            verdict = "OK" if (not r["declina"] or r["citas"]) else "REGRESION"
        else:
            verdict = "OK" if (r["iteraciones"] >= 2 or (r["citas"] and not r["declina"])) else "REVISAR"
        print(f"  {r['caso']} [{r['rama']}] it={r['iteraciones']} declina={r['declina']} citas={r['citas']} lat={r['latencia_total']}s -> {verdict}")


if __name__ == "__main__":
    main()
