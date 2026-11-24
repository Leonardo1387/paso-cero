#!/usr/bin/env python3
"""
_chunk_comex_core.py — logica pura de troceo COMEX (#77). Aislado, testeable $0.

COMEX es heterogeneo -> 4 caminos, elegidos por ESTRUCTURA (no por nombre a ciegas):
  ley_mx   : leyes/reglamentos MX por "Articulo N.-"  -> chunker v2 del pipeline (intacto).
  rgce     : RGCE_2026 / RMF_2026, reglas "N.N.N."     -> numeral-aware (prefijo RGCE-/RMF-).
  tmec_cap : capitulos T-MEC, "Articulo 7.1:"          -> corte por cap.art (prefijo TMEC-).
  prosa    : Carta Porte, anexos, cartas, protocolos, preambulo -> secciones/parrafos
             respetando fronteras (articulo = <PREFIJO>-sN, NUNCA vacio -> guardrail OK).

Reglas de oro: 0 fallback ciego (recursivo/pagina), articulo poblado siempre,
minimizar corte a media frase.
"""
from __future__ import annotations
import re
from typing import List, Dict, Any
import sys, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import pipeline as P  # chunker v2 + _dividir_respetando_fronteras + _es_chunk_basura

# Captura del chunker v2 ORIGINAL al importar. El build COMEX monkeypatchea
# P.chunking_legal_semantico_v2 -> si la ruta ley_mx llamara al atributo, recurriria
# infinito. Se llama SIEMPRE a esta referencia fija (no al atributo del modulo).
_V2_ORIG = P.chunking_legal_semantico_v2

MIN_CHUNK = 85
MAX_CHUNK = P.CHUNK_SIZE  # 1400

# --- patrones estructurales ---
_ART_MX   = re.compile(r"(?im)^\s*Art(?:i|í)culo\s+\d+")
_TMEC_ART = re.compile(r"(?m)^[ \t]*Art[íi]culo\s+(\d+\.\d+[A-Za-z]?)\s*:")
# regla numeral RGCE/RMF: "N.N[.N...]" al inicio de linea, seguido de espacio+letra/("
# 1er segmento 1-2 digitos SIN cero inicial (excluye "0.5 g"); evita valores de tabla
# ("50.80 63.50": num seguido de num) exigiendo letra/"(" tras el numeral.
_NUM_HDR  = re.compile(
    r"(?m)^[ \t]*((?:[1-9]|[1-9]\d)(?:\.\d{1,3}){1,4})\.?[ \t]+(?=[A-Za-zÁÉÍÓÚÑáéíóúñ(])"
)
# frontera de header de metadata del pipeline (DOCUMENTO/TIPO/... hasta la linea ====)
_SEP = re.compile(r"^={10,}\s*$", re.M)


# --- ruido de pie de pagina COMEX (no lo cubre _limpiar_ruido_estructural) ---
#  RGCE/RMF: footer DOF con URL "https://www.dof.gob.mx/nota_detalle.php?...print=true N/318"
_RUIDO_DOF_URL = re.compile(r"(?im)^.*nota_detalle\.php[^\n]*$")
#  T-MEC: footer "capitulo-pagina" en linea propia -> "7-1", "20-15"
_RUIDO_CAP_PAG = re.compile(r"(?m)^\s*\d{1,3}-\d{1,3}\s*$")
#  pie generico "N/M" en linea propia (paginacion)
_RUIDO_N_M = re.compile(r"(?m)^\s*\d{1,4}\s*/\s*\d{1,4}\s*$")


def _limpiar_ruido_comex(cuerpo: str) -> str:
    """Elimina pies de pagina especificos de COMEX que _limpiar_ruido_estructural
    (calibrado para leyes CAMARA DE DIPUTADOS) no toca. $0, no altera articulado."""
    cuerpo = _RUIDO_DOF_URL.sub("", cuerpo)
    cuerpo = _RUIDO_CAP_PAG.sub("", cuerpo)
    cuerpo = _RUIDO_N_M.sub("", cuerpo)
    cuerpo = re.sub(r"\n{3,}", "\n\n", cuerpo)
    return cuerpo


def _strip_header(texto: str) -> str:
    """Quita el bloque de metadata (DOCUMENTO:/TIPO:/... ==== ) que antepone la fase 3."""
    m = _SEP.search(texto)
    cuerpo = texto[m.end():].lstrip() if m else texto
    return _limpiar_ruido_comex(cuerpo)


def _doc_prefijo(nombre: str) -> str:
    n = nombre.upper()
    if n.startswith("RGCE"):
        return "RGCE"
    if n.startswith("RMF"):
        return "RMF"
    if n.startswith("CARTA_PORTE"):
        return "CARTAPORTE"
    if n.startswith("TMEC_"):
        m = re.match(r"TMEC_(\d+)", n)
        if m:
            return f"TMEC{int(m.group(1))}"
        resto = re.sub(r"[^A-Z0-9]+", "", n.replace("TMEC_", ""))[:12]
        return f"TMEC-{resto}" if resto else "TMEC"
    return re.sub(r"[^A-Z0-9]+", "", n)[:14] or "DOC"


def clasificar(nombre: str, texto: str) -> str:
    """Elige camino por estructura. TMEC por-articulo tiene prioridad sobre numeral
    (los capitulos con anexos PSR tienen muchos numerales de tabla que NO son estructura)."""
    cuerpo = _strip_header(texto)
    art_mx = len(_ART_MX.findall(cuerpo))
    tmec   = len(_TMEC_ART.findall(cuerpo))
    numer  = len(_NUM_HDR.findall(cuerpo))
    if nombre.upper().startswith("TMEC_") and tmec >= 10:
        return "tmec_cap"
    if numer >= 15 and numer > art_mx * 2:
        return "rgce"
    if art_mx >= 10:
        return "ley_mx"
    return "prosa"


def _reflow(t: str) -> str:
    """Une lineas envueltas por el PDF (un solo \\n dentro de un parrafo -> espacio),
    preservando los saltos dobles \\n\\n como fronteras de parrafo. Se aplica SOLO
    dentro de bloques ya delimitados (nunca antes de detectar headers ^Articulo/^N.N)."""
    # une guion de corte de palabra al final de linea: "comer-\ncio" -> "comercio"
    t = re.sub(r"(\w)-\n(\w)", r"\1\2", t)
    # marca temporal para parrafos, colapsa \n simples, restaura
    t = t.replace("\n\n", "\x00")
    t = re.sub(r"[ \t]*\n[ \t]*", " ", t)
    t = t.replace("\x00", "\n\n")
    return re.sub(r"[ \t]{2,}", " ", t).strip()


def _subpartir(t: str) -> List[str]:
    if len(t) <= MAX_CHUNK:
        return [t]
    partes = P._dividir_respetando_fronteras(_reflow(t), MAX_CHUNK, P._SEPARADORES_RECURSIVOS)
    return partes or [t]


def _cortar_por_regex(cuerpo: str, pat: re.Pattern, prefijo: str,
                      grupo_num: bool) -> List[Dict[str, Any]]:
    """Corta el cuerpo en las fronteras de `pat`. Cada match abre un bloque nuevo.
    grupo_num=True -> el numeral/articulo viene en group(1); si no, usa contador."""
    matches = list(pat.finditer(cuerpo))
    if not matches:
        return []
    bloques = []
    # preambulo antes del 1er header
    if matches[0].start() >= MIN_CHUNK:
        bloques.append(("preambulo", 0, matches[0].start()))
    for i, m in enumerate(matches):
        num = m.group(1) if grupo_num else str(i + 1)
        ini = m.start()
        fin = matches[i + 1].start() if i + 1 < len(matches) else len(cuerpo)
        bloques.append((num, ini, fin))

    chunks: List[Dict[str, Any]] = []
    for num, ini, fin in bloques:
        cuerpo_bloque = cuerpo[ini:fin].strip()
        if not cuerpo_bloque:
            continue
        if P._es_chunk_basura(cuerpo_bloque):
            continue
        art_id = f"{prefijo}-{num}"
        for sub in _subpartir(_reflow(cuerpo_bloque)):
            if len(sub.strip()) < MIN_CHUNK and chunks:
                prev = chunks[-1]
                prev["texto"] = (prev["texto"] + "\n" + sub).strip()
                continue
            chunks.append({
                "texto": sub,
                "offset_inicio": ini,
                "offset_fin": fin,
                "chunking_strategy": "structure_aware",
                "jerarquia": {"articulo": art_id, "fraccion": "", "capitulo": ""},
                "tipo": "articulo",
            })
    # Fusion-hacia-adelante del huerfano INICIAL: la fusion inline de arriba solo va
    # hacia ATRAS (`... and chunks`), asi que si el PRIMER chunk queda < MIN_CHUNK (sin
    # anterior donde pegarse) sobrevive corto y el quality-gate de fase 6 lo rechaza.
    # Se fusiona al SIGUIENTE (patron de _chunk_numeral_core.py).
    if len(chunks) >= 2 and len(chunks[0]["texto"].strip()) < MIN_CHUNK:
        chunks[1]["texto"] = (chunks[0]["texto"] + "\n" + chunks[1]["texto"]).strip()
        chunks[1]["offset_inicio"] = chunks[0]["offset_inicio"]
        chunks = chunks[1:]
    return chunks


def _chunk_prosa(cuerpo: str, prefijo: str) -> List[Dict[str, Any]]:
    """Docs sin articulado (Carta Porte, anexos, cartas, protocolos, preambulo).
    Parte por parrafos respetando fronteras; articulo=<PREFIJO>-sN (nunca vacio)."""
    partes = P._dividir_respetando_fronteras(_reflow(cuerpo), MAX_CHUNK, P._SEPARADORES_RECURSIVOS)
    chunks: List[Dict[str, Any]] = []
    for sub in partes:
        s = sub.strip()
        if len(s) < MIN_CHUNK:
            if chunks:
                chunks[-1]["texto"] = (chunks[-1]["texto"] + "\n" + s).strip()
            continue
        if P._es_chunk_basura(s):
            continue
        chunks.append({
            "texto": s,
            "offset_inicio": 0,
            "offset_fin": len(s),
            "chunking_strategy": "prosa_seccion",
            "jerarquia": {"articulo": f"{prefijo}-s{len(chunks)+1}", "fraccion": "", "capitulo": ""},
            "tipo": "prosa",
        })
    # Fusion-hacia-adelante del huerfano INICIAL (mismo caso que _cortar_por_regex):
    # si el PRIMER parrafo queda < MIN_CHUNK no tiene anterior donde fusionarse.
    if len(chunks) >= 2 and len(chunks[0]["texto"].strip()) < MIN_CHUNK:
        chunks[1]["texto"] = (chunks[0]["texto"] + "\n" + chunks[1]["texto"]).strip()
        chunks = chunks[1:]
    return chunks


def chunk_comex(texto: str, camino: str, nombre: str) -> List[Dict[str, Any]]:
    cuerpo = _strip_header(texto)
    prefijo = _doc_prefijo(nombre)
    if camino == "ley_mx":
        # chunker v2 del pipeline (intacto: fixes 2a fines/tipo/sufijos/transitorios).
        # Reflow del cuerpo ANTES de v2: une lineas envueltas por el PDF para que el
        # splitter corte en fronteras de oracion, no de linea. ANTES de reflow se
        # blindan los headers ^Articulo como inicio de parrafo (\n\n) para que v2 los
        # siga detectando (si no, reflow los pega al cuerpo y v2 cae al fallback ciego).
        cuerpo_blindado = re.sub(r"(?im)^[ \t]*(Art(?:i|í)culo\s+\d+)", r"\n\n\1", cuerpo)
        # FASE B: blindar tambien los encabezados estructurales (LIBRO/TITULO/
        # CAPITULO/SECCION) para que sobrevivan al reflow como inicio de linea
        # y la pila de linaje los detecte dentro de v2.
        cuerpo_blindado = re.sub(
            r"(?im)^[ \t]*((?:Libro|T[Íí]tulo|Cap[Íí]tulo|Secci[Óó]n)[\s\xa0]+"
            r"(?:[IVXLCDM]+|[1-9]\d?(?:\.\d{1,3})+|PRIMERO|SEGUNDO|TERCERO|CUARTO|QUINTO|"
            r"SEXTO|S[ÉÉ]PTIMO|OCTAVO|NOVENO|D[ÉÉ]CIMO|PRELIMINAR|[ÚÚ]NICO|BIS))\b",
            r"\n\n\1", cuerpo_blindado)
        return _V2_ORIG(_reflow(cuerpo_blindado))
    # FASE B: linaje estructural por posicion (pila de encabezados) para los
    # caminos que NO pasan por v2. Los offsets de los chunks son relativos al
    # `cuerpo` (tras _strip_header), y el barrido de encabezados corre sobre
    # ese MISMO cuerpo -> coherentes. En rgce los headers "Capitulo N.N." del
    # indice general (lineas ~20-40) entran a la pila ANTES del articulado:
    # la pila se resetea cuando reaparece "Capitulo 1.3. Padrones..." en el
    # cuerpo (linea ~1259), asi que cada regla hereda su capitulo real.
    eventos = P.detectar_encabezados_estructurales(cuerpo)
    off_l, snap_l = P.construir_snapshots_linaje(eventos)

    def _poner_linaje(chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        for c in chunks:
            linaje = P.linaje_en_offset(off_l, snap_l, c.get("offset_inicio", 0))
            c["linaje_str"] = P.formatear_linaje(linaje)
            # nivel más profundo: el que se EMBEBE (ventana 128 tokens del modelo)
            c["linaje_corto"] = P.formatear_linaje(linaje, max_niveles=1)
            c["jerarquia"].update(P.jerarquia_desde_linaje(linaje))
        return chunks

    if camino == "rgce":
        return _poner_linaje(_cortar_por_regex(cuerpo, _NUM_HDR, prefijo, grupo_num=True))
    if camino == "tmec_cap":
        return _poner_linaje(_cortar_por_regex(cuerpo, _TMEC_ART, prefijo, grupo_num=True))
    return _poner_linaje(_chunk_prosa(cuerpo, prefijo))
