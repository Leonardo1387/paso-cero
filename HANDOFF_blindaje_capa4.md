HANDOFF — ATAJO DE ORIENTACIÓN RÁPIDA (Paso Cero) — Blindaje 4 capas + Gate CI
==============================================================================
Cierre de sesión: Junio 2026 | Modelo dev: Opus
PROPÓSITO DE ESTE ARCHIVO: que la PRÓXIMA sesión sepa el estado EXACTO sin
re-leer 10 archivos ni gastar API re-verificando. Léelo y arranca. Es el atajo.

──────────────────────────────────────────────────────────────────────────────
0. TL;DR — DÓNDE QUEDÓ TODO (1 párrafo)
──────────────────────────────────────────────────────────────────────────────
La pirámide de blindaje de 4 capas está COMPLETA y en verde. Nivel 2 (generación,
path real + Sonnet) corrió: 31/32 PASS. El único "FAIL" es un FALSO-FALLO de la
SUITE (regex de test demasiado tosco), NO una alucinación del cerebro — el cerebro
respondió correcto. El gate de CI ($0) está construido, probado en verde Y probado
en rojo (bloquea de verdad). La telemetría de cobertura está cableada al path de
producción (api.py). NADA del cerebro fue tocado. Falta: (a) que el usuario decida
si arregla el regex del 1 falso-fallo, (b) configurar "Wait for CI" en Railway.

──────────────────────────────────────────────────────────────────────────────
1. LA PIRÁMIDE DE BLINDAJE — ESTADO POR CAPA
──────────────────────────────────────────────────────────────────────────────
  CAPA                         COSTO   ESTADO        ARCHIVO
  ────────────────────────────────────────────────────────────────────────────
  1. Fuzzing paráfrasis        $0      ✅ VERDE      tests/blindaje_deterministic.py
  2. Invariantes legales       $0      ✅ VERDE      tests/blindaje_deterministic.py
  3. Nivel 2 (path+Sonnet)     $0.87   ✅ 31/32      tests/run_eval_generacion.py
  4a. Gate CI pre-deploy       ~$0     ✅ HECHO      tests/gate_predeploy.sh
  4b. Gate GitHub Actions      ~$0     ✅ HECHO      .github/workflows/predeploy_gate.yml
  4c. Telemetría cobertura     $0      ✅ HECHO      telemetria_cobertura.py (+ api.py)
  + Nivel 1 (trampas reales)   $0      ✅ VERDE      tests/probe_nivel1.py

──────────────────────────────────────────────────────────────────────────────
2. NIVEL 2 — RESULTADO DETALLADO (no re-correr; cuesta $0.87)
──────────────────────────────────────────────────────────────────────────────
  RESULTADO: 31/32 PASS  |  costo real $0.8690 USD  |  $0.0272/caso
  6 correcciones deterministas dispararon correctamente.
  Reporte completo: tests/_eval_generacion_report.txt

  EL ÚNICO "FALLO" = FALSO-FALLO (bug del TEST, no del cerebro):
    Caso: seguro_particular_multa
    Query: "Traigo mi coche particular sin póliza de seguro vigente... ¿Cuánto es
            la multa?"
    Respuesta del cerebro (CORRECTA): "...no hay remisión al depósito, solo multa
            económica... NO procede corralón... no te pueden llevar el vehículo."
    Por qué marca FAIL: la regla `no_debe_afirmar: /\bcorralon\b/` se diseñó para
            cazar la alucinación de mandar el coche al corralón. Pero el regex es
            tosco: dispara con el uso NEGADO y correcto ("no procede corralón").
    VEREDICTO: el cerebro acertó. La aserción del test es la que está mal.

  ARREGLO PROPUESTO (PENDIENTE DE TU OK — eval_generacion.jsonl es CEREBRO):
    Cambiar el patrón de ese caso de  /\bcorralon\b/  a algo que solo cace la
    AFIRMACIÓN, no la negación. Opción robusta:
      "no_debe_afirmar": ["(?<!no procede )(?<!no hay )(?:sera remitido|va) (?:al )?corralon",
                          "procede (?:el )?corralon"]
    O más simple y legible: exigir en `debe_afirmar` el substring "no procede" y
    quitar el regex tosco. RIESGO: editar el jsonl invalida formalmente la corrida;
    habría que re-correr ESE caso (~$0.03) para re-validar. Por eso requiere tu OK.
    NO lo toqué (regla dura: cerebro/jsonl no se edita sin aprobación).

──────────────────────────────────────────────────────────────────────────────
3. ARCHIVOS NUEVOS DE ESTA SESIÓN (todos CÁSCARA, cero cerebro)
──────────────────────────────────────────────────────────────────────────────
  NUEVOS:
   - telemetria_cobertura.py          módulo $0. registrar(query, resp, ciudad)
                                      loguea detectar_hechos() de cada query de
                                      PROD a 07-index/cobertura_log.jsonl. Marca
                                      cobertura_vacia=True (n_hechos==0) = candidato
                                      a punto ciego. resumen() da el backlog. CLI:
                                      ./venv/bin/python telemetria_cobertura.py
   - tests/gate_predeploy.sh          corre Nivel 1 + blindaje ($0). exit!=0 = ROJO
                                      = NO publicar. Stdlib puro (sin faiss/torch).
                                      Probado VERDE y probado ROJO (bloquea de a deveras).
   - .github/workflows/predeploy_gate.yml   CI: corre el gate en cada push/PR.

  EDITADOS (solo cáscara / aditivo):
   - api.py    +1 import + 2 líneas (telemetria_cobertura.registrar) en los DOS
               endpoints (/consulta y /consulta/voz), justo tras _procesar_query.
               NO toca _recuperar(), NO toca generar_respuesta(). Envuelto en
               try/except del módulo: nunca rompe el request. Sintaxis verificada.
   - .gitignore  ignora 07-index/cobertura_log.jsonl y generacion_log.jsonl (runtime).

  CEREBRO (PROHIBIDO): search.py, router/*.py, router/*.json, 07-index/embeddings/*,
   tests/eval_*.jsonl, modelo generador claude-sonnet-4-6 → INTACTOS. Cero cambios.

──────────────────────────────────────────────────────────────────────────────
4. QUÉ FALTA (siguiente sesión, ordenado)
──────────────────────────────────────────────────────────────────────────────
  [USUARIO DECIDE] 1. Falso-fallo seguro_particular_multa: aprobar el arreglo del
                      regex (sección 2). $0.03 re-validar ese caso. O dejarlo
                      documentado como falso-fallo conocido y seguir.
  [$0]            2. Commitear esta sesión. Los .py nuevos + api.py + workflow + gitignore.
                      Mensaje sugerido: "feat(blindaje): capa 4 - gate CI predeploy
                      + telemetria cobertura. Nivel2 31/32 (1 falso-fallo regex)."
                      EL USUARIO HACE LOS COMMITS (regla dura).
  [config, ~5min] 3. Railway: Settings -> activar "Wait for CI" (o marcar el check
                      gate-predeploy como Required en branch protection de main).
                      Con eso, un push con el gate ROJO NO se publica.
  [diferido]      4. Voz (STT/TTS) end-to-end, frontend real, ampliar eval a 40+
                      casos + prueba adversarial (prompt injection) antes del gate
                      de pago.

──────────────────────────────────────────────────────────────────────────────
5. COMANDOS — EL ATAJO OPERATIVO (memorízalos, no re-descubras)
──────────────────────────────────────────────────────────────────────────────
  # Gate $0 (correr SIEMPRE antes de deploy / commit de cierre):
  bash tests/gate_predeploy.sh                 # venv | exit 0 = verde
  PYTHON=python3 bash tests/gate_predeploy.sh  # como lo corre el CI

  # Probes $0 sueltos:
  ./venv/bin/python tests/probe_nivel1.py
  ./venv/bin/python tests/blindaje_deterministic.py

  # Backlog de puntos ciegos de PRODUCCIÓN (cuando haya tráfico real):
  ./venv/bin/python telemetria_cobertura.py    # imprime resumen JSON
  grep '"cobertura_vacia": true' 07-index/cobertura_log.jsonl   # las queries-hueco

  # Nivel 2 (CUESTA ~$0.87, 26-32 casos, ~12-18 min, stdout BUFFERIZADO en bg):
  ./venv/bin/python tests/run_eval_generacion.py
  #  ^ NO re-correr sin razón. Si lo lanzas en background, el stdout queda
  #    buffereado hasta el final (no es TTY): usa process(poll) y mira output_preview
  #    al exit, o revisa tests/_eval_generacion_report.txt.

  # Recuperación $0 (libre):
  ./venv/bin/python tests/run_eval.py

──────────────────────────────────────────────────────────────────────────────
6. REGLAS DURAS DEL USUARIO (no negociables)
──────────────────────────────────────────────────────────────────────────────
  - Salida SIEMPRE en español.
  - NUNCA editar cerebro (search.py, router/*, *.json del router, eval_*.jsonl,
    modelo generador) sin aprobación EXPLÍCITA. Presentar propuesta con
    impacto+riesgos y ESPERAR visto bueno. El usuario hace los commits.
  - Frustración #1: sobre-análisis. Fixes GLOBALES, no parches palabra-por-palabra.
  - Prioridad: app perfecta > costo/q > ahorro de dev.
