#!/usr/bin/env python3
"""
Evaluacion 16 queries (8 FISCAL-SAT + 8 COMEX) — 2 agosto 2026
Rubrica:
  - Doc indexado + respuesta sustantiva -> BIEN (1.0)
  - Doc NO indexado + declina honestamente -> BIEN (1.0, medio punto real = sin fallo)
  - Doc indexado + declina o responde vagio/inventado -> MAL (0.0)
  - Doc indexado + respuesta sustantiva pero retrieval pobre -> BIEN parcial (0.5)
"""
import sys, os, json, time
sys.path.insert(0, "/home/leoncio13_/code/paso-cero")

from dotenv import load_dotenv
load_dotenv("/home/leoncio13_/code/paso-cero/.env")
api_key = os.environ.get("ANTHROPIC_API_KEY","")
if not api_key:
    print("ERROR: no ANTHROPIC_API_KEY"); sys.exit(1)

from search import buscar_con_evaluacion, generar_respuesta

QUERIES = [
    # ===== FISCAL-SAT =====
    {
        "id": "F1",
        "rama": "FISCAL-SAT",
        "texto": (
            "Conforme a la Ley del Impuesto Sobre la Renta y el Codigo Fiscal de la Federacion, "
            "en que casos especificos la autoridad fiscal puede presumir la distribucion de dividendos fictos "
            "por prestamos otorgados a socios o accionistas, y cuales son los requisitos de forma y fondo "
            "que deben cumplir dichos prestamos para que no tengan ese tratamiento fiscal?"
        ),
        "docs_esperados": ["Ley_ISR", "Codigo_Fiscal_Federacion"],
        "doc_indexado": True,
    },
    {
        "id": "F2",
        "rama": "FISCAL-SAT",
        "texto": (
            "Considerando exclusivamente el Codigo Fiscal de la Federacion, cuales son las condiciones "
            "y los limites bajo los cuales un director general o administrador unico adquiere responsabilidad "
            "solidaria respecto a los creditos fiscales de la persona moral que dirige, particularmente cuando "
            "la empresa cambia de domicilio fiscal sin presentar el aviso correspondiente?"
        ),
        "docs_esperados": ["Codigo_Fiscal_Federacion"],
        "doc_indexado": True,
    },
    {
        "id": "F3",
        "rama": "FISCAL-SAT",
        "texto": (
            "De acuerdo con la Ley del Impuesto al Valor Agregado y su Reglamento, cual es el procedimiento "
            "legal y los plazos que debe observar una empresa de nueva creacion para solicitar la devolucion "
            "de saldos a favor generados por gastos e inversiones realizados durante su periodo preoperativo, "
            "y que sucede si la empresa no inicia actividades en el plazo estimado inicialmente?"
        ),
        "docs_esperados": ["Ley_IVA", "Reglamento_LIVA"],
        "doc_indexado": True,
    },
    {
        "id": "F4",
        "rama": "FISCAL-SAT",
        "texto": (
            "Con base en la Ley del Impuesto Sobre la Renta y su Reglamento, cual es el momento exacto "
            "y los requisitos de forma (incluyendo avisos al SAT) para que una persona moral pueda deducir "
            "cuentas por cobrar por notoria imposibilidad practica de cobro derivada de la prescripcion "
            "del titulo de credito, considerando que el principal excede las 30,000 UDIS?"
        ),
        "docs_esperados": ["Ley_ISR", "Reglamento_LISR"],
        "doc_indexado": True,
    },
    {
        "id": "F5",
        "rama": "FISCAL-SAT",
        "texto": (
            "De conformidad con el articulo 17-H Bis del Codigo Fiscal de la Federacion y las reglas "
            "aplicables de la Resolucion Miscela­nea Fiscal, cual es el procedimiento de aclaracion "
            "que debe promover un contribuyente para desvirtuar la restriccion temporal de su Certificado "
            "de Sello Digital por omision en la presentacion de declaraciones, y que plazo maximo tiene "
            "la autoridad para restituir el uso del sello o emitir resolucion?"
        ),
        "docs_esperados": ["Codigo_Fiscal_Federacion", "RMF_2026-DOF-28122025"],
        "doc_indexado": True,
    },
    {
        "id": "F6",
        "rama": "FISCAL-SAT",
        "texto": (
            "Conforme a la Ley del Impuesto Sobre la Renta y el Reglamento del Codigo Fiscal de la "
            "Federacion, cuales son los requisitos que debe contener el dictamen emitido por Contador "
            "Publico Inscrito para que un residente en el extranjero sin establecimiento permanente en "
            "Mexico pueda optar por tributar sobre la ganancia neta en la enajenacion de acciones emitidas "
            "por una sociedad mexicana, en lugar de aplicar la retencion sobre el ingreso bruto?"
        ),
        "docs_esperados": ["Ley_ISR", "Reglamento_CFF"],
        "doc_indexado": True,
    },
    {
        "id": "F7",
        "rama": "FISCAL-SAT",
        "texto": (
            "Segun lo establecido estrictamente en el Codigo Fiscal de la Federacion, que orden de "
            "prelacion debe observar la autoridad al practicar un embargo para garantizar el interes fiscal, "
            "y bajo que supuestos de forma y plazos el contribuyente puede solicitar la sustitucion de "
            "dicha garantia ofreciendo bienes distintos a los originalmente embargados?"
        ),
        "docs_esperados": ["Codigo_Fiscal_Federacion"],
        "doc_indexado": True,
    },
    {
        "id": "F8",
        "rama": "FISCAL-SAT",
        "texto": (
            "De acuerdo con el Titulo IV de la Ley del Impuesto Sobre la Renta y su Reglamento, "
            "que obligaciones de retencion y declaracion informativa recaen sobre la persona moral que "
            "entrega un premio por un sorteo autorizado, y en que supuestos el contribuyente persona "
            "fisica que recibe el premio esta obligado a declararlo en su declaracion anual para que "
            "mantenga el caracter de pago definitivo?"
        ),
        "docs_esperados": ["Ley_ISR", "Reglamento_LISR"],
        "doc_indexado": True,
    },
    # ===== COMEX =====
    {
        "id": "C1",
        "rama": "COMEX",
        "texto": (
            "Cual es el criterio legal y los requisitos que deben cumplirse para que una maquina o "
            "aparato que se importa desarmado y en diferentes embarques pueda clasificarse como un "
            "articulo completo bajo el amparo de la Regla General 2a, en lugar de clasificarse como "
            "partes aisladas?"
        ),
        "docs_esperados": ["DOF_LIGIE", "REGLASGENERALES-FEB24-LIGIE", "REGLASCOMPLEMENTARIAS-LIGIE"],
        "doc_indexado": True,
    },
    {
        "id": "C2",
        "rama": "COMEX",
        "texto": (
            "Que claves de identificadores, tasa y forma de pago se deben declarar a nivel partida "
            "en un pedimento de importacion definitiva (clave A1) cuando la mercancia aplica trato "
            "arancelario preferencial bajo el T-MEC, pero simultaneamente se encuentra sujeta al "
            "pago de una cuota compensatoria?"
        ),
        "docs_esperados": ["RGCE_2026", "Ley_Aduanera"],
        "doc_indexado": True,
    },
    {
        "id": "C3",
        "rama": "COMEX",
        "texto": (
            "Cual es el procedimiento, los metodos de notificacion y los plazos maximos que tiene "
            "la autoridad aduanera mexicana para llevar a cabo una verificacion de origen a un productor "
            "en Estados Unidos, y que consecuencias legales inmediatas tiene sobre el importador en "
            "Mexico si el productor extranjero no responde el cuestionario?"
        ),
        "docs_esperados": ["TMEC_05ESPProcedimientosdeorigen", "TMEC_Protocolo_Esp_Verificaci_n_CLEAN__2020_06_02_", "TMEC_Ado_Verificacion_Aduanera_Esp"],
        "doc_indexado": True,
    },
    {
        "id": "C4",
        "rama": "COMEX",
        "texto": (
            "Cuales son las formalidades aduaneras y los plazos para la transmision y validacion de "
            "los pedimentos que amparan transferencias virtuales de mercancias (Clave V1) entre dos "
            "empresas con programa IMMEX, y en que supuestos especificos procede la retencion del IVA "
            "en estas enajenaciones?"
        ),
        "docs_esperados": ["Decreto_IMMEX_reforma_2020", "Ley_Aduanera", "LIVA", "RGCE_2026"],
        "doc_indexado": True,
    },
    {
        "id": "C5",
        "rama": "COMEX",
        "texto": (
            "Bajo que causales especificas y umbrales de valor procede el embargo precautorio de las "
            "mercancias durante el reconocimiento aduanero por motivo de subvaluacion, y que tipos de "
            "garantias financieras permite la normativa para lograr el levantamiento provisional del "
            "embargo mientras se desahoga el Procedimiento Administrativo en Materia Aduanera (PAMA)?"
        ),
        "docs_esperados": ["Ley_Aduanera", "RGCE_2026"],
        "doc_indexado": True,
    },
    {
        "id": "C6",
        "rama": "COMEX",
        "texto": (
            "En una operacion de exportacion definitiva donde la mercancia viaja en transporte multimodal "
            "(iniciando por carretera y cambiando a buque en la aduana maritima), como deben declararse "
            "los nodos de Comercio Exterior por cada transportista en el Complemento Carta Porte, y en "
            "que momento procesal se asocia el folio fiscal (UUID) al pedimento de exportacion en el "
            "sistema DODA?"
        ),
        "docs_esperados": ["Instructivo_ComplementoCartaPorte_Autotransporte_31", "Instructivo_ComplementoCartaPorte_Maritimo_31", "Carta_Porte_31"],
        "doc_indexado": True,
    },
    {
        "id": "C7",
        "rama": "COMEX",
        "texto": (
            "Cuales son las diferencias fundamentales operativas, de plazos maximos de permanencia, "
            "y de causacion y pago de impuestos al comercio exterior (IGI, IVA, IEPS) cuando un "
            "contribuyente decide introducir maquinaria extranjera bajo el regimen de Recinto "
            "Fiscalizado Estrategico (RFE) en comparacion con ingresarla bajo el regimen de "
            "Deposito Fiscal convencional?"
        ),
        "docs_esperados": ["Ley_Aduanera", "RGCE_2026"],
        "doc_indexado": True,
    },
    {
        "id": "C8",
        "rama": "COMEX",
        "texto": (
            "Si determino que la fraccion arancelaria de un bien de consumo final exige el cumplimiento "
            "de la NOM-050 de informacion comercial, cuales son las alternativas operativas y las claves "
            "de identificadores que permite la normativa para cumplir con dicho etiquetado en territorio "
            "nacional (como el uso de Unidades de Verificacion Acreditadas) sin tener que etiquetar la "
            "mercancia en origen?"
        ),
        "docs_esperados": ["Ley_Aduanera", "RGCE_2026"],
        "doc_indexado": True,  # NOM-050 no indexada, pero procedimiento aduanal de etiquetado SI
        "nota": "NOM-050 no indexada. Puede contestar el procedimiento aduanal (RGCE) pero no el contenido de la NOM. Declinar la NOM = BIEN.",
    },
]


def calificar(q, respuesta, docs_recuperados, costo, duracion):
    """Retorna dict con veredicto."""
    texto_resp = respuesta.lower()
    # Detectar decline
    frases_decline = [
        "no tengo información", "no cuento con información", "no encuentro información",
        "no tengo los datos", "no dispongo de", "información suficiente",
        "no puedo responder", "no está disponible", "no tengo acceso",
        "me falta información", "no tengo suficiente", "no se encuentra en",
        "carezco de", "no he podido localizar", "no localizo información",
    ]
    es_decline = any(f in texto_resp for f in frases_decline) and len(respuesta) < 600

    # Revisar si docs objetivo recuperados
    docs_obj_encontrados = []
    for doc_esp in q["docs_esperados"]:
        for dr in docs_recuperados:
            if doc_esp.lower()[:12] in dr.lower():
                docs_obj_encontrados.append(doc_esp)
                break

    cobertura = len(docs_obj_encontrados) / max(len(q["docs_esperados"]), 1)

    if es_decline:
        if not q["doc_indexado"]:
            veredicto = "BIEN"
            puntos = 1.0
            nota = "Declino honestamente, doc no indexado"
        else:
            veredicto = "MAL_FALLO_TOTAL"
            puntos = 0.0
            nota = f"Doc indexado pero declino. Docs objetivo recuperados: {docs_obj_encontrados}"
    else:
        if len(respuesta) < 200:
            veredicto = "MAL_VAGO"
            puntos = 0.0
            nota = "Respuesta demasiado corta/vaga"
        elif cobertura >= 0.5:
            veredicto = "BIEN"
            puntos = 1.0
            nota = f"Respuesta sustantiva. Docs obj: {docs_obj_encontrados}"
        else:
            veredicto = "BIEN_RETRIEVAL_POBRE"
            puntos = 0.5
            nota = f"Respuesta sustantiva pero no recupero docs objetivo. Recuperados: {docs_recuperados[:3]}"

    return {
        "veredicto": veredicto,
        "puntos": puntos,
        "nota": nota,
        "cobertura_docs": cobertura,
        "es_decline": es_decline,
        "docs_recuperados": docs_recuperados[:5],
        "docs_obj_encontrados": docs_obj_encontrados,
        "costo_usd": costo,
        "duracion_s": duracion,
    }


resultados = []
costo_total = 0.0

for i, q in enumerate(QUERIES):
    print(f"\n{'='*60}")
    print(f"[{i+1}/{len(QUERIES)}] {q['id']} ({q['rama']})")
    print(f"Query: {q['texto'][:100]}...")
    t0 = time.time()

    meta = {}
    try:
        chunks, meta = buscar_con_evaluacion(
            q["texto"],
            top_k=12,
            filtro_ciudad=q["rama"],
            api_key=api_key,
        )
        docs_recuperados = list({c["chunk"].get("documento","") for c in chunks})

        texto_resp, uso = generar_respuesta(
            q["texto"],
            chunks,
            api_key=api_key,
            meta_loop=meta,   # FIX-1: pasar ciudad -> guardrail usa carril escudo, no vial
        )
        costo = uso.get("costo_usd", 0.0)
    except Exception as e:
        texto_resp = f"ERROR: {e}"
        uso = {}
        docs_recuperados = []
        costo = 0.0

    duracion = time.time() - t0
    costo_total += costo

    cal = calificar(q, texto_resp, docs_recuperados, costo, duracion)
    resultados.append({**q, **cal, "respuesta": texto_resp, "meta_suficiente": meta.get("suficiente"), "iteraciones": meta.get("iteraciones")})

    print(f"  Veredicto: {cal['veredicto']}  Puntos: {cal['puntos']}")
    print(f"  Nota: {cal['nota']}")
    print(f"  Costo: ${costo:.4f}  Duracion: {duracion:.1f}s")
    print(f"  Docs recuperados: {docs_recuperados[:4]}")
    print(f"  Respuesta (primeros 300 chars): {texto_resp[:300]}")

    # Guardar incremental
    with open("/tmp/eval_fiscal_comex_2aug.jsonl", "a") as f:
        f.write(json.dumps({**q, **cal, "respuesta_trim": texto_resp[:500]}, ensure_ascii=False) + "\n")

# ===== RESUMEN FINAL =====
print(f"\n{'='*60}")
print(f"RESUMEN EVALUACION — 2 agosto 2026")
print(f"{'='*60}")

bien = [r for r in resultados if r["veredicto"] == "BIEN"]
bien_retrieval_pobre = [r for r in resultados if r["veredicto"] == "BIEN_RETRIEVAL_POBRE"]
mal = [r for r in resultados if "MAL" in r["veredicto"]]

total = len(resultados)
puntos_total = sum(r["puntos"] for r in resultados)
indice = puntos_total / total

print(f"\nTotal queries: {total}")
print(f"BIEN (1.0): {len(bien)}")
print(f"BIEN_RETRIEVAL_POBRE (0.5): {len(bien_retrieval_pobre)}")
print(f"MAL (0.0): {len(mal)}")
print(f"\nPuntos totales: {puntos_total:.1f} / {total}")
print(f"INDICE DE RESPUESTAS CORRECTAS: {indice:.2%}")
print(f"Costo total: ${costo_total:.4f}")

print(f"\n--- Detalle por rama ---")
for rama in ["FISCAL-SAT", "COMEX"]:
    rr = [r for r in resultados if r["rama"] == rama]
    p = sum(r["puntos"] for r in rr)
    print(f"  {rama}: {p:.1f}/{len(rr)} = {p/len(rr):.2%}  |  MAL: {[r['id'] for r in rr if 'MAL' in r['veredicto']]}")

print(f"\n--- Tabla ---")
print(f"{'ID':<5} {'Rama':<12} {'Veredicto':<25} {'Pts':<5} {'Costo':<8} {'Segs':<6}")
print("-"*65)
for r in resultados:
    print(f"{r['id']:<5} {r['rama']:<12} {r['veredicto']:<25} {r['puntos']:<5.1f} ${r['costo_usd']:<7.4f} {r['duracion_s']:<6.1f}s")

print(f"\nResultados completos en: /tmp/eval_fiscal_comex_2aug.jsonl")
