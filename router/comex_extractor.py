#!/usr/bin/env python3
"""B2.4 — Extractor de datos del cliente -> dict de generar_xml().

Toma una ORDEN DE OPERACION del cliente (dict "plano" y humano, tal como sale de
un formato/orden de servicio de la agencia aduanal) y arma el dict ANIDADO que
consume router/comex_cartaporte.generar_xml().

DISENO:
  - Determinista y $0: solo mapea campos y resuelve descripciones->clave contra
    los catalogos JSON (router/comex_catalogos.py). JAMAS LLM/FAISS aqui.
  - Tolerante a que el cliente escriba la DESCRIPCION en vez de la CLAVE del
    catalogo (ej. "Operador" -> TipoFigura "01", "Kilogramo" -> UnidadPeso "KGM").
    Usa CATALOGOS.buscar_por_descripcion() (reverse-lookup EXACTO, no fuzzy).
  - NO inventa claves. Si un valor no resuelve a clave valida, lo deja TAL CUAL y
    el motor B2.3 (generar_xml) lo vetara con su REGLA DURA + reporte. El extractor
    solo TRADUCE lo que puede resolver sin ambiguedad; la validacion dura vive en
    el motor (una sola fuente de verdad, evita doble criterio).
  - Genera IdCCP valido (uuid4 en formato CCC[5hex]-[4hex]-[4hex]-[4hex]-[12hex])
    si la orden no trae uno.

CONTRATO DE ENTRADA (orden del cliente, todo string; claves opcionales marcadas):
    {
      "emisor": {"rfc","nombre","regimen_fiscal","cp_expedicion"},
      "receptor": {"rfc","nombre","cp_domicilio","regimen_fiscal","uso_cfdi"},
      "tipo_comprobante": "T"|"I",              # T=Traslado, I=Ingreso
      "serie","folio","fecha",                  # opcionales (fecha default=now)
      "transporte_internacional": "No"|"Si",
      "total_distancia_km": "120",
      "mercancias": [                            # 1+ mercancias
        {"bienes_transp"|"clave_prodserv": "10101500"|"Animales vivos...",
         "descripcion","cantidad","clave_unidad","peso_kg","material_peligroso"}
      ],
      "peso_bruto_total","unidad_peso",         # unidad_peso: clave o "Kilogramo"
      "origen": {"rfc","fecha_hora","calle","num_ext","colonia","municipio",
                 "estado","pais","cp"},
      "destino": {... + "distancia_km"},
      "autotransporte": {"perm_sct","num_permiso_sct","config_vehicular",
                         "peso_bruto_vehicular","placa","anio_modelo",
                         "aseguradora","poliza","sub_tipo_rem","placa_remolque"},
      "operador": {"rfc","nombre","num_licencia"},
    }

SALIDA: dict listo para generar_xml() (ver tests/harness_comex.py como referencia).

Uso:
    from router.comex_extractor import extraer_datos
    datos, reporte = extraer_datos(orden)
    xml, rep = generar_xml(datos)

Todo $0. AISLADO del dominio vial.
"""
from __future__ import annotations
import uuid
from datetime import datetime
from typing import Optional

from router.comex_catalogos import CATALOGOS


# (campo_orden, catalogo) para traducir descripcion->clave donde el cliente
# suele escribir texto humano. El reverse-lookup es EXACTO (no adivina).
_RESOLVER = {
    "unidad_peso": "c_ClaveUnidadPeso",
    "perm_sct": "c_TipoPermiso",
    "config_vehicular": "c_ConfigAutotransporte",
    "sub_tipo_rem": "c_SubTipoRem",
    "tipo_figura": "c_FiguraTransporte",
    "bienes_transp": "c_ClaveProdServCP",
    "regimen_aduanero": "c_RegimenAduanero",
}


def _gen_idccp() -> str:
    """IdCCP valido: 'CCC' + 5 hex + guiones. Patron del motor B2.3."""
    h = uuid.uuid4().hex
    return f"CCC{h[:5]}-{h[5:9]}-{h[9:13]}-{h[13:17]}-{h[17:29]}"


def _resolver_clave(campo: str, valor, rep: dict) -> Optional[str]:
    """Traduce descripcion->clave si el campo tiene catalogo mapeado.

    Registra la resolucion en rep['resoluciones'] para trazabilidad. Si no
    resuelve (no existe/ambiguo), deja el valor original y anota en rep para que
    el motor B2.3 lo vete con detalle.
    """
    if valor is None:
        return None
    valor = str(valor).strip()
    cat = _RESOLVER.get(campo)
    if not cat:
        return valor
    clave, motivo, candidatas = CATALOGOS.buscar_por_descripcion(cat, valor)
    if clave is not None:
        if motivo != "ya-es-clave":
            rep["resoluciones"].append(
                {"campo": campo, "entrada": valor, "clave": clave, "catalogo": cat})
        return clave
    # no resolvio: dejar original y avisar (el motor lo vetara)
    rep["sin_resolver"].append(
        {"campo": campo, "entrada": valor, "catalogo": cat,
         "motivo": motivo, "candidatas": candidatas})
    return valor


def _dom(d: dict) -> dict:
    """Mapea un domicilio plano al esquema del motor."""
    return {
        "Calle": d.get("calle"),
        "NumeroExterior": d.get("num_ext"),
        "Colonia": d.get("colonia"),
        "Municipio": d.get("municipio"),
        "Estado": d.get("estado"),
        "Pais": d.get("pais", "MEX"),
        "CodigoPostal": d.get("cp"),
    }


def extraer_datos(orden: dict) -> tuple[dict, dict]:
    """Convierte la orden del cliente (plana) en el dict de generar_xml().

    Devuelve (datos, reporte). reporte = {resoluciones, sin_resolver, notas}:
      - resoluciones: descripciones traducidas a clave (trazabilidad).
      - sin_resolver: valores con catalogo que no resolvieron (el motor los vetara).
      - notas: decisiones automaticas (ej. IdCCP generado, fecha default).
    """
    rep = {"resoluciones": [], "sin_resolver": [], "notas": []}

    tipo_comp = str(orden.get("tipo_comprobante", "T")).strip().upper()
    es_traslado = tipo_comp == "T"

    fecha = orden.get("fecha") or datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    if not orden.get("fecha"):
        rep["notas"].append(f"fecha no provista -> default {fecha}")

    emi = orden.get("emisor") or {}
    rec = orden.get("receptor") or {}

    comprobante = {
        "Version": "4.0",
        "Serie": orden.get("serie", "CP"),
        "Folio": str(orden.get("folio", "1")),
        "Fecha": fecha,
        "SubTotal": "0" if es_traslado else str(orden.get("subtotal", "0")),
        "Moneda": "XXX" if es_traslado else orden.get("moneda", "MXN"),
        "Total": "0" if es_traslado else str(orden.get("total", "0")),
        "TipoDeComprobante": tipo_comp,
        "Exportacion": orden.get("exportacion", "01"),
        "LugarExpedicion": emi.get("cp_expedicion") or emi.get("cp"),
        "NoCertificado": orden.get("no_certificado", ""),
        "Certificado": orden.get("certificado", ""),
        "Sello": orden.get("sello", ""),
    }
    if not es_traslado:
        comprobante["FormaPago"] = orden.get("forma_pago", "99")
        comprobante["MetodoPago"] = orden.get("metodo_pago", "PPD")

    emisor = {
        "Rfc": emi.get("rfc"), "Nombre": emi.get("nombre"),
        "RegimenFiscal": emi.get("regimen_fiscal", "601"),
    }
    receptor = {
        "Rfc": rec.get("rfc"), "Nombre": rec.get("nombre"),
        "DomicilioFiscalReceptor": rec.get("cp_domicilio") or rec.get("cp"),
        "RegimenFiscalReceptor": rec.get("regimen_fiscal", "601"),
        "UsoCFDI": rec.get("uso_cfdi", "S01"),
    }

    # Concepto: en traslado va con ValorUnitario/Importe = 0 (regla del motor)
    conceptos = [{
        "ClaveProdServ": orden.get("concepto_clave_prodserv", "78101800"),
        "Cantidad": "1",
        "ClaveUnidad": orden.get("concepto_clave_unidad", "H87"),
        "Unidad": orden.get("concepto_unidad", "Servicio"),
        "Descripcion": orden.get("concepto_descripcion",
                                 "Servicio de transporte de carga"),
        "ValorUnitario": "0" if es_traslado else str(orden.get("valor_unitario", "0")),
        "Importe": "0" if es_traslado else str(orden.get("importe", "0")),
        "ObjetoImp": orden.get("objeto_imp", "01"),
    }]

    # --- mercancias ---
    merc_in = orden.get("mercancias") or []
    mercancia = []
    for m in merc_in:
        bienes = _resolver_clave("bienes_transp",
                                 m.get("bienes_transp") or m.get("clave_prodserv"), rep)
        mercancia.append({
            "BienesTransp": bienes,
            "Descripcion": m.get("descripcion"),
            "Cantidad": str(m.get("cantidad", "1")),
            "ClaveUnidad": m.get("clave_unidad", "H87"),
            "MaterialPeligroso": m.get("material_peligroso", "No"),
            "PesoEnKg": str(m.get("peso_kg", "0")),
            "cantidad_transporta": [{
                "Cantidad": str(m.get("cantidad", "1")),
                "IDOrigen": "OR000001", "IDDestino": "DE000001",
            }],
        })

    auto_in = orden.get("autotransporte") or {}
    autotransporte = {
        "PermSCT": _resolver_clave("perm_sct", auto_in.get("perm_sct"), rep),
        "NumPermisoSCT": auto_in.get("num_permiso_sct"),
        "identificacion_vehicular": {
            "ConfigVehicular": _resolver_clave(
                "config_vehicular", auto_in.get("config_vehicular"), rep),
            "PesoBrutoVehicular": str(auto_in.get("peso_bruto_vehicular", "0")),
            "PlacaVM": auto_in.get("placa"),
            "AnioModeloVM": str(auto_in.get("anio_modelo", "")),
        },
        "seguros": {
            "AseguraRespCivil": auto_in.get("aseguradora"),
            "PolizaRespCivil": auto_in.get("poliza"),
        },
    }
    if auto_in.get("sub_tipo_rem"):
        autotransporte["remolques"] = [{
            "SubTipoRem": _resolver_clave("sub_tipo_rem", auto_in.get("sub_tipo_rem"), rep),
            "Placa": auto_in.get("placa_remolque"),
        }]

    mercancias = {
        "PesoBrutoTotal": str(orden.get("peso_bruto_total", "0")),
        "UnidadPeso": _resolver_clave("unidad_peso", orden.get("unidad_peso", "KGM"), rep),
        "NumTotalMercancias": str(len(mercancia)),
        "mercancia": mercancia,
        "autotransporte": autotransporte,
    }

    # --- ubicaciones ---
    ori = orden.get("origen") or {}
    des = orden.get("destino") or {}
    ubicaciones = [
        {
            "TipoUbicacion": "Origen", "IDUbicacion": "OR000001",
            "RFCRemitenteDestinatario": ori.get("rfc") or emi.get("rfc"),
            "FechaHoraSalidaLlegada": ori.get("fecha_hora") or fecha,
            "domicilio": _dom(ori),
        },
        {
            "TipoUbicacion": "Destino", "IDUbicacion": "DE000001",
            "RFCRemitenteDestinatario": des.get("rfc") or rec.get("rfc"),
            "FechaHoraSalidaLlegada": des.get("fecha_hora") or fecha,
            "DistanciaRecorrida": str(des.get("distancia_km")
                                      or orden.get("total_distancia_km", "0")),
            "domicilio": _dom(des),
        },
    ]

    # --- figura transporte (operador) ---
    op = orden.get("operador") or {}
    figura_transporte = [{
        "TipoFigura": _resolver_clave("tipo_figura", op.get("tipo_figura", "01"), rep),
        "RFCFigura": op.get("rfc"),
        "NombreFigura": op.get("nombre"),
        "NumLicencia": op.get("num_licencia"),
    }]

    idccp = orden.get("id_ccp")
    if not idccp:
        idccp = _gen_idccp()
        rep["notas"].append(f"IdCCP no provisto -> generado {idccp}")

    transp_int = str(orden.get("transporte_internacional", "No")).strip()
    if transp_int.lower() in ("no", "n", "false"):
        transp_int = "No"
    elif transp_int.lower() in ("si", "sí", "s", "true", "yes"):
        transp_int = "Sí"

    carta_porte = {
        "Version": "3.1",
        "IdCCP": idccp,
        "TranspInternac": transp_int,
        "TotalDistRec": str(orden.get("total_distancia_km", "0")),
        "ubicaciones": ubicaciones,
        "mercancias": mercancias,
        "figura_transporte": figura_transporte,
    }

    # regimenes aduaneros (solo internacional)
    regs = orden.get("regimenes_aduaneros") or []
    if regs:
        carta_porte["regimenes_aduaneros"] = [
            _resolver_clave("regimen_aduanero", r, rep) for r in regs]

    datos = {
        "comprobante": comprobante,
        "emisor": emisor,
        "receptor": receptor,
        "conceptos": conceptos,
        "carta_porte": carta_porte,
    }
    return datos, rep


if __name__ == "__main__":
    # smoke: orden minima con DESCRIPCIONES humanas -> debe resolver a claves
    demo = {
        "emisor": {"rfc": "EKU9003173C9", "nombre": "ESCUELA KEMPER URGATE",
                   "cp_expedicion": "45110"},
        "receptor": {"rfc": "URE180429TM6", "nombre": "UNIVERSIDAD ROBOTICA ESPANOLA",
                     "cp_domicilio": "45110"},
        "tipo_comprobante": "T",
        "transporte_internacional": "No",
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
    datos, rep = extraer_datos(demo)
    print("resoluciones:", rep["resoluciones"])
    print("sin_resolver:", rep["sin_resolver"])
    print("notas:", rep["notas"])
    print("IdCCP:", datos["carta_porte"]["IdCCP"])
