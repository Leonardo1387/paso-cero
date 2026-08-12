#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
app_legal.py  —  MVP Plataforma Jurídica Paso Cero (cascarón Nivel 1 de la VISIÓN)
Puerto 8503.  ARCHIVO NUEVO. NO toca app.py (:8501 vial) ni app_comex.py (:8502).

Alcance reducido de este MVP (decisión sesión #83):
  MÓDULO A — CEREBRO LEGAL RAG:  COMEX  +  FISCAL-SAT   (LABORAL y Carta Porte fuera por ahora)
  MÓDULO B — DASHBOARD DE INTEGRACIONES:
      · DOF diario  (pipeline ~/code/dof-pipeline, datos REALES ya extraídos)
          - cada publicación: tarjeta con resumen en bullets (bajo demanda, Haiku) +
            texto íntegro del DOF descargable (lo que se publicó, letra por letra).
      · Buscador de tesis y jurisprudencias  (COMEX + FISCAL, FAISS real, $0).

Reglas del proyecto respetadas:
  · $0 primero: abrir la app y navegar NO gasta. El RAG (Sonnet/Haiku) y el
    "Generar resumen" (Haiku) SOLO se disparan con un clic explícito del usuario.
  · No-regresión: reusa search.buscar_con_evaluacion / search.generar_respuesta tal cual.
  · Honestidad: nada inventado; jurisprudencias se muestran como maqueta rotulada.

Correr:  streamlit run app_legal.py --server.port 8503
"""
import os
import re
import sys
import glob
import json
import time
import uuid
import datetime
from pathlib import Path

import streamlit as st

# --------------------------------------------------------------------------
# Rutas base
# --------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent                       # .../code/paso-cero
DOF_DIR = BASE_DIR.parent / "dof-pipeline" / "data" / "dof"      # .../code/dof-pipeline/data/dof
ENV_PATH = BASE_DIR / ".env"
LOG_DIR = BASE_DIR / "logs"
LOG_PATH = LOG_DIR / "consultas_legal.jsonl"                      # auditoría de consultas RAG (local, $0)

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

MODELO_SONNET = "claude-sonnet-4-6"
MODELO_HAIKU = "claude-haiku-4-5"

# Ramas del cerebro legal listas en este MVP -> mapean 1:1 a filtro_ciudad de search.py
RAMAS_RAG = {
    "COMEX / Aduanero": "COMEX",
    "FISCAL-SAT": "FISCAL-SAT",
}

# Indices FAISS con jurisprudencias disponibles -> rama_label: filtro_ciudad
RAMAS_JURIS_FAISS = {
    "COMEX / Aduanero": "COMEX",
    "FISCAL-SAT": "FISCAL-SAT",
}
INDEX_DIR = BASE_DIR / "07-index"


# --------------------------------------------------------------------------
# Utilidades $0 (sin API)
# --------------------------------------------------------------------------
def load_env_key() -> str:
    """Lee ANTHROPIC_API_KEY del entorno o del .env de paso-cero. NUNCA la imprime."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return os.environ["ANTHROPIC_API_KEY"]
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("ANTHROPIC_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def _parse_frontmatter(texto_md: str):
    """Separa el front-matter YAML simple (--- ... ---) del cuerpo de un .md del DOF."""
    meta = {}
    cuerpo = texto_md
    if texto_md.lstrip().startswith("---"):
        partes = texto_md.split("---", 2)
        if len(partes) >= 3:
            bloque, cuerpo = partes[1], partes[2]
            for line in bloque.splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip().strip('"')
    return meta, cuerpo.strip()


@st.cache_data(show_spinner=False)
def cargar_publicaciones_dof():
    """
    Escanea data/dof/clasificado/*.json (competentes) y las une con el texto
    íntegro en data/dof/texto/<fecha>/<codigo>.md. Devuelve lista de dicts.
    100% local, $0. Devuelve [] si el pipeline aún no ha corrido.
    """
    pubs = []
    clasif_dir = DOF_DIR / "clasificado"
    if not clasif_dir.is_dir():
        return pubs

    for jpath in sorted(clasif_dir.glob("*.json"), reverse=True):
        try:
            data = json.loads(jpath.read_text(encoding="utf-8"))
        except Exception:
            continue
        fecha = data.get("fecha", jpath.stem)
        for nota in data.get("comex", []):
            codigo = nota.get("codigo", "")
            md_path = DOF_DIR / "texto" / fecha / f"{codigo}.md"
            cuerpo, caracteres, tiene_texto = "", 0, False
            if md_path.exists():
                fm, cuerpo = _parse_frontmatter(md_path.read_text(encoding="utf-8"))
                caracteres = int(fm.get("caracteres", len(cuerpo) or 0) or 0)
                tiene_texto = True
            pubs.append({
                "fecha": fecha,
                "codigo": codigo,
                "titulo": nota.get("titulo", ""),
                "dependencia": nota.get("dependencia", ""),
                "bucket": nota.get("bucket", ""),
                "seccion": nota.get("seccion", ""),
                "materias": nota.get("clasificacion", {}).get("haiku", {}).get("materias", ["COMEX"]),
                "url": nota.get("url", ""),
                "cuerpo": cuerpo,
                "caracteres": caracteres,
                "tiene_texto": tiene_texto,
                "md_path": str(md_path) if tiene_texto else "",
            })
    return pubs


def _limpiar_titulo_duplicado(cuerpo: str, titulo: str) -> str:
    """El DOF duplica el título al inicio del cuerpo; lo dejamos tal cual para fidelidad."""
    return cuerpo


@st.cache_data(show_spinner=False)
def cargar_tesis_juris(filtro_ciudad: str) -> list:
    """
    Carga las tesis/jurisprudencias desde el metadata.json del FAISS de la rama
    {filtro_ciudad}-JURISPRUDENCIA. 100% local, $0. Devuelve lista de dicts.
    Los campos garantizados: id, clave, documento, tipo_documento, tipo,
    texto, organo, registro, epoca, sala, fechaPublicacion.
    materia es opcional (solo COMEX tiene el campo).
    """
    rama_index = filtro_ciudad.rstrip("/").upper() + "-JURISPRUDENCIA"
    meta_path = INDEX_DIR / rama_index / "metadata.json"
    if not meta_path.exists():
        return []
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            registros = data
        elif isinstance(data, dict):
            registros = data.get("registros", data.get("chunks", []))
        else:
            registros = []
        # Normalizacion defensiva de campos
        out = []
        for r in registros:
            if not isinstance(r, dict):
                continue
            out.append({
                "id":               r.get("id", ""),
                "clave":            r.get("clave", r.get("documento", "")),
                "documento":        r.get("documento", ""),
                "tipo_documento":   r.get("tipo_documento", "tesis"),
                "tipo":             r.get("tipo", "tesis"),
                "texto":            r.get("texto", ""),
                "organo":           r.get("organo", r.get("owner", "")),
                "registro":         str(r.get("registro", "")),
                "epoca":            r.get("epoca", ""),
                "sala":             r.get("sala", ""),
                "materia":          r.get("materia", ""),
                "fechaPublicacion": r.get("fechaPublicacion", r.get("fecha_creacion", "")),
            })
        return out
    except Exception:
        return []


def _buscar_tesis_texto(tesis: list, query: str) -> list:
    """
    Busqueda textual simple sobre clave + texto (rubro + cuerpo).
    Devuelve la lista filtrada. $0, sin API, sin embeddings.
    Terminos AND: todos deben aparecer. Case-insensitive, sin acentos obligatorios.
    """
    if not query.strip():
        return tesis
    import unicodedata

    def norm(s):
        s = s.lower()
        return "".join(
            c for c in unicodedata.normalize("NFKD", s)
            if not unicodedata.combining(c)
        )

    q_norm = norm(query)
    terminos = [t for t in q_norm.split() if t]
    resultado = []
    for t in tesis:
        haystack = norm(t["clave"] + " " + t["texto"] + " " + t["organo"] + " " + t["materia"])
        if all(term in haystack for term in terminos):
            resultado.append(t)
    return resultado


def _fecha_iso_a_display(fecha_iso: str) -> str:
    """Convierte '2026-03-13T10:16:00Z' a '13 mar 2026'."""
    try:
        dt = datetime.datetime.fromisoformat(fecha_iso.replace("Z", "+00:00"))
        meses = ["ene","feb","mar","abr","may","jun","jul","ago","sep","oct","nov","dic"]
        return f"{dt.day} {meses[dt.month - 1]} {dt.year}"
    except Exception:
        return fecha_iso[:10] if fecha_iso else ""


def _rango_fecha(fecha_iso: str, rango: str) -> bool:
    """True si la tesis cae dentro del rango seleccionado."""
    if rango == "Todo":
        return True
    try:
        dt = datetime.datetime.fromisoformat(fecha_iso.replace("Z", "+00:00"))
        hoy = datetime.datetime.now(tz=datetime.timezone.utc)
        dias = {"Este mes": 31, "Ultimos 3 meses": 92, "Ultimo año": 366}.get(rango, 99999)
        return (hoy - dt).days <= dias
    except Exception:
        return True


def _sjf_url(registro: str) -> str:
    """URL directa al Semanario Judicial de la Federacion para una tesis."""
    reg = str(registro).strip()
    if reg and reg.isdigit():
        return f"https://sjf2.scjn.gob.mx/detalle/tesis/{reg}"
    return ""


# --------------------------------------------------------------------------
# Sistema de logs de auditoría (100% local, $0) — persiste cada consulta RAG a
# logs/consultas_legal.jsonl (un JSON por línea) para poder auditar después si
# el sistema contesta bien contra el corpus. NO hay UI: se revisa el archivo.
# --------------------------------------------------------------------------
_RE_FUENTE = re.compile(r"[Aa]rt(?:[íi]culo|\.)?\s*([0-9]+[A-Za-z\-]*)")


def _extraer_fuentes_citadas(respuesta: str) -> list:
    """Parsea los 'Art. N' que aparecen EN la respuesta generada (orden de aparición,
    sin duplicados). Aproxima el campo 'fuentes_citadas' del esquema Supabase vial."""
    vistos, out = set(), []
    for m in _RE_FUENTE.finditer(respuesta or ""):
        art = m.group(1).strip().lstrip("0") or m.group(1).strip()
        clave = art.lower()
        if clave and clave not in vistos:
            vistos.add(clave)
            out.append(f"Art. {art}")
    return out


def _shape_chunks(chunks: list):
    """Extrae (articulos_recuperados, chunks_ids, documentos) del shape real de search.py:
    cada item = {'chunk': reg, 'rerank_score': float}; reg tiene documento/articulo/id."""
    articulos, ids, docs = [], [], []
    for c in chunks or []:
        reg = c.get("chunk", {}) if isinstance(c, dict) else {}
        art = str(reg.get("articulo", "")).strip()
        cid = str(reg.get("id", "")).strip()
        doc = str(reg.get("documento", "")).strip()
        if art:
            articulos.append(art)
        if cid:
            ids.append(cid)
        if doc and doc not in docs:
            docs.append(doc)
    return articulos, ids, docs


def registrar_consulta(registro: dict) -> None:
    """Append de una línea JSON al log de auditoría. Best-effort: nunca rompe la UI.
    Crea logs/ si no existe. 100% local, $0."""
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(registro, ensure_ascii=False) + "\n")
    except Exception:
        pass  # el logging jamás debe tumbar una consulta buena


# --------------------------------------------------------------------------
# Llamadas que GASTAN (siempre detrás de un clic explícito)
# --------------------------------------------------------------------------
def resumir_publicacion_haiku(pub: dict, api_key: str):
    """
    Genera un resumen en bullets de una publicación del DOF con Haiku.
    GASTA. Solo se llama desde un botón. Devuelve (bullets:list[str], error:str|None).
    """
    if not api_key:
        return [], "Falta ANTHROPIC_API_KEY (ponla en la barra lateral o en .env)."
    try:
        import anthropic
    except ImportError:
        return [], "La librería anthropic no está instalada en este entorno."

    cuerpo = pub.get("cuerpo", "")
    if not cuerpo:
        return [], "Esta publicación no tiene texto extraído (corre E3 del pipeline DOF)."

    # Recorte defensivo: el cuerpo puede ser enorme (>280k chars). Mandamos el inicio
    # (resultandos/considerandos) + el cierre (puntos resolutivos), que es donde vive
    # lo accionable. Barato y suficiente para un resumen ejecutivo.
    ini = cuerpo[:14000]
    fin = cuerpo[-6000:] if len(cuerpo) > 20000 else ""
    material = ini + ("\n\n[...]\n\n" + fin if fin else "")

    system = (
        "Eres un abogado experto en comercio exterior y derecho administrativo mexicano. "
        "Resumes publicaciones del Diario Oficial de la Federación (DOF) para otros abogados. "
        "Devuelves SOLO un objeto JSON válido, sin texto adicional, con la clave "
        '"bullets": una lista de 4 a 7 cadenas. Cada bullet es conciso, en español, y captura '
        "lo accionable: qué resolvió la autoridad, a quién obliga, mercancía/fracción afectada, "
        "cuotas o plazos, y vigencia o entrada en vigor si aparece. No inventes datos: si algo "
        "no está en el texto, no lo incluyas."
    )
    user = (
        f"Título: {pub.get('titulo','')}\n"
        f"Dependencia: {pub.get('dependencia','')}\n"
        f"Fecha de publicación: {pub.get('fecha','')}\n\n"
        f"TEXTO DE LA PUBLICACIÓN (puede venir recortado):\n{material}\n\n"
        "Devuelve solo el JSON con los bullets."
    )
    try:
        client = anthropic.Anthropic(api_key=api_key)
        msg = client.messages.create(
            model=MODELO_HAIKU, max_tokens=700, temperature=0,
            system=system, messages=[{"role": "user", "content": user}],
        )
        raw = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()
        if raw.startswith("```"):
            raw = raw.strip("`")
            if raw.lower().startswith("json"):
                raw = raw[4:]
        i, j = raw.find("{"), raw.rfind("}")
        obj = json.loads(raw[i:j + 1])
        bullets = [str(b).strip() for b in obj.get("bullets", []) if str(b).strip()]
        return bullets, None
    except Exception as e:
        return [], f"{type(e).__name__}: {e}"


def consultar_rag(query: str, rama: str, api_key: str):
    """
    Ejecuta el pipeline RAG completo (agéntico) para una rama legal y genera la
    respuesta grounded con Sonnet. GASTA. Solo se llama desde un botón.
    Devuelve (respuesta:str, chunks:list, meta:dict, error:str|None).
    """
    if not api_key:
        return "", [], {}, "Falta ANTHROPIC_API_KEY (ponla en la barra lateral o en .env)."
    try:
        import search as search_mod
    except Exception as e:
        return "", [], {}, f"No pude importar search.py: {e}"

    try:
        # Mismo patrón que app.py: recuperar (agéntico) y luego generar (grounded).
        # Instrumentado: medimos latencia de recuperación y de generación por separado,
        # capturamos el uso (tokens/costo) y persistimos todo al log de auditoría.
        _t0 = time.perf_counter()
        chunks, meta = search_mod.buscar_con_evaluacion(
            query=query, top_k=12, filtro_ciudad=rama, verbose=False, api_key=api_key,
        )
        _t_recup = time.perf_counter() - _t0

        if meta.get("respuesta_directa"):
            respuesta = meta["respuesta_directa"]
            uso = {}
            _t_gen = 0.0
        else:
            _t1 = time.perf_counter()
            respuesta, uso = search_mod.generar_respuesta(
                query=query, chunks=chunks, api_key=api_key,
                modelo_llm=MODELO_SONNET, meta_loop=meta,
            )
            _t_gen = time.perf_counter() - _t1

        _t_total = time.perf_counter() - _t0

        # --- Log de auditoría (best-effort, $0; nunca rompe la consulta) ---
        _articulos, _chunks_ids, _docs = _shape_chunks(chunks)
        registrar_consulta({
            "id":                   uuid.uuid4().hex[:12],
            "ts":                   datetime.datetime.utcnow().isoformat() + "Z",
            "rama":                 rama,
            "reglamento":           rama,
            "via":                  "texto",
            "query":                query,
            "respuesta":            respuesta,
            "fuentes_citadas":      _extraer_fuentes_citadas(respuesta),
            "articulos_recuperados": _articulos,
            "chunks_ids":           _chunks_ids,
            "documentos":           _docs,
            "cache_hit":            bool(meta.get("cache_hit", False)),
            "bloqueado":            bool(meta.get("bloqueado", False)),
            "suficiente":           bool(meta.get("suficiente", True)),
            "iteraciones":          meta.get("iteraciones", meta.get("intento")),
            "categoria":            meta.get("categoria"),
            "costo_usd":            round(float(uso.get("costo_usd", 0.0) or 0.0), 6),
            "input_tokens":         uso.get("input_tokens", 0),
            "output_tokens":        uso.get("output_tokens", 0),
            "latencia_seg":         round(_t_total, 2),
            "latencia_recuperacion": round(_t_recup, 2),
            "latencia_generacion":  round(_t_gen, 2),
            "modelo":               MODELO_SONNET,
            "veredicto":            None,      # lo llena el revisor al auditar el log
            "veredicto_nota":       None,
            "verificado_ts":        None,
        })

        return respuesta, chunks, meta, None
    except Exception as e:
        return "", [], {}, f"{type(e).__name__}: {e}"


# ==========================================================================
# UI
# ==========================================================================
st.set_page_config(page_title="Paso Cero — Plataforma Jurídica", page_icon="⚖️", layout="wide")

# --- Estado ---
if "api_key" not in st.session_state:
    st.session_state.api_key = load_env_key()
if "rag_historial" not in st.session_state:
    st.session_state.rag_historial = []          # lista de dicts {rama, q, respuesta, chunks}
if "dof_resumenes" not in st.session_state:
    st.session_state.dof_resumenes = {}          # codigo -> [bullets]

# --- Sidebar ---
with st.sidebar:
    st.title("⚖️ Paso Cero")
    st.caption("Plataforma jurídica · MVP (cascarón Nivel 1)")
    modulo = st.radio(
        "Módulo",
        ["🔎 Consultar la ley (RAG)", "📊 Dashboard de integraciones"],
        index=0,
    )
    st.divider()
    with st.expander("🔑 API / configuración", expanded=not st.session_state.api_key):
        _key_in = st.text_input(
            "ANTHROPIC_API_KEY",
            value="",
            type="password",
            placeholder=("Detectada en .env ✓" if st.session_state.api_key else "pega tu key aquí"),
            help="Se usa solo para consultas que gastan. Si está en .env se toma sola.",
        )
        if _key_in.strip():
            st.session_state.api_key = _key_in.strip()
        st.write("Estado key:", "✅ cargada" if st.session_state.api_key else "❌ falta")
    st.divider()
    st.caption(
        "💸 Navegar es gratis. Las consultas fundamentadas y los resúmenes "
        "se generan con tu clic."
    )


# --------------------------------------------------------------------------
# MÓDULO A — CEREBRO LEGAL RAG
# --------------------------------------------------------------------------
if modulo.startswith("🔎"):
    st.header("🔎 Cerebro legal — Consulta fundamentada")
    st.caption("Respuesta apoyada SOLO en el corpus indexado. Herramienta de escritorio: "
               "tolera 30–40 s por consulta (calidad sobre velocidad).")

    col_izq, col_der = st.columns([1, 3])
    with col_izq:
        rama_label = st.radio("Rama legal", list(RAMAS_RAG.keys()), index=0)
        rama = RAMAS_RAG[rama_label]
        st.info(f"Corpus activo: **{rama}**")

    with col_der:
        query = st.text_area("Tu consulta", height=120,
                             placeholder="Ej.: ¿Qué obligaciones de padrón aplican para importar acero?")
        disparar = st.button("🔎 Consultar", type="primary", disabled=not query.strip())

    if disparar and query.strip():
        with st.spinner(f"Analizando la ley ({rama})… (~30–40 s)"):
            respuesta, chunks, meta, err = consultar_rag(query.strip(), rama, st.session_state.api_key)
        if err:
            st.error(f"No se pudo completar la consulta: {err}")
        else:
            st.session_state.rag_historial.insert(0, {
                "rama": rama, "q": query.strip(), "respuesta": respuesta, "chunks": chunks,
            })

    # Historial de la sesión (más reciente arriba)
    for i, item in enumerate(st.session_state.rag_historial):
        with st.container(border=True):
            st.markdown(f"**[{item['rama']}] {item['q']}**")
            st.markdown(item["respuesta"] or "_(sin respuesta)_")
            chunks = item.get("chunks", [])
            if chunks:
                with st.expander(f"▸ Fuentes citadas ({len(chunks)})"):
                    filas = []
                    for c in chunks:
                        reg = c.get("chunk", {}) if isinstance(c, dict) else {}
                        rr = c.get("rerank_score", "") if isinstance(c, dict) else ""
                        filas.append({
                            "documento": reg.get("documento", ""),
                            "artículo": reg.get("articulo", "?"),
                            "fracción": reg.get("fraccion", "-"),
                            "relevancia": (f"{rr:.1f}/10" if isinstance(rr, (int, float)) else ""),
                        })
                    st.dataframe(filas, use_container_width=True, hide_index=True)
    st.caption("ℹ️ Respuesta fundamentada solo en el corpus cargado; verifique la vigencia en el DOF.")


# --------------------------------------------------------------------------
# MÓDULO B — DASHBOARD DE INTEGRACIONES
# --------------------------------------------------------------------------
else:
    st.header("📊 Dashboard de integraciones")
    tab_dof, tab_juris = st.tabs(["📰 DOF diario", "⚖️ Buscador de jurisprudencias"])

    # ---------------- DOF diario ----------------
    with tab_dof:
        st.subheader("Diario Oficial de la Federación — publicaciones competentes")
        st.caption("El pipeline DOF scrapea el índice del día, clasifica por materia y extrae "
                   "el texto NATIVO de cada nota. Aquí ves lo que se publicó, letra por letra, "
                   "más un resumen en bullets bajo demanda.")

        pubs = cargar_publicaciones_dof()

        if not pubs:
            st.warning(
                "Aún no hay publicaciones extraídas en "
                f"`{DOF_DIR}`.\n\n"
                "Corre el pipeline (E1→E2→E2b→E3) para una fecha con notas de Economía "
                "y vuelve a abrir esta pestaña."
            )
        else:
            fechas = sorted({p["fecha"] for p in pubs}, reverse=True)
            c1, c2, c3 = st.columns(3)
            c1.metric("Publicaciones", len(pubs))
            c2.metric("Fechas cubiertas", len(fechas))
            c3.metric("Con texto íntegro", sum(1 for p in pubs if p["tiene_texto"]))

            fecha_sel = st.selectbox("Filtrar por fecha de publicación", ["Todas"] + fechas)
            visibles = pubs if fecha_sel == "Todas" else [p for p in pubs if p["fecha"] == fecha_sel]

            for pub in visibles:
                with st.container(border=True):
                    top = st.columns([5, 1])
                    with top[0]:
                        st.markdown(f"**{pub['titulo']}**")
                        meta_line = f"📅 {pub['fecha']}  ·  🏛️ {pub['dependencia']}"
                        if pub.get("materias"):
                            meta_line += "  ·  🏷️ " + ", ".join(pub["materias"])
                        st.caption(meta_line)
                        if pub.get("url"):
                            st.caption(f"[Ver en DOF]({pub['url']})  ·  código {pub['codigo']}")
                    with top[1]:
                        if pub["tiene_texto"]:
                            st.caption(f"{pub['caracteres']:,} car.")

                    # --- Resumen en bullets (bajo demanda, GASTA Haiku) ---
                    bullets = st.session_state.dof_resumenes.get(pub["codigo"])
                    if bullets:
                        st.markdown("**Resumen:**")
                        for b in bullets:
                            st.markdown(f"- {b}")
                    else:
                        btn_key = f"resumir_{pub['codigo']}"
                        if st.button("Click para ver resumen", key=btn_key,
                                     disabled=not pub["tiene_texto"]):
                            with st.spinner("Generando resumen…"):
                                bl, err = resumir_publicacion_haiku(pub, st.session_state.api_key)
                            if err:
                                st.error(err)
                            else:
                                st.session_state.dof_resumenes[pub["codigo"]] = bl
                                st.rerun()

                    # --- Descargar texto íntegro (lo publicado, letra por letra) ---
                    if pub["tiene_texto"]:
                        st.download_button(
                            "⬇️ Descargar texto íntegro (.txt)",
                            data=_limpiar_titulo_duplicado(pub["cuerpo"], pub["titulo"]),
                            file_name=f"DOF_{pub['fecha']}_{pub['codigo']}.txt",
                            mime="text/plain",
                            key=f"dl_{pub['codigo']}",
                        )
                        with st.expander("▸ Ver texto íntegro"):
                            st.text(pub["cuerpo"][:20000] +
                                    ("\n\n[... texto recortado en la vista; usa el botón de descarga para el completo]"
                                     if len(pub["cuerpo"]) > 20000 else ""))
                    else:
                        st.caption("_Sin texto extraído aún (falta E3 del pipeline para esta nota)._")

    # ---------------- Buscador de jurisprudencias ----------------
    with tab_juris:
        st.subheader("⚖️ Buscador de tesis y jurisprudencias")
        st.caption(
            "Corpus judicial indexado (SCJN / TFJA). Busqueda local $0 sobre "
            + str(sum(len(cargar_tesis_juris(v)) for v in RAMAS_JURIS_FAISS.values()))
            + " criterios. Las tesis estan integradas al mismo FAISS que usa el Cerebro Legal."
        )

        # --- Selector de rama + contadores ---
        col_rama, col_rango, col_q = st.columns([2, 2, 4])
        with col_rama:
            rama_juris_label = st.radio(
                "Rama", list(RAMAS_JURIS_FAISS.keys()), horizontal=True, key="jur_rama"
            )
        rama_juris = RAMAS_JURIS_FAISS[rama_juris_label]

        todas_tesis = cargar_tesis_juris(rama_juris)

        with col_rango:
            rango_sel = st.selectbox(
                "Periodo",
                ["Todo", "Ultimo año", "Ultimos 3 meses", "Este mes"],
                key="jur_rango",
            )
        with col_q:
            query_juris = st.text_input(
                "Buscar en clave, rubro y texto",
                placeholder="Ej.: impuesto al valor agregado enajenacion, o fraccion arancelaria",
                key="jur_query",
            )

        # Filtros: rango de fecha + busqueda textual
        tesis_filtradas = [t for t in todas_tesis if _rango_fecha(t["fechaPublicacion"], rango_sel)]
        tesis_filtradas = _buscar_tesis_texto(tesis_filtradas, query_juris)

        # Ordenar por fecha descendente (mas reciente arriba)
        try:
            tesis_filtradas = sorted(
                tesis_filtradas,
                key=lambda t: t["fechaPublicacion"] or "0",
                reverse=True,
            )
        except Exception:
            pass

        # --- Metricas ---
        m1, m2, m3 = st.columns(3)
        m1.metric("Total en corpus", len(todas_tesis))
        m2.metric("Filtradas", len(tesis_filtradas))
        m3.metric(
            "Tipo predominante",
            "Jurisprudencia" if sum(1 for t in tesis_filtradas if t["tipo_documento"] == "jurisprudencia") > len(tesis_filtradas) / 2
            else "Tesis aislada / mix",
        )

        if not todas_tesis:
            st.warning(
                f"No se encontro el indice FAISS para {rama_juris}-JURISPRUDENCIA. "
                "Verifica que exista 07-index/{rama}-JURISPRUDENCIA/metadata.json."
            )
        elif not tesis_filtradas:
            st.info("Ningun criterio coincide con tu busqueda. Intenta con otros terminos o amplia el periodo.")
        else:
            PAGE_SIZE = 15
            total_pages = max(1, (len(tesis_filtradas) + PAGE_SIZE - 1) // PAGE_SIZE)
            if f"jur_page_{rama_juris}" not in st.session_state:
                st.session_state[f"jur_page_{rama_juris}"] = 1
            # Reset de pagina al cambiar busqueda o rama
            pagina_actual = st.session_state[f"jur_page_{rama_juris}"]
            pagina_actual = max(1, min(pagina_actual, total_pages))
            st.session_state[f"jur_page_{rama_juris}"] = pagina_actual

            inicio = (pagina_actual - 1) * PAGE_SIZE
            pagina_tesis = tesis_filtradas[inicio: inicio + PAGE_SIZE]

            # Paginacion (arriba)
            if total_pages > 1:
                nav_cols = st.columns([1, 3, 1])
                with nav_cols[0]:
                    if st.button("← Anterior", disabled=(pagina_actual == 1), key="jur_prev"):
                        st.session_state[f"jur_page_{rama_juris}"] -= 1
                        st.rerun()
                with nav_cols[1]:
                    st.caption(f"Pagina {pagina_actual} de {total_pages}  ·  {len(tesis_filtradas)} resultados")
                with nav_cols[2]:
                    if st.button("Siguiente →", disabled=(pagina_actual == total_pages), key="jur_next"):
                        st.session_state[f"jur_page_{rama_juris}"] += 1
                        st.rerun()

            # --- Cards de resultados ---
            for tesis in pagina_tesis:
                with st.container(border=True):
                    # Cabecera: clave + badge tipo
                    head_cols = st.columns([5, 1])
                    with head_cols[0]:
                        tipo_badge = "🟦 Jurisprudencia" if tesis["tipo_documento"] == "jurisprudencia" else "🟨 Tesis aislada"
                        st.markdown(f"**{tesis['clave']}**  &nbsp; {tipo_badge}")
                    with head_cols[1]:
                        fecha_disp = _fecha_iso_a_display(tesis["fechaPublicacion"])
                        st.caption(fecha_disp)

                    # Rubro (primeros 300 chars del texto, es el titulo oficial)
                    rubro = tesis["texto"][:300].strip()
                    if len(tesis["texto"]) > 300:
                        rubro += "…"
                    st.markdown(rubro)

                    # Metadatos secundarios
                    meta_parts = []
                    if tesis["organo"]:
                        meta_parts.append(f"🏛️ {tesis['organo']}")
                    if tesis["sala"]:
                        sala_corta = tesis["sala"][:60] + ("…" if len(tesis["sala"]) > 60 else "")
                        meta_parts.append(f"🪑 {sala_corta}")
                    if tesis["epoca"]:
                        meta_parts.append(f"📅 {tesis['epoca']}")
                    if tesis["materia"]:
                        meta_parts.append(f"🏷️ {tesis['materia']}")
                    if meta_parts:
                        st.caption("  ·  ".join(meta_parts))

                    # Acciones: SJF link + expander texto completo
                    act_cols = st.columns([2, 4])
                    with act_cols[0]:
                        sjf_link = _sjf_url(tesis["registro"])
                        if sjf_link:
                            st.markdown(
                                f'<a href="{sjf_link}" target="_blank" style="font-size:0.85em;">'
                                "Ver en Semanario Judicial ↗</a>",
                                unsafe_allow_html=True,
                            )
                    with act_cols[1]:
                        st.caption("✅ Indexada en corpus RAG — citada por el Cerebro Legal")

                    with st.expander("▸ Ver texto completo"):
                        st.text(tesis["texto"])

            # Paginacion (abajo)
            if total_pages > 1:
                nav_cols2 = st.columns([1, 3, 1])
                with nav_cols2[0]:
                    if st.button("← Anterior", disabled=(pagina_actual == 1), key="jur_prev2"):
                        st.session_state[f"jur_page_{rama_juris}"] -= 1
                        st.rerun()
                with nav_cols2[1]:
                    st.caption(f"Pagina {pagina_actual} de {total_pages}")
                with nav_cols2[2]:
                    if st.button("Siguiente →", disabled=(pagina_actual == total_pages), key="jur_next2"):
                        st.session_state[f"jur_page_{rama_juris}"] += 1
                        st.rerun()

