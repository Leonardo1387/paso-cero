#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
_sim_unit_economics.py  ──  Simulador de costo/query y margen (agente de VOZ)
=============================================================================
Archivo de TOOLING. NO toca search.py / app.py / router. Solo modela números.

v2 (corregido con números reales del usuario):
  - LLM = 2.2c/query (cuadra con 6292 tok prefill + 286 salida medidos)
  - DOS tiers: Básico (50 MXN/20q, público) y Pro (175 MXN/80q, transportistas)
  - Comisión de cobro: Stripe MX vs IAP Apple/Google (15% y 30%)
  - SIN ElevenLabs
Cambia una perilla, re-corre.
Precios STT/TTS = tarifas publicadas (conocimiento). CONFIRMAR al contratar.
"""

# ─────────────────────────────────────────────────────────────────────────────
# PERILLAS
# ─────────────────────────────────────────────────────────────────────────────
FX = 17.5                 # MXN por USD

# Tiers:  nombre -> (precio_MXN, queries_incluidas)
TIERS = {
    "Básico (público)":      (50,  20),
    "Pro (transportistas)":  (175, 80),
}

AUDIO_SEG = 15            # seg de voz del usuario por query (STT)
RESP_CHARS = 700          # respuesta CONCISA objetivo (~140 tokens)
RESP_CHARS_LARGA = 1300   # respuesta actual sin recortar (~286 tokens)

# Costo pipeline LLM por query (TU número real: 2.2c). En HIT de caché = $0.
LLM_MISS_USD = 0.022
LLM_HIT_USD  = 0.0

# Con prompt-caching de Anthropic (palanca futura) el prefill baja ~90%:
LLM_MISS_CACHED_PROMPT = 0.012   # estimado si se activa cache_control

# STT (USD por MINUTO)
STT = {
    "mini-transcribe": 0.003,
    "Deepgram Nova":   0.0043,
    "Whisper API":     0.006,
    "Whisper LOCAL":   0.0,
}
# TTS (USD por CARACTER) = $/1M / 1e6   (SIN ElevenLabs)
TTS = {
    "Polly/Google Standard": 4  / 1e6,   # robótico
    "OpenAI tts-1":          15 / 1e6,
    "Polly/Google Neural":   16 / 1e6,
}

# Stacks a comparar: (etiqueta, stt_key, tts_key)
STACKS = [
    ("A: tts-1 + mini-STT (cloud)",     "mini-transcribe", "OpenAI tts-1"),
    ("B: Polly Neural + Deepgram",      "Deepgram Nova",   "Polly/Google Neural"),
    ("C: tts-1 + Whisper LOCAL",        "Whisper LOCAL",   "OpenAI tts-1"),
    ("D: Standard robótico + mini-STT", "mini-transcribe", "Polly/Google Standard"),
]

# Comisión de cobro: nombre -> (pct_sobre_precio, fijo_MXN, iva_sobre_comision)
PAGOS = {
    "Stripe MX":      (0.036, 3.0, 0.16),   # 3.6% + 3 MXN + IVA 16% sobre la comisión
    "IAP 15% (small biz)": (0.15, 0.0, 0.0),
    "IAP 30% (estándar)":  (0.30, 0.0, 0.0),
}

HIT_RATES = [0.0, 0.30, 0.50, 0.70]   # 0% = lanzamiento frío
N_WARM = 1000                          # queries/reglamento para caché estable

STACK_PRINCIPAL = "A: tts-1 + mini-STT (cloud)"   # para tablas de caché
PAGO_PRINCIPAL  = "IAP 15% (small biz)"

# ─────────────────────────────────────────────────────────────────────────────
def usd(x): return f"${x:0.4f}"
def cent(x): return f"{x*100:5.2f}c"
def pct(x): return f"{x*100:5.1f}%"
def linea(n=86): print("-"*n)

def comision_paquete_mxn(precio, pago):
    p, fijo, iva = PAGOS[pago]
    fee = precio*p + fijo
    return fee*(1+iva)

def ingreso_query_usd(precio, q, pago):
    neto_mxn = precio - comision_paquete_mxn(precio, pago)
    return (neto_mxn / q) / FX

def costo_query(stt_key, tts_key, resp_chars, hit=False, audio_cacheado=True,
                llm_miss=LLM_MISS_USD):
    stt = STT[stt_key]*(AUDIO_SEG/60.0)          # STT siempre (el user habla)
    if hit:
        llm = LLM_HIT_USD
        tts = 0.0 if audio_cacheado else TTS[tts_key]*resp_chars
    else:
        llm = llm_miss
        tts = TTS[tts_key]*resp_chars
    return stt+llm+tts, stt, llm, tts

def margen(rev, cost): return (rev-cost)/rev if rev else 0.0

# ── Encabezado ───────────────────────────────────────────────────────────────
print("="*86)
print(" SIMULADOR UNIT ECONOMICS v2  -  AGENTE DE VOZ (abogado vial)")
print("="*86)
print(f" FX {FX} MXN/USD | voz {AUDIO_SEG}s in | respuesta concisa {RESP_CHARS} chars")
print(f" LLM/query miss: {cent(LLM_MISS_USD)} (hit caché {cent(LLM_HIT_USD)})  SIN ElevenLabs")

# ── 0) Ingreso neto por query (tras comisión de cobro) ───────────────────────
print("\n"+"="*86)
print(" 0) INGRESO NETO POR QUERY  (precio - comisión de cobro) / queries")
print("="*86)
print(f" {'TIER':24}" + "".join(f"{p:>20}" for p in PAGOS))
linea()
for tname,(precio,q) in TIERS.items():
    row = f" {tname:24}"
    for pago in PAGOS:
        r = ingreso_query_usd(precio,q,pago)
        row += f"{cent(r)+'/'+f'{r*FX:.2f}MXN':>20}"
    print(row)
print(" (cada celda: USD/query  /  MXN/query  ya netos de comisión)")

# ── 1) Costo por query FRÍO (full miss) por stack ────────────────────────────
print("\n"+"="*86)
print(" 1) COSTO POR QUERY  -  CACHÉ FRÍO (peor caso = día de lanzamiento)")
print("="*86)
print(f" {'STACK':32} {'STT':>8} {'LLM':>8} {'TTS':>8} {'TOTAL':>9}")
linea()
for label,sk,tk in STACKS:
    tot,stt,llm,tts = costo_query(sk,tk,RESP_CHARS)
    print(f" {label:32} {cent(stt):>8} {cent(llm):>8} {cent(tts):>8} {cent(tot):>9}")

# ── 2) MARGEN frío: stack × tier × pago ──────────────────────────────────────
print("\n"+"="*86)
print(" 2) MARGEN EN FRÍO  (stack A=tts-1+mini)  por tier y método de cobro")
print("="*86)
sk,tk = "mini-transcribe","OpenAI tts-1"
tot_frio,_,_,_ = costo_query(sk,tk,RESP_CHARS)
print(f"   Costo frío stack A: {cent(tot_frio)}/query")
print(f" {'TIER':24}" + "".join(f"{p:>20}" for p in PAGOS))
linea()
for tname,(precio,q) in TIERS.items():
    row=f" {tname:24}"
    for pago in PAGOS:
        rev=ingreso_query_usd(precio,q,pago)
        row+=pct(margen(rev,tot_frio)).rjust(20)
    print(row)

# ── 3) Respuesta concisa vs larga (costo TTS) ────────────────────────────────
print("\n"+"="*86)
print(" 3) AHORRO POR RESPUESTA CONCISA  (stack A, full miss)")
print("="*86)
tc,_,_,_=costo_query(sk,tk,RESP_CHARS)
tl,_,_,_=costo_query(sk,tk,RESP_CHARS_LARGA)
print(f"   Concisa {RESP_CHARS}ch: {cent(tc)}   Larga {RESP_CHARS_LARGA}ch: {cent(tl)}   "
      f"ahorro {cent(tl-tc)}/query ({pct((tl-tc)/tl)} del costo TTS+)")

# ── 4) Evolución del margen al calentar caché (MP3 cacheado) ─────────────────
print("\n"+"="*86)
print(f" 4) MARGEN vs HIT-RATE DEL CACHÉ   (stack {STACK_PRINCIPAL[:1]}, pago {PAGO_PRINCIPAL})")
print("    caché guarda RESPUESTA + AUDIO MP3 -> en hit solo se paga STT")
print("="*86)
sk2,tk2 = "mini-transcribe","OpenAI tts-1"
print(f" {'TIER':24}"+"".join(f"{int(h*100):>2}% hit".rjust(11) for h in HIT_RATES))
linea()
for tname,(precio,q) in TIERS.items():
    rev=ingreso_query_usd(precio,q,PAGO_PRINCIPAL)
    miss,_,_,_=costo_query(sk2,tk2,RESP_CHARS,hit=False)
    hit ,_,_,_=costo_query(sk2,tk2,RESP_CHARS,hit=True,audio_cacheado=True)
    row=f" {tname:24}"
    for h in HIT_RATES:
        blended=(1-h)*miss+h*hit
        row+=pct(margen(rev,blended)).rjust(11)
    print(row)
print("\n   comparación: caché guarda SOLO TEXTO (re-genera TTS en cada hit)")
linea()
for tname,(precio,q) in TIERS.items():
    rev=ingreso_query_usd(precio,q,PAGO_PRINCIPAL)
    miss,_,_,_=costo_query(sk2,tk2,RESP_CHARS,hit=False)
    hit ,_,_,_=costo_query(sk2,tk2,RESP_CHARS,hit=True,audio_cacheado=False)
    row=f" {tname:24}"
    for h in HIT_RATES:
        blended=(1-h)*miss+h*hit
        row+=pct(margen(rev,blended)).rjust(11)
    print(row)

# ── 5) Calentamiento del caché por densidad de suscriptores ──────────────────
print("\n"+"="*86)
print(f" 5) CALENTAMIENTO DEL CACHÉ  (~{N_WARM} q/reglamento, caché COMPARTIDO)")
print("="*86)
print(f" {'Suscriptores Pro (80q/mes c/u)':34}{'q/mes total':>14}{'meses a estable':>18}")
linea()
for S in (1,5,10,20,50):
    qmes=S*80
    print(f" {S:>3} suscriptores Pro{'':16}{qmes:>14}{N_WARM/qmes:>16.1f}m")

# ── 6) Resumen ───────────────────────────────────────────────────────────────
print("\n"+"="*86)
print(" 6) RESUMEN EJECUTIVO  (stack A: tts-1 + mini-STT, IAP 15%)")
print("="*86)
for tname,(precio,q) in TIERS.items():
    rev=ingreso_query_usd(precio,q,"IAP 15% (small biz)")
    miss,_,_,_=costo_query(sk2,tk2,RESP_CHARS,hit=False)
    hit ,_,_,_=costo_query(sk2,tk2,RESP_CHARS,hit=True)
    h70=0.3*miss+0.7*hit
    print(f" {tname:24} ingreso {cent(rev)} | frío {cent(miss)} ({pct(margen(rev,miss))}) "
          f"-> 70%hit {cent(h70)} ({pct(margen(rev,h70))})")
print("="*86)
