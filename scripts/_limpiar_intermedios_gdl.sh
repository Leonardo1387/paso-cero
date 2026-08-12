#!/usr/bin/env bash
# _limpiar_intermedios_gdl.sh — borra SOLO los directorios intermedios del pipeline
# entre builds de colecciones (HANDOFF #37 §2). NUNCA toca 07-index/*.
# $0: solo rm de carpetas de trabajo. Idempotente.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Guardia dura: jamas permitir que una ruta apunte dentro de 07-index.
_limpiar() {  # $1 = subruta relativa a limpiar (su CONTENIDO)
  local rel="$1"
  case "$rel" in
    *07-index*) echo "ABORTO: $rel toca 07-index" >&2; exit 3 ;;
  esac
  local dir="$ROOT/$rel"
  if [[ -d "$dir" ]]; then
    find "$dir" -mindepth 1 -maxdepth 1 -exec rm -rf {} +
    echo "  limpiado: $rel"
  else
    echo "  (no existe, skip): $rel"
  fi
}

echo "[limpiar] borrando intermedios del pipeline (07-index INTACTO)..."
_limpiar "01-ocr/output/extracted"
_limpiar "02-consolidate/input/extracted"
_limpiar "02-consolidate/output"
_limpiar "03-clean-normalize/input/clean"
_limpiar "03-clean-normalize/output"
_limpiar "04-chunk-enrich/output/chunks"
_limpiar "04-chunk-enrich/metadata"
_limpiar "05-quality-gates/output/validated"
echo "[limpiar] listo."
