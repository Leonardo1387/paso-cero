# HANDOFF COMEX #6 — B2.5 Streamlit MVP + timbrado FAKE + documentos de prueba.

> Fecha: 2026-07-18. Dominio: COMEX / agencia aduanal. AISLADO del dominio vial.
> Regla del proyecto: $0 primero. Pedir OK antes de embeddings/evals/Sonnet/PAC.
> Handoff previo: HANDOFF_COMEX_2026-07-18_5.md (cerró B2.4 extractor).
> TODO lo de esta sesión fue $0 (solo creación de archivos; harness aún NO corrido
>   — pendiente de OK explícito, ver abajo).

═══════════════════════════════════════════
## DECISIÓN DE PRODUCTO REGISTRADA (instrucción del usuario)
═══════════════════════════════════════════
docs/DECISION_TIMBRADO_MVP_vs_PLATAFORMA.md
- MVP Streamlit AHORA: **timbrado FAKE** (simulado, sin validez fiscal), porque el
  MVP solo se usa para pruebas con documentación FALSA; personas que elaboran
  Carta Porte validarán el flujo captura→extracción→generación.
- Plataforma final DESPUÉS: **web app PWA** con **PAC real** (Finkok/SW/Facturama)
  integrado por API → Carta Porte timbrada 100% lista para salir a ruta. Requiere
  contratar PAC + CSD real + sellado real (con costo → pedir OK).

═══════════════════════════════════════════
## LO QUE SE CREÓ EN ESTA SESIÓN (todo $0)
═══════════════════════════════════════════

**Timbrado FAKE** — `router/comex_timbrado_fake.py`
- API: `timbrar_fake(xml_pre_timbre) -> (xml_timbrado|None, reporte)`.
- Inyecta un `TimbreFiscalDigital` v1.1 ESTRUCTURALMENTE VÁLIDO contra el XSD, pero
  marcado inequívocamente como PRUEBA:
    - `RfcProvCertif = "XXX010101000"` (patrón válido, proveedor ficticio).
    - `Leyenda = "CFDI DE PRUEBA - TIMBRE SIMULADO - SIN VALIDEZ FISCAL"`.
    - UUID (uuid4, formato RFC 4122), SelloCFD/SelloSAT base64 derivados de SHA-256,
      NoCertificadoSAT `000`+17díg (los `000` iniciales delatan que es simulado).
- REGLA DURA respetada: SOLO timbra si el XML pre-timbre YA valida contra el XSD;
  rechaza doble timbrado; nunca "arregla" XML inválido.

**MVP Streamlit** — `app_comex.py` (SEPARADO de app.py vial; puerto 8502)
- Flujo: cargar orden (juego de prueba / subir JSON / pegar JSON) → `extraer_datos`
  (muestra resoluciones/sin_resolver/notas) → `generar_xml` (métricas + trazabilidad
  por atributo + descarga XML pre-timbre) → botón "Timbrar (fake)" → descarga XML
  timbrado de PRUEBA. Banner de advertencia de entorno de pruebas en toda la app.
- $0 (sin LLM): extractor determinista + catálogos JSON + timbrado fake local.

**Harness timbrado** — `tests/harness_comex_timbrado.py`
- 5 asserts: (1) pre-timbre válido→TFD+XSD verde, (2) marcadores de PRUEBA presentes,
  (3) UUID formato RFC 4122, (4) doble timbrado rechazado, (5) XML inválido no se timbra.

**Documentos de prueba** — `documentos_de_prueba/` (7 juegos + README.md)
- 01 cervecería (claves directas), 02 aguacatera (DESCRIPCIONES humanas → clave),
  03 cementos, 04 café, 05 muebles, 06 limón (agroexport), 07 DEMO_VETO (perm_sct
  inexistente → muestra el veto Art.184-A). Todos: traslado nacional, RFCs de prueba
  del SAT, par CP/Colonia 45110/0691 verificado. El usuario agregará más .json propios.

═══════════════════════════════════════════
## PENDIENTE INMEDIATO — VERIFICACIÓN (pedir OK)
═══════════════════════════════════════════
NINGÚN fix es válido sin harness verde (AGENTS.md regla 1 + regla 3 = pedir OK antes
de correr harness). Falta correr, desde la raíz con el venv activo:
    python tests/harness_comex.py            # motor B2.3 (no-regresión)
    python tests/harness_comex_extractor.py  # extractor B2.4 (no-regresión)
    python tests/harness_comex_timbrado.py   # timbrado fake (NUEVO)
Los 3 deben dar "TODO VERDE" (exit 0). Smoke opcional del app:
    streamlit run app_comex.py --server.port 8502
NOTA: en esta sesión un comando de terminal fue denegado por el usuario; por eso el
harness quedó SIN correr. Confirmar verde antes de dar por cerrado B2.5.

═══════════════════════════════════════════
## PENDIENTES / DECISIONES ABIERTAS (heredadas + estado)
═══════════════════════════════════════════
1. **[ABIERTO] PAC real** — plataforma final. Elegir proveedor + sandbox (con costo).
2. **[ABIERTO] CSD real** del emisor (Certificado/NoCertificado/Sello reales).
3. **[ABIERTO] Ejemplo GOLD timbrado real anonimizado** para harness end-to-end.
4. **[ABIERTO] c_ClaveUnidad (catCFDI ~2400)** — hueco B2.1; sigue como advertencia.
5. **[HEREDADO] P5 (chunking+embeddings normativo)** pendiente (con costo → OK).

═══════════════════════════════════════════
## UBICACIONES CLAVE (rutas absolutas dentro de paso-cero/)
═══════════════════════════════════════════
- Timbrado fake:     router/comex_timbrado_fake.py     (timbrar_fake)
- MVP Streamlit:     app_comex.py                       (puerto 8502)
- Harness timbrado:  tests/harness_comex_timbrado.py    (5 asserts)
- Docs de prueba:    documentos_de_prueba/*.json + README.md
- Decisión producto: docs/DECISION_TIMBRADO_MVP_vs_PLATAFORMA.md
- Extractor B2.4:    router/comex_extractor.py          (extraer_datos)
- Motor B2.3:        router/comex_cartaporte.py         (generar_xml)

═══════════════════════════════════════════
## REGLAS QUE EL SIGUIENTE AGENTE NO DEBE OLVIDAR
═══════════════════════════════════════════
- $0 primero; pedir OK antes de embeddings/evals/Sonnet/PAC/harness.
- COMEX aislado del vial: NO tocar app.py vial, índices viales, search.py de prod.
- Catálogos = JSON determinista, lookup EXACTO, JAMÁS FAISS ni fuzzy. Clave mal = Art.184-A.
- La validación dura vive en el MOTOR B2.3; el timbrado (fake o real) NO valida catálogos.
- MVP = timbrado FAKE (sin validez fiscal). PAC real = solo plataforma final PWA.
- Ejecutar módulos con `python -m router.xxx` desde la raíz.
- Ningún fix es válido sin harness verde (motor + extractor + timbrado + loader).
