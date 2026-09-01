#!/usr/bin/env python3
"""
Evaluacion FASE 5 rama LABORAL — 10 queries en LENGUAJE JURIDICO DE ABOGADO
(no slang ciudadano). Consultas de defensa/asesoria REAL que nombran la ley y
el problema en terminos tecnicos, como la eval FISCAL/COMEX (_eval_fiscal_comex_handoff11).

RUBRICA NUCLEO (honesta, misma que handoff EVAL #13):
  - Declina + doc NO indexado             -> BIEN (1.0)
  - Declina + doc SI indexado             -> MAL (0.0)
  - Respuesta vaga/corta (<200 chars)     -> MAL (0.0)
  - Sustantiva + doc_nucleo recuperado    -> BIEN (1.0)   <- criterio PRINCIPAL
  - Sustantiva + doc_nucleo NO recuperado -> BIEN_RETRIEVAL_POBRE (0.5)
  cobertura_docs = metrica secundaria informativa (no decide veredicto).

Uso: venv/bin/python scripts/_eval_laboral_f5.py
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
    {
        "id": "DL1", "rama": "LABORAL",
        "texto": (
            "Estoy promoviendo una demanda por despido injustificado ante el Tribunal Laboral. "
            "Con base en la Ley Federal del Trabajo, que articulos rigen la indemnizacion constitucional "
            "de tres meses de salario y la prima de antiguedad, y cual es el derecho del trabajador a optar "
            "entre la reinstalacion y el pago de la indemnizacion?"
        ),
        "docs_esperados": ["LFT"], "doc_nucleo": ["LFT"], "doc_indexado": True,
    },
    {
        "id": "DL2", "rama": "LABORAL",
        "texto": (
            "Estoy asesorando a una empresa que presta servicios especializados y necesita cumplir con el "
            "regimen de subcontratacion. Con base en la Ley Federal del Trabajo reformada en 2021, cuales son "
            "los requisitos del registro ante la STPS (REPSE) y las prohibiciones en materia de subcontratacion "
            "de personal?"
        ),
        "docs_esperados": ["LFT"], "doc_nucleo": ["LFT"], "doc_indexado": True,
    },
    {
        "id": "DL3", "rama": "LABORAL",
        "texto": (
            "Represento a un trabajador que reclama el pago de aguinaldo proporcional, prima vacacional y "
            "vacaciones no disfrutadas tras la terminacion de la relacion laboral. Con base en la Ley Federal "
            "del Trabajo, que articulos fijan el minimo de dias de aguinaldo, el porcentaje de prima vacacional "
            "y los dias de vacaciones conforme a la reforma de vacaciones dignas?"
        ),
        "docs_esperados": ["LFT"], "doc_nucleo": ["LFT"], "doc_indexado": True,
    },
    {
        "id": "DL4", "rama": "LABORAL",
        "texto": (
            "Estoy tramitando ante el IMSS el otorgamiento de una pension por cesantia en edad avanzada para mi "
            "cliente. Con base en la Ley del Seguro Social, cuantas semanas de cotizacion se exigen conforme al "
            "regimen vigente y su regimen transitorio, y que articulos regulan la cuantia de la pension?"
        ),
        "docs_esperados": ["LSS"], "doc_nucleo": ["LSS"], "doc_indexado": True,
    },
    {
        "id": "DL5", "rama": "LABORAL",
        "texto": (
            "Asesoro a un trabajador al servicio del Estado que solicita su pension de retiro. Con base en la "
            "Ley del ISSSTE, que articulos regulan la pension por jubilacion y el sistema de cuentas individuales, "
            "y como se calcula el monto conforme al regimen de la cuenta individual?"
        ),
        "docs_esperados": ["LISSSTE"], "doc_nucleo": ["LISSSTE"], "doc_indexado": True,
    },
    {
        "id": "DL6", "rama": "LABORAL",
        "texto": (
            "Represento a un trabajador en un conflicto sobre la devolucion de las aportaciones de su subcuenta "
            "de vivienda. Con base en la Ley del Instituto del Fondo Nacional de la Vivienda para los Trabajadores "
            "(INFONAVIT), que articulos regulan la aportacion patronal del cinco por ciento y el derecho del "
            "trabajador sobre los recursos de su subcuenta de vivienda?"
        ),
        "docs_esperados": ["LIFNVT"], "doc_nucleo": ["LIFNVT"], "doc_indexado": True,
    },
    {
        "id": "DL7", "rama": "LABORAL",
        "texto": (
            "Estoy preparando la defensa de un sindicato ante un intento del patron de obstaculizar su "
            "constitucion. Con base en el Convenio 87 de la OIT sobre la libertad sindical y la proteccion del "
            "derecho de sindicacion, que garantias reconoce el instrumento internacional para constituir "
            "organizaciones sindicales sin autorizacion previa?"
        ),
        "docs_esperados": ["OIT_C087"], "doc_nucleo": ["OIT_C087", "LFT", "Constitucion_Art123"],
        "doc_indexado": True,
    },
    {
        "id": "DL8", "rama": "LABORAL",
        "texto": (
            "Asesoro a un comite en la revision de un contrato colectivo de trabajo y la legitimacion del mismo. "
            "Con base en el Convenio 98 de la OIT sobre el derecho de sindicacion y de negociacion colectiva y en "
            "la Ley Federal del Trabajo, que principios protegen la negociacion colectiva libre y voluntaria frente "
            "a actos de injerencia patronal?"
        ),
        "docs_esperados": ["OIT_C098", "LFT"], "doc_nucleo": ["OIT_C098", "LFT"], "doc_indexado": True,
    },
    {
        "id": "DL9", "rama": "LABORAL",
        "texto": (
            "Estoy elaborando una queja por incumplimiento de la obligacion patronal de identificar y prevenir "
            "factores de riesgo psicosocial en el centro de trabajo. Con base en la NOM-035-STPS-2018, cuales son "
            "las obligaciones del patron segun el numero de trabajadores y que medidas de prevencion y evaluacion "
            "del entorno organizacional exige la norma?"
        ),
        "docs_esperados": ["NOM_035_STPS_2018"], "doc_nucleo": ["NOM_035_STPS_2018"], "doc_indexado": True,
    },
    {
        "id": "DL10", "rama": "LABORAL",
        "texto": (
            "Represento a una trabajadora en un caso de discriminacion salarial por razon de genero. Con base en "
            "el articulo 123 constitucional, la Ley Federal del Trabajo y el principio de igualdad de remuneracion "
            "del Convenio 100 de la OIT, que fundamentos sustentan el derecho a salario igual por trabajo de igual "
            "valor sin distincion de sexo?"
        ),
        "docs_esperados": ["Constitucion_Art123", "LFT", "OIT_C100"],
        "doc_nucleo": ["LFT", "Constitucion_Art123", "OIT_C100"], "doc_indexado": True,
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

    def _matchea(doc_esp, dr):
        de, d = doc_esp.lower(), dr.lower()
        return d == de or d.startswith(de) or de[:12] in d

    docs_obj_encontrados = []
    for doc_esp in q["docs_esperados"]:
        if any(_matchea(doc_esp, dr) for dr in docs_recuperados):
            docs_obj_encontrados.append(doc_esp)
    cobertura = len(docs_obj_encontrados) / max(len(q["docs_esperados"]), 1)

    nucleo = q.get("doc_nucleo", q["docs_esperados"][:1])
    nucleo_encontrado = [n for n in nucleo if any(_matchea(n, dr) for dr in docs_recuperados)]
    tiene_nucleo = len(nucleo_encontrado) > 0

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
OUT = "/tmp/eval_laboral_f5.jsonl"
open(OUT, "w").close()

for i, q in enumerate(QUERIES):
    print(f"\n{'='*60}\n[{i+1}/{len(QUERIES)}] {q['id']} ({q['rama']})")
    print(f"Query: {q['texto'][:100]}...")
    t0 = time.time()
    meta = {}
    try:
        chunks, meta = buscar_con_evaluacion(q["texto"], top_k=12, filtro_ciudad=q["rama"], api_key=api_key, verbose=False)
        docs_recuperados = list({c["chunk"].get("documento", "") for c in chunks})
        texto_resp, uso = generar_respuesta(q["texto"], chunks, api_key=api_key, meta_loop=meta)
        costo = uso.get("costo_usd", 0.0)
        diag_guard = {
            "guardrail_interceptado": uso.get("guardrail_interceptado"),
            "guardrail_razon": uso.get("guardrail_razon"),
            "guardrail_metodo": uso.get("metodo"),
            "_diag_arts_en_respuesta": uso.get("_diag_arts_en_respuesta"),
            "_diag_borrador_descartado": uso.get("_diag_borrador_descartado"),
        }
    except Exception as e:
        texto_resp, uso, docs_recuperados, costo, diag_guard = f"ERROR: {e}", {}, [], 0.0, {}
    duracion = time.time() - t0
    costo_total += costo
    cal = calificar(q, texto_resp, docs_recuperados, costo, duracion)
    resultados.append({**q, **cal, "respuesta": texto_resp, "diag_guard": diag_guard, "meta_suficiente": meta.get("suficiente"), "iteraciones": meta.get("iteraciones")})
    print(f"  Veredicto: {cal['veredicto']}  Puntos: {cal['puntos']}")
    print(f"  Nota: {cal['nota']}")
    print(f"  Costo: ${costo:.4f}  Duracion: {duracion:.1f}s")
    print(f"  Docs recuperados: {docs_recuperados[:4]}")
    print(f"  Respuesta (300 chars): {texto_resp[:300]}")
    with open(OUT, "a") as f:
        f.write(json.dumps({**q, **cal, "diag_guard": diag_guard, "respuesta_trim": texto_resp[:800]}, ensure_ascii=False) + "\n")

print(f"\n{'='*60}\nRESUMEN — FASE 5 LABORAL (10 queries lenguaje juridico)\n{'='*60}")
bien = [r for r in resultados if r["veredicto"] == "BIEN"]
brp = [r for r in resultados if r["veredicto"] == "BIEN_RETRIEVAL_POBRE"]
mal = [r for r in resultados if "MAL" in r["veredicto"]]
total = len(resultados)
puntos_total = sum(r["puntos"] for r in resultados)
print(f"\nTotal: {total} | BIEN(1.0): {len(bien)} | RETRIEVAL_POBRE(0.5): {len(brp)} | MAL(0.0): {len(mal)}")
print(f"Puntos: {puntos_total:.1f}/{total}  INDICE: {puntos_total/total:.2%}  Costo: ${costo_total:.4f}")
print("\n--- Tabla ---")
print(f"{'ID':<6} {'Veredicto':<25} {'Pts':<5} {'Cob':<5} {'Costo':<8} {'Segs':<6}")
print("-" * 62)
for r in resultados:
    print(f"{r['id']:<6} {r['veredicto']:<25} {r['puntos']:<5.1f} {r['cobertura_docs']:<5.2f} ${r['costo_usd']:<7.4f} {r['duracion_s']:<6.1f}s")
print(f"\nMAL: {[r['id'] for r in resultados if 'MAL' in r['veredicto']]}")
print(f"RETRIEVAL_POBRE: {[r['id'] for r in resultados if r['veredicto']=='BIEN_RETRIEVAL_POBRE']}")
print(f"\nJSONL: {OUT}")
