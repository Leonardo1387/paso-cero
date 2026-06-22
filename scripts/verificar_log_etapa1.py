#!/usr/bin/env python3
"""
verificar_log_etapa1.py — Verificacion $0 del documento auditable (Etapa 1).
============================================================================
Corre DESPUES de hacer 2-3 consultas en vivo con el server levantado y
CACHE_MODO=off. NO gasta LLM: solo lee el JSONL del dia y valida.

Comprueba:
  - El JSONL existe y todas sus lineas parsean.
  - Cada linea trae los campos esperados, INCLUYENDO los nuevos de reglamento
    (reglamento, reglamento_id, reglamento_fuentes).
  - Coherencia de reglamento: avisa (no falla) cuando reglamento_fuentes incluye
    un corpus distinto al reglamento elegido -> augmentacion cruzada (p.ej.
    aeropuerto/federal sobre una consulta CDMX). Es informativo para la auditoria.
  - Imprime el resumen del dia con el desglose por_reglamento.

Uso:
  cd ~/code/paso-cero && source venv/bin/activate
  python scripts/verificar_log_etapa1.py            # dia de hoy
  python scripts/verificar_log_etapa1.py 2026-06-20 # un dia concreto
"""
import json
import sys
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
LOG_DIR = BASE / "data" / "logs_consultas"

CAMPOS_MINIMOS = {
    "ts", "id", "ciudad", "query", "via",
    "reglamento", "reglamento_id", "reglamento_familia", "reglamento_fuentes",
    "respuesta", "fuentes_citadas", "chunks_ids", "articulos_recuperados",
    "cache_hit", "guardrail", "bloqueado", "veredicto",
}

# Familia de jurisdiccion para registros viejos que aun no traigan el campo.
_FAMILIA = {
    "CDMX": "CDMX",
    "CARRETERAS-FEDERAL": "FEDERAL",
    "CARRETERAS-FEDERAL-AEROPUERTO": "FEDERAL",
}


def _familia_local(clave) -> str:
    c = (str(clave or "").strip().upper()) or "CDMX"
    if c == "CDMX":
        return "CDMX"
    return _FAMILIA.get(c, c)


def main() -> int:
    dia = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    ruta = LOG_DIR / f"consultas_{dia}.jsonl"

    if not ruta.exists():
        print(f"[FALLO] No existe el log del dia: {ruta}")
        print("        ¿Hiciste alguna consulta con el server levantado y LOG_CONSULTAS=on?")
        return 1

    lineas, errores = [], 0
    for n, ln in enumerate(ruta.open(encoding="utf-8"), 1):
        ln = ln.strip()
        if not ln:
            continue
        try:
            lineas.append(json.loads(ln))
        except Exception as e:
            errores += 1
            print(f"[FALLO] Linea {n} no parsea: {e}")

    print(f"Archivo : {ruta}")
    print(f"Lineas validas: {len(lineas)}   (errores de parseo: {errores})")
    if not lineas:
        print("[FALLO] No hay lineas validas que verificar.")
        return 1

    # Validacion de campos
    faltan_global = set()
    for i, r in enumerate(lineas):
        faltan = CAMPOS_MINIMOS - set(r.keys())
        if faltan:
            faltan_global |= faltan
            print(f"[FALLO] Linea {i+1} sin campos: {sorted(faltan)}")
    if not faltan_global:
        print("[OK] Todas las lineas traen los campos minimos (incluye reglamento*).")

    # Detalle por consulta + tripwire de CRUCE DE FAMILIA (CDMX <-> FEDERAL).
    # Este cruce es imposible por diseno (las capas aumentadoras estan gateadas
    # por ciudad.startswith("CARRETERAS-FEDERAL") en api.py/_recuperar). Si APARECE,
    # es un bug real y el verificador debe ponerse ROJO. Federal + anexo federal
    # (misma familia FEDERAL) es ESPERADO y NO dispara nada.
    print("\n--- DETALLE POR CONSULTA ---")
    cruces_familia = 0
    for i, r in enumerate(lineas, 1):
        fam_elegida = r.get("reglamento_familia") or _familia_local(r.get("reglamento_id"))
        fuentes = r.get("reglamento_fuentes") or []
        claves_fuente = [f.get("clave") for f in fuentes if isinstance(f, dict)]
        fams_fuente = sorted(set(
            str(f.get("familia")) for f in fuentes
            if isinstance(f, dict) and f.get("familia")
        ))
        # Cruce REAL: una fuente de familia distinta a la elegida.
        cruce = [f for f in fams_fuente if f and f != fam_elegida]
        via = r.get("via")
        hit = "HIT" if r.get("cache_hit") else ("BLOQ" if r.get("bloqueado") else "vivo")
        marca = ""
        if cruce:
            cruces_familia += 1
            marca = f"  <<< CRUCE DE FAMILIA {fam_elegida}->{cruce} (BUG, NO debe pasar)"
        print(f"{i:>2}. [{via}/{hit}] familia={fam_elegida} "
              f"fuentes_familias={fams_fuente or '[]'} claves={claves_fuente or '[]'}{marca}")
        print(f"     query: {str(r.get('query',''))[:70]}")
        print(f"     fuentes_citadas: {r.get('fuentes_citadas')}")

    # Resumen del dia (reusa logger_consultas)
    print("\n--- RESUMEN DEL DIA ---")
    try:
        sys.path.insert(0, str(BASE))
        import logger_consultas as L
        res = L.resumen(dia)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    except Exception as e:
        print(f"(no se pudo cargar el resumen: {e})")

    # Aviso de tripwire de cruce de familia (resumen)
    if cruces_familia:
        print(f"\n[ROJO] {cruces_familia} consulta(s) con CRUCE DE FAMILIA (CDMX<->FEDERAL).")
        print("       Esto NO debe ocurrir por diseno: revisa el gate de _recuperar en api.py.")
    else:
        print("\n[OK] Ningun cruce de familia (CDMX<->FEDERAL). Aislamiento de jurisdiccion intacto.")

    # Veredicto final
    ok = (errores == 0 and not faltan_global and cruces_familia == 0)
    print("\n==> " + ("VERDE: log auditable con metadata de reglamento OK."
                       if ok else "ROJO: revisar los [FALLO]/[ROJO] de arriba."))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
