#!/usr/bin/env python3
"""
_chunk_numeral_core.py — logica pura del chunker numeral-aware para NOMs.
Se importa desde _preprocess_noms.py. Aislado para poder TESTEARLO $0 sin pipeline.

Las NOMs del DOF se estructuran por NUMERALES ("5.2.4.1", "6.1.2.2.2 Fraccion I"),
no por "Articulo N". El chunker v2 del core cortaria por "Articulo N" -> caeria al
fallback por PAGINA que deja articulo="" -> guardrail FALSO-VETA (pitfall critico del
skill / caso ZAPOPAN). Aqui cortamos por numeral y poblamos articulo="NOM012-<numeral>"
(prefijo por NOM: evita colision con Art.N federal y ALIMENTA el guardrail de groundedness).
"""
from __future__ import annotations
import re
from typing import List, Dict, Any

MIN_CHUNK = 85          # >= MIN_CHUNK_CHARS(80) del quality-gate; mas cortos se fusionan/descartan
MAX_CHUNK = 2200        # numerales muy largos se sub-parten en este tamano

# Header de numeral a inicio de linea:
#  - 1er segmento 1-2 digitos SIN cero inicial (excluye "0.8 g", "0.5 g" de tablas)
#  - al menos un ".<digito>" (jerarquia)  -> "5.1", "6.1.2.2.2"
#  - seguido de espacio + LETRA (titulo/clausula) para NO capturar valores de tabla
#    tipo "50.80 63.50" (numero seguido de numero) ni "1.6mm" (sin frontera, \b lo corta)
#  - numeral opcionalmente seguido de un punto final ("3.4." en NOM-087)
_HDR = re.compile(r"(?m)^[ \t]*((?:[1-9]|1[0-5])(?:\.\d+){1,6})\.?[ \t]+(?=[A-Za-zÁÉÍÓÚÑáéíóúñ(])")

# Mapa de deteccion de NOM por su codigo dentro del texto.
_NOM_IDS = ["012", "014", "015", "068", "087"]
_NOM_ALT = {"087": ["087", "87"]}  # el PDF 087 aparece a veces sin el 0


def detectar_prefijo(texto: str) -> str:
    """Devuelve 'NOM012' etc. por FRECUENCIA: una norma se cita a si misma muchas
    mas veces que a las que referencia (NOM-015 menciona NOM-068 en su preambulo,
    asi que 'primer match' fallaba). Se cuenta en TODO el texto y gana la mas repetida."""
    conteo = {}
    for nid in _NOM_IDS:
        variantes = _NOM_ALT.get(nid, [nid])
        total = 0
        for v in variantes:
            total += len(re.findall(rf"NOM[\s\-]*0*{v}\b", texto))
        conteo[nid] = total
    ganador = max(conteo, key=conteo.get)
    return f"NOM{ganador}" if conteo[ganador] > 0 else ""


def es_numeral(texto: str) -> bool:
    """True si el doc esta estructurado por numerales (NOM), no por 'Articulo N'."""
    arts = len(re.findall(r"(?im)^\s*Art(?:i|í)culo\s+\d+", texto))
    nums = len(_HDR.findall(texto))
    return nums >= 15 and nums > arts * 3


def _subpartir(t: str) -> List[str]:
    """Parte un bloque muy largo en trozos <= MAX_CHUNK respetando parrafos."""
    if len(t) <= MAX_CHUNK:
        return [t]
    partes, buf = [], ""
    for par in t.split("\n\n"):
        if buf and len(buf) + len(par) + 2 > MAX_CHUNK:
            partes.append(buf.strip())
            buf = par
        else:
            buf = f"{buf}\n\n{par}" if buf else par
    if buf.strip():
        partes.append(buf.strip())
    return partes or [t]


def chunk_numeral(texto: str, prefijo: str) -> List[Dict[str, Any]]:
    """Corta por numeral. Devuelve chunks {texto, offset_inicio, offset_fin,
    chunking_strategy:'structure_aware', jerarquia:{articulo, fraccion, capitulo}}."""
    texto = texto.strip()
    if not texto:
        return []
    matches = list(_HDR.finditer(texto))
    if not matches:
        return []

    # Preambulo antes del 1er numeral (objetivo/campo de aplicacion) -> chunk propio.
    bloques: List[tuple] = []  # (numeral, inicio, fin)
    pre_ini, pre_fin = 0, matches[0].start()
    if (pre_fin - pre_ini) >= MIN_CHUNK:
        bloques.append(("0", pre_ini, pre_fin))

    for i, m in enumerate(matches):
        num = m.group(1)
        ini = m.start()
        fin = matches[i + 1].start() if i + 1 < len(matches) else len(texto)
        bloques.append((num, ini, fin))

    # Construir chunks; fusionar fragmentos < MIN al anterior.
    chunks: List[Dict[str, Any]] = []
    for num, ini, fin in bloques:
        cuerpo = texto[ini:fin].strip()
        if len(cuerpo) < MIN_CHUNK and chunks:
            prev = chunks[-1]
            prev["texto"] = (prev["texto"] + "\n" + cuerpo).strip()
            prev["offset_fin"] = fin
            continue
        for sub in _subpartir(cuerpo):
            loc = texto.find(sub[:40], ini, fin) if sub[:40] else ini
            if loc == -1:
                loc = ini
            chunks.append({
                "texto": sub,
                "offset_inicio": loc,
                "offset_fin": min(loc + len(sub), len(texto)),
                "chunking_strategy": "structure_aware",
                "jerarquia": {
                    "articulo": f"{prefijo}-{num}" if num != "0" else f"{prefijo}-preambulo",
                    "fraccion": "",
                    "capitulo": "",
                },
            })
    # Filtro final: fusionar al anterior cualquier chunk que quedara < MIN_CHUNK
    # (el quality-gate de fase 6 rechaza texto < MIN_CHUNK_CHARS y bloquea la indexacion).
    limpio: List[Dict[str, Any]] = []
    for c in chunks:
        if len(c["texto"].strip()) < MIN_CHUNK and limpio:
            prev = limpio[-1]
            prev["texto"] = (prev["texto"] + "\n" + c["texto"]).strip()
            prev["offset_fin"] = c["offset_fin"]
        else:
            limpio.append(c)
    # Si el PRIMER chunk aun quedara corto (sin anterior), fusionarlo al siguiente.
    if len(limpio) >= 2 and len(limpio[0]["texto"].strip()) < MIN_CHUNK:
        limpio[1]["texto"] = (limpio[0]["texto"] + "\n" + limpio[1]["texto"]).strip()
        limpio[1]["offset_inicio"] = limpio[0]["offset_inicio"]
        limpio = limpio[1:]
    return limpio
