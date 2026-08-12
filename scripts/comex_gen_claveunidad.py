#!/usr/bin/env python3
"""Genera catalogos/c_claveunidad_cfdi40__c_claveunidad.json desde el XSD catCFDI
(anexo20_catalogodedatos.txt). Solo codigos (enumeraciones) -> validacion determinista.
Formato compatible con router/comex_catalogos.py (registros[0]=meta, [1]=headers, [2:]=datos).
"""
import re, json, hashlib, os

SRC = "/mnt/c/Users/Admin/Downloads/comex_extra/anexo20_catalogodedatos.txt"
OUT = "/home/leoncio13_/code/paso-cero/data/comex/catalogos/c_claveunidad_cfdi40__c_claveunidad.json"

raw = open(SRC, encoding="utf-8", errors="replace").read()

# aislar el bloque simpleType name="c_ClaveUnidad" ... </xs:simpleType>
m = re.search(r'<xs:simpleType name="c_ClaveUnidad">(.*?)</xs:simpleType>', raw, re.S)
if not m:
    raise SystemExit("No se encontro el simpleType c_ClaveUnidad")
block = m.group(1)
claves = re.findall(r'<xs:enumeration value="([^"]+)"', block)
# de-dup preservando orden
seen = set(); ordenadas = []
for c in claves:
    if c not in seen:
        seen.add(c); ordenadas.append(c)

sha = hashlib.sha256(raw.encode("utf-8")).hexdigest()

registros = [
    # [0] metadata (ignorada por el loader: primer valor no matchea header hint)
    {"Clave unidad": "1.0", "Nombre": ""},
    # [1] headers REALES (primer valor "Clave unidad" -> _HEADER_HINT lo detecta)
    {"Clave unidad": "Clave unidad", "Nombre": "Nombre"},
]
for c in ordenadas:
    registros.append({"Clave unidad": c, "Nombre": ""})

doc = {
    "meta": {
        "fuente": "anexo20_catalogodedatos.txt (XSD catCFDI 4.0, SAT)",
        "sha256": sha,
        "hoja": "c_ClaveUnidad",
        "columnas": ["Clave unidad", "Nombre"],
        "n_registros": len(ordenadas),
        "tipo": "catalogo_determinista",
        "nota": "Solo codigos (enumeraciones XSD); sin descripciones. Valida existe/validar; NO reverse-lookup por descripcion.",
    },
    "registros": registros,
}

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(doc, f, ensure_ascii=False, indent=1)

print("claves unicas:", len(ordenadas))
print("primeras:", ordenadas[:10])
print("KGM in?:", "KGM" in seen, "| H87 in?:", "H87" in seen, "| E48 in?:", "E48" in seen)
print("escrito:", OUT)
