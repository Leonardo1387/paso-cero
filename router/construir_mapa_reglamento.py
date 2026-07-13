"""
construir_mapa_reglamento.py — Deriva un MAPA ESTRUCTURAL del reglamento desde
el texto fuente normalizado. Salida: router/mapa_reglamento.json ($0/query).

POR QUE EXISTE
  El modo de falla #1 de un RAG legal es la CITA INVENTADA: el LLM redacta con
  falsa precision (cita una fraccion derogada, inventa un monto, afirma remision
  al deposito para una infraccion que NO esta en la lista taxativa del Art.67).
  Verificar la respuesta contra reglas escritas de memoria solo caza lo anticipado.
  La defensa correcta es verificar CADA CITA contra la FUENTE.

ESTRATEGIA (hibrida y honesta)
  1) AUTO-DERIVADO del .txt (parse limpio de encabezados de linea, fiable):
       - articulos_existentes, articulos_derogados
       - fracciones_por_articulo, fracciones_derogadas
  2) CURADO + ANCLADO A LA FUENTE (la enumeracion del Art.67 esta embebida en
     prosa juridica multi-salto, fragil para regex). Se codifica una tabla
     verificada por humano LEYENDO el texto (lineas 2550-2580 del .txt) y el
     build VALIDA que frases literales clave SIGAN PRESENTES en el bloque del
     Art.67. Si una reforma del reglamento cambia esas referencias, el build
     FALLA RUIDOSAMENTE en vez de producir un mapa silenciosamente erroneo.

BLUEPRINT
  Motor generico de derivacion + tabla curada por vertical. Para otra ciudad:
  cambia FUENTE_TXT, re-corre, y ajusta _REMISION_CURADA + _ANCLAS_ART67.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:                       # importado como paquete: router.construir_mapa_reglamento
    from . import ciudades as _ciudades
except ImportError:        # ejecutado como script
    import ciudades as _ciudades  # type: ignore

# --- rutas ---------------------------------------------------------------
_BASE = Path(__file__).resolve().parent.parent
# Fuente .txt por defecto = CDMX (layout legacy). Para otra ciudad: pasar --fuente
# o colocar el .txt normalizado en 07-index/<CIUDAD>/fuente_norm.txt.
FUENTE_TXT = _BASE / "03-clean-normalize" / "output" / "normalized" / "txt" / "reglamento-de-transito-cdmx_norm.txt"
# Salida por defecto = la que resuelve ciudades para CDMX (router/mapa_reglamento.json).
SALIDA_JSON = Path(str(_ciudades.paths_ciudad("")["mapa"]))


def _resolver_fuente_txt(ciudad_norm: str, fuente_cli: str | None) -> Path:
    """Resuelve el .txt normalizado fuente de una ciudad.

    Prioridad: --fuente explicito > default CDMX (si CDMX) > convencion
    07-index/<CIUDAD>/fuente_norm.txt. La fuente NO la da paths_ciudad (ese resuelve
    los JSON del indice), por eso se resuelve aqui con una convencion clara.
    """
    if fuente_cli:
        return Path(fuente_cli).expanduser().resolve()
    if ciudad_norm == _ciudades.CIUDAD_DEFECTO:
        return FUENTE_TXT
    return _ciudades.INDEX_ROOT / ciudad_norm / "fuente_norm.txt"

_ROMANOS = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
            "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX",
            "XXI", "XXII", "XXIII", "XXIV", "XXV", "XXVI", "XXVII", "XXVIII", "XXIX", "XXX"]
_ROMANO_SET = set(_ROMANOS)

_RE_ARTICULO = re.compile(r"^\s*Art[ií]culo\s+(\d+)\s*\.?-?\s*(.*)$", re.MULTILINE | re.IGNORECASE)
_RE_FRACCION = re.compile(r"^\s*([IVXLCDM]{1,6})(\s+Bis)?\s*\.\-?\s*(.*)$")
_RE_DEROGA = re.compile(r"\b(se\s+deroga|derogad[oa]|DEROGADO)\b", re.IGNORECASE)


def _norm_ascii(s: str) -> str:
    trans = str.maketrans("áéíóúüñ", "aeiouun")
    return s.lower().translate(trans)


# --- TABLA CURADA: enumeracion de remision del Art.67 -------------------
# Verificada por humano leyendo el texto fuente (lineas 2550-2580 del .txt).
# {art_infraccion: {"fracciones":[...], "todas":bool, "via_67":"<frac del 67>"}}
# "todas"=True  -> cualquier fraccion de ese articulo activa remision.
# Si la respuesta del LLM afirma remision citando un (art,frac) que NO esta aqui,
# el verificador lo marca como alucinacion.
_REMISION_CURADA = {
    "11": {"fracciones": ["III", "X"], "todas": False, "via_67": "I Bis"},
    "30": {"fracciones": ["I", "II", "III", "V", "VI", "VIII", "IX", "X", "XI", "XII", "XIV", "XV", "XVI", "XIX"], "todas": False, "via_67": "II"},
    "34": {"fracciones": ["II", "XI"], "todas": False, "via_67": "II"},
    "35": {"fracciones": ["I", "II"], "todas": False, "via_67": "III"},
    "21": {"fracciones": ["II", "III"], "todas": False, "via_67": "III Bis"},   # CLAVE Q1: NO incluye V
    "37": {"fracciones": ["III"], "todas": False, "via_67": "III Bis"},
    "38": {"fracciones": ["III"], "todas": False, "via_67": "III Bis"},
    "44": {"fracciones": ["I", "II", "IV", "V"], "todas": False, "via_67": "IV"},
    "45": {"fracciones": [], "todas": True, "via_67": "IV"},                     # todas las fracciones del 45
    "48": {"fracciones": ["III"], "todas": False, "via_67": "V"},
    "50": {"fracciones": [], "todas": True, "via_67": "VI"},
    "51": {"fracciones": [], "todas": True, "via_67": "VI"},
    "52": {"fracciones": [], "todas": True, "via_67": "VI"},
}

# Frases LITERALES que deben seguir presentes en el bloque del Art.67 (normalizadas).
# Anclan la tabla curada a la fuente: si una reforma las cambia, el build falla.
_ANCLAS_ART67 = [
    "fracciones ii y iii del articulo 21",          # Q1: art 21 entra por II y III, NO por V
    "todas las fracciones del articulo 45",          # art 45 completo
    "articulos 50, 51 y 52",                         # alcohol/erratica
    "viii. se deroga",                               # Q2: 67-VIII derogada
    "vii. se deroga",                                # 67-VII derogada
    "personas menores de edad, mayores de 65",       # Q2: regla de >65 en parrafos generales
    "se oponen a la remision",                       # Q2: negarse a bajar -> Juez Civico
]

# Anti-regresion Q1: estas frases NO deben aparecer (indicaria que la fraccion V
# del art 21 se volvio causa de remision).
_ANCLAS_PROHIBIDAS_ART67 = [
    "fraccion v del articulo 21",
    "fracciones v del articulo 21",
]


def cargar_texto(fuente: Path) -> str:
    if not fuente.exists():
        sys.exit(f"FUENTE no encontrada: {fuente}")
    return fuente.read_text(encoding="utf-8")


def segmentar_articulos(texto: str) -> dict:
    matches = list(_RE_ARTICULO.finditer(texto))
    bloques: dict = {}
    for i, m in enumerate(matches):
        num = m.group(1)
        ini = m.start()
        fin = matches[i + 1].start() if i + 1 < len(matches) else len(texto)
        if num not in bloques:   # primera aparicion = definicion del articulo
            bloques[num] = texto[ini:fin]
    return bloques


def parsear_fracciones(bloque: str):
    presentes, derogadas = [], []
    for ln in bloque.splitlines()[1:]:   # saltar encabezado del articulo
        fm = _RE_FRACCION.match(ln)
        if not fm:
            continue
        base = fm.group(1).upper()
        if base not in _ROMANO_SET:
            continue
        frac = base + (" Bis" if fm.group(2) else "")
        if frac not in presentes:
            presentes.append(frac)
        if _RE_DEROGA.search(fm.group(3)) and frac not in derogadas:
            derogadas.append(frac)
    return presentes, derogadas


def parsear_excepciones_art68(bloque68: str) -> list:
    etiquetas = []
    bn = _norm_ascii(bloque68)
    if "sustancias toxicas" in bn or "peligrosas" in bn:
        etiquetas.append("sustancias_toxicas_o_peligrosas")
    if "discapacidad" in bn:
        etiquetas.append("distintivo_discapacidad")
    return etiquetas


def validar_anclas_art67(bloque67: str) -> list:
    """Confirma que la tabla curada sigue anclada a la fuente. Devuelve errores."""
    errores = []
    bn = _norm_ascii(bloque67)
    bn = re.sub(r"\s+", " ", bn)   # colapsar saltos de linea para frases multi-linea
    for frase in _ANCLAS_ART67:
        if frase not in bn:
            errores.append(f"ANCLA AUSENTE en Art.67: '{frase}' (la fuente cambio o el parse fallo).")
    for frase in _ANCLAS_PROHIBIDAS_ART67:
        if frase in bn:
            errores.append(f"ANCLA PROHIBIDA presente en Art.67: '{frase}' (regresion Q1: art 21 frac V).")
    # cada articulo de la tabla curada debe aparecer como numero en el bloque
    for art in _REMISION_CURADA:
        if not re.search(rf"\b{art}\b", bn):
            errores.append(f"Art.67: el articulo curado {art} no aparece en el bloque (revisar tabla).")
    return errores


def main(ciudad: str = "", fuente_cli: str | None = None):
    ciudad_norm = _ciudades.normalizar(ciudad)
    is_cdmx = (ciudad_norm == _ciudades.CIUDAD_DEFECTO)
    fuente = _resolver_fuente_txt(ciudad_norm, fuente_cli)
    salida = Path(str(_ciudades.paths_ciudad(ciudad_norm)["mapa"]))
    salida.parent.mkdir(parents=True, exist_ok=True)

    texto = cargar_texto(fuente)
    bloques = segmentar_articulos(texto)

    articulos_existentes = sorted(bloques.keys(), key=lambda s: int(s))
    fracciones_por_articulo, fracciones_derogadas, articulos_derogados = {}, {}, []

    for num, bloque in bloques.items():
        enc = bloque.splitlines()[0] if bloque.splitlines() else ""
        if _RE_DEROGA.search(enc):
            articulos_derogados.append(num)
        pres, derog = parsear_fracciones(bloque)
        if pres:
            fracciones_por_articulo[num] = pres
        if derog:
            fracciones_derogadas[num] = derog

    # --- Tabla CURADA de remision (Art.67) + validacion de anclas: SOLO CDMX. ---
    # La enumeracion taxativa del corralon es conocimiento LEGAL ESPECIFICO de cada
    # reglamento. Para una ciudad nueva el experto legal local la cura a mano DESPUES
    # (editando este builder o el JSON). Por eso, para una ciudad != CDMX:
    #   - NO se valida contra las anclas de CDMX (fallaria con razon: otra ley).
    #   - remision_enumeracion sale VACIA con un aviso explicito en _doc.
    # Asi el AUTO-derivado (articulos/fracciones) queda listo sin bloquear el build.
    if is_cdmx:
        bloque67 = bloques.get("67", "")
        errores67 = validar_anclas_art67(bloque67)
        if errores67:
            print("FALLO DE VALIDACION DEL MAPA (anclas Art.67):", file=sys.stderr)
            for e in errores67:
                print("  -", e, file=sys.stderr)
            sys.exit(2)
        remision = _REMISION_CURADA
        vertical = "abogado_vial_cdmx"
        doc = ("Mapa estructural del reglamento. AUTO-derivado (articulos/fracciones) + "
               "tabla CURADA anclada a la fuente (remision Art.67). NO editar a mano; "
               "re-correr router/construir_mapa_reglamento.py. Usado por el verificador "
               "de grounding ($0/query).")
    else:
        remision = {}
        vertical = f"abogado_vial_{ciudad_norm.lower().replace(' ', '_')}"
        doc = ("Mapa estructural del reglamento. AUTO-derivado (articulos/fracciones). "
               "PENDIENTE: 'remision_enumeracion' VACIA -> el experto legal local debe "
               "curar la enumeracion taxativa de remision al corralon de ESTA ciudad y "
               "anclarla a su fuente (ver _REMISION_CURADA/_ANCLAS_ART67 de CDMX como "
               "plantilla). Hasta entonces el verificador de grounding no veta remisiones "
               "inventadas en esta ciudad.")

    excepciones68 = parsear_excepciones_art68(bloques.get("68", ""))

    try:
        fuente_rel = str(fuente.relative_to(_BASE))
    except ValueError:
        fuente_rel = str(fuente)

    mapa = {
        "_doc": doc,
        "vertical": vertical,
        "fuente": fuente_rel,
        "articulos_existentes": articulos_existentes,
        "articulos_derogados": sorted(articulos_derogados, key=lambda s: int(s)),
        "fracciones_por_articulo": fracciones_por_articulo,
        "fracciones_derogadas": fracciones_derogadas,
        "remision_enumeracion": remision,
        "remision_excepciones_art68": excepciones68,
    }
    salida.write_text(json.dumps(mapa, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"OK -> {salida}")
    print(f"  ciudad                    : {ciudad_norm}{'  (curada)' if is_cdmx else '  (remision PENDIENTE de curar)'}")
    print(f"  articulos existentes      : {len(articulos_existentes)} (1..{articulos_existentes[-1]})")
    print(f"  articulos derogados       : {mapa['articulos_derogados']}")
    print(f"  articulos con fracciones  : {len(fracciones_por_articulo)}")
    print(f"  articulos con fracs derog.: {fracciones_derogadas}")
    if is_cdmx:
        print(f"  remision (Art.67) arts    : {sorted(_REMISION_CURADA.keys(), key=lambda s:int(s))}")
        print(f"  remision Art.21 fracs     : {_REMISION_CURADA['21']['fracciones']}  (NO incluye V = correcto)")
        print(f"  anclas Art.67 verificadas : {len(_ANCLAS_ART67)} OK")
    else:
        print(f"  remision_enumeracion      : {{}} (curar a mano para esta ciudad)")
    print(f"  excepciones Art.68        : {excepciones68}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Deriva mapa_reglamento.json por ciudad ($0, deterministico).")
    ap.add_argument("--ciudad", default="", help="Ciudad (default: CDMX). Ej: GUADALAJARA")
    ap.add_argument("--fuente", default=None,
                    help="Ruta al .txt normalizado fuente (default: CDMX legacy o 07-index/<CIUDAD>/fuente_norm.txt).")
    args = ap.parse_args()
    main(ciudad=args.ciudad, fuente_cli=args.fuente)
