"""FIX-B CORPORATIVO ($0) — limpieza de metadata sobre corpus COMPLETO.

1. Re-deriva articulo SOLO del encabezado [Art. N] inyectado por el chunker
   (NUNCA del cuerpo: las cross-referencias corromperían el campo; regla dura
   LABORAL _15). Chunks de continuación (sin encabezado) se dejan intactos.
2. Corrige tags a ["corporativo","ley"] (el triage del pipeline dejó basura).
3. Corrige tipo_documento por documento (el triage dejó desconocido/reglamento/
   formato/multa).
4. Métrica honesta post-fix: mismatch articulo vs encabezado (<4% objetivo).

Backup obligatorio antes de tocar: metadata.json.bak_fixb_<ts>.
"""
import json, re, shutil
from datetime import datetime

RAMA = "CORPORATIVO"
META_PATH = f"07-index/{RAMA}/metadata.json"

PAT_ENCABEZADO = re.compile(r'\[\s*Art\.\s*([\w\-\.]+?)\s*\]', re.I)

TIPO_POR_DOC = {
    "Codigo_de_Comercio":                            "codigo",
    "Codigo_Federal_de_Procedimientos_Civiles":      "codigo",
    "Ley_de_Concursos_Mercantiles":                  "ley",
    "Ley_Federal_de_Competencia_Economica":          "ley",
    "Ley_Federal_de_Proteccion_a_la_Propiedad_Industrial": "ley",
    "Ley_General_de_Sociedades_Cooperativas":        "ley",
    "Ley_General_de_Sociedades_Mercantiles":         "ley",
    "Ley_General_de_Titulos_y_Operaciones_de_Credito": "ley",
    "Ley_de_Instituciones_de_Credito":               "ley",
    "Ley_de_Inversion_Extranjera":                   "ley",
    "Ley_del_Mercado_de_Valores":                    "ley",
}

with open(META_PATH) as f:
    meta = json.load(f)

ts = datetime.now().strftime("%Y%m%d_%H%M%S")
shutil.copy(META_PATH, META_PATH + f".bak_fixb_{ts}")
print(f"[0] Backup: {META_PATH}.bak_fixb_{ts}")

cambios_art = cambios_tipo = 0
docs_vistos = set()
for r in meta:
    docs_vistos.add(r.get("documento", ""))
    # 1. articulo SOLO por encabezado (primeros 120 chars)
    m = PAT_ENCABEZADO.search(r.get("texto", "")[:120])
    if m:
        nuevo_art = m.group(1).strip()
        if nuevo_art != r.get("articulo", ""):
            r["articulo"] = nuevo_art
            cambios_art += 1
    # 2. tags por rama
    r["tags"] = ["corporativo", "ley"]
    # 3. tipo_documento por doc
    nuevo_tipo = TIPO_POR_DOC.get(r.get("documento", ""))
    if nuevo_tipo and r.get("tipo_documento") != nuevo_tipo:
        r["tipo_documento"] = nuevo_tipo
        cambios_tipo += 1

# Documentos sin mapeo = problema (articulo vacio posible)
sin_tipo = {d for d in docs_vistos if d not in TIPO_POR_DOC}
if sin_tipo:
    print(f"!! DOCS SIN MAPEO DE TIPO: {sorted(sin_tipo)}")

with open(META_PATH, "w", encoding="utf-8") as f:
    json.dump(meta, f, ensure_ascii=False, indent=2)
print(f"[1] FIX-B: articulo corregido en {cambios_art}/{len(meta)} chunks "
      f"(encabezado-presentes que divergían); tipo_documento en {cambios_tipo}")

# --- MÉTRICA HONESTA (mismatch vs encabezado) ---
def norm(a): return str(a).strip().rstrip('.').lower()
con = neq = vacios = 0
for r in meta:
    m = PAT_ENCABEZADO.search(r.get("texto", "")[:120])
    if m:
        con += 1
        if norm(m.group(1)) != norm(r.get("articulo", "")):
            neq += 1
    if not str(r.get("articulo", "")).strip():
        vacios += 1
pct = 100 * neq / con if con else 0.0
print(f"[2] Mismatch honesto (vs encabezado): {neq}/{con} = {pct:.2f}%  (objetivo <4%)")
print(f"[3] Chunks con articulo vacío: {vacios}/{len(meta)}")
print(f"[4] Documentos: {len(docs_vistos)}: {sorted(docs_vistos)}")
