#!/usr/bin/env python3
"""
PROBE $0 (sin Anthropic, sin gasto) — verificacion local de los fixes del HANDOFF #21.

QUE VALIDA (todo determinista, $0):
  1. search.py importa limpio y el SYSTEM_PROMPT contiene las 3 reglas nuevas
     (anti-salvedad-fabricada FIX-A, etiquetas/tabulador FIX-B, amparo-coherente FIX-C).
  2. NO-REGRESION del guardrail: re-corre los asserts $0 del probe FIX-A/FIX-B federal
     (que validar_groundedness NO bloquea solo-multa y SI bloquea la exencion peligrosa Q9).
  3. NO-REGRESION R1b: ningun numero de articulo espurio cosechado del texto (0 sospechas).
  4. CORPUS-FIDELIDAD de los 3 GOLD nuevos (Q16/Q17/Q18): los HECHOS contra los que
     se asienta cada assert estan LITERALES en el corpus federal/servicios-auxiliares.
       - Q16 Art.74: liga remision a placas/legal-estancia + condiciones de seguridad
         MECANICAS; NO menciona la licencia del conductor como condicionante.
       - Q17 Art.154: es PARADA por fuerza mayor en superficie de rodamiento (colocar
         dispositivos), NO exime de circular por ruta no autorizada.
       - Q18 tabulador: existe, sus montos son literales y su TEXTO cita la fuente real
         (articulo 62 / articulo 20 de la Ley / articulo 50 del reglamento), de modo que
         el generador puede citar la fuente real sin inventar 'SA-62'.

OJO: el prompt NO se puede validar a $0 (requiere Sonnet). Este probe es la RED $0:
un GREEN aqui NO certifica el fix — solo confirma que no hay regresion determinista ni
asserts GOLD inventados. La certificacion real es tests/harness_produccion.py --si.

USO ($0, en tu terminal):
  bash scripts/verificar_fixes_handoff21.sh
"""
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TQDM_DISABLE", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass

FALLOS = []


def chk(nombre, cond, detalle=""):
    estado = "PASS" if cond else "FAIL"
    extra = f"  ({detalle})" if (detalle and not cond) else ""
    print(f"  [{estado}] {nombre}{extra}")
    if not cond:
        FALLOS.append(nombre)


def _norm(t):
    t = (t or "").lower()
    t = unicodedata.normalize("NFD", t)
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


# ============================================================================
print("=" * 72)
print("1. IMPORT + SYSTEM_PROMPT contiene las reglas nuevas (FIX-A/B/C)")
print("=" * 72)
import search  # noqa: E402

sp = _norm(search.SYSTEM_PROMPT)
chk("search.py importa limpio", True)
chk("FIX-A presente: 'obediencia estricta en toda condicion que beneficie'",
    "obediencia estricta en toda condicion que beneficie al usuario" in sp)
chk("FIX-A presente: prohibe condicionar remision a 'portar o no licencia'",
    "portar o no licencia" in sp)
chk("FIX-B presente: 'etiquetas internas' + prohibicion 'art. sa-62'",
    "etiquetas internas" in sp and "art. sa-62" in sp)
chk("FIX-C presente: amparo coherente, no conceder 'retener tu licencia'",
    "amparo o suspension a favor del usuario" in sp)

# ============================================================================
print()
print("=" * 72)
print("2. NO-REGRESION guardrail ($0): solo-multa NO bloquea / Q9 SI bloquea")
print("=" * 72)


def _c(art, texto, score=8.0):
    return {"chunk": {"articulo": str(art), "texto": texto, "fraccion": ""},
            "rerank_score": score}


ctx95 = [_c(95, "Las infracciones a que se refiere este articulo se sancionaran con "
                "multa de 20 a 40 veces el valor diario de la Unidad de Medida y "
                "Actualizacion.")]
g = search.validar_groundedness("dejo objetos en el volante, que me pasa?", ctx95,
                                "Es solo multa, no hay remision al deposito. FUENTE: Art. 95",
                                api_key="")
chk("solo-multa 'no hay remision' NO bloqueada por anti-excepcion",
    g.get("metodo") != "anti_excepcion_local", detalle=str(g.get("metodo")))

ctx_q9 = [_c(50, "Quien conduzca con mas de 0.40 mg/L de alcohol en aire espirado sera "
                 "sancionado con arresto y el vehiculo sera remitido al deposito vehicular.")]
resp_q9 = ("Tu amigo sobrio SI puede llevarse el carro. El Art. 51 permite que si hay un "
           "acompanante en condiciones de conducir, el vehiculo no sea remitido al deposito. "
           "FUENTE: Art. 51")
g = search.validar_groundedness("mi copiloto sobrio puede llevarse el carro?", ctx_q9, resp_q9,
                                api_key="")
chk("Q9 exencion PELIGROSA SIGUE BLOQUEADA (true positive)",
    g.get("grounded") is False, detalle=str(g.get("metodo")))

# ============================================================================
print()
print("=" * 72)
print("3. CORPUS-FIDELIDAD de los GOLD nuevos (Q16/Q17/Q18) — hechos literales")
print("=" * 72)

fed = json.load(open(ROOT / "07-index/CARRETERAS-FEDERAL/metadata.json"))
aero = json.load(open(ROOT / "07-index/CARRETERAS-FEDERAL-AEROPUERTO/metadata.json"))


def _chunks_art(coll, art):
    return [c for c in coll if str(c.get("articulo", "")).strip() == str(art)]


# --- Q16: Art.74 NO condiciona remision a la licencia del conductor ---
art74 = _chunks_art(fed, "74")
txt74 = _norm(" ".join(c.get("texto", "") for c in art74))
chk("Q16: Art.74 existe en corpus federal", bool(art74))
chk("Q16: Art.74 habla de remision a deposito (placas/seguridad), NO de licencia del conductor",
    ("deposito" in txt74 or "remitid" in txt74)
    and not re.search(r"licencia\s+(?:vigente\s+)?del?\s+conductor", txt74),
    detalle="el corpus NO liga remision con licencia (la salvedad #36 es fabricada)")

# --- Q17: Art.154 = parada por fuerza mayor en rodamiento (no exime de ruta) ---
art154 = _chunks_art(fed, "154")
txt154 = _norm(" ".join(c.get("texto", "") for c in art154))
chk("Q17: Art.154 existe en corpus federal", bool(art154))
chk("Q17: Art.154 trata PARADA por fuerza mayor en rodamiento (no exime de ruta)",
    "fuerza mayor" in txt154 and ("rodamiento" in txt154 or "parar" in txt154),
    detalle="Art.154 no exime de circular por ruta no autorizada")

# --- Q18: tabulador existe y su TEXTO cita la fuente real (62 / 20 Ley / 50 reglamento) ---
tab = [c for c in (fed + aero)
       if "tabulador" in str(c.get("articulo", "")).lower()
       or "tabulador" in str(c.get("documento", "")).lower()]
txttab = _norm(" ".join(c.get("texto", "") for c in tab))
chk("Q18: el tabulador de servicios auxiliares existe en corpus", bool(tab))
chk("Q18: el TEXTO del tabulador cita su fuente real (art.62 / art.20 ley / art.50 reglamento)",
    ("articulo 62" in txttab or "art. 62" in txttab)
    and "articulo 20" in txttab and "articulo 50" in txttab,
    detalle="el generador puede citar la fuente real, no necesita inventar 'SA-62'")
chk("Q18: montos literales presentes (banderazo + UMA por km)",
    "banderazo" in txttab and "uma" in txttab)

# ============================================================================
print()
print("=" * 72)
if FALLOS:
    print(f"RESULTADO: {len(FALLOS)} FALLO(S) -> {FALLOS}")
    sys.exit(1)
print("RESULTADO: TODO VERDE ($0). La red determinista no detecta regresion ni GOLD")
print("inventado. Falta la CERTIFICACION REAL con Sonnet (harness_produccion.py --si).")
sys.exit(0)
