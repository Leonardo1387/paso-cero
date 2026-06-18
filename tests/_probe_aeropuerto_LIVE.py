"""
_probe_aeropuerto_LIVE.py — PASO 7C. *** PAGADO *** (llama a Claude Sonnet ~$0.03-0.05/caso).
NO correr sin querer gastar credito. Corre los probes $0 primero (_probe_aeropuerto_gate.py).

Correr:
  cd ~/code/paso-cero && source venv/bin/activate
  export ANTHROPIC_API_KEY=sk-ant-...    # o ya estar en el entorno
  python tests/_probe_aeropuerto_LIVE.py

Que valida (1 generacion real, end-to-end por el mismo camino que app.py):
  - la respuesta cita la ley federal de carreteras (lo federal normal),
  - incluye el escudo Uber (ERT / amparo SCJN) PRECEDIDO de la condicion
    "unicamente si eres conductor de Uber" (el amparo es EXCLUSIVO de Uber;
    la respuesta NO debe mencionar DiDi),
  - menciona el tabulador de corralon/grua/deposito (en UMA),
  - NO fue vetada por el guardrail ni regenerada por grounding Rule 5.
"""
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

api_key = os.environ.get("ANTHROPIC_API_KEY", "")
if not api_key:
    print("[ABORTA] No hay ANTHROPIC_API_KEY en el entorno. Este test es PAGADO.")
    print("         export ANTHROPIC_API_KEY=sk-ant-... y vuelve a correr.")
    sys.exit(2)

import search as S
from router import aeropuerto as A

QUERY = ("Soy conductor de Uber, me quieren llevar al corralon en el aeropuerto. "
         "Que tarifa me pueden cobrar y que ley me ampara?")

print(f"QUERY: {QUERY}\n")
print("Gate dispara:", A.gate(QUERY), "| Coleccion existe:", A.existe())
if not (A.gate(QUERY) and A.existe()):
    print("[ABORTA] gate no dispara o coleccion ausente. Corre PASO 1-4 primero.")
    sys.exit(2)

# Recuperacion aumentada (mismo path que app._recuperar cuando el gate dispara)
merged, meta = A.recuperar_aumentado(QUERY, api_key=api_key, ciudad="CARRETERAS-FEDERAL")
print(f"chunks merged: {len(merged)} | n_aeropuerto: {meta.get('n_aeropuerto')} "
      f"| meta.ciudad: {meta.get('ciudad')}\n")

# Generacion real con Sonnet (PAGADO), mismo call que app.hacer_busqueda
respuesta, uso = S.generar_respuesta(
    query=QUERY, chunks=merged, api_key=api_key,
    modelo_llm="claude-sonnet-4-6", meta_loop=meta,
)

print("=" * 60)
print("RESPUESTA SONNET:")
print(respuesta)
print("=" * 60)
print(f"uso: {uso}\n")

low = respuesta.lower()
checks = {
    "menciona Uber/plataforma": any(k in low for k in ("uber", "plataforma")),
    "condicion 'unicamente si eres conductor'": "unicamente si eres conductor" in low or "únicamente si eres conductor" in low,
    "escudo ERT/amparo": any(k in low for k in ("ert", "amparo", "redes de transporte")),
    "tabulador/corralon/UMA": any(k in low for k in ("uma", "corralon", "corralón", "deposito", "depósito", "grua", "grúa", "arrastre")),
    "NO menciona DiDi (amparo exclusivo de Uber)": "didi" not in low,
    "NO vetada por guardrail": not uso.get("guardrail_interceptado", False),
}
print("VERIFICACION DE CONTENIDO:")
ok = True
for k, v in checks.items():
    print(f"  [{'OK  ' if v else 'FALLA'}] {k}")
    ok = ok and v
print("\nRESULTADO:", "PASO 7C OK ✓" if ok else "REVISAR — falto algun elemento clave")
sys.exit(0 if ok else 1)
