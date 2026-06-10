"""
componentes_ui.py - Capa de presentacion visual (Paso Cero)
============================================================
Funciones de render Streamlit que NO pertenecen al cerebro:
  - disclaimer_legal(): aviso fijo de orientacion informativa.
    Se muestra UNA sola vez en el area principal, nunca dentro
    del loop de mensajes y nunca pasa al TTS/agente de voz.

Regla de oro: este modulo NO importa search.py ni router/*.
Solo depende de streamlit.
"""

import streamlit as st


def disclaimer_legal() -> None:
    """Muestra el aviso legal fijo una sola vez en la cabecera del area principal.

    No se lee en voz. No se repite por respuesta.
    Solo se renderiza como elemento de pagina.
    """
    st.caption(
        "⚠️ Esta aplicacion proporciona orientacion informativa basada en el "
        "Reglamento de Transito cargado en el sistema. **No constituye asesoria "
        "juridica profesional** ni reemplaza la consulta con un especialista "
        "para casos concretos."
    )
