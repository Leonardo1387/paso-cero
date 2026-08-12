# Documentos de prueba — Carta Porte 3.1 (MVP Streamlit)

> ⚠️ TODO ES FICTICIO Y SIN VALIDEZ FISCAL. Uso exclusivo de pruebas/demos.

Cada archivo `.json` es una **orden de operacion** de un cliente ficticio, en el
formato "plano y humano" que consume `router/comex_extractor.extraer_datos()`
(contrato de entrada documentado en el docstring de ese modulo). El MVP de
Streamlit (`app_comex.py`) los carga desde esta carpeta para demostrar el ciclo:

    orden JSON  ->  extractor  ->  motor CFDI 4.0 + Carta Porte 3.1  ->  timbrado FAKE

## Juegos incluidos

| # | Archivo | Que demuestra |
|---|---------|---------------|
| 1 | cliente_01_cerveceria_del_bajio.json | Caso base con CLAVES de catalogo directas (cerveza). |
| 2 | cliente_02_aguacatera_michoacan_DESCRIPCIONES.json | El cliente escribe DESCRIPCIONES humanas ("Operador", "Kilogramo", "Autotransporte Federal de carga general.") y el extractor las traduce a clave. |
| 3 | cliente_03_cementos_del_centro.json | Carga pesada, config vehicular C3 (cemento). |
| 4 | cliente_04_cafe_altura.json | Camion unitario C2, larga distancia (cafe). |
| 5 | cliente_05_muebleria_occidente.json | Carga voluminosa ligera (muebles de madera). |
| 6 | cliente_06_agroexportadora_valle_verde.json | Perecederos, C3 (limon). |
| 7 | cliente_07_DEMO_VETO_clave_invalida.json | **DEMO DEL VETO**: trae un `perm_sct` inexistente a proposito. El motor NO emite XML (REGLA DURA Art.184-A CFF). Sirve para mostrar el blindaje anti-multa. |

## Notas de diseño (para que los juegos salgan verdes)

- Todos son **traslados nacionales** (`tipo_comprobante="T"`, `transporte_internacional="No"`).
- RFCs `EKU9003173C9` / `URE180429TM6` = RFCs de PRUEBA del SAT (aparecen en las
  plantillas oficiales). NO son de contribuyentes reales.
- El par CP/Colonia `45110` / `0691` (Zapopan, Jalisco) esta verificado en el
  catalogo `c_Colonia`; por eso pasa la validacion cruzada CP<->Colonia.
- `Certificado`/`Sello`/`NoCertificado` son **placeholders**: en produccion los
  aporta el CSD real del emisor. El motor los acepta como entrada.
- El **timbrado es FAKE**: inyecta un `TimbreFiscalDigital` simulado marcado como
  PRUEBA (sin validez fiscal). En la plataforma final lo hara un PAC real.
  Ver `docs/DECISION_TIMBRADO_MVP_vs_PLATAFORMA.md`.

## Como usar en la demo

    streamlit run app_comex.py --server.port 8502

En la barra lateral: "Juego de prueba" -> elige un cliente. Puedes tambien
subir tu propio JSON o pegarlo. Tu (usuario) puedes agregar mas archivos `.json`
a esta carpeta con el mismo esquema y apareceran automaticamente en el selector.
