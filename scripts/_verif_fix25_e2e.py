#!/usr/bin/env python3
"""_verif_fix25_e2e.py — CORRIDA CON API KEY (pide OK; gasta ~3-4 centavos).
Verificacion (b) del HANDOFF_FIX_GLOBAL_2026-08-08_25 seccion 4.

Prueba END-TO-END que, tras el FIX #25 (search.py L3763: tesis con query CRUDA),
el pipeline COMPLETO en produccion (Step-Back QE / traduccion Haiku ACTIVA para la
LEY, pero tesis alimentadas con query cruda) entrega las tesis CORRECTAS al set final.

A diferencia de _verif_traduccion_vs_cruda.py (que compara funciones AISLADAS), este
corre buscar_con_evaluacion con la key real -> ejercita el flujo real de produccion.

Criterio de exito: el set final de cada query FISCAL contiene la tesis esperada
(clave en CLAVES_ESPERADAS). Imprime OK/FALLA por caso y un veredicto global.
Requiere ANTHROPIC_API_KEY en el entorno.
"""
import os, sys
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
KEY = os.environ.get("ANTHROPIC_API_KEY", "")
if not KEY:
    # fallback: leer del .env del proyecto (evita exportar credencial en el shell)
    try:
        for _ln in open(os.path.join(ROOT, ".env"), encoding="utf-8"):
            if _ln.startswith("ANTHROPIC_API_KEY="):
                KEY = _ln.split("=", 1)[1].strip().strip('"').strip("'")
                break
    except Exception:
        pass
    os.environ["ANTHROPIC_API_KEY"] = KEY
assert KEY, "FALTA ANTHROPIC_API_KEY"
import search

def creg(it):
    return it.get("chunk", it) if isinstance(it, dict) else it

# Cada caso: (rama, etiqueta, query verbatim, set de claves aceptables como exito)
CASOS = [
    ("FISCAL-SAT", "embargo precautorio",
     "Estoy redactando un amparo indirecto contra un embargo precautorio de cuentas bancarias realizado durante una visita domiciliaria. Con base en el CFF, su reglamento y las tesis o jurisprudencias del Tribunal Federal de Justicia Administrativa (TFJA) aplicables, que criterios demuestran que la autoridad violo el principio de excepcionalidad y proporcionalidad de esta medida?",
     {"PR.A.C.CN. J/7 A (11a.)", "XI.1o.A.T. J/46 (9a.)"}),
    ("FISCAL-SAT", "materialidad 69-B",
     "Estoy preparando un recurso de revocacion por un credito fiscal donde el SAT rechazo nuestras deducciones alegando que el proveedor es un EFO. Con base en el Codigo Fiscal de la Federacion y citando explicitamente los criterios jurisprudenciales recientes de la SCJN o del TFJA sobre la materialidad de las operaciones, que pruebas documentales son indispensables para desvirtuar la presuncion del articulo 69-B?",
     {"2a./J. 133/2015 (10a.)", "III.7o.A.1 A (11a.)"}),
    ("COMEX", "cancelacion Certificacion IVA/IEPS Anexo 24 (TAREA 2: sin ruido laboral)",
     "Estoy en auditoria preventiva para una maquiladora con retornos fuera de tiempo, proxima a renovar su Certificacion IVA/IEPS. Con base en la Ley Aduanera, el Anexo 24 y los criterios de los tribunales colegiados sobre la cancelacion de programas de fomento, cuales son las causales exactas de cancelacion y como me defiendo legalmente antes del inicio de facultades?",
     {"PR.A.C.CN. J/24 A (12a.)", "2a./J. 76/2022 (11a.)"}),
]

resultados = []
for rama, etiqueta, q, esperadas in CASOS:
    print("\n" + "=" * 100)
    print(f"[{rama}] {etiqueta}")
    print(f"Q (verbatim): {q[:80]}...")
    chunks, meta = search.buscar_con_evaluacion(q, top_k=12, filtro_ciudad=rama, api_key=KEY, verbose=False)
    sel = search._seleccionar_chunks_para_generador(chunks, rama)
    claves_tesis = set()
    print(f"  set final={len(sel)} chunks")
    print("  TESIS que ve el generador:")
    for it in sel:
        r = creg(it)
        if str(r.get("tipo", "")).lower() == "tesis":
            cl = r.get("clave", "")
            claves_tesis.add(cl)
            rub = r.get("texto", "")[:90].replace(chr(10), " ")
            print(f"      + {cl!r}")
            print(f"          {rub}")
    if not claves_tesis:
        print("      (ninguna tesis)")
    hit = claves_tesis & esperadas
    ok = bool(hit)
    resultados.append((etiqueta, ok, hit, esperadas))
    print(f"  ESPERADAS: {esperadas}")
    print(f"  VEREDICTO: {'OK' if ok else 'FALLA'}  (interseccion={hit})")

print("\n" + "=" * 100)
print("RESUMEN FIX #25 (e2e con key):")
for etiqueta, ok, hit, esp in resultados:
    print(f"  [{'OK  ' if ok else 'FALLA'}] {etiqueta}  -> {hit or '(ninguna esperada en set final)'}")
todo_ok = all(r[1] for r in resultados)
print(f"\nVEREDICTO GLOBAL: {'VERDE — todas las FISCAL traen la tesis correcta' if todo_ok else 'ROJO — revisar'}")
sys.exit(0 if todo_ok else 1)
