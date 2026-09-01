#!/usr/bin/env python3
"""
Evaluacion FASE 5 rama CORPORATIVO — 10 queries en LENGUAJE JURIDICO DE ABOGADO.
Batería propuesta en HANDOFF_LABORAL_2026-09-01_20 §2 PASO 1 (C1..C10).

RUBRICA NUCLEO (honesta, misma que _eval_laboral_f5.py):
  - Declina + doc NO indexado             -> BIEN (1.0)
  - Declina + doc SI indexado             -> MAL (0.0)
  - Respuesta vaga/corta (<200 chars)     -> MAL (0.0)
  - Sustantiva + doc_nucleo recuperado    -> BIEN (1.0)   <- criterio PRINCIPAL
  - Sustantiva + doc_nucleo NO recuperado -> BIEN_RETRIEVAL_POBRE (0.5)

GASTA ~$0.15 (Sonnet + Haiku via OpenRouter). Requiere OK del usuario.
Uso: venv/bin/python scripts/_eval_corporativo_f5.py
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
        "id": "C1", "rama": "CORPORATIVO",
        "texto": (
            "¿Qué necesito para constituir una SA de CV y qué responsabilidades "
            "tiene el administrador único conforme a la Ley General de Sociedades "
            "Mercantiles?"
        ),
        "docs_esperados": ["Ley_General_de_Sociedades_Mercantiles"],
        "doc_nucleo": ["Ley_General_de_Sociedades_Mercantiles"], "doc_indexado": True,
    },
    {
        "id": "C2", "rama": "CORPORATIVO",
        "texto": (
            "¿Dónde debo inscribir mi acta constitutiva para que la sociedad "
            "exista frente a terceros según el Código de Comercio?"
        ),
        "docs_esperados": ["Codigo_de_Comercio"],
        "doc_nucleo": ["Codigo_de_Comercio"], "doc_indexado": True,
    },
    {
        "id": "C3", "rama": "CORPORATIVO",
        "texto": (
            "¿Qué pasa si mi empresa no puede pagar sus deudas con todos sus "
            "acreedores conforme a la Ley de Concursos Mercantiles?"
        ),
        "docs_esperados": ["Ley_de_Concursos_Mercantiles"],
        "doc_nucleo": ["Ley_de_Concursos_Mercantiles"], "doc_indexado": True,
    },
    {
        "id": "C4", "rama": "CORPORATIVO",
        "texto": (
            "¿Cómo registro mi marca y qué derecho me da el registro conforme a "
            "la Ley Federal de Protección a la Propiedad Industrial?"
        ),
        "docs_esperados": ["Ley_Federal_de_Proteccion_a_la_Propiedad_Industrial"],
        "doc_nucleo": ["Ley_Federal_de_Proteccion_a_la_Propiedad_Industrial"], "doc_indexado": True,
    },
    {
        "id": "C5", "rama": "CORPORATIVO",
        "texto": (
            "¿Un inversionista extranjero puede tener la mayoría del capital de "
            "una sociedad mexicana conforme a la Ley de Inversión Extranjera?"
        ),
        "docs_esperados": ["Ley_de_Inversion_Extranjera"],
        "doc_nucleo": ["Ley_de_Inversion_Extranjera"], "doc_indexado": True,
    },
    {
        "id": "C6", "rama": "CORPORATIVO",
        "texto": (
            "¿Qué requisitos debe contener una letra de cambio según la Ley "
            "General de Títulos y Operaciones de Crédito?"
        ),
        "docs_esperados": ["Ley_General_de_Titulos_y_Operaciones_de_Credito"],
        "doc_nucleo": ["Ley_General_de_Titulos_y_Operaciones_de_Credito"], "doc_indexado": True,
    },
    {
        "id": "C7", "rama": "CORPORATIVO",
        "texto": (
            "¿Qué es una práctica monopólica absoluta y quién la sanciona "
            "conforme a la Ley Federal de Competencia Económica?"
        ),
        "docs_esperados": ["Ley_Federal_de_Competencia_Economica"],
        "doc_nucleo": ["Ley_Federal_de_Competencia_Economica"], "doc_indexado": True,
    },
    {
        "id": "C8", "rama": "CORPORATIVO",
        "texto": (
            "¿Qué obligaciones tienen los comerciantes según el Código de Comercio?"
        ),
        "docs_esperados": ["Codigo_de_Comercio"],
        "doc_nucleo": ["Codigo_de_Comercio"], "doc_indexado": True,
    },
    {
        "id": "C9", "rama": "CORPORATIVO",
        "texto": (
            "¿Qué se necesita para operar una casa de bolsa conforme a la Ley "
            "del Mercado de Valores?"
        ),
        "docs_esperados": ["Ley_del_Mercado_de_Valores"],
        "doc_nucleo": ["Ley_del_Mercado_de_Valores"], "doc_indexado": True,
    },
    {
        "id": "C10", "rama": "CORPORATIVO",
        "texto": (
            "¿Puede una sociedad anónima ser dueña de terrenos rústicos conforme "
            "al artículo 27 constitucional?"
        ),
        "docs_esperados": ["Constitucion_Art25_28"],
        "doc_nucleo": ["Constitucion_Art25_28", "Ley_General_de_Sociedades_Mercantiles"],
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
OUT = "/tmp/eval_corporativo_f5.jsonl"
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

print(f"\n{'='*60}\nRESUMEN — FASE 5 CORPORATIVO (10 queries lenguaje juridico)\n{'='*60}")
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
