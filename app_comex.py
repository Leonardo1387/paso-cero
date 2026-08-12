#!/usr/bin/env python3
"""app_comex.py — MVP Streamlit COMEX: Orden de operacion -> Carta Porte 3.1 timbrada (PRUEBA).

USO EXCLUSIVO DE PRUEBAS con documentacion FALSA. El timbrado es SIMULADO (fake):
el CFDI generado NO tiene validez fiscal. Sirve para que personas que elaboran
Carta Porte revisen el flujo captura -> extraccion -> generacion de XML.
La plataforma final (PWA) usara un PAC real. Ver
docs/DECISION_TIMBRADO_MVP_vs_PLATAFORMA.md.

Flujo:
  1. Cargar un JSON de orden (o elegir uno de documentos_de_prueba/) o pegarlo.
  2. extraer_datos(orden)  -> dict del motor + reporte de resoluciones/sin_resolver.
  3. generar_xml(datos)    -> CFDI 4.0 + Carta Porte 3.1 pre-timbre + trazabilidad.
  4. timbrar_fake(xml)     -> inyecta TimbreFiscalDigital SIMULADO (marcado PRUEBA).
  5. Descargar el XML pre-timbre y/o el XML timbrado de prueba.

Correr:  streamlit run app_comex.py --server.port 8502
(SEPARADO de app.py vial en :8501; NO toca el dominio vial).
Todo $0 (sin LLM): extractor determinista + catalogos JSON + timbrado fake local.
"""
from __future__ import annotations
import os
import io
import json
import glob

import streamlit as st

from router.comex_extractor import extraer_datos
from router.comex_cartaporte import generar_xml
from router.comex_timbrado_fake import timbrar_fake

ROOT = os.path.abspath(os.path.dirname(__file__))
DOCS_PRUEBA = os.path.join(ROOT, "documentos_de_prueba")

st.set_page_config(page_title="COMEX — Carta Porte 3.1 (MVP pruebas)",
                   page_icon="🚚", layout="wide")

st.title("🚚 Carta Porte 3.1 — MVP de pruebas")
st.warning(
    "⚠️ ENTORNO DE PRUEBAS. El timbrado es SIMULADO (fake): el CFDI generado "
    "**NO tiene validez fiscal**. Use solo documentacion falsa. La plataforma "
    "final integrara un PAC real para timbrado valido ante el SAT."
)


def _cargar_ordenes_prueba() -> dict[str, dict]:
    """Lee los JSON de documentos_de_prueba/ (cada uno = una orden de cliente)."""
    ordenes = {}
    if not os.path.isdir(DOCS_PRUEBA):
        return ordenes
    for path in sorted(glob.glob(os.path.join(DOCS_PRUEBA, "*.json"))):
        try:
            with open(path, encoding="utf-8") as f:
                ordenes[os.path.basename(path)] = json.load(f)
        except Exception as ex:
            st.sidebar.error(f"No se pudo leer {os.path.basename(path)}: {ex}")
    return ordenes


# ---------------- carga de la orden ----------------
st.sidebar.header("1. Cargar orden de operacion")
modo = st.sidebar.radio("Fuente de la orden", [
    "Juego de prueba", "Subir JSON", "Pegar JSON"])

orden = None
if modo == "Juego de prueba":
    ordenes = _cargar_ordenes_prueba()
    if not ordenes:
        st.sidebar.info(
            "No hay JSON en documentos_de_prueba/. Sube uno o pega el JSON.")
    else:
        nombre = st.sidebar.selectbox("Elige un cliente de prueba", list(ordenes))
        orden = ordenes.get(nombre)
elif modo == "Subir JSON":
    up = st.sidebar.file_uploader("Archivo .json de la orden", type=["json"])
    if up is not None:
        try:
            orden = json.load(io.TextIOWrapper(up, encoding="utf-8"))
        except Exception as ex:
            st.sidebar.error(f"JSON invalido: {ex}")
else:  # Pegar JSON
    texto = st.sidebar.text_area("Pega aqui el JSON de la orden", height=260)
    if texto.strip():
        try:
            orden = json.loads(texto)
        except Exception as ex:
            st.sidebar.error(f"JSON invalido: {ex}")

if orden is None:
    st.info("👈 Carga una orden de operacion en la barra lateral para empezar.")
    st.stop()

# ---------------- vista de la orden ----------------
col_a, col_b = st.columns(2)
with col_a:
    st.subheader("Orden de operacion (entrada del cliente)")
    st.json(orden, expanded=False)

# ---------------- 2) extraccion ----------------
datos, rep_ext = extraer_datos(orden)
with col_b:
    st.subheader("2. Extraccion (orden -> datos del motor)")
    if rep_ext["resoluciones"]:
        st.success("Descripciones traducidas a clave de catalogo:")
        st.table(rep_ext["resoluciones"])
    if rep_ext["notas"]:
        for n in rep_ext["notas"]:
            st.caption("• " + n)
    if rep_ext["sin_resolver"]:
        st.error("Valores que NO resolvieron a clave (el motor los vetara):")
        st.table(rep_ext["sin_resolver"])

# ---------------- 3) generacion + validacion ----------------
st.subheader("3. Generacion CFDI 4.0 + Carta Porte 3.1 (pre-timbre)")
xml, rep = generar_xml(datos)

c1, c2, c3 = st.columns(3)
c1.metric("Validaciones catalogo", f"{rep['n_validas']}/{rep['n_validaciones']}")
c2.metric("Errores catalogo", len(rep["errores_catalogo"]))
c3.metric("Errores XSD", len(rep["errores_xsd"]))

if not rep["ok"] or xml is None:
    st.error("❌ El motor VETO la emision (regla dura Art.184-A). Corrige la orden.")
    if rep["errores_catalogo"]:
        st.write("**Errores de catalogo:**")
        st.code("\n".join(rep["errores_catalogo"]))
    if rep["errores_estructura"]:
        st.write("**Errores de estructura:**")
        st.code("\n".join(rep["errores_estructura"]))
    if rep["errores_xsd"]:
        st.write("**Errores XSD:**")
        st.code("\n".join(rep["errores_xsd"][:10]))
    with st.expander("Trazabilidad por atributo"):
        st.dataframe(rep["validaciones"])
    st.stop()

st.success("✅ XML pre-timbre VALIDO contra el XSD oficial.")
if rep["advertencias"]:
    with st.expander(f"Advertencias ({len(rep['advertencias'])})"):
        st.code("\n".join(rep["advertencias"]))
with st.expander("Trazabilidad por atributo (ruta / atributo / valor / catalogo / ok)"):
    st.dataframe(rep["validaciones"])
with st.expander("Ver XML pre-timbre"):
    st.code(xml, language="xml")

st.download_button("⬇️ Descargar XML pre-timbre", data=xml,
                   file_name="cfdi_cartaporte31_pretimbre.xml", mime="application/xml")

# ---------------- 4) timbrado FAKE ----------------
st.subheader("4. Timbrado (SIMULADO — solo pruebas)")
st.caption(
    "El timbrado real lo hara un PAC en la plataforma final. Aqui se inyecta un "
    "TimbreFiscalDigital simulado, marcado como PRUEBA, sin validez fiscal.")

if st.button("🔖 Timbrar (fake) para la demo"):
    xml_t, trep = timbrar_fake(xml)
    if not trep["ok"] or xml_t is None:
        st.error("No se pudo timbrar (fake):")
        st.code("\n".join(trep["errores"][:10]))
    else:
        st.success(f"✅ Carta Porte timbrada (PRUEBA). UUID simulado: {trep['uuid']}")
        st.warning("⚠️ SIN VALIDEZ FISCAL — timbre simulado para demostracion.")
        with st.expander("Ver XML timbrado (prueba)"):
            st.code(xml_t, language="xml")
        st.download_button(
            "⬇️ Descargar XML timbrado (PRUEBA)", data=xml_t,
            file_name="cfdi_cartaporte31_timbrado_PRUEBA.xml",
            mime="application/xml")
