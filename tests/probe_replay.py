#!/usr/bin/env python3
# probe_replay.py - Harness de replay $0 (read-only, sin API, sin LLM).
# Cosecha cada query real de 07-index/generacion_log.jsonl, la pasa por la capa
# determinista (router.verificador_caso) y la clasifica en 3 senales:
#   VERDE    : hechos detectados; ninguna regla compuesta a medias.
#   ROJO     : disparo PARCIAL N-1 en regla compuesta -> FALLA SILENCIOSA real
#              (la red casi dispara pero un fraseo rompio el match). Fix YA.
#   AMARILLO : CERO hechos -> SIN COBERTURA determinista. NO es respuesta mala:
#              el generador Sonnet puede contestarla 10/10 solo. Es TRIAGE HUMANO.
# Solo ROJO rompe el gate (exit 1). Cierra el bucle: el trafico real es el banco.
import sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from router import verificador_caso as v
LOG = ROOT / "07-index" / "generacion_log.jsonl"

def cargar_reales():
    qs = []
    if not LOG.exists():
        return qs
    with open(LOG, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            q = (d.get("query") or "").strip()
            if q and q.lower() != "test query":
                qs.append(q)
    return qs

def main():
    reglas = v.cargar_reglas().get("reglas", [])
    compuestas = [(r.get("id", "?"), set(r.get("si_hechos", [])))
                  for r in reglas if len(r.get("si_hechos", [])) >= 2]
    reales = cargar_reales()
    verde, amarillo, rojo = [], [], []
    for q in reales:
        hechos = v.detectar_hechos(q)
        if not hechos:
            amarillo.append(q); continue
        parcial = None
        for rid, req in compuestas:
            inter = req & hechos
            if len(req) >= 2 and len(inter) == len(req) - 1:
                parcial = (rid, sorted(inter), sorted(req - hechos)); break
        if parcial:
            rojo.append((q, sorted(hechos), parcial))
        else:
            verde.append((q, sorted(hechos)))
    print("=" * 72)
    print("REPLAY $0  (read-only, sin API)   total=%d queries reales" % len(reales))
    print("  VERDE    (hechos ok)               : %d" % len(verde))
    print("  ROJO     (parcial N-1, FIX YA)     : %d" % len(rojo))
    print("  AMARILLO (sin cobertura, triage)   : %d" % len(amarillo))
    print("=" * 72)
    if rojo:
        print("\n[ROJO] FALLA SILENCIOSA - regla compuesta a medias por fraseo:")
        for q, h, (rid, inter, faltan) in rojo:
            print("  - %s" % q[:90])
            print("      regla=%s  tiene=%s  FALTA=%s" % (rid, inter, faltan))
    if amarillo:
        print("\n[AMARILLO] sin regla determinista (revisar a mano; puede estar 10/10):")
        for q in amarillo:
            print("  - %s" % q[:98])
    if verde:
        print("\n[VERDE] hechos detectados correctamente:")
        for q, h in verde:
            print("  - %-64s %s" % (q[:64], h))
    print("\nSUMMARY verde=%d amarillo=%d rojo=%d" % (len(verde), len(amarillo), len(rojo)))
    return 1 if rojo else 0

if __name__ == "__main__":
    raise SystemExit(main())
