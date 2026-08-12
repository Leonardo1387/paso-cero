# HANDOFF COMEX #4 — B2.3 CERRADO (motor de plantilla → XML + validación XSD verde). Arranca B2.4 (extractor de datos del cliente) o B2.5 (Streamlit MVP).

> Fecha: 2026-07-18. Dominio: COMEX / agencia aduanal. AISLADO del dominio vial.
> Regla del proyecto: $0 primero. Pedir OK antes de embeddings/evals/Sonnet.
> Handoff previo: HANDOFF_COMEX_2026-07-17_3.md (cerró XSDs offline + B2.1 + B2.2).
> TODO lo de esta sesión fue $0 (solo lectura de JSON/XSD local + lxml, sin red ni LLM).

═══════════════════════════════════════════
## LO QUE SE EJECUTÓ EN ESTA SESIÓN (todo $0)
═══════════════════════════════════════════

**B2.3 ✅ Motor de plantilla Carta Porte 3.1** — `router/comex_cartaporte.py`
- API: `generar_xml(datos: dict, validar_xsd=True) -> (xml_str | None, reporte: dict)`.
- Arma CFDI 4.0 + Complemento Carta Porte 3.1 (autotransporte) desde un dict de operación.
- **Data-driven**: la validación de catálogos sale del mapa `cartaporte31_campos.json`
  (131 pares nodo@atributo → catálogo); NO hay claves hardcodeadas.
- **Orden de hijos** por `xs:sequence` del XSD (dict `ORDEN_HIJOS`), extraído del XSD oficial.
  El orden IMPORTA (validación estricta): CartaPorte→[Regimenes,Ubicaciones,Mercancias,Figura];
  Mercancias→[Mercancia*, Autotransporte, ...]; Mercancia→[DocAduanera,Guias,CantTransp,Detalle];
  Autotransporte→[IdentifVehicular,Seguros,Remolques]; TiposFigura→[PartesTransporte,Domicilio].
- **REGLA DURA aplicada**: si ≥1 clave de catálogo o error de estructura → devuelve
  `(None, reporte)`. Una clave inválida JAMÁS se emite (evita multa Art.184-A CFF).
- **Reporte de trazabilidad**: `{ok, n_validaciones, n_validas, errores_catalogo,
  errores_estructura, errores_xsd, advertencias, validaciones:[{ruta,atributo,valor,
  catalogo,ok,motivo,descripcion}]}`.
- **Validación cruzada CP↔colonia** integrada (Pais=MEX): "no pertenece" = error duro;
  "no existe" = advertencia (catálogo puede estar incompleto).
- Validación de formato dura: IdCCP (regex CCC[5hex]-...), TranspInternac ∈ {Sí,No}.
- **Multi-catálogo por contexto**: un mismo (nodo,attr) puede mapear a varios catálogos
  (ej. Contenedor@TipoContenedor marítimo vs ferroviario) → OK si existe en CUALQUIERA.

**B2.6 (semilla real) ✅ Harness** — `tests/harness_comex.py`
- Caso sintético VÁLIDO (traslado nacional, T07-style) con claves de catálogo reales:
  PermSCT=TPAF01, ConfigVehicular=C2, SubTipoRem=CTR004, TipoFigura=01,
  BienesTransp=10101500, UnidadPeso=KGM, par CP/colonia real (45110/0691 Zapopan JAL).
- 4 asserts VERDES: (1) caso válido → XML + XSD verde (8/8 validaciones catálogo),
  (2) clave inválida (PermSCT=XXXXX) bloquea emisión, (3) trazabilidad por atributo,
  (4) CP↔colonia incongruente detectado.
- Correr: `python tests/harness_comex.py` → `HARNESS COMEX: TODO VERDE` (exit 0).

**Verificación de no-regresión ✅**
- `python scripts/test_comex_catalogos.py` → TODOS LOS TESTS VERDES (loader intacto).
- Las 7 plantillas T01–T07 validan contra `xsd/_cfdi40_cartaporte31_agg.xsd` (baseline probado).

═══════════════════════════════════════════
## PITFALLS RESUELTOS ESTA SESIÓN
═══════════════════════════════════════════
1. **cfdi:Concepto requiere ValorUnitario e Importe** incluso en traslados (TipoComp=T).
   El XSD cfdv40 los exige en el 2º grupo de atributos de Concepto. En traslado van "0".
2. **lxml valida el Complemento** solo vía el XSD AGREGADO (`_cfdi40_cartaporte31_agg.xsd`),
   que hace xs:import de los 3 namespaces. Validar el árbol completo, no el fragmento.
3. **c_ClaveUnidad (catCFDI ~2400 claves) sigue SIN JSON** → el motor emite ADVERTENCIA
   (no veto) para Mercancia@ClaveUnidad. Es el hueco heredado de B2.1 (pendiente #2).

═══════════════════════════════════════════
## ESTADO EN EL PLAN BLOQUE 2
═══════════════════════════════════════════
- B2.1 (mapa de campos): ✅
- B2.2 (loader catálogos): ✅
- **B2.3 (motor plantilla → XML + XSD): ✅ ← CERRADO ESTA SESIÓN**
- B2.6 (harness_comex.py): ✅ semilla verde (4 asserts). Ampliar con más escenarios.
- **B2.4 (extractor de datos del cliente → dict): ❌ ← SIGUIENTE OPCIÓN A**
- **B2.5 (Streamlit MVP): ❌ ← SIGUIENTE OPCIÓN B**

═══════════════════════════════════════════
## SIGUIENTE PASO — elegir B2.4 o B2.5 (ambos arrancan $0)
═══════════════════════════════════════════
**Opción A — B2.4 extractor**: dado un documento del cliente (factura/orden/PDF),
extraer los campos y armar el dict que consume `generar_xml()`. Empezar determinista
(regex/parsing de los formatos conocidos); el LLM (Sonnet/Haiku) solo si hace falta
extracción difusa → pedir OK antes de gastar. El contrato de salida ya está definido
por el dict de `tests/harness_comex.py` (usarlo como esquema).

**Opción B — B2.5 Streamlit MVP**: UI que tome el dict (o un form), llame `generar_xml()`,
muestre el reporte de trazabilidad (tabla verde/roja por atributo) y ofrezca descargar
el XML pre-timbre. NO tocar el app.py vial; crear `app_comex.py` separado.

Recomendado: B2.4 primero (el MVP sin datos reales extraídos es una cáscara).

═══════════════════════════════════════════
## PENDIENTES / DECISIONES ABIERTAS (heredadas + estado)
═══════════════════════════════════════════
1. **[ABIERTO] Ejemplo GOLD real timbrado anonimizado**. Las 7 plantillas T01–T07 son
   estructuralmente correctas (namespaces/PascalCase/TFD OK, validan XSD) pero traen
   certificado sandbox EKU9003173C9 + IdCCP fabricado + placeholders (ver README_DEFECTOS.md).
   NO bloquean B2.3/B2.4/B2.5. Solo hacen falta para un harness end-to-end fino de timbrado.
2. **[ABIERTO] Extraer c_ClaveUnidad (catCFDI ~2400 claves)** para cerrar hueco B2.1.
   Fuente: catálogo CFDI 4.0 (no CartaPorte). Sin él, Mercancia@ClaveUnidad = advertencia.
3. **[HEREDADO] TFD v11 reconstruido** (no descargado del SAT). Compila y es estándar.
4. **[HEREDADO] P5 (chunking+embeddings normativo)** pendiente (única parte con costo → OK).

═══════════════════════════════════════════
## UBICACIONES CLAVE NUEVAS (rutas absolutas dentro de paso-cero/)
═══════════════════════════════════════════
- Motor Carta Porte:    router/comex_cartaporte.py   (generar_xml)
- Harness motor:        tests/harness_comex.py       (4 asserts verdes, exit 0)
- (insumos ya existían: data/comex/cartaporte31_campos.json, router/comex_catalogos.py,
  xsd/_cfdi40_cartaporte31_agg.xsd, data/comex/templates/plantillas_cartaporte31/*)

═══════════════════════════════════════════
## REGLAS QUE EL SIGUIENTE AGENTE NO DEBE OLVIDAR
═══════════════════════════════════════════
- $0 primero; pedir OK antes de embeddings/evals/Sonnet.
- COMEX aislado del vial: NO tocar índices viales, search.py de prod, ni harness vial.
- Catálogos = JSON determinista, lookup EXACTO, JAMÁS FAISS. Clave mal = Art.184-A CFF.
- El motor NUNCA emite XML con clave de catálogo inválida (devuelve None + reporte).
- El ORDEN de hijos de la xs:sequence IMPORTA; usar dict ORDEN_HIJOS del motor.
- cfdi:Concepto exige ValorUnitario+Importe aun en traslados (TipoComp=T → "0").
- Validar SIEMPRE contra el XSD AGREGADO, no el fragmento del complemento.
- Ningún fix es válido sin harness verde (tests/harness_comex.py para COMEX).
