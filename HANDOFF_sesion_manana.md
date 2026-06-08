CONTEXTO PARA NUEVA SESIÓN — Paso Cero (app abogado vial CDMX)
================================================================

QUÉ SOY / QUÉ QUIERO
- Proyecto RAG legal en ~/code/paso-cero. venv en ./venv. Salida en español.
- App Streamlit (app.py) usa search.py como motor de recuperación.
- Tengo un set de evaluación de 32 casos YA VALIDADO (tests/eval_gold.jsonl),
  todos conf=alta (15 confirmados con NotebookLM, 1 corregido: contramano=art 8).
- El corredor es tests/run_eval.py. Corre las 32 queries por el MISMO path que
  Streamlit e imprime PASS/FAIL + reporte en tests/_eval_report.txt.

ESTADO ACTUAL DEL EVAL (motor=router): 29/32 PASS | 3 FAIL
  FALLAN (los 3 son conf=alta = bugs reales de recuperación, no error del gold):

  1. lic_foraneas
     query : "no tengo licencia, mis placas son de fuera y me paro un policia"
     must  : 44, 62, 67   → faltan 62 y 67
     trajo : 4, 26, 29, 33, 44, 45, 46

  2. placas_foraneas
     query : "traigo placas de otro estado y el policia me quiere infraccionar"
     must  : 62           → falta 62
     trajo : 1, 4, 33, 35, 44, 45

  3. contramano
     query : "iba circulando en sentido contrario"
     must  : 8            → falta 8
     trajo : 6, 10, 11, 13, 30

PISTA CLAVE (no re-investigar de cero):
- El Art. 62 SÍ es recuperable: aparece en otras queries (grua_pago, sin_tarjeta,
  pago_multa, descuento_multa lo trajeron). O sea NO falta del índice; es que para
  las queries de "placas foráneas" no sube al top. Es problema de
  recuperación/ranking específico de esas queries, no de indexación.
- Art. 8 (sentido de circulación) tampoco sube en "iba en sentido contrario";
  trajo artículos de preferencia/estacionamiento en su lugar.
- Diagnóstico previo del caso foráneas está en:
  DIAGNOSTICO_router_vs_hibrido.md  (incluye que ESTRATEGIA_RAG=hibrido a veces
  sí traía 62/67 pero era inestable; el router —default de la app— falla siempre).

QUÉ QUIERO QUE HAGAS MAÑANA
1) Arreglar los 3 FAIL de recuperación con un fix GLOBAL (no parches palabra-por-
   palabra). Objetivo: 32/32 PASS sin romper los 29 que ya pasan.
2) Antes de tocar nada: propuesta clara con impacto + riesgos, y ESPERAR mi visto
   bueno. NO modificar app.py / search.py (ni ningún .py core) sin mi aprobación
   explícita.
3) Correr el eval ANTES y DESPUÉS de cualquier cambio para probar que sube y no baja.
   Comando: ./venv/bin/python tests/run_eval.py   (reporte: cat tests/_eval_report.txt)

REGLAS DE PRESUPUESTO (importantes)
- Bolsa A = tokens de razonamiento (Opus) que TÚ gastas depurando = ESCASO. No leer
  archivos enormes, no hacer corridas de prueba salvo que yo lo pida. Volcar dumps a
  archivo en vez de a tu contexto.
- Bolsa B = costo por query de la app (Haiku+Sonnet) = minúsculo, no me preocupa,
  pero soluciones que agreguen +N llamadas LLM/query tienen techo (unit economics).
- Prioridad: 1) app perfecta (cero alucinación + recall) > 2) costo/query > 3) ahorro
  de tokens de dev.

NO empieces a ejecutar fixes de inmediato. Primero leés el contexto, mirás los 3 FAIL,
y me presentás la propuesta global. Yo apruebo, y recién ahí aplicás.
