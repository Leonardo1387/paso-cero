#!/usr/bin/env bash
# ingestar_constitucion.sh
# Ingesta SOLO Constitucion_Politica.pdf -> 07-index/CONSTITUCION-TEMP/
# Pipeline completo fases 1-7. $0 (sin llamadas Anthropic).
# Red de seguridad: restaura 01-ocr/input/ pase lo que pase.
set -euo pipefail
cd ~/code/paso-cero
source venv/bin/activate

CIUDAD="CONSTITUCION-TEMP"
PDF_CONSTITUCION="01-ocr/input/Constitucion_Politica.pdf"
HOLDING="/tmp/holding_constitucion"

# ----- Verificar que el PDF existe -----
if [ ! -f "$PDF_CONSTITUCION" ]; then
  echo "ERROR: no existe $PDF_CONSTITUCION"
  exit 1
fi

# ----- Red de seguridad: siempre restaurar los reglamentos originales -----
restore_input() {
  echo "[trap] restaurando 01-ocr/input/ ..."
  rm -f 01-ocr/input/Constitucion_Politica.pdf 2>/dev/null || true
  if [ -d "$HOLDING" ]; then
    mv "$HOLDING"/*.pdf 01-ocr/input/ 2>/dev/null || true
  fi
  echo "[trap] input restaurado."
}
trap restore_input EXIT

# ----- Paso 1: apartar los reglamentos existentes -----
echo "=== [1/5] Aislando input/ (solo Constitucion) ==="
mkdir -p "$HOLDING"
find 01-ocr/input -maxdepth 1 -name '*.pdf' \
  ! -name 'Constitucion_Politica.pdf' \
  -exec mv {} "$HOLDING/" \;
echo "  input/ ahora contiene:"
ls -1 01-ocr/input/*.pdf

# ----- Paso 2: limpiar intermedios (NO tocar 07-index/) -----
echo "=== [2/5] Limpiando carpetas intermedias ==="
rm -f 01-ocr/output/extracted/*.json 2>/dev/null || true
rm -f 02-consolidate/output/clean/json/*.json 2>/dev/null || true
rm -f 02-consolidate/output/clean/md/*.md 2>/dev/null || true
rm -f 02-consolidate/output/clean/txt/*.txt 2>/dev/null || true
rm -f 03-clean-normalize/output/normalized/json/*.json 2>/dev/null || true
rm -f 03-clean-normalize/output/normalized/txt/*.txt 2>/dev/null || true
rm -f 04-chunk-enrich/output/chunks/*.json 2>/dev/null || true
rm -f 04-chunk-enrich/metadata/* 2>/dev/null || true
rm -f 05-quality-gates/output/validated/* 2>/dev/null || true
echo "  intermedios limpios."

# ----- Paso 3: ejecutar pipeline completo -----
echo "=== [3/5] Ejecutando pipeline --ciudad $CIUDAD ==="
python pipeline.py --ciudad "$CIUDAD"

# ----- Paso 4: verificar que el índice se creó -----
echo "=== [4/5] Verificando indice creado ==="
if [ ! -f "07-index/$CIUDAD/faiss_index.bin" ]; then
  echo "ERROR: no se creo 07-index/$CIUDAD/faiss_index.bin"
  exit 1
fi
python - <<'PY'
import json
from collections import Counter
from pathlib import Path

ciudad = "CONSTITUCION-TEMP"
meta_path = f"07-index/{ciudad}/metadata.json"
idx_path  = f"07-index/{ciudad}/index_info.json"

meta = json.load(open(meta_path))
idx  = json.load(open(idx_path))

print(f"  vectores:  {idx['total_vectores']}")
print(f"  chunks:    {len(meta)}")
print(f"  docs:      {dict(Counter(r.get('documento','?') for r in meta))}")
print(f"  ciudad:    {idx.get('ciudades')}")

# Mostrar sample de articulos encontrados
arts = sorted(set(r.get('articulo','?') for r in meta if r.get('articulo')))
print(f"  articulos sample (primeros 20): {arts[:20]}")
PY

# ----- Paso 5: verificar que CDMX y FEDERAL no fueron tocados -----
echo "=== [5/5] Verificando integridad indices originales ==="
md5sum -c - <<'EOF'
45eed61c385ad73eb1e91898b74e0f83  07-index/embeddings/faiss_index.bin
d420f879c3cc20188aaec15eca8bb1e3  07-index/CARRETERAS-FEDERAL/faiss_index.bin
EOF

echo ""
echo "======================================================"
echo "  LISTO: 07-index/CONSTITUCION-TEMP/ creado con exito"
echo "======================================================"
