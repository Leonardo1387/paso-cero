# HANDOFF COMEX #7 — Gap #2 c_ClaveUnidad CERRADO (catCFDI 2418 claves) + integrado al motor.

> Fecha: 2026-07-27. Dominio: COMEX / agencia aduanal. AISLADO del dominio vial.
> Regla del proyecto: $0 primero. Pedir OK antes de embeddings/evals/Sonnet/PAC.
> Handoff previo: HANDOFF_COMEX_2026-07-18_6.md (cerró B2.5 MVP Streamlit + timbrado fake).
> TODO lo de esta sesión fue $0 (solo archivos + harness deterministas locales, sin LLM).

═══════════════════════════════════════════
## CONTEXTO: auditoría de 16 docs nuevos vs 5 gaps del punto 3.2
═══════════════════════════════════════════
El usuario cargó docs en `C:\Users\Admin\Downloads\comex_extra\` (WSL:
`/mnt/c/Users/Admin/Downloads/comex_extra/`) para cerrar 5 gaps honestos. Veredicto:
- Gap #1 T-MEC desgravación → 🟡 PARCIAL. Decreto Am. del Norte + Notas 2-D cubren en la
  práctica (casi todo T-MEC ya a 0%). El "Annex_2_s...desgravacion" con formato ideal
  (Fracción|Descripción|Tasa base|Categoría) es del **TLCUEM (Unión Europea)**, NO T-MEC.
  El DOF "...desgravacion" son en realidad los Anexos 21-30 de las RGCE (aduanas), no calendario.
- Gap #2 c_ClaveUnidad → ✅ **CERRADO ESTA SESIÓN** (detalle abajo).
- Gap #3 antidumping/cuotas compensatorias → ❌ NO cubierto. Son resoluciones INDIVIDUALES del
  DOF por producto; grep de 'antidumping'/'cuota compensatoria' = 0 resoluciones reales.
- Gap #4 NICO → ✅ CERRADO. DOF NICO (Acuerdo base 22/08/2022, 411 págs) + NICO.pdf (modificatorio).
- Gap #5 Padrones → ✅ CERRADO. Pad_Imp / Pad_Imp_Sec / Pad_Exp_Sec / ImportadoresActivos +
  Cifras.pdf (corte 30-jun-2026, 142,705 registros = metadato de vigencia).

═══════════════════════════════════════════
## LO QUE SE HIZO ESTA SESIÓN — Gap #2 CERRADO (todo $0)
═══════════════════════════════════════════
Fuente: `anexo20_catalogodedatos.txt` (esquema catCFDI 4.0 oficial del SAT, enumeraciones XSD,
namespace http://www.sat.gob.mx/sitio_internet/cfd/catalogos). Trae 17 catálogos catCFDI;
se extrajo el que faltaba: **c_ClaveUnidad con 2,418 claves** (KGM, H87, E48, XBX...).

1. **NUEVO catálogo JSON** — `data/comex/catalogos/c_claveunidad_cfdi40__c_claveunidad.json`
   - Generado por `scripts/comex_gen_claveunidad.py` (reejecutable; aísla el simpleType
     c_ClaveUnidad del .txt, saca enumeraciones, formato registros[0]=meta/[1]=headers/[2:]=datos).
   - SOLO códigos, SIN descripciones (el .txt es XSD) → basta para validación dura existe/validar.
2. **Motor** — `router/comex_cartaporte.py`: `_SIN_CATALOGO_JSON` pasó de `{"c_ClaveUnidad"}` a
   `set()` vacío. Antes degradaba c_ClaveUnidad a ADVERTENCIA ("sin JSON, no validado"); ahora
   VETA en firme la clave inválida. Mecanismo conservado vacío para futuros huecos.
3. **Mapa de campos** — `data/comex/cartaporte31_campos.json`: los 2 nodos ClaveUnidad pasaron de
   `"catalogo_json": null` → `"c_claveunidad_cfdi40__c_claveunidad.json"`. Meta = 131/131 resueltos,
   0 sin JSON, `catalogos_sin_json_extraido: []`.
4. **Red de seguridad** — `scripts/test_comex_catalogos.py`: +3 asserts (KGM/H87 válidos, NOEXISTE
   rechazado). NUEVO `scripts/test_comex_claveunidad_e2e.py` (prueba motor end-to-end).

═══════════════════════════════════════════
## VERIFICACIÓN — EVIDENCIA FRESCA (4/4 relevantes VERDE, esta sesión)
═══════════════════════════════════════════
Correr desde la raíz `~/code/paso-cero` con `./venv/bin/python <archivo>` (UN comando por vez;
los bucles shell y `python -c` se DENIEGAN en este entorno CLI — usar archivos .py):
    ./venv/bin/python tests/harness_comex.py            → TODO VERDE (9/9 catálogo; antes 8/8)
    ./venv/bin/python tests/harness_comex_extractor.py  → TODO VERDE (9/9)
    ./venv/bin/python scripts/test_comex_catalogos.py   → 15/15 VERDE (47 catálogos; antes 46)
    ./venv/bin/python scripts/test_comex_claveunidad_e2e.py → E2E VERDE
E2E demuestra lo que cierra el gap: Mercancia@ClaveUnidad='XBX' valida en firme SIN adv_hueco;
clave inválida en la mercancía → ok=False, xml=None con error de catálogo (bloquea multa Art.184-A).

⚠ FALLO PREEXISTENTE, AJENO A ESTE CAMBIO: `tests/harness_comex_timbrado.py` assert [1]
("XML timbrado sin nodo TimbreFiscalDigital") YA fallaba en el baseline antes de tocar nada.
No lo introdujo esta sesión. Queda pendiente diagnosticar (ver PENDIENTES #A).

═══════════════════════════════════════════
## SIGUIENTE PASO (arrancar aquí en sesión desde cero)
═══════════════════════════════════════════
**INTEGRAR EL .xlsx QUE EL USUARIO YA COLOCÓ** (habilita reverse-lookup por DESCRIPCIÓN en
prod/serv, el complemento natural de lo hecho hoy):
  Fuente: `/mnt/c/Users/Admin/Downloads/comex_extra/catalogo-productos-servicios-sat-excel-cfdi-4-0.xlsx`
  - openpyxl, hoja `c_ClaveProdServ`: 52,518 filas, 12 cols. Estructura VERIFICADA esta sesión:
      fila0=título, fila1=metadata versión, fila2=valores versión, fila3=vacía,
      **fila4 = HEADERS REALES** ("c_ClaveProdServ","Descripción","Incluir IVA trasladado"...),
      fila5+ = datos. CLAVE en col0, DESCRIPCIÓN en col1.
  - Objetivo: generar `data/comex/catalogos/c_claveprodserv_cfdi40__c_claveprodserv.json` CON
    columna Descripción (a diferencia del catCartaPorte `c_claveprodservcp` que ya existe pero
    es el subconjunto de Carta Porte). Con descripción, el extractor B2.4
    (`buscar_por_descripcion`) podrá traducir "Aguacate Hass" → clave, cerrando el llenado 100%
    desde texto humano también para el producto/servicio.
  - PITFALL loader: el JSON debe seguir el patrón registros[0]=meta/[1]=headers/[2:]=datos y
    nombre `<fuente>__c_claveprodserv.json` para que `comex_catalogos.py` lo auto-descubra.
    OJO conflicto de alias: ya existe `c_claveprodservcp` (Carta Porte). El nuevo sería
    `c_claveprodserv` (catCFDI, más grande). Confirmar que el mapeo en campos.json apunta al
    catálogo correcto por nodo (cfdi:Concepto@ClaveProdServ = catCFDI; CartaPorte usa CP).
  - Verificar: añadir asserts a test_comex_catalogos.py + correr los 4 harness (deben seguir verde).

NOTA: c_ClaveUnidad quedó SIN descripciones (el .txt no las trae). Si se quiere reverse-lookup
"Kilogramo"→KGM, hace falta la hoja c_ClaveUnidad del .xls de unidades del SAT (NO incluido aún).

═══════════════════════════════════════════
## PENDIENTES / DECISIONES ABIERTAS
═══════════════════════════════════════════
A. **[ABIERTO] Fallo preexistente harness_comex_timbrado.py assert [1]** — diagnosticar
   (XML timbrado no encuentra el nodo TimbreFiscalDigital). No relacionado a c_ClaveUnidad.
B. **[ABIERTO] Gap #3 antidumping/cuotas compensatorias** — cargar resoluciones DOF por sector
   de los socios de la cámara (acero, etc.). No se cierra con catálogos.
C. **[PARCIAL] Gap #1 T-MEC** — falta (si aplica a clientes) cronograma T-MEC por categoría A/B/C
   por fracción. El Annex_2_s cargado es UE (TLCUEM), no T-MEC. Baja prioridad (T-MEC ~0%).
D. **[ABIERTO heredado]** PAC real + CSD real + ejemplo GOLD timbrado anonimizado (con costo→OK).
E. **[HEREDADO]** P5 (chunking+embeddings normativo) pendiente (con costo → OK).

═══════════════════════════════════════════
## UBICACIONES CLAVE (rutas dentro de paso-cero/)
═══════════════════════════════════════════
- Catálogo NUEVO:    data/comex/catalogos/c_claveunidad_cfdi40__c_claveunidad.json (2418 claves)
- Generador:         scripts/comex_gen_claveunidad.py
- Motor B2.3:        router/comex_cartaporte.py    (generar_xml; _SIN_CATALOGO_JSON ahora vacío)
- Mapa de campos:    data/comex/cartaporte31_campos.json (131/131 resueltos)
- Loader:            router/comex_catalogos.py     (instancia CATALOGOS; auto-descubre por nombre)
- Extractor B2.4:    router/comex_extractor.py     (buscar_por_descripcion → reverse-lookup)
- Harness:           tests/harness_comex.py, tests/harness_comex_extractor.py,
                     scripts/test_comex_catalogos.py, scripts/test_comex_claveunidad_e2e.py
- Fuentes docs:      /mnt/c/Users/Admin/Downloads/comex_extra/ (16 PDFs/txt + el .xlsx nuevo)

═══════════════════════════════════════════
## REGLAS QUE EL SIGUIENTE AGENTE NO DEBE OLVIDAR
═══════════════════════════════════════════
- $0 primero; pedir OK antes de embeddings/evals/Sonnet/PAC. Los harness locales son $0 → OK.
- COMEX aislado del vial: NO tocar app.py vial, índices viales, search.py de prod.
- Catálogos = JSON determinista, lookup EXACTO, JAMÁS FAISS ni fuzzy. Clave mal = Art.184-A CFF.
- La validación dura vive en el MOTOR B2.3; extractor solo traduce lo inequívoco; timbrado no valida.
- Entorno CLI: bucles shell / `python -c` se DENIEGAN → usar archivos .py y UN comando por vez.
- PyMuPDF (fitz) está en el python3 base del sistema, NO en el sandbox de execute_code.
- Ningún fix es válido sin harness verde (motor + extractor + loader; timbrado tiene fallo previo).
- Referencia técnica viva: skill rag-pipeline-local →
  references/cfdi-cartaporte31-generation-motor.md (ya actualizada con el cierre de c_ClaveUnidad).
