# Paso Cero

Motor legal de RAG agéntico en producción: responde consultas sobre
regulaciones mexicanas (vial/escudo, comercio exterior, fiscal SAT,
corporativo, laboral) con trazabilidad a la fuente — cada afirmación
cita artículo, regla y versión vigente.

**Source-available:** el código es visible para evaluación técnica;
no otorga derecho de copia, reuso ni derivados (ver [LICENSE](LICENSE)).

## Qué hace

- **Entrada:** pregunta en español natural de un ciudadano o despacho
  (p. ej. "me multaron por no portar tarjeta de circulación, ¿qué procede?").
- **Salida:** respuesta grounded con citas verificables al texto legal,
  plazos, costo de la multa y vía de defensa — nunca alucinada.
- **Multi-rama:** un solo sistema sirve carriles legales distintos
  (vial, COMEX, FISCAL-SAT, corporativo, laboral) con retrieval
  afinado por rama y guardas de no-regresión.

## Arquitectura

```
consulta ─→ router de rama ─→ traducción query→jurídico
        ─→ híbrido FAISS (dense) + BM25 (léxico) ─→ fusión RRF
        ─→ reranker cross-encoder ─→ bucle agéntico:
             evalúa cobertura (Haiku) → retry dirigido si hay vacíos
        ─→ generación grounded (Sonnet, obediencia estricta a la fuente)
        ─→ guardrails runtime (citación, caducidad normativa, tono)
```

Corpus: >150K chunks extraídos del DOF, reglamentos, tratados y
catálogos SAT con linaje documental (chunk → artículo → disposición →
fuente → versión). Pipeline de ingesta, chunking jerárquico v2 con
linaje, y bitácora de fixes en `AGENTS.md` / `docs/`.

## Ingeniería del proceso

Este repo versiona también la forma de trabajar: handoffs numerados
entre agentes (`HANDOFF_*.md`) con evidencia verbatim de probes —
ninguna afirmación "verde" sin el comando y su salida pegados.
La carpeta `tests/` incluye el harness de producción y el gate
determinista de pre-deploy (CI). Es un sistema construido y operado
por un solo fundador + agentes; los handoffs son el registro de QA.

## Deploy

- Frontend React + backend Python (Streamlit), Railway, Supabase (auth RLAC).
- `Dockerfile` y workflows en `.github/workflows/`.

> Los datos del corpus legal, los índices y la información de clientes
> no se publican. Los documentos legales citados son de fuentes
> oficiales mexicanas.
