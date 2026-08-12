"""
app.py - MVP Visual Paso Cero (Fase 9)
=======================================
Interfaz Streamlit multi-documento para el sistema RAG de reglamentos de transito.

Levanta con:
  source venv/bin/activate
  streamlit run app.py
"""

import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Deshabilitar barras de progreso de tqdm globalmente.
# Evita BrokenPipeError cuando Streamlit hace hot-reload mientras
# SentenceTransformer esta cargando un modelo con tqdm activo.
os.environ['TQDM_DISABLE'] = '1'
os.environ['HF_HUB_DISABLE_PROGRESS_BARS'] = '1'

# Cargar .env ANTES de importar streamlit o cualquier modulo que necesite API keys.
# En Streamlit el entorno no hereda el .env del shell, por lo que
# ANTHROPIC_API_KEY llegaria vacia sin esta carga explicita.
try:
    from dotenv import load_dotenv
    _env_path = Path(__file__).parent / ".env"
    if _env_path.exists():
        load_dotenv(dotenv_path=_env_path, override=True)
except ImportError:
    pass  # python-dotenv no instalado; confiar en variables de entorno del sistema

import streamlit as st
from componentes_ui import disclaimer_legal
from observabilidad import registrar_query
import logger_consultas

# ---------------------------------------------------------------------------
# Configuracion de pagina
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Paso Cero - Asistente Vial",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).parent
PYTHON   = str(BASE_DIR / "venv" / "bin" / "python")


# ---------------------------------------------------------------------------
# DESPACHADOR DE ESTRATEGIA DE RECUPERACION
# ---------------------------------------------------------------------------
# El abogado vial usa la estrategia "router" (Enrutador de Articulos, Opcion A):
# corpus legal pequeno -> Haiku elige articulos -> fetch deterministico del
# chunkeo limpio (structure_aware). Resuelve la alucinacion de multa por
# doble-chunkeo que sufria el pipeline parchado.
#
# La estrategia "hibrido" usa search.buscar_con_evaluacion() (el RAG enterprise
# de 7 capas: Step-Back+HyDE+FAISS+BM25+RRF+Reranker+Loop). Se conserva intacto
# para los verticales futuros (gobierno, despachos, manufactura).
#
# Se elige por variable de entorno ESTRATEGIA_RAG (router|hibrido). Default:
# router. Ambas estrategias exponen la MISMA firma y devuelven (chunks, meta),
# por lo que generar_respuesta/guardrail/cache de search.py se reusan sin tocar.
# Si el router falla por cualquier causa, hay FALLBACK automatico a hibrido.
# ---------------------------------------------------------------------------
ESTRATEGIA_RAG = os.environ.get("ESTRATEGIA_RAG", "router").strip().lower()


def _recuperar(search_mod, query, top_k, ciudad, api_key, es_b2b=False):
    """Recuperacion base + respaldo constitucional (derechos_ciudadanos) gateado.
    El respaldo aplica a TODOS los reglamentos menos la Constitucion y las
    colecciones internas. NO se aplica si ya disparo aeropuerto/servicios (flujos
    Uber/corralon ya afinados) para no perturbarlos."""
    chunks, meta = _recuperar_base(search_mod, query, top_k, ciudad, api_key, es_b2b=es_b2b)
    try:
        if str(BASE_DIR) not in sys.path:
            sys.path.insert(0, str(BASE_DIR))
        from router import derechos as _der
        ya_aumentado = bool(meta.get("aeropuerto_gate")) or \
                       ("servicios" in str(meta.get("estrategia", "")))
        if (not ya_aumentado and _der.aplica(ciudad) and _der.existe()
                and _der.gate(query)):
            chunks, meta = _der.aumentar(query, chunks, meta,
                                         api_key=api_key, ciudad=ciudad)
    except Exception as e:
        print(f"[despachador] derechos fallo ({type(e).__name__}: {e}); sigo sin aumentar")
    return chunks, meta


def _recuperar_base(search_mod, query, top_k, ciudad, api_key, es_b2b=False):
    """Despacha la recuperacion segun ESTRATEGIA_RAG. Retorna (chunks, meta).

    Firma y forma de retorno identicas a search.buscar_con_evaluacion(), de modo
    que los call sites no necesitan saber que estrategia corrio.
    """
    # --- Gate federal B2B (NOMs + SICT): DOBLE CANDADO ciudad federal AND es_b2b ---
    # A diferencia de aeropuerto, el gate NO evalua vocabulario (federal_b2b.gate() es
    # SIEMPRE True): si el cliente B2B tiene CARRETERAS-FEDERAL seleccionado, las
    # NOMs+SICT van IMPLICITAS. El UNICO candado es el entitlement es_b2b. Va ANTES de
    # aeropuerto por ser el producto premium. Aislado: no-op si modulo/coleccion no existen.
    try:
        from router import federal_b2b as _b2b
        if es_b2b and ciudad and ciudad.strip().upper().startswith("CARRETERAS-FEDERAL") \
           and _b2b.gate(query) and _b2b.existe():
            return _b2b.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=top_k)
    except Exception as e:
        print(f"[despachador] federal_b2b fallo ({type(e).__name__}: {e}); sigo flujo normal")
    # --- fin gate federal B2B ---

    # --- Gate aeropuerto (Uber): aumenta con escudo legal + tabulador SOLO si dispara ---
    # Aislado: si el modulo o la coleccion no existen, cae al flujo normal sin tocar nada.
    try:
        from router import aeropuerto as _aero
        if ciudad and ciudad.strip().upper().startswith("CARRETERAS-FEDERAL") \
           and _aero.gate(query) and _aero.existe():
            return _aero.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=top_k)
    except Exception as e:
        print(f"[despachador] aeropuerto fallo ({type(e).__name__}: {e}); sigo flujo normal")
    # --- fin gate aeropuerto ---

    # --- Gate Guadalajara municipal (overlay nicho: parquimetro/valet/araña/etc.) ---
    # La ciudad GUADALAJARA cae por defecto en la Ley de Jalisco (base grounded); el
    # overlay municipal SOLO se activa cuando el gate de vocabulario dispara. Aislado:
    # no-op si el modulo o la coleccion no existen.
    try:
        from router import guadalajara as _gdl
        if ciudad and ciudad.strip().upper().startswith("GUADALAJARA") \
           and _gdl.gate(query) and _gdl.existe():
            return _gdl.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=top_k)
    except Exception as e:
        print(f"[despachador] guadalajara fallo ({type(e).__name__}: {e}); sigo flujo normal")
    # --- fin gate Guadalajara municipal ---

    # --- Gate Zapopan municipal (overlay nicho: guardianes viales/inmovilizador/etc.) ---
    # La ciudad ZAPOPAN cae por defecto en la Ley de Jalisco (base grounded); el
    # overlay municipal SOLO se activa cuando el gate de vocabulario dispara. Aislado:
    # no-op si el modulo o la coleccion no existen.
    try:
        from router import zapopan as _zap
        if ciudad and ciudad.strip().upper().startswith("ZAPOPAN") \
           and _zap.gate(query) and _zap.existe():
            return _zap.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=top_k)
    except Exception as e:
        print(f"[despachador] zapopan fallo ({type(e).__name__}: {e}); sigo flujo normal")
    # --- fin gate Zapopan municipal ---

    # --- Gate servicios auxiliares (costos de corralon/grua/deposito) ---
    # Decision de negocio (Q7): el tabulador de costos + improcedencia de cobro del
    # reglamento NUEVO (2023) debe ser consultable en CUALQUIER consulta federal de
    # corralon, no solo bajo 'aeropuerto'. Excluye el escudo amparo Uber (ese sigue
    # gateado por 'aeropuerto', evaluado ARRIBA con prioridad). Aislado: no-op si la
    # coleccion no existe.
    try:
        from router import servicios_auxiliares as _sa
        if ciudad and ciudad.strip().upper().startswith("CARRETERAS-FEDERAL") \
           and _sa.gate(query) and _sa.existe():
            return _sa.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=top_k)
    except Exception as e:
        print(f"[despachador] servicios_auxiliares fallo ({type(e).__name__}: {e}); sigo flujo normal")
    # --- fin gate servicios auxiliares ---

    # --- Gate autoridad_multa (Acuerdo 30/2026 SSC CDMX): lookup determinista $0 ---
    # SOLO CDMX. Verifica si un oficial (por nombre o placa) esta autorizado a multar,
    # contra data/acuerdo_30_2026.json (717+570 registros estructurados -> NO FAISS).
    # recuperar_directo() devuelve (chunks, meta) con meta["respuesta_directa"] ya
    # redactada ($0): el call site la entrega SIN llamar a Sonnet. Va ANTES del bloque
    # router/hibrido. Aislado: no-op si modulo/JSON no existen o el gate no dispara.
    try:
        from router import autoridad_multa as _am
        if _am.aplica(ciudad) and _am.existe() and _am.es_query_autoridad(query):
            return _am.recuperar_directo(query, api_key=api_key, ciudad=ciudad, top_k=top_k)
    except Exception as e:
        print(f"[despachador] autoridad_multa fallo ({type(e).__name__}: {e}); sigo flujo normal")
    # --- fin gate autoridad_multa ---

    # --- Corpus beta Escudo Legal (CONSUMIDOR, LABORAL, FISCAL-SAT) ---
    # Sin router especializado: van directo al retriever hibrido generico.
    # El prompt de generacion ya es lo suficientemente grounded para responder bien.
    _CORPUS_ESCUDO_LEGAL = {"CONSUMIDOR", "LABORAL", "FISCAL-SAT"}
    if ciudad and ciudad.strip().upper() in _CORPUS_ESCUDO_LEGAL:
        return search_mod.buscar_con_evaluacion(
            query=query, top_k=top_k, filtro_ciudad=ciudad,
            verbose=False, api_key=api_key,
        )
    # --- fin gate Escudo Legal ---

    if ESTRATEGIA_RAG == "router":
        try:
            if str(BASE_DIR) not in sys.path:
                sys.path.insert(0, str(BASE_DIR))
            from router import retriever_router
            chunks, meta = retriever_router.buscar_con_router(
                query, api_key=api_key, ciudad=ciudad)
            if chunks:
                return chunks, meta
            # router sin resultados -> caer a hibrido como red de seguridad
        except Exception as e:
            print(f"[despachador] router fallo ({type(e).__name__}: {e}); "
                  f"fallback a hibrido")
    # estrategia hibrido (enterprise) o fallback
    return search_mod.buscar_con_evaluacion(
        query=query,
        top_k=top_k,
        filtro_ciudad=ciudad,
        verbose=False,
        api_key=api_key,
    )


# ---------------------------------------------------------------------------
# CSS - chat bubbles + badges de confianza + loop steps
# ---------------------------------------------------------------------------
st.markdown("""
<style>
.chat-bubble-user {
    background-color: #1a1a2e;
    border-left: 4px solid #e94560;
    padding: 10px 14px;
    border-radius: 8px;
    margin: 6px 0;
    font-size: 0.95rem;
}
.chat-bubble-bot {
    background-color: #16213e;
    border-left: 4px solid #0f3460;
    padding: 10px 14px;
    border-radius: 8px;
    margin: 6px 0;
    font-size: 0.95rem;
}
.chunk-card {
    background-color: #0f3460;
    border: 1px solid #e94560;
    border-radius: 6px;
    padding: 8px 12px;
    margin: 4px 0;
    font-size: 0.82rem;
    font-family: monospace;
}

/* ---- Badges de confianza ---- */
.badge-wrap { margin: 6px 0 10px 0; }
.badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 5px 14px;
    border-radius: 20px;
    font-size: 0.8rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
}
.badge-alta {
    background: linear-gradient(135deg, #12352a 0%, #1b5e40 100%);
    border: 1px solid #43a57a;
    color: #a8f0c8;
}
.badge-media {
    background: linear-gradient(135deg, #3a2800 0%, #6b4c00 100%);
    border: 1px solid #f0a500;
    color: #ffd580;
}
.badge-baja {
    background: linear-gradient(135deg, #3a0000 0%, #6b0000 100%);
    border: 1px solid #e63946;
    color: #ffb3b3;
}

/* ---- Loop agéntico steps ---- */
.loop-steps { margin: 8px 0; }
.loop-step {
    background: #080f1e;
    border-left: 3px solid #4361ee;
    padding: 5px 10px;
    margin: 3px 0;
    border-radius: 0 5px 5px 0;
    font-size: 0.78rem;
    font-family: monospace;
    color: #8ab4f8;
}
.loop-step-retry {
    border-left-color: #f77f00;
    color: #ffd580;
}
.loop-step-blocked {
    border-left-color: #e63946;
    color: #ffb3b3;
}
.loop-step-ok {
    border-left-color: #43a57a;
    color: #a8f0c8;
}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def run_pipeline(pdf_bytes: bytes, nombre_pdf: str, ciudad: str,
                 progress_placeholder) -> bool:
    """
    Guarda el PDF en 01-ocr/input/, ejecuta pipeline.py completo
    (fases 1-4 + 7) con la ciudad indicada y limpia input/ al terminar.
    Muestra el log en tiempo real via st.status. Retorna True si tuvo exito.
    """
    input_dir = BASE_DIR / "01-ocr" / "input"
    input_dir.mkdir(parents=True, exist_ok=True)

    pdf_path = input_dir / nombre_pdf
    with open(pdf_path, "wb") as f:
        f.write(pdf_bytes)

    try:
        cmd = [PYTHON, str(BASE_DIR / "pipeline.py"), "--ciudad", ciudad]

        with progress_placeholder.status(
            f"Procesando reglamento de {ciudad}...", expanded=True
        ) as status:
            status.write("Iniciando pipeline (OCR -> chunks -> embeddings)...")

            proc = subprocess.Popen(
                cmd,
                cwd=str(BASE_DIR),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )

            lineas_log = []
            log_area = status.empty()

            for linea in proc.stdout:
                linea = linea.rstrip()
                if not linea:
                    continue
                lineas_log.append(linea)
                # Mostrar las ultimas 12 lineas para no saturar la UI
                log_area.code("\n".join(lineas_log[-12:]), language="")

            proc.wait()

            if proc.returncode != 0:
                status.update(label="Error en el pipeline", state="error")
                return False

            status.update(
                label=f"Reglamento de {ciudad} vectorizado exitosamente",
                state="complete",
                expanded=False,
            )
            return True

    except Exception as e:
        progress_placeholder.error(f"Error inesperado: {e}")
        return False
    finally:
        if pdf_path.exists():
            pdf_path.unlink()
        _limpiar_intermedios()


def _limpiar_intermedios():
    """Limpia outputs de fases 1-3 (OCR, consolidate, normalize) para dejar
    el pipeline listo para el siguiente documento sin residuos."""
    import glob
    dirs_limpiar = [
        BASE_DIR / "01-ocr" / "output" / "extracted",
        BASE_DIR / "02-consolidate" / "output" / "clean" / "txt",
        BASE_DIR / "02-consolidate" / "output" / "clean" / "md",
        BASE_DIR / "02-consolidate" / "output" / "clean" / "json",
        BASE_DIR / "03-clean-normalize" / "output" / "normalized" / "txt",
        BASE_DIR / "03-clean-normalize" / "output" / "normalized" / "json",
        BASE_DIR / "04-chunk-enrich" / "output" / "chunks",
    ]
    for d in dirs_limpiar:
        if d.exists():
            for f in d.iterdir():
                if f.is_file():
                    f.unlink()


def listar_ciudades(es_b2b: bool = False, es_admin: bool = False) -> list:
    """Lista las ciudades con corpus en disco (Modelo B: carpeta dedicada por
    ciudad + CDMX en layout legacy).

    Delega en la MISMA fuente de verdad que LEE el router/search
    (router.ciudades.ciudades_disponibles), que escanea 07-index/<CIUDAD>/metadata.json
    y agrega CDMX (07-index/embeddings/) si su corpus existe. Asi el selector de la UI
    refleja exactamente lo que el cerebro puede consultar. Fallback defensivo al
    escaneo legacy de embeddings/ si el modulo no estuviera disponible.
    """
    try:
        if str(BASE_DIR) not in sys.path:
            sys.path.insert(0, str(BASE_DIR))
        from router import ciudades as _ciudades
        return _ciudades.ciudades_disponibles(es_b2b=es_b2b, es_admin=es_admin)
    except Exception:
        # Fallback legacy: leer ciudades del campo 'ciudad' en embeddings/metadata.json
        for ruta_candidata in [
            BASE_DIR / "07-index" / "faiss_v3" / "metadata.json",
            BASE_DIR / "07-index" / "faiss_v2" / "metadata.json",
            BASE_DIR / "07-index" / "embeddings" / "metadata.json",
        ]:
            if not ruta_candidata.exists():
                continue
            try:
                with open(ruta_candidata, "r", encoding="utf-8") as f:
                    registros = json.load(f)
                ciudades = sorted(set(
                    r.get("ciudad", "").strip().upper()
                    for r in registros
                    if r.get("ciudad", "").strip()
                ))
                if ciudades:
                    return ciudades
            except Exception:
                continue
        return []


# ---------------------------------------------------------------------------
# Helpers visuales: badge de confianza + historial del loop agéntico
# ---------------------------------------------------------------------------

def _badge_html(meta: dict) -> str:
    """
    Devuelve HTML del badge de confianza segun el resultado del loop agéntico.

    Clases:
      badge-alta  -> suficiente=True, iteraciones=1
      badge-media -> suficiente=True, iteraciones>1  (requirio retry)
      badge-baja  -> bloqueado=True  (contexto insuficiente tras todos los intentos)
      badge-baja  -> degradacion.critico=True (API falló en componentes críticos)
    """
    bloqueado   = meta.get("bloqueado", False)
    suficiente  = meta.get("suficiente", True)
    iteraciones = meta.get("iteraciones", meta.get("intento", 1))
    metodo      = meta.get("metodo_eval", "")
    sin_api     = metodo in ("fallback_estatico", "asumido_suficiente")
    degradacion = meta.get("degradacion", {})
    api_critica = degradacion.get("critico", False)
    api_degradada = degradacion.get("degradado", False)

    if bloqueado or not suficiente:
        cls   = "badge-baja"
        icono = "🔴"
        label = "Sin evidencia suficiente"
    elif api_critica:
        cls   = "badge-baja"
        icono = "⚠️"
        componentes = ", ".join(degradacion.get("componentes", []))
        label = f"API degradada · {componentes} fallaron"
    elif iteraciones > 1:
        cls   = "badge-media"
        icono = "🟡"
        label = f"Confianza media · {iteraciones} intentos"
    else:
        cls   = "badge-alta"
        icono = "🟢"
        label = "Alta confianza"

    nota_api = " · sin API (fallback)" if sin_api and not api_critica else ""
    nota_degradada = " · componentes degradados" if api_degradada and not api_critica else ""
    return (
        f'<div class="badge-wrap">'
        f'<span class="badge {cls}">{icono} {label}{nota_api}{nota_degradada}</span>'
        f'</div>'
    )


def _render_loop_steps(meta: dict) -> str:
    """
    Genera HTML de las tarjetas de steps del bucle agéntico
    para mostrar dentro de un expander de historial.
    """
    historial = meta.get("historial", [])
    bloqueado = meta.get("bloqueado", False)

    if not historial:
        return ""

    partes = ['<div class="loop-steps">']
    for paso in historial:
        n        = paso.get("intento", "?")
        ok       = paso.get("suficiente", False)
        razon    = paso.get("razon", "")[:120]
        segunda  = paso.get("segunda_busqueda", "")
        chunks_n = paso.get("chunks", "?")

        if n == 1:
            cls  = "loop-step"
            icon = "🔍"
            txt  = f"Intento {n} — {chunks_n} fragmentos recuperados"
        elif ok:
            cls  = "loop-step loop-step-ok"
            icon = "✅"
            txt  = f"Intento {n} — contexto validado ({chunks_n} fragmentos)"
        else:
            cls  = "loop-step loop-step-retry"
            icon = "🔄"
            txt  = f"Intento {n} — reintento automático"
            if segunda:
                txt += f' → "{segunda[:80]}"'

        partes.append(f'<div class="{cls}">{icon} {txt}</div>')

        if razon and not ok:
            partes.append(
                f'<div class="loop-step" style="border-left-color:#555;color:#aaa;padding-left:20px">'
                f'↳ {razon}</div>'
            )

    if bloqueado:
        partes.append(
            '<div class="loop-step loop-step-blocked">'
            '⛔ Loop agotado — contexto insuficiente en todos los intentos'
            '</div>'
        )

    partes.append('</div>')
    return "\n".join(partes)


# Nombre VERBATIM del ordenamiento (sale del propio corpus, chunk #30:
# "...el Reglamento de los Servicios Auxiliares al Autotransporte Federal de
#  Arrastre, de Arrastre y Salvamento y de Deposito de Vehiculos..."). NO es
# inventado: es el titulo legal real del reglamento 2023 de servicios auxiliares.
_NOMBRE_SERVICIOS_AUXILIARES = (
    "Reglamento de los Servicios Auxiliares al Autotransporte Federal "
    "(arrastre, salvamento y deposito de vehiculos)"
)

# Captura citas con prefijo interno de coleccion: "Art. SA-62", "Articulo AERO-67",
# "Art. SA-64, Fracc. III", etc. El prefijo (SA-/AERO-) es un ID interno anti-colision;
# el usuario debe ver el numero real del articulo.
_RE_PREFIJO_COLECCION = re.compile(
    r"\b(art[ií]culo|art)\.?\s*(SA|AERO)-\s*(\d+)",
    re.IGNORECASE,
)


def _limpiar_prefijos_coleccion(respuesta: str) -> str:
    """COSMETICO ($0, determinista). Reemplaza los IDs internos de coleccion
    (SA-<n>, AERO-<n>) por el numero de articulo real en la respuesta que ve el
    usuario, y aclara UNA vez el nombre del ordenamiento cuando aparecio un SA-.

    No toca groundedness: corre DESPUES del guardrail. Es puro maquillaje de la
    cadena final. Si no hay prefijos, devuelve la respuesta intacta.
    """
    if not respuesta or ("SA-" not in respuesta and "AERO-" not in respuesta):
        return respuesta

    tenia_sa = bool(re.search(r"\bSA-\s*\d+", respuesta))

    def _sub(m: "re.Match") -> str:
        # Conserva la palabra original ("Art." / "Articulo") y el numero; quita el prefijo.
        return f"{m.group(1)}. {m.group(3)}" if m.group(1).lower() in ("art",) \
               else f"{m.group(1)} {m.group(3)}"

    out = _RE_PREFIJO_COLECCION.sub(_sub, respuesta)

    # Barrido de seguridad: cualquier 'SA-NN' / 'AERO-NN' suelto que no calzo el patron
    # de cita (p.ej. dentro de parentesis) se limpia igual.
    out = re.sub(r"\b(?:SA|AERO)-\s*(\d+)", r"\1", out)

    # Aclaracion del ordenamiento (una sola vez) si la respuesta se apoyo en servicios
    # auxiliares. Se inserta como nota al final, sin alterar la linea FUENTE.
    if tenia_sa and _NOMBRE_SERVICIOS_AUXILIARES not in out:
        out = out.rstrip() + (
            f"\n\n[Nota: las disposiciones de costos/arrastre/deposito provienen del "
            f"{_NOMBRE_SERVICIOS_AUXILIARES}.]"
        )
    return out


# ---------------------------------------------------------------------------
# PRIORIDAD 2 (#34) — Memoria conversacional intra-sesion (Opcion 2).
# Clasificador DETERMINISTA ($0, sin LLM) de follow-ups deicticos + armado del
# contexto del turno anterior. Si el clasificador NO dispara, el flujo de hoy
# corre sin cambios (garantia de cero regresion para consultas normales).
# ---------------------------------------------------------------------------
_RE_FOLLOWUP = re.compile(
    r"(?:\b(?:el|ese|dicho|este|esa|esta|la|los|las)\s+"
    r"(?:articul|fracc|seccion|inciso|ley|reglamento|norma|art\b|num))"
    r"|cita(?:me|r|melo|mela)?\b"
    r"|le(?:e|er)(?:sela|selo|le|me)?\b"
    r"|al\s+oficial"
    r"|textual|verbatim|literal"
    r"|\by\s+(?:si|que\s+pasa\s+si|ademas|tambien|entonces)\b"
    r"|mas\s+detalle|expli(?:ca|came)\s+(?:eso|mas)"
    r"|^(?:y\s+)?(?:eso|esto|aquello)\b",
    re.IGNORECASE,
)


def _es_followup(query: str, historial: list) -> bool:
    """True si la query nueva es un follow-up que depende del turno anterior.
    Requiere (1) al menos un turno 'bot' previo en el historial y (2) que la
    query contenga deicticos/anafora (regex). Conservador: ante la duda, False
    -> flujo normal sin cambios."""
    if not historial:
        return False
    if not any(e.get("rol") == "bot" for e in historial):
        return False
    q = (query or "").strip()
    if not q:
        return False
    return bool(_RE_FOLLOWUP.search(q))


def _contexto_turno_anterior(historial: list) -> str:
    """Arma un resumen compacto del ULTIMO turno bot: la pregunta original del
    usuario + los articulos/fracciones citados (de los chunks ligeros) + un
    extracto de la respuesta. Usado para reescribir el follow-up y para la nota
    de continuidad. $0 (solo lee session_state)."""
    if not historial:
        return ""
    # ultimo bot y el user inmediatamente anterior
    idx_bot = None
    for i in range(len(historial) - 1, -1, -1):
        if historial[i].get("rol") == "bot":
            idx_bot = i
            break
    if idx_bot is None:
        return ""
    bot = historial[idx_bot]
    pregunta_prev = ""
    for j in range(idx_bot - 1, -1, -1):
        if historial[j].get("rol") == "user":
            pregunta_prev = historial[j].get("texto", "")
            break
    arts = []
    for item in bot.get("chunks", []):
        reg = item.get("chunk", {})
        a = reg.get("articulo", "")
        f = reg.get("fraccion", "")
        if a:
            etiqueta = f"Art. {a}" + (f", Frac. {f}" if f and f != "-" else "")
            if etiqueta not in arts:
                arts.append(etiqueta)
    arts_str = "; ".join(arts[:8])
    resp_extracto = (bot.get("texto", "") or "")[:500]
    partes = []
    if pregunta_prev:
        partes.append(f"Pregunta previa del usuario: {pregunta_prev.strip()}")
    if arts_str:
        partes.append(f"Articulos/fracciones citados: {arts_str}")
    if resp_extracto:
        partes.append(f"Respuesta previa (extracto): {resp_extracto.strip()}")
    return "\n".join(partes)


def hacer_busqueda(query: str, ciudad: str, top_k: int = 5):
    """
    Pipeline agéntico completo con Caché Semántico.
    Retorna (resultados, respuesta_llm, uso, meta_loop).
    """
    if str(BASE_DIR) not in sys.path:
        sys.path.insert(0, str(BASE_DIR))

    try:
        import search as search_mod
    except Exception as e:
        return [], f"[Error importando search.py: {e}]", {}, {}

    api_key = st.session_state.get("llm_api_key", "")
    llm_mod = st.session_state.get("llm_modelo", "claude-sonnet-4-6")

    # FASE 7.3 — Cache Semantico: check antes de llamar al pipeline pesado.
    # SALTO: las consultas de autoridad de oficial (Acuerdo 30/2026) NUNCA usan
    # cache (cada oficial/placa es distinto; frases parecidas se cruzarian).
    try:
        from router import autoridad_multa as _am_c
        _saltar_cache = _am_c.saltar_cache(ciudad, query)
    except Exception:
        _saltar_cache = False
    hit = None if _saltar_cache else search_mod.cache_buscar(query, ciudad)
    if hit:
        entrada = hit["entrada"]
        meta_cache = {**entrada["meta"], "cache_hit": True, "cache_sim": round(hit["similitud"], 4)}
        uso_cache  = {**entrada.get("uso", {}), "cache_hit": True}
        return entrada["chunks"], entrada["respuesta"], uso_cache, meta_cache

    # Pipeline agéntico completo (despachado segun ESTRATEGIA_RAG)
    resultados, meta_loop = _recuperar(
        search_mod, query=query, top_k=top_k, ciudad=ciudad, api_key=api_key,
        es_b2b=st.session_state.get("es_b2b", False),
    )

    # Generacion final con Claude Sonnet + Guardrail interceptor.
    # BYPASS $0: si un fast-path determinista (autoridad_multa) ya redacto la
    # respuesta, se entrega tal cual SIN llamar a Sonnet.
    if meta_loop.get("respuesta_directa"):
        respuesta = meta_loop["respuesta_directa"]
        uso = {"costo_usd": 0.0, "input_tokens": 0, "output_tokens": 0}
    else:
        respuesta, uso = search_mod.generar_respuesta(
            query=query,
            chunks=resultados,
            api_key=api_key,
            modelo_llm=llm_mod,
            meta_loop=meta_loop,
        )

    # COSMETICO: limpiar prefijos internos de coleccion (AERO-/SA-) en la respuesta
    # que ve el usuario. Esos prefijos son IDs internos para evitar colisiones de
    # articulo en el agrupador; al usuario hay que mostrarle el numero real + el
    # nombre del ordenamiento. No afecta groundedness (corre despues del guardrail).
    respuesta = _limpiar_prefijos_coleccion(respuesta)

    # Guardar en cache solo si la respuesta es valida (no bloqueada por guardrail)
    # y NO es un fast-path directo (autoridad_multa nunca se cachea).
    if not uso.get("guardrail_interceptado") and not meta_loop.get("bloqueado") \
       and not meta_loop.get("respuesta_directa"):
        from tts_client import generar_audio
        openai_key = st.session_state.get("openai_api_key", "")
        mp3_path = generar_audio(respuesta, openai_key) if openai_key else None
        search_mod.cache_guardar(query, resultados, meta_loop, respuesta, uso, mp3_path=mp3_path)

    return resultados, respuesta, uso, meta_loop


def transcribir_audio(audio_bytes: bytes) -> str:
    """
    Transcribe audio usando Whisper local (openai-whisper).
    Guarda el audio en un archivo temporal y retorna el texto.
    """
    try:
        import whisper
    except ImportError:
        return "[whisper no instalado. Ejecuta: pip install openai-whisper]"

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        model = whisper.load_model("base")
        result = model.transcribe(tmp_path, language="es")
        return result.get("text", "").strip()
    except Exception as e:
        return f"[Error en transcripcion: {e}]"
    finally:
        Path(tmp_path).unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Inicializar estado de sesion
# ---------------------------------------------------------------------------
if "historial" not in st.session_state:
    st.session_state.historial = []  # [{rol: "user"|"bot", texto, chunks}]

# es_b2b: entitlement del overlay federal-B2B (NOMs+SICT). En este UI de desarrollo
# (Streamlit, sin auth Supabase) default True para poder probar el overlay, en paridad
# con auth.MODO_BYPASS. En produccion el flag viene de auth.obtener_usuario (columna
# es_b2b) via la API; este Streamlit es solo la consola interna de dev/demo.
if "es_b2b" not in st.session_state:
    st.session_state.es_b2b = os.environ.get("DEV_ES_B2B", "1").strip().lower() not in ("0", "false", "no")

# es_admin: acceso a corpus beta de Escudo Legal (CONSUMIDOR, LABORAL, FISCAL-SAT).
# Solo para leonardo@convrsations.ai. En Streamlit local siempre activo via env var.
# En produccion (FastAPI) el check lo hace la API antes de devolver ciudades.
_ADMIN_EMAILS = {"leonardo@convrsations.ai"}
if "es_admin" not in st.session_state:
    _dev_email = os.environ.get("DEV_ADMIN_EMAIL", "leonardo@convrsations.ai").strip().lower()
    st.session_state.es_admin = _dev_email in _ADMIN_EMAILS

if "llm_api_key" not in st.session_state or not st.session_state.llm_api_key:
    st.session_state.llm_api_key = os.environ.get("ANTHROPIC_API_KEY", "")

if "openai_api_key" not in st.session_state or not st.session_state.openai_api_key:
    st.session_state.openai_api_key = os.environ.get("OPENAI_API_KEY", "")

if "llm_modelo" not in st.session_state:
    st.session_state.llm_modelo = "claude-sonnet-4-6"

# Flag: query capturada esperando ser procesada (evita doble ejecucion en reruns)
if "query_pendiente" not in st.session_state:
    st.session_state.query_pendiente = ""


# ===========================================================================
# BARRA LATERAL
# ===========================================================================
with st.sidebar:
    st.title("⚖️ Paso Cero")
    st.caption("Asistente Legal Vial · RAG Local")

    st.divider()

    # -----------------------------------------------------------------------
    # Seccion A: Cargar Reglamento
    # -----------------------------------------------------------------------
    st.header("📂 Cargar Reglamento")

    ciudad_nueva = st.text_input(
        "Ciudad / Coleccion",
        placeholder="Ej: CDMX, EdoMex, Jalisco...",
        help="El nombre con el que identificaras este reglamento"
    )

    pdf_cargado = st.file_uploader(
        "Selecciona el PDF del reglamento",
        type=["pdf"],
        help="PDF del reglamento de transito de la ciudad"
    )

    btn_procesar = st.button(
        "▶ Vectorizar Reglamento",
        type="primary",
        disabled=(not ciudad_nueva or not pdf_cargado),
        use_container_width=True,
    )

    if btn_procesar and ciudad_nueva and pdf_cargado:
        ciudad_clean = ciudad_nueva.strip().upper()
        if not ciudad_clean:
            st.error("Escribe el nombre de la ciudad antes de continuar.")
        else:
            progreso = st.empty()
            with st.spinner(f"Procesando reglamento de {ciudad_clean}..."):
                ok = run_pipeline(
                    pdf_bytes=pdf_cargado.read(),
                    nombre_pdf=pdf_cargado.name,
                    ciudad=ciudad_clean,
                    progress_placeholder=progreso,
                )
            if ok:
                st.success(f"Reglamento de {ciudad_clean} vectorizado.")
                st.rerun()

    st.divider()

    # -----------------------------------------------------------------------
    # Seccion B: Reglamento Activo
    # -----------------------------------------------------------------------
    st.header("🏙️ Reglamento Activo")

    _es_b2b   = st.session_state.get("es_b2b", False)
    _es_admin = st.session_state.get("es_admin", False)
    ciudades_disponibles = listar_ciudades(es_b2b=_es_b2b, es_admin=_es_admin)

    if not ciudades_disponibles:
        st.info("Aun no hay reglamentos cargados. Usa la seccion anterior para agregar uno.")
        ciudad_activa = ""
    else:
        # Etiquetas amigables para los corpus de Escudo Legal (solo visibles para admin)
        _ETIQUETAS = {
            "CONSUMIDOR":  "Consumidor / Código Civil (LFPC + CCF)",
            "LABORAL":     "Laboral (LFT + LSS + LIFNVT)",
            "FISCAL-SAT":  "Fiscal / SAT (CFF + IVA + IEPS + RMF)",
        }
        _opciones_display = [_ETIQUETAS.get(c, c) for c in ciudades_disponibles]
        _idx = st.selectbox(
            "Con cual reglamento quieres consultar?",
            options=range(len(ciudades_disponibles)),
            format_func=lambda i: _opciones_display[i],
            help="Solo se buscara dentro de los fragmentos de esta coleccion"
        )
        ciudad_activa = ciudades_disponibles[_idx]
        st.caption(f"{len(ciudades_disponibles)} coleccion(es) disponible(s)")

    st.divider()

    # -----------------------------------------------------------------------
    # Seccion D: Borrar Reglamento
    # -----------------------------------------------------------------------
    st.header("🗑️ Borrar Reglamento")

    ciudades_para_borrar = listar_ciudades(es_b2b=_es_b2b, es_admin=_es_admin)
    if not ciudades_para_borrar:
        st.caption("No hay reglamentos cargados.")
    else:
        ciudad_a_borrar = st.selectbox(
            "Selecciona el reglamento a eliminar:",
            options=ciudades_para_borrar,
            key="selectbox_borrar",
        )

        # Mostrar cuantos chunks tiene esa ciudad (Modelo B: su carpeta dedicada;
        # CDMX legacy: filtrar por campo ciudad en embeddings/metadata.json)
        try:
            from router import ciudades as _ciudades
            _meta_path = Path(str(_ciudades.paths_ciudad(ciudad_a_borrar)["metadata"]))
            _es_dedicada = _meta_path.parent.resolve() != (
                BASE_DIR / "07-index" / "embeddings").resolve()
            if _meta_path.exists():
                with open(_meta_path, "r", encoding="utf-8") as _f:
                    _registros = json.load(_f)
                if _es_dedicada:
                    _n = len(_registros)
                else:
                    _n = sum(1 for r in _registros
                             if r.get("ciudad", "").strip().upper() == ciudad_a_borrar.upper())
                st.caption(f"{_n} fragmentos vectorizados")
        except Exception:
            pass

        # Confirmacion con checkbox para evitar borrados accidentales
        confirmar = st.checkbox(
            f"Confirmo que quiero borrar **{ciudad_a_borrar}**",
            key="confirmar_borrado",
        )
        btn_borrar = st.button(
            "🗑️ Eliminar reglamento",
            type="secondary",
            disabled=(not confirmar),
            use_container_width=True,
        )

        if btn_borrar and confirmar:
            with st.spinner(f"Eliminando {ciudad_a_borrar} y reconstruyendo indice..."):
                import importlib
                import search as _search_mod
                importlib.reload(_search_mod)
                resultado = _search_mod.borrar_ciudad(ciudad_a_borrar)
            if resultado["ok"]:
                st.success(resultado["mensaje"])
                st.rerun()
            else:
                st.error(resultado["mensaje"])

    st.divider()

    # -----------------------------------------------------------------------
    # Seccion E: Herramientas de prueba — Limpiar Cache
    # -----------------------------------------------------------------------
    with st.expander("🧪 Herramientas de prueba", expanded=False):
        st.caption(
            "Limpia el cache semantico en RAM antes de correr pruebas. "
            "Evita que una query anterior contamine el resultado siguiente."
        )
        import search as _search_mod_cache
        stats = _search_mod_cache.cache_stats()
        st.caption(f"Cache actual: {stats['entradas']} entradas en RAM")
        if st.button(
            "🗑️ Limpiar Cache en RAM",
            use_container_width=True,
            help="Borra las entradas del cache semantico en memoria. No afecta el cache en disco.",
        ):
            n = _search_mod_cache.cache_limpiar()
            st.success(f"Cache limpiado: {n} entradas eliminadas.")
            st.rerun()

    st.divider()

    # -----------------------------------------------------------------------
    # Seccion C: Configuracion LLM
    # -----------------------------------------------------------------------
    with st.expander("⚙️ Configuracion LLM (Anthropic)", expanded=False):
        st.caption("Usa tu API key de Anthropic para generar respuestas con Claude")

        llm_key = st.text_input(
            "Anthropic API Key",
            value=st.session_state.llm_api_key,
            type="password",
            placeholder="sk-ant-...",
        )
        llm_mod = st.text_input(
            "Modelo Claude",
            value=st.session_state.llm_modelo,
            placeholder="claude-sonnet-4-6",
        )

        if st.button("Guardar configuracion LLM", use_container_width=True):
            st.session_state.llm_api_key = llm_key
            st.session_state.llm_modelo  = llm_mod
            st.success("Configuracion guardada.")

    top_k = st.slider("Fragmentos a recuperar (top-K)", 1, 20, 15)

    if st.button("🗑️ Limpiar historial", use_container_width=True):
        st.session_state.historial = []
        st.rerun()


# ===========================================================================
# NAVEGACION (TAREA D) — vista de Consulta (default) vs Novedades DOF.
# Gate no invasivo: si el usuario elige DOF, se renderiza el dashboard DOF y
# se hace st.stop() ANTES del cuerpo de consulta -> la seccion vial queda 100%
# intacta (byte-identica) cuando la vista es "Consulta".
# ===========================================================================
with st.sidebar:
    st.divider()
    _vista = st.radio(
        "Vista",
        ["⚖️ Consulta", "📰 Novedades DOF"],
        key="vista_activa",
        index=0,
    )

if st.session_state.get("vista_activa", "").startswith("📰"):
    try:
        if str(BASE_DIR) not in sys.path:
            sys.path.insert(0, str(BASE_DIR))
        from router import dof_view as _dof_view
        _dof_view.render(api_key=st.session_state.get("llm_api_key", ""))
    except Exception as _e:
        st.error(f"No se pudo cargar la vista DOF: {type(_e).__name__}: {_e}")
    st.stop()

# ===========================================================================
# AREA PRINCIPAL
# ===========================================================================
st.title("⚖️ Consulta de Reglamento Vial")
disclaimer_legal()

if ciudad_activa:
    st.caption(f"Consultando: **{ciudad_activa}** · {top_k} fragmentos · Abogado vial experto")
else:
    st.warning("Selecciona un reglamento activo en la barra lateral para consultar.")

st.divider()

# ---------------------------------------------------------------------------
# Historial de chat
# ---------------------------------------------------------------------------
for entrada in st.session_state.historial:
    rol = entrada["rol"]
    texto = entrada["texto"]
    chunks = entrada.get("chunks", [])

    if rol == "user":
        with st.chat_message("user"):
            st.markdown(texto)
    else:
        with st.chat_message("assistant"):
            meta_loop = entrada.get("meta_loop", {})

            # --- Badge de confianza (encima de la respuesta) ---
            if meta_loop:
                st.markdown(_badge_html(meta_loop), unsafe_allow_html=True)

            # --- Badges especiales: caché hit y guardrail ---
            uso = entrada.get("uso", {})
            if meta_loop.get("cache_hit"):
                sim = meta_loop.get("cache_sim", 0)
                st.markdown(
                    f'<span style="background:#1a3a5c;border:1px solid #4da6ff;'
                    f'border-radius:12px;padding:3px 10px;font-size:0.75rem;color:#a8d8ff">'
                    f'⚡ Caché semántico · sim={sim:.3f}</span>',
                    unsafe_allow_html=True,
                )
            if uso.get("guardrail_interceptado"):
                st.markdown(
                    f'<span style="background:#3a0000;border:1px solid #e63946;'
                    f'border-radius:12px;padding:3px 10px;font-size:0.75rem;color:#ffb3b3">'
                    f'🛡️ Guardrail interceptó · {uso.get("guardrail_razon","")[:60]}</span>',
                    unsafe_allow_html=True,
                )

            st.markdown(texto)

            # --- Métricas de tokens y costo ---
            if uso and (uso.get("input_tokens") or uso.get("output_tokens")):
                inp  = uso.get("input_tokens", 0)
                out  = uso.get("output_tokens", 0)
                cost = uso.get("costo_usd", 0.0)
                st.caption(
                    f"Tokens — entrada: **{inp:,}** | salida: **{out:,}** | "
                    f"total: **{inp+out:,}** | costo estimado: **${cost:.6f} USD**"
                )

            # --- Expander del loop agéntico (historial de intentos) ---
            if meta_loop:
                iteraciones = meta_loop.get("iteraciones", meta_loop.get("intento", 1))
                bloqueado   = meta_loop.get("bloqueado", False)
                metodo_eval = meta_loop.get("metodo_eval", "")

                if bloqueado:
                    label_loop = f"⛔ Bucle agéntico · {iteraciones} intento(s) · Sin evidencia"
                elif iteraciones > 1:
                    label_loop = f"🔄 Bucle agéntico · {iteraciones} intentos · Contexto ampliado"
                else:
                    label_loop = f"✅ Bucle agéntico · 1 intento · Contexto suficiente"

                with st.expander(label_loop, expanded=False):
                    loop_html = _render_loop_steps(meta_loop)
                    if loop_html:
                        st.markdown(loop_html, unsafe_allow_html=True)
                    st.caption(
                        f"Evaluador: `{metodo_eval}` · "
                        f"Iteraciones: {iteraciones} · "
                        f"Suficiente: {'Sí' if meta_loop.get('suficiente') else 'No'}"
                    )

            # --- Fragmentos recuperados ---
            if chunks:
                with st.expander(f"📄 Ver {len(chunks)} fragmento(s) recuperado(s)"):
                    for item in chunks:
                        reg = item["chunk"]
                        score = item["score"]
                        ciudad_chunk = reg.get("ciudad", "")
                        doc = reg.get("documento", "")
                        nchk = reg.get("num_chunk", "?")
                        rr_sc = item.get("rerank_score", "")
                        score_str = f" · Haiku={rr_sc:.1f}/10" if rr_sc != "" else ""
                        fragmento = reg.get("texto", "")[:600]
                        st.markdown(
                            f"**[{item['rank']}] Score {score:.3f}{score_str}** · "
                            f"Ciudad: `{ciudad_chunk}` · Doc: `{doc}` · Chunk: `{nchk}`\n\n"
                            f"```\n{fragmento}{'...' if len(reg.get('texto','')) > 600 else ''}\n```"
                        )

st.divider()

# ---------------------------------------------------------------------------
# Entrada: chat_input al nivel raiz (OBLIGATORIO para que se limpie solo)
# + microfono en su propia fila
# ---------------------------------------------------------------------------

# chat_input DEBE estar en el nivel raiz de la pagina, NO dentro de columnas
# De lo contrario Streamlit pierde el comportamiento de auto-limpieza
consulta_texto = st.chat_input(
    "Escribe tu consulta aqui...",
    disabled=(not ciudad_activa),
    key="chat_input_principal",
)

# Microfono en fila separada, alineado a la derecha
col_vacio, col_mic = st.columns([6, 1])
with col_mic:
    audio_input = st.audio_input(
        "🎙️",
        key="mic_input",
        label_visibility="visible",
    )

# ---------------------------------------------------------------------------
# Captura de input -> solo almacena en query_pendiente, NO procesa todavia
# Esto separa "capturar" de "ejecutar" y evita el doble-disparo en reruns
# ---------------------------------------------------------------------------

# Prioridad 1: audio
if audio_input is not None:
    audio_bytes = audio_input.read()
    if audio_bytes and not st.session_state.query_pendiente:
        with st.spinner("Transcribiendo audio..."):
            transcripcion = transcribir_audio(audio_bytes)
        if transcripcion and not transcripcion.startswith("[Error"):
            st.session_state.query_pendiente = transcripcion
            st.session_state._via_consulta = "voz"
        else:
            st.error(transcripcion)

# Prioridad 2: texto (chat_input retorna None cuando esta vacio)
if consulta_texto and not st.session_state.query_pendiente:
    st.session_state.query_pendiente = consulta_texto.strip()
    st.session_state._via_consulta = "texto"

# ---------------------------------------------------------------------------
# Procesamiento: solo se ejecuta si hay query_pendiente Y ciudad seleccionada
# Una vez procesado, limpia el flag -> evita re-ejecucion en el siguiente rerun
# ---------------------------------------------------------------------------
if st.session_state.query_pendiente and ciudad_activa:
    query = st.session_state.query_pendiente
    # Limpiar ANTES de buscar para que el rerun final no reprocese
    st.session_state.query_pendiente = ""

    # PRIORIDAD 2 (#34) — Memoria conversacional intra-sesion (Opcion 2).
    # Se evalua el clasificador DETERMINISTA ($0) usando el historial ANTES de
    # agregar el turno user actual. Si dispara, se reescribe la query con el
    # contexto del turno anterior (1 Haiku ~$0.0005) y se SALTA el cache.
    _hist_previo = list(st.session_state.historial)
    es_followup = _es_followup(query, _hist_previo)
    contexto_previo = _contexto_turno_anterior(_hist_previo) if es_followup else ""
    query_original_usuario = query  # lo que el usuario escribio (para mostrar/historial)

    # Agregar pregunta del usuario al historial
    st.session_state.historial.append({
        "rol":    "user",
        "texto":  query,
        "chunks": [],
    })

    # -----------------------------------------------------------------------
    # Pipeline agéntico con visualización en tiempo real
    # -----------------------------------------------------------------------
    if str(BASE_DIR) not in sys.path:
        sys.path.insert(0, str(BASE_DIR))

    try:
        import search as search_mod
    except Exception as e:
        st.error(f"Error importando search.py: {e}")
        st.stop()

    api_key = st.session_state.get("llm_api_key", "")
    llm_mod = st.session_state.get("llm_modelo", "claude-sonnet-4-6")

    # PRIORIDAD 2 (#34) — si es follow-up, reescribir la query con el contexto del
    # turno anterior (Haiku, ~$0.0005) para que el pipeline busque la pregunta
    # autonoma. Fallback seguro: si falla, reescribir_query_con_contexto retorna
    # la query original. El cache se SALTA para follow-ups (acuerdo del usuario).
    if es_followup:
        query = search_mod.reescribir_query_con_contexto(
            query_original_usuario, contexto_previo, api_key
        )

    resultados   = []
    meta_loop    = {}
    respuesta    = ""
    uso          = {}
    _mp3_followup = None  # PRIORIDAD 2 (#34): mp3 del follow-up (no se cachea)

    with st.status("Analizando tu consulta...", expanded=True) as status:

        # FASE 7.3 — Check de caché semántico (antes de cualquier LLM)
        # PRIORIDAD 2 (#34): los follow-ups NO consultan el cache (query generica
        # "citame el articulo" contaminaria el cache semantico entre casos).
        status.write("🔎 Consultando respuestas previas…")
        # SALTO: consultas de autoridad de oficial (Acuerdo 30/2026) nunca usan cache.
        try:
            from router import autoridad_multa as _am_c
            _saltar_cache = _am_c.saltar_cache(ciudad_activa, query)
        except Exception:
            _saltar_cache = False
        hit_cache = None if (es_followup or _saltar_cache) else search_mod.cache_buscar(query, ciudad_activa)
        if hit_cache:
            sim = hit_cache["similitud"]
            entrada = hit_cache["entrada"]
            status.write("  ↳ Encontré una respuesta lista para tu caso")
            status.update(label="Respuesta lista", state="complete", expanded=False)
            meta_loop = {**entrada["meta"], "cache_hit": True, "cache_sim": round(sim, 4)}
            respuesta = entrada["respuesta"]
            uso       = {**entrada.get("uso", {}), "cache_hit": True}
            resultados = entrada["chunks"]
        else:
            status.write("  ↳ Preparando una respuesta nueva…")

            # Paso 1 — Step-Back + HyDE (internos al pipeline, sin llamadas extra aqui)
            status.write("⚖️ Traduciendo a lenguaje legal…")
            status.update(label="Buscando en el reglamento...", state="running", expanded=True)

            # Paso 2 — Búsqueda híbrida triple + enriquecimiento + loop agéntico
            status.write("📚 Buscando entre los artículos…")
            resultados, meta_loop = _recuperar(
                search_mod, query=query, top_k=top_k, ciudad=ciudad_activa, api_key=api_key,
                es_b2b=st.session_state.get("es_b2b", False),
            )
            iteraciones = meta_loop.get("iteraciones", meta_loop.get("intento", 1))
            status.update(label="Preparando tu respuesta legal...", state="running", expanded=True)

            # Paso 3 — Loop agéntico (while, máx 3 iteraciones)
            if meta_loop.get("bloqueado"):
                status.write("⚠️ No encontré información suficiente en el reglamento")
            elif iteraciones > 1:
                status.write("🔁 Afinando la búsqueda…")
            else:
                status.write("✅ Encontré los artículos relevantes")

            # Paso 4 — Generación con Claude Sonnet (o BYPASS $0 si fast-path directo)
            status.write("✍️ Redactando tu respuesta…")
            status.update(label="Redactando tu defensa...", state="running", expanded=True)
            if meta_loop.get("respuesta_directa"):
                respuesta = meta_loop["respuesta_directa"]
                uso = {"costo_usd": 0.0, "input_tokens": 0, "output_tokens": 0}
            else:
                respuesta, uso = search_mod.generar_respuesta(
                    query=query,
                    chunks=resultados,
                    api_key=api_key,
                    modelo_llm=llm_mod,
                    meta_loop=meta_loop,
                    contexto_previo=contexto_previo,
                )

            # Paso 5 — Guardrail (resultado)
            if uso.get("guardrail_interceptado"):
                status.write("🛡️ Esta respuesta no superó la revisión de seguridad")
            else:
                status.write("🛡️ Revisando que todo esté correcto…")

            # Guardar en caché si válida
            if not uso.get("guardrail_interceptado") and not meta_loop.get("bloqueado") \
               and not meta_loop.get("respuesta_directa"):
                from tts_client import generar_audio
                openai_key = st.session_state.get("openai_api_key", "")
                mp3_path = generar_audio(respuesta, openai_key) if openai_key else None
                if mp3_path:
                    status.write("  ↳ 🔊 Audio listo")
                # PRIORIDAD 2 (#34): los follow-ups NO se cachean (acuerdo del
                # usuario): la query reescrita es especifica del hilo y la query
                # generica del usuario contaminaria el cache entre casos.
                if not es_followup:
                    search_mod.cache_guardar(query, resultados, meta_loop, respuesta, uso, mp3_path=mp3_path)
                else:
                    _mp3_followup = mp3_path  # se reproduce abajo sin pasar por cache

            # Estado final del status widget
            if meta_loop.get("bloqueado"):
                status.update(label="⚠️ No encontré información suficiente", state="error", expanded=False)
            elif uso.get("guardrail_interceptado"):
                status.update(label="🛡️ Respuesta no disponible por seguridad", state="error", expanded=False)
            else:
                status.update(label="✅ Respuesta lista", state="complete", expanded=False)


    # Agregar respuesta al historial.
    # IMPORTANTE: los chunks se guardan SIN el campo 'texto' para evitar que
    # el historial de sesion crezca como bola de nieve con el PDF completo.
    # Solo se conservan los metadatos de display (rank, score, ciudad, doc, etc.).

    # Reproducir audio si hay MP3 en el cache (HIT) o recien generado (MISS)
    _mp3_para_reproducir = None
    if meta_loop.get("cache_hit"):
        # Buscar mp3_path en la entrada del cache
        _hit_ref = search_mod.cache_buscar(query, ciudad_activa)
        if _hit_ref:
            _mp3_para_reproducir = _hit_ref["entrada"].get("mp3_path")
    elif es_followup:
        # PRIORIDAD 2 (#34): el follow-up no se cachea -> usar el mp3 capturado
        # en vivo (no leer _CACHE_SEMANTICO[-1], que seria de otro turno).
        _mp3_para_reproducir = _mp3_followup
    else:
        # MISS: tomar mp3_path del ultimo elemento guardado en cache
        _stats = search_mod.cache_stats()
        if _stats["entradas"] > 0:
            # acceder directamente a la ultima entrada guardada
            import search as _sm_audio
            if _sm_audio._CACHE_SEMANTICO:
                _mp3_para_reproducir = _sm_audio._CACHE_SEMANTICO[-1].get("mp3_path")
    if _mp3_para_reproducir:
        import pathlib as _pl
        _mp3 = _pl.Path(_mp3_para_reproducir)
        if _mp3.exists():
            st.audio(str(_mp3), format="audio/mp3", autoplay=True)

    def _chunks_ligeros(items):
        ligeros = []
        for item in items:
            reg = item.get("chunk", {})
            ligeros.append({
                "rank":         item.get("rank", 0),
                "score":        item.get("score", 0),
                "rerank_score": item.get("rerank_score", ""),
                "chunk": {
                    "id":        reg.get("id", ""),
                    "ciudad":    reg.get("ciudad", ""),
                    "documento": reg.get("documento", ""),
                    "articulo":  reg.get("articulo", ""),
                    "fraccion":  reg.get("fraccion", ""),
                    "num_chunk": reg.get("num_chunk", ""),
                    # Guardamos solo un extracto del texto para el expander de display
                    "texto":     reg.get("texto", "")[:400],
                },
            })
        return ligeros

    st.session_state.historial.append({
        "rol":       "bot",
        "texto":     respuesta,
        "chunks":    _chunks_ligeros(resultados),
        "uso":       uso,
        "meta_loop": meta_loop,
    })

    # Logging por-query ($0 API — serializa dicts que ya existen)
    registrar_query(query, respuesta, uso, meta_loop, ciudad=ciudad_activa)

    # Log auditable completo (query + respuesta + chunks + articulos)
    _via_log = st.session_state.pop("_via_consulta", "texto")
    logger_consultas.registrar(
        query=query,
        ciudad=ciudad_activa,
        via=_via_log,
        respuesta_obj={"respuesta": respuesta, **uso},
        chunks=resultados,
        meta_loop=meta_loop,
        uso=uso,
        cache_hit=bool(meta_loop.get("cache_hit")),
        bloqueado=bool(meta_loop.get("bloqueado")),
    )

    st.rerun()

elif st.session_state.query_pendiente and not ciudad_activa:
    st.session_state.query_pendiente = ""
    st.error("Primero selecciona un reglamento activo en la barra lateral.")

# ---------------------------------------------------------------------------
# Footer con métricas de sesión
# ---------------------------------------------------------------------------
st.divider()

# Calcular métricas de sesión en vivo
_bot_entries   = [e for e in st.session_state.historial if e["rol"] == "bot"]
_total_queries = len(_bot_entries)
_total_intentos = sum(
    e.get("meta_loop", {}).get("iteraciones", e.get("meta_loop", {}).get("intento", 1))
    for e in _bot_entries
)
_bloqueadas   = sum(1 for e in _bot_entries if e.get("meta_loop", {}).get("bloqueado"))
_cache_hits   = sum(1 for e in _bot_entries if e.get("meta_loop", {}).get("cache_hit"))
_guardrails   = sum(1 for e in _bot_entries if e.get("uso", {}).get("guardrail_interceptado"))
_costo_total  = sum(e.get("uso", {}).get("costo_usd", 0.0) for e in _bot_entries)

if _total_queries > 0:
    _avg_intentos = _total_intentos / _total_queries
    cols_f = st.columns(6)
    cols_f[0].metric("Consultas", _total_queries)
    cols_f[1].metric("Intentos prom.", f"{_avg_intentos:.1f}")
    cols_f[2].metric("Sin evidencia", _bloqueadas)
    cols_f[3].metric("Cache hits", _cache_hits)
    cols_f[4].metric("Guardrails", _guardrails)
    cols_f[5].metric("Costo sesión", f"${_costo_total:.4f}")
    st.caption(
        "Paso Cero · RAG 100% local · "
        "Modelo: paraphrase-multilingual-MiniLM-L12-v2 · "
        "Fases: 7.3+8.1+8.2+10.2+11.2 activas"
    )
else:
    st.caption(
        "Paso Cero · RAG 100% local · "
        "Fases activas: Cache (7.3) · Step-Back+HyDE (8) · Loop while (10.2) · Guardrail (11.2)"
    )
