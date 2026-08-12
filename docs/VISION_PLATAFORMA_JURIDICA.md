# VISIÓN — Plataforma Jurídica (roadmap estratégico, 3 niveles)

> Registrado 2026-07-27 a petición del usuario. Es la dirección de producto de largo plazo.
> El motor RAG agéntico (mismo de vial y COMEX) es domain-agnostic: se reusa en todos los niveles.

═══════════════════════════════════════════════════════════════
NIVEL 1 — B2C (el "cascarón"): plataforma general para abogados
═══════════════════════════════════════════════════════════════
UNA sola plataforma tipo "fuente de verdad" jurídica. El pago libera 1 SECCIÓN
(materia) a elegir: COMEX, o FISCAL, o CORPORATIVO (más materias después).

Cada suscripción incluye:
- Acceso RAG a la fuente de verdad de esa materia (leyes, reglas, normas,
  jurisprudencia + lo publicado en el DOF al día).
- NEWSLETTER DOF diario al correo del equipo: resúmenes de lo publicado ese día
  filtrado por la materia/jurisprudencia del abogado. Idea de precio: ~$500 MXN/mes.
- Herramientas de la materia (ej. COMEX: generación de Carta Porte).

Modelo: costo marginal por suscriptor ≈ $0 (el scrape + clasificación del DOF se
hace 1 vez/día; solo cambia el filtro de entrega por materia). Margen alto.
Escalonable: básico (1 materia) / pro (todas + búsqueda en el cerebro).

Materias objetivo (taxonomía, extensible): FISCAL, COMEX, CORPORATIVO, LABORAL,
ENERGÍA, FINANCIERO, ADMIN/REGULATORIO, JUDICIAL. Arranque: solo COMEX.

═══════════════════════════════════════════════════════════════
NIVEL 2 — B2B (servidores propios): revisión y generación de contratos
═══════════════════════════════════════════════════════════════
Infra propia corriendo una CASCADA de modelos por tarea:
  120B + 32B + 8B + 4B
Reparto de trabajo por dificultad (revisión, generación, extracción, clasificación).

═══════════════════════════════════════════════════════════════
NIVEL 3 — ON-PREM: M&A masivo + due diligence severo
═══════════════════════════════════════════════════════════════
Desde 2 servidores hasta cluster de 8x NVIDIA DGX Spark ≈ 1 TB de RAM unificada.
Cascada de modelos:
  600B + 120B + 64B + 16B + 8B + 4B

CÓMO TRABAJA EL SISTEMA (workflow M&A / due diligence, HITL 3 fases):
- Cerebro (RAG) cargado con TODAS las leyes competentes para los contratos a revisar
  + normas + jurisprudencia + lo que se publique en el DOF al día.
- FASE 1 (máquina, 6–16 h): el sistema revisa los contratos contra la ley/reglas/
  normas/regulación específica. Marca (flag) lo dudoso.
- FASE 2 (HITL, 1–2 abogados junior): pantalla dividida — mitad el contrato, mitad la
  plataforma RAG. Revisan sección por sección contra la ley/reglas/normas. Lo que el
  junior no entiende bien se pone en flag.
- FASE 3 (HITL, abogado senior): última revisión de lo marcado.

═══════════════════════════════════════════════════════════════
BENCHMARK / CASO DE VALIDACIÓN (Citibanamex)
═══════════════════════════════════════════════════════════════
El jefe de fideicomisos de Citibanamex relató: le pagaron a un despacho 5 millones de
pesos y tardaron 1 AÑO en revisar ~3,000 contratos para verificar si cumplían con una
regulación específica (la "Circular Única / Circular 1 Anual 2005") y comprobar si
contenían una cláusula en particular.
Hipótesis con este esquema (sistema + 2 abogados HITL): reducir el tiempo a ~2 MESES.
→ Este es el músculo "Auditoría Masiva / Due Diligence" = el validador de
  claves/estructura contra norma, pero invertido (auditar en vez de generar).

═══════════════════════════════════════════════════════════════
NOTA DE CONTINUIDAD
═══════════════════════════════════════════════════════════════
El MVP actual (COMEX / Carta Porte 3.1 en Streamlit) construye literalmente la mitad
del motor de los niveles 2 y 3: la Fase 12 (generación de documentos) = corazón del
"Motor de Estructuración Fiduciaria"; el validador determinista = base de la auditoría
masiva. El Monitor DOF + resúmenes = el "newsletter" del Nivel 1.
