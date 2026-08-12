#!/usr/bin/env bash
# limpieza_working_tree.sh — Limpieza SEGURA y por etapas del working tree de paso-cero.
# Dry-run por defecto (solo imprime). Ejecuta de verdad con:  bash scripts/limpieza_working_tree.sh --apply
#
# Filosofia: reversible, sin perder nada de PRODUCCION. Solo toca BASURA regenerable
# y archiva handoffs. NO borra indices 07-index de ciudades vivas. NO commitea nada
# (los commits los decides tu, tras harness verde).
set -euo pipefail
cd "$(dirname "$0")/.."   # raiz del repo

APPLY=0
[ "${1:-}" = "--apply" ] && APPLY=1
run() { if [ "$APPLY" = "1" ]; then eval "$1"; else echo "  [dry-run] $1"; fi; }

echo "======================================================================"
echo "LIMPIEZA WORKING TREE  (modo: $([ "$APPLY" = 1 ] && echo APLICAR || echo DRY-RUN))"
echo "======================================================================"

# --- ETAPA 1: archivar handoffs viejos de la raiz -> docs/handoffs_archivo/ ---
# Regla AGENTS.md #2: el numero MAS ALTO manda y se queda en raiz; el resto se archiva.
echo ""
echo "[1] Archivar handoffs viejos (deja SOLO el de numero mas alto en la raiz)"
mkdir -p docs/handoffs_archivo
ULTIMO=$(ls -1 HANDOFF_*.md 2>/dev/null | sort -t_ -k3 -n | tail -1 || true)
echo "    handoff que SE QUEDA en raiz: ${ULTIMO:-(ninguno)}"
for f in HANDOFF_*.md; do
  [ "$f" = "$ULTIMO" ] && continue
  [ -e "$f" ] || continue
  run "git mv -k '$f' 'docs/handoffs_archivo/$f' 2>/dev/null || mv '$f' 'docs/handoffs_archivo/$f'"
done

# --- ETAPA 2: dejar de trackear artefactos de BUILD regenerables (churn ruidoso) ---
# 04-chunk-enrich/output, y los reportes de las etapas de pipeline, son SALIDA
# regenerable por pipeline.py; contaminan git con miles de D/??. Se sacan del indice
# (git rm --cached) SIN borrarlos del disco (app.py los usa para la ingesta admin).
echo ""
echo "[2] Sacar de git los artefactos de build regenerables (quedan en disco)"
for p in \
  "04-chunk-enrich/output" \
  "03-clean-normalize/reporte_normalizacion.csv" \
  "05-quality-gates/output/validated/quality_report.json" ; do
  run "git rm -r --cached --ignore-unmatch '$p' >/dev/null 2>&1 || true"
done

# --- ETAPA 3: asegurar .gitignore cubra la basura regenerable ---
echo ""
echo "[3] Anexar patrones a .gitignore (idempotente)"
add_ignore() { grep -qxF "$1" .gitignore 2>/dev/null || run "printf '%s\n' '$1' >> .gitignore"; }
add_ignore "# === Salidas regenerables del pipeline (build artifacts) ==="
add_ignore "01-ocr/output/"
add_ignore "02-consolidate/output/"
add_ignore "03-clean-normalize/output/"
add_ignore "03-clean-normalize/reporte_normalizacion.csv"
add_ignore "04-chunk-enrich/output/"
add_ignore "05-quality-gates/output/"
add_ignore "01-ocr/input/"
add_ignore "# === Scratch de diagnostico de esta sesion ==="
add_ignore "scripts/_repro_q8.py"
add_ignore "scripts/_probe_q8_static.py"

# --- ETAPA 4: reportar (NO tocar) las decisiones que requieren tu OK ---
echo ""
echo "[4] DECISIONES PENDIENTES (este script NO las toca):"
echo "    - 07-index/ZAPOPAN/ y 07-index/ZAPOPAN-MUNICIPAL/ : sin trackear."
echo "      zapopan.py fue REMOVIDO de git (commit 443131e, 'incompleto, no a Railway')."
echo "      => NO estan listos para prod. Deja en disco local o borralos si no sirven."
echo "    - Q8 fix en search.py: staged en working tree, PENDIENTE de harness 12/12"
echo "      antes de commitear (regla no-regresion AGENTS.md #1)."

echo ""
echo "======================================================================"
echo "Hecho ($([ "$APPLY" = 1 ] && echo APLICADO || echo 'DRY-RUN — nada cambiado')).  git status --short | wc -l  para verificar."
echo "======================================================================"
