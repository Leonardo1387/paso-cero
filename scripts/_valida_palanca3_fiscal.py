#!/usr/bin/env python3
"""_valida_palanca3_fiscal.py — VALIDACION $0 del fix PALANCA3.

Corre el pipeline REAL escudo (buscar_con_evaluacion con api_key="") para las 11
queries FISCAL-SAT. Con api_key vacia NO hay llamada a Sonnet ni Haiku; el reranker
escudo cae a su rama determinista (sorted por score). Es EXACTAMENTE la membresia
que veria Sonnet en produccion, pero a $0. Verifica por FIRMA DE TEXTO si el
articulado-objetivo llega ahora a chunks_finales.

Corre dos veces: PALANCA3 ON (fix) y OFF (baseline), para medir el delta $0.
"""
import os, sys, re
os.environ["ANTHROPIC_API_KEY"] = ""
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import search

RAMA = "FISCAL-SAT"

CASOS = [
 ("V1 embargo/amparo", "Estoy redactando un amparo indirecto contra un embargo precautorio del SAT",
  r"40-?A|Art\.?\s*145|Art[ií]culo\s*145|156-?Bis|embargo precautorio"),
 ("V2 RESICO", "cuales son las obligaciones del regimen simplificado de confianza",
  r"113-?E|113-?G|113-?H|R[eé]gimen Simplificado de Confianza"),
 ("V3 recurso revocacion", "Estoy preparando un recurso de revocacion por un credito fiscal",
  r"Art\.?\s*116|Art\.?\s*117|Art\.?\s*121|recurso de revocaci[oó]n"),
 ("N1 perdidas fusion", "dictamen fusion sociedad absorbida perdidas fiscales pendientes amortizar cambio de control accionario presuncion",
  r"Art\.?\s*57|Art\.?\s*58|amortizaci[oó]n de p[eé]rdidas|cambio de socios"),
 ("N2 IVA preoperativo", "solicitud de devolucion saldos a favor empresa constructora IVA periodo preoperativo actos gravados",
  r"preoperativo|4o\.?-?A|periodo preoperat|Art\.?\s*5o?-?B"),
 ("N3 resp solidaria", "amparo accionista minoritario responsabilidad solidaria adeudos fiscales persona moral porcentaje participacion control",
  r"Art\.?\s*26\b|26-?A|responsabilidad solidaria"),
 ("N4 incobrables", "demanda de nulidad SAT rechazo deduccion cuentas por cobrar incobrables aviso imposibilidad practica de cobro",
  r"incobrab|imposibilidad pr[aá]ctica|notoria imposibilidad|Art\.?\s*27\b"),
 ("N5 razon de negocios", "articulo 5-A del CFF razon de negocios beneficio economico organo colegiado formalidades",
  r"5o\.?-?A|raz[oó]n de negocios|beneficio econ[oó]mico"),
 ("N6 asistencia tecnica", "contestacion auditoria SAT rechaza deduccion pagos residentes en el extranjero asistencia tecnica retencion tratados",
  r"asistencia t[eé]cnica|Art\.?\s*153|Art\.?\s*167|residentes en el extranjero"),
 ("N7 esquemas reportables", "recurso revocacion multa esquema reportable Titulo Sexto CFF revelar esquema personalizado",
  r"esquema reportable|Art\.?\s*19[7-9]|Art\.?\s*20[0-2]|Titulo Sexto"),
 ("N8 REPSE", "alegato credito fiscal retenciones IVA servicios especializados REPSE contratante personal a disposicion",
  r"1o\.?-?A|servicios especializados|subcontrataci|personal a disposici"),
]

def objetivo_en_finales(chunks_finales, rx):
    for i, item in enumerate(chunks_finales, 1):
        t = str(item.get("chunk", {}).get("texto", ""))
        if rx.search(t):
            return i
    return None

def corrida(flag_valor):
    search.PALANCA3_ESCUDO = flag_valor
    verdes = 0
    filas = []
    for nombre, q, firma in CASOS:
        rx = re.compile(firma, re.I)
        try:
            chunks, meta = search.buscar_con_evaluacion(
                query=q, top_k=8, filtro_ciudad=RAMA, verbose=False, api_key="",
            )
        except Exception as e:
            filas.append((nombre, f"ERROR {type(e).__name__}: {str(e)[:60]}"))
            continue
        pos = objetivo_en_finales(chunks, rx)
        if pos is not None:
            verdes += 1
            filas.append((nombre, f"OK  objetivo en slot #{pos}/{len(chunks)}"))
        else:
            docs = ",".join(sorted({str(c.get('chunk',{}).get('documento',''))[:12] for c in chunks}))[:70]
            filas.append((nombre, f"--  AUSENTE (finales: {docs})"))
    return verdes, filas

print("="*100)
print("VALIDACION PALANCA3 — pipeline REAL escudo, $0 (api_key vacia = membresia determinista)")
print("="*100)

for etiqueta, valor in [("BASELINE (PALANCA3=OFF)", False), ("FIX (PALANCA3=ON)", True)]:
    verdes, filas = corrida(valor)
    print(f"\n----- {etiqueta} -----")
    for nombre, estado in filas:
        print(f"  {nombre:26s} -> {estado}")
    print(f"  >>> OBJETIVO PRESENTE EN FINALES: {verdes}/{len(CASOS)}")

search.PALANCA3_ESCUDO = True  # dejar el fix activo
print("\n(nota: 'presente en finales' = el articulado-ley llega al set que ve Sonnet.")
print(" NO garantiza la redaccion final, pero es CONDICION NECESARIA que antes fallaba 0/11.)")
