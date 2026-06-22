#!/usr/bin/env bash
# Commitea el estado certificado: (1) cerebro congelado 30/30, (2) capa web/PWA aditiva.
# $0 (git local). Idempotente-ish: si no hay cambios, los commits simplemente no se crean.
set -euo pipefail
cd /home/leoncio13_/code/paso-cero

# --- Asegurar identidad de git (solo si falta; no pisa config existente) ---
git config user.email >/dev/null 2>&1 || git config user.email "dev@paso-cero.local"
git config user.name  >/dev/null 2>&1 || git config user.name  "Paso Cero Dev"

# --- 1. Endurecer .gitignore (runtime junk que NO debe versionarse) ---
if ! grep -q "ADS Zone.Identifier" .gitignore 2>/dev/null; then
cat >> .gitignore <<'EOF'

# === Binarios de tooling local (cloudflared, etc.) ===
bin/

# === Cache de runtime (muta en cada query; no versionar) ===
data/cache.db
data/cache_audio/
data/*.out

# === Logs de consultas en runtime (jsonl crecen; los reportes .md/.txt/.json SI se versionan) ===
data/logs_consultas/*.jsonl

# === Artefactos Windows (ADS Zone.Identifier) ===
*Zone.Identifier
EOF
fi

# --- 2. Desvincular cache.db de git (sigue en disco, deja de versionarse) ---
git rm --cached -q data/cache.db 2>/dev/null || true

# --- 3. COMMIT 1 — CEREBRO: stage todo y retirar la capa web del index ---
git add -A .

# Retirar del index los archivos de la capa web (van al commit 2).
# 'git reset' deja los modificados/untracked fuera del commit 1 sin perder nada.
git reset -q HEAD -- \
  api.py app.py auth.py cache_db.py tts_client.py componentes_ui.py \
  costos_meter.py logger_consultas.py telemetria_cobertura.py \
  supabase_schema.sql requirements.txt .gitignore \
  frontend .github .streamlit 2>/dev/null || true

git commit -q -m "feat(cerebro): congelar cerebro RAG certificado 30/30 PASS para produccion

- Harness produccion 30/30 PASS (costo real \$1.0224) -> baseline VIGENTE.
- Fix A: _normalizar_autoridad_federal (Policia Federal -> Guardia Nacional),
  post-proceso determinista hermano de _anotar_pesos_federal. NO toca el corpus.
- Fix B: 2 reglas anti-salvedad-fabricada en CARRETERAS-FEDERAL/reglas_caso.json
  (R_art60_no_exime_fuerza_mayor, R_licencia_no_implica_retiro_vehiculo).
- Harness 18 -> 30 GOLD (Q19-Q30) + probe estatico de no-regresion #25 verde.
- Indices FAISS + corpus consolidado en estado de produccion (limpieza de chunks
  intermedios intencional; el runtime lee 07-index/).
- docs/RED_DE_SEGURIDAD.md: #25 CERTIFICADO; CEREBRO CONGELADO para produccion.
- Reorganizacion de handoffs historicos a docs/handoffs_archivo y docs/referencia."

echo "===== COMMIT 1 (cerebro) creado ====="

# --- 4. COMMIT 2 — capa web/PWA + infra (todo lo restante) ---
git add -A .
git commit -q -m "feat(web): capa de produccion web/PWA sobre el cerebro congelado (aditiva)

- api.py: FastAPI (/salud, /consulta, /consulta/voz) envolviendo el cerebro.
- auth.py + supabase_schema.sql: auth JWT Supabase + cuotas por plan (BYPASS en dev).
- frontend/: PWA React+Vite (chat, voz MediaRecorder, typewriter, autoplay movil,
  manifest + service worker instalable).
- costos_meter.py, logger_consultas.py, telemetria_cobertura.py: observabilidad \$0.
- app.py (Streamlit) + componentes_ui.py: aviso legal.
- .gitignore endurecido: bin/, cache runtime, *.jsonl, Zone.Identifier; cache.db desvinculada.
- requirements.txt, .github/, .streamlit/.

NO toca el cerebro (search.py/router/07-index). Capa 100% aditiva." || echo "(commit 2: nada que commitear)"

echo "===== COMMIT 2 (web/PWA) creado ====="
echo ""
echo "===== git log (ultimos 4) ====="
git log --oneline -4
echo ""
echo "===== git status final (debe estar limpio salvo ignorados) ====="
git status -s | head -20
echo "(si vacio arriba = working tree limpio)"
