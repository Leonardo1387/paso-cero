#!/usr/bin/env bash
# _setup_input_fiscal_b.sh — FASE B: prepara 01-ocr/input para el rebuild FISCAL-SAT.
# 1) Aparta TODOS los PDFs COMEX actuales a 01-ocr/_input_bak_comex_B/
# 2) Copia los 12 PDFs FISCAL descriptivos desde 01-ocr/_input_bak_fiscal/
#    (los MISMOS nombres que generaron el indice actual: Ley_ISR.pdf,
#    Codigo_Fiscal_Federacion.pdf, RMF_2026-DOF-28122025.pdf, ...)
# Anexo2_RMF_2026 NO va aqui: se re-apende con scripts/_append_fiscal_anexo2.py.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
INPUT="$ROOT/01-ocr/input"
BAK_COMEX="$ROOT/01-ocr/_input_bak_comex_B"
BAK_FISCAL="$ROOT/01-ocr/_input_bak_fiscal"

FISCAL_PDFS=(
  "Ley_ISR.pdf"
  "Codigo_Fiscal_Federacion.pdf"
  "RMF_2026-DOF-28122025.pdf"
  "Ley_Federal_de_Derechos.pdf"
  "Ley_IEPS.pdf"
  "Reglamento_LISR.pdf"
  "Ley_IVA.pdf"
  "Reglamento_CFF.pdf"
  "Ley_Antilavado.pdf"
  "Ley_del_SAT.pdf"
  "Reglamento_LIVA.pdf"
  "Reglamento_LIEPS.pdf"
)

mkdir -p "$BAK_COMEX"
echo ">>> 1) apartando input COMEX -> _input_bak_comex_B"
count=0
for f in "$INPUT"/*.pdf; do
  [ -e "$f" ] || continue
  mv "$f" "$BAK_COMEX/"
  count=$((count+1))
done
# subdirectorio comex tambien (PDFs crudos de R no se tocan; el subdir tiene las fuentes comex)
if [ -d "$INPUT/comex" ]; then mv "$INPUT/comex" "$BAK_COMEX/comex"; fi
echo "    apartados: $count PDFs"

echo ">>> 2) copiando 12 PDFs FISCAL descriptivos"
faltan=0
for name in "${FISCAL_PDFS[@]}"; do
  if [ -f "$BAK_FISCAL/$name" ]; then
    cp "$BAK_FISCAL/$name" "$INPUT/$name"
    echo "    + $name"
  else
    echo "    !!! FALTA $name en _input_bak_fiscal"
    faltan=$((faltan+1))
  fi
done
if [ "$faltan" -gt 0 ]; then echo "!!! ABORT: faltan $faltan PDFs"; exit 1; fi
echo ">>> INPUT final: $(ls -1 "$INPUT"/*.pdf | wc -l) PDFs"
