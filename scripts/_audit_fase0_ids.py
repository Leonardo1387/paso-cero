#!/usr/bin/env python3
# FASE 0 - Auditoria estructura de IDs. $0, sin API, sin FAISS build. Solo lee metadata.json (muestreo).
import json, os, re, glob, collections

IDX = os.path.join(os.path.dirname(__file__), "..", "07-index")
IDX = os.path.abspath(IDX)

# ramas a auditar (excluir backups _*)
metas = sorted(glob.glob(os.path.join(IDX, "*", "metadata.json")))
metas = [m for m in metas if "/_" not in m and "/embeddings/" not in m]

def clasifica_id(v):
    if v is None: return "none"
    s = str(v).strip()
    if s == "" or s.lower() in ("none","null"): return "vacio"
    # clave de tesis: contiene "/J." o patrones tipo "1a." "(11a.)" o "P./J."
    if re.search(r"\b\d+a\.|\bJ\.\s*\d|\(\d+a\.\)|Tesis|tesis", s): return "clave_tesis"
    # punteado / jerarquico: 2.5.1  o  PREFIJO-2.5.1
    if re.search(r"\d+\.\d+", s): return "punteado"
    if re.search(r"[A-Za-z]+-\d", s): return "prefijo_guion"  # RGCE-7, IMMEX-s19
    # romano puro
    if re.fullmatch(r"[IVXLCDM]+", s.upper()): return "romano"
    # numeral entero (posible con 'art')
    if re.fullmatch(r"(?i)(art\.?\s*)?\d+(\s*bis|\s*ter)?", s): return "numeral"
    if re.fullmatch(r"\d+", s): return "numeral"
    return "otro:" + s[:30]

def carga(path):
    with open(path) as f:
        return json.load(f)

print("="*70)
print("A) INVENTARIO DE FORMATOS DE ID POR RAMA (muestreo)")
print("="*70)

resumen = {}
for m in metas:
    rama = os.path.basename(os.path.dirname(m))
    try:
        data = carga(m)
    except Exception as e:
        print(f"\n[{rama}] ERROR al leer: {e}")
        continue
    # normalizar a lista de registros
    if isinstance(data, dict):
        forma = "DICT"
        # puede ser {_meta, documentos} o dict de chunks
        if "documentos" in data:
            registros = data["documentos"]
            subforma = "dict{_meta,documentos}"
        else:
            registros = list(data.values())
            subforma = "dict_de_registros"
    elif isinstance(data, list):
        forma = "LIST"; subforma = "list"; registros = data
    else:
        print(f"\n[{rama}] forma inesperada: {type(data)}"); continue

    n = len(registros) if hasattr(registros, "__len__") else "?"
    # campos que aparecen en primer registro
    campos = set()
    tipos_id = collections.Counter()
    ejemplos = {}
    # muestreo: hasta 400 registros repartidos
    if isinstance(registros, list):
        muestra = registros[:400]
    else:
        muestra = list(registros)[:400]
    for r in muestra:
        if not isinstance(r, dict):
            tipos_id["registro_no_dict:"+type(r).__name__]+=1
            continue
        campos.update(r.keys())
        # buscar campo de id: articulo, clave, fraccion, id_legal
        for campo in ("articulo","clave","fraccion","id_legal","numeral","regla"):
            if campo in r and r[campo] not in (None,""):
                t = clasifica_id(r[campo])
                tipos_id[f"{campo}:{t}"]+=1
                key=f"{campo}:{t}"
                if key not in ejemplos:
                    ejemplos[key]=str(r[campo])[:40]
    resumen[rama]={"n":n,"forma":forma,"subforma":subforma}
    print(f"\n[{rama}]  n={n}  forma={forma} ({subforma})")
    print(f"   campos: {sorted(campos)}")
    for k,c in tipos_id.most_common():
        print(f"     {c:>4}  {k:<28} ej: {ejemplos.get(k,'')}")

print("\n"+"="*70)
print("RESUMEN FORMA metadata por rama:")
for r,info in resumen.items():
    print(f"  {r:<32} n={str(info['n']):>6}  {info['forma']} ({info['subforma']})")
