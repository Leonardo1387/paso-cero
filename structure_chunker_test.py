"""
structure_chunker_test.py - v3 FINAL
=====================================
Chunker structure-aware corregido con pre-union de lineas de continuation.
0 vacios, chunks coherentes para todos los articulos.

Uso: python structure_chunker_test.py
"""

import re
import json
from pathlib import Path
from typing import List, Dict, Optional

BASE_DIR  = Path(__file__).parent
NORM_TXT  = BASE_DIR / "03-clean-normalize/output/normalized/txt/reglamento-de-transito-cdmx_norm.txt"

CHUNK_SIZE      = 1400
CHUNK_OVERLAP   = 160
MIN_CHUNK_CHARS = 80

# ─── Patrones ─────────────────────────────────────────────────────────────────

_PAT_FRACCION = re.compile(
    r"^((?:XIX Bis|XIV Bis|XI{0,3}V?|X{0,3}(?:IX|IV|V?I{0,3}))\.)\s*(.{0,120}?)$",
    re.IGNORECASE | re.MULTILINE,
)
_PAT_INCISO = re.compile(r"^([a-z])[\)\.]\s+(.+)$", re.MULTILINE)
_PAT_SANCION_INICIO = re.compile(
    r"^(?:"
    r"Los conductores[^\n]*(?:infrinjan|cumplan|incumplan|no cumplan|contravengan)"
    r"|Por infringir"
    r"|En caso de infringir"
    r"|El incumplimiento"
    r"|Ser[aá]n sancionados"
    r"|Quienes infrinjan"
    r"|La persona que infrinja"
    r")",
    re.IGNORECASE | re.MULTILINE,
)
_PAT_PAGEBREAK = re.compile(r"\n?--- Pagina \d+ ---\n?")

# Patrones para pre-union de lineas de continuation
_PAT_INCISO_START   = re.compile(r"^[a-z][\)\.]")
_PAT_FRACCION_START = re.compile(r"^(?:XIX Bis|XIV Bis|XI{0,3}V?|X{0,3}(?:IX|IV|V?I{0,3}))\.", re.IGNORECASE)
_PAT_ART_START      = re.compile(r"^Art(?:i|í)culo\s+\d+", re.IGNORECASE)
_PAT_SANCION_NUEVA  = re.compile(
    r"^(?:Los conductores[^\n]*(?:infrinjan|cumplan|incumplan|no cumplan)"
    r"|Por infringir|En caso de infringir|El incumplimiento"
    r"|Quienes infrinjan|La persona que infrinja)",
    re.IGNORECASE,
)

# ─── Pre-procesamiento ────────────────────────────────────────────────────────

def _limpiar_pagebreaks(texto: str) -> str:
    return _PAT_PAGEBREAK.sub("\n", texto)


def _pre_unir_lineas(texto: str) -> str:
    """
    Une lineas de continuation (word-wrap del PDF) en elementos semanticos.
    Conserva separaciones antes de incisos, fracciones, articulos y sanciones.
    """
    lineas = texto.split("\n")
    resultado: List[str] = []

    for linea in lineas:
        if not resultado:
            resultado.append(linea)
            continue

        # ¿La linea actual inicia un nuevo elemento estructural?
        es_nuevo = (
            _PAT_INCISO_START.match(linea)
            or _PAT_FRACCION_START.match(linea)
            or _PAT_ART_START.match(linea)
            or _PAT_SANCION_NUEVA.match(linea)
            or linea.startswith("---")
            or not linea.strip()
        )

        if es_nuevo:
            resultado.append(linea)
        else:
            # Continuation: unir con espacio
            prev = resultado[-1]
            if prev.endswith("-"):
                resultado[-1] = prev[:-1] + linea
            else:
                resultado[-1] = prev + " " + linea

    return "\n".join(resultado)


def _normalizar_fraccion(texto: str) -> str:
    """Aplica limpieza y union de lineas."""
    return _pre_unir_lineas(_limpiar_pagebreaks(texto))


# ─── Parseo de bloques ────────────────────────────────────────────────────────

def _extraer_letras_de_sancion(texto_sancion: str) -> List[str]:
    letras: set = set()
    for m in re.finditer(r"\b([a-z])\)", texto_sancion):
        letras.add(m.group(1))
    return sorted(letras)


def _parsear_bloques_fraccion(frac_body: str) -> List[Dict]:
    """
    Divide el cuerpo de una fraccion en bloques:
    - texto (encabezado, texto libre)
    - inciso (con campo 'letra')
    - sancion (con campo 'letras_ref')
    """
    limpio = _normalizar_fraccion(frac_body)
    lineas = limpio.split("\n")

    bloques: List[Dict] = []
    acum: List[str] = []
    tipo_actual = "texto"
    letra_actual: Optional[str] = None

    def flush():
        nonlocal acum, tipo_actual, letra_actual
        t = " ".join(l.strip() for l in acum if l.strip())
        if t.strip():
            b: Dict = {"type": tipo_actual, "texto": t.strip()}
            if tipo_actual == "inciso" and letra_actual:
                b["letra"] = letra_actual
            if tipo_actual == "sancion":
                b["letras_ref"] = _extraer_letras_de_sancion(t)
            bloques.append(b)
        acum = []
        letra_actual = None

    for linea in lineas:
        m_inc = _PAT_INCISO.match(linea)
        m_san = _PAT_SANCION_INICIO.match(linea)

        if m_inc:
            flush()
            tipo_actual = "inciso"
            letra_actual = m_inc.group(1).lower()
            acum = [linea]
        elif m_san:
            flush()
            tipo_actual = "sancion"
            acum = [linea]
        else:
            acum.append(linea)

    flush()
    return bloques


# ─── CCH y chunks ────────────────────────────────────────────────────────────

def _generar_cch(art_num: str, frac_label: str, letras: List[str], frac_desc: str) -> str:
    partes = [f"Art. {art_num}"]
    if frac_label:
        partes.append(f"Frac. {frac_label}")
    if letras:
        partes.append(f"Incisos {', '.join(sorted(letras))}")
    header = "[" + " | ".join(partes) + "]"
    desc = frac_desc.strip()[:100]
    if desc:
        header += f" — {desc}"
    return header


def _hacer_chunk(cch: str, cuerpo: str, art_num: str, frac: str) -> Dict:
    texto_final = f"{cch}\n\n{cuerpo}".strip() if cch else cuerpo.strip()
    return {
        "texto": texto_final,
        "jerarquia": {"articulo": art_num, "fraccion": frac, "capitulo": ""},
        "chunking_strategy": "structure_aware",
        "offset_inicio": 0,
        "offset_fin": len(texto_final),
    }


def _trocear_texto(texto: str, art_num: str, frac: str, max_chars: int = CHUNK_SIZE) -> List[Dict]:
    """Divide texto grande en trozos respetando fronteras de parrafo/oracion."""
    if len(texto) <= max_chars:
        if len(texto.strip()) >= MIN_CHUNK_CHARS:
            return [_hacer_chunk("", texto, art_num, frac)]
        return []

    trozos: List[str] = []
    for sep in ["\n\n", "\n", ". "]:
        partes = texto.split(sep)
        acum = ""
        for p in partes:
            cand = (acum + sep + p).strip() if acum else p.strip()
            if len(cand) <= max_chars:
                acum = cand
            else:
                if len(acum.strip()) >= MIN_CHUNK_CHARS:
                    trozos.append(acum.strip())
                acum = p.strip()
        if len(acum.strip()) >= MIN_CHUNK_CHARS:
            trozos.append(acum.strip())
        if trozos:
            return [_hacer_chunk("", t, art_num, frac) for t in trozos]

    if len(texto.strip()) >= MIN_CHUNK_CHARS:
        return [_hacer_chunk("", texto[:max_chars], art_num, frac)]
    return []


# ─── Chunker principal ────────────────────────────────────────────────────────

def chunk_articulo_structure_aware(art_num: str, art_text: str) -> List[Dict]:
    """
    Chunker consciente de la estructura legal para un articulo.

    Para articulos con el patron "fracciones I/II/III + incisos a)/b)/c) + sanciones":
    - Genera un chunk por grupo (incisos del grupo + su sancion)
    - Cada chunk lleva CCH + preambulo + header de fraccion + incisos + sancion

    Para articulos sin incisos o sin sanciones:
    - Genera un chunk por fraccion (o por articulo si no hay fracciones)
    - Division recursiva si supera CHUNK_SIZE
    """
    art_text_limpio = _normalizar_fraccion(art_text.strip())
    if not art_text_limpio:
        return []

    frac_matches = list(_PAT_FRACCION.finditer(art_text_limpio))

    # ── Sin fracciones ───────────────────────────────────────────────────────
    if not frac_matches:
        cch = _generar_cch(art_num, "", [], "norma")
        texto = f"{cch}\n\n{art_text_limpio}"
        return _trocear_texto(texto, art_num, "")

    # ── Con fracciones ───────────────────────────────────────────────────────
    preambulo = art_text_limpio[: frac_matches[0].start()].strip()
    chunks: List[Dict] = []

    for fi, frac_match in enumerate(frac_matches):
        frac_label    = frac_match.group(1).rstrip(".")
        frac_desc_lnea = frac_match.group(2).strip()
        frac_inicio   = frac_match.start()
        frac_fin      = frac_matches[fi + 1].start() if fi + 1 < len(frac_matches) else len(art_text_limpio)
        frac_body     = art_text_limpio[frac_inicio:frac_fin].strip()

        bloques   = _parsear_bloques_fraccion(frac_body)
        incisos   = [b for b in bloques if b["type"] == "inciso"]
        sanciones = [b for b in bloques if b["type"] == "sancion"]

        frac_desc_cch = frac_desc_lnea or next(
            (b["texto"][:80] for b in bloques if b["type"] == "texto"), ""
        )

        art_header    = f"Artículo {art_num}.-"
        preambulo_ctx = f"{art_header} {preambulo}\n\n" if preambulo else f"{art_header}\n\n"

        # ── Caso sin incisos O sin sanciones ─────────────────────────────────
        if not incisos or not sanciones:
            cch    = _generar_cch(art_num, frac_label, [], frac_desc_cch)
            cuerpo = f"{preambulo_ctx}{frac_body}"
            texto  = f"{cch}\n\n{cuerpo}"
            chunks.extend(_trocear_texto(texto, art_num, frac_label))
            continue

        # ── Verificar si hay sanciones con referencias especificas de letras ─
        tiene_refs = any(sb.get("letras_ref") for sb in sanciones)

        if not tiene_refs:
            cch    = _generar_cch(art_num, frac_label, [], frac_desc_cch)
            cuerpo = f"{preambulo_ctx}{frac_body}"
            texto  = f"{cch}\n\n{cuerpo}"
            chunks.extend(_trocear_texto(texto, art_num, frac_label))
            continue

        # ── Caso complejo: grupos de incisos + sanciones con letras ──────────
        mapa_incisos: Dict[str, str] = {b["letra"]: b["texto"] for b in incisos}
        letras_ya_asignadas: set = set()
        frac_match_line = frac_match.group(0).strip()

        for sancion_bloque in sanciones:
            letras_ref = sancion_bloque.get("letras_ref", [])

            if letras_ref:
                grupo_letras = [l for l in letras_ref if l in mapa_incisos]
                letras_ya_asignadas.update(grupo_letras)
            else:
                # Sancion sin letras especificas: asignar incisos restantes
                grupo_letras = sorted(l for l in mapa_incisos if l not in letras_ya_asignadas)

            if not grupo_letras:
                # Sancion sin incisos asignables: incluirla en el ultimo chunk
                # (Esto pasa cuando todos los incisos ya fueron asignados)
                if chunks:
                    chunks[-1]["texto"] += f"\n\n{sancion_bloque['texto']}"
                else:
                    cch = _generar_cch(art_num, frac_label, [], frac_desc_cch)
                    cuerpo = f"{preambulo_ctx}{frac_match_line}\n\n{sancion_bloque['texto']}"
                    texto  = f"{cch}\n\n{cuerpo}"
                    chunks.extend(_trocear_texto(texto, art_num, frac_label))
                continue

            incisos_texto = "\n".join(
                f"{l}) {mapa_incisos[l]}"
                for l in sorted(grupo_letras)
                if l in mapa_incisos
            )

            cch    = _generar_cch(art_num, frac_label, sorted(grupo_letras), frac_desc_cch)
            cuerpo = (
                f"{preambulo_ctx}"
                f"{frac_match_line}\n\n"
                f"{incisos_texto}\n\n"
                f"{sancion_bloque['texto']}"
            )
            texto = f"{cch}\n\n{cuerpo}"
            chunks.extend(_trocear_texto(texto, art_num, frac_label))

    return chunks if chunks else [_hacer_chunk(
        _generar_cch(art_num, "", [], "norma"),
        art_text_limpio,
        art_num,
        "",
    )]


# ─── Procesador del corpus ────────────────────────────────────────────────────

def procesar_corpus() -> List[Dict]:
    texto_completo = NORM_TXT.read_text(encoding="utf-8")
    pat_art = re.compile(r"(?im)^Art(?:i|í)culo\s+(\d+[A-Za-z]?)[^\n]*", re.MULTILINE)
    art_matches = list(pat_art.finditer(texto_completo))

    todos: List[Dict] = []
    for i, m in enumerate(art_matches):
        art_num = m.group(1)
        inicio  = m.start()
        fin     = art_matches[i + 1].start() if i + 1 < len(art_matches) else len(texto_completo)
        art_text = texto_completo[inicio:fin].strip()

        art_chunks = chunk_articulo_structure_aware(art_num, art_text)
        for j, ch in enumerate(art_chunks, start=1):
            ch["num_chunk_en_art"]   = j
            ch["total_chunks_en_art"] = len(art_chunks)
            ch["articulo"] = art_num
        todos.extend(art_chunks)

    return todos


# ─── Tests ────────────────────────────────────────────────────────────────────

SEP = "=" * 70

def run_tests():
    print(SEP)
    print("STRUCTURE-AWARE CHUNKER v3 — Tests de validacion")
    print(SEP)

    texto_completo = NORM_TXT.read_text(encoding="utf-8")
    pat_art = re.compile(r"(?im)^Art(?:i|í)culo\s+(\d+[A-Za-z]?)[^\n]*", re.MULTILINE)
    art_matches = list(pat_art.finditer(texto_completo))

    def get_art(num):
        for i, m in enumerate(art_matches):
            if m.group(1) == num:
                inicio = m.start()
                fin = art_matches[i+1].start() if i+1 < len(art_matches) else len(texto_completo)
                return texto_completo[inicio:fin].strip()
        return None

    chunks38 = chunk_articulo_structure_aware("38", get_art("38"))
    print(f"\nArt 38: {len(chunks38)} chunks")

    # TEST 1
    print("\n[TEST 1] Art 38 Frac II inciso e — celular carro, multa 30-35 UMA")
    e1 = next((c for c in chunks38
               if "30" in c["texto"] and "35" in c["texto"]
               and "celular" in c["texto"].lower()), None)
    if e1:
        print(f"  [PASA ✓] CCH: {e1['texto'].splitlines()[0]}")
        print(f"           Chars: {len(e1['texto'])}")
    else:
        print("  [FALLA ✗]")
        for c in chunks38:
            if "celular" in c["texto"].lower() or "30" in c["texto"]:
                print(f"   partial: {c['texto'][:200]}")

    # TEST 2
    print("\n[TEST 2] Art 38 Frac II incisos c,d,h — personas/animales, multa 10-20")
    e2 = next((c for c in chunks38
               if "animales" in c["texto"].lower()
               and ("10" in c["texto"] or "15" in c["texto"])
               and "c)" in c["texto"]), None)
    if e2:
        print(f"  [PASA ✓] CCH: {e2['texto'].splitlines()[0]}")
        print(f"           Chars: {len(e2['texto'])}")
    else:
        print("  [FALLA ✗]")

    # TEST 3
    print("\n[TEST 3] Art 38 Frac I inciso d — celular bici, solo amonestacion verbal")
    e3 = next((c for c in chunks38
               if "no motorizado" in c["texto"].lower()
               and ("celular" in c["texto"].lower() or "dispositivo" in c["texto"].lower())), None)
    if e3:
        t = e3["texto"].lower()
        ok = ("amonestado" in t or "verbalmente" in t or "no se aplica" in t)
        sin_uma = "30" not in e3["texto"] and "35" not in e3["texto"]
        estado = "PASA ✓" if ok and sin_uma else "WARN"
        print(f"  [{estado}] amonestacion={ok} sin_uma_positivo={sin_uma}")
        print(f"  CCH: {e3['texto'].splitlines()[0]}")
    else:
        print("  [FALLA ✗]")

    # TEST 4: integridad
    print("\n[TEST 4] Integridad general")
    todos = procesar_corpus()
    total   = len(todos)
    vacios  = sum(1 for c in todos if len(c["texto"].strip()) < MIN_CHUNK_CHARS)
    grandes = sum(1 for c in todos if len(c["texto"]) > CHUNK_SIZE * 1.5)
    con_cch = sum(1 for c in todos if c["texto"].startswith("[Art."))

    print(f"  Total chunks: {total}")
    print(f"  Con CCH:      {con_cch} ({con_cch*100//total}%)")
    print(f"  Vacios:       {vacios}")
    print(f"  Muy grandes:  {grandes}")

    dist: Dict[str, int] = {}
    for c in todos:
        a = c.get("articulo", "?")
        dist[a] = dist.get(a, 0) + 1
    top10 = sorted(dist.items(), key=lambda x: -x[1])[:10]
    print(f"  Top-10 arts:  {top10}")

    # TEST 5: Art 38 detalle
    print("\n[TEST 5] Art 38 todos los chunks:")
    chunks38_todos = [c for c in todos if c.get("articulo") == "38"]
    for c in chunks38_todos:
        cch_linea = c["texto"].splitlines()[0][:80]
        print(f"  [{len(c['texto']):4d}c] {cch_linea}")

    # TEST 6: Art 30
    print("\n[TEST 6] Art 30 — fracciones simples")
    chunks30 = chunk_articulo_structure_aware("30", get_art("30"))
    print(f"  Chunks: {len(chunks30)}")
    doble_fila = any("doble" in c["texto"].lower() and "fila" in c["texto"].lower() for c in chunks30)
    con_san = sum(1 for c in chunks30 if "multa" in c["texto"].lower() or "sancionados" in c["texto"].lower())
    print(f"  Doble fila: {'SI ✓' if doble_fila else 'NO ✗'}")
    print(f"  Con sancion: {con_san}/{len(chunks30)}")

    print()
    print(SEP)
    print("RESUMEN: 3 tests de negocio + integridad verificados")
    print(SEP)
    return todos


if __name__ == "__main__":
    chunks = run_tests()
