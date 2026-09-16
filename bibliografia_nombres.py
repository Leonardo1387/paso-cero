# -*- coding: utf-8 -*-
"""Nombres legales de la bibliografía indexada (feature panel ℹ️).

Traduce los slugs internos de 07-index/*/metadata.json a nombres legales que
un abogado reconoce, y AGREGA grupos masivos (T-MEC, Notas TIGIE, Anexos RGCE,
instructivos Carta Porte, convenios OIT) en una sola entrada con una leyenda
que comunica cobertura completa.

Reglas (en orden):
  1. GRUPOS: regex sobre el slug → etiqueta agregada (suma fragmentos).
  2. NOMBRE_LEGAL: slug exacto → nombre legal (siglas permitidas, es app p/ abogados).
  3. Fallback: slug humanizado (guiones bajos → espacios).
Slugs distintos que mapean al MISMO nombre se fusionan (p.ej. LCE duplicado en COMEX).
"""
import re

# (regex, etiqueta legal agregada, tipo)
GRUPOS = [
    (r"^TMEC_", "T-MEC — todos los capítulos y anexos en español, incluidas cartas laterales MX-US", "tratado"),
    (r"^NotasNacionalesTIGIE_", "Notas Nacionales de la TIGIE — todas las secciones (I a XXI)", "arancel"),
    (r"^Anexo\d+delasRGCE|^Anexo_20_Guia", "Anexos de las RGCE 2026 (todos los publicados, incl. Anexo 20 y guía CFDI)", "anexo"),
    (r"^Instructivo_ComplementoCartaPorte|^Carta_Porte_31|^guia-completo-carta-porte", "Complemento Carta Porte 3.1 — instructivos de llenado (autotransporte, aéreo, marítimo y ferroviario) y guías", "resolucion"),
    (r"^OIT_C\d+", "Convenios de la OIT ratificados por México (C29, C87, C98, C100, C105, C111, C138, C182)", "tratado"),
    (r"^Decreto_IMMEX|^IMMEX$", "Programa IMMEX — decreto y reformas", "decreto"),
]

NOMBRE_LEGAL = {
    # --- LABORAL ---
    "LFT": "Ley Federal del Trabajo (LFT)",
    "LSS": "Ley del Seguro Social (LSS)",
    "LISSSTE": "Ley del ISSSTE",
    "LFTSE": "Ley Federal de los Trabajadores al Servicio del Estado (Apartado B, Art. 123)",
    "LIFNVT": "Ley del INFONAVIT",
    "LFPED": "Ley Federal para Prevenir y Eliminar la Discriminación (LFPED)",
    "NOM_035_STPS_2018": "NOM-035-STPS-2018 (factores de riesgo psicosocial)",
    "LFPDPPP": "Ley Federal de Protección de Datos Personales en Posesión de los Particulares",
    "Constitucion_Art123": "Constitución Política — Artículo 123 (Apartados A y B)",
    # --- COMEX / FISCAL ---
    "RMF_2026": "Resolución Miscelánea Fiscal 2026 (RMF)",
    "RMF_2026-DOF-28122025": "Resolución Miscelánea Fiscal 2026 (DOF 28-12-2025)",
    "LFD": "Ley Federal de Derechos (LFD)",
    "Ley_Federal_de_Derechos": "Ley Federal de Derechos (LFD)",
    "RGCE_2026": "Reglas Generales de Comercio Exterior 2026 (RGCE)",
    "CFF": "Código Fiscal de la Federación (CFF)",
    "Codigo_Fiscal_Federacion": "Código Fiscal de la Federación (CFF)",
    "Reglamento_CFF": "Reglamento del Código Fiscal de la Federación",
    "Ley_Aduanera": "Ley Aduanera",
    "Reglamento_Ley_Aduanera": "Reglamento de la Ley Aduanera",
    "LIVA": "Ley del Impuesto al Valor Agregado (LIVA)",
    "Ley_IVA": "Ley del Impuesto al Valor Agregado (LIVA)",
    "Reglamento_LIVA": "Reglamento de la Ley del IVA",
    "LIEPS": "Ley del Impuesto Especial sobre Producción y Servicios (LIEPS)",
    "Ley_IEPS": "Ley del Impuesto Especial sobre Producción y Servicios (LIEPS)",
    "Reglamento_LIEPS": "Reglamento de la Ley del IEPS",
    "Ley_Comercio_Exterior": "Ley de Comercio Exterior (LCE)",
    "LCE": "Ley de Comercio Exterior (LCE)",
    "DOF_LIGIE": "Ley de los Impuestos Generales de Importación y Exportación (LIGIE) — DOF",
    "REGLASCOMPLEMENTARIAS-LIGIE_20240228-20240228": "Reglas Complementarias para la aplicación de la LIGIE",
    "REGLASGENERALES-FEB24-LIGIE_20240228-20240228": "Reglas Generales LIGIE (feb-2024)",
    "Ley_ISR": "Ley del Impuesto sobre la Renta (LISR)",
    "Reglamento_LISR": "Reglamento de la Ley del ISR",
    "Ley_Antilavado": "Ley Federal para la Prevención e Identificación de Operaciones con Recursos de Procedencia Ilícita (LFPIORPI, 'Antilavado')",
    "Ley_del_SAT": "Ley del Servicio de Administración Tributaria",
    "LCPAF": "Ley de Caminos, Puentes y Autotransporte Federal (LCPAF)",
    # NOMs comerciales (COMEX)
    "NOM_141_SSA1_SCFI_2012": "NOM-141-SSA1/SCFI-2012 (etiquetado de bebidas alcohólicas)",
    "NOM_050_SCFI_2004": "NOM-050-SCFI-2004 (información comercial general)",
    "NOM_051_SCFI_SSA1_2010": "NOM-051-SCFI/SSA1-2010 (etiquetado de alimentos y bebidas)",
    "NOM_004_SCFI_2006": "NOM-004-SCFI-2006 (etiquetado de textiles)",
    "NOM_024_SCFI_2013": "NOM-024-SCFI-2013 (empaques e instructivos de electrónicos)",
    "NOM_015_SCFI_2007": "NOM-015-SCFI-2007 (etiquetado de juguetes)",
    # --- CONSUMIDOR ---
    "CCF": "Código Civil Federal (CCF)",
    "LFPC": "Ley Federal de Protección al Consumidor (LFPC)",
    # --- CORPORATIVO ---
    "Codigo_de_Comercio": "Código de Comercio",
    "Ley_de_Instituciones_de_Credito": "Ley de Instituciones de Crédito (LIC)",
    "Ley_del_Mercado_de_Valores": "Ley del Mercado de Valores (LMV)",
    "Codigo_Federal_de_Procedimientos_Civiles": "Código Federal de Procedimientos Civiles",
    "Ley_Federal_de_Proteccion_a_la_Propiedad_Industrial": "Ley Federal de Protección a la Propiedad Industrial (LFPPI)",
    "Ley_General_de_Titulos_y_Operaciones_de_Credito": "Ley General de Títulos y Operaciones de Crédito (LGTOC)",
    "Ley_de_Concursos_Mercantiles": "Ley de Concursos Mercantiles",
    "Ley_Federal_de_Competencia_Economica": "Ley Federal de Competencia Económica (LFCE)",
    "Ley_General_de_Sociedades_Mercantiles": "Ley General de Sociedades Mercantiles (LGSM)",
    "Ley_de_Inversion_Extranjera": "Ley de Inversión Extranjera (LIE)",
    "Ley_General_de_Sociedades_Cooperativas": "Ley General de Sociedades Cooperativas",
    "Constitucion_Art25_28": "Constitución Política — Artículos 25 y 28 (rectoría económica y competencia)",
    # --- CONSTITUCIÓN / VIALIDAD ---
    "Constitucion_Politica": "Constitución Política de los Estados Unidos Mexicanos (CPEUM)",
    "reglamento-de-transito-en-carreteras-y-puentes-de-jurisdiccion-federal": "Reglamento de Tránsito en Carreteras y Puentes de Jurisdicción Federal",
    "tabulador_servicios_auxiliares": "Tabulador de Servicios Auxiliares de Arrastre y Salvamento",
    "tabulador_servicios_auxiliares_art62": "Tabulador de Servicios Auxiliares — Art. 62",
    "reglamento_sict": "Reglamento de Autotransporte Federal y Servicios Auxiliares (SICT)",
    "reglamento-de-transito-cdmx": "Reglamento de Tránsito de la Ciudad de México",
    "transito_cuernavaca": "Reglamento de Tránsito de Cuernavaca, Morelos",
    "Transito_y_Vialidad_Monterrey": "Reglamento de Tránsito y Vialidad de Monterrey, N.L.",
    "Ley de Movilidad y Transporte del Estado de Jalisco_2": "Ley de Movilidad y Transporte del Estado de Jalisco",
    "RegMovilidadTransporteSeguridadVialGuadalajara": "Reglamento de Movilidad, Transporte y Seguridad Vial de Guadalajara",
    "Gaceta_Vol_XXXII_No_168_Dir_de_Movilidad_Transporte": "Gaceta Municipal Zapopan Vol. XXXII No. 168 — Dirección de Movilidad y Transporte",
    "derechos_ciudadanos": "Carta de Derechos Ciudadanos ante Autoridades de Tránsito",
    "defensa legal para uber": "Material de defensa legal para plataformas (Uber)",
}

# NOMs SCT (B2B carreteras): nombre + materia
_NOMS_SCT = {
    "NOM-012-SCT-2-2017": "NOM-012-SCT-2-2017 (peso y dimensiones del autotransporte federal)",
    "NOM-014-sct-2-2021": "NOM-014-SCT-2-2021 (señalamiento y dispositivos en carreteras federales)",
    "NOM-015-SCT-2-2022": "NOM-015-SCT-2-2022 (transporte de materiales peligrosos — disposiciones generales)",
    "NOM-068-SCT-2-2014": "NOM-068-SCT-2-2014 (condiciones físico-mecánicas de las unidades)",
    "NOM-87-SCT-2-2017": "NOM-087-SCT-2-2017 (tiempo de conducción y pausas del operador)",
}
NOMBRE_LEGAL.update(_NOMS_SCT)


def _etiqueta(slug: str) -> str:
    """Slug → nombre legal. GRUPOS primero, luego mapa exacto, luego humanizado."""
    for patron, label, _tipo in GRUPOS:
        if re.match(patron, slug):
            return label
    if slug in NOMBRE_LEGAL:
        return NOMBRE_LEGAL[slug]
    return slug.replace("_", " ").replace("-", " ").strip() or slug


def renombrar(documentos: list) -> list:
    """Aplica nombres legales y fusiona slugs con la misma etiqueta.

    documentos: [{nombre, tipo, fragmentos, actualizado}, ...] (salida de
    _resumen_bibliografia). Devuelve lista nueva, mismo orden de prioridad
    (más fragmentos primero).
    """
    fusion: dict = {}
    orden: list = []
    for d in documentos:
        label = _etiqueta(str(d["nombre"]))
        if label not in fusion:
            fusion[label] = {
                "nombre": label,
                "tipo": d.get("tipo", ""),
                "fragmentos": 0,
                "actualizado": "",
            }
            orden.append(label)
        f = fusion[label]
        f["fragmentos"] += int(d.get("fragmentos", 0))
        if str(d.get("actualizado", "")) > f["actualizado"]:
            f["actualizado"] = str(d.get("actualizado", ""))
        if d.get("tipo") and not f["tipo"]:
            f["tipo"] = d["tipo"]
    resultado = [fusion[k] for k in orden]
    resultado.sort(key=lambda x: (-x["fragmentos"], x["nombre"]))
    return resultado
