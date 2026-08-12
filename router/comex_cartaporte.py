#!/usr/bin/env python3
"""B2.3 — Motor de plantilla Carta Porte 3.1 (Fase 12 COMEX).

Arma un CFDI 4.0 + Complemento Carta Porte 3.1 (autotransporte) a partir de un
dict de operacion, VALIDA cada clave contra los catalogos deterministas
(router/comex_catalogos.py, JAMAS FAISS) y valida el XML final contra el XSD
oficial agregado (xsd/_cfdi40_cartaporte31_agg.xsd) con lxml.

REGLA DURA (evita multa Art.184-A CFF): una clave de catalogo invalida NO se
emite. Si hay >=1 error de catalogo, generar_xml devuelve (None, reporte) con el
detalle; el caller debe corregir antes de timbrar.

Salida pre-timbre: el motor produce el CFDI listo para enviar al PAC (sin el
TimbreFiscalDigital). El Sello/Certificado/NoCertificado provienen del CSD del
cliente y se pasan tal cual en datos["comprobante"]. El PAC agrega el TFD.

API:
    from router.comex_cartaporte import generar_xml
    xml_str, reporte = generar_xml(datos)   # datos: dict (ver ESQUEMA_DATOS)
    if reporte["ok"]:
        open("salida.xml","w").write(xml_str)

Todo $0: solo lee JSON/XSD local + lxml. AISLADO del dominio vial.
"""
from __future__ import annotations
import os
import json
import re
from typing import Optional

import lxml.etree as ET

from router.comex_catalogos import CATALOGOS

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
XSD_AGG = os.path.join(ROOT, "xsd", "_cfdi40_cartaporte31_agg.xsd")
MAPA_CAMPOS = os.path.join(ROOT, "data", "comex", "cartaporte31_campos.json")

NS = {
    "cfdi": "http://www.sat.gob.mx/cfd/4",
    "cartaporte31": "http://www.sat.gob.mx/CartaPorte31",
    "tfd": "http://www.sat.gob.mx/TimbreFiscalDigital",
    "xsi": "http://www.w3.org/2001/XMLSchema-instance",
}

# Orden de elementos hijo por nodo (xs:sequence del XSD oficial). EL ORDEN IMPORTA:
# la validacion es estricta. Extraido de xsd/CartaPorte31.xsd.
ORDEN_HIJOS = {
    "CartaPorte": ["RegimenesAduaneros", "Ubicaciones", "Mercancias", "FiguraTransporte"],
    "RegimenesAduaneros": ["RegimenAduaneroCCP"],
    "Ubicaciones": ["Ubicacion"],
    "Ubicacion": ["Domicilio"],
    "Mercancias": ["Mercancia", "Autotransporte", "TransporteMaritimo",
                   "TransporteAereo", "TransporteFerroviario"],
    "Mercancia": ["DocumentacionAduanera", "GuiasIdentificacion",
                  "CantidadTransporta", "DetalleMercancia"],
    "Autotransporte": ["IdentificacionVehicular", "Seguros", "Remolques"],
    "Remolques": ["Remolque"],
    "FiguraTransporte": ["TiposFigura"],
    "TiposFigura": ["PartesTransporte", "Domicilio"],
}

_UUID_RE = re.compile(r"^[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-"
                      r"[a-fA-F0-9]{4}-[a-fA-F0-9]{12}$")
_IDCCP_RE = re.compile(r"^[C]{3}[a-fA-F0-9]{5}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-"
                       r"[a-fA-F0-9]{4}-[a-fA-F0-9]{12}$")

# c_ClaveUnidad (catCFDI ~2400 claves) YA extraido a JSON
# (c_claveunidad_cfdi40__c_claveunidad.json, 2418 claves) -> se valida en firme.
# El mecanismo _SIN_CATALOGO_JSON se conserva vacio por si reaparece un hueco de catalogo:
# si algun c_XXX no tiene JSON, agregarlo aqui degrada su validacion a advertencia
# (en vez de vetar la emision por un catalogo que no podemos verificar).
_SIN_CATALOGO_JSON: set[str] = set()


def _cargar_mapa_catalogos() -> dict[tuple[str, str], set[str]]:
    """(nodo_local, atributo) -> {catalogo_clave, ...} desde cartaporte31_campos.json.

    Un mismo (nodo, attr) puede mapear a varios catalogos segun contexto (ej.
    Contenedor@TipoContenedor: maritimo vs ferroviario). Validamos como OK si la
    clave existe en CUALQUIERA de ellos (evita falsos negativos entre contextos).
    """
    with open(MAPA_CAMPOS, encoding="utf-8") as f:
        d = json.load(f)
    mapa: dict[tuple[str, str], set[str]] = {}
    for n in d.get("nodos", []):
        nodo = n.get("nodo")
        for a in n.get("atributos", []):
            mc = a.get("mapeo_catalogo")
            if mc:
                mapa.setdefault((nodo, a["atributo"]), set()).add(mc["catalogo_clave"])
    return mapa


_MAPA_CAT = _cargar_mapa_catalogos()


class _Reporte:
    def __init__(self):
        self.validaciones: list[dict] = []
        self.errores_catalogo: list[str] = []
        self.errores_xsd: list[str] = []
        self.errores_estructura: list[str] = []
        self.advertencias: list[str] = []

    def dict(self) -> dict:
        ok = not (self.errores_catalogo or self.errores_xsd or self.errores_estructura)
        return {
            "ok": ok,
            "n_validaciones": len(self.validaciones),
            "n_validas": sum(1 for v in self.validaciones if v["ok"]),
            "errores_catalogo": self.errores_catalogo,
            "errores_estructura": self.errores_estructura,
            "errores_xsd": self.errores_xsd,
            "advertencias": self.advertencias,
            "validaciones": self.validaciones,
        }


def _val_cat(rep: _Reporte, nodo: str, attr: str, valor: str, ruta: str) -> None:
    """Valida un atributo contra su(s) catalogo(s). Acumula trazabilidad."""
    cats = _MAPA_CAT.get((nodo, attr))
    if not cats:
        return  # atributo sin catalogo (texto/decimal/fecha) -> no aplica
    # hueco conocido: sin JSON -> advertencia, no veto
    if cats & _SIN_CATALOGO_JSON and not (cats - _SIN_CATALOGO_JSON):
        rep.advertencias.append(
            f"{ruta}@{attr}='{valor}': catalogo {sorted(cats)[0]} sin JSON extraido "
            f"(hueco B2.1) -> NO validado deterministicamente")
        return
    ok_any = False
    motivo_final = ""
    desc = None
    for cat in cats:
        if cat in _SIN_CATALOGO_JSON:
            continue
        ok, motivo = CATALOGOS.validar(cat, valor)
        if ok:
            ok_any = True
            desc = CATALOGOS.descripcion(cat, valor)
            motivo_final = f"ok ({cat})"
            break
        motivo_final = motivo
    rep.validaciones.append({
        "ruta": ruta, "atributo": attr, "valor": valor,
        "catalogo": sorted(cats), "ok": ok_any,
        "motivo": motivo_final, "descripcion": desc,
    })
    if not ok_any:
        rep.errores_catalogo.append(f"{ruta}@{attr}='{valor}': {motivo_final}")


def _set_attrs(el, nodo: str, attrs: dict, rep: _Reporte, ruta: str) -> None:
    """Fija atributos en el elemento y valida los que tienen catalogo."""
    for k, v in attrs.items():
        if v is None:
            continue
        v = str(v)
        el.set(k, v)
        _val_cat(rep, nodo, k, v, ruta)


def _E(parent, prefijo: str, nombre: str):
    return ET.SubElement(parent, f"{{{NS[prefijo]}}}{nombre}")


def _cp_colonia(rep: _Reporte, dom: dict, ruta: str) -> None:
    """Validacion cruzada CP<->Colonia para domicilios nacionales (Pais=MEX)."""
    if dom.get("Pais") != "MEX":
        return
    cp = dom.get("CodigoPostal")
    col = dom.get("Colonia")
    if not (cp and col):
        return
    ok, motivo = CATALOGOS.validar_cp_colonia(cp, col)
    if ok:
        return
    # colonia existe pero no pertenece al CP = error duro (definitivamente mal).
    # colonia no existe en catalogo = advertencia (catalogo puede estar incompleto).
    if "no pertenece" in motivo:
        rep.errores_catalogo.append(f"{ruta} CP/Colonia: {motivo}")
    else:
        rep.advertencias.append(f"{ruta} CP/Colonia: {motivo}")


def _build_domicilio(parent, prefijo: str, dom: dict, rep: _Reporte, ruta: str):
    el = _E(parent, prefijo, "Domicilio")
    _set_attrs(el, "Domicilio", dom, rep, f"{ruta}/Domicilio")
    _cp_colonia(rep, dom, f"{ruta}/Domicilio")
    return el


def _build_carta_porte(comp, cp: dict, rep: _Reporte):
    complemento = _E(comp, "cfdi", "Complemento")
    cpel = _E(complemento, "cartaporte31", "CartaPorte")
    # atributos del nodo raiz del complemento
    attrs_cp = {k: v for k, v in cp.items() if not isinstance(v, (dict, list))}
    if "Version" not in attrs_cp:
        attrs_cp = {"Version": "3.1", **attrs_cp}
    # validaciones de formato duras
    idccp = attrs_cp.get("IdCCP", "")
    if not _IDCCP_RE.match(idccp):
        rep.errores_estructura.append(
            f"IdCCP='{idccp}' no cumple patron CCC[5hex]-[4hex]-[4hex]-[4hex]-[12hex]")
    if attrs_cp.get("TranspInternac") not in ("Sí", "No"):
        rep.errores_estructura.append(
            f"TranspInternac='{attrs_cp.get('TranspInternac')}' debe ser 'Sí' o 'No'")
    _set_attrs(cpel, "CartaPorte", attrs_cp, rep, "CartaPorte")

    # --- RegimenesAduaneros (condicional) ---
    regs = cp.get("regimenes_aduaneros") or []
    if regs:
        ra = _E(cpel, "cartaporte31", "RegimenesAduaneros")
        for r in regs:
            e = _E(ra, "cartaporte31", "RegimenAduaneroCCP")
            _set_attrs(e, "RegimenAduaneroCCP", {"RegimenAduanero": r}, rep,
                       "CartaPorte/RegimenesAduaneros/RegimenAduaneroCCP")

    # --- Ubicaciones (requerido) ---
    ubs = cp.get("ubicaciones") or []
    if not ubs:
        rep.errores_estructura.append("CartaPorte sin Ubicaciones (requerido)")
    ubsel = _E(cpel, "cartaporte31", "Ubicaciones")
    for i, u in enumerate(ubs):
        dom = u.get("domicilio")
        uattrs = {k: v for k, v in u.items() if k != "domicilio"}
        uel = _E(ubsel, "cartaporte31", "Ubicacion")
        ruta = f"CartaPorte/Ubicaciones/Ubicacion[{i}]"
        _set_attrs(uel, "Ubicacion", uattrs, rep, ruta)
        if dom:
            _build_domicilio(uel, "cartaporte31", dom, rep, ruta)

    # --- Mercancias (requerido) ---
    merc = cp.get("mercancias") or {}
    mel = _E(cpel, "cartaporte31", "Mercancias")
    mattrs = {k: v for k, v in merc.items()
              if k not in ("mercancia", "autotransporte")}
    _set_attrs(mel, "Mercancias", mattrs, rep, "CartaPorte/Mercancias")
    for i, m in enumerate(merc.get("mercancia") or []):
        ruta = f"CartaPorte/Mercancias/Mercancia[{i}]"
        mattrs_i = {k: v for k, v in m.items()
                    if k not in ("documentacion_aduanera", "cantidad_transporta",
                                 "detalle_mercancia", "guias_identificacion")}
        me = _E(mel, "cartaporte31", "Mercancia")
        _set_attrs(me, "Mercancia", mattrs_i, rep, ruta)
        # orden hijos Mercancia: DocumentacionAduanera, Guias, CantidadTransporta, Detalle
        for da in m.get("documentacion_aduanera") or []:
            e = _E(me, "cartaporte31", "DocumentacionAduanera")
            _set_attrs(e, "DocumentacionAduanera", da, rep, f"{ruta}/DocumentacionAduanera")
        for ct in m.get("cantidad_transporta") or []:
            e = _E(me, "cartaporte31", "CantidadTransporta")
            _set_attrs(e, "CantidadTransporta", ct, rep, f"{ruta}/CantidadTransporta")
        dm = m.get("detalle_mercancia")
        if dm:
            e = _E(me, "cartaporte31", "DetalleMercancia")
            _set_attrs(e, "DetalleMercancia", dm, rep, f"{ruta}/DetalleMercancia")

    # --- Autotransporte (dentro de Mercancias, despues de todas las Mercancia) ---
    auto = merc.get("autotransporte")
    if auto:
        ael = _E(mel, "cartaporte31", "Autotransporte")
        aattrs = {k: v for k, v in auto.items()
                  if k not in ("identificacion_vehicular", "seguros", "remolques")}
        _set_attrs(ael, "Autotransporte", aattrs, rep, "CartaPorte/Mercancias/Autotransporte")
        iv = auto.get("identificacion_vehicular")
        if iv:
            e = _E(ael, "cartaporte31", "IdentificacionVehicular")
            _set_attrs(e, "IdentificacionVehicular", iv, rep,
                       "CartaPorte/Mercancias/Autotransporte/IdentificacionVehicular")
        seg = auto.get("seguros")
        if seg:
            e = _E(ael, "cartaporte31", "Seguros")
            _set_attrs(e, "Seguros", seg, rep,
                       "CartaPorte/Mercancias/Autotransporte/Seguros")
        rem = auto.get("remolques") or []
        if rem:
            rems = _E(ael, "cartaporte31", "Remolques")
            for r in rem:
                e = _E(rems, "cartaporte31", "Remolque")
                _set_attrs(e, "Remolque", r, rep,
                           "CartaPorte/Mercancias/Autotransporte/Remolques/Remolque")

    # --- FiguraTransporte (opcional pero casi siempre presente) ---
    figs = cp.get("figura_transporte") or []
    if figs:
        ftel = _E(cpel, "cartaporte31", "FiguraTransporte")
        for i, tf in enumerate(figs):
            ruta = f"CartaPorte/FiguraTransporte/TiposFigura[{i}]"
            tfattrs = {k: v for k, v in tf.items()
                       if k not in ("domicilio", "partes_transporte")}
            tfe = _E(ftel, "cartaporte31", "TiposFigura")
            _set_attrs(tfe, "TiposFigura", tfattrs, rep, ruta)
            # orden hijos TiposFigura: PartesTransporte, Domicilio
            for pt in tf.get("partes_transporte") or []:
                e = _E(tfe, "cartaporte31", "PartesTransporte")
                _set_attrs(e, "PartesTransporte", pt, rep, f"{ruta}/PartesTransporte")
            dom = tf.get("domicilio")
            if dom:
                _build_domicilio(tfe, "cartaporte31", dom, rep, ruta)


def generar_xml(datos: dict, validar_xsd: bool = True) -> tuple[Optional[str], dict]:
    """Genera el CFDI 4.0 + Complemento Carta Porte 3.1 (pre-timbre).

    Devuelve (xml_str, reporte). Si hay errores de catalogo o estructura,
    xml_str = None (REGLA DURA: no emitir claves invalidas). El reporte incluye
    la trazabilidad completa {ruta, atributo, valor, catalogo, ok, motivo, descripcion}.
    """
    rep = _Reporte()

    comp_attrs = dict(datos.get("comprobante") or {})
    comp_attrs.setdefault("Version", "4.0")

    comp = ET.Element(f"{{{NS['cfdi']}}}Comprobante", nsmap={
        "cfdi": NS["cfdi"], "cartaporte31": NS["cartaporte31"], "xsi": NS["xsi"]})
    comp.set(f"{{{NS['xsi']}}}schemaLocation",
             "http://www.sat.gob.mx/cfd/4 "
             "http://www.sat.gob.mx/sitio_internet/cfd/4/cfdv40.xsd "
             "http://www.sat.gob.mx/CartaPorte31 "
             "http://www.sat.gob.mx/sitio_internet/cfd/CartaPorte/CartaPorte31.xsd")
    for k, v in comp_attrs.items():
        if v is not None:
            comp.set(k, str(v))

    # Emisor / Receptor (requeridos por cfdv40)
    emi = datos.get("emisor") or {}
    e = _E(comp, "cfdi", "Emisor")
    for k, v in emi.items():
        if v is not None:
            e.set(k, str(v))
    rec = datos.get("receptor") or {}
    r = _E(comp, "cfdi", "Receptor")
    for k, v in rec.items():
        if v is not None:
            r.set(k, str(v))

    # Conceptos (requerido por cfdv40)
    conceptos = datos.get("conceptos") or []
    if conceptos:
        cs = _E(comp, "cfdi", "Conceptos")
        for c in conceptos:
            ce = _E(cs, "cfdi", "Concepto")
            for k, v in c.items():
                if v is not None:
                    ce.set(k, str(v))

    # Complemento Carta Porte
    cp = datos.get("carta_porte")
    if not cp:
        rep.errores_estructura.append("datos sin 'carta_porte'")
    else:
        _build_carta_porte(comp, cp, rep)

    resultado = rep.dict()

    # REGLA DURA: si hay errores de catalogo/estructura, NO emitir XML.
    if resultado["errores_catalogo"] or resultado["errores_estructura"]:
        return None, resultado

    xml_bytes = ET.tostring(comp, xml_declaration=True, encoding="utf-8",
                            pretty_print=True)
    xml_str = xml_bytes.decode("utf-8")

    if validar_xsd:
        try:
            schema = ET.XMLSchema(ET.parse(XSD_AGG))
            doc = ET.fromstring(xml_bytes)
            if not schema.validate(doc):
                for err in schema.error_log:
                    rep.errores_xsd.append(err.message)
        except Exception as ex:  # pragma: no cover
            rep.errores_xsd.append(f"error al validar XSD: {ex}")
        resultado = rep.dict()

    if resultado["errores_xsd"]:
        return None, resultado
    return xml_str, resultado


if __name__ == "__main__":
    print("Mapa catalogos:", len(_MAPA_CAT), "pares (nodo,attr)")
    print("XSD agregado:", "OK" if os.path.exists(XSD_AGG) else "FALTA")
