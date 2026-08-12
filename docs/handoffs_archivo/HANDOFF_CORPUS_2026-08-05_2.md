# HANDOFF_CORPUS_2026-08-05_2 — Ingesta de corpus COMEX + FISCAL-SAT completos (librería + NOMs + jurisprudencia)

Fecha: 5 agosto 2026
Track: CORPUS (independiente de EVAL/vial — NO mezclar en la misma sesión).
Handoff anterior: HANDOFF_CORPUS_2026-08-05_1.md (arquitectura del pipeline — YA ejecutada, ver §0).
Estado: **EJECUTABLE DESDE CERO. Autocontenido — no requiere contexto de la sesión que lo generó.**
Skill de apoyo: `paso-cero-corpus-pipeline` (cargar con skill_view antes de empezar).

---

## 0. QUÉ YA ESTÁ HECHO (no rehacer)

El pipeline determinista de corpus (E1–E2) ya está construido y VERIFICADO ($0, 21/21 en harness
ad-hoc). NO reconstruir. Vive en `scripts/`:

- `corpus_build_manifest.py` — genera `corpus/manifest.yaml` (FUENTE ÚNICA DE LA VERDAD).
  Siembra los 134 docs YA indexados desde `07-index/<RAMA>/metadata.json` + añade GAPS curados.
  Idempotente y NO destructivo (preserva sha256/estado previos). Para nuevos docs: editar lista `GAPS`.
- `corpus_dedup.py [RAMAS] [--manifest]` — inventario $0 de lo indexado; `--manifest` cruza y lista faltantes reales.
- `corpus_descargar.py [--rama R] [--forzar] [--dry-run]` — descarga determinista HTTP-directa,
  valida (magic %PDF / OLE / ZIP, size>40KB, rechaza HTML de error), sha256, estado→descargado.
  Fuentes browser (dof/economia/scjn/tfja) se reportan como PENDIENTES MANUALES, no bloquean.

Estado actual del `manifest.yaml`: 147 docs = 134 indexado + 13 pendiente.
  COMEX faltan (10): 6 NOMs SCFI + 2 tabulares (arancel/catálogo) + tesis SCJN + precedentes TFJA.
  FISCAL-SAT faltan (3): 1a RM RMF 2026 final (opcional) + tesis SCJN + precedentes TFJA.

Motor de ingesta existente (NO modificar, solo usar): `pipeline.py --fase {1,3,4,5,7} --ciudad <RAMA>`.
  Plantilla probada: `scripts/_build_fiscal_sat.sh`. Fase 5 = chunker v2 structure_aware
  (arregla metadata `articulo` roto). Fase 7 = embeddings locales + FAISS ($0, sin API).
  Resolución de rutas por rama: `router/ciudades.py::paths_ciudad(rama)` → `07-index/<RAMA>/`.

---

## 0.bis SETUP DE ENTORNO — HACER ANTES DE CAPTURAR NADA (blocker conocido)

La captura de NOMs y jurisprudencia es 100% por NAVEGADOR (browser_navigate). Todas las fuentes
gov (DOF, economía, SCJN, TFJA) o bloquean requests no-navegador o tienen TLS roto. Antes de
empezar, resolver DOS cosas:

### A) Instalar dependencias del navegador (Playwright) — requiere sudo
El browser de Playwright NO arranca: falta `libnspr4.so` y compañía
(error: "error while loading shared libraries: libnspr4.so"). Instalar:
```bash
sudo apt-get update && sudo apt-get install -y \
  libnspr4 libnss3 libnssutil3 libsmime3 libasound2t64 libatk1.0-0 libatk-bridge2.0-0 \
  libcups2 libdrm2 libxkbcommon0 libatspi2.0-0 libxcomposite1 libxdamage1 libxfixes3 \
  libxrandr2 libgbm1 libpango-1.0-0 libcairo2
# o, más simple si está disponible:  venv/bin/playwright install-deps chromium
```
Verificar: `browser_navigate("https://example.com")` debe devolver snapshot, no "Chrome exited early".

**sudo password (WSL):** es la contraseña del usuario Linux fijada al instalar WSL (NO la de
Windows; no está guardada en texto plano). Si no se recuerda, resetear desde Windows:
1. PowerShell/CMD en Windows → `wsl -l -v` (ver nombre de distro).
2. `wsl -d <Distro> -u root` (root no pide password).
3. `passwd leoncio13_` (teclear nueva 2 veces; no se ve al escribir).
4. `exit`. Esa nueva es la de sudo.

### B) TLS del DOF EXPIRADO — hallazgo verificado
El certificado de www.dof.gob.mx está **expirado** (`openssl s_client` → "certificate has expired";
requests → SSLError; curl normal → HTTP 000). Implicaciones:
- Con navegador: Chromium mostrará advertencia de certificado; hay que aceptar/continuar (o lanzar
  con ignore-HTTPS-errors). Es un problema del servidor gov, no nuestro.
- Sin navegador SOLO funciona con `curl -k` (desactiva verificación TLS = riesgo MITM). NO usar `-k`
  como fuente primaria de un corpus legal. Si se usa como último recurso: validar magic %PDF +
  guardar sha256 + idealmente cross-check del sha contra una segunda fuente.
- ordenjuridico.gob.mx SÍ tiene TLS válido (200) y es buen respaldo/segunda fuente para leyes/NOMs.
- economía (sinec) también bloquea requests → navegador.

### C) Por qué se paró la sesión anterior aquí
Handoff #1 dejó el pipeline E1–E2 hecho y verificado (21/21). En la sesión #2 se tomaron las
decisiones de producto (jurisprudencia por rama, tabulares en JSON, FISCAL sin NOMs) y se redactó
ESTE handoff, pero la captura browser no pudo arrancar por el blocker A (sudo). Se decidió parar y
hacer TODA la ingesta en una sesión nueva y limpia con este documento. NO quedó nada a medias ni
roto: manifest.yaml intacto (147 docs), scripts intactos, ningún PDF corrupto descargado.

---

## 1. OBJETIVO DE ESTE HANDOFF

Dejar **COMEX** y **FISCAL-SAT** completos de punta a punta: librería (leyes/reglamentos/reglas/NOMs)
+ jurisprudencia/tesis, con la jurisprudencia SEPARADA POR RAMA y consultable tanto en su propia
sección de UX como dentro de una consulta mixta ley+tesis.

Decisiones ya tomadas por el dueño del producto (NO re-debatir):
1. Jurisprudencia SEPARADA POR RAMA (no un pozo común). UX: sección Jurisprudencias → click COMEX
   → solo tesis de COMEX.
2. Aranceles/catálogos/tablas = **JSON lookup determinista**, NO FAISS (son datos, no texto argumentable).
3. FISCAL-SAT NO necesita NOMs (las NOMs son estándares técnicos de producto/etiquetado, materia COMEX;
   la normativa fiscal es CFF/LISR/LIVA/RMF+anexos, ya indexada). Ver §5.

---

## 2. ESTRATEGIA DE JURISPRUDENCIA (el corazón de este handoff)

### 2.1 Dos índices por rama, un buscador que fusiona
```
07-index/COMEX/                 <- leyes (YA existe, 122 docs)
07-index/COMEX-JURISPRUDENCIA/  <- tesis/precedentes COMEX (NUEVO)
07-index/FISCAL-SAT/            <- leyes (YA existe, 12 docs)
07-index/FISCAL-SAT-JURISPRUDENCIA/  <- tesis/precedentes FISCAL (NUEVO)
```
Por qué separados y no un solo FAISS con metadata `tipo`:
- UX: el browse de "Jurisprudencias > COMEX" apunta DIRECTO al índice `COMEX-JURISPRUDENCIA`
  (fuente única, sin filtrar). Limpio y rápido.
- Groundedness: una tesis NO es ley vigente — es criterio interpretativo. Mezclarla en el FAISS de
  leyes envenena el guardrail de grounding (el verificador trataría un criterio como texto normativo).
  Separar físicamente el índice hace trivial marcar la fuente y aplicar un prompt distinto.

### 2.2 La consulta mixta ley + jurisprudencia (REQUISITO CRÍTICO)
Consulta real esperada: *"con base al Código Fiscal de la Federación y la jurisprudencia reciente
del SCJN, ¿...?"*. El sistema DEBE recuperar de AMBOS índices de la rama y fusionar.

Trabajo de integración en `search.py` (GATED, no romper vial ni CDMX):
- En `buscar_con_evaluacion()` para la rama activa: si existe `07-index/<RAMA>-JURISPRUDENCIA/`,
  añadirlo como retriever ADICIONAL (FAISS+BM25) cuyas listas entran al MISMO `_rrf_fusion_multi`
  que ya fusiona ley. Es el mismo patrón del "Boost por Documento Nombrado" (handoff #11): sumar
  listas al RRF existente, no un pipeline paralelo.
- Gate: la fusión de jurisprudencia SOLO se activa si el índice `<RAMA>-JURISPRUDENCIA` existe en
  disco. Ramas sin ese índice (vial, CDMX) quedan 100% intactas (default = comportamiento viejo).
- Ponderación RRF: la ley pesa más que la tesis por defecto (la tesis interpreta, no crea la norma).
  Empezar con peso_tesis < peso_ley; afinar con el harness de la rama.
- Prompt del generador: cuando el contexto trae tesis, el SYSTEM_PROMPT debe instruir a Sonnet a
  citar la tesis como CRITERIO INTERPRETATIVO (con rubro/registro/época) y la ley como fundamento,
  sin confundir uno con otro. Metadata de cada chunk de tesis: `tipo=tesis`, `organo` (SCJN/TFJA),
  `registro`, `epoca`, `rubro`, `fecha` — para citar y para el filtro "reciente".

### 2.3 Verificación de la integración (antes de dar por buena la consulta mixta)
- $0: probe de retrieval que confirme que una query mixta trae chunks de los DOS índices al top-K.
- Con Sonnet (pedir OK): 3-4 queries mixtas por rama; verificar que la respuesta cita ley Y tesis
  correctamente y no alucina rubros. Registrar en PLAYBOOK_RETRIEVAL_POR_RAMA.md.

---

## 3. FUENTES DE JURISPRUDENCIA (captura browser, lote aparte)

- **SCJN — Semanario Judicial de la Federación**: https://sjf2.scjn.gob.mx/busqueda-principal-tesis
  SPA con API JSON detrás. Inspeccionar XHR con browser_console. Cada tesis: registro digital, rubro,
  texto, precedentes, época, instancia, materia. Filtrar por materia (Administrativa/Fiscal para
  FISCAL-SAT; Administrativa/Comercio Exterior para COMEX). "Reciente" = 11a Época (2021+).
- **TFJA — Tribunal Federal de Justicia Administrativa**: https://www.tfja.gob.mx/ (precedentes y
  jurisprudencia del tribunal en materia fiscal y aduanera). Revistas mensuales en PDF.
- Metadata obligatoria por chunk de tesis (para citar y para separar de ley): ver §2.2.
- Cada corpus de tesis → su propio `documento` (p.ej. `tesis_scjn_comex`) e índice
  `07-index/<RAMA>-JURISPRUDENCIA/` vía `pipeline.py --ciudad <RAMA>-JURISPRUDENCIA`.

---

## 4. NOMs (COMEX) — captura browser

diputados.gob.mx NO tiene NOMs (solo leyes/códigos/reglamentos). Fuente = DOF / catálogo economía,
que BLOQUEAN requests no-navegador (SSLError). → browser_navigate, no wget.

Las 6 mínimas del GAP (etiquetado/información comercial, relevantes a importación):
  NOM-004-SCFI-2006 (textiles), NOM-015-SCFI-2007 (juguetes), NOM-024-SCFI-2013 (electrónicos),
  NOM-050-SCFI-2004 (información comercial general), NOM-051-SCFI/SSA1-2010 (alimentos/bebidas),
  NOM-141-SSA1/SCFI-2012 (cosméticos).
Ampliar según sectores que cubra el despacho (sanitarias COSMOS/COFEPRIS, energía CONUEE, etc.).
Guardar en `corpus/COMEX/raw_pdfs/` con nombre = campo `documento` (ver manifest). Actualizar sha256.

---

## 5. FISCAL-SAT: ¿NECESITA NOMs? — NO

Las NOMs son Normas Oficiales Mexicanas = estándares técnicos de producto, etiquetado, seguridad
industrial (SCFI, SSA, STPS, SEMARNAT...). Materia de COMEX (cumplimiento en importación), NO de
FISCAL-SAT. El equivalente "normativo infra-legal" del carril fiscal ya está indexado: la RMF y sus
anexos (Anexo 20 CFDI, etc.). Por tanto FISCAL-SAT queda completa en librería con lo que ya tiene;
solo le falta jurisprudencia (y opcionalmente la 1a RM RMF 2026 en su versión DOF final).

---

## 6. ¿QUÉ ES "INVENTARIO COMPLETO"? (definición operativa del "done")

No se puede saber por conteo ("ya tengo N docs"). Se define de DOS formas y ambas deben cumplirse:

### 6.1 Completitud ESTRUCTURAL — cerrar el manifiesto contra una "lista maestra de autoridades"
Para cada materia existe un conjunto FINITO de instrumentos que la gobiernan. Hay que construir,
por rama, un **checklist maestro de fuentes de autoridad** desde un índice externo autoritativo
(NO desde lo que ya tenemos, eso es circular). Fuentes para armar el checklist:
- COMEX: índice normativo SAT/economía (Ley Aduanera+Regl, LCE+Regl, LIGIE/TIGIE, RGCE+anexos,
  Decreto IMMEX, T-MEC, Carta Porte + instructivos, NOMs aplicables, tratados ALADI). La "tabla de
  autoridades" de un tratado de derecho aduanero sirve como oráculo.
- FISCAL-SAT: CFF+Regl, LISR+Regl, LIVA+Regl, LIEPS+Regl, LFD, RMF+anexos, LSAT, Antilavado.
Inventario ESTRUCTURALMENTE completo = todo item del checklist maestro está en el manifiesto con
`estado: indexado` (y su sha256 = el de la última versión vigente en la fuente oficial).

### 6.2 Completitud FUNCIONAL — batería de consultas representativas en verde
El conteo no prueba que el sistema RESPONDA. Se define una batería de queries reales por rama
(la que el despacho de verdad hará) y se mide: ¿responde con grounding, citando fuente, sin
"no encontré" para preguntas EN ALCANCE? Inventario FUNCIONALMENTE completo = batería verde.
Esta es la definición que le importa al negocio: cobertura de casos de uso, no número de PDFs.

### 6.3 Criterio de cierre de este handoff
Una rama está COMPLETA cuando: (a) su checklist maestro §6.1 está cerrado con estado:indexado,
(b) su índice `<RAMA>-JURISPRUDENCIA` existe y la consulta mixta §2.3 pasa, (c) su batería §6.2
está verde, (d) la rama está en `router/documentos_nombrados.py` (boost). Registrar en INVENTARIO.

---

## 7. PLAN DE EJECUCIÓN (orden, todo verificable)

1. ($0) Re-dedup: `corpus_dedup.py COMEX FISCAL-SAT --manifest` → confirmar los 13 pendientes.
1.5. (SETUP, §0.bis) Instalar deps del navegador con sudo + verificar browser_navigate. BLOQUEA el resto.
2. (browser) Capturar las 6 NOMs SCFI → `corpus/COMEX/raw_pdfs/`; actualizar manifest (sha256, estado).
3. ($0) Construir checklist maestro §6.1 por rama (COMEX, FISCAL-SAT) desde índice autoritativo externo.
   Cruzar con manifest → lista definitiva de faltantes REALES de librería.
4. (browser) Capturar jurisprudencia SCJN + TFJA por materia → `corpus/<RAMA>_JURIS/raw/`; metadata §2.2.
5. (local, OK explícito) Ingesta:
   - NOMs → reindex `pipeline.py --ciudad COMEX` (se suman al FAISS de leyes COMEX).
   - Tesis → `pipeline.py --ciudad COMEX-JURISPRUDENCIA` y `--ciudad FISCAL-SAT-JURISPRUDENCIA` (índices NUEVOS).
6. (código, gated) Integrar jurisprudencia en `search.py` §2.2. Verificar §2.3.
7. ($0) Definir + correr batería funcional §6.2 por rama. Añadir ramas a `router/documentos_nombrados.py`.
8. Actualizar `docs/INVENTARIO_CORPUS_POR_FAISS.md` y cerrar según §6.3.

Costos: E1–E4 estructura = $0; embeddings ingesta = $0 (locales, ~1-3h/rama); Sonnet solo en
verificación funcional §2.3/§6.2 → pedir OK antes (AGENTS.md #3).

## 8. ARCHIVOS CLAVE
```
corpus/manifest.yaml                          FUENTE ÚNICA DE LA VERDAD
scripts/corpus_{build_manifest,dedup,descargar}.py   pipeline E1–E2 (hecho, verificado)
scripts/_build_fiscal_sat.sh                  PLANTILLA de ingesta por rama (copiar patrón)
pipeline.py --fase {1,3,4,5,7} --ciudad <RAMA>  motor ingesta (f5=chunker v2, f7=FAISS local)
router/ciudades.py                            resuelve 07-index/<RAMA>/ (rama nueva = soltar JSONs)
router/documentos_nombrados.py                añadir rama nueva aquí (boost por doc nombrado)
search.py :: buscar_con_evaluacion()          integrar retriever de jurisprudencia (§2.2, gated)
docs/INVENTARIO_CORPUS_POR_FAISS.md           verdad de lo indexado; cerrar aquí (§6.3)
docs/PLAYBOOK_RETRIEVAL_POR_RAMA.md           bitácora de fixes (registrar integración jurisprudencia)
```
```
a CREAR:  07-index/COMEX-JURISPRUDENCIA/, 07-index/FISCAL-SAT-JURISPRUDENCIA/,
          checklist maestro por rama, batería funcional §6.2, JSON lookup aranceles/catálogos.
```
