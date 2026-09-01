"""Cross-APPEND Constitución Arts 25-28 a CORPORATIVO ($0, sin re-embeddear).

Patrón LABORAL Constitucion_Art123: los vectores YA existen en
07-index/CONSTITUCION (IndexFlatIP, L2-normalizado, metadata alineada por
posición). Se RECONSTRUYEN los vectores, se re-etiquetan los registros
(ciudad=CORPORATIVO, tags, tipo_documento, documento=Constitucion_Art25_28)
y se APPENDEAN al FAISS CORPORATIVO con backup previo.

Filtro Art 27 (decisión handoff _19 §1.6, verificada $0 esta sesión):
  - Arts 25, 26, 28: TODOS sus chunks.
  - Art 27: SOLO chunks cuyo texto ARRANCA con encabezado '[Art. 27' Y
    contienen vocabulario societario/empresarial (sociedad, mercantil,
    acción/acciones, empresa, banco, institución de crédito). Los otros ~150
    son agro/expropiación/aguas con fuerte duplicación entre fracciones y
    diluirían recall.

Backup obligatorio: faiss_index.bin + metadata.json (.bak_crossconst_<ts>).
GATE: ntotal + nuevos == len(metadata final); abortar si no.
"""
import json, re, shutil
from datetime import datetime
from pathlib import Path
import faiss

RAMA = "CORPORATIVO"
DIR_RAMA = Path(f"07-index/{RAMA}")
DIR_CONST = Path("07-index/CONSTITUCION")

KW_CORP = re.compile(r'sociedad|mercantil|accion|empresa|banco|instituci[oó]n de cr[eé]dito', re.I)

# --- cargar CONSTITUCION ---
idx_const = faiss.read_index(str(DIR_CONST / "faiss_index.bin"))
with open(DIR_CONST / "metadata.json") as f:
    const_meta = json.load(f)
assert idx_const.ntotal == len(const_meta), "CONSTITUCION desalineada"

# --- seleccionar chunks ---
seleccion = []  # (pos, registro)
for pos, r in enumerate(const_meta):
    art = str(r.get("articulo", "")).strip()
    if art in ("25", "26", "28"):
        seleccion.append((pos, r))
    elif art.startswith("27"):
        texto = r.get("texto", "")
        if texto.lstrip().startswith("[Art. 27") and KW_CORP.search(texto):
            seleccion.append((pos, r))

print(f"[1] Selección: {len(seleccion)} chunks "
      f"(25={sum(1 for _,r in seleccion if str(r.get('articulo','')).strip()=='25')}, "
      f"26={sum(1 for _,r in seleccion if str(r.get('articulo','')).strip()=='26')}, "
      f"27={sum(1 for _,r in seleccion if str(r.get('articulo','')).strip().startswith('27'))}, "
      f"28={sum(1 for _,r in seleccion if str(r.get('articulo','')).strip()=='28')})")

# --- reconstruir vectores ---
import numpy as np
posiciones = np.array([p for p, _ in seleccion], dtype=np.int64)
vecs = np.vstack([idx_const.reconstruct(int(p)) for p in posiciones]).astype("float32")

# --- cargar CORPORATIVO ---
idx_corp = faiss.read_index(str(DIR_RAMA / "faiss_index.bin"))
with open(DIR_RAMA / "metadata.json") as f:
    corp_meta = json.load(f)
n_before = idx_corp.ntotal
assert n_before == len(corp_meta), f"CORPORATIVO desalineado: {n_before} != {len(corp_meta)}"

# --- backup ---
ts = datetime.now().strftime("%Y%m%d_%H%M%S")
shutil.copy(DIR_RAMA / "faiss_index.bin", DIR_RAMA / f"faiss_index.bin.bak_crossconst_{ts}")
shutil.copy(DIR_RAMA / "metadata.json", DIR_RAMA / f"metadata.json.bak_crossconst_{ts}")
print(f"[2] Backup: .bak_crossconst_{ts}")

# --- re-etiquetar + APPEND ---
nuevos_regs = []
for (pos, r) in seleccion:
    nr = dict(r)
    nr["ciudad"] = RAMA
    nr["tags"] = ["corporativo", "constitucion"]
    nr["tipo_documento"] = "constitucion"
    nr["documento"] = "Constitucion_Art25_28"
    nuevos_regs.append(nr)

idx_corp.add(vecs)
corp_meta.extend(nuevos_regs)

# GATE
assert idx_corp.ntotal == n_before + len(nuevos_regs), "GATE ntotal falló"
assert idx_corp.ntotal == len(corp_meta), "GATE metadata falló"

faiss.write_index(idx_corp, str(DIR_RAMA / "faiss_index.bin"))
with open(DIR_RAMA / "metadata.json", "w", encoding="utf-8") as f:
    json.dump(corp_meta, f, ensure_ascii=False, indent=2)

# actualizar index_info.json
info_path = DIR_RAMA / "index_info.json"
with open(info_path) as f:
    info = json.load(f)
info["total_vectores"] = idx_corp.ntotal
info["total_documentos"] = len(set(r["documento"] for r in corp_meta))
with open(info_path, "w", encoding="utf-8") as f:
    json.dump(info, f, ensure_ascii=False, indent=2)

print(f"[3] APPEND OK: {n_before} -> {idx_corp.ntotal} vectores "
      f"(+{len(nuevos_regs)} constitucionales); docs={info['total_documentos']}")
