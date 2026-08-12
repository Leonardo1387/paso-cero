# INVENTARIO DE CORPUS POR FAISS (fuente única de la verdad del contenido)

Propósito: saber, para CADA rama/FAISS, qué documentos DEBE tener para dar servicio
impecable, cuáles YA están indexados, y cuáles faltan (huecos). Este documento se
actualiza cada vez que se agrega/reprocesa un PDF o se monta una rama nueva.

Regla de cruce (IMPORTANTE): un mismo documento puede ser pertinente para varias ramas
(p.ej. el CFF vive en COMEX y en FISCAL-SAT; el Cap. 23 del T-MEC es LABORAL aunque el
grueso del T-MEC sea COMEX). El inventario declara la rama DUEÑA (donde el doc es núcleo)
y las ramas CONSUMIDORAS (donde entra como apoyo). Ver sección "Matriz de cruce".

Última actualización: 2026-08-03 (auditoría $0 sobre 07-index/*/metadata.json)

---

## 0. ESTADO DE INTEGRIDAD DE METADATA (auditoría 2026-08-03)

Medición $0: por cada chunk cuyo TEXTO contiene encabezados "ARTÍCULO N", se comparó el
número real contra el campo `articulo` de la metadata. Un desajuste alto = el guardrail
recibe el número de artículo EQUIVOCADO en el encabezado y puede vetar citas correctas.

| Rama | chunks | docs | chunks c/artículo en texto | metadata NO coincide | % |
|---|---|---|---|---|---|
| COMEX | 19,003 | 122 | 7,572 | 7,223 | **95%** |
| FISCAL-SAT | 21,141 | 12 | 13,699 | 7,107 | **52%** |
| LABORAL | 4,604 | 3 | 4,160 | 412 | 10% |
| CONSUMIDOR | 4,510 | 2 | 4,433 | 145 | 3% |
| CONSTITUCION | 1,160 | 1 | 621 | 135 | 22% |
| DERECHOS-CIUDADANOS | 11 | 1 | 11 | 2 | 18% |

Lectura: **COMEX y FISCAL-SAT tienen la metadata de artículo rota a gran escala.** No es
"falta un PDF": el texto SÍ está indexado (ver sección 2), pero el campo `articulo` quedó
congelado del chunk-cabecera y arrastrado a los chunks de continuación. Ejemplo Ley
Aduanera: 14 chunks consecutivos etiquetados `articulo='13.'` cuyos textos contienen
ARTÍCULO 14, 14-B, 14-C, 14-D, 15, 144. LABORAL/CONSUMIDOR (chunker más nuevo) están sanos.

Este es el FIX-B real de COMEX (repoblar `articulo`, $0, sin reembeddear). Ver
PLAYBOOK_RETRIEVAL_POR_RAMA.md sección 6.

---

## 1. RAMAS ACTIVAS Y SU CORPUS

### COMEX (19,003 chunks, 122 docs) — comercio exterior / aduanas / T-MEC
Núcleo aduanero: Ley_Aduanera (915), Reglamento_Ley_Aduanera (348), RGCE_2026 (1,632),
  Anexo1 (2,022), Anexo2 (1,365), Anexo22 (384) + Anexos 4,5,6,11,12,15,16,18,19,24,25,26,30.
Fiscal-aduanero (cruce con FISCAL-SAT): CFF (1,625), LIVA (377), LIEPS (366), LFD (2,168),
  RMF_2026 (2,596), Anexo_20_Guia_CFDI (237).
LIGIE/clasificación: DOF_LIGIE (86), REGLASGENERALES-FEB24-LIGIE (6),
  REGLASCOMPLEMENTARIAS-LIGIE (11), NotasNacionalesTIGIE Secc I–XXI (~200).
Comercio exterior: LCE + Ley_Comercio_Exterior (238 dup, ver nota), LCPAF (96).
IMMEX/ECEX: Decreto_IMMEX_reforma_2020 (207), IMMEX (36).
T-MEC completo: TMEC_00..34 + Anexos I–IV MX/US/CA + Cartas paralelas (~3,000 chunks).
Carta Porte (producto C): Carta_Porte_31 (182), guia-completo-carta-porte (33),
  Instructivo Complemento CartaPorte Autotransporte/Aereo/Maritimo/Ferroviario (877).

DUPLICADOS DETECTADOS (limpiar en Fase 4): LCE (119) == Ley_Comercio_Exterior (119).

### FISCAL-SAT (21,141 chunks, 12 docs) — impuestos federales / SAT
CFF (2,455), RMF_2026 (9,608), LISR (2,142) + Reglamento_LISR (699),
LIVA (577) + Reglamento_LIVA (100), LIEPS (780) + Reglamento_LIEPS (21),
LFD (4,058), Ley_Antilavado (230), Ley_del_SAT (179), Reglamento_CFF (292).

### LABORAL (4,604 chunks, 3 docs) — laboral / seguridad social
LFT (3,081), LSS (1,102), LIFNVT/INFONAVIT (421).
Cruce: TMEC_23ESPLaboral vive HOY en COMEX; conceptualmente es apoyo LABORAL.

### CONSUMIDOR (4,510 chunks, 2 docs)
CCF Código Civil Federal (3,929), LFPC Ley Fed. Protección al Consumidor (581).

### CONSTITUCION (1,160), DERECHOS-CIUDADANOS (11)
Apoyo transversal a todas las ramas.

### Ramas VIALES (no tocar — carril aparte)
CARRETERAS-FEDERAL(+B2B/AEROPUERTO), CUERNAVACA, MONTERREY, GUADALAJARA(+MUNICIPAL),
ZAPOPAN(+MUNICIPAL). Gobernadas por router vial, no por escudo.

### Ramas JURISPRUDENCIA (tesis/criterios — índices SEPARADOS, gated en search.py)
Corpus NUEVO indexado 2026-08-06 (HANDOFF_CORPUS_2026-08-06_2 TAREA B/C). Cada índice es
1 tesis = 1 chunk (unidad atómica corta rubro+texto), `tipo=tesis`, metadata jurídica
extendida (clave/organo/epoca/registro/sala poblada al 100%). NO son ramas consultables por
sí solas (excluidas del selector en ciudades.py); el retriever gated de search.py
(`_recuperar_tesis_juris`) las inyecta como CRITERIO dentro de su rama-ley con PESO_TESIS=0.6.

| Índice | Vectores/Docs | Fuente | Épocas |
|---|---|---|---|
| COMEX-JURISPRUDENCIA | 587 / 587 | SCJN(194)+TFJA(393) | 11a/12a + VIII/IX |
| FISCAL-SAT-JURISPRUDENCIA | 3,071 / 3,067 | SCJN(2,106)+TFJA(965) | 10a/11a/12a + VII/VIII/IX |

Gate: solo COMEX/FISCAL-SAT tienen índice → vial/CDMX/GUADALAJARA nunca ejecutan el bloque
juris (pipeline byte-idéntico, verificado con tests/probe_juris_retrieval.py $0). Para añadir
tesis a otra rama: `bash scripts/_build_juris.sh <RAMA>` (requiere corpus/<RAMA>_JURIS/raw/*.jsonl
+ entrada en RAW_DIR de scripts/jsonl_to_pipeline_input.py). Rebuild = seguro (índice aislado).

---

## 2. HUECOS DE CORPUS CONFIRMADOS ($0, grep en metadata) — revisión handoff #5

El handoff #5 clasificó 6 declines COMEX como "GAP CORPUS / falta PDF". La auditoría los
RE-CLASIFICA: el texto SÍ existe indexado. La causa es metadata/retrieval, NO ausencia.

| Query | Handoff #5 decía | Realidad (grep) | Causa real |
|---|---|---|---|
| C1 RGI-2a | GAP CORPUS | REGLASGENERALES-FEB24-LIGIE (6 ch) + Anexo5 criterio 1/LIGIE/PI Regla Gral 2 a) "importación sin montar" SÍ existe | Retrieval (BM25/ranking), no ausencia |
| C2 clave A1 / pedimento partida | RETRIEVAL/CORPUS | Anexo22 (12) + Anexo1 (6) + RGCE (4) contienen "nivel partida" | Retrieval |
| C4 clave V1 IMMEX/ECEX | RETRIEVAL/CORPUS | Anexo22 (10) + Anexo2 (8) + RGCE (6) | Retrieval |
| C5 embargo precautorio Art.151/152 | GAP CORPUS | Ley_Aduanera: 105 ch de "embargo precautorio/PAMA"; arts 150-153 en texto. PERO campo `articulo` mal (0 chunks tag '151'/'152'; 174 tag falso '153.') | **Metadata rota** (FIX-B) |
| C6 multimodal/DODA | GAP CORPUS | 57 chunks "multimodal/DODA" en Anexo1(22)+RGCE(15)+Anexo22(11) | Retrieval |
| C7 Depósito Fiscal | RETRIEVAL/CORPUS | 454 chunks "depósito fiscal" (RGCE 129, Anexo2 85...) | Retrieval |

CONCLUSIÓN: **NINGUNO de los 6 declines es "falta el PDF".** No hay FIX-C que reindexe un
documento ausente. Son FIX-B: (1) metadata de artículo rota (C5 y clase entera), y
(2) ranking/sub-queries que no suben el chunk correcto al top-8 (C1,C2,C4,C6,C7).

Huecos REALES pendientes de confirmar (candidatos a FIX-C, aún sin evidencia de ausencia):
- (ninguno confirmado a 2026-08-03). Si aparece uno, se anota aquí con el grep que lo prueba.

---

## 3. MATRIZ DE CRUCE (un doc, varias ramas)

| Documento | Rama DUEÑA | Ramas CONSUMIDORAS (apoyo) |
|---|---|---|
| CFF, LIVA, LIEPS, LFD, RMF | FISCAL-SAT | COMEX (fiscal-aduanero) |
| TMEC_23 Laboral | LABORAL | COMEX (está físicamente aquí hoy) |
| TMEC (comercio) | COMEX | FISCAL-SAT (aranceles), CORPORATIVO (futuro) |
| Constitución | CONSTITUCION | TODAS |
| CCF Código Civil | CONSUMIDOR | CORPORATIVO, LABORAL (supletorio) |
| Ley Antilavado | FISCAL-SAT | CORPORATIVO (compliance) |

Nota de arquitectura: hoy cada rama es un FAISS físico independiente y un doc compartido
se DUPLICA físicamente en cada índice donde se necesita (p.ej. CFF está en COMEX y en
FISCAL-SAT). Para el destino "cruzar 4 FAISS en due diligence", esto es aceptable: el
orquestador consulta los índices por separado y fusiona. Ver sección 7 de VISION.

---

## 4. RAMAS FUTURAS (destino 7-8 FAISS) — corpus mínimo por montar

- CORPORATIVO: LGSM (Sociedades Mercantiles), LMV (Mercado de Valores), Ley Concursos
  Mercantiles, LGTOC (Títulos y Operaciones de Crédito), CCom (Código de Comercio),
  Ley Inversión Extranjera, + CCF supletorio.
- FISCAL ya existe (FISCAL-SAT).
- LABORAL ya existe.
- (Otras según prioridad de negocio.)

Cada rama nueva: seguir CHECKLIST sección 4 del PLAYBOOK. Poblar `articulo` BIEN desde el
inicio (el chunker nuevo lo hace; el viejo de COMEX/FISCAL no — ver sección 0).
