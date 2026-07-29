# ORDEN MAESTRO DEL CORPUS Y CEREBROS — Paso Cero
## Fecha: 2026-07-29 | Estado: NORMA VIVA (este documento manda sobre la organización)

> Propósito: una sola fuente de verdad sobre CÓMO se organiza toda la documentación
> jurídica, para que el sistema NO se rompa al crecer. Complementa (no reemplaza) a
> `AUDITORIA_LIBRERIA_JURIDICA_2026-07-28.md` (plan maestro de qué leyes faltan) y a
> `CHECKLIST_COMPLETITUD_MVP_2026-07-29.md` (estado por rama del MVP).

---

## 1. LOS TRES NIVELES (no confundir nunca)

El sistema tiene TRES capas físicas distintas. El desorden nace de mezclarlas:

```
NIVEL 1: FUENTE (PDF)          -> corpus/<RAMA>/raw_pdfs/*.pdf          (lo que descargas)
NIVEL 2: TEXTO (OCR/chunks)    -> 01-ocr/input/*.pdf  +  05-chunks/     (procesado)
NIVEL 3: CEREBRO (índice)      -> 07-index/<CEREBRO>/                   (lo que consulta el RAG)
```

REGLA DE ORO: el usuario final NUNCA toca Nivel 1 ni 2. El RAG SOLO lee Nivel 3.
Un PDF que está en corpus/ pero NO se ha reindexado en 07-index/ es INVISIBLE al sistema.
(Esto es exactamente el estado actual: corpus/ ya tiene ramas nuevas que aún no son cerebros.)

---

## 2. NOMENCLATURA DE CEREBROS (07-index/) — CANÓNICA

Cada cerebro es una carpeta aislada y autosuficiente. Nombre = MAYÚSCULAS, guión medio, sin fecha.

### Cerebros JURÍDICOS (materia federal/nacional)
```
COMEX               <- comercio exterior + aduanero + T-MEC + Carta Porte   [LISTO 13,527 vec]
FISCAL-SAT          <- CFF, LIVA, LIEPS, LISR, LFD, RMF, reglamentos, etc.   [LISTO 21,141 vec]
LABORAL             <- LFT, LSS, LINFONAVIT, LISSSTE, NOM-035                 [PARCIAL 4,604 vec]
CONSUMIDOR          <- CCF + LFPC                                            [4,510 vec]
CONSTITUCION        <- CPEUM                                                 [1,160 vec]
CORPORATIVO         <- LGSM, CCom, LGTOC, LMV, LIE, ...  (corpus/ listo, SIN índice)   [PENDIENTE]
CONSTITUCION-AMPARO <- CPEUM + Ley Amparo + LFPCA + LOPJF                    [PENDIENTE]
CIVIL-MERCANTIL     <- CCF, CFPC, CCom, LGTOC                                [PENDIENTE]
ADMINISTRATIVO      <- LFPA, LGRA, LOAPF                                     [PENDIENTE]
SEGURIDAD-SOCIAL    <- LSS, LINFONAVIT, LISSSTE                              [PENDIENTE]
PENAL               <- (corpus/PENAL creado, definir alcance)               [PENDIENTE]
```

### Cerebros de TRÁNSITO (por jurisdicción — NO tocar, ya productivos)
```
CARRETERAS-FEDERAL / -AEROPUERTO / -B2B     (federal + NOMs SICT + escudo Uber)
CUERNAVACA · MONTERREY                       (estatales/municipales)
GUADALAJARA / -MUNICIPAL · ZAPOPAN / -MUNICIPAL
DERECHOS-CIUDADANOS
```

### PROHIBIDO en 07-index/ (higiene)
- Prefijo `_` = backup (p.ej. `_FISCAL-SAT_bak_75`). El router los EXCLUYE del selector. NO se consultan.
  -> Regla: los backups viven aquí solo temporalmente; al confirmar un rebuild verde, MOVER a
     `07-index/_backups_archivo/` o borrar. No dejar `_*_bak_*` sueltos acumulándose.
- Carpetas de trabajo (`embeddings/`, `hybrid-search/`, `input/`): son scratch del pipeline,
  NO son cerebros. No agregar documentos ahí.

---

## 3. REGLA DE DUPLICACIÓN (intencional y correcta)

Un mismo PDF puede vivir en varios cerebros. Ejemplo: CFF y LIVA están en FISCAL-SAT **y** en COMEX.
Esto es CORRECTO: cada cerebro debe responder solo, sin cruzar índices. No "deduplicar" entre cerebros.
La deduplicación SOLO aplica DENTRO de un mismo cerebro (mismo doc cargado dos veces = bug).

---

## 4. TAXONOMÍA GEOGRÁFICA (para la venta futura por estado/municipio)

Pregunta del usuario: "¿al vender vamos a necesitar cerebros divididos por estados?"
RESPUESTA — modelo de dos ejes. NO todo se divide por estado; solo lo que la ley divide.

```
EJE A — DERECHO FEDERAL (una sola vez, nacional, NO se divide por estado):
   COMEX, FISCAL-SAT, LABORAL, CORPORATIVO, AMPARO, mercantil federal...
   -> El DOF actualiza estos. Un solo cerebro sirve a TODOS los clientes del país.

EJE B — DERECHO LOCAL (SÍ se divide por jurisdicción):
   Tránsito/movilidad, predial, ordenamientos municipales, códigos civiles estatales.
   -> Patrón ya probado: CEREBRO por jurisdicción (GUADALAJARA, ZAPOPAN-MUNICIPAL, MONTERREY...).
```

CONCLUSIÓN DE PRODUCTO: al vender a un despacho de, p.ej., Monterrey, recibe:
  - TODOS los cerebros federales (COMEX/FISCAL/LABORAL/...) — compartidos, sin costo marginal de corpus.
  - + el/los cerebro(s) local(es) de su jurisdicción (NUEVO-LEON, MONTERREY-MUNICIPAL).
El entitlement (qué cerebros ve cada cliente) se controla en el router/selector, NO duplicando corpus.

---

## 5. CONVENCIÓN DE NOMBRES DE DOCUMENTO (metadata "documento")

Para que las citas salgan limpias y el reverse-lookup funcione:
- Clave corta y estable: `Ley_Aduanera`, `CFF`, `RGCE_2026`, `RMF_2026`, `TMEC_05...`.
- NADA de fechas en la clave visible salvo versión legal (RMF_2026 sí, porque cambia por año).
- Reglamento SIEMPRE distinto de la ley: `LISR` (ley) vs `Reglamento_LISR`. Nunca fusionar.
- Verificar versión por el encabezado del PDF ("Última Reforma DOF ...") antes de confiar en el nombre.

---

## 6. CHECKLIST ANTI-ROTURA (correr antes de dar por bueno cualquier cerebro nuevo)

1. `07-index/<CEREBRO>/index_info.json` -> quality_gates == "ok" y total_vectores == len(metadata).
2. Ningún `documento` vacío ni chunk < 80 chars (fase 6 del chunker).
3. El cerebro aparece en el selector correcto (público vs SOLO_ADMIN) del router.
4. Spot-check retrieval PURO-LOCAL ($0) de 1 artículo conocido por cada ley del cerebro.
5. Backups `_*_bak_*` movidos a `_backups_archivo/` o borrados.
6. GUARDIÁN DE NO-REGRESIÓN: `tests/harness_produccion.py --si` verde ANTES de considerar cerrado.

---

## 7. DEUDA DE ORDEN ACTUAL (2026-07-29) — lo que está desalineado HOY

- corpus/ ya tiene ramas nuevas (CORPORATIVO, CIVIL_MERCANTIL, ADMINISTRATIVO, CONSTITUCION_AMPARO,
  SEGURIDAD_SOCIAL, PENAL) PERO 07-index/ aún no tiene esos cerebros -> corpus ordenado, cerebros no.
- Índices viejos sueltos (CONSTITUCION, CONSUMIDOR, LABORAL) NO siguen la taxonomía de corpus/.
  Decisión pendiente: renombrar/rebuild para alinear con corpus/ (requiere OK, GASTA embeddings locales).
- Dos backups `_FISCAL-SAT_bak_74/75` ocupando espacio en 07-index/. Mover a _backups_archivo/.
- FISCAL-SAT es el nombre productivo; la auditoría propone renombrar a FISCAL. NO renombrar sin
  actualizar router + harness a la vez (romper el nombre rompe el gating).

---

*Este documento define el ORDEN. La lista de QUÉ falta descargar está en AUDITORIA_LIBRERIA_JURIDICA.
El estado del MVP está en CHECKLIST_COMPLETITUD_MVP. Los tres se leen juntos.*
