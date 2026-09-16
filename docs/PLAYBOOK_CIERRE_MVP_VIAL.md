# PLAYBOOK DE CIERRE — MVP Sistema para Abogados (Escudo Legal)
Fecha: 2026-09-12. Retoma desde HANDOFF_MVP_2026-09-03_27.md (el _28 es el handoff de SALIDA de este playbook).
Reglas vigentes: AGENTS.md ($0 primero; push SOLO `git push mvp main`, NUNCA origin; handoff con evidencia verbatim).

═══════════════════════════════════════════════════════════
PARTE I — NECESIDADES DEL PRODUCTO (qué es y qué debe cumplir)
═══════════════════════════════════════════════════════════

## Identidad
- Producto: asistente legal RAG multi-rama ("Escudo Legal") para abogados y público B2C/B2B.
- Deploy: Railway (paso-cero-mvp-production.up.railway.app), repo Leonardo1387/paso-cero-mvp, rama MAIN, remote `mvp`.
- Auth: Supabase (proyecto ljgcqzgnkmkfuyxhtyxc) — plan FREE.
- Motor: pipeline Paso Cero (buscar_con_evaluacion + generar_respuesta) con 12 ramas en prod
  (7 viales + 5 escudo: CONSUMIDOR, LABORAL, FISCAL-SAT, COMEX + jurisprudencias).

## Requisitos funcionales (Definition of Done del MVP)
1. [ ] Chat de consulta legal con streaming de texto visible (bug typewriter §II.1 PENDIENTE).
2. [ ] PURO TEXTO: sin micrófono (MicDock fuera del render), sin fila "Escuchar", sin auto-play
   de audio. Decisión del usuario en _27 §0.3. Backend puede seguir generando TTS (no tocar = cero riesgo).
3. [ ] User-bubble visible inmediatamente al enviar con Enter (ya funciona; confirmar tras refactor).
4. [ ] Pestaña Jurisprudencia: 5 ramas, buscador, cards con badge J/TA, rubro, órgano, fecha. (HECHO en _27, verificar en prod.)
5. [ ] Pestaña DOF: placeholder "Próximamente" aceptable en MVP. (Integración real = post-cierre, ver §V.)
6. [ ] Temas claro (B "Escudo Legal") / oscuro (C "Modo nocturno") con toggle 🌙/☀️ persistido en
   localStorage `pz_tema`. (HECHO en _27.)
7. [ ] Desktop-first ≥900px: sidebar izquierda 224px, shell 1180px, chat 808px, grid ramas 2 col.
   Móvil: tabbar inferior. (HECHO en _27.)
8. [ ] Selector de ramas: 12 en prod (en local aparecen 14 por B2B/POC git-ignored — NO es bug).
9. [ ] Cuota por usuario visible en header (MVP_QUOTA=120; tester real tenía 274).
10. [ ] Login/registro Supabase funcionando en prod (magiclink probado en local).

## Requisitos NO funcionales
- Latencia aceptada 30-40s con spinner honesto (calidad intocable — decisión histórica #81).
- $0 al navegar: RAG/Sonnet solo tras clic de enviar.
- Bundle sin dependencias nuevas (decisión CSS-first de _26 ratificada).
- Frontend compatible con la copia vial (origin) aunque el deploy vial sale de otro repo.
- Cero regresión vial: app.py :8501 y dominio abogadovial.app INTOCABLES.

═══════════════════════════════════════════════════════════
PARTE II — PLAYBOOK PASO A PASO (lo que hace el agente / lo que hace Leonardo)
═══════════════════════════════════════════════════════════

## FASE A — Fixes pendientes del _27 (todo AGENTE, ~1 h)
A0. ⚠️ PRIORIDAD (reportado por Leonardo 2026-09-12): ABOGADO-VIAL en prod respondió
    "créditos insuficientes de Anthropic" → su configuración SIGUE apuntando a la API directa
    de Anthropic (sin crédito). FIX: migrar a OpenRouter igual que paso-cero (.env migrado
    2026-08-31): ANTHROPIC_BASE_URL=https://openrouter.ai/api + ANTHROPIC_API_KEY=<credencial OR>
    (la pega Leonardo; el censor trunca llaves largas → vía write_file/archivo, nunca echo en CLI).
    Dónde aplicar: revisar envs del servicio abogado-vial en Railway (`railway variables`) y/o
    su .env local. Modelos claude-haiku-4-5/claude-sonnet-4-6 funcionan tal cual vía OR (ya probado
    en paso-cero). Backup del archivo antes de tocar. Verificar con 1 consulta real.
A1. FIX TYPEWRITER (1 línea) en frontend/src/App.jsx, componente BotBubble:
    ANTES: const visible = sinMovimiento ? fullText : fullText.slice(0, revelado)
    DESPUÉS: const visible = (sinMovimiento || esStreaming) ? fullText : fullText.slice(0, revelado)
    Verificar que `esStreaming` exista en el scope del componente (viene de prop/estado del chat);
    si la variable se llama distinto, adaptar el nombre (leer el componente antes de parchar).
A2. SOLO TEXTO: quitar <MicDock> del render (+ borrar el componente si no se referencia más);
    quitar audio-row/"Escuchar" y auto-play de BotBubble/procesar (reproducir()/esperarAudio()
    pueden quedar muertas o eliminarse; lo importante: UI sin mic y sin Escuchar).
A3. Limpieza de procesos zombie de la sesión _27 (si siguen vivos): `process action=list` →
    kill uvicorn :8000 (proc_ac34bf621a3b), estático :8765 (proc_d80cafc534b), CORS :8766 (proc_cc43a474325b).
A4. BUILD: `cd ~/code/paso-cero/frontend && npm run build` (NO `npx vite build` — el tool lo
    clasifica servidor y lo bloquea). Confirmar dist/ regenerado con hash NUEVO en assets.

## FASE B — Verificación local (AGENTE, ~30 min, cuesta ~1 consulta del tester)
B1. Arrancar backend local:
    cd ~/code/paso-cero && MVP_RAMAS_ABIERTAS=on MVP_QUOTA=120 ./venv/bin/python -m uvicorn api:app --host 127.0.0.1 --port 8000
    (background; el .env local tiene SUPABASE_URL/KEY → auth real).
B2. Inyectar sesión real de tester con la receta _27 §5 (generate_link magiclink → 303 fragment →
    supabase-js setSession en browser SIN reload). NO imprimir JWTs (censor los trunca).
B3. PROBAR: consulta LABORAL real ("¿Cuántos días de aguinaldo me corresponden por ley?"):
    - user-bubble visible YA al Enter
    - texto del bot aparece EN STREAMING (fix A1) — este era el bug
    - al terminar: badges (Cache HIT etc.)
B4. Probar: Jurisprudencia→LABORAL→"aguinaldo"→cards; toggle tema persiste; vista ≥900px y móvil.

## FASE C — Commit + deploy (AGENTE; push lo autoriza Leonardo con su OK)
C1. Commit único: "feat(mvp): frontend _27 — pestañas, temas B/C, desktop, juris/DOF; fix
    typewriter; solo-texto" incluyendo frontend/src/*, frontend/dist/*, mockups, handoff _27.
    (Arrastra los commits sin push 3053ef2 backend + e821d05 handoff _26.)
    ANTES del push verificar $0: .env ignorado (git check-ignore), sin secretos staged, ningún
    archivo >90MB.
C2. `git push mvp main` — NUNCA origin (vial congelado). Railway redeploya solo.
C3. `railway deployment list` → esperar SUCCESS (~3-5 min). Auth Railway ya configurada
    (~/.railway/config.json; NO exportar RAILWAY_TOKEN).

## FASE D — Smoke E2E en PROD (AGENTE + 1 credencial de LEONARDO)
D1. Login en prod con leonardo@convrsations.ai (si pide password, Leonardo la escribe — censor).
D2. Checklist: selector 12 ramas / 1 consulta LABORAL real (centavos aprobados) / Jurisprudencia
    aguinaldo → cards / tema persiste / desktop y móvil.
D3. Si falla: `railway logs` + skill fastapi-react-railway-deploy.
D4. Escribir HANDOFF_MVP_2026-09-XX_28.md con evidencia verbatim (regla AGENTS.md #6:
    comando exacto + salida tal cual, sección "EVIDENCIA DE PROBES").

## FASE E — KEEP-ALIVE SUPABASE (evitar la pausa del proyecto free)
CONTEXTO: Supabase free pausa el proyecto tras 7 DÍAS sin actividad de API/BD. Pausa ≠ borrado:
los datos se conservan y se restaura en 1 clic desde el dashboard (al restaurar vuelve al instante),
pero mientras está pausado LOGIN NO FUNCIONA (prod muerto) — de ahí la importancia de evitarlo.
SOLUCIÓN SIN PAGAR: generar actividad API al menos cada 7 días (1 ping/día de sobra).
OPCIÓN 1 (RECOMENDADA — cero riesgo al backend): GitHub Actions cron en el repo mvp.
  Archivo .github/workflows/keepalive.yml (el workflow completo está en §VI abajo).
  Corre diario 06:00 UTC, hace GET a PostgREST con la anon key (que es pública por diseño + RLS).
  LEONARDO: nada que hacer salvo autorizar el commit del workflow.
OPCIÓN 2 (si no se quiere tocar GitHub): Railway cron service aparte, o un cron en la WSL
  (`crontab -e` → línea del §VI con curl) — pero depende de que la máquina esté prendida;
  GitHub Actions es más confiable.
VERIFICACIÓN: a los 2 días, Leonardo revisa el correo/dashboard de Supabase — ya no debe llegar
aviso de pausa; en GitHub → Actions → keep-alive debe verse verde diario.

═══════════════════════════════════════════════════════════
PARTE III — QUÉ TOCA A LEONARDO (resumen de decisiones/pasos humanos)
═══════════════════════════════════════════════════════════
1. Dar OK al push a mvp/main (Fase C2) — el agente no pushea sin OK.
2. Si el login prod pide contraseña, escribirla tú (el censor trunca credenciales).
3. Confirmar opción de keep-alive Supabase (recomendada: GitHub Actions, Opción 1).
4. Aprobar el gasto de ~2-4 consultas reales (tester) en Fases B y D — dentro del presupuesto
   histórico aprobado de ~5.
5. Al cierre: leer el handoff _28 y dar visto bueno.

═══════════════════════════════════════════════════════════
PARTE IV — POST-CIERRE (siguiente ola, NO bloquea el deploy)
═══════════════════════════════════════════════════════════
P1. Pestaña DOF real: conectar ~/code/dof-pipeline (E1-E3 funcionando COMEX) al endpoint DOF del
    MVP. Falta E4 embeddings (pedir OK por gasto) + E6 newsletter.
P2. Pagos MercadoPago: RECORDATORIO CRÍTICO — el token actual en .env/Railway es de TEST USER
    (prefijo APP_USR- engaña; /users/me = @testuser.com). Con tarjeta real da "una de las partes
    es de prueba". FIX: token de PRODUCCIÓN de cuenta real (lo gestiona Leonardo). Webhooks ya 200.
P3. B2B: 1,316 leads en ~/code/fase2-leads (A=269, B=265, C=782; 661 email / 655 solo-tel),
    plantillas en mensajes.json tono escudo-vial, video 3 min antes de cita. Integrar altas B2B
    con cuotas (los 3 productos: A $75/mes 35q; B $100/mes 40q; C pack cartaporte+vial).
P4. LABORAL: rama PARCIAL (~4.6k vec) — blindar con LISSSTE/LINFONAVIT/LFTSE/NOM-035 + reindex
    (gasta → pedir OK; NO rebuild COMEX: fases 5/7 borran rama; añadir = APPEND + backup).

═══════════════════════════════════════════════════════════
PARTE V — PITFALLS HEREDADOS (no redescubrir)
═══════════════════════════════════════════════════════════
- Push SOLO `git push mvp main`; origin = vial, PROHIBIDO.
- Editar .jsx sin rebuild+commit de dist/ = cambio fantasma en prod.
- VITE_SUPABASE_URL/ANON_KEY ya en frontend/.env — no tocar.
- Censor de Hermes redacta JWTs largos: tokens vía /tmp + fetch desde browser (receta _27 §5).
- CLI: bloques shell con ;/#/regex disparan blocklist → UN comando simple o script .py.
- `npm run build`, nunca `npx vite build`.
- En local el selector muestra 14 ramas (B2B/POC locales git-ignored); en prod son 12. Normal.
- Emojis = cuadros en browser headless WSL (cosmético).
- refresh_token de Supabase = UN solo uso: regenerar magiclink cada sesión de prueba.

═══════════════════════════════════════════════════════════
PARTE VI — KEEP-ALIVE: código listo para pegar
═══════════════════════════════════════════════════════════

## Opción 1: .github/workflows/keepalive.yml (repo Leonardo1387/paso-cero-mvp)
```yaml
name: keepalive-supabase
on:
  schedule:
    - cron: "0 6 * * *"   # diario 06:00 UTC
  workflow_dispatch: {}
jobs:
  ping:
    runs-on: ubuntu-latest
    steps:
      - name: Ping PostgREST (cuenta como actividad API)
        run: |
          code=$(curl -s -o /dev/null -w "%{http_code}" \
            "${SUPABASE_URL}/rest/v1/?limit=1" \
            -H "apikey: ${SUPABASE_ANON_KEY}")
          echo "PostgREST root -> $code"
          [ "$code" = "200" ] || exit 1
        env:
          SUPABASE_URL: ${{ secrets.SUPABASE_URL }}
          SUPABASE_ANON_KEY: ${{ secrets.SUPABASE_ANON_KEY }}
```
SETUP (Leonardo, 2 min): repo Settings → Secrets and variables → Actions → New repository secret:
SUPABASE_URL y SUPABASE_ANON_KEY (los mismos de frontend/.env; la anon key es pública por diseño,
la protección es RLS). Luego Actions → keepalive-supabase → Run workflow (prueba manual).
NOTA: GET a la raíz de PostgREST devuelve el spec OpenAPI y cuenta como request API. Si Supabase
exigiera actividad de BD además de API, cambiar la URL a una tabla real pequeña:
"${SUPABASE_URL}/rest/v1/<tabla>?select=id&limit=1" (misma mecánica).

## Opción 2: cron local WSL (fallback; requiere máquina prendida)
crontab -e →
0 6 * * * curl -s -o /dev/null "https://<PROYECTO>.supabase.co/rest/v1/?limit=1" -H "apikey: <ANON_KEY>"
