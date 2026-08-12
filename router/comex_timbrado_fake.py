#!/usr/bin/env python3
"""B2.5-timbrado — Timbrado FAKE (simulado) para el MVP de pruebas.

ADVERTENCIA LEGAL: este modulo NO timbra ante el SAT. Inyecta un nodo
TimbreFiscalDigital v1.1 estructuralmente VALIDO contra el XSD oficial, pero
marcado inequivocamente como PRUEBA (RfcProvCertif ficticio + Leyenda explicita).
El CFDI resultante NO TIENE VALIDEZ FISCAL. Es SOLO para demos y pruebas de flujo
en el MVP de Streamlit con documentacion falsa.

En la PLATAFORMA FINAL (PWA) esto se sustituye por la integracion con un PAC real
(Finkok/SW/Facturama) via su API, que devuelve el UUID + SelloSAT reales del SAT.
Ver docs/DECISION_TIMBRADO_MVP_vs_PLATAFORMA.md.

REGLA DURA (no cambia entre fake y real): el timbrado SOLO opera sobre un XML que
el motor B2.3 (router/comex_cartaporte.generar_xml) ya declaro reporte["ok"]==True.
Este modulo NO valida catalogos ni arregla XML invalido; si recibe algo que no
valida contra el XSD, lo reporta y NO emite.

API:
    from router.comex_cartaporte import generar_xml
    from router.comex_timbrado_fake import timbrar_fake

    xml, rep = generar_xml(datos)
    if rep["ok"]:
        xml_timbrado, trep = timbrar_fake(xml)
        if trep["ok"]:
            open("cfdi_timbrado_PRUEBA.xml", "w", encoding="utf-8").write(xml_timbrado)

Todo $0: solo lxml + uuid + hashlib/base64 locales. AISLADO del dominio vial.
"""
from __future__ import annotations
import os
import uuid
import base64
import hashlib
from datetime import datetime
from typing import Optional

import lxml.etree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
XSD_AGG = os.path.join(ROOT, "xsd", "_cfdi40_cartaporte31_agg.xsd")

NS = {
    "cfdi": "http://www.sat.gob.mx/cfd/4",
    "tfd": "http://www.sat.gob.mx/TimbreFiscalDigital",
}

# Marcadores inequivocos de que este timbre es SIMULADO (no del SAT).
RFC_PROV_CERTIF_FAKE = "XXX010101000"   # patron valido [A-Z&Ñ]{3}[0-9]{6}[A-Z0-9]{3}
LEYENDA_PRUEBA = "CFDI DE PRUEBA - TIMBRE SIMULADO - SIN VALIDEZ FISCAL"


def _sello_fake(semilla: str, tam: int = 344) -> str:
    """Genera una cadena base64 deterministica que PARECE un sello (no es real).

    Se deriva de una semilla via SHA-256 repetido; NO es criptografia valida, solo
    llena el atributo con base64 legitimo para que el XSD (minLength>=1) lo acepte.
    """
    raw = b""
    h = semilla.encode("utf-8")
    while len(raw) < tam:
        h = hashlib.sha256(h).digest()
        raw += h
    return base64.b64encode(raw[:tam]).decode("ascii")


def _no_certificado_sat_fake(semilla: str) -> str:
    """20 digitos (patron [0-9]{20} del XSD). Prefijo 000 marca que es de prueba."""
    dig = "".join(c for c in hashlib.sha256(semilla.encode()).hexdigest() if c.isdigit())
    dig = (dig + "0" * 20)[:17]
    return "000" + dig  # 3 + 17 = 20; los '000' iniciales delatan que es simulado


def timbrar_fake(xml_pre_timbre: str,
                 fecha_timbrado: Optional[str] = None,
                 validar_xsd: bool = True) -> tuple[Optional[str], dict]:
    """Inyecta un TimbreFiscalDigital v1.1 SIMULADO en un CFDI pre-timbre.

    Args:
        xml_pre_timbre: XML string producido por generar_xml() (reporte ok).
        fecha_timbrado: ISO 'AAAA-MM-DDTHH:MM:SS'. Default = now (zona local).
        validar_xsd: re-valida el XML timbrado contra el XSD agregado.

    Returns:
        (xml_timbrado, reporte). reporte = {
            "ok": bool, "uuid": str, "es_prueba": True,
            "advertencias": [...], "errores": [...]}
        Si el XML de entrada no valida o el timbrado rompe el XSD, xml=None.
    """
    rep = {
        "ok": False,
        "uuid": None,
        "es_prueba": True,
        "advertencias": [
            "TIMBRE SIMULADO: sin validez fiscal. Sustituir por PAC real en la "
            "plataforma final (ver docs/DECISION_TIMBRADO_MVP_vs_PLATAFORMA.md)."
        ],
        "errores": [],
    }

    # 1) parsear el XML de entrada
    try:
        doc = ET.fromstring(xml_pre_timbre.encode("utf-8"))
    except Exception as ex:
        rep["errores"].append(f"XML de entrada no parseable: {ex}")
        return None, rep

    # 2) REGLA DURA: el pre-timbre DEBE ser valido contra el XSD antes de timbrar
    try:
        schema = ET.XMLSchema(ET.parse(XSD_AGG))
    except Exception as ex:  # pragma: no cover
        rep["errores"].append(f"no se pudo cargar XSD: {ex}")
        return None, rep
    if not schema.validate(doc):
        for err in schema.error_log:
            rep["errores"].append(f"pre-timbre invalido: {err.message}")
        return None, rep

    # 3) evitar doble timbrado
    comp = doc.find(f"{{{NS['cfdi']}}}Complemento")
    if comp is not None and comp.find(f"{{{NS['tfd']}}}TimbreFiscalDigital") is not None:
        rep["errores"].append("el CFDI ya contiene un TimbreFiscalDigital")
        return None, rep

    # 4) construir el TFD simulado
    folio = str(uuid.uuid4())  # UUID v4 real en formato, pero NO emitido por el SAT
    fecha = fecha_timbrado or datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    sello_cfd = doc.get("Sello") or "PLACEHOLDER"
    semilla = f"{folio}|{fecha}|{sello_cfd}"

    if comp is None:
        # El complemento va como ULTIMO hijo del Comprobante (despues de Conceptos).
        comp = ET.SubElement(doc, f"{{{NS['cfdi']}}}Complemento")

    tfd = ET.SubElement(comp, f"{{{NS['tfd']}}}TimbreFiscalDigital")
    tfd.set("Version", "1.1")
    tfd.set("UUID", folio)
    tfd.set("FechaTimbrado", fecha)
    tfd.set("RfcProvCertif", RFC_PROV_CERTIF_FAKE)
    tfd.set("Leyenda", LEYENDA_PRUEBA)
    tfd.set("SelloCFD", _sello_fake(semilla + "|CFD"))
    tfd.set("NoCertificadoSAT", _no_certificado_sat_fake(semilla))
    tfd.set("SelloSAT", _sello_fake(semilla + "|SAT"))

    # 5) re-serializar y re-validar
    xml_bytes = ET.tostring(doc, xml_declaration=True, encoding="utf-8",
                            pretty_print=True)
    xml_str = xml_bytes.decode("utf-8")

    if validar_xsd:
        doc2 = ET.fromstring(xml_bytes)
        if not schema.validate(doc2):
            for err in schema.error_log:
                rep["errores"].append(f"post-timbre invalido: {err.message}")
            return None, rep

    rep["ok"] = True
    rep["uuid"] = folio
    return xml_str, rep


if __name__ == "__main__":
    # smoke: genera un caso valido, lo timbra fake y confirma XSD verde + marcadores
    import sys
    sys.path.insert(0, ROOT)
    from tests.harness_comex import _caso_traslado_nacional  # noqa: E402
    from router.comex_cartaporte import generar_xml           # noqa: E402

    xml, rep = generar_xml(_caso_traslado_nacional())
    assert rep["ok"] and xml is not None, f"pre-timbre no ok: {rep['errores_catalogo']}"
    xt, tr = timbrar_fake(xml)
    print("ok:", tr["ok"], "uuid:", tr["uuid"])
    print("contiene Leyenda de prueba:", LEYENDA_PRUEBA in (xt or ""))
    print("errores:", tr["errores"][:2])
