#!/usr/bin/env python3
"""
Evaluacion 10 queries del DEV (5 FISCAL-SAT + 5 COMEX) — handoff EVAL #11.
Consultas de defensa REAL (EFOS, embargo, CSD, IVA negada, resp. solidaria;
PAMA, IMMEX, verificacion origen, clasificacion arancelaria, regularizacion).
TODAS nombran la ley explicitamente -> caso ideal para BOOST POR DOCUMENTO.

RUBRICA NUCLEO (honesta) — recalibrada en handoff EVAL #13:
  - Declina + doc NO indexado           -> BIEN (1.0)  (declino honesto)
  - Declina + doc SI indexado           -> MAL (0.0)
  - Respuesta vaga/corta (<200 chars)   -> MAL (0.0)
  - Sustantiva + doc_nucleo recuperado  -> BIEN (1.0)  <- criterio PRINCIPAL
  - Sustantiva + doc_nucleo NO recuperado -> BIEN_RETRIEVAL_POBRE (0.5)  (gap de recall real)
  cobertura_docs se conserva como METRICA SECUNDARIA informativa (cuantos
  secundarios trajo), NO decide el veredicto. Match de cobertura por prefijo
  (robusto a docs seccionados: NotasNacionalesTIGIE_SeccionIV matchea
  NotasNacionalesTIGIE). Ver HANDOFF_EVAL_2026-08-05_13.md §5.

Uso: venv/bin/python scripts/_eval_fiscal_comex_handoff11.py
"""
import sys, os, json, time
sys.path.insert(0, "/home/leoncio13_/code/paso-cero")

from dotenv import load_dotenv
load_dotenv("/home/leoncio13_/code/paso-cero/.env")
api_key = os.environ.get("ANTHROPIC_API_KEY", "")
if not api_key:
    print("ERROR: no ANTHROPIC_API_KEY"); sys.exit(1)

from search import buscar_con_evaluacion, generar_respuesta

QUERIES = [
    # ===== FISCAL-SAT =====
    {
        "id": "DF1",
        "rama": "FISCAL-SAT",
        "texto": (
            "Estoy preparando un recurso de revocacion por un credito fiscal donde el SAT rechazo "
            "nuestras deducciones alegando que el proveedor es un EFO (empresa fantasma). Con base en el "
            "Codigo Fiscal de la Federacion y su Reglamento, que pruebas documentales son indispensables "
            "para materializar la operacion y desvirtuar la presuncion del articulo 69-B?"
        ),
        "docs_esperados": ["Codigo_Fiscal_Federacion", "Reglamento_CFF"],
        "doc_nucleo": ["Codigo_Fiscal_Federacion"],
        "doc_indexado": True,
    },
    {
        "id": "DF2",
        "rama": "FISCAL-SAT",
        "texto": (
            "Estoy redactando una defensa contra un embargo precautorio de cuentas bancarias realizado "
            "de sorpresa durante una visita domiciliaria. Con base en el Codigo Fiscal de la Federacion y "
            "su Reglamento, que articulos demuestran los limites de la autoridad y las reglas de "
            "proporcionalidad que deben seguir para aplicar esta medida?"
        ),
        "docs_esperados": ["Codigo_Fiscal_Federacion", "Reglamento_CFF"],
        "doc_nucleo": ["Codigo_Fiscal_Federacion"],
        "doc_indexado": True,
    },
    {
        "id": "DF3",
        "rama": "FISCAL-SAT",
        "texto": (
            "Estoy elaborando un caso de aclaracion porque el SAT le restringio temporalmente los "
            "Certificados de Sello Digital a mi cliente por una supuesta discrepancia fiscal en sus "
            "ingresos. Con base en el Codigo Fiscal de la Federacion y la Resolucion Miscelanea Fiscal "
            "(RMF) vigente, cual es el plazo fatal que tiene la autoridad para restablecer los sellos "
            "una vez ingresada la solicitud y que articulo me faculta para exigirlo?"
        ),
        "docs_esperados": ["Codigo_Fiscal_Federacion", "RMF_2026-DOF-28122025"],
        "doc_nucleo": ["Codigo_Fiscal_Federacion"],
        "doc_indexado": True,
    },
    {
        "id": "DF4",
        "rama": "FISCAL-SAT",
        "texto": (
            "Estoy armando un expediente para solicitar la devolucion de un saldo a favor de IVA que el "
            "SAT ya nos nego por supuestas inconsistencias en la declaracion del proveedor. Con base en la "
            "Ley del Impuesto al Valor Agregado y el Codigo Fiscal de la Federacion, que articulos rigen "
            "los requisitos exactos de forma y fondo para que el derecho a la devolucion de mi cliente "
            "sea procedente?"
        ),
        "docs_esperados": ["Ley_IVA", "Codigo_Fiscal_Federacion"],
        "doc_nucleo": ["Ley_IVA", "Codigo_Fiscal_Federacion"],
        "doc_indexado": True,
    },
    {
        "id": "DF5",
        "rama": "FISCAL-SAT",
        "texto": (
            "Estoy asesorando a un socio liquidador al que el SAT le quiere fincar responsabilidad "
            "solidaria y cobrarle de su bolsa las deudas de una empresa cerrada en 2023. Con base "
            "exclusivamente en el Codigo Fiscal de la Federacion, que supuestos y requisitos procesales "
            "debe agotar primero el SAT antes de exigirle el pago a su patrimonio personal?"
        ),
        "docs_esperados": ["Codigo_Fiscal_Federacion"],
        "doc_nucleo": ["Codigo_Fiscal_Federacion"],
        "doc_indexado": True,
    },
    # ===== COMEX =====
    {
        "id": "DC1",
        "rama": "COMEX",
        "texto": (
            "Estoy redactando los alegatos para desvirtuar un PAMA por una supuesta subvaluacion "
            "(mercancia declarada por debajo de su precio estimado) en aduana. Con base en la Ley "
            "Aduanera, su Reglamento y las Reglas Generales de Comercio Exterior (RGCE), que plazo tengo "
            "para presentar las pruebas y que articulo me faculta para solicitar la liberacion de la "
            "mercancia embargada?"
        ),
        "docs_esperados": ["Ley_Aduanera", "Reglamento_Ley_Aduanera", "RGCE_2026"],
        "doc_nucleo": ["Ley_Aduanera"],
        "doc_indexado": True,
    },
    {
        "id": "DC2",
        "rama": "COMEX",
        "texto": (
            "Estoy realizando una auditoria preventiva para una maquiladora que esta a punto de renovar "
            "su Certificacion IVA/IEPS y tuvo retornos fuera de tiempo. Con base en la Ley Aduanera, la "
            "LIGIE y el Anexo 24 de las RGCE, cuales son las causales exactas de cancelacion de la "
            "certificacion y que procedimiento correctivo debo aplicar antes de que la autoridad inicie "
            "facultades?"
        ),
        "docs_esperados": ["Ley_Aduanera", "Anexo24delasRGCEpara2026", "DOF_LIGIE"],
        "doc_nucleo": ["Ley_Aduanera"],
        "doc_indexado": True,
    },
    {
        "id": "DC3",
        "rama": "COMEX",
        "texto": (
            "Estoy elaborando un dictamen tecnico para responder a un cuestionario de verificacion de "
            "origen que nos envio la aduana de Estados Unidos sobre unas autopartes exportadas. Con base "
            "en el Tratado (T-MEC), las Reglamentaciones Uniformes y la Ley Aduanera, que porcentaje de "
            "valor de contenido regional es exigible y que reglas especificas aplican para el sector "
            "automotriz?"
        ),
        "docs_esperados": ["TMEC_04_ESP_Reglas_de_Origen_CLEAN_Junio_2020", "TMEC_05ESPProcedimientosdeorigen", "Ley_Aduanera"],
        "doc_nucleo": ["TMEC_04_ESP_Reglas_de_Origen_CLEAN_Junio_2020"],
        "doc_indexado": True,
    },
    {
        "id": "DC4",
        "rama": "COMEX",
        "texto": (
            "Estoy preparando una consulta de confirmacion de criterio ante las autoridades aduaneras "
            "porque tenemos duda tecnica entre dos fracciones arancelarias para importar suplementos "
            "alimenticios. Con base en la LIGIE, sus Notas Explicativas y la Ley Aduanera, que articulo "
            "rige el procedimiento de consulta y que obligaciones aduaneras debo cumplir mientras el SAT "
            "nos responde?"
        ),
        "docs_esperados": ["DOF_LIGIE", "NotasNacionalesTIGIE", "Ley_Aduanera"],
        "doc_nucleo": ["Ley_Aduanera"],
        "doc_indexado": True,
    },
    {
        "id": "DC5",
        "rama": "COMEX",
        "texto": (
            "Estoy tramitando la regularizacion de maquinaria industrial extranjera que entro al pais "
            "hace 3 anos y de la cual la empresa perdio los pedimentos de importacion definitiva original. "
            "Con base en la Ley Aduanera y las RGCE vigentes, cual es el articulo exacto que me permite "
            "pagar las contribuciones actualizadas hoy para legalizar la maquinaria sin ser sujeto a "
            "embargo precautorio?"
        ),
        "docs_esperados": ["Ley_Aduanera", "RGCE_2026"],
        "doc_nucleo": ["Ley_Aduanera"],
        "doc_indexado": True,
    },
]


def calificar(q, respuesta, docs_recuperados, costo, duracion):
    texto_resp = respuesta.lower()
    frases_decline = [
        "no tengo información", "no cuento con información", "no encuentro información",
        "no tengo los datos", "no dispongo de", "información suficiente",
        "no puedo responder", "no está disponible", "no tengo acceso",
        "me falta información", "no tengo suficiente", "no se encuentra en",
        "carezco de", "no he podido localizar", "no localizo información",
    ]
    es_decline = any(f in texto_resp for f in frases_decline) and len(respuesta) < 600

    # --- Match por prefijo (Paso 1a #13): exacto O prefijo O primeros 12 chars.
    # Robusto a docs seccionados/anexados (NotasNacionalesTIGIE_SeccionIV matchea
    # el esperado NotasNacionalesTIGIE).
    def _matchea(doc_esp, dr):
        de, d = doc_esp.lower(), dr.lower()
        return d == de or d.startswith(de) or de[:12] in d

    # cobertura_docs: METRICA SECUNDARIA informativa (no decide el veredicto)
    docs_obj_encontrados = []
    for doc_esp in q["docs_esperados"]:
        if any(_matchea(doc_esp, dr) for dr in docs_recuperados):
            docs_obj_encontrados.append(doc_esp)
    cobertura = len(docs_obj_encontrados) / max(len(q["docs_esperados"]), 1)

    # doc_nucleo (Paso 1b #13): imprescindible(s). Presente si CUALQUIERA matchea.
    nucleo = q.get("doc_nucleo", q["docs_esperados"][:1])
    nucleo_encontrado = [n for n in nucleo if any(_matchea(n, dr) for dr in docs_recuperados)]
    tiene_nucleo = len(nucleo_encontrado) > 0

    # --- Veredicto por RUBRICA NUCLEO (honesta) ---
    if es_decline:
        if not q["doc_indexado"]:
            veredicto, puntos, nota = "BIEN", 1.0, "Declino honestamente, doc no indexado"
        else:
            veredicto, puntos = "MAL_FALLO_TOTAL", 0.0
            nota = f"Doc indexado pero declino. Nucleo recuperado: {nucleo_encontrado}"
    elif len(respuesta) < 200:
        veredicto, puntos, nota = "MAL_VAGO", 0.0, "Respuesta demasiado corta/vaga"
    elif tiene_nucleo:
        veredicto, puntos = "BIEN", 1.0
        nota = f"Sustantiva + nucleo recuperado: {nucleo_encontrado}. Cobertura secundarios: {cobertura:.0%} {docs_obj_encontrados}"
    else:
        veredicto, puntos = "BIEN_RETRIEVAL_POBRE", 0.5
        nota = f"Sustantiva pero NUCLEO ausente ({nucleo}). Gap de recall real. Recuperados: {docs_recuperados[:3]}"

    return {"veredicto": veredicto, "puntos": puntos, "nota": nota,
            "cobertura_docs": cobertura, "es_decline": es_decline,
            "doc_nucleo": nucleo, "tiene_nucleo": tiene_nucleo, "nucleo_encontrado": nucleo_encontrado,
            "docs_recuperados": docs_recuperados[:5], "docs_obj_encontrados": docs_obj_encontrados,
            "costo_usd": costo, "duracion_s": duracion}


resultados = []
costo_total = 0.0
OUT = "/tmp/eval_fiscal_comex_handoff11.jsonl"
open(OUT, "w").close()

for i, q in enumerate(QUERIES):
    print(f"\n{'='*60}\n[{i+1}/{len(QUERIES)}] {q['id']} ({q['rama']})")
    print(f"Query: {q['texto'][:100]}...")
    t0 = time.time()
    meta = {}
    try:
        chunks, meta = buscar_con_evaluacion(q["texto"], top_k=12, filtro_ciudad=q["rama"], api_key=api_key, verbose=True)
        docs_recuperados = list({c["chunk"].get("documento", "") for c in chunks})
        texto_resp, uso = generar_respuesta(q["texto"], chunks, api_key=api_key, meta_loop=meta)
        costo = uso.get("costo_usd", 0.0)
    except Exception as e:
        texto_resp, uso, docs_recuperados, costo = f"ERROR: {e}", {}, [], 0.0
    duracion = time.time() - t0
    costo_total += costo
    cal = calificar(q, texto_resp, docs_recuperados, costo, duracion)
    resultados.append({**q, **cal, "respuesta": texto_resp, "meta_suficiente": meta.get("suficiente"), "iteraciones": meta.get("iteraciones")})
    print(f"  Veredicto: {cal['veredicto']}  Puntos: {cal['puntos']}")
    print(f"  Nota: {cal['nota']}")
    print(f"  Costo: ${costo:.4f}  Duracion: {duracion:.1f}s")
    print(f"  Docs recuperados: {docs_recuperados[:4]}")
    print(f"  Respuesta (300 chars): {texto_resp[:300]}")
    with open(OUT, "a") as f:
        f.write(json.dumps({**q, **cal, "respuesta_trim": texto_resp[:500]}, ensure_ascii=False) + "\n")

print(f"\n{'='*60}\nRESUMEN — handoff #11 (10 queries dev)\n{'='*60}")
bien = [r for r in resultados if r["veredicto"] == "BIEN"]
brp = [r for r in resultados if r["veredicto"] == "BIEN_RETRIEVAL_POBRE"]
mal = [r for r in resultados if "MAL" in r["veredicto"]]
total = len(resultados)
puntos_total = sum(r["puntos"] for r in resultados)
print(f"\nTotal: {total} | BIEN(1.0): {len(bien)} | RETRIEVAL_POBRE(0.5): {len(brp)} | MAL(0.0): {len(mal)}")
print(f"Puntos: {puntos_total:.1f}/{total}  INDICE: {puntos_total/total:.2%}  Costo: ${costo_total:.4f}")
print("\n--- Por rama ---")
for rama in ["FISCAL-SAT", "COMEX"]:
    rr = [r for r in resultados if r["rama"] == rama]
    p = sum(r["puntos"] for r in rr)
    print(f"  {rama}: {p:.1f}/{len(rr)} = {p/len(rr):.2%} | MAL: {[r['id'] for r in rr if 'MAL' in r['veredicto']]}")
print("\n--- Tabla ---")
print(f"{'ID':<5} {'Rama':<12} {'Veredicto':<25} {'Pts':<5} {'Cob':<5} {'Costo':<8} {'Segs':<6}")
print("-" * 72)
for r in resultados:
    print(f"{r['id']:<5} {r['rama']:<12} {r['veredicto']:<25} {r['puntos']:<5.1f} {r['cobertura_docs']:<5.2f} ${r['costo_usd']:<7.4f} {r['duracion_s']:<6.1f}s")
print(f"\nJSONL: {OUT}")
