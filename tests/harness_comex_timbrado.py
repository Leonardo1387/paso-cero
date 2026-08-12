#!/usr/bin/env python3
"""harness_comex_timbrado.py — Red de seguridad del timbrado FAKE (MVP).

Verifica router/comex_timbrado_fake.timbrar_fake() encadenado con el motor B2.3,
afirmando:
  1. Un CFDI pre-timbre valido -> timbrar_fake -> XML con TFD y XSD verde.
  2. El TFD lleva marcadores INEQUIVOCOS de PRUEBA (Leyenda + RfcProvCertif ficticio).
  3. El UUID inyectado cumple el patron RFC 4122 (36 chars) del XSD.
  4. Doble timbrado se rechaza (no se timbra dos veces).
  5. REGLA DURA: un XML que NO valida contra el XSD NO se timbra (xml=None).

Todo $0 (solo JSON/XSD local + lxml). AISLADO del dominio vial.
Uso: python tests/harness_comex_timbrado.py     (exit 0 = verde)
"""
from __future__ import annotations
import sys
import os
import re

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from tests.harness_comex import _caso_traslado_nacional      # noqa: E402
from router.comex_cartaporte import generar_xml              # noqa: E402
from router.comex_timbrado_fake import (                     # noqa: E402
    timbrar_fake, LEYENDA_PRUEBA, RFC_PROV_CERTIF_FAKE)

_UUID_RE = re.compile(r"^[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-"
                      r"[a-fA-F0-9]{4}-[a-fA-F0-9]{12}$")


def main() -> int:
    fallos = []

    # pre-timbre valido
    xml, rep = generar_xml(_caso_traslado_nacional())
    if not rep["ok"] or xml is None:
        print("ABORTA: el pre-timbre base no es valido; revisar harness_comex.py")
        return 1

    # --- 1) timbrar_fake -> TFD + XSD verde ---
    xt, tr = timbrar_fake(xml)
    if not tr["ok"] or xt is None:
        fallos.append(f"[1] timbrar_fake NO emitio XML: {tr['errores'][:3]}")
    elif "<tfd:TimbreFiscalDigital" not in xt:
        fallos.append("[1] XML timbrado sin nodo TimbreFiscalDigital")
    else:
        print("[1] OK  pre-timbre valido -> TFD inyectado + XSD verde")

    # --- 2) marcadores de PRUEBA presentes ---
    if xt is None:
        fallos.append("[2] no hay XML para revisar marcadores de prueba")
    elif LEYENDA_PRUEBA not in xt or RFC_PROV_CERTIF_FAKE not in xt:
        fallos.append("[2] faltan marcadores de PRUEBA (Leyenda/RfcProvCertif ficticio)")
    elif not tr.get("es_prueba"):
        fallos.append("[2] reporte no marca es_prueba=True")
    else:
        print("[2] OK  TFD marcado inequivocamente como PRUEBA (sin validez fiscal)")

    # --- 3) UUID valido ---
    if not (tr.get("uuid") and _UUID_RE.match(tr["uuid"])):
        fallos.append(f"[3] UUID invalido: {tr.get('uuid')}")
    else:
        print(f"[3] OK  UUID con formato RFC 4122 ({tr['uuid']})")

    # --- 4) doble timbrado rechazado ---
    if xt is not None:
        xt2, tr2 = timbrar_fake(xt)
        if xt2 is not None or tr2["ok"]:
            fallos.append("[4] doble timbrado SI se permitio (deberia rechazarse)")
        else:
            print("[4] OK  doble timbrado rechazado")

    # --- 5) REGLA DURA: XML invalido no se timbra ---
    xml_malo = "<cfdi:Comprobante xmlns:cfdi='http://www.sat.gob.mx/cfd/4'/>"
    xt5, tr5 = timbrar_fake(xml_malo)
    if xt5 is not None or tr5["ok"]:
        fallos.append("[5] se timbro un XML invalido (viola regla dura)")
    else:
        print("[5] OK  XML invalido NO se timbra (regla dura)")

    print("-" * 60)
    if fallos:
        print(f"HARNESS COMEX TIMBRADO: {len(fallos)} FALLO(S)")
        for f in fallos:
            print("  X", f)
        return 1
    print("HARNESS COMEX TIMBRADO: TODO VERDE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
