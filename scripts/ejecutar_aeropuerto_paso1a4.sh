#!/usr/bin/env bash
# Ejecuta PASO 1 -> PASO 4 del HANDOFF_AEROPUERTO en UNA sola aprobacion.
# TODO local = $0 (sin llamadas a Anthropic). Seguro: restaura input/ pase lo que pase.
set -euo pipefail
cd ~/code/paso-cero
source venv/bin/activate

# --- Red de seguridad: restaurar input/ SIEMPRE al salir (exito o error) ---
restore_input() {
  if [ -d /tmp/holding_pdfs ] && ls /tmp/holding_pdfs/*.pdf >/dev/null 2>&1; then
    echo "[trap] restaurando 01-ocr/input/ a su estado original..."
    rm -f 01-ocr/input/*.pdf 2>/dev/null || true
    mv /tmp/holding_pdfs/*.pdf 01-ocr/input/ 2>/dev/null || true
  fi
}
trap restore_input EXIT

echo "===================== PASO 1: tabulador .txt -> PDF ====================="
python scripts/txt_a_pdf_tabulador.py
python -c "import pdfplumber; print('  extract OK:', repr(pdfplumber.open('tabulador_servicios_auxiliares_art62.pdf').pages[0].extract_text()[:160]))"

echo "===================== PASO 2: aislar input/ (solo 2 PDFs Uber) ========="
mkdir -p /tmp/holding_pdfs
find 01-ocr/input -maxdepth 1 -name '*.pdf' -exec mv {} /tmp/holding_pdfs/ \;
cp "defensa legal para uber.pdf" "tabulador_servicios_auxiliares_art62.pdf" 01-ocr/input/
rm -f 01-ocr/output/extracted/*.json 02-consolidate/output/clean/*/* \
      03-clean-normalize/output/normalized/*/* 04-chunk-enrich/output/chunks/*.json \
      04-chunk-enrich/metadata/* 05-quality-gates/output/validated/* 2>/dev/null || true
curl -s http://localhost:11434/api/tags >/dev/null 2>&1 && echo "  Ollama vivo" || echo "  Ollama caido (solo degrada enriquecimiento, NO rompe ingesta)"
echo "  input/ contiene ahora:"; ls -1 01-ocr/input/*.pdf

echo "===================== PASO 3: ingesta CARRETERAS-FEDERAL-AEROPUERTO ====="
LLM_LOCAL_MODEL=llama3.2:3b python pipeline.py --ciudad CARRETERAS-FEDERAL-AEROPUERTO

echo "===================== PASO 4: verificar aislamiento ===================="
echo "  -- md5 de CARRETERAS-FEDERAL y CDMX (deben dar OK / intactos) --"
md5sum -c /tmp/baseline_aeropuerto.md5
echo "  -- contenido de la coleccion nueva --"
python - <<'PY'
import json
from collections import Counter
m=json.load(open("07-index/CARRETERAS-FEDERAL-AEROPUERTO/metadata.json"))
print("  chunks:",len(m))
print("  ciudades:",dict(Counter(r.get("ciudad") for r in m)))
print("  docs:",dict(Counter(r.get("documento") for r in m)))
PY
echo "===================== FIN PASO 1-4 (input/ se restaura por trap) ======="
