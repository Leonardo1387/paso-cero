#!/usr/bin/env python3
"""B2.1 — Mapa de campos del Complemento Carta Porte 3.1.

Recorre el XSD OFICIAL (xsd/CartaPorte31.xsd) y produce, para cada nodo y atributo
del complemento, un registro estructurado con:
  - ruta jerarquica (ej. CartaPorte/Ubicaciones/Ubicacion/Domicilio)
  - nombre del atributo
  - use: required | optional | conditional(minOccurs=0 en nodo)
  - tipo XSD base y facetas (length/pattern/min/max/enumeraciones)
  - catalogo determinista mapeado: si el tipo es catCartaPorte:c_XXX o catCFDI:c_XXX,
    resuelve a que JSON de data/comex/catalogos/ corresponde (lookup exacto).

Salida: data/comex/cartaporte31_campos.json
Idempotente, $0 (solo lee archivos locales). NO toca FAISS ni el sistema vial.
"""
import os, re, json, glob
from lxml import etree

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
XSD = os.path.join(ROOT, "xsd", "CartaPorte31.xsd")
CATDIR = os.path.join(ROOT, "data", "comex", "catalogos")
OUT = os.path.join(ROOT, "data", "comex", "cartaporte31_campos.json")

XS = "http://www.w3.org/2001/XMLSchema"
NS = {"xs": XS}


def qn(tag):
    return f"{{{XS}}}{tag}"


# ---- indexar catalogos JSON disponibles para mapear c_XXX -> archivo ----
def index_catalogos():
    idx = {}
    for p in glob.glob(os.path.join(CATDIR, "*.json")):
        base = os.path.basename(p)
        # nombres tipo catalogoscartaporte31__c_claveprodservcp.json
        m = re.search(r"__(c_[a-z0-9]+)\.json$", base, re.I)
        if m:
            idx[m.group(1).lower()] = base
    return idx


CAT_IDX = index_catalogos()


def map_catalog(type_str):
    """De un tipo XSD 'catCartaPorte:c_ClaveProdServCP' -> archivo JSON local o None."""
    if not type_str or ":" not in type_str:
        return None
    local = type_str.split(":")[-1]  # c_ClaveProdServCP
    if not local.lower().startswith("c_"):
        return None
    key = local.lower()
    return {
        "catalogo_tipo_xsd": type_str,
        "catalogo_clave": local,
        "catalogo_json": CAT_IDX.get(key),  # puede ser None si el catalogo no se extrajo
        "determinista": True,
    }


def simple_type_facets(node):
    """Extrae facetas de un xs:simpleType inline (restriction)."""
    out = {}
    r = node.find(qn("restriction"))
    if r is None:
        return out
    base = r.get("base")
    if base:
        out["base"] = base
    for fac in r:
        tag = etree.QName(fac).localname
        val = fac.get("value")
        if tag == "enumeration":
            out.setdefault("enumeraciones", []).append(val)
        elif tag in ("length", "minLength", "maxLength", "pattern",
                     "minInclusive", "maxInclusive", "fractionDigits",
                     "totalDigits", "whiteSpace", "minExclusive", "maxExclusive"):
            out[tag] = val
    # truncar enumeraciones largas para no inflar el JSON
    if "enumeraciones" in out and len(out["enumeraciones"]) > 40:
        n = len(out["enumeraciones"])
        out["enumeraciones"] = out["enumeraciones"][:40]
        out["enumeraciones_truncadas"] = f"mostrando 40 de {n}"
    return out


def parse_attribute(attr):
    name = attr.get("name")
    use = attr.get("use", "optional")
    typ = attr.get("type")
    rec = {"atributo": name, "use": use}
    if typ:
        rec["tipo"] = typ
        cat = map_catalog(typ)
        if cat:
            rec["mapeo_catalogo"] = cat
    else:
        st = attr.find(qn("simpleType"))
        if st is not None:
            rec["facetas"] = simple_type_facets(st)
    doc = attr.find(qn("annotation/") + qn("documentation")) if False else None
    ann = attr.find(qn("annotation"))
    if ann is not None:
        d = ann.find(qn("documentation"))
        if d is not None and d.text:
            rec["doc"] = " ".join(d.text.split())[:240]
    return rec


records = []


def walk_element(el, path):
    name = el.get("name")
    if not name:
        return
    cur = f"{path}/{name}" if path else name
    minocc = el.get("minOccurs")
    maxocc = el.get("maxOccurs")
    node_rec = {
        "tipo_registro": "nodo",
        "ruta": cur,
        "nodo": name,
        "obligatorio_nodo": (minocc != "0"),
        "minOccurs": minocc if minocc is not None else "1",
        "maxOccurs": maxocc if maxocc is not None else "1",
        "atributos": [],
    }
    ann = el.find(qn("annotation"))
    if ann is not None:
        d = ann.find(qn("documentation"))
        if d is not None and d.text:
            node_rec["doc"] = " ".join(d.text.split())[:240]

    ct = el.find(qn("complexType"))
    if ct is not None:
        # atributos directos
        for attr in ct.findall(qn("attribute")):
            node_rec["atributos"].append(parse_attribute(attr))
        # secuencias con hijos
        records.append(node_rec)
        for seq in ct.iter(qn("sequence")):
            for child in seq.findall(qn("element")):
                walk_element(child, cur)
        for cho in ct.iter(qn("choice")):
            for child in cho.findall(qn("element")):
                walk_element(child, cur)
    else:
        records.append(node_rec)


def main():
    tree = etree.parse(XSD)
    root = tree.getroot()
    # el nodo raiz del complemento es xs:element name="CartaPorte"
    for el in root.findall(qn("element")):
        if el.get("name") == "CartaPorte":
            walk_element(el, "")
            break

    # resumen de cobertura de catalogos
    mapped, unmapped_cat = [], []
    for r in records:
        for a in r.get("atributos", []):
            mc = a.get("mapeo_catalogo")
            if mc:
                entry = f"{r['ruta']}@{a['atributo']} -> {mc['catalogo_clave']}"
                if mc["catalogo_json"]:
                    mapped.append(entry)
                else:
                    unmapped_cat.append(entry + " (SIN JSON extraido)")

    out = {
        "meta": {
            "fuente_xsd": "xsd/CartaPorte31.xsd (oficial SAT, offline)",
            "namespace": "http://www.sat.gob.mx/CartaPorte31",
            "version_complemento": "3.1",
            "n_nodos": len(records),
            "n_atributos": sum(len(r.get("atributos", [])) for r in records),
            "n_atributos_con_catalogo": len(mapped) + len(unmapped_cat),
            "n_catalogos_resueltos_a_json": len(mapped),
            "n_catalogos_sin_json": len(unmapped_cat),
            "regla": "Todo atributo con tipo c_XXX = lookup determinista, JAMAS FAISS.",
        },
        "catalogos_sin_json_extraido": sorted(set(unmapped_cat)),
        "nodos": records,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("OK ->", OUT)
    print(f"  nodos={out['meta']['n_nodos']} atributos={out['meta']['n_atributos']}")
    print(f"  atributos con catalogo={out['meta']['n_atributos_con_catalogo']} "
          f"(resueltos a JSON={out['meta']['n_catalogos_resueltos_a_json']}, "
          f"sin JSON={out['meta']['n_catalogos_sin_json']})")
    if unmapped_cat:
        print("  CATALOGOS referenciados sin JSON extraido:")
        for u in sorted(set(unmapped_cat)):
            print("   -", u)


if __name__ == "__main__":
    main()
