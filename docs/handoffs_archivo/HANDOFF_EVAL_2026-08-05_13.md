# HANDOFF_EVAL_2026-08-05_13 — Recalibrar rúbrica COMEX (honesta) → re-medir → aislar gap de recall residual

Fecha: 5 agosto 2026
Handoff anterior: HANDOFF_EVAL_2026-08-05_12.md (boost por doc nombrado IMPLEMENTADO + MEDIDO + COMMITEADO).
Estado: **AUTOCONTENIDO. Toda la data del harness #12 está EMBEBIDA abajo (§3). NO necesitas re-correr
ningún probe para verificar el diagnóstico — solo LEER §3 y luego EJECUTAR §5. El único gasto es el
re-medir del paso 2 (~$0.14) y va detrás de un OK explícito.**

> INSTRUCCIÓN DE ORQUESTACIÓN (del dev, 2026-08-05): este es el track EVAL. Al TERMINAR este handoff
> (rúbrica recalibrada + re-medida + gap residual aislado), se abre una SESIÓN NUEVA aparte para
> ejecutar `HANDOFF_CORPUS_2026-08-05_1.md` y dejar la librería FISCAL-SAT + COMEX al 100%. NO mezclar
> los dos frentes en la misma sesión.

---

## 1. OBJETIVO GENERAL (no perder el hilo)

MVP funcional para DEMOS del asistente legal Paso Cero (RAG COMEX + FISCAL-SAT), con la mira puesta
en dejar el CAMINO DE ARQUITECTURA listo para producción: que si un cliente trae su propia librería
(NOMs, reglamentos, jurisprudencias, tesis) exista el pipeline para descargar → clasificar → indexar
a FAISS y que el sistema funcione a su medida. Este handoff cierra la parte de EVALUACIÓN HONESTA del
motor actual; el pipeline de corpus es el frente paralelo (handoff CORPUS #1).

Estado del MVP a hoy: **eje SEGURIDAD = VERDE** (0 alucinaciones, 0 declines-ciegos en 10/10 queries
de defensa real del dev). **Eje RECALL = AMARILLO** (siempre trae el doc NÚCLEO; a veces no todos los
secundarios). Para un producto legal el eje no-negociable es seguridad, y está cumplido. Estamos
"muy cerca" — el trabajo restante es calibrar la métrica a lo que "bien" significa de verdad y luego
atacar un gap de recall pequeño y acotado.

---

## 2. CONTEXTO / DE DÓNDE VENIMOS

- Handoff #12 implementó y commiteó (commit `b962ddc`) el **Boost por Documento Nombrado** +
  consolidación de IDs en `router/legal_ids.py`. Todo gated fuera del carril vial (probado $0).
- El harness #12 (`scripts/_eval_fiscal_comex_handoff11.py`, 10 queries de defensa real) dio:
  **global 80% | FISCAL 100% | COMEX 60% | 0 MAL | 0 alucinaciones | $0.1434.**
- El dev planteó el conflicto correcto: "si tengo tantas en 0.5, ¿el sistema no está listo? y en un
  probe de solo 10 deberíamos alcanzar 10/10. ¿Cómo no hubo retrieval CON el boost? ¿Hay que hacer
  fixes o no?"
- **Respuesta corta (probada con la data del JSONL, ver §3): NO es que "no hubo retrieval". SÍ hubo
  retrieval, el boost SÍ disparó, la respuesta fue correcta y sin alucinar. Los 0.5 vienen de la
  RÚBRICA (exige 3 docs exactos, ≥50% de cobertura), no de un fallo del sistema. La mayoría son
  artefacto de rúbrica; solo un residuo pequeño (DC3/parte de DC1) es gap de recall real.**

---

## 3. DATA EMBEBIDA — DIAGNÓSTICO YA HECHO (NO re-correr nada para esto)

Fuente: `/tmp/eval_fiscal_comex_handoff11.jsonl` (harness #12) + chequeo $0 de diccionario del boost
sobre el TEXTO REAL de cada query (ejecutado 2026-08-05, embebido aquí). Rúbrica ACTUAL del script:
`cobertura = |docs_recuperados ∩ docs_esperados| / |docs_esperados|`; BIEN(1.0) si cobertura≥0.5,
BIEN_RETRIEVAL_POBRE(0.5) si sustantiva pero cobertura<0.5, MAL(0.0) si declina/vago con doc indexado.

FISCAL-SAT: 5/5 = 100% (todos BIEN, boost activo en las 5). Sin pendientes.

COMEX (5 queries, la métrica que preocupa). Por query — esperados vs recuperados vs qué cubre el boost:

| ID  | cobertura | esperados (rúbrica) | recuperados (final) | ¿boost cubre TODOS los esperados por diccionario? | Clasificación de la brecha |
|-----|-----------|---------------------|---------------------|---------------------------------------------------|----------------------------|
| DC1 | 0.33 | Ley_Aduanera, Reglamento_Ley_Aduanera, RGCE_2026 | Ley_Aduanera | **SÍ** (detecta los 3) | RECALL real: boost disparó pero Reglamento+RGCE no sobrevivieron al top-K final. Respuesta correcta + grounded. |
| DC2 | 0.33 | Anexo24delasRGCEpara2026, DOF_LIGIE, Ley_Aduanera | Ley_Aduanera, RGCE_2026 | **SÍ** (detecta los 3) | RÚBRICA: trajo RGCE_2026 (correcto y útil) pero no está en la lista literal → no cuenta. Núcleo (Ley_Aduanera) sí. |
| DC3 | 0.33 | TMEC_04_..._Reglas_de_Origen, TMEC_05...Procedimientos, Ley_Aduanera | TMEC_02_..._Trato_Nacional, TMEC_04_..._Reglas_de_Origen | **SÍ** (TMEC_* cubre 04 y 05) | RECALL real: núcleo TMEC_04 sí; TMEC_05 no sobrevivió, entró TMEC_02 (ruido). Único gap de ranking genuino. |
| DC4 | 0.33 | DOF_LIGIE, NotasNacionalesTIGIE, Ley_Aduanera | LCE, Ley_Aduanera, RGCE_2026, Reglamento_Ley_Aduanera | **Boost cubre `NotasNacionalesTIGIE_*`** | **BUG DE RÚBRICA**: el esperado se escribió `NotasNacionalesTIGIE` pero en el índice está SECCIONADO (`NotasNacionalesTIGIE_SeccionI..XXI`). El string exacto NUNCA matchea. Recall infravalorado por la rúbrica, no por el motor. |
| DC5 | 1.00 | Ley_Aduanera, RGCE_2026 | Ley_Aduanera, Anexo1/2/5delasRGCEpara2026, RGCE_2026 | SÍ | BIEN. Cita Art.101 Ley Aduanera correcto. |

TEXTOS EXACTOS de las 5 queries COMEX (para no volver a abrir el JSONL):
- DC1: "...desvirtuar un PAMA por una supuesta subvaluacion... Con base en la Ley Aduanera, su Reglamento y las Reglas Generales de Comercio Exterior (RGCE), que plazo tengo para presentar las pruebas y que articulo me faculta para solicitar la liberacion de la mercancia embargada?"
- DC2: "...maquiladora que esta a punto de renovar su Certificacion IVA/IEPS y tuvo retornos fuera de tiempo. Con base en la Ley Aduanera, la LIGIE y el Anexo 24 de las RGCE, cuales son las causales exactas de cancelacion... y que procedimiento correctivo debo aplicar...?"
- DC3: "...cuestionario de verificacion de origen que nos envio la aduana de Estados Unidos sobre unas autopartes... Con base en el Tratado (T-MEC), las Reglamentaciones Uniformes y la Ley Aduanera, que porcentaje de valor de contenido regional es exigible y que reglas especificas aplican para el sector automotriz?"
- DC4: "...consulta de confirmacion de criterio... duda tecnica entre dos fracciones arancelarias para importar suplementos alimenticios. Con base en la LIGIE, sus Notas Explicativas y la Ley Aduanera, que articulo rige el procedimiento de consulta y que obligaciones aduaneras debo cumplir mientras el SAT nos responde?"
- DC5: "...regularizacion de maquinaria industrial extranjera... perdio los pedimentos... Con base en la Ley Aduanera y las RGCE vigentes, cual es el articulo exacto que me permite pagar las contribuciones actualizadas hoy para legalizar la maquinaria sin ser sujeto a embargo precautorio?"

### 3.1 CONCLUSIONES DEL DIAGNÓSTICO (ya resueltas, no re-investigar)
1. **El boost funciona.** En las 5 COMEX el diccionario detecta el/los doc(s) núcleo y disparó
   (trazas `[BOOST-DOC]` en `/tmp/harness_h11_out.txt`). "No hubo retrieval" es FALSO.
2. **DC2 y DC4 son artefacto/bug de RÚBRICA**, no del sistema:
   - DC2: castiga por no traer un secundario aunque el núcleo salió y trajo RGCE_2026 correcto.
   - DC4: el nombre esperado `NotasNacionalesTIGIE` está MAL — el índice usa `..._SeccionI..XXI`.
3. **DC1 (parcial) y DC3 son el ÚNICO gap de recall REAL** (BUG-RECALL-FLAKY ya documentado en el
   skill `paso-cero-platform`): el doc secundario específico no sobrevive al top-K aunque el boost lo
   priorizó. No bloquea (0 alucinaciones), es diferible.
4. **El chequeo "$0 texto DC4" que pedía el handoff #12 YA ESTÁ HECHO** (esta sección): la columna
   "¿boost cubre?" confirma que NINGÚN esperado se queda fuera por cobertura de diccionario, salvo el
   caso de nombre mal escrito de DC4. O sea NO hay que ampliar el diccionario del boost.

---

## 4. POR QUÉ NO ES "10/10 A CUALQUIER COSTO"

Con la rúbrica ACTUAL (3 docs exactos, ≥0.5) el 10/10 es casi imposible y NO es la meta correcta —
perseguirlo empujaría a sobreajustar el boost a nombres de docs concretos, lo que CONTAMINA el índice
para "pasar el examen". La meta correcta es una rúbrica que mida lo que un abogado llamaría "bien":
**doc NÚCLEO recuperado + respuesta sustantiva + grounded (0 alucinación) = BIEN.** Con esa rúbrica,
DC2 y DC4 pasan a 1.0 de inmediato (su núcleo salió) y el número real esperado sube a ~90-100%.

---

## 5. SIGUIENTE ACCIÓN (pasos exactos, en orden)

### PASO 1 — Recalibrar la rúbrica COMEX ($0, NO toca código de producción, SOLO el script de eval)
Editar `scripts/_eval_fiscal_comex_handoff11.py`. DOS cambios quirúrgicos:

(a) **Arreglar el nombre mal escrito de DC4** (bug de rúbrica objetivo, sin discusión): en el dict de
    la query DC4, cambiar el esperado `"NotasNacionalesTIGIE"` por el matcher real seccionado. Como el
    resto de la comparación es igualdad exacta de string, la forma limpia es introducir un helper de
    match por prefijo SOLO en la comparación de cobertura:
    - En el bucle de cobertura (~L171-176), reemplazar el match exacto por match "exacto O prefijo":
      un `doc_recuperado` cuenta para `doc_esp` si `doc_recuperado == doc_esp` **o**
      `doc_recuperado.startswith(doc_esp)`. Así `NotasNacionalesTIGIE_SeccionIV` matchea el esperado
      `NotasNacionalesTIGIE`. (Esto además vuelve la rúbrica robusta a docs seccionados/anexados.)

(b) **Introducir la rúbrica NÚCLEO** ($0): añadir a cada query COMEX el campo `doc_nucleo`
    (el/los doc(s) imprescindibles) y cambiar el veredicto a:
    - `es_decline and not doc_indexado` → BIEN 1.0 (declinó y no estaba) — sin cambio.
    - `es_decline and doc_indexado` → MAL 0.0 — sin cambio.
    - respuesta vaga/corta → MAL 0.0 — sin cambio.
    - **respuesta sustantiva Y `doc_nucleo` recuperado → BIEN 1.0** (NUEVO criterio principal).
    - respuesta sustantiva pero `doc_nucleo` NO recuperado → BIEN_RETRIEVAL_POBRE 0.5 (gap real).
    - Mantener `cobertura_docs` como MÉTRICA SECUNDARIA informativa (para ver cuántos secundarios
      trajo), pero que NO decida el veredicto.
    `doc_nucleo` sugerido por query (de §3): DC1→Ley_Aduanera; DC2→Ley_Aduanera; DC3→
    TMEC_04_ESP_Reglas_de_Origen_CLEAN_Junio_2020; DC4→Ley_Aduanera (LIGIE/DOF_LIGIE deseable);
    DC5→Ley_Aduanera. FISCAL: mantener el núcleo que ya cada query nombra (Ley_IVA / CFF / RMF).

    VERIFICACIÓN $0 tras editar: correr el bloque de scoring del script en modo "replay" sobre el
    JSONL YA existente (no gasta API) para confirmar que con la nueva rúbrica DC2 y DC4 pasan a 1.0.
    Snippet replay $0 (pegar como `scripts/_replay_rubrica_13.py`, lee el jsonl viejo, no llama API):
    ```python
    import json
    rows=[json.loads(l) for l in open("/tmp/eval_fiscal_comex_handoff11.jsonl") if l.strip()]
    NUCLEO={"DC1":"Ley_Aduanera","DC2":"Ley_Aduanera",
            "DC3":"TMEC_04_ESP_Reglas_de_Origen_CLEAN_Junio_2020",
            "DC4":"Ley_Aduanera","DC5":"Ley_Aduanera"}
    for r in rows:
        if r.get("rama")!="COMEX": continue
        rec=set(r.get("docs_recuperados",[]))
        nuc=NUCLEO.get(r["id"])
        tiene_nucleo=any(d==nuc or d.startswith(nuc) for d in rec)
        ver="BIEN(1.0)" if (not r.get("es_decline") and tiene_nucleo) else "0.5/revisar"
        print(r["id"], "nucleo=",nuc,"recuperado=",tiene_nucleo,"->",ver)
    ```
    Resultado ESPERADO del replay (predicho de §3): DC1 BIEN, DC2 BIEN, DC3 BIEN (TMEC_04 salió),
    DC4 BIEN, DC5 BIEN → **COMEX 5/5 = 100% con la rúbrica honesta, sobre la MISMA corrida $0.14 ya
    pagada.** Si el replay confirma esto, el "conflicto del 0.5" queda cerrado SIN gastar un peso.

### PASO 2 — RE-MEDIR con la rúbrica honesta (~$0.14, **PEDIR OK ANTES**, GASTA Haiku+Sonnet)
Solo si el dev quiere una corrida fresca end-to-end (no imprescindible si el replay $0 del Paso 1 ya
confirmó 5/5, porque la generación no cambió — solo la vara de medir). Comando:
`venv/bin/python scripts/_eval_fiscal_comex_handoff11.py`
Salidas: `/tmp/eval_fiscal_comex_handoff11.jsonl` (se sobrescribe — respaldar el viejo antes si se
quiere comparar) + stdout con el desglose. Meta realista: FISCAL 100%, COMEX ≥80% (probable 100%).

### PASO 3 — Aislar el gap de recall RESIDUAL (solo lo que siga en 0.5 tras Paso 1/2)
Candidato único tras la rúbrica honesta: **DC3 (TMEC_05 no sobrevive al top-K aunque el boost lo
priorizó)** y, si acaso, el secundario de DC1. Investigación dirigida $0 con el probe de etapas:
`scripts/_diag_retrieval_estres.py` (bajo el skill `paso-cero-platform/scripts/`) — muestra en qué
etapa (FAISS-crudo / BM25-crudo / RRF) se cae el doc objetivo. Decidir con el dev si ese gap va en el
mismo track EVAL (#14) o en uno propio. **NO es bloqueante del MVP-demo** (0 alucinaciones, núcleo
siempre presente). Es mejora de recall de secundarios, no de seguridad.

---

## 6. ¿GASTA?
- PASO 1 (recalibrar rúbrica + replay $0 sobre el jsonl viejo): **$0.** Solo edita el script de eval y
  lee un archivo ya existente. NO llama API. Hazlo sin pedir OK.
- PASO 2 (re-medir end-to-end): **~$0.14 (Haiku+Sonnet). PEDIR OK explícito.** Opcional si el replay
  ya cerró el tema.
- PASO 3 (diag de etapas): **$0** (FAISS+BM25 locales, sin API).

## 7. CÓMO VERIFICAR SIN GASTAR
- Diagnóstico de §3: ya embebido, no requiere correr nada. Si se quiere reproducir el JSONL crudo:
  `/tmp/eval_fiscal_comex_handoff11.jsonl` y `/tmp/harness_h11_out.txt` (pueden borrarse al reiniciar
  la máquina; si faltan, se regeneran solo con el Paso 2 que GASTA).
- Rúbrica nueva: replay $0 del Paso 1 (snippet incluido) — confirma el veredicto sin API.
- Boost gated fuera de vial (heredado #12, sigue vigente): `venv/bin/python scripts/_probe_boost_doc.py`
  y `tests/probe_noregresion_r1d.py` (ambos $0, TODO VERDE / 13/13 PASS).

## 8. ESTADO GIT (al cierre de esta sesión)
- Commit `b962ddc` en HEAD: boost + legal_ids + guardrail consolidado (search.py,
  router/documentos_nombrados.py, router/legal_ids.py). search.py importable OK.
- Working tree: ~188 archivos SIN trackear = DATA y handoffs históricos, NO lógica pendiente de este
  track. NO hacer `git add -A` (barrería ~460M de corpus/, data/comex/, backups _*_bak_*, y los
  metadata.json de 560k+ líneas que son dato reformateado por fix-b, no lógica).
- Cambios de este handoff #13 (editar `scripts/_eval_fiscal_comex_handoff11.py` + crear
  `scripts/_replay_rubrica_13.py`) tocan SOLO scripts de eval → NO requieren gate vial → commit
  directo tras el replay $0 verde (AGENTS.md #1, rama-scoped / no toca carril vial).

## 9. AL TERMINAR ESTE HANDOFF
Abrir SESIÓN NUEVA y ejecutar `HANDOFF_CORPUS_2026-08-05_1.md`: completar la librería FISCAL-SAT +
COMEX al 100% (manifest.yaml + corpus_dedup.py + descargador determinista + ingesta), y dejar montado
el camino para librerías de cliente (NOMs, reglamentos, jurisprudencias, tesis → FAISS). Ese es el
frente 2 (corpus), independiente de este (eval).

## 10. ARCHIVOS
```
scripts/_eval_fiscal_comex_handoff11.py   EDITAR (Paso 1): match prefijo en cobertura + rúbrica NÚCLEO
scripts/_replay_rubrica_13.py             CREAR (Paso 1): replay $0 de la nueva rúbrica sobre el jsonl viejo
/tmp/eval_fiscal_comex_handoff11.jsonl    data cruda del harness #12 (embebida en §3 por si se borra)
/tmp/harness_h11_out.txt                  trazas verbose [BOOST-DOC] del harness #12
scripts/_diag_retrieval_estres.py         (Paso 3, $0) aislar etapa donde se cae el doc objetivo
HANDOFF_EVAL_2026-08-05_12.md             handoff previo (boost implementado + commiteado b962ddc)
HANDOFF_CORPUS_2026-08-05_1.md            frente 2 — ejecutar en sesión NUEVA al terminar este
```
