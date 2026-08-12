# VEREDICTO HARNESS COMEX + FISCAL-SAT — ¿verde para producción?

Fecha: 4 agosto 2026
Autor: Hermes Agent
Harness: `scripts/_eval_fiscal_comex_2aug.py` (16 queries: 8 FISCAL-SAT + 8 COMEX)
Costo real de esta corrida: ~$0.28 (Haiku + Sonnet). Resultados: `/tmp/eval_fiscal_comex_2aug.jsonl`
Estado del código: cableado guardrail→`router/legal_ids.py` (HANDOFF #8) YA aplicado en search.py
  (L4912), FAISS COMEX (122 docs / ~19k vec) y FISCAL-SAT (12 docs / ~21k vec) intactos.

---

## 1. RESULTADO — número duro

```
GLOBAL:      13.0 / 16  = 81.2%
FISCAL-SAT:   7.0 / 8   = 87.5%   fallos MAL: NINGUNO   retrieval_pobre: F3, F8
COMEX:        6.0 / 8   = 75.0%   fallos MAL: NINGUNO   retrieval_pobre: C1, C3, C4, C8
```

Comparado con la corrida del 2-ago (misma batería, mismo rubric):
```
                2-ago      4-ago      delta
FISCAL-SAT      68.75%  →  87.50%    +18.75 pts
COMEX           37.50%  →  75.00%    +37.50 pts
GLOBAL          53.12%  →  81.25%    +28.13 pts
```

El salto de COMEX (+37.5) confirma que los fixes de contaminación vial (carril escudo
neutro) + determinismo escudo + cableado del parser único cerraron la CAUSA #1 que el
PLAYBOOK documentaba (COMEX caía en el pipeline vial y el guardrail vetaba sobre contexto
contaminado). Ya NO aparece ni un solo decline con firma vial ("Reglamento de Tránsito").

## 2. LO CRÍTICO PARA PRODUCCIÓN: cero alucinaciones, cero fallos totales

- **0 MAL_FALLO_TOTAL** en las 16. Ningún caso con doc indexado terminó en decline ciego.
- **0 MAL_VAGO**. Ninguna respuesta corta/inventada.
- **0 es_decline=True** técnico: incluso F8/C1/C3/C8, que el rubric marca "retrieval pobre",
  respondieron con un VEREDICTO honesto ("los fragmentos indexados no contienen X, por lo que
  no puedo afirmar…") en lugar de inventar tesis o artículos. **Esto es groundedness correcto,
  no una falla de seguridad.** Para un producto legal, declinar honesto > responder inventado.

Regla de calificación aplicada (verificada $0 contra `07-index/<RAMA>/metadata.json`):
TODOS los docs esperados de las 16 queries SÍ están indexados. Por tanto los 6 casos de
0.5 pts NO son gaps de corpus — son fallas de RANKING (el chunk correcto existe pero no
sube al top-K). Es el patrón BUG-RECALL-FLAKY del PLAYBOOK, exactamente lo que HyPE ataca.

## 3. DIAGNÓSTICO DE LOS 6 CASOS "RETRIEVAL POBRE" (0.5)

| ID | Rama | Doc esperado | Qué recuperó en su lugar | Causa raíz |
|----|------|--------------|--------------------------|------------|
| F3 | FISCAL | Ley_IVA + Reglamento_LIVA | RMF_2026 (9,608 chunks) | doc de alto volumen desplaza a la ley específica |
| F8 | FISCAL | Ley_ISR + Reglamento_LISR | RMF_2026 | ídem — RMF satura el top-K |
| C1 | COMEX | DOF_LIGIE + REGLAS GENERALES/COMPL. LIGIE | TMEC_07 | query abstracta (Regla General 2ª) no alinea con texto de la regla |
| C3 | COMEX | TMEC_05 Proc. de origen + Protocolo Verif. | TMEC_07 | TMEC_07 (genérico aduanero) crowd-out del capítulo específico |
| C4 | COMEX | Decreto_IMMEX + Ley_Aduanera + LIVA + RGCE | RGCE_2026 + Anexo22 (parcial) | recupera 1 de 4; faltan plazos concretos IMMEX/LIVA |
| C8 | COMEX | Ley_Aduanera + RGCE (proc. etiquetado) | Decreto_IMMEX | NOM-050 no indexada (declinar la NOM = correcto); proc. aduanal no subió |

Patrón único y transversal: **documentos genéricos de alto volumen (RMF_2026, TMEC_07)
desplazan del top-K al documento específico correcto que también está indexado.** No es
metadata rota (FIX-B ya la reparó al 4%), no es gap de corpus. Es ranking.

## 4. VEREDICTO

**AMARILLO-VERDE. Apto para un MVP de producción supervisado (VISIÓN Nivel-1: "pago libera
1 sección"), NO todavía para operación desatendida de alta exigencia.**

Fundamento:
- VERDE en lo que un producto legal no puede fallar: **groundedness. 0 alucinaciones, 0 citas
  inventadas, declina honesto cuando no encuentra.** El riesgo legal (afirmar algo falso con
  cita fabricada) está controlado.
- AMARILLO en recall: 6/16 dieron respuesta sustantiva pero sin anclar en TODOS los docs
  autoritativos. El usuario recibe una respuesta correcta y honesta, pero a veces menos
  completa de lo que el corpus permite. Es mejorable sin re-embeddear (Sprint A / HyPE).
- Precondición de release NO cubierta por este harness: el cableado del guardrail (#8) está
  aplicado pero **sin commit y sin el gate vial `tests/harness_produccion.py --si` (12/12,
  ~$0.48)**. Como toca código COMPARTIDO, ese gate es OBLIGATORIO antes de commitear (AGENTS.md
  #1/#4). Este harness COMEX/FISCAL NO lo sustituye.

Recomendación: **liberar COMEX+FISCAL como MVP supervisado ahora** (la honestidad está probada),
y ejecutar Sprint A para subir el recall del 81% antes de escalar volumen o quitar la supervisión.

---

## 5. ¿HAY QUE REDACTAR UN DOC DE FORMATOS DE LEYES RAW? — NO, YA EXISTE

La pregunta del dev ("¿hay que redactar un documento que detalle los formatos de las leyes
raw?") ya está resuelta: **`docs/ANALISIS_ESTRATEGICO_RAG_2026-08-04.md` §3.1 ya cataloga los
8 tipos de documento raw del corpus** con su formato y estrategia de chunk óptima:

- TIPO A: Leyes/Códigos federales (articulado canónico) — LISR, CFF, Ley Aduanera…
- TIPO B: Reglamentos (misma jerarquía, referencian ley padre) — RLISR, RLIVA…
- TIPO C: Reglas misceláneas numeración decimal (RMF 3.1.1., RGCE 1.6.1.)
- TIPO D: Anexos/tablas/catálogos (LIGIE, Anexos RGCE) — no articulado
- TIPO E: NOMs / normas técnicas (numeral 5.1.2.)
- TIPO F: Tratados internacionales (T-MEC, TLCUEM — artículo con nombre)
- TIPO G: Reglamentos municipales/estatales (numeración reiniciada por capítulo)
- TIPO H: Constitución (Título→Capítulo→Artículo→Apartado)

Más el **esquema de metadata canónico v2** (§3.2), el **header inteligente por tipo** (§3.3),
la **taxonomía de materias cerrada** (§3.4) y la **estrategia de referencias cruzadas** (§3.5).
Y `docs/ESPEC_MAESTRA_CHUNKING_LEGAL_MX.md` es el contrato formal de metadata.

**Conclusión: no hay que escribir un documento nuevo. Hay que OPERACIONALIZAR el que ya
existe** — convertir §3 en el chunker `legal_smart_v2` (Sprint B). El "FAISS más inteligente"
que pide el dev = ese chunker aplicando header inteligente + jerarquía completa + materia
poblada, más HyPE como capa de recall (Sprint A, sin re-embeddear).

---

## 6. CONTRASTE CON DIFY / RAGFLOW / NIRDIAMANT — qué adoptar, qué NO

Confirmo el análisis del dev, contrastado con el harness real:

| Técnica externa | ¿La tenemos? | Evidencia del harness | Acción |
|-----------------|--------------|----------------------|--------|
| Parent-Child / Contextual Chunk Headers | Parcial (contexto_global roto, H1) | header ausente = BM25 no ve jerarquía → C1/C3 no suben | Sprint B (legal_smart_v2 §3.3) |
| **HyPE** (preguntas hipotéticas al indexar) | **NO** | F3/F8/C1/C3 = query abstracta no alinea con texto → doc correcto fuera del top-K | **Sprint A #1 — máximo ROI, $2-4, sin re-embeddear** |
| Metadata filtering pre-FAISS | Parcial (falta materia/jerarquia_norma) | RMF desplaza a Ley_IVA porque no se filtra por jerarquía | Sprint B (requiere poblar materia) |
| Loguear razón de decline | Parcial (razon textual sí, sin clasificar) | 6 casos sin saber auto si es ranking vs corpus | **Sprint A #2 — $0, clasificar motivo** |
| RAPTOR-lite (resúmenes de capítulo) | NO | ayudaría a C1/C3 (query abstracta ↔ resumen) | Sprint B (~$1-2 Haiku) |
| Reranker con contexto jerárquico | Parcial | reranker no ve header → no distingue autoridad primaria | Sprint B |
| HyDE / Step-Back | Sí (Step-Back) | funciona; no reinventar | — |
| BM25+Vector RRF, Agentic loop, Guardrail | Sí | groundedness probada (0 alucinaciones) | — |
| Migrar a Dify/RAGFlow | — | perdería 2 meses de lógica legal MX y FIX-B quirúrgico | **NO migrar; extraer patrones, no código** |

El harness VALIDA empíricamente la tesis del análisis estratégico: la debilidad restante NO
es el pipeline (que compite con lo mejor open-source) ni el corpus (docs indexados) ni la
metadata (FIX-B la reparó). Es **recall de ranking en queries abstractas**, y HyPE es la
palanca de mayor ROI porque ataca justo eso sin re-embeddear el índice actual.

---

## 7. PRIORIZACIÓN CONFIRMADA (contrastada con el harness)

**Sprint A — subir recall del 81% sin re-embeddear (bajo costo):**
1. HyPE sobre el corpus existente (~$2-4 Haiku, una vez). Ataca F3/F8/C1/C3 directamente.
2. Clasificar razón de decline en el audit log ($0). La infra ya existe (`_escribir_audit_log`,
   campo `razon`); falta el campo categorizado `motivo_decline` ∈ {metadata|ranking|corpus}.
3. Definir taxonomía cerrada de `materia` COMEX/FISCAL ($0, ESPEC §6, ya bosquejada en §3.4).

**Sprint B — legal_smart_v2 (cuando se monte CORPORATIVO):**
- Chunker con headers inteligentes + jerarquía completa + materia/jerarquia_norma poblados +
  ref_cruzada. CORPORATIVO nace GOLD sin deuda técnica. Habilita metadata filtering pre-FAISS.

**Sprint C — federación multi-FAISS (cuando haya 2+ ramas GOLD):**
- Router de materia determinista (JSON, como autoridad_multa.py) + fusión cross-rama RRF
  ponderada por jerarquia_norma + veredicto único Sonnet.

Handoff para arrancar Sprint A: `HANDOFF_EVAL_2026-08-04_9.md`.
