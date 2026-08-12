# DECISIÓN — Timbrado: MVP Streamlit (FAKE) vs Plataforma final (PAC real)

> Fecha: 2026-07-18. Dominio: COMEX / Carta Porte 3.1. Aislado del dominio vial.
> Origen: instrucción explícita del usuario al cerrar B2.5 (Streamlit MVP).

## Contexto

El motor B2.3 (`router/comex_cartaporte.py`) produce un CFDI 4.0 + Complemento
Carta Porte 3.1 **PRE-TIMBRE**: XML estructuralmente válido contra el XSD oficial,
pero SIN el nodo `TimbreFiscalDigital` (UUID + SelloSAT + FechaTimbrado). Ese nodo
sólo lo genera un PAC (Proveedor Autorizado de Certificación) autorizado por el SAT.

## Decisión (dos etapas)

### Etapa 1 — MVP Streamlit (AHORA): TIMBRADO FAKE
- El MVP se usa **exclusivamente para pruebas con documentación falsa**, para que
  personas que elaboran Carta Porte lo revisen y validen el flujo de captura →
  extracción → generación de XML.
- NO se conecta ningún PAC. Se implementa un **timbrado FAKE** determinista
  (`router/comex_timbrado_fake.py`) que inyecta un `TimbreFiscalDigital` v1.1
  ESTRUCTURALMENTE VÁLIDO contra el XSD, pero marcado inequívocamente como PRUEBA:
    - `RfcProvCertif = "XXX010101000"` (RFC de proveedor ficticio, patrón válido).
    - `Leyenda = "CFDI DE PRUEBA - TIMBRE SIMULADO - SIN VALIDEZ FISCAL"`.
    - UUID/SelloCFD/SelloSAT generados localmente (NO provienen del SAT).
- Objetivo: cerrar visualmente el ciclo "documento → Carta Porte timbrada" en la
  demo, sin costo, sin credenciales, sin riesgo fiscal.

### Etapa 2 — Plataforma final (DESPUÉS): PAC REAL
- Una vez validado el MVP con usuarios reales, se construye una **web app PWA**
  con todas las funciones y todas las APIs necesarias.
- Se **SÍ** implementará la secuencia completa de integración con un **PAC real**
  (ej. Finkok / SW sapien / Facturama) vía su API, de modo que **desde nuestro
  lado se ejecute el proceso al 100%** y el cliente reciba su **Carta Porte
  timbrada lista para salir a ruta** (con UUID + SelloSAT reales del SAT).
- Requisitos de esa etapa (pendientes, con costo → pedir OK):
    1. Contratar PAC y credenciales de sandbox + producción.
    2. CSD real del emisor (Certificado/NoCertificado/Sello) — hoy son placeholders.
    3. Sellado real de la cadena original (no simulado).
    4. Ejemplo GOLD timbrado real anonimizado para harness end-to-end.

## Regla dura que NO cambia entre etapas
El timbrado (fake o real) SÓLO se ejecuta sobre un XML que el motor B2.3 ya
declaró `reporte["ok"] == True`. Una clave de catálogo inválida = Art.184-A CFF:
el motor veta y NO hay timbre. El timbrado nunca "arregla" un XML inválido.
