#!/usr/bin/env bash
# _staging_gdl.sh — swap idempotente del input de OCR para builds aislados (HANDOFF #37).
#
# pipeline.py hace glob("*.pdf") sobre 01-ocr/input/ y MEZCLA todos los PDFs en UNA
# coleccion. Para construir colecciones SEPARADAS hay que dejar en el input UN solo
# PDF a la vez. Este script mueve los PDFs ajenos (y sus .Zone.Identifier) a
# 01-ocr/_parqueo/ y restaura al final. 100% $0, solo mueve archivos en disco.
#
# Uso:
#   scripts/_staging_gdl.sh solo-jalisco    # deja solo la Ley de Jalisco  (build BASE)
#   scripts/_staging_gdl.sh solo-municipal  # deja solo el Reglamento GDL   (build OVERLAY)
#   scripts/_staging_gdl.sh restaurar       # regresa TODOS los PDFs al input
#   scripts/_staging_gdl.sh estado          # muestra que hay en input y en parqueo
#
# Idempotente: cada modo primero RESTAURA todo desde el parqueo y despues parquea
# lo que no toca. Correrlo dos veces seguidas deja el mismo estado.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INPUT="$ROOT/01-ocr/input"
PARQUEO="$ROOT/01-ocr/_parqueo"

JALISCO="Ley de Movilidad y Transporte del Estado de Jalisco_2.pdf"
MUNICIPAL="RegMovilidadTransporteSeguridadVialGuadalajara.pdf"

mkdir -p "$PARQUEO"

# Mueve un PDF (y su sidecar .Zone.Identifier si existe) entre dos carpetas.
_mover() {  # $1=archivo base  $2=origen  $3=destino
  local base="$1" src="$2" dst="$3"
  if [[ -f "$src/$base" ]]; then
    mv -f "$src/$base" "$dst/$base"
  fi
  if [[ -f "$src/$base:Zone.Identifier" ]]; then
    mv -f "$src/$base:Zone.Identifier" "$dst/$base:Zone.Identifier"
  fi
}

# Restaura TODO lo que este en el parqueo de vuelta al input.
_restaurar_todo() {
  shopt -s nullglob
  for f in "$PARQUEO"/*; do
    mv -f "$f" "$INPUT/$(basename "$f")"
  done
  shopt -u nullglob
}

# Parquea todos los PDF del input EXCEPTO el que se pasa como argumento.
_parquear_excepto() {  # $1=archivo base a conservar
  local conservar="$1"
  shopt -s nullglob
  for f in "$INPUT"/*.pdf; do
    local base; base="$(basename "$f")"
    if [[ "$base" != "$conservar" ]]; then
      _mover "$base" "$INPUT" "$PARQUEO"
    fi
  done
  shopt -u nullglob
}

_estado() {
  echo "== INPUT ($INPUT) =="
  ls -1 "$INPUT"/*.pdf 2>/dev/null | sed "s#$INPUT/##" || echo "  (sin pdf)"
  echo "== PARQUEO ($PARQUEO) =="
  ls -1 "$PARQUEO"/*.pdf 2>/dev/null | sed "s#$PARQUEO/##" || echo "  (vacio)"
}

case "${1:-}" in
  solo-jalisco)
    _restaurar_todo
    _parquear_excepto "$JALISCO"
    echo "[staging] input = SOLO Ley de Jalisco (build BASE GUADALAJARA)"
    _estado
    ;;
  solo-municipal)
    _restaurar_todo
    _parquear_excepto "$MUNICIPAL"
    echo "[staging] input = SOLO Reglamento GDL (build OVERLAY GUADALAJARA-MUNICIPAL)"
    _estado
    ;;
  restaurar)
    _restaurar_todo
    echo "[staging] input RESTAURADO (todos los PDFs de vuelta)"
    _estado
    ;;
  estado)
    _estado
    ;;
  *)
    echo "uso: $0 {solo-jalisco|solo-municipal|restaurar|estado}" >&2
    exit 2
    ;;
esac
