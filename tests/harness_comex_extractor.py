#!/usr/bin/env python3
"""harness_comex_extractor.py — Red de seguridad del extractor B2.4.

Verifica router/comex_extractor.extraer_datos() encadenado con el motor B2.3
generar_xml(), afirmando:
  1. Orden con CLAVES de catalogo -> extractor -> XML valido (XSD verde).
  2. Orden con DESCRIPCIONES humanas ("Operador", "Kilogramo") -> extractor
     resuelve a claves -> XML valido (XSD verde). [valor central de B2.4]
  3. IdCCP se autogenera con formato valido cuando la orden no lo trae.
  4. Un valor sin catalogo (descripcion inexistente) se reporta en sin_resolver
     y el motor lo VETA (REGLA DURA, no emite XML).

Todo $0 (solo JSON/XSD local + lxml). AISLADO del dominio vial.
Uso: python tests/harness_comex_extractor.py    (exit 0 = verde)
"""
from __future__ import annotations
import sys
import os
import re

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from router.comex_extractor import extraer_datos  # noqa: E402
from router.comex_cartaporte import generar_xml    # noqa: E402

_IDCCP_RE = re.compile(r"^[C]{3}[a-fA-F0-9]{5}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-"
                       r"[a-fA-F0-9]{4}-[a-fA-F0-9]{12}$")


def _orden_claves() -> dict:
    """Orden de traslado nacional con CLAVES de catalogo directas."""
    return {
        "emisor": {"rfc": "EKU9003173C9", "nombre": "ESCUELA KEMPER URGATE",
                   "cp_expedicion": "45110"},
        "receptor": {"rfc": "URE180429TM6", "nombre": "UNIVERSIDAD ROBOTICA ESPANOLA",
                     "cp_domicilio": "45110"},
        "tipo_comprobante": "T",
        "transporte_internacional": "No",
        "no_certificado": "30001000000500003416",
        "certificado": "MIIF",
        "sello": "PLACEHOLDER",
        "total_distancia_km": "120",
        "peso_bruto_total": "10.5",
        "unidad_peso": "KGM",
        "mercancias": [{"bienes_transp": "10101500", "descripcion": "Animales vivos",
                        "cantidad": "1", "clave_unidad": "XBX", "peso_kg": "10.5"}],
        "origen": {"rfc": "EKU9003173C9", "calle": "Av Vallarta", "num_ext": "100",
                   "colonia": "0691", "municipio": "039", "estado": "JAL",
                   "pais": "MEX", "cp": "45110"},
        "destino": {"rfc": "URE180429TM6", "calle": "Av Chapultepec", "num_ext": "200",
                    "colonia": "0691", "municipio": "039", "estado": "JAL",
                    "pais": "MEX", "cp": "45110", "distancia_km": "120"},
        "autotransporte": {"perm_sct": "TPAF01", "num_permiso_sct": "0000000000000000",
                           "config_vehicular": "C2", "peso_bruto_vehicular": "12.5",
                           "placa": "ABC1234", "anio_modelo": "2020",
                           "aseguradora": "Qualitas", "poliza": "POL123456",
                           "sub_tipo_rem": "CTR004", "placa_remolque": "REM5678"},
        "operador": {"rfc": "EKU9003173C9", "nombre": "Juan Perez",
                     "num_licencia": "LIC000111"},
    }


def _orden_descripciones() -> dict:
    """Misma orden pero el cliente escribio DESCRIPCIONES en vez de claves."""
    o = _orden_claves()
    # tipo_figura implicito "01" = Operador; probamos el reverse-lookup explicito
    o["operador"]["tipo_figura"] = "Operador"
    return o


def main() -> int:
    fallos = []

    # --- 1) orden con claves -> XML valido ---
    datos, rep = extraer_datos(_orden_claves())
    xml, mrep = generar_xml(datos)
    if not mrep["ok"] or xml is None:
        fallos.append(f"[1] orden(claves) NO genero XML: cat={mrep['errores_catalogo']} "
                      f"estruct={mrep['errores_estructura']} xsd={mrep['errores_xsd'][:2]}")
    else:
        print(f"[1] OK  orden con claves -> XML + XSD verde "
              f"({mrep['n_validas']}/{mrep['n_validaciones']} catalogo)")

    # --- 2) orden con descripciones humanas -> resuelve -> XML valido ---
    datos2, rep2 = extraer_datos(_orden_descripciones())
    resolvio_operador = any(r["campo"] == "tipo_figura" and r["clave"] == "01"
                            for r in rep2["resoluciones"])
    xml2, mrep2 = generar_xml(datos2)
    if not resolvio_operador:
        fallos.append(f"[2] 'Operador' no se resolvio a '01': {rep2['resoluciones']}")
    elif not mrep2["ok"] or xml2 is None:
        fallos.append(f"[2] orden(descripciones) NO genero XML: "
                      f"cat={mrep2['errores_catalogo']} xsd={mrep2['errores_xsd'][:2]}")
    else:
        print("[2] OK  descripcion 'Operador' -> clave '01' -> XML + XSD verde")

    # --- 3) IdCCP autogenerado con formato valido ---
    idccp = datos["carta_porte"]["IdCCP"]
    if not _IDCCP_RE.match(idccp):
        fallos.append(f"[3] IdCCP autogenerado invalido: {idccp}")
    else:
        print(f"[3] OK  IdCCP autogenerado valido ({idccp})")

    # --- 4) descripcion inexistente -> sin_resolver + motor VETA ---
    mala = _orden_claves()
    mala["autotransporte"]["perm_sct"] = "Permiso que no existe"
    datos4, rep4 = extraer_datos(mala)
    veto_extractor = any(s["campo"] == "perm_sct" for s in rep4["sin_resolver"])
    xml4, mrep4 = generar_xml(datos4)
    if not veto_extractor:
        fallos.append(f"[4] perm_sct invalido no reportado en sin_resolver: {rep4['sin_resolver']}")
    elif xml4 is not None or mrep4["ok"]:
        fallos.append("[4] motor SI emitio XML con PermSCT invalido (viola regla dura)")
    else:
        print("[4] OK  descripcion invalida -> sin_resolver + motor veta emision")

    print("-" * 60)
    if fallos:
        print(f"HARNESS COMEX EXTRACTOR: {len(fallos)} FALLO(S)")
        for f in fallos:
            print("  X", f)
        return 1
    print("HARNESS COMEX EXTRACTOR: TODO VERDE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
