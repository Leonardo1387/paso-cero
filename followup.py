# -*- coding: utf-8 -*-
"""
followup.py — Memoria conversacional intra-sesión (HANDOFF_MVP_2026-09-29_33).

Módulo COMPARTIDO con la lógica probada del carril Streamlit (app.py #34):
  - _RE_FOLLOWUP              : clasificador DETERMINISTA ($0) de follow-ups deícticos.
  - _es_followup              : True si la query depende del turno anterior.
  - _contexto_turno_anterior  : resumen $0 del hilo previo (para reescribir la
                                query con Haiku y para la nota de continuidad).
  - sanear_historial          : valida/recorta el historial que envía el frontend
                                (OPCIÓN A: máx 10 entradas, contenido ≤ 2000 chars).

Formatos de historial tolerados (AMBOS):
  - app.py (Streamlit vial): {"rol", "texto", "chunks"}
  - frontend MVP (Escudo Legal): {"rol", "contenido"}   (sin chunks)

Regla dura: si el clasificador NO dispara, el flujo existente corre sin cambios
(cero regresión para consultas normales). La reescritura NUNCA inventa: solo
reformula con el contexto real del hilo.
"""
import re

# ---------------------------------------------------------------------------
# Clasificador determinista de follow-ups ($0, sin LLM).
# Patrones heredados de app.py:594 (#34) + extensión _33 para anáforas de caso
# práctico multi-turno ("esa exigencia", "las suyas", "lo que hay ahí",
# "adjudicándose eso", "que te mencioné en mi primer mensaje").
# Conservador: solo dispara con ≥1 turno 'bot' previo en el historial.
# ---------------------------------------------------------------------------
_RE_FOLLOWUP = re.compile(
    # --- patrones originales (vial, #34) ---
    r"(?:\b(?:el|ese|dicho|este|esa|esta|la|los|las)\s+"
    r"(?:articul|fracc|seccion|inciso|ley|reglamento|norma|art\b|num))"
    r"|cita(?:me|r|melo|mela)?\b"
    r"|le(?:e|er)(?:sela|selo|le|me)?\b"
    r"|al\s+oficial"
    r"|textual|verbatim|literal"
    r"|\by\s+(?:si|qu[eé]\s+pasa\s+si|ademas|tambi[eé]n|entonces)\b"
    r"|\bqu[eé]\s+pasa\s+si\b"
    r"|mas\s+detalle|expli(?:ca|came)\s+(?:eso|mas)"
    # --- extensión _33: deícticos genéricos en cualquier posición ---
    r"|\b(?:es[oa]s?|est[oa]s?|aquell[oa]s?)\b"
    r"|\bah[ií]\b|\ball[áa]\b"
    r"|\bsuy[ao]s\b"
    # demostrativo + sustantivo de caso (evita sustantivos demasiado genéricos)
    r"|\b(?:el|ese|esa|dicho|dicha|este|esta|la|aquel|aquella|los|las)\s+"
    r"(?:exigencia|fideicomiso|garant[ií]a|cr[eé]dito|prenda|asamblea|"
    r"resoluci[oó]n|supuesto|escenario|giro|multa|boleta|infracci[oó]n)\b"
    # referencia explícita a la conversación previa
    r"|\bmencion(?:é|e|aste|ó|aron)\b|\bte\s+dije\b"
    r"|primer\s+mensaje|(?:consulta|mensaje|pregunta)\s+(?:anterior|previa)"
    r"|anteriormente\b"
    # enclíticos pronominales que remiten al hilo (convencerlo, obligarlo...)
    r"|\b(?:convencer|obligar|entregar|notificar)(?:lo|la|los|las)\b",
    re.IGNORECASE,
)


def _es_followup(query: str, historial: list) -> bool:
    """True si la query nueva es un follow-up que depende del turno anterior.
    Requiere (1) al menos un turno 'bot' previo en el historial y (2) que la
    query contenga deícticos/anáfora (regex). Conservador: ante la duda, False
    -> flujo normal sin cambios."""
    if not historial:
        return False
    if not any(e.get("rol") == "bot" for e in historial):
        return False
    q = (query or "").strip()
    if not q:
        return False
    return bool(_RE_FOLLOWUP.search(q))


_RE_ART_TEXTO = re.compile(r"Art(?:ículo|iculo|\.)?\s*\.?\s*(\d+[A-Za-z]?(?:\s?-\s?[A-Z])?)", re.IGNORECASE)


def _texto_entrada(entrada: dict) -> str:
    """Lee el texto de una entrada del historial tolerando ambos formatos:
    'texto' (app.py Streamlit) o 'contenido' (frontend MVP)."""
    return str(entrada.get("texto") or entrada.get("contenido") or "")


def _contexto_turno_anterior(historial: list) -> str:
    """Arma un resumen compacto del HILO previo al último turno bot:
      - todas las preguntas anteriores del usuario (≤5, c/u ≤400 chars),
      - artículos/fracciones citados (de los chunks ligeros si existen; si no,
        extraídos por regex del texto de la respuesta — formato frontend),
      - extracto de la última respuesta (≤500 chars).
    Usado para reescribir el follow-up (Haiku) y para la nota de continuidad.
    $0 (solo lectura del historial)."""
    if not historial:
        return ""
    # ultimo bot y preguntas previas del hilo
    idx_bot = None
    for i in range(len(historial) - 1, -1, -1):
        if historial[i].get("rol") == "bot":
            idx_bot = i
            break
    if idx_bot is None:
        return ""
    bot = historial[idx_bot]

    preguntas = []
    for j in range(idx_bot):
        e = historial[j]
        if e.get("rol") == "user":
            t = _texto_entrada(e).strip()
            if t:
                preguntas.append(t[:400])
    preguntas = preguntas[-5:]

    arts = []
    for item in bot.get("chunks", []) or []:
        reg = item.get("chunk", {})
        a = reg.get("articulo", "")
        f = reg.get("fraccion", "")
        if a and a != "?":
            etiqueta = f"Art. {a}" + (f", Frac. {f}" if f and f != "-" else "")
            if etiqueta not in arts:
                arts.append(etiqueta)

    resp_texto = _texto_entrada(bot)
    if not arts and resp_texto:
        # formato frontend (sin chunks): extraer los Art. citados del texto
        for a in _RE_ART_TEXTO.findall(resp_texto):
            etiqueta = f"Art. {a.strip()}"
            if etiqueta not in arts:
                arts.append(etiqueta)
    arts_str = "; ".join(arts[:8])
    resp_extracto = resp_texto[:500]

    partes = []
    if len(preguntas) == 1:
        partes.append(f"Pregunta previa del usuario: {preguntas[0].strip()}")
    elif preguntas:
        partes.append(
            "Preguntas previas del usuario (hilo de la conversacion):\n"
            + "\n".join(f"{i}) {p.strip()}" for i, p in enumerate(preguntas, 1))
        )
    if arts_str:
        partes.append(f"Articulos/fracciones citados: {arts_str}")
    if resp_extracto:
        partes.append(f"Respuesta previa (extracto): {resp_extracto.strip()}")
    return "\n".join(partes)


def sanear_historial(raw, max_entradas: int = 10, max_chars: int = 2000) -> list:
    """Valida y normaliza el historial recibido del frontend (OPCIÓN A, _33 §3.1a):
    max 10 entradas, solo roles user/bot, contenido truncado a 2000 chars.
    Devuelve lista de {"rol", "contenido"} — nunca lanza."""
    if not isinstance(raw, list):
        return []
    out = []
    for e in raw[-max_entradas:]:
        if not isinstance(e, dict):
            continue
        rol = str(e.get("rol", "")).strip().lower()
        if rol not in ("user", "bot"):
            continue
        contenido = _texto_entrada(e).strip()[:max_chars]
        if not contenido:
            continue
        out.append({"rol": rol, "contenido": contenido})
    return out
