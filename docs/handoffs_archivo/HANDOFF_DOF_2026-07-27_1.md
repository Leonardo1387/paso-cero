# HANDOFF DOF #1 — Pipeline diario DOF: carpeta creada, arranca construcción del prototipo.

> Fecha: 2026-07-27. Dominio: DOF-pipeline (nuevo, sirve a todos los proyectos legales).
> Regla del proyecto: $0 primero. Haiku para clasificación dudosa YA APROBADO por el usuario.
> Handoff previo relacionado: HANDOFF_COMEX_2026-07-27_7.md (dominio COMEX, aparte).
> Esta sesión fue diseño + scaffolding ($0). NO se escribió código de pipeline aún.

═══════════════════════════════════════════════════════════════════════
## VISIÓN / PARA QUÉ (no perder de vista)
═══════════════════════════════════════════════════════════════════════
Servicio central: cada día scrapear el DOF, decidir QUÉ de lo publicado es competente
para cada materia legal, integrarlo al cerebro RAG y DESECHAR lo que no sirve (con log
auditable). Es infraestructura compartida para MUCHOS proyectos legales.

Encaja en la VISIÓN mayor (ver paso-cero/docs/VISION_PLATAFORMA_JURIDICA.md):
- B2C: newsletter DOF diario al correo del abogado, filtrado por su materia (~$500/mes).
- El mismo monitor DOF alimenta el cerebro que usan los niveles B2B y on-prem (M&A/DD).

ARRANQUE ACOTADO POR EL USUARIO: **solo materia COMEX** por ahora. Las demás materias
(FISCAL, CORPORATIVO, LABORAL, ENERGÍA, FINANCIERO, ADMIN, JUDICIAL) se activan después
— la taxonomía se deja extensible desde el día 1, pero solo se implementa COMEX.

DECISIÓN CLAVE YA TOMADA: **SIN Firecrawl.** Los PDFs del DOF traen texto nativo legible
(no escaneados) → basta pymupdf (fitz). Firecrawl queda archivado para el día que aparezca
un PDF sucio o se quiera Extract-con-schema. No montar Docker/Firecrawl para esto.

═══════════════════════════════════════════════════════════════════════
## LO QUE SE HIZO ESTA SESIÓN ($0)
═══════════════════════════════════════════════════════════════════════
1. Se revisaron 2 repos que el usuario propuso:
   - firecrawl/firecrawl → CONFIRMADO motor de scraping LLM-ready. Se usará SOLO como
     extractor y SOLO si hace falta (decisión: no usarlo por ahora, ver arriba).
   - phpcfdi/sat-catalogos-populate → mina de catálogos oficiales SAT. NO se conecta en
     vivo al cerebro: se extraen los catálogos comex necesarios → JSON determinista (patrón
     ya usado). CORRECCIÓN IMPORTANTE registrada: NO hay gap de Carta Porte — el sistema YA
     tiene Carta Porte 3.1 completo (CatalogosCartaPorte31.xls, 34 catálogos, campos 131/131,
     CartaPorte31.xsd, 4 instructivos _31). El "2.0/3.0" del repo phpcfdi es solo nombre de
     archivo fuente, no la versión del sistema.
2. Se creó la carpeta nueva `~/code/dof-pipeline/` con estructura:
   scripts/  data/dof/{crudo,texto,clasificado,descartado,integrado}/  logs/  config/  tests/
   + README.md
3. Se guardó la VISIÓN completa en paso-cero/docs/VISION_PLATAFORMA_JURIDICA.md y en memoria.

═══════════════════════════════════════════════════════════════════════
## DISEÑO DEL PIPELINE (6 etapas) — implementar en orden
═══════════════════════════════════════════════════════════════════════
Cron diario ~1 vez tras publicación DOF (mañana, ~06:00–08:00 CDMX).

**E1. FETCH ÍNDICE DEL DÍA** [$0]
  El DOF publica el ejemplar por fecha. Endpoints observados (VERIFICAR vigencia al codear):
    - Índice del día:  https://www.dof.gob.mx/index_113.php?year=YYYY&month=MM&day=DD
    - Nota individual:  https://www.dof.gob.mx/nota_detalle.php?codigo=XXXXXXX&fecha=DD/MM/YYYY
    - PDF por nota / ejemplar completo del día también disponibles.
  Sacar lista de {codigo, titulo, dependencia/organismo emisor, seccion_dof, url}.
  Es HTML simple → curl + parser (usar requests + BeautifulSoup/lxml). NO requiere Firecrawl.
  PITFALL: el sitio del DOF a veces cambia el path (index_113 vs otros). Validar con la
  fecha de HOY antes de codear a ciegas. Verificar robots/rate-limit; ser gentil (1 req/seg).
  Entregable: scripts/dof_e1_indice.py → data/dof/crudo/YYYY-MM-DD/_indice.json

**E2. CLASIFICACIÓN POR MATERIA (el filtro "sirve/se desecha")** [determinista $0 + Haiku]
  Dos capas:
   (a) DETERMINISTA primero (config/reglas_comex.json): por DEPENDENCIA emisora + keywords.
       COMEX ⇐ Secretaría de Economía (SE) + keywords {cuota compensatoria, antidumping,
       fracción arancelaria, TIGIE, IGI/IGE, regla de origen, T-MEC, RGCE, padrón de
       importadores, aranceles, salvaguarda, resolución preliminar/final}. También SHCP/SAT
       cuando toque aduanas/comercio exterior.
   (b) HAIKU solo para las notas dudosas (no clasificadas en firme por (a)). YA APROBADO.
       modelo = "claude-haiku-4-5". Devuelve JSON {materias:[], comex:bool, relevancia:0-1,
       resumen_1_linea}. Prompt estricto, salida JSON, temperatura baja.
  Lo que no cae en COMEX → DESCARTAR con log auditable (guardar codigo+titulo+razón para
  revisar falsos negativos después).
  Entregable: scripts/dof_e2_clasifica.py → data/dof/clasificado/YYYY-MM-DD.json
             + data/dof/descartado/YYYY-MM-DD.json

**E3. EXTRACCIÓN** [$0] — solo las notas que pasaron el filtro COMEX.
  Descargar PDF de la nota → pymupdf (fitz) extrae texto → .md/.json con metadata
  {codigo, dependencia, tipo_acto, fecha_pub, materias, url, sha256}.
  Entregable: scripts/dof_e3_extrae.py → data/dof/texto/YYYY-MM-DD/<codigo>.md

**E4. INTEGRACIÓN AL CEREBRO** [texto=embeddings, tabular=JSON] — PEDIR OK (embeddings cuestan local).
  - Texto narrativo (acuerdos, resoluciones, decretos) → chunk → embeddings
    (paraphrase-multilingual-MiniLM-L12-v2, el mismo del sistema) → FAISS, metadata
    {materia, fecha, codigo_dof, dependencia}. Reusar el pipeline de chunking de paso-cero.
  - Datos tabulares (nuevas fracciones/cuotas/aranceles publicados) → JSON de lookup
    determinista (carril catálogos comex), NUNCA FAISS.
  Entregable: scripts/dof_e4_integra.py → registro en data/dof/integrado/YYYY-MM-DD.json
  OJO: definir CÓMO se añade incrementalmente al índice FAISS existente sin recrearlo entero
  (ver skill latency: _INDICE_CACHE; integrar sin romper el cache de arranque).

**E5. DESCARTE + AUDITORÍA** [$0]
  Resumen diario idempotente por `codigo`: procesadas / integradas / descartadas (con razón).
  No reprocesar un codigo ya visto. Entregable: parte de los .json anteriores + logs/.

**E6. NEWSLETTER (después, no en el primer prototipo)** [Haiku para resumen + Resend envío]
  Resumen diario por materia → correo por abogado según materias suscritas. Reusar stack
  Resend de paso-cero (sender noreply@abogadovial.app cuando DNS verifique; ver memoria).
  NO construir todavía — primero E1–E3 y ver la lista clasificada del día.

═══════════════════════════════════════════════════════════════════════
## SIGUIENTE PASO CONCRETO (arrancar aquí en sesión nueva)
═══════════════════════════════════════════════════════════════════════
Construir el PROTOTIPO E1 + E2(capa determinista), TODO $0, para que el usuario vea la
lista de notas del DOF de HOY clasificadas comex/no-comex ANTES de meter Haiku:

1. scripts/dof_e1_indice.py — fetch índice del día (requests+lxml), parsear a _indice.json.
   Probar con la fecha de HOY. Verificar primero la estructura HTML real del DOF (puede
   haber cambiado). Ser gentil con rate-limit.
2. config/reglas_comex.json — dependencias emisoras + keywords COMEX (lista de arriba).
3. scripts/dof_e2_clasifica.py — SOLO capa determinista primero. Mostrar tabla:
   codigo | dependencia | titulo | comex? | razón.
4. Enseñar al usuario la clasificación del día. Con su OK, añadir la capa Haiku (E2b) para
   las dudosas y luego E3 (extracción pymupdf).

Recién DESPUÉS de que E1–E3 funcionen: pedir OK para E4 (embeddings) y planear E6 (newsletter).

═══════════════════════════════════════════════════════════════════════
## DATOS TÉCNICOS VERIFICADOS ESTA SESIÓN (no re-descubrir)
═══════════════════════════════════════════════════════════════════════
- API KEY: `ANTHROPIC_API_KEY` está en `~/code/paso-cero/.env`. Patrón de uso (copiar de
  paso-cero/router/retriever_router.py):
      import anthropic, os
      client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY",""))
      # modelo: "claude-haiku-4-5"
  Para el pipeline nuevo: cargar el .env de paso-cero (python-dotenv) o exportar la var.
  NUNCA hardcodear la key ni imprimir su valor.
- pymupdf (fitz) 1.27.2.2 está en el **python3 del SISTEMA**, NO en el venv de paso-cero.
  → dof-pipeline puede usar el python3 del sistema, o crear su propio venv e instalar
    pymupdf + requests + lxml + beautifulsoup4 + python-dotenv + anthropic. RECOMENDADO:
    venv propio en ~/code/dof-pipeline/venv para aislar (no contaminar el de paso-cero).
- anthropic 0.104.1 está en el venv de paso-cero (referencia de versión que funciona).
- Modelos Anthropic OK: claude-sonnet-4-6, claude-haiku-4-5 (NO usar sufijo ...-20250514 = 404).
- Embeddings del sistema: paraphrase-multilingual-MiniLM-L12-v2 (cacheado en paso-cero).

═══════════════════════════════════════════════════════════════════════
## ENTORNO / PITFALLS (heredados, no tropezar)
═══════════════════════════════════════════════════════════════════════
- CLI: bloques shell con `#`/paréntesis y `python -c`/bucles se DENIEGAN o rompen →
  usar archivos .py y UN comando por vez.
- Idempotencia por `codigo` del DOF: nunca reprocesar; registrar lo visto.
- $0 primero. Haiku aprobado para clasificación. Embeddings (E4) → pedir OK explícito.
- Catálogos = JSON determinista lookup exacto, JAMÁS FAISS. Texto normativo DOF sí FAISS.
- No tocar el sistema vial ni el COMEX existente; este pipeline solo ALIMENTA el cerebro.

═══════════════════════════════════════════════════════════════════════
## UBICACIONES
═══════════════════════════════════════════════════════════════════════
- Pipeline nuevo:   ~/code/dof-pipeline/ (README.md + estructura)
- Este handoff:     ~/code/paso-cero/HANDOFF_DOF_2026-07-27_1.md
- Visión completa:  ~/code/paso-cero/docs/VISION_PLATAFORMA_JURIDICA.md
- Cerebro/índices/catálogos destino: ~/code/paso-cero/ (data/comex/, índices FAISS)
- .env con API key: ~/code/paso-cero/.env (ANTHROPIC_API_KEY)
- Ref técnica integración incremental: skill rag-pipeline-local
  (references/latency-diagnosis-index-cache-and-plumbing.md → _INDICE_CACHE)

═══════════════════════════════════════════════════════════════════════
## PENDIENTE PARALELO (no bloquea DOF; del dominio COMEX)
═══════════════════════════════════════════════════════════════════════
Del HANDOFF_COMEX_2026-07-27_7.md: integrar el .xlsx de productos/servicios SAT a JSON CON
descripción (reverse-lookup "Aguacate Hass"→clave). Es otra tarea, no del DOF.

═══════════════════════════════════════════════════════════════════════
## NOTA MENOR (opcional): navegador headless del agente roto
═══════════════════════════════════════════════════════════════════════
El browser de Hermes no arranca: falta libnspr4 (y libs Chromium). NO afecta al pipeline
(usa requests+pymupdf, no navegador). Si se quiere navegación visual del agente, el usuario
corre: sudo apt-get install -y libnspr4 libnss3 libasound2t64  (necesita sudo con password).
