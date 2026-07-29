# INSTRUCTIVO — QUÉ NECESITA EL SISTEMA PARA FUNCIONAR AL 100%
## Paso Cero — RAG jurídico | Fecha: 2026-07-29

> Dos preguntas del usuario que este documento responde:
>   (1) ¿Qué necesita el sistema para operar de forma confiable?
>   (2) ¿Con qué "librería" (documentación jurídica) queda un cerebro al 100% por materia?
> "Confiable" aquí = responde con cita exacta cuando SÍ tiene la fuente, y DECLINA
> honestamente (sin alucinar) cuando NO la tiene.

---

## PARTE A — REQUISITOS TÉCNICOS (software / entorno)

### A.1 Entorno de ejecución
- Python venv en `paso-cero/venv` (system-site-packages). Todo corre con `venv/bin/python`.
- Modelo de embeddings LOCAL: `paraphrase-multilingual-MiniLM-L12-v2` (384d, cacheado). $0 por query.
- LLMs (API Anthropic, librería `anthropic` — NO `openai`):
    * Haiku  -> Step-Back QE + reranker batch + evaluador de suficiencia (barato).
    * Sonnet -> `claude-sonnet-4-6`, generación final grounded (el costo principal).
- Índice por cerebro: FAISS `IndexFlatIP` + BM25 léxico (rank-bm25). Búsqueda híbrida + RRF.
- Frontend: Streamlit en :8501 (app.py). Entry point RAG: `search.buscar_con_evaluacion()`.

### A.2 Variables de entorno (.env)
- `ANTHROPIC_API_KEY` (producción; sin ella la generación se degrada a error grounded, no alucina).
- (MP / pagos: ver USER PROFILE — token de PRODUCCIÓN, no test).

### A.3 Pipeline de ingesta (para agregar cualquier documento nuevo)
```
Nivel 1  corpus/<RAMA>/raw_pdfs/    (PDF fuente, verificado por encabezado "Última Reforma DOF")
   |     01-ocr/                     (OCR/extracción de texto)
   v     05-chunks/                  (chunking: ~1400 chars, corte por artículo, min 80 chars)
Nivel 3  07-index/<CEREBRO>/         (embeddings + FAISS + BM25 + quality gates)
```
Regla de dinero del proyecto: editar archivos = $0. Reindex/evals/Sonnet = GASTA -> pedir OK.

### A.4 Lo que hace CONFIABLE al sistema (anti-alucinación) — YA IMPLEMENTADO
1. Generación GROUNDED: el prompt obliga a Sonnet a responder SOLO con los chunks recuperados.
2. Evaluador de suficiencia (Haiku): juzga si el contexto alcanza; si no, dispara segunda búsqueda.
3. Guardrail interceptor: bloquea/enruta respuestas sin respaldo antes de mostrarlas.
4. Blindaje anti-cache-envenenado: los errores NUNCA se cachean como si fueran respuesta válida.
-> IMPLICACIÓN: si una materia NO tiene el documento en el cerebro, el diseño correcto es que
   el sistema DIGA "no cuento con esa fuente", no que invente. Eso es justo lo que las pruebas
   con jurisprudencia validan.

---

## PARTE B — LA "LIBRERÍA" POR MATERIA (qué documentación = cerebro confiable)

### Principio: NO es un cuento de nunca acabar. Hay un TECHO definible por materia.
Un cerebro NO necesita "todo el derecho mexicano". Necesita el **núcleo normativo cerrado**:
Ley + su Reglamento + las Reglas administrativas vigentes del año (RGCE/RMF) + tratados aplicables.
Eso es FINITO y se actualiza, no crece infinito. La jurisprudencia es una CAPA APARTE (Parte C).

### B.1 COMEX / ADUANERO  — [CERRADO para el MVP]
Ley Aduanera + Reglamento · LCE · LCPAF · LIGIE/TIGIE · RGCE 2026 · IMMEX + Decreto ·
Carta Porte 3.1 · T-MEC (34 caps + anexos + cartas) · (compartidas: CFF, LIVA, LIEPS, LFD, RMF).
Gap conocido: Anexo 2.4.1 SE (Acuerdo de NOMs) NO indexado; notas explicativas LIGIE parciales.

### B.2 FISCAL / SAT — [CERRADO para el MVP]
CFF + Reglamento · LIVA + Reglamento · LIEPS + Reglamento · LISR + Reglamento · LFD ·
Ley del SAT · Ley Antilavado (LFPIORPI) · RMF 2026.
Gap conocido: impuestos locales (ISN/nómina estatal) fuera de corpus federal (documentado, no bug).

### B.3 LABORAL — [PARCIAL]
LFT · LSS · LINFONAVIT · LISSSTE · LFTSE · NOM-035-STPS. (índice a rebuild con faltantes).

### B.4 CORPORATIVO / MERCANTIL — [corpus listo, SIN índice]
LGSM · CCom · LGTOC · LMV · LIE · LFPPI · LFCE · LCM · LGSC · LIC · CFPC.

### B.5 CONSTITUCIONAL / AMPARO — [pendiente]
CPEUM · Ley de Amparo · LFPCA · LOPJF · LFPA.

### B.6 CIVIL · ADMINISTRATIVO · SEG. SOCIAL · PENAL — [pendiente, ver AUDITORIA §3]

> Detalle exhaustivo de leyes faltantes + URLs de descarga: `AUDITORIA_LIBRERIA_JURIDICA_2026-07-28.md`.

---

## PARTE C — JURISPRUDENCIA / SENTENCIAS / CRITERIOS: LA GRAN DECISIÓN

Pregunta del usuario: "¿para un cerebro al 100% tengo que agregar jurisprudencias, sentencias,
amparos, criterios TFJA? Parece un cuento de nunca acabar."

### C.1 Respuesta honesta: son DOS PRODUCTOS distintos, no uno.
- **Cerebro NORMATIVO (Partes B)**: leyes + reglamentos + reglas. FINITO, se actualiza vía DOF.
  Ya responde el 80% del valor para el abogado ("dame el fundamento y el cómo hacerlo hoy").
- **Capa JURISPRUDENCIAL**: tesis/jurisprudencias SCJN+TCC, sentencias TFJA, criterios PRODECON.
  Es un corpus VIVO, enorme y con reglas propias (vigencia, contradicción, superación de criterios).

### C.2 NO necesitas 15 años de antigüedad. Criterio de carga:
1. **Vigencia**: en México una jurisprudencia puede ser SUPERADA o INTERRUMPIDA. Cargar histórico
   ciego es peligroso: el sistema citaría criterios ya muertos. Peor que no tenerlos.
2. **Regla práctica de corte**: jurisprudencia FIRME y VIGENTE, priorizando la 10ª y 11ª Época
   (2011 en adelante, tras la reforma constitucional de amparo). Anterior solo si sigue vigente
   y es citada activamente. NO metas por metros; mete por relevancia a las materias vendidas.
3. **Fuente y frescura**: Semanario Judicial de la Federación (SCJN), boletines TFJA, criterios
   sustantivos PRODECON. Estos tienen publicación periódica -> encajan en el pipeline DOF/monitor.
4. **Marcado obligatorio**: cada tesis indexada DEBE llevar metadata de época, tipo (jurisprudencia
   vs tesis aislada), y estatus (vigente/superada). Sin eso, no se indexa.

### C.3 Recomendación de arquitectura
- Mantener jurisprudencia en un **cerebro SEPARADO por materia** (p.ej. `JURIS-FISCAL`,
  `JURIS-COMEX`), NO mezclada con el normativo. Así el generador cita "Ley dice X (fundamento)"
  y, aparte y opcional, "criterio judicial Y (apoyo)" — y puede declinar la segunda sin ensuciar
  la primera.
- MIENTRAS no exista esa capa: el comportamiento correcto es DECLINAR ("no cuento con jurisprudencia
  indexada sobre este punto"). Esto es exactamente lo que las pruebas del batch original verifican.

### C.4 El sistema DOF/monitor y la jurisprudencia
El monitor (dof-pipeline) actualiza el cerebro NORMATIVO con cambios de leyes/reglas a nivel
federal. Para jurisprudencia se necesita un colector análogo apuntando al Semanario Judicial /
boletines TFJA. Es una EXTENSIÓN del mismo patrón, no un sistema nuevo. Alcance federal por defecto;
lo local (estatal/municipal) solo si un cliente de esa jurisdicción lo paga (ver ORDEN_MAESTRO §4).

---

## PARTE D — DEFINICIÓN OPERATIVA DE "100% CONFIABLE"

Un cerebro está "al 100%" para venta cuando cumple TODAS:
1. Núcleo normativo de su materia CERRADO e indexado (Parte B).
2. quality_gates ok, sin chunks rotos, citas de artículo correctas (spot-check verde).
3. Ante una pregunta cuya fuente SÍ tiene -> responde con cita exacta.
4. Ante una pregunta cuya fuente NO tiene (p.ej. jurisprudencia aún no cargada) -> lo DICE,
   no inventa. (Confiabilidad = honestidad, no omnisciencia.)
5. Harness de no-regresión verde.

"100%" NO significa "tiene toda la ley y toda la jurisprudencia del país". Significa "dentro de su
alcance declarado es exacto, y fuera de su alcance es honesto". Ese es el estándar vendible.
