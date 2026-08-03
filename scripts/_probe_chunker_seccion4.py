#!/usr/bin/env python3
"""
_probe_chunker_seccion4.py — AUDITORIA $0 del chunker vs los 4 formatos de
numeracion de la Seccion 4 (docs/ARQUITECTURA_RAG_MULTIFUENTE_2026-08-02.md).

NO gasta: solo ejerce los 3 regex REALES de pipeline.py sobre casos sinteticos
que representan cada formato. Reporta, por caso, que art_num CAPTURA el chunker
principal (chunking_legal_semantico_v2) y si coincide con el identificador que
un usuario citaria. Un mismatch = chunk que arrancaria en el lugar equivocado o
metadata 'articulo' incompleto -> el guardrail R1x downstream tendria que
rescatarlo (o vetaria la respuesta).

Uso:  ANTHROPIC_API_KEY= ./venv/bin/python scripts/_probe_chunker_seccion4.py
"""
from __future__ import annotations
import re

# ---- REGEX REALES copiados VERBATIM de pipeline.py (verificar lineas) --------
# chunking_legal_semantico_v2 (PRINCIPAL, pipeline.py ~847):
PAT_ART_V2 = re.compile(
    r"(?im)^Art(?:i|í)culo\s+(\d+[oO°]?\.?(?:-[A-Za-z])?(?:\s+(?:Bis|Ter|Qu[aá]ter))?)[^\n]*",
    re.MULTILINE,
)
# chunking_legal_semantico (FALLBACK legacy, pipeline.py ~910):
PAT_ART_LEGACY = re.compile(
    r"(?im)^\s*(art(?:i|í)culo\s+\d+[A-Za-z]?[^\n]*\.?)",
)
# _chunk_numeral_core._HDR (NOMs, solo si es_numeral()==True):
HDR_NOM = re.compile(
    r"(?m)^[ \t]*((?:[1-9]|1[0-5])(?:\.\d+){1,6})\.?[ \t]+(?=[A-Za-zÁÉÍÓÚÑáéíóúñ(])"
)

# ---- Banco de casos: (formato, texto_header, id_que_el_usuario_citaria) ------
# Cada texto es una linea de header tal como aparece en el corpus.
CASOS = [
    # Formato A — numeral simple (debe capturar limpio)
    ("A-simple", "Artículo 1.", "1"),
    ("A-simple", "Artículo 76.", "76"),
    ("A-simple", "Artículo 151.", "151"),
    ("A-ordinal", "Artículo 5o.-", "5"),          # ordinal comun en leyes viejas
    # Formato B — sufijo letra / Bis / Ter (el guion y letra SON parte del ID)
    ("B-sufijo", "Artículo 1A.", "1A"),            # sin guion (Sec.4 formato B)
    ("B-sufijo", "Artículo 32-A.", "32-A"),
    ("B-sufijo", "Artículo 32-D.", "32-D"),
    ("B-sufijo", "Artículo 29-A.", "29-A"),
    ("B-sufijo", "Artículo 288-A.", "288-A"),
    ("B-bis",    "Artículo 76 Bis.", "76 Bis"),
    ("B-bis",    "Artículo 76 Bis 1.", "76 Bis 1"),  # Bis + numero (Sec.4)
    ("B-bis",    "Artículo 69-B.", "69-B"),
    ("B-bis",    "Artículo 137 bis.", "137 bis"),
    # Formato C — jerarquico con puntos (NOM / circular / acuerdo)
    ("C-jerarq", "Artículo 2.1.3", "2.1.3"),
    ("C-jerarq", "1.4.5.6  Disposicion general", "1.4.5.6"),  # sin 'Articulo'
    ("C-jerarq", "1.4.5.7  Excepcion", "1.4.5.7"),
    # Formato D — fraccion/inciso: header de articulo con fracciones debajo.
    # El HEADER es lo que detecta el regex; las fracciones las corta el
    # _chunk_articulo_structure_aware aparte. Aqui solo validamos el header.
    ("D-frac", "Artículo 151.", "151"),
]


def captura_v2(texto: str):
    m = PAT_ART_V2.search(texto)
    return m.group(1).strip() if m else None


def captura_legacy(texto: str):
    m = PAT_ART_LEGACY.search(texto)
    if not m:
        return None
    # el legacy captura toda la 'frase' del header; extraemos el nucleo numerico
    frase = m.group(1)
    mm = re.search(r"art(?:i|í)culo\s+([0-9][^\n]*?)(?:\.|\s|$)", frase, re.I)
    return mm.group(1).strip() if mm else frase.strip()


def captura_nom(texto: str):
    m = HDR_NOM.search(texto)
    return m.group(1).strip() if m else None


def norm(s):
    """Normaliza para comparar 'igualdad de identificador' de forma laxa:
    minusculas, sin puntos finales, espacios colapsados."""
    if s is None:
        return None
    s = s.strip().lower().rstrip(".").strip()
    s = re.sub(r"\s+", " ", s)
    return s


print("=" * 78)
print("AUDITORIA CHUNKER vs SECCION 4 — 4 formatos de numeracion  ($0)")
print("Regex reales de pipeline.py (v2 principal / legacy fallback / NOM header)")
print("=" * 78)

fmt_stats = {}
mal_v2 = []
for fmt, texto, esperado in CASOS:
    cap_v2 = captura_v2(texto)
    cap_nom = captura_nom(texto)
    # Veredicto: el PRINCIPAL (v2) es el que corre para leyes por-articulo.
    # Para formato C sin 'Articulo', v2 no aplica: lo salva el HDR de NOM.
    if fmt.startswith("C") and not texto.lower().startswith("art"):
        capturado = cap_nom
        motor = "NOM-hdr"
    else:
        capturado = cap_v2
        motor = "v2"
    ok = norm(capturado) == norm(esperado)
    fmt_stats.setdefault(fmt, [0, 0])
    fmt_stats[fmt][0] += 1
    if ok:
        fmt_stats[fmt][1] += 1
    else:
        mal_v2.append((fmt, texto, esperado, capturado, motor))
    flag = "OK " if ok else "MAL"
    print(f"[{flag}] {fmt:10s} | header={texto!r:42s}")
    print(f"       espera={esperado!r:12s} captura({motor})={capturado!r}")

print("-" * 78)
print("RESUMEN POR FORMATO (capturas correctas / total):")
for fmt in sorted(fmt_stats):
    tot, ok = fmt_stats[fmt][0], fmt_stats[fmt][1]
    print(f"  {fmt:10s}  {ok}/{tot}")

print("-" * 78)
tot = len(CASOS)
maln = len(mal_v2)
print(f"TOTAL: {tot - maln}/{tot} capturados correctamente. {maln} MAL.")
if mal_v2:
    print("\nCASOS QUE EL CHUNKER PARTE/ETIQUETA MAL (impacto directo en metadata 'articulo'):")
    for fmt, texto, esp, cap, motor in mal_v2:
        print(f"  - [{fmt}] {texto!r}: esperado {esp!r} pero captura {cap!r}  (motor {motor})")
    print("\nCONSECUENCIA (Seccion 4): metadata 'articulo' queda incompleto/erroneo ->")
    print("busqueda exacta por referencia falla y el guardrail R1x tiene que rescatar")
    print("cada formato huerfano a mano (R1..R1e). Un normalizador canonico unico en")
    print("indexado+query (Seccion 4 Impl.#4) cerraria la familia de bugs de raiz.")
print("=" * 78)
