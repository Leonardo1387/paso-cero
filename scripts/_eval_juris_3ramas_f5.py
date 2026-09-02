#!/usr/bin/env python3
"""
Evaluacion FASE 5 — JURISPRUDENCIA 3 RAMAS (CORPORATIVO / LABORAL / CONSUMIDOR).
Bateria: 3 consultas por rama = 9 queries, las de la sesion pasada (HANDOFF _21):
  - CORPORATIVO: COR1..COR3 de la bateria 2026-09-01 (probe_casos_20260901.py)
  - CONSUMIDOR : CON1..CON3 de la bateria 2026-09-01
  - LABORAL    : DL1..DL3 del eval F5 laboral (_eval_laboral_f5.py)

COMPRUEBA LO CORREGIDO EN _21:
  1. Los 3 indices <RAMA>-JURISPRUDENCIA inyectan tesis end-to-end
     (campo tesis_inyectadas por query + resumen INYECCION TESIS por rama).
  2. El gate LABORAL (fix search.py ~L2546): el pool LABORAL NO sale vacio.
  3. El boost docs-nombrados CORPORATIVO: nucleo ley recuperado (COR1-3).

RUBRICA NUCLEO (honesta, misma que _eval_corporativo_f5.py / _eval_laboral_f5.py):
  - Declina + doc NO indexado             -> BIEN (1.0)
  - Declina + doc SI indexado             -> MAL (0.0)
  - Respuesta vaga/corta (<200 chars)     -> MAL (0.0)
  - Sustantiva + doc_nucleo recuperado    -> BIEN (1.0)   <- criterio PRINCIPAL
  - Sustantiva + doc_nucleo NO recuperado -> BIEN_RETRIEVAL_POBRE (0.5)
La inyeccion de tesis se reporta aparte (no cambia puntos): es la verificacion
del fix de esta sesion, no un criterio de calidad de respuesta.

GASTA ~$0.14-0.18 (Sonnet + Haiku via OpenRouter). Usuario ya dio OK.
Uso: venv/bin/python scripts/_eval_juris_3ramas_f5.py
Salida: /tmp/eval_juris_3ramas_f5.jsonl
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
    # ---- CORPORATIVO (COR1..COR3, bateria 2026-09-01, verbatim) ----
    {
        "id": "COR1", "rama": "CORPORATIVO",
        "texto": (
            "Emisión de acciones con derechos patrimoniales y voto restringido para "
            "mantener el control en una sociedad anónima frente a inversión extranjera"
        ),
        "docs_esperados": ["Ley_General_de_Sociedades_Mercantiles", "Ley_de_Inversion_Extranjera"],
        "doc_nucleo": ["Ley_General_de_Sociedades_Mercantiles", "Ley_de_Inversion_Extranjera"],
        "doc_indexado": True,
    },
    {
        "id": "COR2", "rama": "CORPORATIVO",
        "texto": (
            "Fideicomiso para adquirir inmuebles en zona restringida por sociedad "
            "extranjera conforme a la Ley de Inversión Extranjera"
        ),
        "docs_esperados": ["Ley_de_Inversion_Extranjera"],
        "doc_nucleo": ["Ley_de_Inversion_Extranjera"],
        "doc_indexado": True,
    },
    {
        "id": "COR3", "rama": "CORPORATIVO",
        "texto": (
            "Fusión de sociedades mercantiles y responsabilidad solidaria por créditos "
            "fiscales, requisitos de la ley general de sociedades mercantiles"
        ),
        "docs_esperados": ["Ley_General_de_Sociedades_Mercantiles"],
        "doc_nucleo": ["Ley_General_de_Sociedades_Mercantiles"],
        "doc_indexado": True,
    },
    # ---- LABORAL (DL1..DL3 del eval F5 laboral, verbatim) ----
    {
        "id": "LAB1", "rama": "LABORAL",
        "texto": (
            "Estoy promoviendo una demanda por despido injustificado ante el Tribunal Laboral. "
            "Con base en la Ley Federal del Trabajo, que articulos rigen la indemnizacion constitucional "
            "de tres meses de salario y la prima de antiguedad, y cual es el derecho del trabajador a optar "
            "entre la reinstalacion y el pago de la indemnizacion?"
        ),
        "docs_esperados": ["LFT"], "doc_nucleo": ["LFT"], "doc_indexado": True,
    },
    {
        "id": "LAB2", "rama": "LABORAL",
        "texto": (
            "Estoy asesorando a una empresa que presta servicios especializados y necesita cumplir con el "
            "regimen de subcontratacion. Con base en la Ley Federal del Trabajo reformada en 2021, cuales son "
            "los requisitos del registro ante la STPS (REPSE) y las prohibiciones en materia de subcontratacion "
            "de personal?"
        ),
        "docs_esperados": ["LFT"], "doc_nucleo": ["LFT"], "doc_indexado": True,
    },
    {
        "id": "LAB3", "rama": "LABORAL",
        "texto": (
            "Represento a un trabajador que reclama el pago de aguinaldo proporcional, prima vacacional y "
            "vacaciones no disfrutadas tras la terminacion de la relacion laboral. Con base en la Ley Federal "
            "del Trabajo, que articulos fijan el minimo de dias de aguinaldo, el porcentaje de prima vacacional "
            "y los dias de vacaciones conforme a la reforma de vacaciones dignas?"
        ),
        "docs_esperados": ["LFT"], "doc_nucleo": ["LFT"], "doc_indexado": True,
    },
    # ---- CONSUMIDOR (CON1..CON3, bateria 2026-09-01, verbatim) ----
    {
        "id": "CON1", "rama": "CONSUMIDOR",
        "texto": (
            "La empresa canceló órdenes de compra por un error de precio publicado en el comercio "
            "electrónico; la oferta pública y el error manifiesto en la voluntad conforme a la Ley "
            "Federal de Protección al Consumidor"
        ),
        "docs_esperados": ["LFPC"], "doc_nucleo": ["LFPC"], "doc_indexado": True,
    },
    {
        "id": "CON2", "rama": "CONSUMIDOR",
        "texto": (
            "Contrato de adhesión con renovación automática sin consentimiento expreso del consumidor, "
            "registro ante PROFECO y cláusulas abusivas"
        ),
        "docs_esperados": ["LFPC"], "doc_nucleo": ["LFPC"], "doc_indexado": True,
    },
    {
        "id": "CON3", "rama": "CONSUMIDOR",
        "texto": (
            "Acción colectiva de consumidores por defecto de fabricación, bonificación del veinte por "
            "ciento y legitimación de PROFECO"
        ),
        "docs_esperados": ["LFPC", "Codigo_Federal_de_Procedimientos_Civiles"],
        "doc_nucleo": ["LFPC", "Codigo_Federal_de_Procedimientos_Civiles"],
        "doc_indexado": True,
    },
]


def calificar(q, respuesta, docs_recuperados, costo, duracion, tesis_n, tesis_top):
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

    if tesis_n > 0:
        nota += f" | TESIS inyectadas: {tesis_n}, top: {tesis_top}"
    else:
        nota += " | SIN TESIS inyectadas (verificar gate _recuperar_tesis_juris)"

    return {"veredicto": veredicto, "puntos": puntos, "nota": nota,
            "cobertura_docs": cobertura, "es_decline": es_decline,
            "doc_nucleo": nucleo, "tiene_nucleo": tiene_nucleo, "nucleo_encontrado": nucleo_encontrado,
            "tesis_inyectadas": tesis_n, "tesis_top_claves": tesis_top,
            "docs_recuperados": docs_recuperados[:5], "docs_obj_encontrados": docs_obj_encontrados,
            "costo_usd": costo, "duracion_s": duracion}


resultados = []
costo_total = 0.0
OUT = "/tmp/eval_juris_3ramas_f5.jsonl"
open(OUT, "w").close()

for i, q in enumerate(QUERIES):
    print(f"\n{'='*60}\n[{i+1}/{len(QUERIES)}] {q['id']} ({q['rama']})")
    print(f"Query: {q['texto'][:100]}...")
    t0 = time.time()
    meta = {}
    try:
        chunks, meta = buscar_con_evaluacion(q["texto"], top_k=12, filtro_ciudad=q["rama"], api_key=api_key, verbose=False)
        docs_recuperados = []
        tesis_n = 0
        tesis_top = []
        for c in chunks:
            ch = c.get("chunk", {})
            d = ch.get("documento", "")
            if d and d not in docs_recuperados:
                docs_recuperados.append(d)
            if str(ch.get("tipo", "")).strip().lower() == "tesis":
                tesis_n += 1
                if len(tesis_top) < 3:
                    tesis_top.append(str(ch.get("clave", "?")))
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
        tesis_n, tesis_top = 0, []
    duracion = time.time() - t0
    costo_total += costo
    cal = calificar(q, texto_resp, docs_recuperados, costo, duracion, tesis_n, tesis_top)
    resultados.append({**q, **cal, "respuesta": texto_resp, "diag_guard": diag_guard,
                       "meta_suficiente": meta.get("suficiente"), "iteraciones": meta.get("iteraciones")})
    print(f"  Veredicto: {cal['veredicto']}  Puntos: {cal['puntos']}")
    print(f"  Tesis inyectadas: {tesis_n} {tesis_top}")
    print(f"  Nota: {cal['nota']}")
    print(f"  Costo: ${costo:.4f}  Duracion: {duracion:.1f}s")
    print(f"  Docs recuperados: {docs_recuperados[:4]}")
    print(f"  Respuesta (300 chars): {texto_resp[:300]}")
    with open(OUT, "a") as f:
        f.write(json.dumps({**q, **cal, "diag_guard": diag_guard,
                            "respuesta_trim": texto_resp[:800]}, ensure_ascii=False) + "\n")

print(f"\n{'='*60}\nRESUMEN — EVAL JURISPRUDENCIA 3 RAMAS (9 queries, 3 por rama)\n{'='*60}")
bien = [r for r in resultados if r["veredicto"] == "BIEN"]
brp = [r for r in resultados if r["veredicto"] == "BIEN_RETRIEVAL_POBRE"]
mal = [r for r in resultados if "MAL" in r["veredicto"]]
total = len(resultados)
puntos_total = sum(r["puntos"] for r in resultados)
print(f"\nTotal: {total} | BIEN(1.0): {len(bien)} | RETRIEVAL_POBRE(0.5): {len(brp)} | MAL(0.0): {len(mal)}")
print(f"Puntos: {puntos_total:.1f}/{total}  INDICE: {puntos_total/total:.2%}  Costo: ${costo_total:.4f}")
print("\n--- Tabla ---")
print(f"{'ID':<6} {'Rama':<12} {'Veredicto':<25} {'Pts':<5} {'Tesis':<6} {'Costo':<8} {'Segs':<6}")
print("-" * 74)
for r in resultados:
    print(f"{r['id']:<6} {r['rama']:<12} {r['veredicto']:<25} {r['puntos']:<5.1f} {r['tesis_inyectadas']:<6} ${r['costo_usd']:<7.4f} {r['duracion_s']:<6.1f}s")

print("\n--- COMPROBACION DEL FIX (_21): inyeccion de tesis por rama ---")
for rama in ("CORPORATIVO", "LABORAL", "CONSUMIDOR"):
    rs = [r for r in resultados if r["rama"] == rama]
    con_tesis = [r["id"] for r in rs if r["tesis_inyectadas"] > 0]
    total_tesis = sum(r["tesis_inyectadas"] for r in rs)
    estado = "OK" if len(con_tesis) > 0 else "FALLO"
    print(f"  [{estado}] {rama}: {len(con_tesis)}/{len(rs)} queries con tesis "
          f"(total tesis={total_tesis}, ids={con_tesis})")
print(f"\nMAL: {[r['id'] for r in resultados if 'MAL' in r['veredicto']]}")
print(f"RETRIEVAL_POBRE: {[r['id'] for r in resultados if r['veredicto']=='BIEN_RETRIEVAL_POBRE']}")
print(f"\nJSONL: {OUT}")
