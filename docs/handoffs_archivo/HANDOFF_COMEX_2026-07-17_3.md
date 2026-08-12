# HANDOFF COMEX #3 — XSDs offline + B2.1 (mapa de campos) + B2.2 (loader determinista) CERRADOS. Arranca B2.3 (motor de plantilla + validación XSD).

> Fecha: 2026-07-17. Dominio: COMEX / agencia aduanal. AISLADO del dominio vial.
> Regla del proyecto: $0 primero. Pedir OK antes de embeddings/evals/Sonnet.
> Handoff previo: HANDOFF_COMEX_2026-07-17_2.md (Bloque 1: corpus + catálogos). Este cierra XSDs+B2.1+B2.2.
> TODO lo de esta sesión fue $0 (solo descarga de XSD públicos SAT/W3C + lectura de archivos locales).

═══════════════════════════════════════════
## LO QUE SE EJECUTÓ EN ESTA SESIÓN (todo $0)
═══════════════════════════════════════════

**0) XSDs oficiales OFFLINE (prerrequisito de B2.3) ✅**
- Script: `scripts/comex_fetch_xsds.py` (reejecutable). Descarga recursiva siguiendo
  xs:import/xs:include y reescribe schemaLocation a rutas locales para validar SIN red.
- 7 XSD en `xsd/`: cfdv40, catCFDI, tdCFDI, CartaPorte31, catCartaPorte, catComExt,
  TimbreFiscalDigitalv11. Los 7 COMPILAN con lxml (probado).
- PITFALL SAT: `http://...` y urllib dan 403 intermitente; hay que forzar **https + User-Agent
  de navegador** (el script ya cae a curl como fallback). La URL del TFD
  (`.../timbrefiscaldigital/TimbreFiscalDigitalv11.xsd`) devuelve `AccessDenied` de forma
  PERSISTENTE desde WSL y los mirrors GitHub probados dieron 404 → el TFD v11 se
  **reconstruyó desde la especificación oficial** (esquema fijo y estable) y compila.
  Namespace oficial correcto: `http://www.sat.gob.mx/TimbreFiscalDigital` (T mayúscula).
- Validador AGREGADO: `xsd/_cfdi40_cartaporte31_agg.xsd` importa los 3 namespaces
  (cfdi4 + CartaPorte31 + TFD) → con esto lxml puede validar un CFDI completo con complemento.
- Catálogo de procedencia: `xsd/_catalog.json`.

**B2.1 ✅ Mapa de campos Carta Porte 3.1** — `data/comex/cartaporte31_campos.json`
- Script: `scripts/comex_b2_1_mapa_campos.py` (reejecutable). Parsea el XSD oficial y
  extrae por nodo/atributo: ruta jerárquica, use (required/optional/conditional),
  tipo XSD + facetas (length/pattern/enum), y **el catálogo determinista mapeado**.
- Cobertura: **113 nodos, 522 atributos, 131 con catálogo (129 resueltos a JSON, 2 sin JSON).**
- HUECO conocido: `c_ClaveUnidad` (atributo Mercancia@ClaveUnidad) NO está extraído.
  Es el catálogo GRANDE de unidades del **catCFDI** (~2400+ claves), distinto de
  `c_ClaveUnidadPeso` (474, sí lo tenemos). Hay que extraerlo del catCFDI o del Excel CFDI 4.0.

**B2.2 ✅ Loader determinista de catálogos** — `router/comex_catalogos.py` (patrón autoridad_multa.py)
- Clase `Catalogos` (lazy-load + cache thread-safe). API: `existe / resolver / descripcion /
  validar(cat,clave)->(ok,motivo) / validar_cp_colonia(cp,colonia)->(ok,motivo)`.
- Instancia lista para importar: `from router.comex_catalogos import CATALOGOS`.
- **41 catálogos** descubiertos y consultables por lookup EXACTO (JAMÁS FAISS).
- Test: `scripts/test_comex_catalogos.py` → **14/14 VERDES** (validos, invalidos rechazados,
  catálogo inexistente = error controlado, CP↔colonia por PAR real vs par falso).
- PITFALL RESUELTO (extracción P3 con headers desfasados, CRÍTICO para todo consumidor):
  * registros[0] = metadata de versión (ignorar)
  * registros[1] = headers REALES ("c_ClaveProdServ", "Descripción"...)
  * registros[2:] = datos; la **clave está en la 1ª columna posicional**
  * artefacto float de Excel: "10101500.0" → normalizar a "10101500" (el loader ya lo hace)
  * la clave de colonia NO es única → validar el **par (CP, colonia)**, no la colonia sola.

═══════════════════════════════════════════
## VEREDICTO SOBRE LOS 2 XML DE EJEMPLO DEL USUARIO (NO son GOLD)
═══════════════════════════════════════════
Ambos son mocks didácticos, NO CFDIs timbrados reales, NO validan contra XSD. Sirven solo
como esqueleto estructural. Errores confirmados contra el XSD oficial:
- Namespace mal: usan `.../cartaPorte`; oficial `http://www.sat.gob.mx/CartaPorte31`.
- Nodo raíz mal: `<CartaPorte31>`; el nodo se llama `CartaPorte` (31 = versión, atributo Version).
- Casing: todo en minúscula inicial; el XSD es PascalCase (Ubicaciones, Domicilio, IdCCP...).
- Valores de texto donde el XSD exige clave de catálogo (estado="JALISCO" → debe ser "JAL").
- `registroISTMO="No"` INVÁLIDO: el XSD sólo enumera **"Sí"**; y el catálogo c_RegistroISTMO
  son 8 POLOS (Coatzacoalcos I/II, Texistepec...), no un Sí/No.
- 2º XML: UUID `A1B2...G1H2...` inválido (G,H,I,J,K,L,M,N NO son hex); además NO incluye el
  nodo CartaPorte (sólo el TimbreFiscalDigital); sellos/certificados son placeholders.
→ **Pendiente #1 del handoff #2 (ejemplo GOLD real anonimizado) SIGUE ABIERTO.**

═══════════════════════════════════════════
## ESTADO EN EL PLAN BLOQUE 2
═══════════════════════════════════════════
- B2.1 (mapa de campos): ✅
- B2.2 (loader catálogos): ✅
- **B2.3 (motor de plantilla → XML + validación XSD): ❌ ← EMPIEZA AQUÍ**
- B2.5 (Streamlit MVP): ❌
- B2.4 (extractor de datos del cliente): ❌
- B2.6 (harness_comex.py): ❌  (ya hay semilla: scripts/test_comex_catalogos.py)

═══════════════════════════════════════════
## SIGUIENTE PASO — B2.3 (arrancar en sesión nueva). Plan sugerido, $0:
═══════════════════════════════════════════
Objetivo: `router/comex_cartaporte.py` con `generar_xml(datos: dict) -> (xml_str, reporte)`
que arme el Complemento Carta Porte 3.1 y valide contra el XSD, SIN extracción aún
(primero probar con un dict manual de operación de prueba).

1. **Construir el XML con lxml** usando namespaces CORRECTOS:
   - cfdi = http://www.sat.gob.mx/cfd/4  (prefijo cfdi)
   - cartaporte31 = http://www.sat.gob.mx/CartaPorte31  (prefijo cartaporte31)
   - Nodo raíz complemento = `CartaPorte` con `Version="3.1"` (REQUERIDO) e `IdCCP`
     (patrón `[C]{3}[a-fA-F0-9]{5}-...`, 36 chars).
   - Estructura por `data/comex/cartaporte31_campos.json` (orden de secuencia del XSD IMPORTA).
2. **Validar cada valor de catálogo** con `CATALOGOS.validar(cat, clave)` ANTES de emitir;
   acumular un **reporte de trazabilidad** {campo, valor, catálogo, ok, motivo, descripción}.
   Regla dura: una clave inválida NO se emite → se reporta (evita generar multas Art.184-A).
3. **Validar el XML final** con `xsd/_cfdi40_cartaporte31_agg.xsd` (lxml XMLSchema).
   Ojo: el ORDEN de elementos en xs:sequence es estricto; si falla, revisar orden en el JSON de campos.
4. **Test/harness_comex.py**: armar un dict de operación de prueba (basado en el ejemplo del
   usuario PERO con claves de catálogo válidas), generar, validar XSD verde, y afirmar el reporte.
5. Consumir la **matriz de errores** `data/comex/catalogos/matriz_errores_ccp_v31__*.json`
   (107 reglas CPxxx) para validaciones condicionales que el XSD no captura (ej. reglas cruzadas).

Referencias útiles del corpus (ya en repo):
- Instructivos de llenado: `02-consolidate/output/comex/Instructivo_ComplementoCartaPorte_Autotransporte_31.md`
  (+ Aereo/Maritimo/Ferroviario) y `guia-completo-carta-porte.md`.
- XSD legible como texto: `01-ocr/input/comex/esquema carta porte.txt`.
- Secuencia de cadena original (orden de campos p/ sello): `01-ocr/input/comex/secuencia cadena de origen carta porte.txt`.

═══════════════════════════════════════════
## PENDIENTES / DECISIONES ABIERTAS (heredadas + nuevas)
═══════════════════════════════════════════
1. **[ABIERTO] Ejemplo GOLD real anonimizado** (factura + Carta Porte XML ya timbrada real).
   Los 2 XML que dio el usuario NO sirven (son mocks). Desbloquea harness end-to-end fino.
2. **[NUEVO] Extraer c_ClaveUnidad (catCFDI, ~2400 claves)** para cerrar el hueco de B2.1.
   Fuente: catálogo CFDI 4.0 (no el de CartaPorte). Sin él, Mercancia@ClaveUnidad no se valida.
3. **[NUEVO] TFD v11 reconstruido** (no descargado del SAT). Compila y es estándar, pero si
   se quiere el byte-idéntico del SAT, reintentar descarga desde otra red (no WSL) o un PAC.
4. **[HEREDADO] P5 (chunking+embeddings normativo)** sigue pendiente (única parte con costo,
   pedir OK). NO es prerrequisito del MVP Carta Porte.

═══════════════════════════════════════════
## UBICACIONES CLAVE NUEVAS (rutas absolutas dentro de paso-cero/)
═══════════════════════════════════════════
- XSDs offline:         xsd/*.xsd (7) + _cfdi40_cartaporte31_agg.xsd + _catalog.json
- Mapa de campos:       data/comex/cartaporte31_campos.json
- Loader determinista:  router/comex_catalogos.py  (instancia CATALOGOS)
- Test loader:          scripts/test_comex_catalogos.py  (14/14 verde)
- Scripts nuevos:       scripts/comex_fetch_xsds.py, scripts/comex_b2_1_mapa_campos.py

═══════════════════════════════════════════
## REGLAS QUE EL SIGUIENTE AGENTE NO DEBE OLVIDAR
═══════════════════════════════════════════
- $0 primero; pedir OK antes de embeddings/evals/Sonnet.
- COMEX aislado del vial: NO tocar índices viales, search.py de prod, ni harness vial.
- Catálogos = JSON determinista, lookup EXACTO, JAMÁS a FAISS. Una clave mal = multa Art.184-A.
- Los catálogos JSON tienen headers desfasados (fila 0 meta, fila 1 headers, clave en col 0);
  usar SIEMPRE `router/comex_catalogos.py`, no leer los JSON crudos a mano.
- Descarga XSD del SAT: https + User-Agent de navegador (http/urllib = 403).
- Nada de fixes superficiales; diagnosticar causa raíz antes de tocar código.
