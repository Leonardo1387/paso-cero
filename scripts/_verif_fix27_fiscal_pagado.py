#!/usr/bin/env python3
"""
VERIFICACION PAGADA FISCAL-SAT — FIX #27 en produccion (Haiku + Sonnet reales).
==============================================================================
Reusa app_legal.consultar_rag() = EXACTO path del boton de Streamlit (app_legal.py),
que llama search.buscar_con_evaluacion (CON el fix #27) + generar_respuesta y ESCRIBE
al mismo log logs/consultas_legal.jsonl. Es la prueba e2e que la simulacion $0 no da.

Criterio de exito (lo pidio el dueno): >=6/7 queries RESPONDEN sustantivo (no declinan)
citando ley. Si 6-7 verde -> listos para laboral. Si no -> el fix real sigue pendiente.

GASTA (~$0.15-0.25). Correr UNA vez.
"""
import os, sys, time, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_legal

RAMA = "FISCAL-SAT"
# 7 queries FISCAL: las 4 del log que colapsaron + 3 variantes expertas de riesgo.
QUERIES = [
    "cuales son las obligaciones del regimen simplificado de confianza?",
    "Estoy redactando un amparo indirecto contra un embargo precautorio de cuentas bancarias realizado durante una visita domiciliaria.",
    "restriccion temporal de Certificados de Sello Digital plazo restablecimiento",
    "cuales son las obligaciones de los resico con base a la ley del ISR",
    "Estoy preparando un recurso de revocacion por un credito fiscal determinado en una liquidacion del SAT",
    "plazos para interponer el juicio de nulidad ante el TFJA contra una resolucion definitiva",
    "que requisitos exige el CFF para la devolucion de saldos a favor de IVA",
]

DECLINE_MARK = [
    "me falta informacion", "me falta información", "no contienen", "no contiene",
    "los fragmentos", "prefiero no afirmar", "no cuento con", "no dispongo",
    "fragmentos indexados no", "no se encuentran", "no aparece",
]

def es_decline(resp):
    r = (resp or "").lower()
    return any(m in r for m in DECLINE_MARK)

def es_tesis_art(a):
    a = str(a)
    return ("/J." in a or "P-1aS" in a or "(1" in a or a.startswith("VIII")
            or a.startswith("IX") or ".A." in a or "PR." in a or "(10a" in a or "(11a" in a)

def main():
    key = app_legal.load_env_key()
    assert key and key.startswith("sk-"), "no pude leer la API key real de .env"
    print(f"key ok (len={len(key)}), modelo={app_legal.MODELO_SONNET}\n")

    respondidas = 0
    costo_total = 0.0
    filas = []
    for i, q in enumerate(QUERIES, 1):
        t0 = time.time()
        resp, chunks, meta, err = app_legal.consultar_rag(q, RAMA, key)
        dt = time.time() - t0
        if err:
            print(f"[{i}] ERROR: {err}")
            filas.append((i, "ERROR", 0, 0, 0.0, q))
            continue
        arts = [c.get("chunk", {}).get("articulo", "?") for c in chunks]
        n = len(chunks)
        n_tes = sum(1 for a in arts if es_tesis_art(a))
        n_ley = n - n_tes
        decl = es_decline(resp)
        if not decl:
            respondidas += 1
        estado = "DECLINA" if decl else "RESPONDE"
        print(f"[{i}] {estado}  n={n} ley={n_ley} tes={n_tes}  {dt:.1f}s  {q[:52]}")
        print(f"     resp: {resp[:130].replace(chr(10),' ')}")
        filas.append((i, estado, n_ley, n_tes, dt, q))

    print("\n" + "=" * 60)
    print(f"RESULTADO FISCAL: {respondidas}/{len(QUERIES)} RESPONDEN (no declinan)")
    veredicto = "VERDE -> listos para LABORAL" if respondidas >= 6 else "ROJO -> fix real aun pendiente"
    print(f"VEREDICTO: {veredicto}")
    print("Detalle tambien persistido en logs/consultas_legal.jsonl (por app_legal.registrar_consulta).")

if __name__ == "__main__":
    main()
