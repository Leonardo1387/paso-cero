"""
FIX-B limpieza LABORAL (Fase 2) — $0, solo edita metadata.json en disco.
Hace 3 cosas en UN backup:
  A. articulo: re-derivar SOLO del encabezado [Art. N] (fuente autoritativa del chunker).
     NUNCA usar cross-referencias del cuerpo (falso positivo del audit del handoff).
     Preservar NOM_035 / Constitucion / TMEC (formato especial ya correcto).
  B. tipo_documento: LFT/LSS/LIFNVT -> 'ley'.
  C. tags: derivar de tipo_documento corregido.
NO toca faiss_index.bin -> integridad ntotal intacta.
"""
import json, re, shutil
from datetime import datetime

META = '07-index/LABORAL/metadata.json'

PAT_ENC = re.compile(r'\[\s*Art\.\s*([\w\-\.]+?)\s*\]', re.I)

PRESERVAR_ART = {'NOM_035_STPS_2018', 'Constitucion_Art123', 'TMEC_23ESPLaboral'}

FIX_TIPO = {'LFT': 'ley', 'LSS': 'ley', 'LIFNVT': 'ley', 'TMEC_23ESPLaboral': 'tratado'}

TAGS_POR_TIPO = {
    'ley':          ['laboral', 'ley'],
    'reglamento':   ['laboral', 'reglamento'],
    'nom':          ['laboral', 'nom'],
    'tratado':      ['laboral', 'tratado'],
    'constitucion': ['laboral', 'constitucion'],
    'formato':      ['laboral', 'ley'],
    'desconocido':  ['laboral', 'ley'],
}

with open(META) as f:
    meta = json.load(f)

ts = datetime.now().strftime('%Y%m%d_%H%M%S')
bak = f'{META}.bak_fixb_{ts}'
shutil.copy(META, bak)
print(f'Backup: {bak}')

cambios_art = 0
cambios_tipo = 0
cambios_tags = 0

for r in meta:
    doc = r.get('documento', '')

    # --- A. articulo desde encabezado (solo docs no-preservados) ---
    if doc not in PRESERVAR_ART:
        m = PAT_ENC.search(r.get('texto', '')[:120])
        if m:
            nuevo = m.group(1).strip()
            if nuevo != r.get('articulo', ''):
                r['articulo'] = nuevo
                cambios_art += 1
        # sin encabezado -> continuacion de articulo largo: NO tocar (hereda del chunker)

    # --- B. tipo_documento ---
    if doc in FIX_TIPO and r.get('tipo_documento') != FIX_TIPO[doc]:
        r['tipo_documento'] = FIX_TIPO[doc]
        cambios_tipo += 1

    # --- C. tags derivados de tipo corregido ---
    tipo = r.get('tipo_documento', '')
    nuevos_tags = TAGS_POR_TIPO.get(tipo)
    if nuevos_tags and r.get('tags') != nuevos_tags:
        r['tags'] = list(nuevos_tags)
        cambios_tags += 1

with open(META, 'w', encoding='utf-8') as f:
    json.dump(meta, f, ensure_ascii=False, indent=2)

print(f'A. articulo re-derivado (encabezado): {cambios_art}')
print(f'B. tipo_documento corregido:          {cambios_tipo}')
print(f'C. tags corregidos:                   {cambios_tags}')
print(f'Total chunks: {len(meta)}')
print('FIX-B LABORAL escrito. faiss_index.bin NO tocado.')
