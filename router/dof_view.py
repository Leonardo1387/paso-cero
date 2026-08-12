#!/usr/bin/env python3
"""
dof_view.py — Vista DOF (novedades) para app.py (HANDOFF_CORPUS_2026-08-06_2 TAREA D).

Replica el UX del dashboard de Jurisprudencias: recuadros por AREA -> click ->
publicaciones DOF de esa materia -> por publicacion [Descargar TXT] + [Resumir con Haiku].

DISENO (minima invasion, no romper nada):
  - Este modulo SOLO LEE los JSONs que ya genera el pipeline DOF (~/code/dof-pipeline/).
    NO ejecuta ni importa el pipeline DOF. Si el pipeline no existe o no hay datos,
    la vista degrada con un mensaje claro (no lanza excepcion).
  - app.py invoca dof_view.render() detras de un gate de navegacion + st.stop(),
    de modo que la seccion de consulta vial queda 100% intacta cuando el usuario
    esta en la vista de consulta (default).

FUENTE DE DATOS:
  <DOF_ROOT>/data/dof/clasificado/<fecha>.json  -> notas clasificadas por rama.
  Hoy el pipeline solo clasifica COMEX (E1-E3). Otras areas se muestran como
  "el pipeline aun no cubre esta area" hasta que el pipeline las produzca.

COSTO:
  - Listar / descargar TXT: $0 (solo lee JSON local).
  - Resumir: 1 llamada Haiku (~$0.001) SOLO cuando el usuario pulsa "Resumir".
"""
from __future__ import annotations
import json
import os
from pathlib import Path
from typing import Dict, List

import streamlit as st

# Raiz del pipeline DOF (sibling de paso-cero). Override con DOF_PIPELINE_ROOT.
_DEFAULT_DOF_ROOT = Path(__file__).resolve().parent.parent.parent / "dof-pipeline"
DOF_ROOT = Path(os.environ.get("DOF_PIPELINE_ROOT", str(_DEFAULT_DOF_ROOT)))
CLASIFICADO_DIR = DOF_ROOT / "data" / "dof" / "clasificado"

# Areas del dashboard. La clave 'json_key' mapea a la lista dentro del JSON del
# pipeline. Solo COMEX tiene datos hoy; el resto queda listo para cuando el
# pipeline los produzca (mismo patron, agregar json_key cuando exista).
AREAS: List[Dict] = [
    {"nombre": "COMEX", "icono": "🌎", "json_key": "comex",
     "desc": "Comercio exterior, antidumping, aranceles, TIGIE"},
    {"nombre": "FISCAL-SAT", "icono": "💰", "json_key": "fiscal",
     "desc": "Resoluciones SAT, RMF, criterios fiscales"},
    {"nombre": "LABORAL", "icono": "👷", "json_key": "laboral",
     "desc": "Reformas laborales, NOM-STPS, salarios"},
    {"nombre": "VIAL", "icono": "🚗", "json_key": "vial",
     "desc": "Tránsito federal, NOMs SCT, autotransporte"},
]
_JSON_KEY = {a["nombre"]: a["json_key"] for a in AREAS}


def _fechas_disponibles() -> List[str]:
    if not CLASIFICADO_DIR.exists():
        return []
    return sorted(
        (p.stem for p in CLASIFICADO_DIR.glob("*.json")),
        reverse=True,
    )


def cargar_publicaciones_dof(area: str) -> List[Dict]:
    """Lee los JSONs clasificados y devuelve las publicaciones de esa AREA,
    ordenadas por fecha desc. $0 (solo lee disco). Nunca lanza: ante error
    devuelve []. Cada publicacion incluye la 'fecha' de la edicion DOF."""
    key = _JSON_KEY.get(area.strip().upper())
    if not key or not CLASIFICADO_DIR.exists():
        return []
    pubs: List[Dict] = []
    for fecha in _fechas_disponibles():
        fpath = CLASIFICADO_DIR / f"{fecha}.json"
        try:
            data = json.loads(fpath.read_text(encoding="utf-8"))
        except Exception:
            continue
        for nota in data.get(key, []) or []:
            nota = dict(nota)
            nota.setdefault("_fecha_dof", data.get("fecha", fecha))
            pubs.append(nota)
        # incluir tambien 'dudosas' de COMEX (clasificacion no firme) marcadas
        if key == "comex":
            for nota in data.get("dudosas", []) or []:
                nota = dict(nota)
                nota.setdefault("_fecha_dof", data.get("fecha", fecha))
                nota["_dudosa"] = True
                pubs.append(nota)
    return pubs


def _pub_a_txt(pub: Dict) -> str:
    """Arma el TXT descargable a partir de la metadata de la nota DOF.
    (El pipeline guarda titulo+url+dependencia; el texto completo vive en el DOF,
    referenciado por la URL — el DOF tiene TLS expirado, no se descarga aqui.)"""
    razon = (pub.get("clasificacion", {}) or {}).get("razon", "")
    return (
        f"DIARIO OFICIAL DE LA FEDERACION\n"
        f"Fecha edicion : {pub.get('_fecha_dof', '')}\n"
        f"Codigo DOF    : {pub.get('codigo', '')}\n"
        f"Dependencia   : {pub.get('dependencia', '')}\n"
        f"Poder/bucket  : {pub.get('bucket', '')}\n"
        f"Seccion       : {pub.get('seccion', '')}\n"
        f"URL oficial   : {pub.get('url', '')}\n"
        f"{'Clasificacion: ' + razon if razon else ''}\n"
        f"\nTITULO / SUMILLA:\n{pub.get('titulo', '')}\n"
    )


def resumir_con_haiku(pub: Dict, api_key: str = "") -> str:
    """Resume en bullets la publicacion DOF con Claude Haiku (~$0.001).
    Solo se llama al pulsar 'Resumir'. Sin api_key o sin libreria -> mensaje claro
    (no revienta la UI)."""
    api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        return "_[Sin ANTHROPIC_API_KEY configurada — no se puede resumir.]_"
    try:
        import anthropic
    except ImportError:
        return "_[Falta la libreria anthropic en el venv.]_"

    titulo = pub.get("titulo", "")
    dependencia = pub.get("dependencia", "")
    if not titulo:
        return "_[La publicacion no tiene titulo para resumir.]_"

    system = (
        "Eres un analista legal. Resume publicaciones del Diario Oficial de la "
        "Federacion (Mexico) para un abogado ocupado. Responde SOLO con 2-4 vinetas "
        "'- ' (guion + espacio), en espanol, claras y concretas: (1) que ordena o "
        "resuelve, (2) a quien afecta, (3) accion o plazo si aplica. Sin preambulos. "
        "Basate UNICAMENTE en el titulo y la dependencia dados; si el titulo no "
        "alcanza para un punto, omitelo, NO inventes."
    )
    user = f"Dependencia: {dependencia}\nTitulo DOF: {titulo}\n\nResume en vinetas."
    try:
        client = anthropic.Anthropic(api_key=api_key, max_retries=1)
        resp = client.messages.create(
            model="claude-3-5-haiku-latest",
            temperature=0.0,
            max_tokens=300,
            system=system,
            messages=[{"role": "user", "content": user}],
            timeout=30.0,
        )
        partes = [b.text for b in resp.content if getattr(b, "type", "") == "text"]
        return "\n".join(partes).strip() or "_[Haiku no devolvio texto.]_"
    except Exception as e:
        return f"_[Error al resumir: {type(e).__name__}]_"


def render(api_key: str = "") -> None:
    """Dashboard DOF por area (recuadros -> publicaciones -> TXT/Resumir).
    Autonomo: no depende de la ciudad activa ni del pipeline de consulta."""
    st.title("📰 Novedades del DOF por área")
    st.caption(
        "Publicaciones del Diario Oficial de la Federación clasificadas por materia "
        "(fuente: pipeline DOF). Descarga el TXT o pide un resumen en bullets."
    )

    if not CLASIFICADO_DIR.exists():
        st.warning(
            f"No se encontró la salida del pipeline DOF en `{CLASIFICADO_DIR}`. "
            "Corre el pipeline DOF (E1–E3) o define DOF_PIPELINE_ROOT."
        )
        return

    fechas = _fechas_disponibles()
    if fechas:
        st.caption(f"Ediciones DOF procesadas: {', '.join(fechas)}")

    # --- Dashboard: recuadros por area ---
    cols = st.columns(len(AREAS))
    for i, area in enumerate(AREAS):
        pubs = cargar_publicaciones_dof(area["nombre"])
        with cols[i]:
            label = f"{area['icono']} {area['nombre']}\n({len(pubs)})"
            if st.button(label, key=f"dof_area_{area['nombre']}",
                         use_container_width=True):
                st.session_state["dof_area_activa"] = area["nombre"]
            st.caption(area["desc"])

    area_activa = st.session_state.get("dof_area_activa")
    if not area_activa:
        st.info("Selecciona un área para ver sus publicaciones del DOF.")
        return

    st.divider()
    st.subheader(f"Publicaciones — {area_activa}")
    publicaciones = cargar_publicaciones_dof(area_activa)

    if not publicaciones:
        st.info(
            f"No hay publicaciones DOF clasificadas para **{area_activa}** todavía. "
            "El pipeline DOF actualmente cubre COMEX; las demás áreas se poblarán "
            "cuando el pipeline las clasifique."
        )
        return

    for idx, pub in enumerate(publicaciones):
        codigo = pub.get("codigo", str(idx))
        titulo = pub.get("titulo", "(sin título)")
        marca = " · ⚠️ dudosa" if pub.get("_dudosa") else ""
        encabezado = f"[{pub.get('_fecha_dof','')}] {titulo[:110]}{marca}"
        with st.expander(encabezado):
            st.markdown(f"**Dependencia:** {pub.get('dependencia','')}")
            st.markdown(f"**Código DOF:** {codigo} · **Sección:** {pub.get('seccion','')}")
            if pub.get("url"):
                st.markdown(f"[🔗 Ver en el DOF]({pub['url']})")
            razon = (pub.get("clasificacion", {}) or {}).get("razon", "")
            if razon:
                st.caption(f"Clasificación: {razon}")

            c1, c2 = st.columns(2)
            c1.download_button(
                "⬇️ Descargar TXT",
                _pub_a_txt(pub),
                file_name=f"DOF_{codigo}.txt",
                key=f"dof_txt_{codigo}_{idx}",
                use_container_width=True,
            )
            if c2.button("📝 Resumir (Haiku)", key=f"dof_sum_{codigo}_{idx}",
                         use_container_width=True):
                with st.spinner("Resumiendo con Haiku…"):
                    st.session_state[f"dof_resumen_{codigo}_{idx}"] = \
                        resumir_con_haiku(pub, api_key)

            resumen = st.session_state.get(f"dof_resumen_{codigo}_{idx}")
            if resumen:
                st.markdown(resumen)
