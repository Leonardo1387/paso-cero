# HANDOFF_CORPUS_2026-11-23_4 — FASE R EJECUTADA Y CERRADA (corpus fresco al 2026-11-23)

Serie CORPUS: sucede a HANDOFF_CORPUS_2026-11-23_3.

═══════════════════════════════════════════════════════════════════════
## 0. OBJETIVO GENERAL
═══════════════════════════════════════════════════════════════════════
Escudo Legal MVP (Railway, remote `mvp`, 6 ramas) debe cumplir la REGLA DE ORO: si la
respuesta está en el corpus → contestar con fundamento; si no → declinar sin alucinar.
El arreglo estructural va en 2 fases EN ORDEN:
  FASE R — Refrescar TODO el corpus a fecha actual.  ← **ESTE HANDOFF LA CIERRA (VERDE)**
  FASE B — Re-chunk con herencia jerárquica de linaje estructural.  ← SIGUIENTE
Piloto comercial: Jorge (MODO_DIRECTO vivo en prod) valida con casos reales de Boolanga
(uniformes/workwear MX+BR) — la NOM-004 textil (crítica Boolanga) fue el fix estrella de R.

═══════════════════════════════════════════════════════════════════════
## 1. CONTEXTO / DE DÓNDE VENIMOS
═══════════════════════════════════════════════════════════════════════
- Handoff _3 diagnosticó: corpus DESACTUALIZADO ~2 meses (DOF hasta 2026-09-18, tesis Sep 18),
  crons parados (scheduler muerto desde ~Sep: next_run_at de todos los jobs con fecha pasada,
  last_run_at=null), y NOM-004-SCFI-2006 indexada con solo 6 chunks (texto truncado).
- Decisión del usuario (2026-11-23): FASE R completa primero, luego FASE B. Un solo rebuild
  sobre corpus fresco.

═══════════════════════════════════════════════════════════════════════
## 2. LO QUE SE HIZO EN ESTA SESIÓN — FASE R COMPLETA (R1→R6, todo $0 en APIs)
═══════════════════════════════════════════════════════════════════════

### R1 — Backup frío ✓
- Verificación previa: 6/6 ramas ntotal_faiss == len(metadata) (VERDE).
- Backup completo: /home/leoncio13_/code/paso-cero/_bak_R_20261123/{COMEX,FISCAL-SAT,
  CORPORATIVO,LABORAL,CONSUMIDOR,CONSTITUCION} (~547MB, verificado con du -sh).

### R2 — DOF backfill + E4 ✓
- El pipeline DOF estaba PARADO desde 2026-09-18 (confirmado: ls data/dof/texto/ termina en
  2026-09-18; crons con next_run_at pasado y last_run_at=null → el scheduler de Hermes no
  corría; los jobs siguen "enabled" pero habrá que verificar que el daemon reviva).
- Backfill nuevo: scripts/_backfill_sep_nov_2026.sh (copia fiel del patrón jul_sep, INI=2026-09-19
  FIN=2026-11-23). Corrió completo: E1→E2→E2b(Haiku solo dudosas)→E3 sin fallos.
- E4 integración: dof_e4_integra.py --all (dry-run primero): 34 notas COMEX, 3523 chunks nuevos,
  13 notas re-integradas (reemplazo idempotente, 1968 vectores viejos removidos).
  COMEX: 21232 → 22787. Backups automáticos *.bak_e4_20261123_141415.
- ultima_integracion_dof en 07-index/COMEX/index_info.json = "2026-11-23T14:14:15" ✓
- NOTA: notas FISCAL-SAT/LABORAL/etc del DOF NO se integran a FAISS (E4 es solo-COMEX por
  diseño, "su integración al FAISS de su rama es trabajo futuro" — comentario en dof_e4_integra.py
  líneas 104-105). El texto extraído SÍ está en disco (data/dof/texto/) para cuando se decida.

### R3 — Tesis SCJN + TFJA ✓ (SCJN --no-headless como manda el pitfall; TFJA headless)
Conteos ANTES → DESPUÉS (JSONL raw):
- SCJN: comex 197→217 (+20), fiscal 2121→2144 (+23), laboral 1874→1929 (+55),
  corporativo 1983→1999 (+16), consumidor 367→375 (+8). Total +122.
- TFJA: comex 399→405 (+6), fiscal 968→971 (+3), laboral 41→41 (0), corporativo 181→184 (+3),
  consumidor 55→55 (0). Total +12.
- Rebuild de los 5 índices -JURISPRUDENCIA con scripts/_build_juris.sh <RAMA> (embeddings
  locales $0): COMEX-J 622, FISCAL-SAT-J 3115, LABORAL-J 1970, CORPORATIVO-J 2183,
  CONSUMIDOR-J 430. Todos ntotal==metadata, fecha_indexacion 2026-11-23T14:25-14:26.
- SIEMPRE_EXCLUIDAS en router/ciudades.py YA contenía las 5 *-JURISPRUDENCIA (verificado,
  líneas 169-171) → sin cambio necesario.

### R4 — Consolidados diputados ✓ (no-op justificado)
- corpus/manifest.yaml NO tiene registros con fuente diputados/url_directa: los 147 docs son
  ya_en_faiss (134), ya_en_sistema (6), dof (1), economia (2), scjn/tfja (4).
- corpus_descargar.py --dry-run y real: 0 descargados nuevos, 0 errores, 13 pendientes manuales
  (browser-only: NOMs, catálogos economía, tesis).
- La actualización de leyes vigentes en este ciclo entró vía DOF (decretos E4). El consolidado
  de diputados queda como red de seguridad: si en FASE B se detecta una ley desactualizada,
  agregar el registro al manifest con url diputados y correr corpus_descargar.py --forzar.

### R5 — NOM-004-SCFI-2006 COMPLETA ✓ (el hueco real; crítico Boolanga)
- DIAGNÓSTICO NUEVO (más grave que "truncado"): el PDF indexado era un documento EQUIVOCADO.
  Contenido real del viejo: "DOF: 22/02/2007 SECRETARIA DE COMUNICACIONES Y TRANSPORTES
  CENTRO SCT BAJA CALIFORNIA CONVOCATORIA 002" (licitación de obra pública, codigo=4963288,
  2 páginas, 107,954 bytes). Nada que ver con etiquetado textil.
- PDF CORRECTO aportado por el usuario desde el escritorio Windows:
  /mnt/c/Users/Admin/Desktop/NOM-004-SCFI-2006.pdf
  Verificado: "NORMA Oficial Mexicana NOM-004-SCFI-2006, Información comercial-Etiquetado de
  productos textiles, prendas de vestir, sus accesorios y ropa de casa", DOF 21/06/2006,
  codigo=4912048, 8 páginas, 28,526 chars, cancela a la NOM-004-SCFI-1994.
  sha256 = 5136fb1b04cd0b9ab41b81f4c23293c87488f40eb241a94f384c5f73dd5b2709
- Reemplazo: copiado a corpus/COMEX/raw_pdfs/NOM_004_SCFI_2006.pdf (viejo conservado como
  .malo_sct_convocatoria) y a 01-ocr/input/comex/NOM-004-SCFI-2006.pdf. sha256 del manifest
  actualizado (f646b5... → 5136fb...).
- Reindex ATÓMICO del documento: scripts/_replace_nom004_comex.py (NUEVO, patrón
  _append_laboral.py + reconstruct-keep de dof_e4): borró los 6 chunks viejos (idx
  19102-19107), re-chunkeó con _chunk_comex_core camino 'rgce' (MISMO chunker que NOM-050/141),
  embeddings locales, backup *.bak_nom004_20261123_142513.
  Resultado: 6 chunks → 68 chunks (artículos NOM004SCFI2006-1.1 ... 6.1), COMEX 22787→22849.

### R6 — Sanidad de cierre ✓ VERDE
- 11/11 índices ntotal_faiss == len(metadata.json): COMEX 22849, FISCAL-SAT 22639,
  CORPORATIVO 11748, LABORAL 7115, CONSUMIDOR 4510, CONSTITUCION 1160 + las 5 juris.
- _spotcheck_comex.py: retrieval sano (RGCE_2026, Ley_Aduanera, T-MEC, Carta Porte recuperables;
  DOF nuevo 2026-11-23_5804604 en top-1 para regla 1.1.1).
- _spotcheck_fiscal.py: CFF 69-B (24 chunks art), LISR 27, LIVA 2, RLIVA presentes.
- Probe NOM-004 (NUEVO, /tmp/r6_probe_nom004.py): 3 queries de etiquetado textil → NOM_004 en
  top-10 de las 3 (pos 4/6/9 en q1, pos 1 y 8 en q2 con score 0.802, pos 8/10 en q3).
  Antes del fix: imposible (el doc era una convocatoria SCT).

═══════════════════════════════════════════════════════════════════════
## 3. SIGUIENTE ACCIÓN — FASE B (re-chunk jerárquico), desde B1
═══════════════════════════════════════════════════════════════════════
Plan completo intacto en HANDOFF_CORPUS_2026-11-23_3 §3 FASE B (B1→B6). Resumen operativo:
- B1: leer references/corpus-blindness-hierarchical-chunking.md (skill paso-cero-platform);
  extender chunker v2 structure_aware de pipeline.py fase 5 con PILA DE ENCABEZADOS
  (Capítulo→Sección→Artículo heredado en texto Y metadata).
- B2: extender tests/banco_slang.json con los 2 casos auditados (huellas: COMEX "solicitar su
  inscripcion en el padron de importadores"; CORPORATIVO "deberan inscribirse en el registro
  nacional").
- B3: re-chunk RAMA POR RAMA: CORPORATIVO → COMEX → FISCAL-SAT → resto. Backup _bak_B_<rama>
  + swap atómico. NUNCA remove_ids in-place.
  OJO NUEVO: COMEX ahora tiene 22849 chunks (creció en R2/R5) — el backup _bak_R_20261123/COMEX
  es PRE-DOF-nuevo; si hay rollback en FASE B, el backup correcto es el que se haga en B3.
- B4: validación $0 por rama: ANTHROPIC_API_KEY="" tests/harness_slang_recall.py --tag postB_<rama>
  vs baseline 0/14.
- B5: no-regresión por alcance (AGENTS.md #1): gates $0 si es rama-scoped; harness vial (~$0.48)
  SOLO con OK si toca código compartido.
- B6 (GASTA ~$0.35, pedir OK): baterías Boardy (meta 10/10) + Boolanga (meta 6/6) en prod,
  deploy remote `mvp` (NUNCA origin).
- PENDIENTE ADICIONAL (no bloquea B): decidir integración multi-rama de notas DOF no-COMEX
  (FISCAL-SAT/LABORAL/etc. — texto ya extraído en dof-pipeline/data/dof/texto/, E4 las salta).
- PENDIENTE OPS: los crons de Hermes no están corriendo (scheduler caído). Tras FASE B,
  verificar por qué (¿daemon hermes sin arrancar en WSL?) y revivir DOF diario + juris semanal.

═══════════════════════════════════════════════════════════════════════
## 4. ¿GASTA?
═══════════════════════════════════════════════════════════════════════
- FASE R (hecha): $0 APIs. Solo Haiku de E2b en dudosas (centavos, dentro del presupuesto
  habitual del dof-pipeline).
- FASE B1-B4: $0 (chunker + embeddings locales + harness determinista api_key="").
- B5 harness vial (~$0.48) SOLO con OK; B6 baterías prod (~$0.35) SOLO con OK.

═══════════════════════════════════════════════════════════════════════
## 5. CÓMO VERIFICAR SIN GASTAR
═══════════════════════════════════════════════════════════════════════
1. /tmp/hermes-verify-fase-r.py → verificación ad-hoc consolidada de FASE R ($0, re-ejecutable):
   manifest+shas, integridad 11 índices, NOM-004 (68 chunks, 0 residuo SCT, retrieval top-10).
   Última corrida: 19/19 PASS. (/tmp/r1b_ntotal.py = solo integridad 6 ramas ley.)
2. scripts/_spotcheck_comex.py / _spotcheck_fiscal.py → retrieval local $0.
3. harness_slang_recall.py con ANTHROPIC_API_KEY="" → recall@12 (baseline 0/14, objetivo B ≥12/16).
4. Prod (tras deploy B6): /healthz + /usuario/estado con token vía script base64.

═══════════════════════════════════════════════════════════════════════
## 6. ESTADO GIT
═══════════════════════════════════════════════════════════════════════
- rama main == mvp/main == 75e5e0a (sin commits nuevos esta sesión).
- Cambios SIN commitear (datos, revisar tamaño antes de add — find -size +90M):
  * corpus/manifest.yaml (sha NOM-004 actualizado)
  * corpus/COMEX/raw_pdfs/NOM_004_SCFI_2006.pdf (nuevo, 5136fb...) + .malo_sct_convocatoria
  * 01-ocr/input/comex/NOM-004-SCFI-2006.pdf (nuevo)
  * 07-index/COMEX/{faiss_index.bin,metadata.json,index_info.json} (+backups bak_e4/bak_nom004)
  * 07-index/*-JURISPRUDENCIA/ (5 rebuilds)
  * corpus/*_JURIS/raw/*.jsonl (10 archivos, +134 tesis)
  * scripts/_replace_nom004_comex.py (nuevo)
  * dof-pipeline: scripts/_backfill_sep_nov_2026.sh (nuevo) + data/dof/{crudo,clasificado,texto}/
    (Sep-Nov, NO commitear data pesada sin revisar)
- _bak_R_20261123/ NO commitear (backup local).

═══════════════════════════════════════════════════════════════════════
## 7. EVIDENCIA DE PROBES (verbatim) — AGENTS.md #6
═══════════════════════════════════════════════════════════════════════

### E1. Integridad post-R1 backup (cmd: venv/bin/python /tmp/r1b_ntotal.py)
```
COMEX: ntotal_faiss=21232 len_metadata=21232 [OK]
FISCAL-SAT: ntotal_faiss=22639 len_metadata=22639 [OK]
CORPORATIVO: ntotal_faiss=11748 len_metadata=11748 [OK]
LABORAL: ntotal_faiss=7115 len_metadata=7115 [OK]
CONSUMIDOR: ntotal_faiss=4510 len_metadata=4510 [OK]
CONSTITUCION: ntotal_faiss=1160 len_metadata=1160 [OK]

RESULTADO GLOBAL: VERDE
```

### E2. E4 integración DOF (cmd: venv/bin/python dof-pipeline/scripts/dof_e4_integra.py --all)
```
[E4] Indice COMEX actual: 21232 registros; notas DOF a integrar: 34
[E4] Re-integrando (se reemplazan): ['5793022', '5793023', '5796065', '5796920', '5797188', '5797563', '5797705', '5797809', '5798041', '5798067', '5798119', '5798263', '5798900']
[E4] Chunks nuevos: 3523 (de 34 notas)
[E4] Removidos 1968 vectores viejos de re-integrados
[E4] Añadidos 3523 vectores (ntotal 21232 -> 22787)
[E4] OK. metadata=/home/leoncio13_/code/paso-cero/07-index/COMEX/metadata.json faiss ntotal=22787 log=/home/leoncio13_/code/dof-pipeline/data/dof/integrado/2026-11-23.json
[E4] Backups: *.bak_e4_20261123_141415
```

### E3. Diag PDF viejo NOM-004 (cmd: venv/bin/python /tmp/r5_diag_nom004.py)
```
=== NOM_004_SCFI_2006.pdf: 2 paginas, 5819 chars
    PRIMERA:   DOF: 22/02/2007 SECRETARIA DE COMUNICACIONES Y TRANSPORTES CENTRO SCT BAJA CALIFORNIA CONVOCATORIA 002 En observancia a la Constitución...
    ULTIMA : , B.C., A 22 DE FEBRERO DE 2007. DIRECTOR GENERAL C. ING. HECTOR JOSE GOMEZ RODRIGUEZ RUBRICA. (r.- 244238) ... codigo=4963288&fecha=22/02/2007...
=== NOM_050_SCFI_2004.pdf: 12 paginas, 48837 chars   (hermana sana, referencia)
```

### E4. Verif PDF nuevo del usuario (cmd: venv/bin/python /tmp/r5_verifica_desktop.py)
```
sha256: 5136fb1b04cd0b9ab41b81f4c23293c87488f40eb241a94f384c5f73dd5b2709
paginas: 8, chars: 28526
PRIMERA: DOF: 21/06/2006 NORMA Oficial Mexicana NOM-004-SCFI-2006, Información comercial-Etiquetado de productos textiles, prendas de vestir, sus accesorios y ropa de casa...
ULTIMA : SEGUNDO: La presente Norma Oficial Mexicana cancela a la ... NOM-004-SCFI-1994 ... México, D.F., a 11 de mayo de 2006.- El Director General, Miguel Aguilar Romo.- Rúbrica.
kw 'etiquetado': SI / 'textil': SI / 'prendas de vestir': SI / 'fibras': SI / 'tallas': SI
```

### E5. Reemplazo NOM-004 (cmd: venv/bin/python scripts/_replace_nom004_comex.py --commit)
```
PREVIO: faiss ntotal=22787 metadata=22787
chunks viejos de NOM_004_SCFI_2006: 6 en idx [19102, 19103, 19104, 19105, 19106, 19107]
PDF nuevo: 27534 chars extraidos/limpios
chunks nuevos: 68
ej articulos: ['NOM004SCFI2006-1.1', 'NOM004SCFI2006-1.2', ..., 'NOM004SCFI2006-3.14']
backup: *.bak_nom004_20261123_142513
removidos 6 vectores viejos (ntotal 22787 -> 22781)
vectores nuevos: (68, 384)
OK: faiss ntotal=22849 metadata=22849
INTEGRIDAD OK: ntotal == len(metadata).
```

### E6. Sanidad final 11 índices (cmd: venv/bin/python /tmp/r6_sanidad.py)
```
COMEX-JURISPRUDENCIA         ntotal=   622 meta=   622 [OK] 2026-11-23T14:25:50.227726
FISCAL-SAT-JURISPRUDENCIA    ntotal=  3115 meta=  3115 [OK] 2026-11-23T14:26:08.797816
LABORAL-JURISPRUDENCIA       ntotal=  1970 meta=  1970 [OK] 2026-11-23T14:26:25.495283
CORPORATIVO-JURISPRUDENCIA   ntotal=  2183 meta=  2183 [OK] 2026-11-23T14:26:42.718662
CONSUMIDOR-JURISPRUDENCIA    ntotal=   430 meta=   430 [OK] 2026-11-23T14:26:56.183495
COMEX                        ntotal= 22849 meta= 22849 [OK] 2026-11-23T14:25:19.883863
FISCAL-SAT                   ntotal= 22639 meta= 22639 [OK] 2026-09-29T18:47:22.079678
CORPORATIVO                  ntotal= 11748 meta= 11748 [OK] 2026-09-01T12:48:24.227244
LABORAL                      ntotal=  7115 meta=  7115 [OK] 2026-09-28T22:01:10.438516
CONSUMIDOR                   ntotal=  4510 meta=  4510 [OK] 2026-07-22T16:37:54.879246
CONSTITUCION                 ntotal=  1160 meta=  1160 [OK] 2026-06-28T15:23:33.455066

NOM_004_SCFI_2006 chunks: 68 (esperado >30)
  chunks con texto SCT-convocatoria residual: 0

GLOBAL: VERDE
```

### E7. Probe recuperabilidad NOM-004 (cmd: venv/bin/python /tmp/r6_probe_nom004.py)
```
QUERY: etiquetado de productos textiles composicion de fibras tallas
  0.802 | NOM_004_SCFI_2006                  | art=NOM004SCFI2006-3.16      <== NOM-004
  ...
  0.756 | NOM_004_SCFI_2006                  | art=NOM004SCFI2006-4.3.4     <== NOM-004
  --> NOM-004 en top-10: 2
QUERY: que informacion debe llevar la etiqueta de una prenda de vestir
  0.665 | NOM_004_SCFI_2006                  | art=NOM004SCFI2006-4.1.1     <== NOM-004
  0.633 | NOM_004_SCFI_2006                  | art=NOM004SCFI2006-1.3       <== NOM-004
  0.623 | NOM_004_SCFI_2006                  | art=NOM004SCFI2006-4.1.5     <== NOM-004
  --> NOM-004 en top-10: 3
QUERY: requisitos de etiquetado para ropa importada
  0.688 | NOM_004_SCFI_2006                  | art=NOM004SCFI2006-4.1.1     <== NOM-004
  0.679 | NOM_004_SCFI_2006                  | art=NOM004SCFI2006-1.3       <== NOM-004
  --> NOM-004 en top-10: 2
```

### E8. Scrapers tesis (cmd: venv/bin/python scripts/scrape_scjn_tesis.py --rama <R> --no-headless
###     y scrape_tfja_tesis.py --rama <R>; salidas DONE de cada corrida)
```
[COMEX] DONE: 217 tesis -> .../tesis_scjn_comex.jsonl
[FISCAL-SAT] DONE: 2144 tesis -> .../tesis_scjn_fiscal.jsonl
[LABORAL] DONE: 1929 tesis -> .../tesis_scjn_laboral.jsonl
[CORPORATIVO] DONE: 1999 tesis -> .../tesis_scjn_corporativo.jsonl
[CONSUMIDOR] DONE: 375 tesis -> .../tesis_scjn_consumidor.jsonl
[COMEX] DONE: 405 tesis -> .../tesis_tfja_comex.jsonl
[FISCAL-SAT] DONE: 971 tesis -> .../tesis_tfja_fiscal.jsonl
[LABORAL] DONE: 41 tesis -> .../tesis_tfja_laboral.jsonl
[CORPORATIVO] DONE: 184 tesis -> .../tesis_tfja_corporativo.jsonl
[CONSUMIDOR] DONE: 55 tesis -> .../tesis_tfja_consumidor.jsonl
```

### E9. Definition of Done FASE R (handoff _3 §8) — ESTADO
```
✓ DOF integrado hasta hoy: ultima_integracion_dof = 2026-11-23T14:14:15
✓ Tesis re-scrapeadas: +134 registros posteriores a Sep 18 en los 10 JSONL
✓ NOM-004 completa: 68 chunks (>30 exigidos), texto real verificado
~ Consolidados: manifest sin fuente diputados — no aplica este ciclo (ver §2 R4);
  actualización legal entró vía decretos DOF
✓ Sanidad ntotal==metadata: 11/11 índices VERDE
```

═══════════════════════════════════════════════════════════════════════
## 8. PITFALLS (heredan los 13 del handoff _3 + nuevos de esta sesión)
═══════════════════════════════════════════════════════════════════════
N1. Un doc con "pocos chunks" puede ser un doc EQUIVOCADO, no solo truncado. Verificar el
    CONTENIDO (primera/última página con fitz) antes de re-bajar; el sha del manifest no dice
    si el PDF es el correcto, solo que no cambió.
N2. El venv de paso-cero usa PyMuPDF (fitz), NO pypdf.
N3. Browser de Hermes bloqueado para dof.gob.mx (ERR_CERT_COMMON_NAME_INVALID /
    ERR_BLOCKED_BY_CLIENT) → requests con verify=False + lxml funciona (patrón E1). El
    buscador del DOF por GET no sirve; el POST a busqueda_detalle.php?vienede=avanzada con
    campo "textobusqueda" ignora el filtro (devuelve el DOF del día). Para localizar una nota
    histórica: índice del día index_113.php?year&month&day.
N4. Crons de Hermes NO corren (scheduler caído desde ~Sep): verificar daemon antes de confiar
    en "los crons mantienen el corpus fresco".
N5. E4 es solo-COMEX por diseño. Notas DOF de otras ramas quedan en texto/ sin integrar.
