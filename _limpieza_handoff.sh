#!/usr/bin/env bash
# Limpieza segun HANDOFF_LIMPIEZA_Y_MULTICIUDAD.md — TODO es MOVER, nada se borra.
# Reversible: cada destino conserva el archivo intacto.
set -euo pipefail
cd /home/leoncio13_/code/paso-cero

QZ="_cuarentena_limpieza"
mkdir -p "$QZ/root" "$QZ/router" "$QZ/07-index-embeddings" "$QZ/dot-backups"
mkdir -p docs/handoffs_archivo
mkdir -p tests/_archivo router/_archivo

moved=0
mv_safe() {  # $1=origen  $2=destino-dir
  if [ -e "$1" ]; then
    mv -n "$1" "$2/" && echo "  MOVIDO: $1 -> $2/" && moved=$((moved+1))
  fi
}

echo "===== A) .bak STALE -> cuarentena (reversible) ====="
mv_safe "search.py.bak_fix1_fix2"                       "$QZ/root"
mv_safe "search.py.bak_pre_opts"                        "$QZ/root"
mv_safe "router/reglas_caso.json.bak_q6q9"              "$QZ/router"
mv_safe "router/verificador_grounding.py.bak_bloque1"   "$QZ/router"
mv_safe "07-index/embeddings/metadata.json.bak"         "$QZ/07-index-embeddings"
# .backups/ snapshot viejo (carpeta entera)
if [ -d ".backups" ]; then mv -n ".backups" "$QZ/dot-backups/backups_snapshot" && echo "  MOVIDO: .backups/ -> $QZ/dot-backups/" && moved=$((moved+1)); fi
echo "  (CONSERVADOS en sitio: search.py.bak, 07-index/embeddings/rag_config.json.bak)"

echo ""
echo "===== B) HANDOFFS de bloques CERRADOS -> docs/handoffs_archivo/ ====="
for f in HANDOFF_*.md; do
  case "$f" in
    HANDOFF_LIMPIEZA_Y_MULTICIUDAD.md|HANDOFF_BLOQUE2.md) echo "  ACTIVO (queda en raiz): $f" ;;
    *) mv -n "$f" docs/handoffs_archivo/ && echo "  ARCHIVADO: $f" && moved=$((moved+1)) ;;
  esac
done
mv_safe "tests/_handoff_q5_next_session.md" "docs/handoffs_archivo"

echo ""
echo "===== C) PROBES one-off DESCARTABLES -> _archivo/ ====="
# raiz
mv_safe "_smoke_test.py"        "tests/_archivo"
mv_safe "_probe_4fail.py"       "tests/_archivo"
mv_safe "_probe_trap_suite.py"  "tests/_archivo"
# router/
mv_safe "router/validar_router_5.py"        "router/_archivo"
mv_safe "router/validar_router_10.py"       "router/_archivo"
mv_safe "router/validar_router_coloquial.py" "router/_archivo"
mv_safe "router/validar_router_haiku_ab.py"  "router/_archivo"
mv_safe "router/prueba_e2e_router.py"        "router/_archivo"
# tests/
mv_safe "tests/_probe_fix1_fix2.py"          "tests/_archivo"
mv_safe "tests/_probe_gen_chunks.py"         "tests/_archivo"
mv_safe "tests/_probe_real_sin_tarjeta.py"   "tests/_archivo"
mv_safe "tests/_probe_sin_tarjeta.py"        "tests/_archivo"
mv_safe "tests/validar_5_queries.py"         "tests/_archivo"
mv_safe "tests/probe_nivel1.py"              "tests/_archivo"
mv_safe "tests/banco_format_enforcer_cero.py" "tests/_archivo"
mv_safe "tests/banco_verificacion_cero.py"    "tests/_archivo"
mv_safe "tests/blindaje_deterministic.py"     "tests/_archivo"

echo ""
echo "===== D) __pycache__ huerfanos ====="
find . -path ./venv -prune -o -name __pycache__ -type d -print -exec rm -rf {} + 2>/dev/null || true

echo ""
echo "TOTAL MOVIDOS: $moved"
